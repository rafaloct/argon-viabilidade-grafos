"""Testes do enquadramento legal oficial (GAP-04 / DIV-04):
- Fundos constitucionais (FNO/FCO/FNE/BNDES)
- 6 faixas oficiais FNO / BNDES (incl. Pequena-Média R$ 4,8M–16M, Médio I, Médio II, Grande > R$ 300M)
- Grupo Econômico (rob_grupo_economico_rs e coligadas >= 10% ou função de ingerência)
- Regras rurais RABAP (redutor 50% nas 6 atividades, condomínio maior RBA, cooperativas 70% + 1 Grande contamina)
- Integração com FinancialViabilityDAG, Check_up BASA Trava #1 e Golden Master intacto.
"""

import pytest

from src.documents import render_carta_consulta
from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs
from src.legal import (
    ATIVIDADES_RABAP_REDUTOR_50,
    FAIXAS_PORTE_OFICIAL,
    match_financing_lines,
    resolver_atividade_rabap_redutor_50,
)


def _match(uf="TO", rob=1_000_000.0, setor="INDUSTRIA", inovacao=False, **kwargs):
    return match_financing_lines(
        uf=uf, setor=setor, possui_inovacao_pdi=inovacao, rob_ano1=rob, **kwargs
    )


def _linhas(result):
    return [l["linha"] for l in result["linhas_elegiveis"]]


def test_to_maps_to_fno_with_alerta():
    res = _match(uf="TO")
    assert res["fundo_constitucional_competente"] == "FNO"
    assert "FNO" in res["alerta_jurisdicao_planilha"]


def test_go_maps_to_fco():
    assert _match(uf="GO")["fundo_constitucional_competente"] == "FCO"


def test_ba_maps_to_fne():
    assert _match(uf="BA")["fundo_constitucional_competente"] == "FNE"


def test_sp_maps_to_bndes_agencia():
    res = _match(uf="SP")
    assert res["fundo_constitucional_competente"] == "BNDES / Agência Estadual"


def test_tabela_oficial_tem_6_faixas_fno_bndes():
    assert len(FAIXAS_PORTE_OFICIAL) == 6
    assert [f["codigo"] for f in FAIXAS_PORTE_OFICIAL] == [
        "MINI_MICRO",
        "PEQUENO",
        "PEQUENO_MEDIO",
        "MEDIO_I",
        "MEDIO_II",
        "GRANDE",
    ]


@pytest.mark.parametrize(
    "rob,expected_text,expected_code,vedacao_importados",
    [
        (81_000, "MEI", "MINI_MICRO", False),
        (81_001, "Microempresa", "MINI_MICRO", False),
        (360_000, "Microempresa", "MINI_MICRO", False),
        (360_001, "Empresa de Pequeno Porte", "PEQUENO", False),
        (4_800_000, "Empresa de Pequeno Porte", "PEQUENO", False),
        (4_800_001, "Pequena-Média Empresa", "PEQUENO_MEDIO", False),
        (16_000_000, "Pequena-Média Empresa", "PEQUENO_MEDIO", False),
        (16_000_001, "Médio Porte I", "MEDIO_I", True),
        (90_000_000, "Médio Porte I", "MEDIO_I", True),
        (90_000_001, "Médio Porte II", "MEDIO_II", True),
        (300_000_000, "Médio Porte II", "MEDIO_II", True),
        (300_000_001, "Grande Empresa", "GRANDE", True),
    ],
)
def test_porte_thresholds_6_faixas_oficiais(rob, expected_text, expected_code, vedacao_importados):
    res = _match(rob=rob)
    assert expected_text in res["enquadramento_societario_tributario"]
    assert res["porte_fno_codigo"] == expected_code
    det = res["enquadramento_detalhado"]
    assert det["vedacao_maquinas_importadas_ativa"] is vedacao_importados


def test_faixa_pequena_media_4_8m_a_16m_limites_e_nacionalizacao():
    res = _match(rob=10_000_000.0)
    assert res["porte_fno_codigo"] == "PEQUENO_MEDIO"
    assert "Pequena-Média" in res["enquadramento_societario_tributario"]
    det = res["enquadramento_detalhado"]
    assert det["limite_giro_fno_baixa_renda_rs"] == 9_000_000.0
    assert det["limite_giro_fno_outras_loc_rs"] == 7_000_000.0
    assert det["vedacao_maquinas_importadas_ativa"] is False
    # Acima de R$ 16M ativa vedação de máquinas importadas (< 60% nacionalização)
    res_acima = _match(rob=16_000_001.0)
    assert res_acima["porte_fno_codigo"] == "MEDIO_I"
    assert res_acima["enquadramento_detalhado"]["vedacao_maquinas_importadas_ativa"] is True


