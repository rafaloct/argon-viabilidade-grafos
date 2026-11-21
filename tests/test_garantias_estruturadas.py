"""Testes de GAP-03 (DIV-03) — Garantias Estruturadas BASA:
- Separação oficial Preexistentes / A Adquirir / Progressivas / Suplementares (Inicial vs. Final);
- Dedução obrigatória de 1,3× responsabilidades_em_ser_basa_rs;
- Pisos normativos por linha: 130% FNO, 100% FNO Custeio com hipoteca integral,
  167% outras fontes não-FNO e 0% / 50% / 65% / 100% PRONAF;
- Escada de avaliação de imóveis: ROV <= R$ 500k (rural), Laudo ABNT NBR 14.653 > R$ 500k,
  Validação pelo corpo técnico-científico do BASA > R$ 1M;
- Integração com domain_fco.ProjectGuaranteeModel, checkup_basa, documents (HTML/PDF/e-FNO)
  e despacho_agencia, preservando integralmente o Golden Master.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from src import checkup_basa, despacho_agencia, documents, domain_fco
from src.api import app
from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs

CNPJ_TESTE = "11222333000181"


def _eval(**overrides):
    inp = MinimumViableProjectInputs(**overrides)
    res = FinancialViabilityDAG(inp).evaluate(include_stress=False)
    return inp, res


def test_separacao_preexistentes_a_adquirir_progressivas_inicial_vs_final():
    """Obras civis a construir (progressivas) são excluídas da Garantia Inicial
    e incluídas apenas na Garantia Final (Check_up #10 vs #11)."""
    # Baseline Duty Charque: terreno 18k (preexistente), maq 78.623,50 (a adquirir),
    # obras 134.221,86 (progressiva), financiamento 224.900,92.
    inp_base, res_base = _eval()
    gar_base = despacho_agencia.avaliar_cobertura_garantias_bancarias(inp_base, res_base)

    fases = gar_base["garantias_por_fase"]
    assert fases["preexistentes_brutas_rs"] == 18_000.0
    assert fases["a_adquirir_rs"] == 78_623.50
    assert fases["progressivas_rs"] == 134_221.86

    # Garantia Inicial exclui obras civis: (18.000 + 78.623,50) = 96.623,50 (42,96%)
    assert gar_base["cobertura_inicial"]["valor_liquido_rs"] == 96_623.50
    assert gar_base["cobertura_inicial"]["indice_pct"] == 42.96
    assert gar_base["cobertura_inicial"]["atende_piso"] is False
    assert gar_base["cobertura_inicial"]["veredito_checkup"] == "Ver Normativo"

    # Garantia Final inclui obras progressivas: 96.623,50 + 134.221,86 = 230.845,36 (102,64%)
    assert gar_base["cobertura_final"]["valor_liquido_rs"] == 230_845.36
    assert gar_base["cobertura_final"]["indice_pct"] == 102.64
    assert gar_base["cobertura_final"]["atende_piso"] is False
    assert gar_base["cobertura_final"]["veredito_checkup"] == "Insuficiente"

    # Cenário crítico da divergência DIV-03: terreno 120k + maq 78.623,50 = 198.623,50 (88,32% < 130%),
    # mas com obra progressiva 134.221,86 fecha Final em 332.845,36 (148,00% >= 130%).
    inp_misto, res_misto = _eval(terreno_realizado_rs=120_000.0)
    gar_misto = despacho_agencia.avaliar_cobertura_garantias_bancarias(inp_misto, res_misto)
    assert gar_misto["cobertura_inicial"]["atende_piso"] is False
    assert gar_misto["cobertura_inicial"]["veredito_checkup"] == "Ver Normativo"
    assert gar_misto["cobertura_final"]["atende_piso"] is True
    assert gar_misto["cobertura_final"]["veredito_checkup"] == "OK"
    assert gar_misto["status_cobertura_detalhado"] == "FINAL_OK_INICIAL_VER_NORMATIVO"

    # Modo explícito via garantias_estruturadas incluindo SUPLEMENTAR (aval não soma no real físico)
    inp_est, res_est = _eval(
        garantias_estruturadas=[
            {
                "descricao": "Fazenda Rio Tocantins (Matr. 1001)",
                "tipo": "IMOVEL_RURAL",
                "fase_garantia": "PREEXISTENTE",
                "valor_avaliado_rs": 250_000.0,
                "imovel_rural": True,
            },
            {
                "descricao": "Linha Frigorífica Inox",
                "tipo": "MAQUINAS",
                "fase_garantia": "A_ADQUIRIR",
                "valor_avaliado_rs": 80_000.0,
            },
            {
                "descricao": "Galpão Industrial a Construir",
                "tipo": "CONSTRUCAO",
                "fase_garantia": "PROGRESSIVA",
                "valor_avaliado_rs": 150_000.0,
            },
            {
                "descricao": "Aval dos Sócios Dirigentes",
                "tipo": "AVAL",
                "fase_garantia": "SUPLEMENTAR",
                "valor_avaliado_rs": 500_000.0,
            },
        ]
    )
    gar_est = despacho_agencia.avaliar_cobertura_garantias_bancarias(inp_est, res_est)
    assert gar_est["origem_dados"] == "garantias_estruturadas"
    assert gar_est["garantias_por_fase"]["preexistentes_brutas_rs"] == 250_000.0
    assert gar_est["garantias_por_fase"]["a_adquirir_rs"] == 80_000.0
    assert gar_est["garantias_por_fase"]["progressivas_rs"] == 150_000.0
    assert gar_est["garantias_por_fase"]["suplementares_rs"] == 500_000.0
    # Inicial = 250k + 80k = 330k (exclui 150k obra e 500k aval)
    assert gar_est["cobertura_inicial"]["valor_liquido_rs"] == 330_000.0
    assert gar_est["cobertura_inicial"]["atende_piso"] is True
    # Final = 330k + 150k = 480k (exclui 500k aval suplementar)
    assert gar_est["cobertura_final"]["valor_liquido_rs"] == 480_000.0
    assert gar_est["cobertura_final"]["atende_piso"] is True
    assert gar_est["status_cobertura_detalhado"] == "SUFICIENTE_INICIAL_E_FINAL"


def test_deducao_130pct_responsabilidades_em_ser_basa():
    """Deduz exatamente 1,3 × responsabilidades_em_ser_basa_rs da margem livre de garantias."""
    # Sem dívida em ser: terreno 300k + máq 78.623,50 = 378.623,50 (> 292.371,20 -> Inicial OK)
    inp_sem, res_sem = _eval(terreno_realizado_rs=300_000.0, responsabilidades_em_ser_basa_rs=0.0)
    gar_sem = despacho_agencia.avaliar_cobertura_garantias_bancarias(inp_sem, res_sem)
    assert gar_sem["responsabilidades_em_ser_basa"]["garantias_comprometidas_130pct_rs"] == 0.0
    assert gar_sem["cobertura_inicial"]["atende_piso"] is True
    assert gar_sem["cobertura_final"]["atende_piso"] is True

    # Com R$ 200.000 em ser no BASA -> ônus = 1,3 × 200k = R$ 260.000,00
    # Preexistente líquido = 300k - 260k = 40k
    # Inicial líquido = (300k + 78.623,50) - 260k = 118.623,50 (52,74% < 130% -> Ver Normativo)
    # Final líquido = (300k + 78.623,50 + 134.221,86) - 260k = 252.845,36 (112,43% < 130% -> Insuficiente)
    inp_com, res_com = _eval(terreno_realizado_rs=300_000.0, responsabilidades_em_ser_basa_rs=200_000.0)
    gar_com = despacho_agencia.avaliar_cobertura_garantias_bancarias(inp_com, res_com)
    assert gar_com["responsabilidades_em_ser_basa"]["saldo_devedor_em_ser_rs"] == 200_000.0
    assert gar_com["responsabilidades_em_ser_basa"]["fator_deducao_basa"] == 1.30
    assert gar_com["responsabilidades_em_ser_basa"]["garantias_comprometidas_130pct_rs"] == 260_000.0
    assert gar_com["garantias_por_fase"]["preexistentes_liquidas_rs"] == 40_000.0
    assert gar_com["cobertura_inicial"]["valor_liquido_rs"] == 118_623.50
    assert gar_com["cobertura_inicial"]["veredito_checkup"] == "Ver Normativo"
    assert gar_com["cobertura_final"]["valor_liquido_rs"] == 252_845.36
    assert gar_com["cobertura_final"]["veredito_checkup"] == "Insuficiente"

    # Check_up BASA reflete automaticamente a dedução 1,3× nas Travas #10 e #11
    ck_com = res_com["checkup_basa"]
    assert ck_com["travas_por_codigo"]["garantia_inicial_financiamento"]["veredito"] == "Ver Normativo"
    assert ck_com["travas_por_codigo"]["garantia_final_financiamento"]["veredito"] == "Insuficiente"
    assert "1,3×" in ck_com["travas_por_codigo"]["garantia_inicial_financiamento"]["observacao"]

    # Ônus maior que as garantias brutas não produz valor negativo (piso R$ 0,00)
    inp_excesso, res_excesso = _eval(terreno_realizado_rs=50_000.0, responsabilidades_em_ser_basa_rs=500_000.0)
    gar_exc = despacho_agencia.avaliar_cobertura_garantias_bancarias(inp_excesso, res_excesso)
    assert gar_exc["garantias_por_fase"]["preexistentes_liquidas_rs"] == 0.0
    assert gar_exc["cobertura_inicial"]["valor_liquido_rs"] == 0.0
    assert gar_exc["cobertura_final"]["valor_liquido_rs"] == 0.0


def test_pisos_por_linha_fno_custeio_hipoteca_outras_fontes_e_pronaf():
    """Valida todos os pisos normativos oficiais: 130% FNO, 100% hipoteca custeio,
    167% outras fontes não-FNO e escada PRONAF (0% / 50% / 65% / 100%)."""
    # 1. FNO Geral -> 130%
    p_fno = despacho_agencia.resolver_piso_garantia_por_linha(
        programa_fomento="FNO",
        finalidade_operacao="INVESTIMENTO",
        financiamento_base_rs=200_000.0,
    )
    assert p_fno["piso_inicial_pct"] == 130.0
    assert p_fno["piso_final_pct"] == 130.0
    assert p_fno["regra_codigo"] == "FNO_GERAL_130PCT"

    # 2. FNO Custeio com hipoteca cobrindo >= 100% do principal -> 100%
    p_cust_hip = despacho_agencia.resolver_piso_garantia_por_linha(
        programa_fomento="FNO",
        finalidade_operacao="CUSTEIO",
        financiamento_base_rs=200_000.0,
        garantias_hipoteca_liquidas_rs=200_000.0,
    )
    assert p_cust_hip["piso_inicial_pct"] == 100.0
    assert p_cust_hip["piso_final_pct"] == 100.0
    assert p_cust_hip["regra_codigo"] == "FNO_CUSTEIO_HIPOTECA_100PCT"

    # FNO Custeio com hipoteca insuficiente (< 100% do financiamento) -> volta para 130%
    p_cust_parcial = despacho_agencia.resolver_piso_garantia_por_linha(
        programa_fomento="FNO",
        finalidade_operacao="CUSTEIO",
        financiamento_base_rs=200_000.0,
        garantias_hipoteca_liquidas_rs=150_000.0,
    )
    assert p_cust_parcial["piso_final_pct"] == 130.0
    assert p_cust_parcial["regra_codigo"] == "FNO_GERAL_130PCT"

    # 3. Outras fontes não-FNO (BNDES, FCO, FDA, FUNGETUR, FINAME) -> 167%
    for prog in ("BNDES", "FCO", "FDA", "FUNGETUR", "FINAME", "OUTRAS_FONTES"):
        p_out = despacho_agencia.resolver_piso_garantia_por_linha(
            programa_fomento=prog,
            financiamento_base_rs=200_000.0,
        )
        assert p_out["piso_inicial_pct"] == 167.0
        assert p_out["piso_final_pct"] == 167.0
        assert p_out["regra_codigo"] == "OUTRAS_FONTES_NAO_FNO_167PCT"

    # 4. PRONAF escalonado: <= 30k -> 0% | 30k-60k -> 50% | > 60k -> 65% | inadimplência >= 8% -> 100% | AF -> 100%
    p_pr_0 = despacho_agencia.resolver_piso_garantia_por_linha(
        programa_fomento="PRONAF", financiamento_base_rs=30_000.0
    )
    assert p_pr_0["piso_final_pct"] == 0.0
    assert p_pr_0["regra_codigo"] == "PRONAF_ATE_30K_0PCT"

    # Saldo em ser soma no valor de referência do PRONAF (25k + 15k = 40k -> faixa 50%)
    p_pr_50_emser = despacho_agencia.resolver_piso_garantia_por_linha(
        programa_fomento="PRONAF",
        financiamento_base_rs=25_000.0,
        responsabilidades_em_ser_basa_rs=15_000.0,
    )
    assert p_pr_50_emser["piso_final_pct"] == 50.0
    assert p_pr_50_emser["regra_codigo"] == "PRONAF_30K_A_60K_50PCT"

    p_pr_65 = despacho_agencia.resolver_piso_garantia_por_linha(
        programa_fomento="PRONAF",
        financiamento_base_rs=80_000.0,
        inadimplencia_municipio_pct=5.5,
    )
    assert p_pr_65["piso_final_pct"] == 65.0
    assert p_pr_65["regra_codigo"] == "PRONAF_ACIMA_60K_65PCT"

    p_pr_100_inad = despacho_agencia.resolver_piso_garantia_por_linha(
        programa_fomento="PRONAF",
        financiamento_base_rs=80_000.0,
        inadimplencia_municipio_pct=8.0,
    )
    assert p_pr_100_inad["piso_final_pct"] == 100.0
    assert p_pr_100_inad["regra_codigo"] == "PRONAF_ACIMA_60K_INADIMP_8PCT_100PCT"

    p_pr_100_af = despacho_agencia.resolver_piso_garantia_por_linha(
        programa_fomento="PRONAF",
        financiamento_base_rs=45_000.0,
        modalidade_garantia_pronaf="ALIENACAO_FIDUCIARIA",
    )
    assert p_pr_100_af["piso_final_pct"] == 100.0
    assert p_pr_100_af["regra_codigo"] == "PRONAF_ALIENACAO_FIDUCIARIA_100PCT"

    p_pr_disp = despacho_agencia.resolver_piso_garantia_por_linha(
        programa_fomento="PRONAF",
        financiamento_base_rs=90_000.0,
        modalidade_garantia_pronaf="DISPENSADO",
    )
    assert p_pr_disp["piso_final_pct"] == 0.0
    assert p_pr_disp["regra_codigo"] == "PRONAF_DISPENSADO_0PCT"

    # End-to-end em avaliar_cobertura_garantias_bancarias: BNDES exige 167% e reprova cobertura 148%
    inp_bndes, res_bndes = _eval(programa_fomento="BNDES", terreno_realizado_rs=120_000.0)
    gar_bndes = despacho_agencia.avaliar_cobertura_garantias_bancarias(inp_bndes, res_bndes)
    assert gar_bndes["piso_por_linha"]["piso_final_pct"] == 167.0
    assert gar_bndes["cobertura_final"]["indice_pct"] == 148.0
    assert gar_bndes["cobertura_final"]["atende_piso"] is False
    assert gar_bndes["cobertura_final"]["veredito_checkup"] == "Insuficiente"

    # End-to-end FNO Custeio com hipoteca >= financiamento (piso 100% -> OK)
    inp_cust, res_cust = _eval(
        programa_fomento="FNO",
        finalidade_operacao="CUSTEIO",
        terreno_realizado_rs=250_000.0,
    )
    gar_cust = despacho_agencia.avaliar_cobertura_garantias_bancarias(inp_cust, res_cust)
    assert gar_cust["piso_por_linha"]["piso_final_pct"] == 100.0
    assert gar_cust["cobertura_inicial"]["atende_piso"] is True
    assert gar_cust["cobertura_final"]["atende_piso"] is True


def test_escada_avaliacao_rov_500k_laudo_nbr14653_e_validacao_basa_1m():
    """Valida a escada oficial de avaliação de imóveis (conhecimento/04 §5):
    - Imóvel rural <= R$ 500.000,00 -> ROV_ATE_500K;
    - > R$ 500.000,00 até R$ 1.000.000,00 -> LAUDO_NBR_14653 (bloqueia ROV);
    - > R$ 1.000.000,00 -> VALIDACAO_BASA_1M (exige validação pelo corpo técnico BASA);
    - Imóvel urbano <= R$ 500.000,00 -> LAUDO_NBR_14653 (ROV é restrito a rural).
    """
    # Fronteira exata R$ 500.000,00 (rural) -> aceita ROV
    av_500k = despacho_agencia.classificar_avaliacao_garantia_imovel(
        500_000.0, imovel_rural=True, tipo_avaliacao_apresentada="ROV_ATE_500K", descricao="Fazenda 500k"
    )
    assert av_500k["tipo_avaliacao_exigida"] == "ROV_ATE_500K"
    assert av_500k["bloqueio_rov"] is False
    assert av_500k["exige_laudo_nbr_14653"] is False
    assert av_500k["exige_validacao_tecnica_basa"] is False
    assert av_500k["conforme"] is True

    # R$ 500.000,01 -> trava bloqueia ROV e exige Laudo ABNT NBR 14.653
    av_500k01 = despacho_agencia.classificar_avaliacao_garantia_imovel(
        500_000.01, imovel_rural=True, tipo_avaliacao_apresentada="ROV_ATE_500K", descricao="Fazenda 500k01"
    )
    assert av_500k01["tipo_avaliacao_exigida"] == "LAUDO_NBR_14653"
    assert av_500k01["bloqueio_rov"] is True
    assert av_500k01["exige_laudo_nbr_14653"] is True
    assert av_500k01["exige_validacao_tecnica_basa"] is False
    assert av_500k01["conforme"] is False
    assert "NBR 14.653" in av_500k01["trava_mensagem"]

    # Fronteira exata R$ 1.000.000,00 -> Laudo NBR 14.653 basta (ainda sem validação BASA)
    av_1m = despacho_agencia.classificar_avaliacao_garantia_imovel(
        1_000_000.0, imovel_rural=True, tipo_avaliacao_apresentada="LAUDO_NBR_14653", descricao="Fazenda 1M"
    )
    assert av_1m["tipo_avaliacao_exigida"] == "LAUDO_NBR_14653"
    assert av_1m["exige_validacao_tecnica_basa"] is False
    assert av_1m["conforme"] is True

    # R$ 1.000.000,01 -> exige Validação Técnica BASA (bloqueia laudo sem validação)
    av_1m01 = despacho_agencia.classificar_avaliacao_garantia_imovel(
        1_000_000.01, imovel_rural=True, tipo_avaliacao_apresentada="LAUDO_NBR_14653", descricao="Fazenda 1M01"
    )
    assert av_1m01["tipo_avaliacao_exigida"] == "VALIDACAO_BASA_1M"
    assert av_1m01["exige_laudo_nbr_14653"] is True
    assert av_1m01["exige_validacao_tecnica_basa"] is True
    assert av_1m01["conforme"] is False
    assert "corpo técnico-científico do BASA" in av_1m01["trava_mensagem"]

    # Com validação técnica BASA apresentada -> conforme
    av_1m_ok = despacho_agencia.classificar_avaliacao_garantia_imovel(
        1_500_000.0, imovel_rural=True, tipo_avaliacao_apresentada="VALIDACAO_BASA_1M", descricao="Fazenda 1.5M"
    )
    assert av_1m_ok["conforme"] is True

    # Imóvel urbano <= R$ 500k -> ROV bloqueado, exige Laudo NBR 14.653
    av_urb = despacho_agencia.classificar_avaliacao_garantia_imovel(
        350_000.0, imovel_rural=False, tipo_avaliacao_apresentada="ROV_ATE_500K", descricao="Galpão Urbano"
    )
    assert av_urb["tipo_avaliacao_exigida"] == "LAUDO_NBR_14653"
    assert av_urb["bloqueio_rov"] is True
    assert av_urb["conforme"] is False

    # Integração em avaliar_cobertura_garantias_bancarias com imóvel > R$ 1M
    inp_grande, res_grande = _eval(
        garantias_estruturadas=[
            {
                "descricao": "Fazenda Araguaia 1.200 ha",
                "tipo": "IMOVEL_RURAL",
                "fase_garantia": "PREEXISTENTE",
                "valor_avaliado_rs": 1_250_000.0,
                "imovel_rural": True,
                "tipo_avaliacao_apresentada": "ROV_ATE_500K",
            }
        ]
    )
    gar_g = despacho_agencia.avaliar_cobertura_garantias_bancarias(inp_grande, res_grande)
    esc = gar_g["avaliacao_imoveis_escada"]
    assert esc["exigencia_maxima"] == "VALIDACAO_BASA_1M"
    assert esc["bloqueio_rov_acima_500k"] is True
    assert esc["exige_laudo_nbr_14653"] is True
    assert esc["exige_validacao_tecnica_basa"] is True
    assert esc["avaliacao_conforme_todos"] is False
    assert len(esc["travas_avaliacao"]) == 1


def test_domain_fco_project_guarantee_model_e_compile_entities():
    """Valida os novos campos e propriedades derivadas em src/domain_fco.py."""
    g_imovel = domain_fco.ProjectGuaranteeModel(
        project_id="proj-1",
        guarantee_type=domain_fco.GuaranteeType.IMOVEL_RURAL,
        description="Fazenda Cerrado Sul",
        appraised_value=800_000.0,
        responsabilidades_em_ser_basa_rs=200_000.0,
        imovel_rural=True,
        grau_garantia=1,
        matricula_registro="CRI-Palmas-9988",
        outorga_conjugal_obtida=True,
    )
    assert g_imovel.fase_efetiva == domain_fco.GuaranteePhase.PREEXISTENTE
    assert g_imovel.onus_comprometido_basa_rs == 260_000.0
    assert g_imovel.valor_disponivel_margem_rs == 540_000.0
    assert g_imovel.tipo_avaliacao_exigida == domain_fco.GuaranteeEvaluationType.LAUDO_NBR_14653

    g_obra = domain_fco.ProjectGuaranteeModel(
        project_id="proj-1",
        guarantee_type=domain_fco.GuaranteeType.CONSTRUCAO,
        description="Galpão Agroindustrial",
        appraised_value=1_200_000.0,
    )
    assert g_obra.fase_efetiva == domain_fco.GuaranteePhase.PROGRESSIVA
    assert g_obra.tipo_avaliacao_exigida == domain_fco.GuaranteeEvaluationType.VALIDACAO_BASA_1M

    g_maq = domain_fco.ProjectGuaranteeModel(
        project_id="proj-1",
        guarantee_type=domain_fco.GuaranteeType.MAQUINAS,
        description="Extrusora Industrial",
        appraised_value=600_000.0,
    )
    assert g_maq.fase_efetiva == domain_fco.GuaranteePhase.A_ADQUIRIR
    assert g_maq.tipo_avaliacao_exigida == domain_fco.GuaranteeEvaluationType.DISPENSADO_NAO_IMOVEL

    entities = domain_fco.get_duty_charque_baseline_entities(project_id="proj-baseline")
    assert len(entities["guarantees"]) == 4
    assert entities["guarantees"][0].fase_efetiva == domain_fco.GuaranteePhase.PREEXISTENTE
    assert entities["guarantees"][1].fase_efetiva == domain_fco.GuaranteePhase.PROGRESSIVA
    assert entities["guarantees"][2].fase_efetiva == domain_fco.GuaranteePhase.A_ADQUIRIR
    assert entities["guarantees"][3].fase_efetiva == domain_fco.GuaranteePhase.SUPLEMENTAR

    dag_inp = domain_fco.compile_entities_to_dag_inputs(entities)
    assert len(dag_inp.garantias_estruturadas) == 4


def test_documentos_html_pdf_efno_e_despacho_com_garantias_estruturadas():
    """Garante renderização estruturada em Carta Consulta, Projeto Definitivo (HTML/PDF
    preservando seção 26 Auditoria do Grafo), payload e-FNO e Minuta de Despacho."""
    inp, res = _eval(
        cnpj_ou_cpf=CNPJ_TESTE,
        responsabilidades_em_ser_basa_rs=50_000.0,
        garantias_estruturadas=[
            {
                "descricao": "Fazenda Tocantins (Matr. 4020)",
                "tipo": "IMOVEL_RURAL",
                "fase_garantia": "PREEXISTENTE",
                "valor_avaliado_rs": 650_000.0,
                "responsabilidades_em_ser_basa_rs": 50_000.0,
                "imovel_rural": True,
                "tipo_avaliacao_apresentada": "ROV_ATE_500K",
            },
            {
                "descricao": "Máquinas Industriais",
                "tipo": "MAQUINAS",
                "fase_garantia": "A_ADQUIRIR",
                "valor_avaliado_rs": 78_623.50,
            },
            {
                "descricao": "Galpão Frigorífico (em construção)",
                "tipo": "CONSTRUCAO",
                "fase_garantia": "PROGRESSIVA",
                "valor_avaliado_rs": 134_221.86,
            },
        ],
    )

    # 1. Projeto Definitivo HTML preserva seção 26 e exibe tabela Inicial vs Final + escada
    html_def = documents.render_projeto_definitivo(res, inp)
    assert '<h2><span class="sec-num">26.</span> Auditoria do Grafo</h2>' in html_def
    assert "Demonstrativo de Cobertura Inicial vs. Final" in html_def
    assert "Ônus Prévio em Ser no BASA" in html_def
    assert "LAUDO_NBR_14653" in html_def
    assert "Travas de Avaliação Disparadas" in html_def

    # 2. Carta Consulta HTML traz Bloco 12 com nota expressa de dispensa de laudos
    html_cc = documents.render_carta_consulta(res, inp)
    assert "Garantias Oferecidas (Estimativa — Bloco 12)" in html_cc
    assert "dispensada a anexação de Laudos de Avaliação" in html_cc

    # 3. PDF Definitivo gera bytes válidos e inclui linhas estruturadas de garantias
    pdf_bytes = documents.render_pdf(res, inp, definitivo=True)
    assert pdf_bytes[:5] == b"%PDF-"
    pdf_lines = documents._pdf_lines(res, inp, definitivo=True)
    assert any("Garantia Inicial (sem obras):" in ln for ln in pdf_lines)
    assert any("Garantia Final (com progressivas):" in ln for ln in pdf_lines)
    assert any("Escada Avaliacao Imoveis: LAUDO_NBR_14653" in ln for ln in pdf_lines)

    # 4. Payload e-FNO preserva lista legada + adiciona bloco estruturado
    efno = documents.generate_efno_payload(res, inp)
    assert isinstance(efno["garantias"], list)
    assert "garantias_estruturadas_basa" in efno
    assert efno["garantias_estruturadas_basa"]["cobertura_inicial"]["atende_piso"] is True
    assert efno["garantias_estruturadas_basa"]["avaliacao_imoveis_escada"]["exigencia_maxima"] == "LAUDO_NBR_14653"

    # 5. API /projects/agency-dispatch retorna cobertura estruturada e minuta atualizada
    client = TestClient(app)
    resp = client.post(
        "/projects/agency-dispatch",
        json={
            "inputs": {
                "cnpj_ou_cpf": CNPJ_TESTE,
                "responsabilidades_em_ser_basa_rs": 100_000.0,
                "terreno_realizado_rs": 300_000.0,
            }
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    gar_api = body["cobertura_garantias_bancarias"]
    assert gar_api["responsabilidades_em_ser_basa"]["garantias_comprometidas_130pct_rs"] == 130_000.0
    assert "cobertura_inicial" in gar_api
    assert "cobertura_final" in gar_api
    assert "avaliacao_imoveis_escada" in gar_api
    assert "Garantia Inicial (exclui obras a construir)" in body["minuta_despacho_agencia_md"]


def test_golden_master_intacto_apos_gap03():
    """Invariante absoluta: GAP-03 não altera nenhum valor do Golden Master (legado ou corrigido)."""
    res_leg = FinancialViabilityDAG(
        MinimumViableProjectInputs(corrigir_bugs_planilha_legada=False)
    ).evaluate(include_stress=False)
    assert res_leg["usos_e_fontes"]["financiamento_fomento_rs"] == 224_900.92
    assert res_leg["indicadores_viabilidade"]["vp_fluxos_descontados_rs"] == 809_125.53
    assert res_leg["indicadores_viabilidade"]["vpl_liquido_12aa_rs"] == 457_413.06

    res_cor = FinancialViabilityDAG(
        MinimumViableProjectInputs(corrigir_bugs_planilha_legada=True)
    ).evaluate(include_stress=False)
    assert abs(res_cor["usos_e_fontes"]["usos_total_rs"] - res_cor["usos_e_fontes"]["fontes_total_rs"]) < 0.01
    assert res_cor["indicadores_viabilidade"]["vpl_liquido_12aa_rs"] == 417_339.34
    assert res_cor["indicadores_viabilidade"]["tir_interna_6_anos_pct"] == 42.42
