"""Fatias Gemini F05–F11 (Desenvolve TO): NCM ambíguo/exceção, iva_dual
por cenário + red_fator (carga bruta), oficial→trava com revalidação,
cesta heurística acento/fronteira não confirmada, Simples sem iva_liquido
no giro, VaR/CVaR rotulados e seed/backend/falhas/quantil/Sobol N(d+2).
"""

from datetime import date

import pytest
from fastapi.testclient import TestClient

from src import qmc, rtc_tables
from src.api import MonteCarloRequest, SensitivityRequest, app
from src.engine import (
    FinancialViabilityDAG,
    MinimumViableProjectInputs,
    produto_cesta_basica_heuristica,
)


def _res(**kw):
    return FinancialViabilityDAG(MinimumViableProjectInputs(**kw)).evaluate()


def _dag(**kw):
    return FinancialViabilityDAG(MinimumViableProjectInputs(**kw))


# ---------------------------------------------------------------------------
# Golden Master default intacto
# ---------------------------------------------------------------------------

def test_golden_master_default_intacto():
    res = _res()
    assert abs(res["indicadores_viabilidade"]["vpl_liquido_12aa_rs"] - 354310.08) < 0.01
    assert res["reforma_tributaria_consumo"]["carga_iva_dual_estimada_pct"] == 0.0


# ---------------------------------------------------------------------------
# F05 — NCM com >1 CLTR distinto: ambíguo, candidatos, sem redução;
# exceção NCM aplicável exclui a classificação do prefixo
# ---------------------------------------------------------------------------

def test_f05_ncm_ambiguo_candidatos_sem_reducao():
    info = rtc_tables.classificar_ncm("39269030")
    assert info is not None
    assert info["ambiguo"] is True
    assert {c["cltr_id"] for c in info["candidatos"]} == {16, 41}
    assert info["cltr_id"] is None and info["cclasstrib"] is None
    assert info["aliquota_zero"] is False
    assert info["reducao_pct"] == {"cbs": 0.0, "ibs_uf": 0.0, "ibs_mun": 0.0}
    # Candidatos carregam a redução de cada enquadramento (60% × 100%).
    assert {c["reducao_pct"]["cbs"] for c in info["candidatos"]} == {60.0, 100.0}


def test_f05_ncm_inequivoco_e_excecao():
    cesta = rtc_tables.classificar_ncm("02102000")
    assert cesta["ambiguo"] is False and cesta["aliquota_zero"] is True
    assert cesta["cclasstrib"] == "200003"
    # 02074300 é exceção expressa do item da cesta (prefixo 0207): sem
    # redução, explicitamente — não volta pela heurística de nome.
    exc = rtc_tables.classificar_ncm("02074300")
    assert exc["excecao_ncm_aplicavel"] is True
    assert exc["aliquota_zero"] is False and exc["ambiguo"] is False
    assert exc["reducao_pct"] == {"cbs": 0.0, "ibs_uf": 0.0, "ibs_mun": 0.0}
    assert exc["excecoes_excluidas"]
    # Subcódigo não excetuado do mesmo prefixo segue na cesta.
    assert rtc_tables.classificar_ncm("02071400")["aliquota_zero"] is True
    assert rtc_tables.classificar_ncm("99999999") is None


def test_f05_engine_ambiguo_nao_aplica_reducao_nem_cesta():
    res = _res(
        regime_consumo="iva_dual",
        produto_principal="Charque (kg)",  # nome casaria a heurística
        ncm_produto="39269030",
    )
    rt = res["reforma_tributaria_consumo"]
    assert rt["produto_cesta_basica_nacional"] is False
    assert rt["produto_cesta_basica_fonte"] == "ncm_ambiguo_sem_reducao"
    assert rt["produto_cesta_basica_confirmado"] is False
    assert rt["classificacao_ncm"]["ambiguo"] is True
    rob0 = res["dre_detalhada"]["receita_bruta_rs"][0]
    assert res["dre_detalhada"]["deducoes_tributarias_rs"][0] == pytest.approx(rob0 * 0.265, abs=0.01)


# ---------------------------------------------------------------------------
# F06 — iva_dual por cenário + red_fator; carga bruta sem créditos
# ---------------------------------------------------------------------------