def test_pronampe_only_when_rob_up_to_4_8m():
    assert any("Pronampe" in l for l in _linhas(_match(rob=4_800_000)))
    assert not any("Pronampe" in l for l in _linhas(_match(rob=4_800_001)))


def test_finep_only_with_innovation_or_cti_sector():
    assert any("FINEP" in l for l in _linhas(_match(inovacao=True)))
    assert any("FINEP" in l for l in _linhas(_match(setor="INOVACAO_CTI")))
    assert not any("FINEP" in l for l in _linhas(_match(inovacao=False, setor="INDUSTRIA")))


# ==============================================================================
# Grupo Econômico (>= 10% do capital ou função de ingerência)
# ==============================================================================

def test_grupo_economico_rob_direto_usa_max_e_reenquadra():
    # Proponente isolada seria EPP (R$ 2M), mas Grupo Econômico tem R$ 12M -> Pequena-Média
    res = _match(rob=2_000_000.0, rob_grupo_economico_rs=12_000_000.0)
    assert res["porte_fno_codigo"] == "PEQUENO_MEDIO"
    det = res["enquadramento_detalhado"]
    assert det["criterio_determinante"] == "GRUPO_ECONOMICO"
    assert det["rob_enquadramento_rs"] == 12_000_000.0
    assert det["reenquadrado"] is True
    assert det["reenquadrado_por_grupo_economico"] is True
    assert det["grupo_economico"]["aplicado"] is True
    # Deixa de ser elegível ao Pronampe
    assert not any("Pronampe" in l for l in _linhas(res))


def test_grupo_economico_menor_que_proponente_preserva_max():
    res = _match(rob=8_000_000.0, rob_grupo_economico_rs=3_000_000.0)
    assert res["porte_fno_codigo"] == "PEQUENO_MEDIO"
    assert res["enquadramento_detalhado"]["rob_enquadramento_rs"] == 8_000_000.0
    assert res["enquadramento_detalhado"]["grupo_economico"]["aplicado"] is False


def test_grupo_economico_coligadas_regra_10pct_e_ingerencia():
    # Proponente R$ 2M + coligada A (10% exato -> ENTRA, R$ 4M)
    # + coligada B (9.9% sem ingerência -> FORA, R$ 50M)
    # + coligada C (5% COM ingerência -> ENTRA, R$ 12M)
    # Total grupo = 2M + 4M + 12M = R$ 18M -> MEDIO_I (vedação importados ativa)
    res = _match(
        rob=2_000_000.0,
        empresas_grupo_economico=[
            {"razao_social": "Coligada 10%", "pct_participacao": 10.0, "ingerencia": False, "rob_anual_rs": 4_000_000.0},
            {"razao_social": "Investida 9.9%", "pct_participacao": 9.9, "ingerencia": False, "rob_anual_rs": 50_000_000.0},
            {"razao_social": "Gerida 5%", "pct_participacao": 5.0, "ingerencia": True, "rob_anual_rs": 12_000_000.0},
        ],
    )
    assert res["porte_fno_codigo"] == "MEDIO_I"
    det = res["enquadramento_detalhado"]
    assert det["rob_enquadramento_rs"] == 18_000_000.0
    assert det["vedacao_maquinas_importadas_ativa"] is True
    ge = det["grupo_economico"]
    assert ge["empresas_consideradas_qtd"] == 2
    assert ge["empresas_desconsideradas_qtd"] == 1
    assert ge["rob_coligadas_qualificadas_rs"] == 16_000_000.0
    assert ge["empresas_desconsideradas"][0]["razao_social"] == "Investida 9.9%"


# ==============================================================================
# RABAP Rural — Redutor 50% (6 atividades), Condomínio e Cooperativas (70%)
# ==============================================================================

def test_catalogo_6_atividades_rabap_redutor_50():
    assert len(ATIVIDADES_RABAP_REDUTOR_50) == 6
    for alias, expected in [
        ("avicultura não integrada", "AVICULTURA_NAO_INTEGRADA"),
        ("pecuária leiteira", "PECUARIA_LEITEIRA"),
        ("leite", "PECUARIA_LEITEIRA"),
        ("olericultura", "OLERICULTURA"),
        ("sericicultura", "SERICICULTURA"),
        ("suinocultura", "SUINOCULTURA"),
        ("piscicultura", "PISCICULTURA_AQUICULTURA"),
        ("aquicultura", "PISCICULTURA_AQUICULTURA"),
    ]:
        assert resolver_atividade_rabap_redutor_50(alias) == expected

    # Atividades que NÃO têm redutor de 50%
    assert resolver_atividade_rabap_redutor_50("avicultura integrada") is None
    assert resolver_atividade_rabap_redutor_50("soja") is None
    assert resolver_atividade_rabap_redutor_50("pecuaria_corte") is None


