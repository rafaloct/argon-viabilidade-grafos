"""Testes do DAG financeiro: invariantes da planilha legada e paridade de saída."""

import importlib.util
import os
import sys

import pytest

from src.engine import (
    FinancialViabilityDAG,
    MinimumViableProjectInputs,
)

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LEGACY_PATH = os.path.join(REPO_ROOT, "legacy", "argon_viabilidade_graph_engine.py")


def _load_legacy_module():
    spec = importlib.util.spec_from_file_location("legacy_engine", LEGACY_PATH)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def _dag(corrigido: bool):
    return FinancialViabilityDAG(
        MinimumViableProjectInputs(corrigir_bugs_planilha_legada=corrigido)
    )


def test_legacy_mode_reproduces_spreadsheet():
    res = _dag(corrigido=False).evaluate()
    assert abs(res["resumo_investimento"]["inv_total_empreendimento_rs"] - 351712.47) < 0.05
    assert abs(res["resumo_investimento"]["financiamento_fomento_rs"] - 224900.92) < 0.05
    assert abs(res["indicadores_viabilidade"]["vp_fluxos_descontados_rs"] - 809125.53) < 0.05
    assert abs(res["indicadores_viabilidade"]["vpl_liquido_12aa_rs"] - 457413.06) < 0.05


@pytest.mark.parametrize("corrigido", [False, True])
def test_usos_equals_fontes(corrigido):
    uf = _dag(corrigido=corrigido).evaluate()["usos_e_fontes"]
    assert abs(uf["usos_total_rs"] - uf["fontes_total_rs"]) < 0.02
    assert abs(
        uf["fontes_total_rs"]
        - (uf["financiamento_fomento_rs"] + uf["recursos_terceiros_giro_rs"] + uf["recursos_proprios_rs"])
    ) < 0.02


def test_corrected_mode_fixes_bug2_working_capital():
    leg = _dag(corrigido=False).evaluate()["projecao_anual"]["necessidade_giro_rs"]
    cor = _dag(corrigido=True).evaluate()["projecao_anual"]["necessidade_giro_rs"]
    assert leg != cor


def test_corrected_mode_fixes_bug4_pef_ano2():
    leg = _dag(corrigido=False).evaluate()["projecao_anual"]["pef_rs"]
    cor = _dag(corrigido=True).evaluate()["projecao_anual"]["pef_rs"]
    assert leg[1] != cor[1]


def test_irr_rate_zeroes_npv():
    res = _dag(corrigido=True).evaluate()
    cashflows = [-res["resumo_investimento"]["inv_total_empreendimento_rs"]] + res["projecao_anual"]["saldo_caixa_livre_rs"]
    rate = FinancialViabilityDAG._compute_irr(cashflows)
    npv = sum(c / ((1.0 + rate) ** i) for i, c in enumerate(cashflows))
    assert abs(npv) < 1e-4
    reported = res["indicadores_viabilidade"]["tir_interna_6_anos_pct"]
    assert abs(reported - round(rate * 100.0, 2)) < 0.01


@pytest.mark.parametrize("corrigido", [False, True])
def test_graph_topology(corrigido):
    dag = _dag(corrigido=corrigido)
    dag.evaluate()
    assert len(dag.nodes) > 0
    assert len(dag.edges) > 0


@pytest.mark.parametrize("corrigido", [False, True])
def test_output_parity_with_legacy_script(corrigido):
    legacy = _load_legacy_module()
    legacy_res = legacy.FinancialViabilityDAG(
        legacy.MinimumViableProjectInputs(corrigir_bugs_planilha_legada=corrigido)
    ).evaluate()
    new_res = _dag(corrigido=corrigido).evaluate()
    # Paridade numérica: "usos_e_fontes" é seção extra do pacote e
    # "auditoria_grafo" conta nós/arestas, que cresceram com o registro
    # explícito dos intermediários (metadados, sem efeito nos valores).
    assert new_res["auditoria_grafo"]["modo_corrigido"] == legacy_res["auditoria_grafo"]["modo_corrigido"]
    new_res.pop("usos_e_fontes")
    new_res.pop("auditoria_grafo")
    legacy_res.pop("auditoria_grafo")
    assert new_res == legacy_res
