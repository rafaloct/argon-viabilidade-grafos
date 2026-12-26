"""Bridge de integração Zero-Downtime entre o BFF Python e o Core Java (M71/M72).

Suporta 3 modos controlados por variáveis de ambiente:
1. OFF (default se JAVA_CORE_URL vazio): 100% Python local (`src/engine.py`).
2. SHADOW (`JAVA_CORE_SHADOW_ENABLED=true`): responde pelo Python (<30ms) e
   compara em background com o Java Core (tolerância R$ 0,01), gravando no
   ledger `fco_core.parity_audit_logs`.
3. PRIMARY (`JAVA_EVALUATE_PRIMARY=true` E `JAVA_PARITY_GATE_PASSED=true`):
   usa o Java Core como motor primário com circuit-breaker e fallback
   determinístico automático para o Python local. F04 (motor único): o
   Python `src/engine.py` é o motor canônico; Java só vira primário com o
   gate de paridade do strangler comprovado e declarado na segunda env —
   sem ela, PRIMARY é ignorado (fail-closed) e vale shadow/Python.
"""
from __future__ import annotations

import logging
import os
import time
from datetime import datetime, timezone
from typing import Any

from decimal import Decimal

import httpx

from src import db
from src.money import F64_CENTAVO_LIMIT, to_decimal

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

# Taxonomia de diffs do contrato de paridade (FILA-PARITY-01). Toda discrepância
# carrega ``type`` (estrutural) e, para ``value_diff``, ``rounding_class``:
#   tie_drift         — |diff| ≤ ~1 centavo com um dos lados colado a um empate
#                       .xx5 (ruído de acumulação f64; classe encontrada pelo
#                       corpus no preset mel_abelhas antes do snap de empate)
#   sub_centavo_drift — |diff| ≤ ~1 centavo sem evidência de empate
#   centavo_drift     — 0.01 < |diff| ≤ 0.05
#   material_diff     — |diff| > 0.05 (divergência real de fórmula/contrato)
#   beyond_f64_range  — |valor| > 9e12: centavos não representáveis em double;
#                       o gate 0.00 não se aplica (sentinela BEYOND_F64 do corpus)
#   missing_field     — bloco compartilhado ausente no payload Java
#   type_mismatch     — bloco presente com tipo JSON divergente entre os motores
DIFF_CLASSES = (
    "tie_drift",
    "sub_centavo_drift",
    "centavo_drift",
    "material_diff",
    "beyond_f64_range",
    "missing_field",
    "type_mismatch",
)

_PARITY_STATS: dict[str, Any] = {
    "total_runs": 0,
    "passed_runs": 0,
    "failed_runs": 0,
    "persisted_runs": 0,
    "persist_errors": 0,
    "last_diff_rs": 0.0,
    "last_status": "IDLE",
    "diff_taxonomy": {c: 0 for c in DIFF_CLASSES},
    "last_diffs": [],
}


def get_parity_audit_schema() -> str:
    explicit = os.getenv("PARITY_AUDIT_SCHEMA", "").strip()
    if explicit:
        return explicit
    env_name = (os.getenv("PARITY_ENVIRONMENT") or os.getenv("APP_ENV") or os.getenv("ENVIRONMENT") or "").strip().lower()
    if env_name == "staging":
        return "fco_core_staging"
    return "fco_core"


def get_parity_environment() -> str:
    explicit = (os.getenv("PARITY_ENVIRONMENT") or os.getenv("APP_ENV") or os.getenv("ENVIRONMENT") or "").strip().lower()
    if explicit:
        return explicit[:20]
    return "staging" if get_parity_audit_schema() == "fco_core_staging" else "production"


def get_java_core_url() -> str:
    return os.getenv("JAVA_CORE_URL", "").strip().rstrip("/")


def is_shadow_enabled() -> bool:
    return bool(get_java_core_url()) and os.getenv("JAVA_CORE_SHADOW_ENABLED", "true").lower() == "true"


