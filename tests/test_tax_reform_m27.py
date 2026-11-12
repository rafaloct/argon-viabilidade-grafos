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
    assert len(reg["carga_ir_csll_referencia_legado_rs"]) == 6
    assert len(reg["irpj_csll_lucro_real_rs"]) == 6
    assert len(reg["irpj_csll_lucro_presumido_rs"]) == 6
    assert len(reg["irpj_csll_efetivo_rs"]) == 6
    # Alíquota efetiva do Simples Anexo II dentro do intervalo legal (4%–14,7%)
    for a in reg["simples_anexo_ii_aliquota_efetiva_pct"]:
        assert 0 < a <= 14.7
    # Lucro Presumido/Lucro Real estatutários < convenção conservadora legada
    assert reg["irpj_csll_lucro_presumido_rs"][0] < reg["carga_ir_csll_referencia_legado_rs"][0]


def test_regime_lucro_real_efetivo():
    res = _res(regime_tributario="lucro_real")
    assert res["auditoria_grafo"]["regime_tributario_efetivo"] == "lucro_real"
    dre = res["dre_detalhada"]
    # CSLL estatutária = 9% do lucro operacional positivo (≠ 9,09% legado)
    rob = dre["receita_bruta_rs"][0]
    assert dre["csll_rs"][0] >= 0
    # IRPJ = 15% + 10% sobre excedente de R$ 240 mil
    llair_ok = all(dre["irpj_rs"][t] >= 0 for t in range(6))
    assert llair_ok
    # Modo efetivo altera o resultado (≠ legado 42,42%)
    assert res["indicadores_viabilidade"]["tir_interna_6_anos_pct"] != 42.42


def test_regime_lucro_presumido_efetivo():
    res = _res(regime_tributario="lucro_presumido")
    dre = res["dre_detalhada"]
    rob = dre["receita_bruta_rs"][0]
    # CSLL = 9% × 12% da receita bruta (presunção industrial)
    assert abs(dre["csll_rs"][0] - rob * 0.12 * 0.09) < 1.0
    # IRPJ = 15% × 8% da receita (+ adicional se base > 240k)
    base = rob * 0.08
    esperado = base * 0.15 + max(0.0, base - 240_000.0) * 0.10
    assert abs(dre["irpj_rs"][0] - esperado) < 1.0


def test_regime_simples_efetivo():
    res = _res(regime_tributario="simples_anexo_ii")
    dre = res["dre_detalhada"]
    # DAS unificado zera IRPJ/CSLL no DRE e entra como dedução de vendas
    assert all(v == 0 for v in dre["irpj_rs"])
    assert all(v == 0 for v in dre["csll_rs"])
    reg = res["analise_regime_tributario"]
    assert abs(dre["deducoes_tributarias_rs"][0] - reg["das_simples_anexo_ii_rs"][0]) < 0.5


def test_regime_iva_dual_cesta_basica_efetivo():
    res = _res(regime_consumo="iva_dual")
    dre = res["dre_detalhada"]
    # Charque ∈ Cesta Básica (Anexo I LC 214/2025) → IVA 0% → sem dedução de vendas
    assert all(v == 0 for v in dre["deducoes_tributarias_rs"])
    assert dre["receita_liquida_rs"][0] == dre["receita_bruta_rs"][0]

    # Fora da cesta básica: aplica alíquota de referência sobre a ROB
    res2 = _res(regime_consumo="iva_dual", produto_cesta_basica=False)
    dre2 = res2["dre_detalhada"]
    assert abs(dre2["deducoes_tributarias_rs"][0] - dre2["receita_bruta_rs"][0] * 0.265) < 1.0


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


def test_orcamento_discriminado_m30():
    res = _res(
        itens_investimento=[
            {"categoria": "maquinas_equipamentos", "descricao": "Tambor", "quantidade": 1, "valor_unitario": 16000.0},
            {"categoria": "veiculo", "descricao": "Utilitário", "quantidade": 1, "valor_unitario": 90000.0},
        ],
        quadro_pessoal=[
            {"funcao": "Aux. Produção", "quantidade": 10, "salario_mensal": 170.0, "tipo": "MOD"},
            {"funcao": "Guarda", "quantidade": 1, "salario_mensal": 150.0, "tipo": "MOI"},
        ],
        programa_fomento="FCO",
    )
    det = res["detalhamento_pessoal"]
    # MOD = 10×170×13 = 22.100; MOI = 150×13 = 1.950
    assert abs(det["folha_direta_anual_rs"] - 22100.0) < 0.01
    assert abs(det["folha_indireta_anual_rs"] - 1950.0) < 0.01
    assert res["capa_documento"]["programa_fomento"] == "FCO"
    assert len(res["detalhamento_capex"]["itens"]) == 2
    # veículo (20%/ano) entra na depreciação fiscal
    assert res["dre_detalhada"]["depreciacao_fiscal_rs"][0] > 18000.0