def test_rabap_pecuaria_leiteira_redutor_50_reduz_porte():
    # Leite com R$ 8M bruto -> sem redutor seria Pequena-Média; com redutor 50% = R$ 4M -> PEQUENO
    res = _match(
        setor="AGROPECUARIA",
        rob=8_000_000.0,
        atividade_rural_rabap="pecuaria_leiteira",
    )
    assert res["porte_fno_codigo"] == "PEQUENO"
    det = res["enquadramento_detalhado"]
    assert det["criterio_determinante"] == "RABAP_REDUTOR_50"
    assert det["rob_enquadramento_rs"] == 4_000_000.0
    rabap = det["rabap_rural"]
    assert rabap["redutor_50_aplicado"] is True
    assert rabap["atividade_redutor_50_canonica"] == "PECUARIA_LEITEIRA"
    assert rabap["rabap_bruta_rs"] == 8_000_000.0
    assert rabap["rabap_ajustada_rs"] == 4_000_000.0


def test_rabap_piscicultura_redutor_50_e_outras_receitas_rurais():
    # Piscicultura R$ 18M + outras receitas rurais R$ 2M = R$ 20M bruto -> 50% = R$ 10M -> PEQUENO_MEDIO
    # (abaixo de R$ 16M, afastando vedação de máquinas importadas!)
    res = _match(
        setor="AGROPECUARIA",
        rob=18_000_000.0,
        outras_receitas_rurais_rs=2_000_000.0,
        atividade_rural_rabap="piscicultura",
    )
    assert res["porte_fno_codigo"] == "PEQUENO_MEDIO"
    det = res["enquadramento_detalhado"]
    assert det["rob_enquadramento_rs"] == 10_000_000.0
    assert det["vedacao_maquinas_importadas_ativa"] is False
    assert det["rabap_rural"]["atividade_redutor_50_canonica"] == "PISCICULTURA_AQUICULTURA"
    assert det["rabap_rural"]["rendas_trabalho_assalariado_excluidas"] is True


def test_rabap_ampliacao_usa_rba_ultimo_exercicio():
    res = _match(
        setor="AGROPECUARIA",
        rob=10_000_000.0,
        finalidade_projeto_rural="AMPLIACAO",
        rba_ultimo_exercicio_rs=3_000_000.0,
    )
    assert res["porte_fno_codigo"] == "PEQUENO"
    assert res["enquadramento_detalhado"]["rob_enquadramento_rs"] == 3_000_000.0
    assert res["enquadramento_detalhado"]["rabap_rural"]["usou_rba_ultimo_exercicio"] is True


def test_condominio_rural_assume_maior_rba_dos_integrantes():
    # Projeto coletivo tem R$ 1M, mas um condômino detém R$ 12M de RBA -> Pequena-Média
    res = _match(
        setor="AGROPECUARIA",
        rob=1_000_000.0,
        tipo_entidade_rural="CONDOMINIO",
        condominos_rba_rs=[300_000.0, 2_500_000.0, {"nome": "Condômino C", "rba_rs": 12_000_000.0}],
    )
    assert res["porte_fno_codigo"] == "PEQUENO_MEDIO"
    det = res["enquadramento_detalhado"]
    assert det["criterio_determinante"] == "CONDOMINIO_MAIOR_RBA"
    assert det["rob_enquadramento_rs"] == 12_000_000.0
    assert det["rabap_rural"]["condominio"]["qtd_condominos"] == 3
    assert det["rabap_rural"]["condominio"]["maior_rba_bruta_rs"] == 12_000_000.0


