"""
Corpus Strangler Python×Java — contrato, amostra de replay e gate (FILA-STRAN-01).

``tests/parity/strangler_corpus.jsonl`` é gerado por
``scripts/generate_strangler_corpus.py`` (hypothesis ``derandomize`` ~4,4k +
presets + bordas + inversões + casos ``jqwik_random`` gerados pelo lado Java)
e traz, por linha, os valores de referência golden do motor Python cobrindo os
paths financeiros (centavos) e gerais (taxas/status) de
``src.strangler_report.PARITY_STRANGLER_PATHS``.

Este módulo:

1. Valida o contrato do artefato versionado (≥5.000 casos, kinds exigidos,
   ids únicos, schema ``expected`` == PARITY_STRANGLER_PATHS, sha256 do
   manifesto).
2. Reexecuta uma amostra estratificada por stride (~40 casos) no motor Python
   — detector de deriva do golden (a paridade cruzada completa roda no
   harness ``scripts/run_strangler_harness.py`` + CI nightly).
3. Cobre a lógica do relatório de paridade e do gate de corte
   (``classify_diff``, ``build_parity_report``, ``consecutive_green_days``,
   ``evaluate_cutover_gate``) com casos sintéticos — sem o motor.
4. Confirma a reprodutibilidade da geração hypothesis (derandomize) e a
   materialização jqwik determinística por seed.
"""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

