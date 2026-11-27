"""
Relatório de paridade do Corpus Strangler Python×Java (FILA-STRAN-01).

Contexto (spec ``docs/AGENDA-PESQUISA-2026-11-26.md`` §FILA-STRAN-01, R42–R43):
a migração do motor financeiro Python → Java segue o padrão *strangler fig* —
o core Java só pode assumir o tráfego ("corte") depois de sustentar, por
7–14 dias consecutivos, **100% de paridade financeira** e **≥99,99% de
paridade geral** sobre um corpus sintético de 5k–20k cenários. É o padrão
GitHub Scientist: as duas implementações rodam em paralelo sobre as mesmas
entradas e cada divergência é classificada e registrada.

Definições do contrato:

- **Paridade financeira**: fração das comparações caso×path monetário
  (``src.parity_metrics.PARITY_MONETARY_PATHS`` — centavos, 2dp HALF_EVEN)
  idênticas entre os motores. Gate: **exatamente 100.0%**.
- **Paridade geral**: fração das comparações caso×path sobre
  ``PARITY_GENERAL_PATHS`` (percentuais, taxas, razões e status textuais —
  TIR/TIRM/payback/ICSD/DSCR/margens/parecer) idênticas. Gate: **≥ 99,99%**.
- **Janela sustentada**: número de dias corridos consecutivos, terminando no
  run mais recente, em que o gate financeiro+geral passou
  (``tests/parity/strangler_history.jsonl``). Gate: **≥ ``MIN_WINDOW_DAYS``**
  (7 — a banda 7–14 da spec; o relatório expõe ``window_target`` 14 para a
  leitura conservadora).

Formato de valor comparado (espelho do lado Java em
``StranglerSupport.formatMetric``):

- ``"1234.56"`` — 2dp HALF_EVEN, ``-0.00`` normaliza para ``0.00``;
- ``"BEYOND_F64"`` — magnitude > 9e12 (sentinela de ``src.parity_metrics``);
- ``"INDEFINIDO"`` — métrica ausente nos dois lados (ex.: TIR indefinida:
  ``null``↔``None`` casa; ``null``↔valor diverge);
- strings textuais (ex.: ``tir_status``) comparam por igualdade literal.

O corpus versionado ``tests/parity/strangler_corpus.jsonl`` traz por linha
``{id, kind, preset_id?, inputs, expected}`` onde ``expected`` cobre os paths
financeiros e gerais produzidos pelo motor Python — a referência golden.

Este módulo é puro (sem I/O fora dos caminhos recebidos) para ser exercitado
por pytest sem o motor.
"""

from __future__ import annotations

import hashlib
import json
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional

from src.money import F64_CENTAVO_LIMIT, quantize_dec, to_decimal
from src.parity_metrics import PARITY_MONETARY_PATHS, extract_path

# ---------------------------------------------------------------------------
# Paths gerais (não-monetários) comparados na paridade geral.
# Percentuais/razões → 2dp HALF_EVEN; strings → igualdade literal.
# ---------------------------------------------------------------------------

PARITY_GENERAL_NUMERIC_PATHS: tuple[str, ...] = (
    "indicadores_viabilidade.tir_interna_6_anos_pct",
    "indicadores_viabilidade.tir_modificada_6_anos_pct",
    "indicadores_viabilidade.tir_projeto_fcff_pct",
    "indicadores_viabilidade.tir_acionista_fcfe_pct",
    "indicadores_viabilidade.payback_descontado_anos",
    "indicadores_viabilidade.payback_descontado_meses",
    "solvencia_bancaria.media_icsd",
    "solvencia_bancaria.media_icsd_cfads",
    "solvencia_bancaria.politica.dscr_minimo_observado",
    "solvencia_bancaria.margem_ebitda_media_pct",
    "solvencia_bancaria.margem_liquida_media_pct",
    "analise_vertical.custos_variaveis_pct_rob[-1]",
    "analise_vertical.custos_fixos_pct_rob[-1]",
    "analise_vertical.margem_contribuicao_pct_rob[-1]",
    "analise_vertical.lucro_operacional_pct_rob[-1]",
)

PARITY_GENERAL_STRING_PATHS: tuple[str, ...] = (
    "indicadores_viabilidade.tir_status",
    "solvencia_bancaria.parecer_solvencia_comite",
    "solvencia_bancaria.politica.aprovado",
)

PARITY_GENERAL_PATHS: tuple[str, ...] = (
    PARITY_GENERAL_NUMERIC_PATHS + PARITY_GENERAL_STRING_PATHS
)

