"""Testes unitários dedicados para src/despacho_agencia.py:
- Conformidade trabalhista (5 obrigações, revisões de plano, multiplicador 1993)
- Cofre de arquivos obrigatórios em 3 grupos
- Roteiro de agências BASA (polos diretos, heurísticas municipais, fallback e não-TO)
- Minutas de despacho por entidade e canhoto de protocolo presencial
"""

from __future__ import annotations

import pytest

from src import despacho_agencia
from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs


@pytest.fixture(scope="module")
def baseline():
    inp = MinimumViableProjectInputs()
    kpis = FinancialViabilityDAG(inp).evaluate(include_stress=False)
    return inp, kpis


# ---------------------------------------------------------------------------
# 1. Conformidade trabalhista (5 obrigações)
# ---------------------------------------------------------------------------


def test_conformidade_trabalhista_cinco_obrigacoes_padrao(baseline):
    inp, kpis = baseline
    trab = despacho_agencia.avaliar_conformidade_trabalhista_e_plano(inp, kpis)

    obrigacoes = trab["obrigacoes_trabalhistas"]
    assert len(obrigacoes) == 5
    codigos = [o["codigo"] for o in obrigacoes]
    assert codigos == [
        "CNDT_TST",
        "CRF_FGTS",
        "CND_RFB_INSS",
        "QUADRO_PESSOAL_ENCARGOS",
        "SST_E_TRABALHO_DIGNO",
    ]
    for ob in obrigacoes:
        assert ob["titulo"]
        assert ob["base_legal"]
        assert ob["orgao"]
        assert ob["url_emissao"].startswith("https://")
        assert ob["orientacao_pratica"]

    # Sem proc/documentacao_status e sem socioambiental.sem_trabalho_escravo
    assert obrigacoes[0]["status"] == "pendente_emissao"
    assert obrigacoes[1]["status"] == "pendente_emissao"
    assert obrigacoes[2]["status"] == "pendente_emissao"
    assert obrigacoes[4]["status"] == "pendente_declaracao"
    assert trab["pronto_conformidade_trabalhista"] is False


def test_conformidade_trabalhista_verificada_via_proc_e_socioambiental(baseline):
    inp, kpis = baseline
    inp_dict = {
        "setor": "INDUSTRIA",
        "folha_direta_anual_rs": 120000.0,
        "folha_indireta_anual_rs": 48000.0,
        "pro_labore_anual_rs": 36000.0,
        "encargos_sociais_pct": 0.45,
        "regime_tributario": "simples_nacional",
        "quadro_pessoal": [
            {"cargo": "Operador", "quantidade": 4, "salario_mensal_rs": 2000.0},
            {"cargo": "Auxiliar", "quantidade": 2, "salario_mensal_rs": 1600.0},
        ],
        "socioambiental": {"sem_trabalho_escravo": True},
    }
    proc = {
        "projeto": {
            "documentacao_status": {
                "cndt_tst": {"status": "pronto"},
                "crf_fgts": {"status": "dispensado"},
            }
        },
        "anexos": [
            {"doc_id": "cnd_rfb_inss_federais", "nome_arquivo": "cnd_rfb.pdf"},
        ],
    }

    trab = despacho_agencia.avaliar_conformidade_trabalhista_e_plano(
        inp_dict, kpis, proc=proc
    )
    by_code = {o["codigo"]: o for o in trab["obrigacoes_trabalhistas"]}
    assert by_code["CNDT_TST"]["status"] == "verificado"
    assert by_code["CRF_FGTS"]["status"] == "verificado"
    assert by_code["CND_RFB_INSS"]["status"] == "verificado"
    assert by_code["QUADRO_PESSOAL_ENCARGOS"]["status"] == "verificado"
    assert by_code["SST_E_TRABALHO_DIGNO"]["status"] == "verificado"
    assert trab["pronto_conformidade_trabalhista"] is True

    # 6 diretos + round(6 * 0.70) = 4 indiretos (Matriz 1993 para INDUSTRIA)
    assert trab["empregos_diretos_formais"] == 6
    assert trab["empregos_indiretos_estimados_to1993"] == 4
    assert trab["empregos_totais_no_ciclo"] == 10
    assert any(
        "Consistência Trabalhista e Operacional Verificada" in p["eixo"]
        for p in trab["pontos_revisao_plano"]
    )


