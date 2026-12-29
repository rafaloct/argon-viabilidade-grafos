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


def test_utilidades_adicionais_opt_in_e_aditivo():
    # Utilidades ausentes na planilha legada (água, químico, combustível): o
    # campo é opt-in, soma exatamente o valor ao CPV/CV e default 0 preserva o golden.
    base = _dag(corrigido=True).evaluate()
    util = FinancialViabilityDAG(MinimumViableProjectInputs(outros_indiretos_adicionais_anual_rs=12000.0)).evaluate()
    diff_cpv = util["dre_detalhada"]["custo_produtos_vendidos_rs"][0] - base["dre_detalhada"]["custo_produtos_vendidos_rs"][0]
    diff_cv = util["analise_vertical"]["custos_variaveis_rs"][0] - base["analise_vertical"]["custos_variaveis_rs"][0]
    assert diff_cpv == 12000.0
    assert diff_cv == 12000.0
    # Explicitar 0.0 não altera nenhum resultado (default preserva o Golden Master)
    zero = FinancialViabilityDAG(MinimumViableProjectInputs(outros_indiretos_adicionais_anual_rs=0.0)).evaluate()
    assert zero["dre_detalhada"]["custo_produtos_vendidos_rs"] == base["dre_detalhada"]["custo_produtos_vendidos_rs"]
    assert zero["indicadores_viabilidade"]["vpl_liquido_12aa_rs"] == base["indicadores_viabilidade"]["vpl_liquido_12aa_rs"]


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
    # Paridade numérica: "usos_e_fontes" e os demonstrativos detalhados são seções
    # extras do pacote para comitê bancário e auditoria.
    assert new_res["auditoria_grafo"]["modo_corrigido"] == legacy_res["auditoria_grafo"]["modo_corrigido"]
    for extra in [
        "usos_e_fontes",
        "auditoria_grafo",
        "dre_detalhada",
        "fluxo_caixa_detalhado",
        "cronograma_divida",
        "solvencia_bancaria",
        "trilha_auditoria",
        "analise_regime_tributario",
        "reforma_tributaria_consumo",
        "capital_giro_detalhado",
        "fleuriet_mensal",
        "capa_documento",
        "detalhamento_capex",
        "detalhamento_pessoal",
        "cronograma_mensal_divida",
        "usos_fontes_split_realizado",
        "analise_estresse",
        "embalagem_detalhada",
        "analise_vertical",
        "checkup_basa",
        "endividamento_scr",
        "estrutura_societaria",
        "fno_2026",
        # FILA-MENSAL-01 (aditivo): camada consultiva mensal — paridade da
        # matemática certificada anual permanece coberta pela comparação.
        "projecao_mensal",
    ]:
        new_res.pop(extra, None)
    for k in ("tir_projeto_fcff_pct", "tir_acionista_fcfe_pct", "tir_por_horizonte",
              "payback_descontado_meses", "peo_equivalente_kg_mes", "pef_equivalente_kg_mes",
              "tir_status", "tir_raizes_pct", "tir_modificada_6_anos_pct", "irr_warnings",
              "payback_status", "alertas_viabilidade",
              "tir_payback_descricao"):
        new_res["indicadores_viabilidade"].pop(k, None)
    for k in ("porte_fno_codigo", "porte_fno_label", "enquadramento_detalhado"):
        new_res["enquadramento_e_financiadores"].pop(k, None)
    legacy_res.pop("auditoria_grafo", None)
    if corrigido:
        # Única diferença: o imposto do último ano, que o script antigo deixava de fora. Desfeita
        # aqui, para o resto continuar comparado número a número.
        novo, antigo = new_res["indicadores_viabilidade"], legacy_res["indicadores_viabilidade"]
        a_vencer = _dag(corrigido=True).evaluate()["fluxo_caixa_detalhado"]["imposto_a_vencer_rs"][-1]
        for chave in ("vpl_liquido_12aa_rs", "vp_fluxos_descontados_rs"):
            assert novo.pop(chave) == pytest.approx(antigo.pop(chave) - a_vencer / 1.12 ** 6, abs=0.02)
        assert novo.pop("tir_interna_6_anos_pct") < antigo.pop("tir_interna_6_anos_pct")
        saldo_novo = new_res["projecao_anual"].pop("saldo_caixa_livre_rs")
        saldo_antigo = legacy_res["projecao_anual"].pop("saldo_caixa_livre_rs")
        assert saldo_novo[:-1] == saldo_antigo[:-1]
        assert saldo_novo[-1] == pytest.approx(saldo_antigo[-1] - a_vencer, abs=0.02)
    assert new_res == legacy_res


