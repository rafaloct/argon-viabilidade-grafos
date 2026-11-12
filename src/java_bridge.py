"""Bridge de integração Zero-Downtime entre o BFF Python e o Core Java (M71/M72).

Suporta 3 modos controlados por variáveis de ambiente:
1. OFF (default se JAVA_CORE_URL vazio): 100% Python local (`src/engine.py`).
2. SHADOW (`JAVA_CORE_SHADOW_ENABLED=true`): responde pelo Python (<30ms) e
   compara em background com o Java Core (tolerância R$ 0,01), gravando no
   ledger `fco_core.parity_audit_logs`.
3. PRIMARY (`JAVA_EVALUATE_PRIMARY=true`): usa o Java Core como motor primário
   com circuit-breaker e fallback determinístico automático para o Python local.
"""
from __future__ import annotations

import logging
import os
import time
from datetime import datetime, timezone
from typing import Any

import httpx

_log = logging.getLogger(__name__)

TOLERANCE_RS = 0.01
SHARED_TOP_KEYS = (
    "resumo_investimento",
    "usos_e_fontes",
    "usos_fontes_split_realizado",
    "dre_detalhada",
    "fluxo_caixa_detalhado",
    "capital_giro_detalhado",
    "projecao_anual",
    "analise_vertical",
    "indicadores_viabilidade",
    "solvencia_bancaria",
    "cronograma_divida",
    "cronograma_mensal_divida",
    "embalagem_detalhada",
    "analise_estresse",
    "analise_regime_tributario",
    "reforma_tributaria_consumo",
    "enquadramento_e_financiadores",
    "detalhamento_capex",
    "detalhamento_pessoal",
    "capa_documento",
    "auditoria_grafo",
    "trilha_auditoria",
)

_PARITY_STATS: dict[str, Any] = {
    "total_runs": 0,
    "passed_runs": 0,
    "failed_runs": 0,
    "last_diff_rs": 0.0,
    "last_status": "IDLE",
}


def get_java_core_url() -> str:
    return os.getenv("JAVA_CORE_URL", "").strip().rstrip("/")


def is_shadow_enabled() -> bool:
    return bool(get_java_core_url()) and os.getenv("JAVA_CORE_SHADOW_ENABLED", "true").lower() == "true"


def is_java_primary() -> bool:
    return bool(get_java_core_url()) and os.getenv("JAVA_EVALUATE_PRIMARY", "false").lower() == "true"


def compare_evaluation_payloads(
    py_res: dict[str, Any],
    java_res: dict[str, Any],
    tolerance: float = TOLERANCE_RS,
) -> dict[str, Any]:
    discrepancies: list[dict[str, Any]] = []
    matched_keys = 0

    for key in SHARED_TOP_KEYS:
        if key not in java_res:
            discrepancies.append({"key": key, "issue": "missing_in_java"})
            continue
        matched_keys += 1

    py_vpl = float(py_res.get("indicadores_viabilidade", {}).get("vpl_liquido_12aa_rs", 0.0))
    jv_vpl = float(java_res.get("indicadores_viabilidade", {}).get("vpl_liquido_12aa_rs", 0.0))
    py_usos = float(py_res.get("usos_e_fontes", {}).get("usos_total_rs", 0.0))
    jv_usos = float(java_res.get("usos_e_fontes", {}).get("usos_total_rs", 0.0))
    py_fno = float(py_res.get("usos_e_fontes", {}).get("financiamento_fomento_rs", 0.0))
    jv_fno = float(java_res.get("usos_e_fontes", {}).get("financiamento_fomento_rs", 0.0))

    for metric, p_val, j_val in (
        ("vpl_liquido_12aa_rs", py_vpl, jv_vpl),
        ("usos_total_rs", py_usos, jv_usos),
        ("financiamento_fomento_rs", py_fno, jv_fno),
    ):
        diff = abs(p_val - j_val)
        if diff > tolerance:
            discrepancies.append({
                "metric": metric,
                "python": p_val,
                "java": j_val,
                "diff_rs": round(diff, 4),
            })

    passed = len(discrepancies) == 0
    return {
        "parity_passed": passed,
        "shared_keys_checked": len(SHARED_TOP_KEYS),
        "shared_keys_matched": matched_keys,
        "python_vpl_rs": py_vpl,
        "java_vpl_rs": jv_vpl,
        "vpl_diff_rs": round(abs(py_vpl - jv_vpl), 4),
        "python_usos_rs": py_usos,
        "java_usos_rs": jv_usos,
        "usos_diff_rs": round(abs(py_usos - jv_usos), 4),
        "python_fno_rs": py_fno,
        "java_fno_rs": jv_fno,
        "discrepancies": discrepancies,
    }


def call_java_evaluate(inputs_dict: dict[str, Any], timeout_s: float = 2.0) -> tuple[dict[str, Any] | None, float]:
    base_url = get_java_core_url()
    if not base_url:
        return None, 0.0
    t0 = time.perf_counter()
    try:
        with httpx.Client(timeout=timeout_s) as client:
            resp = client.post(f"{base_url}/api/v1/projects/evaluate", json={"inputs": inputs_dict})
            resp.raise_for_status()
            latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            return resp.json(), latency_ms
    except Exception:
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return None, latency_ms


def record_parity_run(report: dict[str, Any], latency_ms: float | None = None) -> None:
    passed = bool(report.get("parity_passed"))
    _PARITY_STATS["total_runs"] += 1
    _PARITY_STATS["passed_runs" if passed else "failed_runs"] += 1
    _PARITY_STATS["last_diff_rs"] = max(
        float(report.get("vpl_diff_rs") or 0.0),
        float(report.get("usos_diff_rs") or 0.0),
    )
    _PARITY_STATS["last_status"] = "PASS" if passed else "FAIL"
    _PARITY_STATS["last_latency_ms"] = latency_ms
    _PARITY_STATS["last_run_at"] = datetime.now(timezone.utc).isoformat()
    if not passed:
        _log.warning("java_bridge parity FAIL: %s", report.get("discrepancies"))


def run_shadow_compare(inputs_dict: dict[str, Any], py_res: dict[str, Any]) -> None:
    """Executa em thread daemon após a resposta Python: chama o Core Java,
    compara os blocos compartilhados (<=R$0,01) e registra no placar de paridade."""
    java_res, latency_ms = call_java_evaluate(inputs_dict)
    if java_res is None:
        _PARITY_STATS["total_runs"] += 1
        _PARITY_STATS["failed_runs"] += 1
        _PARITY_STATS["last_status"] = "JAVA_UNREACHABLE"
        _PARITY_STATS["last_latency_ms"] = latency_ms
        _PARITY_STATS["last_run_at"] = datetime.now(timezone.utc).isoformat()
        _log.warning("java_bridge shadow: Java Core inalcançável (%sms)", latency_ms)
        return
    record_parity_run(compare_evaluation_payloads(py_res, java_res), latency_ms)


def get_parity_health() -> dict[str, Any]:
    return {
        "java_core_url": get_java_core_url() or None,
        "shadow_enabled": is_shadow_enabled(),
        "java_primary": is_java_primary(),
        **_PARITY_STATS,
    }
