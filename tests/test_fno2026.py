"""Testes da camada FNO 2026 — FILA-FNO26-01.

Escopo (spec docs/AGENDA-PESQUISA-2026-11-26.md §FILA-FNO26-01):
- 6 faixas de porte da Programação Financeira FNO 2026 (com Fator de
  Programa oficial por finalidade) expostas no enquadramento;
- toggle de cenário do Bônus de Adimplência de 15% (Lei nº 10.177/2001 —
  Projecap): encargos do financiamento × 0,85 e cenário alterado;
- tarifas BASA parametrizadas — taxa de análise de crédito ≤ 1,25% do
  financiamento e avaliação de garantias ≤ 0,5% do valor avaliado com
  teto de R$ 50 mil — refletidas no demonstrativo de usos e fontes.

Invariante: defaults opt-out preservam integralmente o Golden Master
certificado (VPL R$ 354.310,08 / TIR 40,25% / payback 2,92 / financiamento
R$ 224.900,92); Usos == Fontes com resíduo < R$ 0,01 em todo cenário.
"""

import pytest

from src import fno2026
from src import legal
from src.engine import (
    FinancialViabilityDAG,
    MinimumViableProjectInputs,
)

GOLDEN = {"vpl": 354310.08, "tir": 40.25, "payback": 2.92, "fin": 224900.92}


def _evaluate(**kwargs):
    return FinancialViabilityDAG(MinimumViableProjectInputs(**kwargs)).evaluate()


# -----------------------------------------------------------------------------
# 1. Seis faixas oficiais FNO 2026 — Fator de Programa por porte/finalidade
# -----------------------------------------------------------------------------

def test_seis_faixas_fno2026_presentes():
    assert len(legal.FAIXAS_PORTE_OFICIAL) == 6
    codigos = [f["codigo"] for f in legal.FAIXAS_PORTE_OFICIAL]
    assert codigos == [
        "MINI_MICRO", "PEQUENO", "PEQUENO_MEDIO", "MEDIO_I", "MEDIO_II", "GRANDE",
    ]


@pytest.mark.parametrize(
    "codigo,fp_inv,fp_giro",
    [
        # Fator de Programa oficial: investimento 0,7 (≤ R$ 4,8M) / 1,0
        # (R$ 4,8–90M) / 1,5 (R$ 90–300M) / 1,8 (> R$ 300M); giro isolado
        # 1,2 / 1,5 / 2,0 / 2,3 nas mesmas faixas (Programação FNO 2026,
        # Res. CMN — TFC = TFC_referência × FP × Fator de Localização).
        ("MINI_MICRO", 0.7, 1.2),
        ("PEQUENO", 0.7, 1.2),
        ("PEQUENO_MEDIO", 1.0, 1.5),
        ("MEDIO_I", 1.0, 1.5),
        ("MEDIO_II", 1.5, 2.0),
        ("GRANDE", 1.8, 2.3),
    ],
)
def test_fator_programa_por_faixa(codigo, fp_inv, fp_giro):
    faixa = legal.FAIXAS_PORTE_POR_CODIGO[codigo]
    assert faixa["fator_programa_investimento"] == pytest.approx(fp_inv)
    assert faixa["fator_programa_giro_isolado"] == pytest.approx(fp_giro)


def test_fator_programa_exposto_no_enquadramento():
    res = _evaluate()
    det = res["enquadramento_e_financiadores"]["enquadramento_detalhado"]
    # Caso-base: ROB Ano 1 = R$ 2.046.000 → PEQUENO → FP investimento 0,7.
    assert det["fator_programa_investimento"] == pytest.approx(0.7)
    assert det["fator_programa_giro_isolado"] == pytest.approx(1.2)
    assert det["fator_programa_fonte"]


def test_helper_fator_programa():
    assert fno2026.fator_programa("MINI_MICRO", "investimento") == pytest.approx(0.7)
    assert fno2026.fator_programa("MEDIO_II", "giro_isolado") == pytest.approx(2.0)
    # Inovação: 0,5 para operação até R$ 1 milhão, senão 0,9.
    assert fno2026.fator_programa("GRANDE", "inovacao", 500_000.0) == pytest.approx(0.5)
    assert fno2026.fator_programa("MINI_MICRO", "inovacao", 2_000_000.0) == pytest.approx(0.9)
    # Infraestrutura de água/esgoto/logística: fator fixo 0,8.
    assert fno2026.fator_programa("GRANDE", "infraestrutura") == pytest.approx(0.8)


# -----------------------------------------------------------------------------
# 2. Toggle Bônus de Adimplência 15% (Lei nº 10.177/2001) — altera o cenário
# -----------------------------------------------------------------------------