PARITY_STRANGLER_PATHS: tuple[str, ...] = (
    PARITY_MONETARY_PATHS + PARITY_GENERAL_PATHS
)

# Sentinelas compartilhadas com o lado Java (StranglerSupport.formatMetric).
INDEFINIDO = "INDEFINIDO"
BEYOND_F64 = "BEYOND_F64"

# Taxonomia de diffs do relatório (estende DIFF_CLASSES do java_bridge para o
# corpus offline: diffs em paths gerais não-monetários ganham classes próprias).
DIFF_CLASSES: tuple[str, ...] = (
    "tie_drift",
    "sub_centavo_drift",
    "centavo_drift",
    "material_diff",
    "beyond_f64_range",
    "missing_field",
    "indefinido_mismatch",
    "type_mismatch",
    "string_mismatch",
)

# Gate de cutover (spec: 100% financeiro + ≥99,99% geral por 7–14 dias).
FINANCIAL_GATE_PCT = Decimal("100")
GENERAL_GATE_PCT = Decimal("99.99")
MIN_WINDOW_DAYS = 7
WINDOW_TARGET_DAYS = 14


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def format_general_value(value: Any) -> str:
    """Formatação canônica de um valor de path geral.

    ``None`` → ``INDEFINIDO``; numérico → 2dp HALF_EVEN (com sentinelas
    ``BEYOND_F64`` e ``0.00`` normalizado); outros JSON (str/bool) → ``str``.
    Levanta ``ValueError`` em numérico não-finito — o gerador usa isso para
    descartar casos fora do domínio comparável.
    """
    if value is None:
        return INDEFINIDO
    if isinstance(value, bool):
        return str(value).lower()
    if isinstance(value, str):
        return value
    if isinstance(value, (int, float)):
        d = to_decimal(value)
        if not d.is_finite():
            raise ValueError(f"valor não finito {value!r} — fora do domínio comparável")
        if abs(d) > F64_CENTAVO_LIMIT:
            return BEYOND_F64
        d = quantize_dec(d, 2)
        if d == 0:
            return "0.00"
        return format(d, "f")
    raise ValueError(f"tipo não comparável {type(value).__name__} para path geral")


def extract_strangler_metrics(payload: Dict[str, Any]) -> Dict[str, str]:
    """Extrai ``{path: valor}`` de um resultado ``evaluate()`` completo,
    cobrindo os paths financeiros (2dp) e gerais (numérico 2dp + strings)."""
    from src.parity_metrics import format_money

    out: Dict[str, str] = {}
    for p in PARITY_MONETARY_PATHS:
        v = extract_path(payload, p)
        out[p] = INDEFINIDO if v is None else format_money(v)
    for p in PARITY_GENERAL_PATHS:
        v = extract_path(payload, p)
        out[p] = format_general_value(v)
    return out


def classify_diff(expected: str, actual: str, path: str) -> str:
    """Classe da divergência entre dois valores formatados (ver DIFF_CLASSES)."""
    if actual is None:
        return "missing_field"
    if expected == INDEFINIDO or actual == INDEFINIDO:
        return "indefinido_mismatch"
    if expected == BEYOND_F64 or actual == BEYOND_F64:
        return "beyond_f64_range"
    try:
        e = Decimal(expected)
        a = Decimal(actual)
    except InvalidOperation:
        return "string_mismatch"
    diff = abs(e - a)
    if diff == 0:
        return "type_mismatch"  # iguais numericamente mas reprs divergentes
    if max(abs(e), abs(a)) > F64_CENTAVO_LIMIT:
        return "beyond_f64_range"
    if diff <= Decimal("0.015"):
        tie_unit = Decimal("0.005")
        mid = (e + a) / 2
        if mid / tie_unit == (mid / tie_unit).to_integral_value():
            return "tie_drift"
        return "sub_centavo_drift"
    if diff <= Decimal("0.05"):
        return "centavo_drift"
    return "material_diff"


