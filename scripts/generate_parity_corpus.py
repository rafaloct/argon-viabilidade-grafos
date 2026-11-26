"""
Gerador do corpus diferencial de paridade Python <-> Java (FILA-PARITY-01).

Emite dois artefatos commitáveis em ``tests/parity/``:

- ``parity_corpus.jsonl`` — um caso por linha:
  ``{"id", "kind", "preset_id"?, "inputs": {...}, "expected": {path: "v.2dp"}}``.
  ``expected`` é produzido pelo motor Python (``FinancialViabilityDAG``) com os
  helpers HALF_EVEN de ``src.money`` — é a referência que o core Java deve
  reproduzir centavo a centavo (aceite: diferença 0.00).
- ``parity_metrics.json`` — a lista canônica de paths monetários comparados
  (``src.parity_metrics.PARITY_MONETARY_PATHS``), lida pelo replay Java.

Cobertura (spec docs/AGENDA-PESQUISA-2026-11-26.md §FILA-PARITY-01):
- ``preset``           : os 10 presets TO (superset dos 8 exigidos).
- ``boundary_edge``    : magnitudes construídas para produzir fronteiras de
  arredondamento .xx5/.xx05 — 0.005, 0.015, 0.025, 1.005, 2.675 (o caso clássico
  em que ``round(float)`` diverge do decimal HALF_EVEN), capacidades que geram
  dízimas, alíquotas e tarifas em meio-centavo, prazos extremos.
- ``sign_inversion``   : VPL/lucro negativos, TMA negativa, giro negativo,
  financiamento 0%/100%, subproduto zerado — inversões de sinal nas saídas.
- ``hypothesis_random``: mutações aleatórias dos presets via hypothesis com
  ``derandomize=True`` (geração determinística/reprodutível).

Uso: ``python scripts/generate_parity_corpus.py`` (imprime resumo e diffs).
"""

from __future__ import annotations

import dataclasses
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs  # noqa: E402
from src.parity_metrics import PARITY_MONETARY_PATHS, extract_monetary_metrics  # noqa: E402
from src.presets_to import PRESETS_TO  # noqa: E402

CORPUS_DIR = REPO_ROOT / "tests" / "parity"
CORPUS_PATH = CORPUS_DIR / "parity_corpus.jsonl"
METRICS_PATH = CORPUS_DIR / "parity_metrics.json"

MVPS_FIELDS = {f.name for f in dataclasses.fields(MinimumViableProjectInputs)}
N_RANDOM_CASES = 24

# Parâmetros da planilha legada (preset charque) usados como base das mutações.
_BASE_PRESET_ID = "charque_bovino"


def _preset(preset_id: str) -> Dict[str, Any]:
    for p in PRESETS_TO:
        if p["id"] == preset_id:
            return p
    raise KeyError(preset_id)


def _mutated(base_id: str, case_id: str, kind: str, **overrides: Any) -> Dict[str, Any]:
    inputs = dict(_preset(base_id)["inputs"])
    inputs.update(overrides)
    return {"id": case_id, "kind": kind, "inputs": inputs}


def _preset_cases() -> List[Dict[str, Any]]:
    return [
        {"id": f"preset_{p['id']}", "kind": "preset", "preset_id": p["id"], "inputs": dict(p["inputs"])}
        for p in PRESETS_TO
    ]