def test_bonus_adimplencia_taxa_efetiva_085():
    base = _evaluate()
    bonus = _evaluate(aplicar_bonus_adimplencia=True)
    c = bonus["fno_2026"]["bonus_adimplencia"]
    assert c["aplicado"] is True
    assert c["percentual"] == pytest.approx(0.15)
    assert "10.177/2001" in c["fonte_legal"]
    # 8% a.a. × 0,85 = 6,8% a.a.
    assert c["taxa_juros_nominal_aa"] == pytest.approx(0.08)
    assert c["taxa_juros_efetiva_aa"] == pytest.approx(0.068)
    assert c["economia_juros_total_rs"] > 0.0
    # Juros do financiamento menores que o cenário-base (cenário alterado).
    juros_base = sum(base["dre_detalhada"]["juros_financiamento_fno_rs"])
    juros_bonus = sum(bonus["dre_detalhada"]["juros_financiamento_fno_rs"])
    assert juros_bonus == pytest.approx(juros_base * 0.85, rel=1e-6)


def test_bonus_adimplencia_altera_resultado_cenario():
    base = _evaluate()
    bonus = _evaluate(aplicar_bonus_adimplencia=True)
    v_base = base["indicadores_viabilidade"]
    v_bonus = bonus["indicadores_viabilidade"]
    # Menos juros → mais caixa livre → VPL maior e DSCR/ICSD melhores.
    assert v_bonus["vpl_liquido_12aa_rs"] > v_base["vpl_liquido_12aa_rs"]
    saldos_base = base["projecao_anual"]["saldo_caixa_livre_rs"]
    saldos_bonus = bonus["projecao_anual"]["saldo_caixa_livre_rs"]
    assert all(b >= s for s, b in zip(saldos_base, saldos_bonus))
    # Cronograma mensal da dívida reflete a taxa bonificada.
    mes13 = bonus["cronograma_mensal_divida"][12]
    assert mes13["juros_rs"] < base["cronograma_mensal_divida"][12]["juros_rs"]


def test_bonus_adimplencia_desligado_por_padrao():
    res = _evaluate()
    c = res["fno_2026"]["bonus_adimplencia"]
    assert c["aplicado"] is False
    assert c["taxa_juros_efetiva_aa"] == pytest.approx(c["taxa_juros_nominal_aa"])
    assert c["economia_juros_total_rs"] == pytest.approx(0.0)


# -----------------------------------------------------------------------------
# 3. Tarifas BASA parametrizadas no demonstrativo de usos e fontes
# -----------------------------------------------------------------------------

def test_tarifas_basa_no_output_usos_e_fontes():
    base = _evaluate()
    com = _evaluate(
        incluir_tarifas_basa=True,
        valor_garantias_avaliadas_rs=200_000.0,
    )
    uf = com["usos_e_fontes"]
    fin = com["resumo_investimento"]["financiamento_fomento_rs"]
    # Taxa de análise: 1,25% do financiamento (teto BASA parametrizado).
    esperado_analise = fin * 0.0125
    # Avaliação de garantias: 0,5% × R$ 200.000 = R$ 1.000 (< teto R$ 50k).
    esperado_aval = 1_000.0
    assert uf["tarifa_analise_credito_rs"] == pytest.approx(esperado_analise, abs=0.01)
    assert uf["tarifa_avaliacao_garantias_rs"] == pytest.approx(esperado_aval, abs=0.01)
    assert uf["tarifas_basa_total_rs"] == pytest.approx(esperado_analise + esperado_aval, abs=0.01)
    # Tarifas entram nos usos; fonte residual = recursos próprios.
    delta_usos = uf["usos_total_rs"] - base["usos_e_fontes"]["usos_total_rs"]
    delta_aporte = uf["recursos_proprios_rs"] - base["usos_e_fontes"]["recursos_proprios_rs"]
    assert delta_usos == pytest.approx(esperado_analise + esperado_aval, abs=0.01)
    assert delta_aporte == pytest.approx(delta_usos, abs=0.01)
    # Invariante contábil preservada no novo cenário.
    assert uf["fontes_total_rs"] == pytest.approx(uf["usos_total_rs"], abs=0.01)
    # Bloco de cenário expõe a memória de cálculo parametrizada.
    t = com["fno_2026"]["tarifas_basa"]
    assert t["incluidas"] is True
    assert t["taxa_analise_credito_pct"] == pytest.approx(0.0125)
    assert t["taxa_avaliacao_garantias_pct"] == pytest.approx(0.005)
    assert t["total_rs"] == pytest.approx(uf["tarifas_basa_total_rs"], abs=0.01)