@pytest.mark.parametrize(
    "regime,encargos,pro_labore,expected_eixo",
    [
        ("simples_nacional", 0.65, 24000.0, "Otimização Trabalhista / Previdenciária no Simples Nacional"),
        ("lucro_presumido", 0.30, 24000.0, "Alerta de Subdimensionamento de Encargos Patronais"),
        ("lucro_real", 0.55, 0.0, "Formalização de Pró-Labore Societário"),
    ],
)
def test_conformidade_trabalhista_alertas_regime_e_pro_labore(
    baseline, regime, encargos, pro_labore, expected_eixo
):
    _, kpis = baseline
    inp_dict = {
        "setor": "COMERCIO",
        "folha_direta_anual_rs": 60000.0,
        "encargos_sociais_pct": encargos,
        "pro_labore_anual_rs": pro_labore,
        "regime_tributario": regime,
        "quadro_pessoal": [{"cargo": "Vendedor", "quantidade": 2}],
    }
    trab = despacho_agencia.avaliar_conformidade_trabalhista_e_plano(inp_dict, kpis)
    eixos = [p["eixo"] for p in trab["pontos_revisao_plano"]]
    assert any(expected_eixo in e for e in eixos)
    # Setor COMERCIO usa fator 0.45 -> max(1, round(2 * 0.45)) = 1
    assert trab["empregos_indiretos_estimados_to1993"] == 1


def test_conformidade_trabalhista_encargos_fora_da_faixa_requer_revisao(baseline):
    _, kpis = baseline
    inp_dict = {
        "folha_direta_anual_rs": 0.0,
        "folha_indireta_anual_rs": 0.0,
        "encargos_sociais_pct": 0.10,
    }
    trab = despacho_agencia.avaliar_conformidade_trabalhista_e_plano(inp_dict, kpis)
    by_code = {o["codigo"]: o for o in trab["obrigacoes_trabalhistas"]}
    assert by_code["QUADRO_PESSOAL_ENCARGOS"]["status"] == "requer_revisao"
    assert any(
        "Quadro de Pessoal Nominal" in p["eixo"] for p in trab["pontos_revisao_plano"]
    )


# ---------------------------------------------------------------------------
# 2. Cofre de arquivos obrigatórios em 3 grupos
# ---------------------------------------------------------------------------


def test_cofre_arquivos_tres_grupos_e_consistencia(baseline):
    inp, kpis = baseline
    cofre = despacho_agencia.acumular_arquivos_obrigatorios(inp, kpis)

    g1 = cofre["ja_acumulados"]
    g2 = cofre["emissao_imediata_digital"]
    g3 = cofre["coleta_presencial_ou_tecnica"]

    assert len(g1) >= 3  # 3 documentos padrão gerados pela plataforma
    assert len(g2) >= 3  # CNDT, CRF-FGTS, Federais/INSS, Estaduais, JUCETINS...
    assert len(g3) >= 1  # Documentos presenciais/técnicos (ART, matrícula, cotações...)

    assert cofre["total_ja_acumulados"] == len(g1)
    assert cofre["total_emissao_imediata_digital"] == len(g2)
    assert cofre["total_coleta_presencial_ou_tecnica"] == len(g3)
    assert cofre["total_documentos_mapeados"] == len(g1) + len(g2) + len(g3)

    # Cada grupo possui seus campos obrigatórios específicos
    doc_ids_g1 = {d["doc_id"] for d in g1}
    assert {
        "plataforma:parecer_pre_protocolo",
        "plataforma:projeto_definitivo_pdf_xlsx",
        "plataforma:pre_check_socioambiental",
    } <= doc_ids_g1

    for doc in g2:
        assert doc["url_emissao_direta"].startswith("https://")
        assert doc["como_obter_agora"]
    for doc in g3:
        assert doc["orgao_emissor"]
        assert "bloqueia_protocolo" in doc

    assert 0.0 < cofre["indice_acumulo_pct"] <= 100.0
    bloqueantes_esperados = sum(1 for x in (g2 + g3) if x.get("bloqueia_protocolo"))
    assert cofre["bloqueantes_protocolo_restantes"] == bloqueantes_esperados