def compare_case(
    case_id: str,
    expected: Mapping[str, str],
    actual: Optional[Mapping[str, str]],
) -> tuple[List[Dict[str, Any]], Dict[str, int], int, int]:
    """Compara um caso: retorna (diffs, taxonomia, matches financeiros, matches gerais).

    Os matches são contados **por path** (semântica do gate: 100%/≥99,99% das
    comparações caso×path idênticas). Caso sem métricas Java (``actual=None``)
    emite um único diff ``"*"`` e zera os matches — todas as comparações do
    caso contam como divergentes no denominador.
    """
    diffs: List[Dict[str, Any]] = []
    taxonomy = {c: 0 for c in DIFF_CLASSES}
    if actual is None:
        diffs.append({"case": case_id, "path": "*", "expected": "*",
                      "actual": None, "class": "missing_field", "gate": "financial"})
        taxonomy["missing_field"] += 1
        return diffs, taxonomy, 0, 0
    fin_ok = gen_ok = 0
    for path, exp in expected.items():
        gate = "financial" if path in PARITY_MONETARY_PATHS else "general"
        act = actual.get(path)
        if act == exp:
            if gate == "financial":
                fin_ok += 1
            else:
                gen_ok += 1
            continue
        klass = classify_diff(exp, act, path)
        diffs.append({"case": case_id, "path": path, "expected": exp,
                      "actual": act, "class": klass, "gate": gate})
        taxonomy[klass] += 1
    return diffs, taxonomy, fin_ok, gen_ok


def build_parity_report(
    *,
    corpus_meta: Mapping[str, Any],
    cases: Iterable[Mapping[str, Any]],
    java_metrics: Mapping[str, Optional[Mapping[str, str]]],
    java_runtime: Mapping[str, Any],
    max_diff_samples: int = 200,
) -> Dict[str, Any]:
    """Agrega o diff Python×Java em um relatório de paridade.

    ``cases`` fornece linhas do corpus (``id``/``kind``/``expected``);
    ``java_metrics`` fornece ``case_id → métricas`` (``None`` = o motor Java
    falhou naquele caso).
    """
    taxonomy = {c: 0 for c in DIFF_CLASSES}
    diffs: List[Dict[str, Any]] = []
    fin_cmp = fin_ok = gen_cmp = gen_ok = 0
    cases_clean = cases_with_diffs = cases_eval_java = 0
    java_errors: List[str] = []
    per_kind: Dict[str, Dict[str, int]] = {}

    for case in cases:
        case_id = case["id"]
        kind = str(case.get("kind", "?"))
        expected = case["expected"]
        pk = per_kind.setdefault(kind, {"cases": 0, "clean": 0, "diffs": 0})
        pk["cases"] += 1
        actual = java_metrics.get(case_id)
        if actual is None:
            java_errors.append(case_id)
        case_diffs, case_tax, c_fin, c_gen = compare_case(case_id, expected, actual)
        n_exp_fin = sum(1 for p in expected if p in PARITY_MONETARY_PATHS)
        n_exp_gen = len(expected) - n_exp_fin
        fin_cmp += n_exp_fin
        gen_cmp += n_exp_gen
        if actual is not None:
            cases_eval_java += 1
            fin_ok += c_fin
            gen_ok += c_gen
        if case_diffs:
            cases_with_diffs += 1
            pk["diffs"] += len(case_diffs)
        else:
            cases_clean += 1
            pk["clean"] += 1
        for c, n in case_tax.items():
            taxonomy[c] += n
        diffs.extend(case_diffs)

    cases_total = cases_eval_java + sum(1 for v in java_metrics.values() if v is None)
    cases_total = max(cases_total, cases_clean + cases_with_diffs)
    fin_pct = (Decimal(fin_ok) * 100 / Decimal(fin_cmp)) if fin_cmp else Decimal("100")
    gen_pct = (Decimal(gen_ok) * 100 / Decimal(gen_cmp)) if gen_cmp else Decimal("100")

    return {
        "corpus": dict(corpus_meta),
        "engines": {
            "python": "src.engine.FinancialViabilityDAG (referência golden)",
            "java": "br.gov.to.desenvolve.fco.engine.FcoCalculationEngineService",
        },
        "java_runtime": dict(java_runtime),
        "cases": {
            "total": cases_total,
            "evaluated_java": cases_eval_java,
            "java_errors": len(java_errors),
            "java_error_ids": java_errors[:50],
            "clean": cases_clean,
            "with_diffs": cases_with_diffs,
        },
        "financial": {
            "comparisons": fin_cmp,
            "matched": fin_ok,
            "parity_pct": str(fin_pct.quantize(Decimal("0.0001"))),
            "gate_pct": str(FINANCIAL_GATE_PCT),
            "gate_passed": fin_pct >= FINANCIAL_GATE_PCT,
        },
        "general": {
            "comparisons": gen_cmp,
            "matched": gen_ok,
            "parity_pct": str(gen_pct.quantize(Decimal("0.0001"))),
            "gate_pct": str(GENERAL_GATE_PCT),
            "gate_passed": gen_pct >= GENERAL_GATE_PCT,
        },
        "diff_taxonomy": taxonomy,
        "diffs": diffs[:max_diff_samples],
        "diffs_total": len(diffs),
        "per_kind": per_kind,
    }


