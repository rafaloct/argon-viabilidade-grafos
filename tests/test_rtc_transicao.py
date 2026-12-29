"""TRIB-5 / fatia F2 do plano RTC (docs/vault/26_PLANO_RTC.md §7-F2):
transição do IVA dual opt-in — ``src/rtc_tables.py`` (snapshot offline,
padrão connectors_bcb), ``regime_consumo="iva_dual_transicao"`` e os
novos inputs ``ano_inicio_operacao``, ``codigo_ibge_municipio`` e
``cenario_aliquota_iva``.

Guardrail: todos os caminhos novos são opt-in — os defaults reproduzem o
Golden Master certificado (VPL R$ 354.310,08 corrigido / R$ 457.413,06
legado) e Usos == Fontes permanece invariante.
"""

import dataclasses
import datetime as _dt

import pytest

from src import rtc_tables
from src.engine import (
    FinancialViabilityDAG,
    MinimumViableProjectInputs,
    detect_missing_human_inputs,
)


def _res(**kw):
    return FinancialViabilityDAG(MinimumViableProjectInputs(**kw)).evaluate()


def _trans(**kw):
    kw.setdefault("regime_consumo", "iva_dual_transicao")
    return _res(**kw)


ANO_CORRENTE = _dt.datetime.now().year


# ---------------------------------------------------------------------------
# rtc_tables — tabelas e cronograma
# ---------------------------------------------------------------------------

def test_icms_modal_uf_tabela_27_ufs():
    assert len(rtc_tables.ICMS_UF_MODAL) == 27
    # TO corrige para 20% (Lei nº 4.141/2023) — requisito §7-F2
    assert rtc_tables.ICMS_UF_MODAL["TO"] == pytest.approx(0.20)
    assert rtc_tables.aliquota_icms_modal_uf("TO") == pytest.approx(0.20)
    assert rtc_tables.aliquota_icms_modal_uf("to") == pytest.approx(0.20)
    assert rtc_tables.aliquota_icms_modal_uf("SP") == pytest.approx(0.18)
    assert rtc_tables.aliquota_icms_modal_uf("ZZ", fallback=0.17) == 0.17
    assert rtc_tables.aliquota_icms_modal_uf(None) is None


def test_fase_transicao_boundaries():
    f = rtc_tables.fase_transicao
    assert f(2025)["fase"] == "ano_teste" and f(2026)["fase"] == "ano_teste"
    assert f(2026)["icms_fator"] == 1.0 and f(2026)["pis_cofins_fator"] == 1.0
    for ano in (2027, 2028):
        assert f(ano)["fase"] == "cbs_plena_ibs_teste"
        assert f(ano)["icms_fator"] == 1.0 and f(ano)["pis_cofins_fator"] == 0.0
    ramp = {2029: 0.9, 2030: 0.8, 2031: 0.7, 2032: 0.6}
    for ano, esperado in ramp.items():
        assert f(ano)["fase"] == "rampa_substituicao"
        assert f(ano)["icms_fator"] == pytest.approx(esperado)
        # rampa inversa: IBS sobe no complemento do ICMS
        assert f(ano)["ibs_fator"] == pytest.approx(round(1.0 - esperado, 2))
    for ano in (2033, 2040):
        assert f(ano)["fase"] == "regime_pleno"
        assert f(ano)["icms_fator"] == 0.0 and f(ano)["ibs_fator"] == 1.0


def test_aliquota_teste_2026_do_snapshot():
    ref = rtc_tables.aliquota_teste_2026()
    assert ref["cbs"] == pytest.approx(0.009)
    assert ref["ibs_uf"] == pytest.approx(0.001)
    assert ref["ibs_mun"] == pytest.approx(0.0)


def test_cenarios_aliquota_referencia():
    v, fonte = rtc_tables.aliquota_iva_referencia("trava_265", 0.265)
    assert v == pytest.approx(0.265) and "trava" in fonte
    v, fonte = rtc_tables.aliquota_iva_referencia("estresse_28", 0.265)
    assert v == pytest.approx(0.28)
    v, fonte = rtc_tables.aliquota_iva_referencia("manual", 0.30)
    assert v == pytest.approx(0.30) and "input" in fonte
    # oficial: base só tem ano-teste 2026 → fallback honesto à referência manual
    v, fonte = rtc_tables.aliquota_iva_referencia("oficial", 0.265)
    assert v == pytest.approx(0.265) and "nao_fixada" in fonte


