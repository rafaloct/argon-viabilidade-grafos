"""Testes do Score de Prontidão 5Cs + Altman Z'' (FILA-CREDIT-01).

Camada consultiva/determinística em ``src/score_credito_5cs.py``: score
0–100 decomposto pelos 5 Cs do Crédito (20 pts cada) + Altman Z'' projetado
(proxies pro-forma do ano de estabilização), com justificativa por
indicador, thresholds parametrizados e dados faltantes fail-visible.
"""

import math

import pytest

from src.credit_review import build_credit_review, render_parecer_markdown
from src.documents import render_projeto_definitivo
from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs
from src.score_credito_5cs import (
    PARAMS_SCORE_5CS_PADRAO,
    build_score_prontidao_5cs,
    calcular_altman_z2_projeto,
)

CNPJ_TESTE = "12.345.678/0001-90"

_CS = ("carater", "capacidade", "capital", "colateral", "condicoes")


def _evaluate(**kw):
    inp = MinimumViableProjectInputs(
        razao_social="Charque Teste", municipio="Palmas",
        produto_principal="Charque (kg)", cnpj_ou_cpf=CNPJ_TESTE, **kw,
    )
    return inp, FinancialViabilityDAG(inp).evaluate()


def test_score_caso_sintetico_completo():
    """Aceite FILA-CREDIT-01: score calculado em caso sintético + justificativa
    por indicador presente."""
    inp, kpis = _evaluate()
    score = build_score_prontidao_5cs(kpis, inp)
    assert 0.0 <= score["score_0_100"] <= 100.0
    assert score["classificacao"] in ("A", "B", "C", "D")
    assert score["faixa_prontidao"]
    # 5 Cs completos, cada um com indicadores justificados
    for c in _CS:
        bloco = score["cs"][c]
        assert bloco["pontos_max"] == 20.0
        assert 0.0 <= bloco["pontos"] <= 20.0
        assert bloco["indicadores"], f"C '{c}' sem indicadores"
        for ind in bloco["indicadores"]:
            assert ind["justificativa"].strip(), f"indicador {ind['codigo']} sem justificativa"
            assert 0.0 <= ind["pontos"] <= ind["pontos_max"]
            assert ind["codigo"] and ind["valor_formatado"]
    # soma dos Cs == score total
    soma = sum(score["cs"][c]["pontos"] for c in _CS)
    assert score["score_0_100"] == pytest.approx(round(soma, 1))


def test_score_caso_base_faixa_b():
    """Caso-base: garantias abaixo do piso (102,64%<130%) e SCR não informado
    → faixa B (apto com ressalvas), não A."""
    inp, kpis = _evaluate()
    score = build_score_prontidao_5cs(kpis, inp)
    assert score["classificacao"] == "B"
    assert 60.0 <= score["score_0_100"] < 80.0
    # capacidade plena (DSCR 2,97× ≥ 1,43× e comprometimento ≤ 70%)
    assert score["cs"]["capacidade"]["pontos"] == 20.0
    # colateral proporcional abaixo do piso
    assert score["cs"]["colateral"]["pontos"] < 20.0
    gar_ini = next(i for i in score["cs"]["colateral"]["indicadores"]
                   if i["codigo"] == "garantia_inicial_financiamento")
    assert gar_ini["pontos"] == pytest.approx(round(min(10.0, 42.96 / 130.0 * 10.0), 2), abs=0.05)
    # SCR não informado → caráter em pontuação neutra + dados_faltantes
    assert score["cs"]["carater"]["pontos"] == 10.0
    assert any("SCR" in f for f in score["dados_faltantes"])


def test_altman_z2_componentes_e_formula():
    """Altman Z'' calculado com os 4 componentes e fórmula documentada."""
    inp, kpis = _evaluate()
    alt = calcular_altman_z2_projeto(kpis, inp)
    assert alt["z"] is not None and math.isfinite(alt["z"])
    assert alt["zona"] in ("segura", "cinzenta", "distress")
    assert "6,56" in alt["formula"] and "1,05" in alt["formula"]
    for x in ("x1_cgl_ativo", "x2_lucros_acum_ativo", "x3_ebit_ativo", "x4_pl_passivo"):
        assert alt[x] is not None
    comp = alt["componentes_rs"]
    # identidade: z = 6,56·X1 + 3,26·X2 + 6,72·X3 + 1,05·X4 (±0,01 de arredondamento)
    z_check = 6.56 * alt["x1_cgl_ativo"] + 3.26 * alt["x2_lucros_acum_ativo"] \
        + 6.72 * alt["x3_ebit_ativo"] + 1.05 * alt["x4_pl_passivo"]
    assert alt["z"] == pytest.approx(z_check, abs=0.01)
    assert comp["ativo_total_rs"] > 0 and comp["passivo_total_rs"] > 0
    assert "estabilização" in alt["justificativa"]


def test_altman_z2_distress_quando_prejuizo():
    """Projeto com lucro líquido negativo → Z'' cai para zona de distress."""
    inp, kpis = _evaluate()
    # força lucros negativos e EBIT negativo na DRE
    dre = kpis["dre_detalhada"]
    dre["lucro_liquido_rs"] = [-50000.0] * 6
    dre["ebitda_lajida_rs"] = [-10000.0] * 6
    alt = calcular_altman_z2_projeto(kpis, inp)
    assert alt["z"] < PARAMS_SCORE_5CS_PADRAO["altman_z2_limite_cinzenta"]
    assert alt["zona"] == "distress"