def is_java_primary() -> bool:
    # F04 motor único: paridade Java×Python reprovada no último registro
    # versionado (tests/parity/strangler_history.jsonl) — PRIMARY exige
    # declaração explícita do gate aprovado, além do pedido de primary.
    return (
        bool(get_java_core_url())
        and os.getenv("JAVA_EVALUATE_PRIMARY", "false").lower() == "true"
        and os.getenv("JAVA_PARITY_GATE_PASSED", "false").lower() == "true"
    )


def _json_type(v: Any) -> str:
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "bool"
    if isinstance(v, dict):
        return "dict"
    if isinstance(v, list):
        return "list"
    if isinstance(v, (int, float)):
        return "number"
    return "str"


def _classify_value_diff(p_val: float, j_val: float, diff: float) -> str:
    """Classe de arredondamento de uma divergência monetária (ver DIFF_CLASSES)."""
    if max(abs(p_val), abs(j_val)) > float(F64_CENTAVO_LIMIT):
        return "beyond_f64_range"
    if diff <= TOLERANCE_RS + 0.005:
        # Valores reportados já vêm quantizados a 2dp: um desacordo de 1 centavo
        # em que a média dos dois lados é um empate .xx5 exato é a assinatura do
        # "tie drift" — os motores arredondaram o mesmo empate para lados
        # opostos (ruído de acumulação float no lado Python).
        tie_unit = Decimal("0.005")
        mid = (to_decimal(p_val) + to_decimal(j_val)) / 2
        if mid / tie_unit == (mid / tie_unit).to_integral_value():
            return "tie_drift"
        return "sub_centavo_drift"
    if diff <= 0.05:
        return "centavo_drift"
    return "material_diff"