def test_missing_inputs_modo_itemizado():
    from src.engine import detect_missing_human_inputs
    import dataclasses
    # defaults agregados → só CNPJ pendente (derivação lógica preservada)
    missing = detect_missing_human_inputs(dataclasses.asdict(MinimumViableProjectInputs()))
    assert [m["node_id"] for m in missing] == ["cnpj_ou_cpf"]


def test_tma_wacc_altera_vpl_e_fixo_preserva_golden():
    base = _res()
    aud = base["auditoria_grafo"]
    # Método default "fixo" reproduz exatamente a TMA legada de 12% a.a.
    assert aud["metodo_tma"] == "fixo"
    assert aud["tma_efetiva_aa"] == 0.12
    assert abs(base["indicadores_viabilidade"]["vpl_liquido_12aa_rs"] - 417339.34) < 0.01

    # WACC: dívida FNO barata (8% × (1−34%)) puxa a TMA efetiva para baixo → VPL sobe
    wacc = _res(metodo_tma="wacc")
    aud_w = wacc["auditoria_grafo"]
    assert aud_w["metodo_tma"] == "wacc"
    assert aud_w["tma_efetiva_aa"] < 0.12
    assert aud_w["custo_capital"]["custo_divida_pos_imposto_aa"] == round(0.08 * 0.66, 4)
    vpl_wacc = wacc["indicadores_viabilidade"]["vpl_liquido_12aa_rs"]
    assert vpl_wacc != 417339.34
    assert vpl_wacc > base["indicadores_viabilidade"]["vpl_liquido_12aa_rs"]


def test_politica_dscr_default_aprovado():
    pol = _res()["solvencia_bancaria"]["politica"]
    assert pol["piso_dscr"] == 1.30
    assert pol["dscr_minimo_observado"] >= 1.30
    assert pol["anos_abaixo_do_piso"] == []
    assert pol["aprovado"] is True

    # Piso draconiano acima do DSCR mínimo reprova o projeto
    pol2 = _res(dscr_minimo_politica=99.0)["solvencia_bancaria"]["politica"]
    assert pol2["aprovado"] is False
    assert len(pol2["anos_abaixo_do_piso"]) > 0


def test_analise_estresse_quatro_cenarios():
    res = _res()
    est = res["analise_estresse"]
    for nome in ("receita_-10pct", "capex_+15pct", "mp_+10pct", "rampup_atrasado"):
        assert nome in est
        c = est[nome]
        assert c != "erro"
        for k in ("vpl_liquido_rs", "tir_pct", "payback_descontado_anos", "viavel"):
            assert k in c
        assert c["viavel"] == (c["vpl_liquido_rs"] > 0)

    vpl_base = res["indicadores_viabilidade"]["vpl_liquido_12aa_rs"]
    # CAPEX +15% eleva o investimento total e reduz o VPL líquido
    assert est["capex_+15pct"]["vpl_liquido_rs"] < vpl_base
    # Choques de margem também deterioram o VPL
    assert est["receita_-10pct"]["vpl_liquido_rs"] < vpl_base
    assert est["mp_+10pct"]["vpl_liquido_rs"] < vpl_base


def test_cronograma_mensal_m32():
    res = _res()
    cm = res["cronograma_mensal_divida"]
    assert len(cm) == 72
    # 3 desembolsos somam o financiamento total
    desemb = sum(x["desembolso_rs"] for x in cm)
    assert abs(desemb - res["usos_e_fontes"]["financiamento_fomento_rs"]) < 1.0
    # saldo zera no mês 72 e giro amortiza nos meses 13-24
    assert cm[71]["saldo_devedor_rs"] == 0.0
    assert cm[23]["saldo_devedor_rs"] < cm[12]["saldo_devedor_rs"]
    # split realizado x a realizar fecha com usos/fontes
    sp = res["usos_fontes_split_realizado"]
    uf = res["usos_e_fontes"]
    assert abs(sp["usos_realizado_rs"] + sp["usos_a_realizar_rs"] - uf["usos_total_rs"]) < 0.01
    assert abs(sp["fontes_realizado_rs"] + sp["fontes_a_realizar_rs"] - uf["fontes_total_rs"]) < 0.01


def test_embalagem_e_missing_inputs_itemizado():
    import dataclasses
    from src.engine import detect_missing_human_inputs
    res = _res()
    emb = res["embalagem_detalhada"]
    # componentes somam o custo total de embalagem
    for t in range(6):
        assert abs(emb["saco_vacuo_30kg_rs"][t] + emb["saco_1kg_rs"][t]
                   + emb["caixa_papelao_rs"][t] - emb["custo_total_rs"][t]) < 0.01
    # payload com só itens_investimento → orcamento_capex satisfeito
    p = dataclasses.asdict(MinimumViableProjectInputs())
    p["itens_investimento"] = [{"categoria": "veiculo", "descricao": "x", "quantidade": 1, "valor_unitario": 1000}]
    missing = detect_missing_human_inputs(p)
    assert "orcamento_capex" not in [m["node_id"] for m in missing]