def _run_gate_passed(summary: Mapping[str, Any]) -> bool:
    try:
        return (
            Decimal(str(summary["financial_pct"])) >= FINANCIAL_GATE_PCT
            and Decimal(str(summary["general_pct"])) >= GENERAL_GATE_PCT
        )
    except Exception:
        return False


def load_history(path: Path) -> List[Dict[str, Any]]:
    """Lê o ledger de runs ``strangler_history.jsonl`` (1 resumo por linha)."""
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return out


def append_history(path: Path, entry: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, ensure_ascii=False, sort_keys=True) + "\n")


def consecutive_green_days(history: List[Dict[str, Any]], *, today: Optional[date] = None,
                           window_end_fresh: bool = True) -> int:
    """Dias corridos consecutivos com gate aprovado terminando no run mais recente.

    Cada dia civil conta uma vez (o melhor run do dia). Com
    ``window_end_fresh=True`` a janela só é válida se o último run aprovado é de
    hoje/ontem — evidência sustentada exige recência.
    """
    by_day: Dict[date, bool] = {}
    for e in history:
        d_raw = e.get("date") or str(e.get("run_at", ""))[:10]
        try:
            d = date.fromisoformat(d_raw)
        except (TypeError, ValueError):
            continue
        ok = bool(e.get("gate_passed", _run_gate_passed(e)))
        by_day[d] = by_day.get(d, False) or ok
    if not by_day:
        return 0
    last = max(by_day)
    if today is None:
        today = date.today()
    if window_end_fresh and (today - last).days > 1:
        return 0
    n = 0
    d = last
    while by_day.get(d):
        n += 1
        d -= timedelta(days=1)
    return n


def evaluate_cutover_gate(report: Mapping[str, Any],
                          history: List[Dict[str, Any]],
                          *,
                          min_window_days: int = MIN_WINDOW_DAYS) -> Dict[str, Any]:
    """Avalia o gate de corte do strangler sobre o relatório + histórico."""
    fin = report.get("financial", {})
    gen = report.get("general", {})
    fin_ok = bool(fin.get("gate_passed", _run_gate_passed(
        {"financial_pct": fin.get("parity_pct", "0"), "general_pct": gen.get("parity_pct", "0")})))
    gen_ok = bool(gen.get("gate_passed", Decimal(str(gen.get("parity_pct", "0"))) >= GENERAL_GATE_PCT))
    window = consecutive_green_days(history)
    span = _history_span(history)
    reasons = []
    if not fin_ok:
        reasons.append(
            f"paridade financeira {fin.get('parity_pct')}% < {FINANCIAL_GATE_PCT}% "
            f"({int(fin.get('comparisons', 0)) - int(fin.get('matched', 0))} diffs)")
    if not gen_ok:
        reasons.append(
            f"paridade geral {gen.get('parity_pct')}% < {GENERAL_GATE_PCT}% "
            f"({int(gen.get('comparisons', 0)) - int(gen.get('matched', 0))} diffs)")
    if window < min_window_days:
        reasons.append(
            f"janela sustentada {window}d < {min_window_days}d "
            f"(evidência acumulada de {span['green_days']} dias verdes em {span['runs']} runs)")
    ready = fin_ok and gen_ok and window >= min_window_days
    return {
        "financial_100": fin_ok,
        "general_gte_99_99": gen_ok,
        "window_days_sustained": window,
        "min_window_days": min_window_days,
        "window_target_days": WINDOW_TARGET_DAYS,
        "cutover_ready": ready,
        "reasons": reasons or ["100% financeiro + ≥99,99% geral sustentados — corte elegível"],
        "history_span": span,
    }


def _history_span(history: List[Dict[str, Any]]) -> Dict[str, Any]:
    days = set()
    green = set()
    for e in history:
        d_raw = e.get("date") or str(e.get("run_at", ""))[:10]
        try:
            d = date.fromisoformat(d_raw)
        except (TypeError, ValueError):
            continue
        days.add(d)
        if e.get("gate_passed", _run_gate_passed(e)):
            green.add(d)
    return {
        "runs": len(history),
        "days_covered": len(days),
        "green_days": len(green),
        "first_run": str(min(days)) if days else None,
        "last_run": str(max(days)) if days else None,
    }