def test_bancario_financial_statements_and_audit_trail():
    dag = _dag(corrigido=True)
    res = dag.evaluate()

    # DRE Detalhada
    dre = res["dre_detalhada"]
    assert len(dre["anos"]) == 6
    assert len(dre["receita_bruta_rs"]) == 6
    assert len(dre["ebitda_lajida_rs"]) == 6
    assert len(dre["lucro_liquido_rs"]) == 6
    # Lucro bruto = Receita Líquida - CPV
    for t in range(6):
        assert abs(dre["lucro_bruto_rs"][t] - (dre["receita_liquida_rs"][t] - dre["custo_produtos_vendidos_rs"][t])) < 0.05

    # Cronograma da Dívida
    divida = res["cronograma_divida"]
    assert len(divida) == 6
    # No ano final o saldo devedor deve ser zero
    assert divida[-1]["saldo_devedor_final_rs"] == 0.0

    # Solvência Bancária (ICSD)
    solvencia = res["solvencia_bancaria"]
    assert solvencia["media_icsd"] > 0
    assert "invariante_usos_fontes_residuo_rs" in solvencia
    assert solvencia["invariante_usos_fontes_residuo_rs"] < 0.01

    # Trilha de Auditoria
    trilha = res["trilha_auditoria"]
    assert len(trilha) == 8
    assert "Passo 1" in trilha[0]
    assert "Passo 8" in trilha[7]



def test_imposto_do_ultimo_ano_sai_do_vpl_e_nao_do_icsd():
    """Vence depois do prazo, mas é dívida do projeto. Antes, o VPL ignorava essa conta."""
    r = _dag(corrigido=True).evaluate()
    fc, dre, ind = r["fluxo_caixa_detalhado"], r["dre_detalhada"], r["indicadores_viabilidade"]
    assert fc["imposto_a_vencer_rs"] == [0.0] * 5 + [dre["irpj_rs"][-1]]
    # Todo o IRPJ apurado sai do caixa, uma vez só.
    assert sum(fc["ir_pago_rs"] + fc["imposto_a_vencer_rs"]) == pytest.approx(sum(dre["irpj_rs"]), abs=0.05)
    assert ind["vpl_liquido_12aa_rs"] == pytest.approx(417339.34 - dre["irpj_rs"][-1] / 1.12 ** 6, abs=0.02)
    assert r["projecao_mensal"]["kpis_mensais"]["tir_mensal_pct"] > 0
    # O índice de pagamento da dívida é o de antes; a planilha original continua reproduzida.
    assert r["solvencia_bancaria"]["media_icsd"] == 7.39
    planilha = _dag(corrigido=False).evaluate()
    assert planilha["fluxo_caixa_detalhado"]["imposto_a_vencer_rs"] == [0.0] * 6
    assert planilha["indicadores_viabilidade"]["vpl_liquido_12aa_rs"] == 457413.06
    # Prejuízo não gera imposto a vencer.
    ruim = FinancialViabilityDAG(MinimumViableProjectInputs(preco_venda_principal_kg=1.8)).evaluate()
    assert ruim["fluxo_caixa_detalhado"]["imposto_a_vencer_rs"] == [0.0] * 6


@pytest.mark.parametrize("regime,esperado", [
    ("legado", 51.19), ("lucro_real", 57.71), ("lucro_presumido", 58.14), ("simples_anexo_ii", 49.38)])
def test_tir_do_projeto_sem_a_divida_desconta_o_imposto_do_regime(regime, esperado):
    """Antes: ignorava o IRPJ, tirava os juros da dívida e contava duas vezes o giro do 1º ano."""
    r = FinancialViabilityDAG(MinimumViableProjectInputs(regime_tributario=regime)).evaluate(include_stress=False)
    assert r["indicadores_viabilidade"]["tir_projeto_fcff_pct"] == esperado
    dre, fc = r["dre_detalhada"], r["fluxo_caixa_detalhado"]
    juros = [a["juros_fno_rs"] for a in r["cronograma_divida"]]
    lucro = [ll + ir + cs + j for ll, ir, cs, j in zip(
        dre["lucro_liquido_rs"], dre["irpj_rs"], dre["csll_rs"], juros)]
    if regime == "legado":  # refeito por fora, com a regra escrita aqui
        csll = [max(0, x) * 0.0909 for x in lucro]
        irpj = [(x - c) * (0.30 if x - c > 179999.99 else 0.25) for x, c in zip(lucro, csll)]
        dep, giro = fc["depreciacao_fc_rs"], fc["var_cap_giro_aplicacao_fc_rs"]
        caixa = [lucro[t] + dep[t] - csll[t] - (irpj[t - 1] if t else 0) - (giro[t] if t else 0) for t in range(6)]
        caixa[-1] -= irpj[-1]
        inv = r["resumo_investimento"]["inv_total_empreendimento_rs"]
        assert sum(c / (1 + esperado / 100) ** (t + 1) for t, c in enumerate(caixa)) == pytest.approx(inv, rel=2e-4)


def test_tir_do_projeto_sem_a_divida_nao_depende_dos_juros():
    def tir(**k):
        return FinancialViabilityDAG(MinimumViableProjectInputs(regime_tributario="lucro_real", **k)).evaluate(
            include_stress=False)["indicadores_viabilidade"]["tir_projeto_fcff_pct"]
    assert tir(taxa_juros_anual_pos_carencia=0.05) == tir(taxa_juros_anual_pos_carencia=0.15) == 57.71