def test_cofre_arquivos_promove_para_ja_acumulados_e_coleta_avisos(baseline):
    inp, kpis = baseline
    cofre_base = despacho_agencia.acumular_arquivos_obrigatorios(inp, kpis)
    primeiro_digital = cofre_base["emissao_imediata_digital"][0]["doc_id"]
    primeiro_presencial = cofre_base["coleta_presencial_ou_tecnica"][0]["doc_id"]

    proc = {
        "projeto": {
            "documentacao_status": {
                primeiro_digital: {"status": "pronto"},
            }
        },
        "anexos": [
            {
                "doc_id": primeiro_presencial,
                "nome_arquivo": "licenca_naturatins.pdf",
                "analise": {
                    "dias_ate_vencimento": 7,
                    "avisos_renovacao": ["Certidão vence em 7 dias"],
                },
            }
        ],
    }

    cofre_atualizado = despacho_agencia.acumular_arquivos_obrigatorios(
        inp, kpis, proc=proc
    )
    assert cofre_atualizado["total_ja_acumulados"] == cofre_base["total_ja_acumulados"] + 2
    assert cofre_atualizado["total_emissao_imediata_digital"] == (
        cofre_base["total_emissao_imediata_digital"] - 1
    )
    assert cofre_atualizado["total_coleta_presencial_ou_tecnica"] == (
        cofre_base["total_coleta_presencial_ou_tecnica"] - 1
    )

    acumulados_by_id = {d["doc_id"]: d for d in cofre_atualizado["ja_acumulados"]}
    assert acumulados_by_id[primeiro_digital]["origem"] == "status_confirmado"
    assert "licenca_naturatins.pdf" in acumulados_by_id[primeiro_presencial]["origem"]

    assert len(cofre_atualizado["avisos_renovacao_certidoes"]) == 1
    assert cofre_atualizado["avisos_renovacao_certidoes"][0]["dias_ate_vencimento"] == 7


# ---------------------------------------------------------------------------
# 3. Roteiro de agências BASA
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "municipio,polo_esperado",
    [
        ("Palmas", "Palmas/TO"),
        ("Araguaína", "Araguaína/TO"),
        ("Gurupi", "Gurupi/TO"),
        ("Paraíso do Tocantins", "Paraíso do Tocantins/TO"),
        ("Porto Nacional", "Porto Nacional/TO"),
        ("Colinas do Tocantins", "Colinas do Tocantins/TO"),
        ("Dianópolis", "Dianópolis/TO"),
        ("Guaraí", "Guaraí/TO"),
        ("Tocantinópolis", "Tocantinópolis/TO"),
        # Abrangência direta + heurísticas municipais
        ("Araguatins", "Tocantinópolis/TO"),
        ("Xambioá", "Araguaína/TO"),
        ("Formoso do Araguaia", "Gurupi/TO"),
        ("Lagoa da Confusão", "Paraíso do Tocantins/TO"),
        ("Taguatinga", "Dianópolis/TO"),
        ("Pedro Afonso", "Guaraí/TO"),
        # Fallback para Palmas
        ("Município Desconhecido", "Palmas/TO"),
    ],
)
def test_resolver_polo_basa_polos_e_heuristicas(municipio, polo_esperado):
    info = despacho_agencia._resolver_polo_basa(municipio)
    assert info["municipio_polo"] == polo_esperado
    assert "agencia" in info and "BASA" in info["agencia"]
    assert info["setor_atendimento"]