def test_f06_iva_dual_cenario_e_red_fator():
    # Estresse 28% (antes o iva_dual ignorava o cenário).
    res = _res(regime_consumo="iva_dual", produto_cesta_basica=False,
               cenario_aliquota_iva="estresse_28")
    rob0 = res["dre_detalhada"]["receita_bruta_rs"][0]
    assert res["dre_detalhada"]["deducoes_tributarias_rs"][0] == pytest.approx(rob0 * 0.28, abs=0.01)
    rt = res["reforma_tributaria_consumo"]
    assert rt["carga_iva_dual_estimada_pct"] == pytest.approx(28.0)
    assert rt["carga_iva_dual_tipo"] == "bruta_sem_creditos"
    assert "SEM créditos" in rt["carga_iva_dual_nota"]

    # Manual usa aliquota_referencia_iva.
    res_m = _res(regime_consumo="iva_dual", produto_cesta_basica=False,
                 cenario_aliquota_iva="manual", aliquota_referencia_iva=0.30)
    assert res_m["reforma_tributaria_consumo"]["carga_iva_dual_estimada_pct"] == pytest.approx(30.0)

    # Input explícito "não é cesta" cancela a alíquota zero do NCM.
    res_x = _res(regime_consumo="iva_dual", produto_cesta_basica=False,
                 ncm_produto="02102000")
    assert res_x["reforma_tributaria_consumo"]["carga_iva_dual_estimada_pct"] == pytest.approx(26.5)

    # Redução parcial inequívoca do NCM (Anexo VII, −60%): red_fator 0,4.
    res_r = _res(regime_consumo="iva_dual", produto_principal="Produto X",
                 subproduto_nome="Y", ncm_produto="04090000")
    rt_r = res_r["reforma_tributaria_consumo"]
    assert rt_r["classificacao_ncm"]["reducao_pct"]["cbs"] == pytest.approx(60.0)
    assert rt_r["carga_iva_dual_estimada_pct"] == pytest.approx(26.5 * 0.4)
    rob_r = res_r["dre_detalhada"]["receita_bruta_rs"][0]
    assert res_r["dre_detalhada"]["deducoes_tributarias_rs"][0] == pytest.approx(rob_r * 0.265 * 0.4, abs=0.01)


# ---------------------------------------------------------------------------
# F07 — oficial sem tabela → trava 0,265 coerente + revalidar_apos/alerta
# ---------------------------------------------------------------------------

def test_f07_oficial_sem_tabela_trava_coerente():
    valor, fonte = rtc_tables.aliquota_iva_referencia("oficial", 0.31)
    assert valor == pytest.approx(0.265)  # trava, não o manual_ref
    assert "trava" in fonte and "nao_fixada" in fonte
    # Demais cenários intactos.
    assert rtc_tables.aliquota_iva_referencia("trava_265", 0.31)[0] == pytest.approx(0.265)
    assert rtc_tables.aliquota_iva_referencia("manual", 0.31)[0] == pytest.approx(0.31)
    assert rtc_tables.aliquota_iva_referencia("estresse_28", 0.31)[0] == pytest.approx(0.28)

    antes = rtc_tables.revalidacao_referencia_iva("2026-12-15")
    assert antes["revalidar_apos"] == "2026-12-15"
    assert antes["alerta_vencido"] is False and antes["alerta"] is None
    depois = rtc_tables.revalidacao_referencia_iva("2026-12-26")
    assert depois["alerta_vencido"] is True and depois["alerta"]

    # No motor: cenário oficial com manual divergente usa 26,5% e expõe
    # revalidar_apos/alerta_vencido no bloco consultivo e na transição.
    res = _res(regime_consumo="iva_dual_transicao", produto_cesta_basica=False,
               cenario_aliquota_iva="oficial", aliquota_referencia_iva=0.31,
               ano_inicio_operacao=2033)
    rt = res["reforma_tributaria_consumo"]
    status = rt["aliquota_referencia_status"]
    assert status["aliquota_referencia_cenario_pct"] == pytest.approx(26.5)
    assert status["revalidar_apos"] == "2026-12-15"
    assert status["alerta_vencido"] is (date.today() > date(2026, 12, 15))
    trans = rt["transicao_iva_dual"]
    assert trans["aliquota_referencia_efetiva"] == pytest.approx(0.265)
    assert trans["revalidar_apos"] == "2026-12-15"
    assert trans["alerta_vencido"] is status["alerta_vencido"]