def history_entry(report: Mapping[str, Any], *, corpus_sha256: str) -> Dict[str, Any]:
    """Linha do ledger diário de paridade (um resumo por run)."""
    now = datetime.now(timezone.utc)
    fin = report.get("financial", {})
    gen = report.get("general", {})
    return {
        "run_at": now.isoformat(timespec="seconds"),
        "date": str(now.date()),
        "cases": report.get("cases", {}).get("evaluated_java", 0),
        "financial_pct": fin.get("parity_pct", "0"),
        "general_pct": gen.get("parity_pct", "0"),
        "diffs_total": report.get("diffs_total", 0),
        "gate_passed": bool(fin.get("gate_passed")) and bool(gen.get("gate_passed")),
        "corpus_sha256": corpus_sha256,
    }


def render_report_md(report: Mapping[str, Any], gate: Mapping[str, Any]) -> str:
    """Renderiza o relatório de paridade em Markdown (artefato legível)."""
    c = report.get("corpus", {})
    fin = report.get("financial", {})
    gen = report.get("general", {})
    cs = report.get("cases", {})
    tax = report.get("diff_taxonomy", {})
    lines = [
        "# Relatório de Paridade — Corpus Strangler Python×Java",
        "",
        f"- Gerado em: `{report.get('generated_at')}`",
        f"- Corpus: `{c.get('path')}` — {c.get('cases')} casos "
        f"(sha256 `{str(c.get('sha256', ''))[:16]}…`)",
        f"- Kinds: `{json.dumps(c.get('kinds', {}), ensure_ascii=False)}`",
        f"- Java: {report.get('java_runtime', {}).get('mode')} — "
        f"{cs.get('evaluated_java')}/{cs.get('total')} casos avaliados"
        f" ({cs.get('java_errors', 0)} erros de motor)",
        "",
        "## Resultado",
        "",
        "| Métrica | Comparações | Idênticas | Paridade | Gate | Status |",
        "|---|---|---|---|---|---|",
        f"| Financeira (centavos, {len(PARITY_MONETARY_PATHS)} paths/caso) | "
        f"{fin.get('comparisons')} | {fin.get('matched')} | {fin.get('parity_pct')}% | "
        f"{FINANCIAL_GATE_PCT}% | {'PASS' if fin.get('gate_passed') else 'FAIL'} |",
        f"| Geral (taxas/status, {len(PARITY_GENERAL_PATHS)} paths/caso) | "
        f"{gen.get('comparisons')} | {gen.get('matched')} | {gen.get('parity_pct')}% | "
        f"≥{GENERAL_GATE_PCT}% | {'PASS' if gen.get('gate_passed') else 'FAIL'} |",
        "",
        "## Gate de cutover (GitHub Scientist)",
        "",
        f"- Janela sustentada: **{gate.get('window_days_sustained')} dias** "
        f"(mínimo {gate.get('min_window_days')}d, alvo conservador {gate.get('window_target_days')}d)",
        f"- Histórico: {gate.get('history_span', {}).get('runs')} runs / "
        f"{gate.get('history_span', {}).get('green_days')} dias verdes",
        f"- **Corte elegível: {'SIM' if gate.get('cutover_ready') else 'NÃO'}**",
        "",
    ]
    for r in gate.get("reasons", []):
        lines.append(f"  - {r}")
    err_reasons = report.get("java_runtime", {}).get("error_reasons", {})
    if err_reasons:
        lines += ["", "## Erros do motor Java", "", "| Motivo | Casos |", "|---|---|"]
        for reason, n in sorted(err_reasons.items(), key=lambda kv: -kv[1]):
            lines.append(f"| `{reason}` | {n} |")
    lines += [
        "",
        "## Taxonomia de diffs",
        "",
        "| Classe | Ocorrências |",
        "|---|---|",
    ]
    for k in DIFF_CLASSES:
        lines.append(f"| `{k}` | {tax.get(k, 0)} |")
    per_kind = report.get("per_kind", {})
    if per_kind:
        lines += ["", "## Por kind", "", "| Kind | Casos | Limpos | Diffs |", "|---|---|---|---|"]
        for kind, s in per_kind.items():
            lines.append(f"| `{kind}` | {s.get('cases')} | {s.get('clean')} | {s.get('diffs')} |")
    lines += ["", f"Total de diffs: **{report.get('diffs_total')}** "
              f"(amostra de {len(report.get('diffs', []))} abaixo).", ""]
    for d in report.get("diffs", [])[:50]:
        lines.append(
            f"- `{d.get('case')}` `{d.get('path')}` [{d.get('gate')}/{d.get('class')}]: "
            f"esperado `{d.get('expected')}` × java `{d.get('actual')}`")
    lines.append("")
    return "\n".join(lines)


def utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")
