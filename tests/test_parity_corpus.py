"""
Replay do corpus diferencial de paridade (FILA-PARITY-01).

``tests/parity/parity_corpus.jsonl`` é gerado por
``scripts/generate_parity_corpus.py`` (hypothesis ``derandomize`` + casos de
borda explícitos) e contém, para cada linha, os valores monetários de referência
em strings de 2 casas decimais — calculados pelo motor Python com HALF_EVEN
decimal. Este módulo:

1. Reexecuta cada caso no motor Python e confirma que os valores permanecem
   idênticos ao artefato commitado (detector de deriva do motor).
2. Valida a cobertura exigida pelo aceite: ≥8 presets TO, bordas 0.005/0.015,
   inversões de sinal e casos aleatórios hypothesis.
3. Exercita as leis de arredondamento de ``src.money`` (HALF_EVEN sobre a repr
   decimal, nunca ``Decimal(float)``) com propriedades hypothesis.

O gate de paridade cruzada (Java reproduz os mesmos valores) roda em
``backend-java`` — ``ParityCorpusReplayTest`` + propriedades jqwik.
"""

from __future__ import annotations

import dataclasses
import json
import math
from decimal import Decimal
from pathlib import Path

import pytest
from hypothesis import given, settings, strategies as st

from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs
from src.money import MONEY_CTX, q, quantize_dec, to_decimal
from src.parity_metrics import (
    PARITY_MONETARY_PATHS,
    extract_monetary_metrics,
    extract_path,
    format_money,
)

CORPUS_PATH = Path(__file__).parent / "parity" / "parity_corpus.jsonl"
METRICS_PATH = Path(__file__).parent / "parity" / "parity_metrics.json"
MVPS_FIELDS = {f.name for f in dataclasses.fields(MinimumViableProjectInputs)}

REQUIRED_KINDS = {"preset", "boundary_edge", "sign_inversion", "hypothesis_random"}
MIN_PRESETS = 8


def _load_corpus() -> list[dict]:
    lines = [
        json.loads(l) for l in CORPUS_PATH.read_text(encoding="utf-8").splitlines() if l.strip()
    ]
    assert lines, "corpus vazio"
    return lines


CORPUS = _load_corpus()


def _build_inputs(raw: dict) -> MinimumViableProjectInputs:
    inputs = {k: v for k, v in raw.items() if k in MVPS_FIELDS}
    inputs.setdefault("corrigir_bugs_planilha_legada", True)
    return MinimumViableProjectInputs(**inputs)


@pytest.mark.parametrize("case", CORPUS, ids=[c["id"] for c in CORPUS])
def test_corpus_replay_values(case: dict) -> None:
    result = FinancialViabilityDAG(_build_inputs(case["inputs"])).evaluate()
    atual = extract_monetary_metrics(result)
    diffs = {
        p: (atual[p], case["expected"][p])
        for p in PARITY_MONETARY_PATHS
        if atual[p] != case["expected"][p]
    }
    assert not diffs, f"{case['id']}: {diffs}"


def test_corpus_coverage_contract() -> None:
    kinds = {c["kind"] for c in CORPUS}
    assert REQUIRED_KINDS <= kinds
    presets = {c.get("preset_id") for c in CORPUS if c.get("preset_id")}
    assert len(presets) >= MIN_PRESETS
    assert len(CORPUS) >= 50
    esperados = set(CORPUS[0]["expected"].keys())
    assert esperados == set(PARITY_MONETARY_PATHS)
    assert json.loads(METRICS_PATH.read_text())["paths"] == list(PARITY_MONETARY_PATHS)


# ---------------------------------------------------------------------------
# src.money — semântica HALF_EVEN decimal (espelho BigDecimal.setScale)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "x, esperado",
    [
        (2.675, 2.68),   # round(2.675, 2) do builtin daria 2.67 (repr binária)
        (2.685, 2.68),   # empate no 8 (par) → mantém
        (0.005, 0.0),    # empate no 0 (par) → mantém
        (0.015, 0.02),   # empate no 2 (par) → sobe
        (0.025, 0.02),   # empate no 2 (par) → mantém
        (1.005, 1.0),
        (10.005, 10.0),
        (99.995, 100.0),
        (-2.675, -2.68), # simetria de sinal
        (-0.015, -0.02),
        (-0.005, 0.0),
    ],
)
def test_q_half_even_boundaries(x: float, esperado: float) -> None:
    assert q(x, 2) == esperado


def test_q_differs_from_builtin_round_on_binary_repr() -> None:
    # O bug que FILA-PARITY-01 elimina: builtin round opera sobre a repr binária.
    assert round(2.675, 2) == 2.67
    assert q(2.675, 2) == 2.68


def test_to_decimal_nunca_decimal_float() -> None:
    assert to_decimal(0.1) == Decimal("0.1")
    assert to_decimal(2.675) == Decimal("2.675")
    assert to_decimal(2.675) != Decimal(2.675)  # repr binária jamais entra
    assert to_decimal(3) == Decimal("3")
    assert to_decimal("1.005") == Decimal("1.005")
    assert to_decimal(Decimal("7.5")) == Decimal("7.5")


def test_q_nao_finito_propaga() -> None:
    assert math.isnan(q(float("nan"), 2))
    assert q(float("inf"), 2) == float("inf")
    assert q(float("-inf"), 2) == float("-inf")


def test_q_idempotente_e_precisao_dinamica() -> None:
    assert q(q(2.675, 2), 2) == 2.68
    # Valores além da precisão 28 não falham (setScale nunca falha).
    assert q(2.643449567726653e17, 2) == 2.643449567726653e17
    assert q(0.0, 2) == 0.0
    assert q_dec_smoke()


def q_dec_smoke() -> bool:
    return quantize_dec(Decimal("0.005"), 2) == Decimal("0.00") and MONEY_CTX.prec == 28


def test_extract_path_indexado() -> None:
    payload = {"a": {"b": [1, 2, {"c": 5}]}, "lst": [{"v": 1}, {"v": 9}]}
    assert extract_path(payload, "a.b[-1].c") == 5
    assert extract_path(payload, "lst[1].v") == 9
    assert extract_path(payload, "a.b[0]") == 1
    with pytest.raises((KeyError, IndexError)):
        extract_path(payload, "a.b[9].c")


def test_format_money_normaliza_zero_negativo() -> None:
    assert format_money(-0.001) == "0.00"
    assert format_money(2.675) == "2.68"
    assert format_money(-12345.675) == "-12345.68"


@given(st.floats(allow_nan=False, allow_infinity=False, min_value=-1e12, max_value=1e12))
@settings(database=None, deadline=None, max_examples=300)
def test_q_property_empate_par_e_distancia(x: float) -> None:
    """Lei HALF_EVEN: resultado = vizinho 2dp mais próximo; empate vai ao par."""
    out = q(x, 2)
    ref = quantize_dec(Decimal(str(x)), 2)
    assert Decimal(str(out)) == ref
    assert abs(ref - Decimal(str(x))) <= Decimal("0.005")
    assert q(out, 2) == out  # idempotência


@given(st.floats(allow_nan=False, allow_infinity=False, min_value=-1e9, max_value=1e9))
@settings(database=None, deadline=None, max_examples=200)
def test_q_property_simetria_de_sinal(x: float) -> None:
    """HALF_EVEN é simétrico: q(-x) == -q(x)."""
    assert q(-x, 2) == -q(x, 2)