# ---------------------------------------------------------------------------
# F08 — cesta: acento + fronteira de palavra; heurística não confirmada
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("nome,esperado", [
    ("Açúcar cristal", True),
    ("Café torrado", True),
    ("Óleo de soja", True),
    ("Feijões carioca", True),
    ("Hortaliças frescas", True),
    ("Ovos caipira", True),
    ("Produto novo", False),       # "ovo" dentro de "novo" não casa
    ("Carneiro vivo", False),      # "carne" dentro de "carneiro" não casa
    ("Cafeína pura", False),       # "cafe" dentro de "cafeína" não casa
    ("Oleoso industrial", False),
    ("Tambor metálico", False),
])
def test_f08_heuristica_acento_e_fronteira(nome, esperado):
    assert produto_cesta_basica_heuristica(nome) is esperado


def test_f08_heuristica_rotulada_nao_confirmada():
    rt = _res(produto_principal="Açúcar cristal", subproduto_nome="")["reforma_tributaria_consumo"]
    assert rt["produto_cesta_basica_nacional"] is True
    assert rt["produto_cesta_basica_confirmado"] is False
    assert rt["produto_cesta_basica_fonte"] == "heuristica_palavra_chave_nao_confirmada"
    assert "NÃO confirmado" in rt["regra_cesta_basica"]

    rt2 = _res(produto_cesta_basica=True)["reforma_tributaria_consumo"]
    assert rt2["produto_cesta_basica_confirmado"] is True
    assert rt2["produto_cesta_basica_fonte"] == "input_explicito"


# ---------------------------------------------------------------------------
# F09 — Simples não soma iva_liquido no giro
# ---------------------------------------------------------------------------

def test_f09_simples_nao_soma_iva_liquido_no_giro():
    comum = dict(produto_cesta_basica=False, ano_inicio_operacao=2033)
    simples = _res(regime_tributario="simples_anexo_ii", **comum)
    simples_trans = _res(
        regime_tributario="simples_anexo_ii",
        regime_consumo="iva_dual_transicao", **comum,
    )
    # Giro idêntico com/sem a série consultiva de transição.
    assert (simples_trans["capital_giro_detalhado"]["impostos_a_recolher_rs"]
            == simples["capital_giro_detalhado"]["impostos_a_recolher_rs"])
    assert (simples_trans["capital_giro_detalhado"]["capital_giro_proprio_rs"]
            == simples["capital_giro_detalhado"]["capital_giro_proprio_rs"])
    assert simples_trans["capital_giro_detalhado"]["iva_credito_apropriar_rs"] == [0.0] * 6
    # A série consultiva existe e tem iva_liquido > 0 (não foi somado).
    serie = simples_trans["reforma_tributaria_consumo"]["transicao_iva_dual"]["serie_anual"]
    assert serie[0]["iva_liquido_rs"] > 0

    # Fora do Simples, a transição soma iva_liquido ao imposto de giro.
    trans = _res(regime_consumo="iva_dual_transicao", **comum)
    serie_t = trans["reforma_tributaria_consumo"]["transicao_iva_dual"]["serie_anual"]
    esperado = (trans["dre_detalhada"]["deducoes_tributarias_rs"][0]
                + serie_t[0]["iva_liquido_rs"]) * 15.0 / 360.0
    assert trans["capital_giro_detalhado"]["impostos_a_recolher_rs"][0] == pytest.approx(esperado, abs=0.05)


# ---------------------------------------------------------------------------
# F10 — VaR: queda_vs_base_p5, var_absoluto, cvar_95, método rotulado
# ---------------------------------------------------------------------------

def test_f10_var_cvar_rotulados():
    mc = _dag().monte_carlo_simulation(iterations=64, seed=42)
    p5 = mc["percentis"]["p5"]
    assert mc["queda_vs_base_p5_rs"] == pytest.approx(mc["vpl_base_rs"] - p5, abs=0.02)
    assert mc["var_absoluto_rs"] == pytest.approx(-p5, abs=0.02)
    # CVaR (expected shortfall) ≥ VaR absoluto, mesma convenção de sinal.
    assert mc["cvar_95_rs"] >= mc["var_absoluto_rs"] - 0.02
    assert mc["value_at_risk_95_rs"] == pytest.approx(max(0.0, mc["queda_vs_base_p5_rs"]), abs=0.02)
    bloco = mc["value_at_risk"]
    assert bloco["queda_vs_base_p5_rs"] == mc["queda_vs_base_p5_rs"]
    assert bloco["var_absoluto_rs"] == mc["var_absoluto_rs"]
    assert bloco["cvar_95_rs"] == mc["cvar_95_rs"]
    assert "expected shortfall" in bloco["metodo"]
    assert "interpolação linear" in mc["metodo"]["value_at_risk"]