def _boundary_edge_cases() -> List[Dict[str, Any]]:
    cases: List[Dict[str, Any]] = []
    # Preços em meio-centavo / centavos quebrados — fronteiras HALF_EVEN clássicas.
    for tag, price in (
        ("p0005", 0.005), ("p0015", 0.015), ("p0025", 0.025), ("p0045", 0.045),
        ("p1005", 1.005), ("p2675", 2.675), ("p10005", 10.005), ("p12345", 12.345),
        ("p99995", 99.995),
    ):
        cases.append(_mutated(_BASE_PRESET_ID, f"edge_preco_{tag}", "boundary_edge",
                              preco_venda_principal_kg=price))
    # Coeficientes técnicos em milésimos que geram produtos em fronteira .xx5.
    for tag, coef in (("c0335", 0.335), ("c1005", 1.005), ("c0125", 0.125), ("c0005", 0.005)):
        cases.append(_mutated(_BASE_PRESET_ID, f"edge_coef_mp_{tag}", "boundary_edge",
                              coef_materia_prima_por_kg=coef))
    # Capacidades que produzem dízimas nos rateios diários/mensais.
    for cap in (1.0, 3.0, 7.0, 999.0, 1001.0, 3333.0):
        cases.append(_mutated(_BASE_PRESET_ID, f"edge_capacidade_{int(cap)}", "boundary_edge",
                              capacidade_instalada_anual_kg=cap))
    # Tarifa de energia e alíquotas em fronteira.
    cases.append(_mutated(_BASE_PRESET_ID, "edge_tarifa_0665", "boundary_edge", tarifa_energia_kwh=0.665))
    cases.append(_mutated(_BASE_PRESET_ID, "edge_aliquota_icms_0005", "boundary_edge",
                          aliquota_icms_vendas=0.005))
    cases.append(_mutated(_BASE_PRESET_ID, "edge_aliquota_pis_0015", "boundary_edge",
                          aliquota_pis_cofins_vendas=0.015))
    # Prazos nos extremos do domínio (0 e teto 3650 dias).
    cases.append(_mutated(_BASE_PRESET_ID, "edge_prazos_zero", "boundary_edge",
                          prazo_medio_vendas_dias=0.0, prazo_estoque_mp_dias=0.0,
                          prazo_estoque_ms_dias=0.0, prazo_estoque_pa_dias=0.0,
                          prazo_caixa_minimo_dias=0.0, prazo_fornecedores_dias=0.0))
    cases.append(_mutated(_BASE_PRESET_ID, "edge_prazos_teto", "boundary_edge",
                          prazo_medio_vendas_dias=3650.0, prazo_estoque_mp_dias=3650.0,
                          prazo_estoque_ms_dias=3650.0, prazo_estoque_pa_dias=3650.0,
                          prazo_caixa_minimo_dias=3650.0, prazo_fornecedores_dias=3650.0))
    # Curvas de ocupação com rampa anômala (dízimas de rateio).
    cases.append(_mutated(_BASE_PRESET_ID, "edge_curva_tercos", "boundary_edge",
                          curva_ocupacao_capacidade=[1 / 3, 2 / 3, 1.0, 1 / 6, 5 / 6, 0.5]))
    return cases


def _sign_inversion_cases() -> List[Dict[str, Any]]:
    return [
        # Prejuízo profundo: capacidade mínima + folha pesada → VPL/lucro negativos.
        _mutated(_BASE_PRESET_ID, "sign_prejuizo_profundo", "sign_inversion",
                 capacidade_instalada_anual_kg=10.0, folha_direta_anual_rs=9_000_000.0,
                 folha_indireta_anual_rs=3_000_000.0),
        # Margem apertada: preço abaixo do custo → lucro líquido negativo nos 6 anos.
        _mutated(_BASE_PRESET_ID, "sign_preco_abaixo_custo", "sign_inversion",
                 preco_venda_principal_kg=0.50, preco_materia_prima_kg=2.00,
                 coef_materia_prima_por_kg=1.2),
        # TMA negativa (domínio permite > -1): inverte o sinal do desconto.
        _mutated(_BASE_PRESET_ID, "sign_tma_negativa", "sign_inversion", tma_desconto_anual=-0.30),
        _mutated(_BASE_PRESET_ID, "sign_tma_negativa_min", "sign_inversion", tma_desconto_anual=-0.99),
        # Sem financiamento e sem giro de terceiros: fontes = recursos próprios.
        _mutated(_BASE_PRESET_ID, "sign_sem_fomento", "sign_inversion",
                 pct_financiamento_fomento=0.0, pct_capital_giro_associado=0.0,
                 taxa_elaboracao_projeto_pct_fin=0.0),
        # Financiamento integral do investimento.
        _mutated(_BASE_PRESET_ID, "sign_fomento_total", "sign_inversion",
                 pct_financiamento_fomento=1.0),
        # Subproduto zerado: elimina receita secundária (inversão de sinal da série).
        _mutated(_BASE_PRESET_ID, "sign_sem_subproduto", "sign_inversion",
                 preco_venda_subproduto_kg=0.0, coef_mat_secundario_por_kg=0.0),
        # Terreno totalmente realizado: split realizado/a_realizar saturado.
        _mutated(_BASE_PRESET_ID, "sign_terreno_zero", "sign_inversion", terreno_realizado_rs=0.0),
        # Curva com primeiro ano zero: receita zera no ano 1 (sinal do fluxo).
        _mutated(_BASE_PRESET_ID, "sign_curva_ano1_zero", "sign_inversion",
                 curva_ocupacao_capacidade=[0.0, 0.2, 0.4, 0.6, 0.8, 1.0]),
        # Estoque mínimo negativo indireto: prazo de fornecedores > recebimento
        # (giro de terceiros supera necessidades → capital de giro próprio negativo).
        _mutated(_BASE_PRESET_ID, "sign_giro_negativo", "sign_inversion",
                 prazo_fornecedores_dias=3650.0, prazo_estoque_mp_dias=0.0,
                 prazo_estoque_pa_dias=0.0, prazo_medio_vendas_dias=0.0),
    ]