def test_resolver_codigo_ibge():
    assert rtc_tables.resolver_codigo_ibge("Palmas", "TO") == 1721000
    assert rtc_tables.resolver_codigo_ibge("Araguaína", "TO") == 1702109
    assert rtc_tables.resolver_codigo_ibge("Cidade Inexistente XYZ", "TO") is None
    assert rtc_tables.resolver_codigo_ibge(None, "TO") is None


def test_classificar_ncm_cesta_e_reducao_parcial():
    info = rtc_tables.classificar_ncm("0210.20.00")
    assert info is not None and info["cclasstrib"] == "200003"
    assert info["aliquota_zero"] is True
    assert all(v == 100.0 for v in info["reducao_pct"].values())
    parcial = rtc_tables.classificar_ncm("04090000")  # mel, Anexo VII — redução 60% inequívoca (F05: 39269030 é ambíguo)
    assert parcial is not None and parcial["aliquota_zero"] is False
    assert parcial["reducao_pct"]["cbs"] == pytest.approx(60.0)
    assert rtc_tables.classificar_ncm("99999999") is None
    assert rtc_tables.classificar_ncm(None) is None


# ---------------------------------------------------------------------------
# Guardrail — Golden Master intacto (defaults e modos pré-existentes)
# ---------------------------------------------------------------------------

def test_golden_master_intacto_defaults():
    res = _res()
    assert abs(res["indicadores_viabilidade"]["vpl_liquido_12aa_rs"] - 354310.08) < 0.01
    assert "transicao_iva_dual" not in res["reforma_tributaria_consumo"]
    assert res["auditoria_grafo"]["iva_transicao_ativa"] is False
    assert res["auditoria_grafo"]["fonte_aliquota_icms"] == "input_aliquota_icms_vendas"
    leg = _res(corrigir_bugs_planilha_legada=False)
    assert abs(leg["indicadores_viabilidade"]["vpl_liquido_12aa_rs"] - 457413.06) < 0.01


def test_modos_preexistentes_intactos():
    # iva_dual e simples continuam exatamente como antes
    assert _res(regime_consumo="iva_dual")["dre_detalhada"]["deducoes_tributarias_rs"] == [0.0] * 6
    s = _res(regime_tributario="simples_anexo_ii")
    assert s["auditoria_grafo"]["regime_tributario_efetivo"] == "simples_anexo_ii"


# ---------------------------------------------------------------------------
# Modo de transição — blend ano a ano
# ---------------------------------------------------------------------------

def test_transicao_2027_a_2032_serie_completa():
    """Projeto FNO típico 2027-2032: atravessa 3 fases da transição."""
    res = _trans(ano_inicio_operacao=2027, produto_cesta_basica=False)
    bloco = res["reforma_tributaria_consumo"]["transicao_iva_dual"]
    assert bloco["ativa"] is True
    assert bloco["ano_inicio_operacao"] == 2027
    serie = bloco["serie_anual"]
    assert [s["ano_civil"] for s in serie] == [2027, 2028, 2029, 2030, 2031, 2032]
    # 2027-28: ICMS integral + CBS (ref−0,1pp) + IBS 0,1%; PIS/COFINS extintos
    for s in serie[:2]:
        assert s["fase"] == "cbs_plena_ibs_teste"
        assert s["icms_fator"] == 1.0 and s["pis_cofins_rs"] == 0.0
        assert s["cbs_pct"] == pytest.approx(0.265 * 0.34 * 100 - 0.1, abs=1e-3)
        assert s["ibs_uf_pct"] == pytest.approx(0.05) and s["ibs_mun_pct"] == pytest.approx(0.05)
    # 2029-32: ICMS/ISS 90→60% inverso; IBS sobe 10→40% da referência
    for s, fator_icms in zip(serie[2:], (0.9, 0.8, 0.7, 0.6)):
        assert s["fase"] == "rampa_substituicao"
        assert s["icms_fator"] == pytest.approx(fator_icms)
    assert serie[2]["ibs_uf_pct"] < serie[5]["ibs_uf_pct"]
    # dedução muda ano a ano (é o ponto da transição)
    ded = res["dre_detalhada"]["deducoes_tributarias_rs"]
    assert len(set(ded)) > 1