def test_score_insolvencia_capacidade_zerada():
    """Comprometimento > teto + DSCR < 1 → capacidade zerada e score menor."""
    inp, kpis = _evaluate(preco_venda_principal_kg=2.0)
    ck = kpis["checkup_basa"]
    assert ck["comprometimento_maximo_pct"] > ck["teto_comprometimento_pct"]
    score = build_score_prontidao_5cs(kpis, inp)
    assert score["cs"]["capacidade"]["pontos"] == 0.0
    _, kpis_ok = _evaluate()
    score_ok = build_score_prontidao_5cs(kpis_ok, inp)
    assert score["score_0_100"] < score_ok["score_0_100"]


def test_thresholds_parametrizados():
    """Overrides de ``params`` alteram pontuação e são reportados em parametros."""
    inp, kpis = _evaluate()
    base = build_score_prontidao_5cs(kpis, inp)
    # contrapartida mínima 80% → os 34,2% do caso-base perdem os 6 pts cheios
    rigoroso = build_score_prontidao_5cs(kpis, inp, params={"contrapartida_minima_pct": 80.0})
    ind_cp = next(i for i in rigoroso["cs"]["capital"]["indicadores"]
                  if i["codigo"] == "contrapartida")
    assert ind_cp["pontos"] < 6.0
    assert rigoroso["parametros"]["contrapartida_minima_pct"] == 80.0
    # faixa A em 95 → caso-base deixa de ser B para "C"/inferior não: vira B→?
    # (faixas altas → classificação cai)
    exigente = build_score_prontidao_5cs(kpis, inp, params={"faixa_a_min": 95.0, "faixa_b_min": 90.0, "faixa_c_min": 75.0})
    assert exigente["classificacao"] == "D"
    assert base["parametros"]["contrapartida_minima_pct"] == PARAMS_SCORE_5CS_PADRAO["contrapartida_minima_pct"]


def test_deterministico():
    inp, kpis = _evaluate()
    assert build_score_prontidao_5cs(kpis, inp) == build_score_prontidao_5cs(kpis, inp)


def test_nan_nao_contamina_score():
    """NaN em KPI núcleo → indicador não aferível (0 pts + faltante), nunca NaN."""
    inp, kpis = _evaluate()
    kpis["solvencia_bancaria"]["politica"]["dscr_minimo_observado"] = math.nan
    kpis["checkup_basa"]["dscr_minimo_observado"] = math.nan
    kpis["checkup_basa"]["comprometimento_maximo_pct"] = math.nan
    score = build_score_prontidao_5cs(kpis, inp)
    assert math.isfinite(score["score_0_100"])
    assert score["classificacao"] in ("A", "B", "C", "D")
    texto = str(score["cs"]["capacidade"]["indicadores"])
    assert "nan" not in texto.lower()


def test_resultado_ausente_fail_visible():
    """Resultado do motor vazio → score baixo + dados_faltantes, sem exceção."""
    score = build_score_prontidao_5cs(None, None)
    assert score["score_0_100"] < PARAMS_SCORE_5CS_PADRAO["faixa_c_min"]
    assert score["classificacao"] == "D"
    assert len(score["dados_faltantes"]) >= 3
    # justificativas seguem presentes mesmo sem dados
    for c in _CS:
        for ind in score["cs"][c]["indicadores"]:
            assert ind["justificativa"].strip()


def test_sem_divida_declarada_pontua_completo():
    """fin=0 avaliado → capacidade/colateral 'sem dívida' pontuam integralmente."""
    inp, kpis = _evaluate()
    kpis["usos_e_fontes"]["financiamento_fomento_rs"] = 0.0
    score = build_score_prontidao_5cs(kpis, inp)
    assert score["cs"]["capacidade"]["pontos"] == 20.0
    assert score["cs"]["colateral"]["pontos"] == 20.0
    assert any(i["valor_formatado"] == "sem dívida"
               for i in score["cs"]["capacidade"]["indicadores"])


def test_wiring_credit_review_e_markdown():
    """build_credit_review expõe o bloco + resumo; parecer markdown renderiza."""
    inp, kpis = _evaluate()
    review = build_credit_review(kpis, inp)
    sc = review["score_prontidao_5cs"]
    assert 0.0 <= sc["score_0_100"] <= 100.0
    assert review["resumo"]["score_prontidao_5cs_0_100"] == sc["score_0_100"]
    assert review["resumo"]["score_prontidao_5cs_classificacao"] == sc["classificacao"]
    md = render_parecer_markdown(review, inp)
    assert "Score de Prontidão 5Cs + Altman Z''" in md
    assert "Justificativa" in md
    assert "Altman Z''" in md


def test_memorial_definitivo_contem_secao():
    """Projeto Definitivo renderiza a seção aditiva ao fim (numeração preservada)."""
    inp, kpis = _evaluate()
    html = render_projeto_definitivo(kpis, inp)
    assert "Score de Prontidão 5Cs + Altman Z&#x27;&#x27;" in html or "Score de Prontidão 5Cs + Altman Z''" in html
    assert "Altman Z&#x27;&#x27; — componentes" in html or "componentes projetados" in html
    # seção 26 pinada não se moveu
    assert '<h2><span class="sec-num">26.</span> Auditoria do Grafo</h2>' in html