# ---------------------------------------------------------------------------
# F11 — seed API/engine, backend+scipy_version, falhas, quantil, N(d+2)
# ---------------------------------------------------------------------------

def test_f11_seed_api_ge0_default_e_null():
    assert MonteCarloRequest().seed == 42
    assert MonteCarloRequest(seed=None).seed == 42
    assert MonteCarloRequest(seed=0).seed == 0
    assert SensitivityRequest(seed=None).seed == 42
    with pytest.raises(Exception):
        MonteCarloRequest(seed=-1)
    with pytest.raises(Exception):
        SensitivityRequest(seed=-5)

    client = TestClient(app)
    resp = client.post("/projects/monte-carlo",
                       json={"inputs": {}, "iterations": 16, "seed": None})
    assert resp.status_code == 200
    assert resp.json()["metodo"]["seed"] == 42
    resp_neg = client.post("/projects/monte-carlo",
                           json={"inputs": {}, "iterations": 16, "seed": -1})
    assert resp_neg.status_code == 422


def test_f11_engine_valida_seed_e_null_vira_42():
    dag = _dag()
    assert (dag.monte_carlo_simulation(iterations=32, seed=None)["media_vpl_rs"]
            == dag.monte_carlo_simulation(iterations=32, seed=42)["media_vpl_rs"])
    with pytest.raises(ValueError):
        dag.monte_carlo_simulation(iterations=16, seed=-1)
    with pytest.raises(ValueError):
        dag.sensitivity_analysis(sobol_n=8, seed=-1)
    assert qmc.validar_seed(None) == 42
    with pytest.raises(ValueError):
        qmc.validar_seed(True)


def test_f11_metodo_backend_scipy_version_e_falhas_mc(monkeypatch):
    dag = _dag()
    mc = dag.monte_carlo_simulation(iterations=32, seed=7)
    assert mc["metodo"]["backend"] == mc["metodo"]["amostrador"]
    assert mc["metodo"]["seed"] == 7
    assert mc["falhas_avaliacao"] == 0 and mc["taxa_falha_pct"] == 0.0
    if qmc.scipy_disponivel():
        assert mc["metodo"]["backend"] == "sobol_scramble_scipy"
        assert mc["metodo"]["scipy_version"] == qmc.scipy_version()
        assert mc["metodo"]["scipy_version"]

    # Falhas de avaliação são contadas, não silenciosamente descartadas.
    original = dag._eval_vpl_tir_payback
    chamadas = {"n": 0}

    def _falha_4(overrides):
        chamadas["n"] += 1
        if chamadas["n"] <= 4:
            return (None, None, None)
        return original(overrides)

    monkeypatch.setattr(dag, "_eval_vpl_tir_payback", _falha_4)
    mc_f = dag.monte_carlo_simulation(iterations=16, seed=42)
    assert mc_f["iteracoes_planejadas"] == 16
    assert mc_f["falhas_avaliacao"] == 4
    assert mc_f["iteracoes"] == 12
    assert mc_f["taxa_falha_pct"] == pytest.approx(25.0)
    assert mc_f["metodo"]["falhas_avaliacao"] == 4


def test_f11_quantil_interpolacao_linear():
    assert qmc.quantil_interpolado([0.0, 10.0, 20.0, 30.0], 0.05) == pytest.approx(1.5)
    assert qmc.quantil_interpolado([0.0, 10.0], 0.5) == pytest.approx(5.0)
    assert qmc.quantil_interpolado([5.0], 0.95) == pytest.approx(5.0)
    assert qmc.quantil_interpolado([0.0, 10.0, 20.0], 0.0) == pytest.approx(0.0)
    assert qmc.quantil_interpolado([0.0, 10.0, 20.0], 1.0) == pytest.approx(20.0)


def test_f11_sobol_avaliacoes_n_d_mais_2():
    sens = _dag().sensitivity_analysis(
        sobol_n=8, seed=None,
        parameters=["preco_venda_principal_kg", "preco_materia_prima_kg"],
    )
    metodo = sens["metodo"]
    assert metodo["n_base"] == 8 and metodo["dimensoes"] == 2
    assert metodo["avaliacoes_modelo"] == 8 * (2 + 2)  # N(d+2), não N(2d+2)
    assert metodo["avaliacoes_planejadas"] == 32
    assert metodo["falhas_avaliacao"] == 0
    assert metodo["seed"] == 42
    assert metodo["backend"] == qmc.amostrador_nome()
    if qmc.scipy_disponivel():
        assert metodo["scipy_version"] == qmc.scipy_version()