def test_roteiro_agencias_competentes_to_vs_outra_uf(baseline):
    _, kpis = baseline
    cofre = despacho_agencia.acumular_arquivos_obrigatorios(
        {"municipio": "Gurupi", "uf": "TO"}, kpis
    )

    ag_to = despacho_agencia._roteiro_agencias_competentes(
        {"municipio": "Gurupi", "uf": "TO"}, kpis, cofre
    )
    assert len(ag_to) == 4
    assert [a["ordem"] for a in ag_to] == [1, 2, 3, 4]
    assert [a["tipo"] for a in ag_to] == [
        "BALCAO_DIGITAL_E_SALA_EMPREENDEDOR",
        "ORGAO_AMBIENTAL_E_TECNICO",
        "CARTORIO_REGISTRO_IMOVEIS",
        "AGENCIA_FINANCEIRA_PROTOCOLO_FINAL",
    ]
    assert "Agência BASA Gurupi" in ag_to[-1]["entidade_competente"]
    assert "Gurupi/TO" in ag_to[-1]["onde_ir"]
    assert any("canhoto" in arq.lower() for arq in ag_to[-1]["arquivos_para_levar"])

    ag_go = despacho_agencia._roteiro_agencias_competentes(
        {"municipio": "Rio Verde", "uf": "GO"}, kpis, cofre
    )
    assert ag_go[-1]["entidade_competente"].startswith("Agência Operadora — ")


# ---------------------------------------------------------------------------
# 4. Minutas de despacho com canhoto
# ---------------------------------------------------------------------------


def test_minutas_despacho_e_canhoto_protocolo_presencial(baseline):
    inp, kpis = baseline
    pkg = despacho_agencia.build_agency_dispatch_package(
        kpis, inp, project_id="proj-despacho-01"
    )

    despachos = pkg["despachos_por_entidade"]
    assert len(despachos) == 4
    assert [d["id"] for d in despachos] == [
        "DESPACHO_01_MUNICIPAL_FISCAL_TRABALHISTA",
        "DESPACHO_02_AMBIENTAL_E_ENGENHARIA",
        "DESPACHO_03_TRIPARTITE_TOCANTINS_2045",
        "DESPACHO_04_AGENCIA_FINANCEIRA_PROTOCOLO",
    ]
    for d in despachos:
        assert "proj-despacho-01" in d["minuta_texto"]
        assert d["destinatario"]
        assert d["finalidade"]

    # No baseline TO/INDUSTRIA deve incluir bloco PROINDÚSTRIA / TARE-TO (sem PROSPERAR, que é Turismo)
    assert "PROINDÚSTRIA" in despachos[0]["minuta_texto"]
    assert "PROSPERAR" not in despachos[0]["minuta_texto"]
    assert "TARE-TO" in despachos[0]["minuta_texto"]

    md = pkg["minuta_despacho_agencia_md"]
    assert "## 1. IDENTIFICAÇÃO DO PROPONENTE E ENQUADRAMENTO NA TABELA INICIAL (1993 → 2026 → 2045)" in md
    assert "## 2. REVISÃO DO PLANO E CONFORMIDADE TRABALHISTA / PREVIDENCIÁRIA" in md
    assert "## 3. INVENTÁRIO DE ACÚMULO DE ARQUIVOS OBRIGATÓRIOS NO DOSSIÊ" in md
    assert "## 4. ROTEIRO DE COMPASSOS E AGÊNCIAS COMPETENTES PARA O PORTADOR" in md
    assert "## 5. MINUTAS ESPECÍFICAS POR ENTIDADE ENVOLVIDA" in md
    assert "## 6. REQUERIMENTO DE PROTOCOLO E CANHOTO DE RECEBIMENTO NA AGÊNCIA" in md
    assert "### ✂️ CANHOTO DE PROTOCOLO PRESENCIAL" in md
    assert "Nº do Protocolo (SPDOC / e-FNO / SEI)" in md
    assert "Nome e Matrícula do Atendente" in md
    assert "Data, Hora e Carimbo de Recepção" in md

    wpp = pkg["resumo_whatsapp_portador"]
    assert "ROTEIRO DO PORTADOR — DESENVOLVE TO (REF. proj-despacho-01)" in wpp
    assert "Cofre Documental:" in wpp
    assert "PASSO A PASSO NAS AGÊNCIAS COMPETENTES:" in wpp