def compare_evaluation_payloads(
    py_res: dict[str, Any],
    java_res: dict[str, Any],
    tolerance: float = TOLERANCE_RS,
) -> dict[str, Any]:
    discrepancies: list[dict[str, Any]] = []
    matched_keys = 0
    taxonomy = {c: 0 for c in DIFF_CLASSES}

    for key in SHARED_TOP_KEYS:
        if key not in java_res:
            discrepancies.append({"key": key, "issue": "missing_in_java", "type": "missing_field"})
            taxonomy["missing_field"] += 1
            continue
        matched_keys += 1
        py_t, jv_t = _json_type(py_res.get(key)), _json_type(java_res.get(key))
        if py_t != jv_t:
            discrepancies.append({
                "key": key,
                "issue": "type_mismatch",
                "type": "type_mismatch",
                "python_type": py_t,
                "java_type": jv_t,
            })
            taxonomy["type_mismatch"] += 1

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
            klass = _classify_value_diff(p_val, j_val, diff)
            discrepancies.append({
                "metric": metric,
                "type": "value_diff",
                "rounding_class": klass,
                "python": p_val,
                "java": j_val,
                "diff_rs": round(diff, 4),
            })
            taxonomy[klass] += 1

    passed = len(discrepancies) == 0
    return {
        "parity_passed": passed,
        "shared_keys_checked": len(SHARED_TOP_KEYS),
        "shared_keys_matched": matched_keys,
        "diff_taxonomy": taxonomy,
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
    _PARITY_STATS["last_diffs"] = list(report.get("discrepancies") or [])[:50]
    for klass, n in (report.get("diff_taxonomy") or {}).items():
        if klass in _PARITY_STATS["diff_taxonomy"]:
            _PARITY_STATS["diff_taxonomy"][klass] += int(n)
    if not passed:
        _log.warning("java_bridge parity FAIL: %s", report.get("discrepancies"))


def persist_parity_audit_log(
    report: dict[str, Any],
    *,
    java_latency_ms: float | None = None,
    python_latency_ms: float | None = None,
    canonical_case: str | None = None,
    corrigir_bugs_legado: bool = True,
    project_id: str | None = None,
) -> bool:
    """Persiste um evento de paridade no ledger ``parity_audit_logs`` via ``service_role``.

    Colunas ``vpl_diff_rs`` e ``usos_diff_rs`` são geradas no Postgres e não
    devem ser enviadas no payload de inserção.
    """
    schema = get_parity_audit_schema()
    client = db.get_service_role_client(schema=schema)
    if client is None:
        return False

    row: dict[str, Any] = {
        "environment": get_parity_environment(),
        "canonical_case": (canonical_case or "SHADOW_EVALUATE")[:120],
        "corrigir_bugs_legado": bool(corrigir_bugs_legado),
        "python_vpl_rs": float(report.get("python_vpl_rs") or 0.0),
        "java_vpl_rs": float(report.get("java_vpl_rs") or 0.0),
        "python_usos_rs": float(report.get("python_usos_rs") or 0.0),
        "java_usos_rs": float(report.get("java_usos_rs") or 0.0),
        "python_fno_rs": float(report.get("python_fno_rs") or 0.0),
        "java_fno_rs": float(report.get("java_fno_rs") or 0.0),
        "shared_keys_checked": int(report.get("shared_keys_checked") or 0),
        "shared_keys_matched": int(report.get("shared_keys_matched") or 0),
        "parity_passed": bool(report.get("parity_passed")),
        "discrepancies": report.get("discrepancies") or [],
    }
    if project_id:
        row["project_id"] = project_id
    if java_latency_ms is not None:
        row["java_latency_ms"] = round(float(java_latency_ms), 2)
    if python_latency_ms is not None:
        row["python_latency_ms"] = round(float(python_latency_ms), 2)

    try:
        client.insert("parity_audit_logs", row)
        _PARITY_STATS["persisted_runs"] += 1
        _PARITY_STATS["last_persisted_at"] = datetime.now(timezone.utc).isoformat()
        return True
    except Exception as exc:
        _PARITY_STATS["persist_errors"] += 1
        _log.warning("java_bridge parity_audit_logs insert failed (%s): %s", schema, exc)
        return False
    finally:
        client.close()


def run_shadow_compare(
    inputs_dict: dict[str, Any],
    py_res: dict[str, Any],
    *,
    canonical_case: str | None = None,
    corrigir_bugs_legado: bool = True,
    python_latency_ms: float | None = None,
    project_id: str | None = None,
) -> None:
    """Executa em thread daemon após a resposta Python: chama o Core Java,
    compara os blocos compartilhados (<=R$0,01), atualiza o placar e persiste em ``parity_audit_logs``."""
    java_res, latency_ms = call_java_evaluate(inputs_dict)
    if java_res is None:
        _PARITY_STATS["total_runs"] += 1
        _PARITY_STATS["failed_runs"] += 1
        _PARITY_STATS["last_status"] = "JAVA_UNREACHABLE"
        _PARITY_STATS["last_latency_ms"] = latency_ms
        _PARITY_STATS["last_run_at"] = datetime.now(timezone.utc).isoformat()
        _log.warning("java_bridge shadow: Java Core inalcançável (%sms)", latency_ms)
        return
    report = compare_evaluation_payloads(py_res, java_res)
    record_parity_run(report, latency_ms)
    persist_parity_audit_log(
        report,
        java_latency_ms=latency_ms,
        python_latency_ms=python_latency_ms,
        canonical_case=canonical_case or str(inputs_dict.get("razao_social") or "SHADOW_EVALUATE"),
        corrigir_bugs_legado=corrigir_bugs_legado,
        project_id=project_id,
    )


def get_parity_health() -> dict[str, Any]:
    return {
        "java_core_url": get_java_core_url() or None,
        "shadow_enabled": is_shadow_enabled(),
        "java_primary": is_java_primary(),
        "audit_schema": get_parity_audit_schema(),
        "audit_environment": get_parity_environment(),
        **_PARITY_STATS,
    }