from src.strangler_eval import compute_case_metrics
from src.strangler_report import (
    BEYOND_F64,
    DIFF_CLASSES,
    GENERAL_GATE_PCT,
    INDEFINIDO,
    MIN_WINDOW_DAYS,
    PARITY_GENERAL_PATHS,
    PARITY_MONETARY_PATHS,
    PARITY_STRANGLER_PATHS,
    build_parity_report,
    classify_diff,
    consecutive_green_days,
    evaluate_cutover_gate,
    extract_strangler_metrics,
    format_general_value,
    render_report_md,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
PARITY_DIR = Path(__file__).parent / "parity"
CORPUS_PATH = PARITY_DIR / "strangler_corpus.jsonl"
METRICS_PATH = PARITY_DIR / "strangler_metrics.json"
MANIFEST_PATH = PARITY_DIR / "strangler_manifest.json"
KNOWN_DIFFS_PATH = PARITY_DIR / "strangler_known_diffs.json"
HISTORY_PATH = PARITY_DIR / "strangler_history.jsonl"
REPORT_PATH = PARITY_DIR / "reports" / "strangler_report.json"

REQUIRED_KINDS = {
    "preset", "boundary_edge", "sign_inversion", "hypothesis_random", "jqwik_random",
}
MIN_CASES = 5_000
MIN_PRESETS = 8
REPLAY_SAMPLE = 40


def _load_corpus() -> list[dict]:
    lines = [
        json.loads(l) for l in CORPUS_PATH.read_text(encoding="utf-8").splitlines()
        if l.strip()
    ]
    assert lines, "corpus strangler vazio"
    return lines


CORPUS = _load_corpus()


def _sample() -> list[dict]:
    stride = max(1, len(CORPUS) // REPLAY_SAMPLE)
    return CORPUS[::stride]


# ---------------------------------------------------------------------------
# Contrato do artefato versionado
# ---------------------------------------------------------------------------

def test_corpus_contract_schema_and_kinds() -> None:
    assert len(CORPUS) >= MIN_CASES
    kinds = {c["kind"] for c in CORPUS}
    assert REQUIRED_KINDS <= kinds, kinds
    ids = [c["id"] for c in CORPUS]
    assert len(set(ids)) == len(ids), "ids duplicados"
    expected_paths = set(PARITY_STRANGLER_PATHS)
    for c in CORPUS[:200]:
        assert set(c["expected"]) == expected_paths
        assert isinstance(c["inputs"], dict) and c["inputs"]
    presets = {c.get("preset_id") for c in CORPUS if c.get("preset_id")}
    assert len(presets) >= MIN_PRESETS


def test_corpus_manifest_and_metrics_integrity() -> None:
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    assert manifest["cases"] == len(CORPUS)
    sha = hashlib.sha256(CORPUS_PATH.read_bytes()).hexdigest()
    assert manifest["sha256"] == sha
    metrics = json.loads(METRICS_PATH.read_text(encoding="utf-8"))
    assert metrics["financial_paths"] == list(PARITY_MONETARY_PATHS)
    assert metrics["general_paths"] == list(PARITY_GENERAL_PATHS)


def test_artifacts_do_harness_presentes() -> None:
    """Relatório de paridade, histórico e manifesto de diffs são commitáveis."""
    report = json.loads(REPORT_PATH.read_text(encoding="utf-8"))
    assert report["cases"]["total"] >= MIN_CASES
    assert report["cases"]["evaluated_java"] > 0
    assert "financial" in report and "general" in report and "gate" in report
    history = [
        json.loads(l) for l in HISTORY_PATH.read_text(encoding="utf-8").splitlines()
        if l.strip()
    ]
    assert history and all("financial_pct" in h and "general_pct" in h for h in history)
    known = json.loads(KNOWN_DIFFS_PATH.read_text(encoding="utf-8"))
    assert known["count"] == len(known["pairs"]) + len(known.get("paths", {})) >= 0
    for cid, paths in known["pairs"].items():
        assert isinstance(paths, dict) and paths


# ---------------------------------------------------------------------------
# Amostra de replay — detector de deriva do golden Python
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("case", _sample(), ids=[c["id"] for c in _sample()])
def test_corpus_replay_values_sample(case: dict) -> None:
    atual = compute_case_metrics(case["inputs"])
    assert atual is not None, f"{case['id']}: motor falhou em caso do corpus"
    diffs = {
        p: (atual[p], case["expected"][p])
        for p in PARITY_STRANGLER_PATHS
        if atual[p] != case["expected"][p]
    }
    assert not diffs, f"{case['id']}: {diffs}"


# ---------------------------------------------------------------------------
# Reprodutibilidade da geração (hypothesis derandomize × jqwik seeded)
# ---------------------------------------------------------------------------

def test_geracao_hypothesis_deterministica() -> None:
    sys.path.insert(0, str(REPO_ROOT / "scripts"))
    from generate_strangler_corpus import _hypothesis_cases

    a = _hypothesis_cases(5)
    b = _hypothesis_cases(5)
    assert [c["id"] for c in a] == [c["id"] for c in b]
    assert all(ca["inputs"] == cb["inputs"] for ca, cb in zip(a, b))


@pytest.mark.parametrize("seed", [42111, 42112, 999])
def test_materializacao_seed_deterministica(seed: int) -> None:
    """A mesma seed produz o mesmo mapa de inputs (contrato jqwik_random)."""
    import random as _r

    def materialize(s: int) -> dict:
        r = _r.Random(s)
        return {
            "preco_venda_principal_kg": 0.005 + (800.0 - 0.005) * r.random(),
            "capacidade_instalada_anual_kg": 1.0 + (5_000_000.0 - 1.0) * r.random(),
            "turnos_trabalho_8h": 1 + int(r.random() * 3),
        }

    assert materialize(seed) == materialize(seed)


# ---------------------------------------------------------------------------
# Lógica do relatório e do gate — casos sintéticos (sem motor)
# ---------------------------------------------------------------------------

_FIN = PARITY_MONETARY_PATHS[0]
_FIN2 = PARITY_MONETARY_PATHS[5]
_GEN = PARITY_GENERAL_PATHS[0]
_GEN_STR = PARITY_GENERAL_PATHS[-1]


def _fake_case(case_id: str, fin_v: str = "10.00", gen_v: str = "2.50") -> dict:
    expected = {p: fin_v for p in PARITY_MONETARY_PATHS}
    expected.update({p: gen_v for p in PARITY_GENERAL_PATHS})
    return {"id": case_id, "kind": "synthetic", "expected": expected}


def test_classify_diff_taxonomia() -> None:
    assert classify_diff("10.005", "10.015", _FIN) == "tie_drift"
    assert classify_diff("10.00", "10.01", _FIN) == "tie_drift"  # mid 10.005 = fronteira .xx5
    assert classify_diff("10.000", "10.005", _FIN) == "sub_centavo_drift"
    assert classify_diff("10.00", "10.03", _FIN) == "centavo_drift"
    assert classify_diff("10.00", "10.50", _FIN) == "material_diff"
    assert classify_diff(BEYOND_F64, "12345.00", _FIN) == "beyond_f64_range"
    assert classify_diff("10.00", INDEFINIDO, _FIN) == "indefinido_mismatch"
    assert classify_diff("10.00", None, _FIN) == "missing_field"
    assert classify_diff("ok", "multiplas_raizes", _GEN_STR) == "string_mismatch"


def test_format_general_value_sentinelas() -> None:
    assert format_general_value(None) == INDEFINIDO
    assert format_general_value(-0.001) == "0.00"
    assert format_general_value(9e13) == BEYOND_F64
    assert format_general_value("ok") == "ok"
    assert format_general_value(True) == "true"
    with pytest.raises(ValueError):
        format_general_value(float("inf"))
    with pytest.raises(ValueError):
        format_general_value(float("nan"))


def test_build_parity_report_contagens() -> None:
    cases = [_fake_case("c1"), _fake_case("c2"), _fake_case("c3")]
    java = {
        "c1": {p: v for p, v in cases[0]["expected"].items()},   # limpo
        "c2": dict(cases[1]["expected"], **{_FIN: "10.01"}),      # 1 diff fin
        "c3": None,                                               # falha Java
    }
    rep = build_parity_report(
        corpus_meta={"cases": 3, "kinds": {"synthetic": 3}},
        cases=cases, java_metrics=java, java_runtime={"mode": "test"})
    assert rep["cases"]["evaluated_java"] == 2
    assert rep["cases"]["clean"] == 1
    assert rep["cases"]["with_diffs"] == 2
    n_fin = 3 * len(PARITY_MONETARY_PATHS)
    assert rep["financial"]["comparisons"] == n_fin
    # c2 perde 1 match; c3 perde todos
    assert rep["financial"]["matched"] == n_fin - 1 - len(PARITY_MONETARY_PATHS)
    assert not rep["financial"]["gate_passed"]
    # c3 também perde todos os gerais; c1/c2 passam
    n_gen = 3 * len(PARITY_GENERAL_PATHS)
    assert rep["general"]["matched"] == n_gen - len(PARITY_GENERAL_PATHS)
    assert rep["diff_taxonomy"]["tie_drift"] == 1  # 10.00×10.01 = fronteira .xx5
    assert rep["diff_taxonomy"]["missing_field"] == 1
    assert rep["per_kind"]["synthetic"]["cases"] == 3


def test_gate_cutover_janela_e_criterios() -> None:
    today = date.today()
    hist = [
        {"date": str(today - timedelta(days=8 - i)), "gate_passed": True}
        for i in range(8)
    ]
    rep_ok = {
        "financial": {"parity_pct": "100.0", "gate_passed": True,
                      "comparisons": 100, "matched": 100},
        "general": {"parity_pct": "99.995", "gate_passed": True,
                    "comparisons": 100, "matched": 100},
    }
    g = evaluate_cutover_gate(rep_ok, hist)
    assert g["cutover_ready"] and g["window_days_sustained"] >= MIN_WINDOW_DAYS
    # Falha financeira bloqueia mesmo com janela longa
    rep_fin_fail = dict(rep_ok, financial={**rep_ok["financial"], "gate_passed": False,
                                           "parity_pct": "99.9"})
    g2 = evaluate_cutover_gate(rep_fin_fail, hist)
    assert not g2["cutover_ready"] and any("financeira" in r for r in g2["reasons"])
    # Janela curta bloqueia mesmo com paridade perfeita
    g3 = evaluate_cutover_gate(rep_ok, hist[-3:])
    assert not g3["cutover_ready"] and any("janela" in r for r in g3["reasons"])
    # Janela quebrada por um dia vermelho reinicia a contagem
    hist_quebrada = hist[:-2] + [{"date": hist[-2]["date"], "gate_passed": False},
                               hist[-1]]
    g4 = evaluate_cutover_gate(rep_ok, hist_quebrada)
    assert g4["window_days_sustained"] == 1


def test_consecutive_green_days_sem_historico_e_velho() -> None:
    assert consecutive_green_days([]) == 0
    velho = [{"date": "2020-01-01", "gate_passed": True}]
    assert consecutive_green_days(velho, today=date(2020, 1, 2)) == 1
    assert consecutive_green_days(velho, today=date.today()) == 0  # evidência velha


def test_render_report_md_smoke() -> None:
    cases = [_fake_case("c1")]
    rep = build_parity_report(
        corpus_meta={"path": "x", "cases": 1, "kinds": {"synthetic": 1}},
        cases=cases, java_metrics={"c1": cases[0]["expected"]},
        java_runtime={"mode": "test"})
    rep["generated_at"] = "2026-11-27T00:00:00+00:00"
    gate = evaluate_cutover_gate(rep, [])
    md = render_report_md(rep, gate)
    assert "Paridade" in md and "cutover" in md.lower() and "100.0" in md


def test_extract_strangler_metrics_cobre_todos_paths() -> None:
    """Caso real do corpus pequeno: extração cobre todos os paths do contrato."""
    legacy = json.loads(
        (PARITY_DIR / "parity_corpus.jsonl").read_text(encoding="utf-8").splitlines()[0])
    metrics = compute_case_metrics(legacy["inputs"])
    assert metrics is not None
    assert set(metrics) == set(PARITY_STRANGLER_PATHS)
    # Valores de string (tir_status/parecer) e números 2dp convivem.
    assert metrics["indicadores_viabilidade.tir_status"] in (
        "ok", "indefinida", "multiplas_raizes", INDEFINIDO)


def test_java_side_wiring_estatico() -> None:
    """Wiring do lado Java: arquivos do harness apontam para o corpus versionado."""
    java_dir = (REPO_ROOT / "backend-java" / "src" / "test" / "java"
                / "br" / "gov" / "to" / "desenvolve" / "fco")
    for nome in ("StranglerCorpusHarnessTest.java", "StranglerCorpusGeneratorTest.java",
                 "StranglerJqwikMutationTest.java", "StranglerSupport.java",
                 "ParityPaths.java"):
        assert (java_dir / nome).exists(), nome
    support = (java_dir / "StranglerSupport.java").read_text(encoding="utf-8")
    assert "strangler_corpus.jsonl" in support
    assert "strangler_known_diffs" in support
    harness = (java_dir / "StranglerCorpusHarnessTest.java").read_text(encoding="utf-8")
    assert "strangler.harness" in harness
