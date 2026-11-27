#!/usr/bin/env python3
"""Gerador do Corpus Strangler Python×Java — 5k+ cenários (FILA-STRAN-01).

Expande o golden master do Charque (``tests/parity/parity_corpus.jsonl``, 69
casos do FILA-PARITY-01) para um corpus sintético de ≥5.000 cenários no padrão
GitHub Scientist (``docs/AGENDA-PESQUISA-2026-11-26.md`` §FILA-STRAN-01).

Emite artefatos commitáveis em ``tests/parity/``:

- ``strangler_corpus.jsonl`` — um caso por linha:
  ``{"id", "kind", "preset_id"?, "inputs": {...}, "expected": {path: "v.2dp"}}``.
  ``expected`` cobre os paths financeiros (centavos) e gerais (taxas/status)
  de ``src.strangler_report.PARITY_STRANGLER_PATHS``, produzidos pelo motor
  Python — a referência golden que o core Java deve reproduzir.
- ``strangler_metrics.json`` — a lista canônica de paths comparados e seu
  gate (``financial`` × ``general``), lida pelo replay Java e pelo harness.
- ``strangler_manifest.json`` — contagem por kind, sha256 do corpus e metadados
  de geração (ancoragem de integridade do artefato versionado).

Camadas do corpus:

- ``preset``            : os 10 presets TO.
- ``boundary_edge``     : fronteiras de arredondamento (.xx5/dízimas/extremos).
- ``sign_inversion``    : VPL/lucro negativos, TMA<0, giro negativo, 0%/100% fin.
- ``hypothesis_random`` : mutações aleatórias dos presets via hypothesis
  ``derandomize`` (determinístico), ~4.400 casos em espaço ampliado (CAPEX,
  folha, prazos, alíquotas, curvas 2–8 anos e opt-ins de regime/métodos).
- ``jqwik_random``      : mutações geradas pelo lado Java via jqwik seeded
  (``StranglerCorpusGeneratorTest``), mescladas de
  ``--jqwik-file`` (backend-java/target/strangler_jqwik_cases.jsonl) com
  ``expected`` computado pelo motor Python como os demais.

Uso:

    python3 scripts/generate_strangler_corpus.py \
        --jqwik-file backend-java/target/strangler_jqwik_cases.jsonl \
        --workers 4
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any, Dict, List, Optional

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from src.strangler_eval import compute_case_metrics  # noqa: E402
from src.strangler_report import (  # noqa: E402
    PARITY_GENERAL_PATHS,
    PARITY_MONETARY_PATHS,
    sha256_file,
)

# Reuso dos construtores do corpus FILA-PARITY-01 (mesmos presets/bordas/sinais).
from scripts.generate_parity_corpus import (  # noqa: E402
    _boundary_edge_cases,
    _preset_cases,
    _sign_inversion_cases,
)

CORPUS_DIR = REPO_ROOT / "tests" / "parity"
CORPUS_PATH = CORPUS_DIR / "strangler_corpus.jsonl"
METRICS_PATH = CORPUS_DIR / "strangler_metrics.json"
MANIFEST_PATH = CORPUS_DIR / "strangler_manifest.json"

GENERATOR_VERSION = "strangler-corpus/1.0"
N_HYPOTHESIS_DEFAULT = 4_400


def _mutation_strategy():
    """Espaço de mutação hypothesis do lado Python (FILA-STRAN-01).

    Amplo mas dentro do domínio ``validate()``: ~45 escalares + opt-ins de
    regime tributário/consumo, método TMA (sem ``selic`` — chamada de rede),
    depreciação IN 1.700, convenções mensais e ICMS-ST. A fração de opt-ins
    é ponderada para manter a maioria dos casos no caminho principal.
    """
    from hypothesis import strategies as st

    from src.presets_to import PRESETS_TO

    @st.composite
    def _mutated_preset(draw) -> Dict[str, Any]:
        preset = draw(st.sampled_from(PRESETS_TO))
        inputs = dict(preset["inputs"])
        inputs.update({
            "preco_venda_principal_kg": draw(st.floats(0.005, 800.0)),
            "preco_venda_subproduto_kg": draw(st.floats(0.0, 200.0)),
            "coef_materia_prima_por_kg": draw(st.floats(0.0005, 4.0)),
            "preco_materia_prima_kg": draw(st.floats(0.001, 300.0)),
            "coef_mat_secundario_por_kg": draw(st.floats(0.0, 1.0)),
            "preco_mat_secundario_kg": draw(st.floats(0.0, 50.0)),
            "capacidade_instalada_anual_kg": draw(st.floats(1.0, 5_000_000.0)),
            "curva_ocupacao_capacidade": draw(
                st.lists(st.floats(0.0, 1.0), min_size=2, max_size=8)),
            "tma_desconto_anual": draw(st.floats(-0.5, 0.6)),
            "encargos_sociais_pct": draw(st.floats(0.0, 1.0)),
            "aliquota_icms_vendas": draw(st.floats(0.0, 0.35)),
            "aliquota_pis_cofins_vendas": draw(st.floats(0.0, 0.0925)),
            "aliquota_icms_energia": draw(st.floats(0.0, 0.35)),
            "pct_financiamento_fomento": draw(st.floats(0.0, 1.0)),
            "pct_capital_giro_associado": draw(st.floats(0.0, 2.0)),
            "pct_vendas_a_prazo": draw(st.floats(0.0, 1.0)),
            "pct_rob_desconto_duplicatas": draw(st.floats(0.0, 1.0)),
            "taxa_juros_anual_pos_carencia": draw(st.floats(0.0, 0.35)),
            "taxa_elaboracao_projeto_pct_fin": draw(st.floats(0.0, 0.05)),
            "tarifa_energia_kwh": draw(st.floats(0.005, 8.0)),
            "consumo_energia_cap_plena_kwh": draw(st.floats(0.0, 500_000.0)),
            "terreno_realizado_rs": draw(st.floats(0.0, 2_000_000.0)),
            "obras_civis_total_rs": draw(st.floats(0.0, 3_000_000.0)),
            "maquinas_equipamentos_total_rs": draw(st.floats(0.0, 3_000_000.0)),
            "moveis_utensilios_total_rs": draw(st.floats(0.0, 300_000.0)),
            "veiculo_total_rs": draw(st.floats(0.0, 500_000.0)),
            "instalacoes_total_rs": draw(st.floats(0.0, 500_000.0)),
            "montagem_engenharia_total_rs": draw(st.floats(0.0, 500_000.0)),
            "ensaios_operacionais_total_rs": draw(st.floats(0.0, 200_000.0)),
            "treinamento_total_rs": draw(st.floats(0.0, 200_000.0)),
            "folha_direta_anual_rs": draw(st.floats(0.0, 10_000_000.0)),
            "folha_indireta_anual_rs": draw(st.floats(0.0, 5_000_000.0)),
            "pro_labore_mensal_total_rs": draw(st.floats(0.0, 100_000.0)),
            "outros_indiretos_adicionais_anual_rs": draw(st.floats(0.0, 500_000.0)),
            "prazo_medio_vendas_dias": draw(st.floats(0.0, 3650.0)),
            "prazo_estoque_mp_dias": draw(st.floats(0.0, 365.0)),
            "prazo_estoque_ms_dias": draw(st.floats(0.0, 365.0)),
            "prazo_estoque_pa_dias": draw(st.floats(0.0, 365.0)),
            "prazo_caixa_minimo_dias": draw(st.floats(0.0, 90.0)),
            "prazo_fornecedores_dias": draw(st.floats(0.0, 365.0)),
            "prazo_desconto_duplicatas_dias": draw(st.floats(0.0, 90.0)),
            "dscr_minimo_politica": draw(st.floats(1.0, 2.0)),
            # Opt-ins e políticas (ponderados: maioria permanece no default).
            "regime_tributario": draw(st.sampled_from(
                ["legado"] * 5 + ["lucro_real", "lucro_presumido", "simples_anexo_ii"])),
            "regime_consumo": draw(st.sampled_from(
                ["legado"] * 5 + ["iva_dual", "iva_dual_transicao"])),
            "metodo_tma": draw(st.sampled_from(["fixo"] * 3 + ["wacc"])),
            "metodo_depreciacao": draw(st.sampled_from(
                ["agregado_legado"] * 3 + ["in1700_item"])),
            "convencao_contagem": draw(st.sampled_from(
                ["30/360"] * 3 + ["ACT/365", "BUS/252"])),
            "modo_juros_carencia": draw(st.sampled_from(
                ["PAY_INTEREST"] * 2 + ["CAPITALIZE"])),
            "csll_em_caixa": draw(st.booleans()),
            "icms_credito_detalhado": draw(st.sampled_from([False] * 3 + [True])),
            "aplicar_icms_st": draw(st.sampled_from([False] * 7 + [True])),
            "aplicar_bonus_adimplencia": draw(st.booleans()),
            "incluir_tarifas_basa": draw(st.booleans()),
            "turnos_trabalho_8h": draw(st.integers(1, 3)),
            "mes_inicio_operacao": draw(st.integers(1, 12)),
            "industria_quimica": draw(st.booleans()),
            "pro_labore_classificacao": draw(st.sampled_from(["variavel", "fixo"])),
            "produto_cesta_basica": draw(st.booleans()),
            "ano_inicio_operacao": draw(st.integers(2024, 2030)),
            "deduzir_divida_previa_cfads": draw(st.booleans()),
        })
        if inputs["icms_credito_detalhado"]:
            inputs["aliquota_icms_compras"] = draw(st.floats(0.0, 0.35))
            inputs["capex_gera_credito_icms_pct"] = draw(st.floats(0.0, 1.0))
        if inputs["aplicar_icms_st"]:
            inputs["cnae_principal"] = draw(st.sampled_from(
                ["1011201", "1041400", "1053800", "2330301", "0169302", "0899201"]))
            inputs["mva_ajustada_pct"] = draw(st.floats(0.0, 1.5))
            inputs["aliquota_icms_interna_destino"] = draw(st.floats(0.0, 0.35))
            inputs["pct_vendas_interestaduais"] = draw(st.floats(0.0, 1.0))
            inputs["aliquota_icms_interestadual"] = draw(st.sampled_from([0.04, 0.07, 0.12]))
        return {"preset_id": preset["id"], "inputs": inputs}

    return _mutated_preset()


def _hypothesis_cases(n: int) -> List[Dict[str, Any]]:
    """Gera ``n`` casos mutados deterministicamente (derandomize)."""
    from hypothesis import given, settings

    cases: List[Dict[str, Any]] = []

    @given(case=_mutation_strategy())
    @settings(derandomize=True, database=None, max_examples=n, deadline=None)
    def _collect(case: Dict[str, Any]) -> None:
        cases.append(case)

    _collect()
    return [
        {"id": f"hypo_{i:04d}_{c['preset_id']}", "kind": "hypothesis_random",
         "preset_id": c["preset_id"], "inputs": c["inputs"]}
        for i, c in enumerate(cases)
    ]


def _load_jqwik_cases(path: Optional[Path]) -> List[Dict[str, Any]]:
    """Mescla as linhas ``jqwik_random`` geradas pelo lado Java, se presentes."""
    if not path or not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        case = json.loads(line)
        case["kind"] = "jqwik_random"
        case.pop("expected", None)
        out.append(case)
    return out


def _renumber(entries: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Garante ids únicos preservando a ordem de emissão."""
    seen = set()
    for i, e in enumerate(entries):
        base = e["id"]
        if base in seen:
            e["id"] = f"{base}__{i:05d}"
        seen.add(e["id"])
    return entries