def test_l2_csll_em_caixa_opt_in():
    """L2 (vault doc 15): CSLL sai de caixa com a convenção competência→caixa
    +1 ano, idêntica ao IRPJ (csll_pago[t] = csll[t-1]). Opt-in: o default
    preserva o Golden Master e a série de saídas sem CSLL explícita."""
    base = _res()
    opt = _res(csll_em_caixa=True)

    # Convenções expostas no bloco de auditoria
    assert base["auditoria_grafo"]["csll_em_caixa"] is False
    assert opt["auditoria_grafo"]["csll_em_caixa"] is True

    # Default: série de saídas sem CSLL explícita (toda zero) e golden intacto
    assert base["fluxo_caixa_detalhado"]["csll_pago_rs"] == [0.0] * 6
    assert abs(base["indicadores_viabilidade"]["vpl_liquido_12aa_rs"] - 417339.34) < 0.01

    # Convenção +1 ano: csll_pago[t] = csll[t-1] (ano 1 = 0)
    fc = opt["fluxo_caixa_detalhado"]
    csll_dre = opt["dre_detalhada"]["csll_rs"]
    esperado = [0.0] + csll_dre[:-1]
    for t in range(6):
        assert abs(fc["csll_pago_rs"][t] - esperado[t]) < 0.02

    # CSLL aparece como saída: pagamentos sobem exatamente pela csll_pago
    for t in range(6):
        delta = (
            fc["pagamentos_totais_fc_rs"][t]
            - base["fluxo_caixa_detalhado"]["pagamentos_totais_fc_rs"][t]
        )
        assert abs(delta - fc["csll_pago_rs"][t]) < 0.02

    # DRE/lucro intactos; VPL/TIR/payback caem vs base (mais caixa pago)
    assert opt["dre_detalhada"] == base["dre_detalhada"]
    ind_b, ind_o = base["indicadores_viabilidade"], opt["indicadores_viabilidade"]
    assert ind_o["vpl_liquido_12aa_rs"] < ind_b["vpl_liquido_12aa_rs"]
    assert ind_o["tir_interna_6_anos_pct"] < ind_b["tir_interna_6_anos_pct"]
    assert ind_o["payback_descontado_anos"] >= ind_b["payback_descontado_anos"]


def test_l3_pro_labore_fixo_opt_in():
    """L3 (vault doc 15): pro_labore_classificacao="fixo" migra o pró-labore da
    parcela variável para custos fixos no cálculo de PEO/PEF — apenas
    classificação para ponto de equilíbrio; DRE, fluxo e VPL inalterados."""
    base = _res()
    fixo = _res(pro_labore_classificacao="fixo")

    # Convenções expostas no bloco de auditoria
    assert base["auditoria_grafo"]["pro_labore_classificacao"] == "variavel"
    assert fixo["auditoria_grafo"]["pro_labore_classificacao"] == "fixo"

    # Pró-labore (R$ 28.800/ano) migra para custos fixos → PEO/PEF sobem
    pro_labore_anual = 2_400.0 * 12.0
    for t in range(6):
        assert fixo["projecao_anual"]["peo_rs"][t] > base["projecao_anual"]["peo_rs"][t]
        assert fixo["projecao_anual"]["pef_rs"][t] > base["projecao_anual"]["pef_rs"][t]
    # Margem de contribuição aumenta pelo pró-labore excluído dos variáveis
    dag_b = FinancialViabilityDAG(MinimumViableProjectInputs())
    dag_b.evaluate()
    dag_f = FinancialViabilityDAG(MinimumViableProjectInputs(pro_labore_classificacao="fixo"))
    dag_f.evaluate()
    for t in range(6):
        delta_mc = dag_f.nodes["margem_contribuicao"][t] - dag_b.nodes["margem_contribuicao"][t]
        assert abs(delta_mc - pro_labore_anual) < 0.01
        delta_cf = dag_f.nodes["custos_fixos_anual"][t] - dag_b.nodes["custos_fixos_anual"][t]
        assert abs(delta_cf - pro_labore_anual) < 0.01

    # Classificação exclusiva de ponto de equilíbrio: DRE, fluxo e indicadores
    # de caixa (VPL/TIR/payback) permanecem inalterados — golden preservado.
    assert fixo["dre_detalhada"] == base["dre_detalhada"]
    assert fixo["fluxo_caixa_detalhado"] == base["fluxo_caixa_detalhado"]
    ind_b, ind_f = base["indicadores_viabilidade"], fixo["indicadores_viabilidade"]
    assert ind_f["vpl_liquido_12aa_rs"] == ind_b["vpl_liquido_12aa_rs"]
    assert ind_f["tir_interna_6_anos_pct"] == ind_b["tir_interna_6_anos_pct"]
    assert ind_f["payback_descontado_anos"] == ind_b["payback_descontado_anos"]
    assert abs(ind_b["vpl_liquido_12aa_rs"] - 417339.34) < 0.01