def test_transicao_2026_ano_teste_efeito_liquido_nulo():
    """Ano-teste 2026: CBS 0,9% + IBS 0,1% integralmente compensáveis —
    a dedução efetiva do ano 1 iguala o regime legado."""
    base = _res()
    res = _trans(ano_inicio_operacao=2026)
    serie = res["reforma_tributaria_consumo"]["transicao_iva_dual"]["serie_anual"]
    assert serie[0]["fase"] == "ano_teste"
    ded_ano1 = res["dre_detalhada"]["deducoes_tributarias_rs"][0]
    # dedução = ICMS (a 20% TO derivado) + PIS/COFINS integral; IVA por fora
    esperado = (
        base["analise_regime_tributario"]["icms_detalhado"]["recolher_rs"][0] / 0.17 * 0.20
        + base["dre_detalhada"]["receita_bruta_rs"][0] * 0.0265
    )
    assert ded_ano1 == pytest.approx(esperado, abs=0.02)


def test_transicao_2033_regime_pleno_sem_icms():
    res = _trans(ano_inicio_operacao=2033, produto_cesta_basica=False)
    serie = res["reforma_tributaria_consumo"]["transicao_iva_dual"]["serie_anual"]
    assert all(s["fase"] == "regime_pleno" for s in serie)
    assert all(s["icms_rs"] == 0.0 for s in serie)
    assert all(s["pis_cofins_rs"] == 0.0 for s in serie)
    # Regime pleno por fora (OT CFC nº 1/2026): deduções da DRE zeradas e
    # ROL == ROB; o IVA pleno com créditos (G4) só aparece na apuração por
    # fora — 0 < iva_liquido < débito bruto 26,5%×ROB
    assert res["dre_detalhada"]["deducoes_tributarias_rs"] == [0.0] * 6
    assert res["dre_detalhada"]["receita_liquida_rs"] == res["dre_detalhada"]["receita_bruta_rs"]
    rob = res["dre_detalhada"]["receita_bruta_rs"][0]
    assert 0.0 < serie[0]["iva_liquido_rs"] < rob * 0.265


def test_transicao_ano_default_e_ano_corrente():
    res = _trans()
    bloco = res["reforma_tributaria_consumo"]["transicao_iva_dual"]
    assert bloco["ano_inicio_operacao"] == ANO_CORRENTE
    assert bloco["serie_anual"][0]["ano_civil"] == ANO_CORRENTE


# ---------------------------------------------------------------------------
# G1 — ICMS derivado da UF
# ---------------------------------------------------------------------------

def test_icms_derivado_uf_to_20pct():
    res = _trans(ano_inicio_operacao=2027)
    aud = res["auditoria_grafo"]
    assert aud["aliquota_icms_operacao_efetiva"] == pytest.approx(0.20)
    assert aud["fonte_aliquota_icms"] == "tabela_modal_uf_comsefaz"
    det = res["analise_regime_tributario"]["icms_detalhado"]
    assert det["aliquota_icms_operacao_efetiva"] == pytest.approx(0.20)
    rob = res["dre_detalhada"]["receita_bruta_rs"][0]
    assert det["debito_vendas_rs"][0] == pytest.approx(rob * 0.20, abs=0.02)


def test_icms_override_manual_prevalece():
    res = _trans(ano_inicio_operacao=2027, aliquota_icms_vendas=0.19)
    assert res["auditoria_grafo"]["aliquota_icms_operacao_efetiva"] == pytest.approx(0.19)
    assert res["auditoria_grafo"]["fonte_aliquota_icms"] == "input_aliquota_icms_vendas"