def test_tarifas_basa_teto_avaliacao_50k():
    res = _evaluate(
        incluir_tarifas_basa=True,
        valor_garantias_avaliadas_rs=20_000_000.0,  # 0,5% = R$ 100.000 > teto
    )
    uf = res["usos_e_fontes"]
    assert uf["tarifa_avaliacao_garantias_rs"] == pytest.approx(50_000.0)


def test_tarifas_basa_pct_parametrizado_abaixo_do_teto():
    res = _evaluate(
        incluir_tarifas_basa=True,
        taxa_analise_credito_pct=0.01,
        taxa_avaliacao_garantias_pct=0.003,
        valor_garantias_avaliadas_rs=100_000.0,
    )
    uf = res["usos_e_fontes"]
    fin = res["resumo_investimento"]["financiamento_fomento_rs"]
    assert uf["tarifa_analise_credito_rs"] == pytest.approx(fin * 0.01, abs=0.01)
    assert uf["tarifa_avaliacao_garantias_rs"] == pytest.approx(300.0, abs=0.01)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"taxa_analise_credito_pct": 0.013},   # acima do teto 1,25%
        {"taxa_analise_credito_pct": -0.01},   # negativa
        {"taxa_avaliacao_garantias_pct": 0.006},  # acima do teto 0,5%
        {"taxa_avaliacao_garantias_pct": -0.001},
        {"valor_garantias_avaliadas_rs": -10.0},
        {"teto_taxa_avaliacao_garantias_rs": -1.0},
    ],
)
def test_tarifas_basa_fora_do_envelope_oficial_falha(kwargs):
    with pytest.raises(ValueError):
        _evaluate(incluir_tarifas_basa=True, **kwargs)


def test_tarifas_basa_desligadas_por_padrao():
    res = _evaluate()
    uf = res["usos_e_fontes"]
    assert uf["tarifas_basa_total_rs"] == pytest.approx(0.0)
    assert uf["tarifa_analise_credito_rs"] == pytest.approx(0.0)
    assert uf["tarifa_avaliacao_garantias_rs"] == pytest.approx(0.0)
    assert res["fno_2026"]["tarifas_basa"]["incluidas"] is False


def test_calcular_tarifas_basa_direto():
    t = fno2026.calcular_tarifas_basa(
        financiamento_rs=224_900.92,
        valor_garantias_rs=200_000.0,
        taxa_analise_pct=0.0125,
        taxa_avaliacao_pct=0.005,
        teto_avaliacao_rs=50_000.0,
    )
    assert t["tarifa_analise_credito_rs"] == pytest.approx(2_811.2615, abs=0.01)
    assert t["tarifa_avaliacao_garantias_rs"] == pytest.approx(1_000.0, abs=0.01)
    assert t["total_rs"] == pytest.approx(3_811.2615, abs=0.01)
    assert t["teto_avaliacao_atingido"] is False


# -----------------------------------------------------------------------------
# 4. Golden Master — defaults opt-out preservam o resultado certificado
# -----------------------------------------------------------------------------

def test_golden_master_intacto_defaults():
    res = _evaluate()
    ind = res["indicadores_viabilidade"]
    assert ind["vpl_liquido_12aa_rs"] == pytest.approx(GOLDEN["vpl"], abs=0.05)
    assert ind["tir_interna_6_anos_pct"] == pytest.approx(GOLDEN["tir"], abs=0.05)
    assert ind["payback_descontado_anos"] == pytest.approx(GOLDEN["payback"], abs=0.05)
    assert res["resumo_investimento"]["financiamento_fomento_rs"] == pytest.approx(GOLDEN["fin"], abs=0.05)
    assert res["solvencia_bancaria"]["invariante_usos_fontes_residuo_rs"] == pytest.approx(0.0, abs=0.01)


def test_cenario_completo_bonus_mais_tarifas():
    res = _evaluate(
        aplicar_bonus_adimplencia=True,
        incluir_tarifas_basa=True,
        valor_garantias_avaliadas_rs=150_000.0,
    )
    uf = res["usos_e_fontes"]
    assert uf["fontes_total_rs"] == pytest.approx(uf["usos_total_rs"], abs=0.01)
    assert res["fno_2026"]["bonus_adimplencia"]["aplicado"] is True
    assert res["fno_2026"]["tarifas_basa"]["incluidas"] is True
    assert res["auditoria_grafo"]["bonus_adimplencia_ativo"] is True
    assert res["auditoria_grafo"]["taxa_juros_efetiva_aa"] == pytest.approx(0.068)