def _hypothesis_random_cases(n: int = N_RANDOM_CASES) -> List[Dict[str, Any]]:
    from hypothesis import given, settings, strategies as st

    @st.composite
    def _mutated_preset(draw) -> Dict[str, Any]:
        preset = draw(st.sampled_from(PRESETS_TO))
        inputs = dict(preset["inputs"])
        inputs.update({
            "preco_venda_principal_kg": draw(st.floats(0.001, 500.0)),
            "preco_venda_subproduto_kg": draw(st.floats(0.0, 100.0)),
            "coef_materia_prima_por_kg": draw(st.floats(0.0005, 3.0)),
            "preco_materia_prima_kg": draw(st.floats(0.001, 100.0)),
            "capacidade_instalada_anual_kg": draw(st.floats(1.0, 2_000_000.0)),
            "tma_desconto_anual": draw(st.floats(-0.5, 0.6)),
            "encargos_sociais_pct": draw(st.floats(0.0, 1.0)),
            "aliquota_icms_vendas": draw(st.floats(0.0, 0.35)),
            "aliquota_pis_cofins_vendas": draw(st.floats(0.0, 0.0925)),
            "pct_financiamento_fomento": draw(st.floats(0.0, 1.0)),
            "pct_capital_giro_associado": draw(st.floats(0.0, 2.0)),
            "pct_vendas_a_prazo": draw(st.floats(0.0, 1.0)),
            "taxa_juros_anual_pos_carencia": draw(st.floats(0.0, 0.30)),
            "tarifa_energia_kwh": draw(st.floats(0.01, 5.0)),
            "curva_ocupacao_capacidade": draw(st.lists(
                st.floats(0.0, 1.0), min_size=6, max_size=6)),
        })
        return {"preset_id": preset["id"], "inputs": inputs}

    cases: List[Dict[str, Any]] = []

    @given(case=_mutated_preset())
    @settings(derandomize=True, database=None, max_examples=n, deadline=None)
    def _collect(case: Dict[str, Any]) -> None:
        cases.append(case)

    _collect()
    return [
        {"id": f"random_{i:02d}_{c['preset_id']}", "kind": "hypothesis_random",
         "preset_id": c["preset_id"], "inputs": c["inputs"]}
        for i, c in enumerate(cases)
    ]


def _clean_inputs(inputs: Dict[str, Any]) -> Dict[str, Any]:
    """Restringe aos campos MVPS e fixa o modo corrigido (paridade nominal)."""
    out = {k: v for k, v in inputs.items() if k in MVPS_FIELDS}
    out["corrigir_bugs_planilha_legada"] = True
    return out


def main() -> int:
    cases = _preset_cases() + _boundary_edge_cases() + _sign_inversion_cases() + _hypothesis_random_cases()

    CORPUS_DIR.mkdir(parents=True, exist_ok=True)
    lines: List[Dict[str, Any]] = []
    skipped: List[str] = []
    for case in cases:
        inputs = _clean_inputs(case["inputs"])
        try:
            mvps = MinimumViableProjectInputs(**inputs)
            mvps.validate()
            result = FinancialViabilityDAG(mvps).evaluate()
        except Exception as exc:  # caso fora de domínio — não entra no corpus
            skipped.append(f"{case['id']}: {exc}")
            continue
        entry = {"id": case["id"], "kind": case["kind"], "inputs": inputs,
                 "expected": extract_monetary_metrics(result)}
        if case.get("preset_id"):
            entry["preset_id"] = case["preset_id"]
        lines.append(entry)

    with CORPUS_PATH.open("w", encoding="utf-8") as fh:
        for entry in lines:
            fh.write(json.dumps(entry, ensure_ascii=False, sort_keys=True) + "\n")
    with METRICS_PATH.open("w", encoding="utf-8") as fh:
        json.dump({"paths": list(PARITY_MONETARY_PATHS)}, fh, ensure_ascii=False, indent=2)
        fh.write("\n")

    kinds: Dict[str, int] = {}
    presets = set()
    for entry in lines:
        kinds[entry["kind"]] = kinds.get(entry["kind"], 0) + 1
        if entry.get("preset_id"):
            presets.add(entry["preset_id"])
    print(f"corpus: {len(lines)} casos -> {CORPUS_PATH.relative_to(REPO_ROOT)}")
    print(f"kinds: {kinds} | presets cobertos: {len(presets)}")
    print(f"paths/caso: {len(PARITY_MONETARY_PATHS)} | checagens/caso×path: {len(lines) * len(PARITY_MONETARY_PATHS)}")
    for s in skipped:
        print(f"SKIP {s}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