def test_icms_outra_uf_deriva_tabela():
    res = _trans(ano_inicio_operacao=2027, uf="SP", municipio="São Paulo")
    assert res["auditoria_grafo"]["aliquota_icms_operacao_efetiva"] == pytest.approx(0.18)


# ---------------------------------------------------------------------------
# G4 — crédito de IVA espelhando icms_credito
# ---------------------------------------------------------------------------

def test_credito_iva_espelha_icms_simplificado():
    res = _trans(ano_inicio_operacao=2033, produto_cesta_basica=False)
    dag = FinancialViabilityDAG(
        MinimumViableProjectInputs(
            regime_consumo="iva_dual_transicao",
            ano_inicio_operacao=2033,
            produto_cesta_basica=False,
        )
    )
    dag.evaluate()
    deb = dag.nodes["iva_debito"][0]
    cred = dag.nodes["iva_credito_entradas"][0]
    # espelho simplificado: crédito de entradas à mesma alíquota efetiva
    serie = res["reforma_tributaria_consumo"]["transicao_iva_dual"]["serie_anual"]
    assert cred == pytest.approx(serie[0]["iva_credito_rs"], abs=0.02)
    assert dag.nodes["iva_liquido"][0] == pytest.approx(deb - cred)
    assert dag.nodes["iva_credito_ativo"][0] == 0.0


def test_credito_iva_espelha_icms_detalhado_ciap():
    res = _trans(
        ano_inicio_operacao=2033,
        produto_cesta_basica=False,
        icms_credito_detalhado=True,
    )
    bloco = res["reforma_tributaria_consumo"]["transicao_iva_dual"]
    assert "detalhado_l7" in bloco["creditos_iva_espelham_icms"]
    serie = bloco["serie_anual"]
    # espelho do CIAP: crédito do ativo nos anos 1-4, zero depois
    assert serie[0]["iva_credito_rs"] > _trans(
        ano_inicio_operacao=2033, produto_cesta_basica=False
    )["reforma_tributaria_consumo"]["transicao_iva_dual"]["serie_anual"][0]["iva_credito_rs"]


# ---------------------------------------------------------------------------
# NCM → classificação oficial (G3)
# ---------------------------------------------------------------------------

def test_ncm_precedencia_sobre_heuristica():
    # produto com nome fora das keywords, mas NCM da cesta básica → IVA zero
    res = _trans(
        ano_inicio_operacao=2033,
        produto_principal="Produto Industrial Genérico (kg)",
        ncm_produto="02102000",
    )
    rt = res["reforma_tributaria_consumo"]
    assert rt["produto_cesta_basica_nacional"] is True
    bloco = rt["transicao_iva_dual"]
    assert bloco["classificacao_ncm"]["cclasstrib"] == "200003"
    assert all(s["iva_efetivo_pct"] == 0.0 for s in bloco["serie_anual"])


def test_ncm_reducao_parcial_aplicada():
    res = _trans(
        ano_inicio_operacao=2033,
        produto_principal="Mel (kg)",
        produto_cesta_basica=False,
        ncm_produto="04090000",
    )
    serie = res["reforma_tributaria_consumo"]["transicao_iva_dual"]["serie_anual"]
    # IVA pleno 26,5% × (1 − 60%) = 10,6%
    assert serie[0]["iva_efetivo_pct"] == pytest.approx(10.6, abs=0.01)


def test_ncm_nao_mapeado_cai_na_heuristica():
    res = _trans(ano_inicio_operacao=2033, ncm_produto="99999999")
    rt = res["reforma_tributaria_consumo"]
    # "Charque" é detectado pela keyword — fallback honesto
    assert rt["produto_cesta_basica_nacional"] is True
    assert rt["transicao_iva_dual"]["classificacao_ncm"] is None


# ---------------------------------------------------------------------------
# Cenários e jurisdição
# ---------------------------------------------------------------------------