def test_minuta_despacho_01_sem_incentivo_estadual_fora_to(baseline):
    _, kpis = baseline
    inp_go = {
        "razao_social": "Comércio Goiano Ltda",
        "cnpj_ou_cpf": "98.765.432/0001-10",
        "municipio": "Goiânia",
        "uf": "GO",
        "setor": "COMERCIO",
        "produto_principal": "Distribuição de Alimentos",
    }
    pkg = despacho_agencia.build_agency_dispatch_package(kpis, inp_go)
    d1 = pkg["despachos_por_entidade"][0]
    assert pkg["enquadramento_incentivos_estaduais_to"]["elegivel_incentivo_estadual"] is False
    assert "TARE-TO" not in d1["minuta_texto"]
    assert "PROSPERAR" not in d1["finalidade"]


def test_despacho_incentivos_turismo_prosperar_e_finam_lucro_real(baseline):
    _, kpis = baseline
    # Turismo em TO com Lucro Real: PROSPERAR (Lei 1.355/2002) + FINAM/SUDAM (Lei 9.532/1997)
    inp_turismo = {
        "razao_social": "Pousada Jalapão Ecoturismo Ltda",
        "cnpj_ou_cpf": "11.222.333/0001-81",
        "municipio": "Mateiros",
        "uf": "TO",
        "setor": "TURISMO",
        "cnae_principal": "5510-8/01",
        "produto_principal": "Hospedagem e Ecoturismo",
        "regime_tributario": "lucro_real",
    }
    pkg = despacho_agencia.build_agency_dispatch_package(kpis, inp_turismo)
    inc = pkg["enquadramento_incentivos_estaduais_to"]
    assert inc["elegivel_incentivo_estadual"] is True
    assert inc["elegivel_prosperar"] is True
    assert inc["elegivel_proindustria"] is False
    assert "1.355/2002" in inc["programa_recomendado"]
    assert inc["incentivo_federal_finam_sudam"]["elegivel"] is True
    assert inc["incentivo_federal_finam_sudam"]["reducao_irpj_pct"] == 75.0
    assert inc["alerta_transicao_ibs_2029_2032"]["periodo_transicao"] == "2029-2032"

    d1 = pkg["despachos_por_entidade"][0]
    assert "PROSPERAR" in d1["minuta_texto"]
    assert "1.355/2002" in d1["minuta_texto"]
    assert "PROINDÚSTRIA" not in d1["minuta_texto"]
    assert "9.532/1997" in d1["minuta_texto"]
    assert "FINAM/SUDAM" in pkg["minuta_despacho_agencia_md"]
    assert "2029" in pkg["minuta_despacho_agencia_md"] and "2032" in pkg["minuta_despacho_agencia_md"]


def test_despacho_comercio_generico_to_nao_recebe_prosperar(baseline):
    _, kpis = baseline
    inp_com = {
        "razao_social": "Mercearia Central de Palmas Ltda",
        "cnpj_ou_cpf": "22.333.444/0001-55",
        "municipio": "Palmas",
        "uf": "TO",
        "setor": "COMERCIO",
        "produto_principal": "Gêneros Alimentícios Varejo",
        "regime_tributario": "simples_anexo_ii",
    }
    pkg = despacho_agencia.build_agency_dispatch_package(kpis, inp_com)
    inc = pkg["enquadramento_incentivos_estaduais_to"]
    assert inc["elegivel_incentivo_estadual"] is False
    assert inc["elegivel_prosperar"] is False
    assert inc["elegivel_proindustria"] is False
    assert inc["incentivo_federal_finam_sudam"]["elegivel"] is False
    assert "PROSPERAR" not in pkg["despachos_por_entidade"][0]["minuta_texto"]