def test_cooperativa_regra_70pct_progressiva():
    # 75% Mini -> MINI_MICRO
    r_mini = _match(
        setor="AGROPECUARIA",
        rob=10_000_000.0,
        tipo_entidade_rural="COOPERATIVA",
        quadro_associados_portes={"MINI": 75, "PEQUENO": 20, "PEQUENO_MEDIO": 5},
    )
    assert r_mini["porte_fno_codigo"] == "MINI_MICRO"
    assert r_mini["enquadramento_detalhado"]["criterio_determinante"] == "COOPERATIVA_REGRA_70"

    # 50% Mini + 25% Pequeno = 75% >= 70% -> PEQUENO
    r_peq = _match(
        setor="AGROPECUARIA",
        rob=10_000_000.0,
        tipo_entidade_rural="COOPERATIVA",
        quadro_associados_portes={"MINI": 50, "PEQUENO": 25, "PEQUENO_MEDIO": 25},
    )
    assert r_peq["porte_fno_codigo"] == "PEQUENO"

    # 30% Mini + 30% Pequeno + 15% Pequeno-Médio = 75% >= 70% -> PEQUENO_MEDIO
    r_pm = _match(
        setor="AGROPECUARIA",
        rob=1_000_000.0,
        tipo_entidade_rural="ASSOCIACAO",
        quadro_associados_portes={"MINI": 30, "PEQUENO": 30, "PEQUENO_MEDIO": 15, "MEDIO": 25},
    )
    assert r_pm["porte_fno_codigo"] == "PEQUENO_MEDIO"

    # 40% Mini + 20% Pequeno + 5% Pequeno-Médio + 35% Médio = 100% >= 70% -> MEDIO_I
    r_med = _match(
        setor="AGROPECUARIA",
        rob=1_000_000.0,
        tipo_entidade_rural="COOPERATIVA",
        quadro_associados_portes={"MINI": 40, "PEQUENO": 20, "PEQUENO_MEDIO": 5, "MEDIO": 35},
    )
    assert r_med["porte_fno_codigo"] == "MEDIO_I"


def test_cooperativa_um_unico_associado_grande_contamina_todo_quadro():
    # 99 Mini + 1 Grande -> GRANDE (contaminação absoluta!) e sem Pronampe
    res = _match(
        setor="AGROPECUARIA",
        rob=500_000.0,
        tipo_entidade_rural="COOPERATIVA",
        quadro_associados_portes={"MINI": 99, "GRANDE": 1},
    )
    assert res["porte_fno_codigo"] == "GRANDE"
    assert "Grande Empresa" in res["enquadramento_societario_tributario"]
    det = res["enquadramento_detalhado"]
    assert det["criterio_determinante"] == "COOPERATIVA_CONTAMINACAO_GRANDE"
    assert det["rabap_rural"]["cooperativa"]["contaminado_por_associado_grande"] is True
    assert det["vedacao_maquinas_importadas_ativa"] is True
    assert not any("Pronampe" in l for l in _linhas(res))


# ==============================================================================
# Integração E2E com FinancialViabilityDAG, Check_up BASA e Golden Master
# ==============================================================================

def test_dag_e2e_grupo_economico_checkup_e_documento():
    inp = MinimumViableProjectInputs(
        empresas_grupo_economico=[
            {"razao_social": "Holding Coligada", "pct_participacao": 50.0, "rob_anual_rs": 8_000_000.0},
        ],
    )
    res = FinancialViabilityDAG(inp).evaluate()
    enq = res["enquadramento_e_financiadores"]
    assert enq["porte_fno_codigo"] == "PEQUENO_MEDIO"
    # Duty Charque ROB Ano 1 = R$ 2.227.000,00 + coligada R$ 8.000.000,00 = R$ 10.227.000,00
    assert enq["enquadramento_detalhado"]["rob_enquadramento_rs"] == pytest.approx(10_227_000.0, abs=1.0)
    # Trava #1 do Check_up BASA reflete o Grupo Econômico
    trava1 = res["checkup_basa"]["travas_por_codigo"]["porte"]
    assert "Pequena-Média" in trava1["valor"]
    assert "Grupo Econômico" in trava1["observacao"]
    # Carta Consulta renderiza a faixa oficial FNO e o alerta do Grupo Econômico
    html = render_carta_consulta(res, inp)
    assert "Pequena-Média" in html
    assert "GRUPO_ECONOMICO" in html


def test_golden_master_intacto_apos_gap04():
    res_leg = FinancialViabilityDAG(MinimumViableProjectInputs(corrigir_bugs_planilha_legada=False)).evaluate()
    res_cor = FinancialViabilityDAG(MinimumViableProjectInputs(corrigir_bugs_planilha_legada=True)).evaluate()
    assert res_leg["indicadores_viabilidade"]["vpl_liquido_12aa_rs"] == pytest.approx(457_413.06, abs=0.05)
    assert res_cor["indicadores_viabilidade"]["vpl_liquido_12aa_rs"] == pytest.approx(354_310.08, abs=0.05)
    assert res_cor["indicadores_viabilidade"]["tir_interna_6_anos_pct"] == pytest.approx(40.25, abs=0.05)
    assert res_cor["enquadramento_e_financiadores"]["porte_fno_codigo"] == "PEQUENO"
    assert (
        res_cor["enquadramento_e_financiadores"]["enquadramento_societario_tributario"]
        == "Empresa de Pequeno Porte (EPP - LC 123/2006)"
    )
