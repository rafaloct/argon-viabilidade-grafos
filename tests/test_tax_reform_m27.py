"""Testes dos blocos consultivos M27: regimes tributários, Reforma Tributária
(EC 132/2023 + LC 214/2025), TIR FCFF/FCFE e DSCR sobre CFADS."""

from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs


def _res(**kw):
    return FinancialViabilityDAG(MinimumViableProjectInputs(**kw)).evaluate()


def test_tir_fcff_fcfe_aditivas():
    res = _res()
    ind = res["indicadores_viabilidade"]
    # TIR do projeto (desalavancada) deve existir e ser positiva no caso charque
    assert ind["tir_projeto_fcff_pct"] > 0
    # TIR do acionista supera a do projeto pela alavancagem barata do FNO (8% a.a.)
    assert ind["tir_acionista_fcfe_pct"] > ind["tir_projeto_fcff_pct"]
    # TIR legada/híbrida preservada (Golden Master)
    assert abs(ind["tir_interna_6_anos_pct"] - 42.42) < 0.01


def test_icsd_cfads_completo():
    sol = _res()["solvencia_bancaria"]
    assert "cfads_rs" in sol and len(sol["cfads_rs"]) == 6
    assert "icsd_cfads_ano_a_ano" in sol
    assert sol["media_icsd_cfads"] > 0
    # CFADS <= EBITDA-IR (delta giro reduz o caixa disponível p/ dívida)
    assert sol["media_icsd_cfads"] <= sol["media_icsd"]


def test_regimes_tributarios_comparativo():
    reg = _res()["analise_regime_tributario"]
    assert len(reg["carga_ir_csll_legado_rs"]) == 6
    assert len(reg["irpj_csll_lucro_real_rs"]) == 6
    assert len(reg["irpj_csll_lucro_presumido_rs"]) == 6
    # Alíquota efetiva do Simples Anexo II dentro do intervalo legal (4%–14,7%)
    for a in reg["simples_anexo_ii_aliquota_efetiva_pct"]:
        assert 0 < a <= 14.7
    # Lucro Presumido/Lucro Real estatutários < convenção conservadora legada
    assert reg["irpj_csll_lucro_presumido_rs"][0] < reg["carga_ir_csll_legado_rs"][0]


def test_reforma_tributaria_cesta_basica_inferida():
    rt = _res()["reforma_tributaria_consumo"]
    # Charque (carne) integra a Cesta Básica Nacional → alíquota zero IBS/CBS
    assert rt["produto_cesta_basica_nacional"] is True
    assert rt["carga_iva_dual_estimada_pct"] == 0.0
    assert len(rt["cronograma_transicao"]) == 4
    assert "LC nº 214/2025" in rt["base_legal"]

    # Produto fora da cesta: sob override explícito, usa alíquota de referência
    rt2 = _res(produto_cesta_basica=False)["reforma_tributaria_consumo"]
    assert rt2["produto_cesta_basica_nacional"] is False
    assert rt2["carga_iva_dual_estimada_pct"] > 0


def test_golden_values_preserved():
    ind = _res()["indicadores_viabilidade"]
    assert abs(ind["vpl_liquido_12aa_rs"] - 417339.34) < 0.01
    assert abs(ind["payback_descontado_anos"] - 2.92) < 0.01