def test_cenario_estresse_28_eleva_iva_por_fora():
    ref = _trans(ano_inicio_operacao=2033, produto_cesta_basica=False)
    est = _trans(
        ano_inicio_operacao=2033, produto_cesta_basica=False,
        cenario_aliquota_iva="estresse_28",
    )
    bloco = est["reforma_tributaria_consumo"]["transicao_iva_dual"]
    assert bloco["aliquota_referencia_efetiva"] == pytest.approx(0.28)
    # Por fora: o estresse eleva o IVA a recolher (apuração), não a dedução
    # da DRE — que permanece zerada no regime pleno em ambos os cenários
    s_ref = ref["reforma_tributaria_consumo"]["transicao_iva_dual"]["serie_anual"]
    s_est = bloco["serie_anual"]
    assert s_est[0]["iva_liquido_rs"] > s_ref[0]["iva_liquido_rs"]
    assert est["dre_detalhada"]["deducoes_tributarias_rs"] == ref["dre_detalhada"]["deducoes_tributarias_rs"]


def test_cenario_manual_usa_aliquota_referencia_iva():
    res = _trans(
        ano_inicio_operacao=2033, produto_cesta_basica=False,
        cenario_aliquota_iva="manual", aliquota_referencia_iva=0.30,
    )
    bloco = res["reforma_tributaria_consumo"]["transicao_iva_dual"]
    assert bloco["aliquota_referencia_efetiva"] == pytest.approx(0.30)
    assert bloco["fonte_aliquota_referencia"] == "input_aliquota_referencia_iva"


def test_codigo_ibge_resolucao_e_override():
    res = _trans(ano_inicio_operacao=2027)
    bloco = res["reforma_tributaria_consumo"]["transicao_iva_dual"]
    assert bloco["codigo_ibge_municipio"] == 1721000
    assert bloco["codigo_ibge_fonte"] == "snapshot_rfb_municipio"
    res2 = _trans(ano_inicio_operacao=2027, codigo_ibge_municipio=1702109)
    bloco2 = res2["reforma_tributaria_consumo"]["transicao_iva_dual"]
    assert bloco2["codigo_ibge_municipio"] == 1702109
    assert bloco2["codigo_ibge_fonte"] == "input_codigo_ibge_municipio"
    assert res2["auditoria_grafo"]["codigo_ibge_municipio"] == 1702109


# ---------------------------------------------------------------------------
# Invariantes do motor no modo opt-in
# ---------------------------------------------------------------------------

def test_invariante_usos_fontes_transicao():
    for kw in (
        {"ano_inicio_operacao": 2026},
        {"ano_inicio_operacao": 2027, "produto_cesta_basica": False},
        {"ano_inicio_operacao": 2033, "icms_credito_detalhado": True},
    ):
        res = _trans(**kw)
        uf = res["usos_e_fontes"]
        assert abs(uf["usos_total_rs"] - uf["fontes_total_rs"]) < 0.02
        assert res["solvencia_bancaria"]["invariante_usos_fontes_residuo_rs"] < 0.01


def test_transicao_altera_vpl_e_mantem_nodes():
    base = _res()
    res = _trans(ano_inicio_operacao=2027)
    dag = FinancialViabilityDAG(
        MinimumViableProjectInputs(regime_consumo="iva_dual_transicao", ano_inicio_operacao=2027)
    )
    dag.evaluate()
    for node in ("iva_debito", "iva_credito_entradas", "iva_liquido",
                 "iva_credito_apropriar", "icms_transicao_part", "pis_cofins_part"):
        assert node in dag.nodes
    assert res["indicadores_viabilidade"]["vpl_liquido_12aa_rs"] != base["indicadores_viabilidade"]["vpl_liquido_12aa_rs"]


def test_missing_human_inputs_nao_afetado():
    missing = detect_missing_human_inputs(dataclasses.asdict(MinimumViableProjectInputs()))
    assert [m["node_id"] for m in missing] == ["cnpj_ou_cpf"]


def test_transicao_com_simples_das_unificado_prevalece():
    res = _trans(regime_tributario="simples_anexo_ii", ano_inicio_operacao=2027)
    das = res["analise_regime_tributario"]["das_simples_anexo_ii_rs"]
    ded = res["dre_detalhada"]["deducoes_tributarias_rs"]
    for t in range(6):
        assert ded[t] == pytest.approx(das[t], abs=0.02)
    assert res["reforma_tributaria_consumo"]["transicao_iva_dual"]["nota_simples"]