def _compute_expected_parallel(cases: List[Dict[str, Any]], workers: int) -> tuple[
        List[Dict[str, Any]], List[str]]:
    """Calcula ``expected`` de todos os casos em ``ProcessPoolExecutor``."""
    done: List[Dict[str, Any]] = []
    skipped: List[str] = []
    if workers > 1:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            results = pool.map(compute_case_metrics, [c["inputs"] for c in cases],
                               chunksize=32)
    else:
        results = map(compute_case_metrics, [c["inputs"] for c in cases])
    for case, metrics in zip(cases, results):
        if metrics is None:
            skipped.append(case["id"])
            continue
        entry = {"id": case["id"], "kind": case["kind"], "inputs": case["inputs"],
                 "expected": metrics}
        if case.get("preset_id"):
            entry["preset_id"] = case["preset_id"]
        done.append(entry)
    return done, skipped


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--n-hypothesis", type=int, default=N_HYPOTHESIS_DEFAULT,
                    help="casos hypothesis_random (default %(default)s)")
    ap.add_argument("--jqwik-file", type=Path, default=None,
                    help="JSONL de casos gerados pelo jqwik (StranglerCorpusGeneratorTest)")
    ap.add_argument("--workers", type=int, default=4,
                    help="processos para o cálculo de expected (default %(default)s)")
    ap.add_argument("--out", type=Path, default=CORPUS_PATH)
    args = ap.parse_args(argv)

    cases = (
        _preset_cases()
        + _boundary_edge_cases()
        + _sign_inversion_cases()
        + _hypothesis_cases(args.n_hypothesis)
        + _load_jqwik_cases(args.jqwik_file)
    )
    cases = _renumber(cases)

    print(f"casos gerados: {len(cases)} — calculando expected com {args.workers} workers…",
          flush=True)
    lines, skipped = _compute_expected_parallel(cases, args.workers)

    out_path = args.out
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as fh:
        for entry in lines:
            fh.write(json.dumps(entry, ensure_ascii=False, sort_keys=True) + "\n")

    metrics_path = out_path.parent / METRICS_PATH.name
    manifest_path = out_path.parent / MANIFEST_PATH.name
    metrics_path.write_text(json.dumps({
        "generator": GENERATOR_VERSION,
        "financial_paths": list(PARITY_MONETARY_PATHS),
        "general_paths": list(PARITY_GENERAL_PATHS),
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    kinds: Dict[str, int] = {}
    presets = set()
    for entry in lines:
        kinds[entry["kind"]] = kinds.get(entry["kind"], 0) + 1
        if entry.get("preset_id"):
            presets.add(entry["preset_id"])
    manifest_path.write_text(json.dumps({
        "generator": GENERATOR_VERSION,
        "cases": len(lines),
        "skipped": len(skipped),
        "kinds": kinds,
        "presets": sorted(presets),
        "paths_per_case": len(PARITY_MONETARY_PATHS) + len(PARITY_GENERAL_PATHS),
        "sha256": sha256_file(out_path),
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    n_fin = len(lines) * len(PARITY_MONETARY_PATHS)
    n_gen = len(lines) * len(PARITY_GENERAL_PATHS)
    try:
        display_path = str(out_path.relative_to(REPO_ROOT))
    except ValueError:
        display_path = str(out_path)
    print(f"corpus: {len(lines)} casos -> {display_path}")
    print(f"kinds: {kinds} | presets cobertos: {len(presets)}")
    print(f"paths/caso: {len(PARITY_MONETARY_PATHS)} fin + {len(PARITY_GENERAL_PATHS)} geral"
          f" | comparações: {n_fin} financeiras + {n_gen} gerais = {n_fin + n_gen}")
    print(f"sha256: {sha256_file(out_path)[:16]}… | skipped: {len(skipped)}")
    for s in skipped[:20]:
        print(f"SKIP {s}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
