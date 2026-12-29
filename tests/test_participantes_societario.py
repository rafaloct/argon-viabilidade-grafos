"""Testes do GAP-06: Multi-participantes, Árvore Societária (Grupo Econômico),
Capital Social (autorizado/subscrito/integralizado), Outorga Conjugal para avalistas,
Carta de Anuência (Anexo 12), NP 438 Anexo 10 e contrato FIP_CONTROPER.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from fastapi.testclient import TestClient

from src import credit_review, despacho_agencia, documents, domain_fco
from src.api import app
from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs
from src.participantes_societario import (
    PAPEIS_CONTROPER_CODIGO,
    avaliar_estrutura_societaria,
    build_fip_controper_participantes,
)

pytestmark = pytest.mark.usefixtures("auth_ok")  # FIX-CONF-02: rotas de dossiê exigem sessão

REPO_ROOT = Path(__file__).resolve().parent.parent
CNPJ_VALIDO = "11.222.333/0001-81"


def _eval(**kwargs):
    inp = MinimumViableProjectInputs(cnpj_ou_cpf=CNPJ_VALIDO, **kwargs)
    return inp, FinancialViabilityDAG(inp).evaluate()


def test_golden_master_intacto_com_defaults_vazios_gap06():
    """Defaults vazios preservam bit-a-bit o Golden Master legado e corrigido."""
    inp_leg = MinimumViableProjectInputs(corrigir_bugs_planilha_legada=False)
    res_leg = FinancialViabilityDAG(inp_leg).evaluate()
    assert res_leg["indicadores_viabilidade"]["vpl_liquido_12aa_rs"] == 457413.06
    assert res_leg["usos_e_fontes"]["financiamento_fomento_rs"] == 224900.92
    assert res_leg["solvencia_bancaria"]["invariante_usos_fontes_residuo_rs"] == 0.0
    assert res_leg["estrutura_societaria"]["ativo"] is False

    inp_cor, res_cor = _eval()
    assert res_cor["indicadores_viabilidade"]["vpl_liquido_12aa_rs"] == 354310.08
    assert res_cor["indicadores_viabilidade"]["tir_interna_6_anos_pct"] == 40.25
    assert res_cor["solvencia_bancaria"]["politica"]["dscr_minimo_observado"] == 2.97
    assert res_cor["estrutura_societaria"]["ativo"] is False
    assert res_cor["estrutura_societaria"]["apto_protocolo_societario"] is True


def test_capital_social_bloco1_alimenta_checkup_e_carta_consulta():
    """Capital Social (autorizado/subscrito/integralizado) alimenta Bloco 1 da Carta
    Consulta e Trava #4 do Check_up BASA mesmo sem capital_social_integralizado_rs isolado."""
    inp, res = _eval(
        data_constituicao="2020-03-15",
        telefone_contato="(63) 3214-5500",
        lucro_liquido_atual_rs=180_000.0,
        patrimonio_liquido_atual_rs=450_000.0,
        rating_externo={"agencia": "S&P", "nota": "brA+", "data_referencia": "2026-10-01"},
        capital_social={
            "autorizado_rs": 300_000.0,
            "subscrito_rs": 200_000.0,
            "integralizado_rs": 120_000.0,
            "tipo_participacao": "QUOTAS",
            "quantidade_quotas_acoes": 200_000,
            "valor_unitario_rs": 1.0,
        },
    )
    est = res["estrutura_societaria"]
    cap = est["capital_social"]
    assert est["ativo"] is True
    assert cap["autorizado_rs"] == 300_000.0
    assert cap["subscrito_rs"] == 200_000.0
    assert cap["integralizado_rs"] == 120_000.0
    assert cap["a_integralizar_rs"] == 80_000.0
    assert cap["atende_piso_checkup_30pct"] is True

    # Trava #4 do Check_up BASA deve estar OK (120k / 224,9k = 53,36% >= 30%)
    trava4 = res["checkup_basa"]["travas_por_codigo"]["capital_social_endividamento"]
    assert trava4["veredito"] == "OK"

    # Carta Consulta Bloco 1 renderiza todos os componentes
    html_cc = documents.render_carta_consulta(res, inp)
    assert "Capital Social Autorizado" in html_cc
    assert "Capital Social Subscrito" in html_cc
    assert "Capital Social Integralizado" in html_cc
    assert "Capital a Integralizar" in html_cc
    assert "2020-03-15" in html_cc
    assert "S&amp;P — brA+" in html_cc or "S&P — brA+" in html_cc

    # Inconsistência (integralizado > subscrito) gera alerta na revisão de crédito
    inp_bad, res_bad = _eval(
        capital_social={"autorizado_rs": 100_000.0, "subscrito_rs": 150_000.0, "integralizado_rs": 180_000.0}
    )
    assert len(res_bad["estrutura_societaria"]["capital_social"]["alertas"]) == 2
    rev_bad = credit_review.build_credit_review(res_bad, inp_bad)
    assert rev_bad["parecer"] in (credit_review.PARECER_RESSALVAS, credit_review.PARECER_TRAVAR)
    assert any("integralizado" in v["item"].lower() for v in rev_bad["verificacoes_prioritarias"])


def test_outorga_conjugal_avalistas_regras_codigo_civil_e_basa():
    """Avalista casado (exceto separação total) exige outorga conjugal; ausência bloqueia."""
    # 1. Avalista casado em comunhão parcial com outorga_conjugal_obtida=False -> BLOQUEIO
    inp_bloq, res_bloq = _eval(
        participantes=[
            {
                "nome": "Carlos Eduardo Avalista",
                "cpf_cnpj": "111.222.333-44",
                "papel": "AVALISTA",
                "estado_civil": "CASADO",
                "regime_bens": "COMUNHAO_PARCIAL",
                "conjuge_nome": "Maria Silva",
                "outorga_conjugal_obtida": False,
            }
        ]
    )
    est_bloq = res_bloq["estrutura_societaria"]
    assert est_bloq["apto_protocolo_societario"] is False
    assert est_bloq["outorga_conjugal"]["todas_conformes"] is False
    assert est_bloq["outorga_conjugal"]["itens"][0]["status"] == "BLOQUEADO_SEM_OUTORGA"

    rev_bloq = credit_review.build_credit_review(res_bloq, inp_bloq)
    assert rev_bloq["parecer"] == credit_review.PARECER_TRAVAR
    assert any("outorga conjugal" in b["item"].lower() for b in rev_bloq["bloqueadores"])

    gar_bloq = despacho_agencia.avaliar_cobertura_garantias_bancarias(inp_bloq, res_bloq)
    assert any("outorga conjugal" in a.lower() for a in gar_bloq["alertas_formalizacao"])

    # 2. Avalista casado em separação total -> DISPENSADA
    _, res_sep = _eval(
        participantes=[
            {
                "nome": "Carlos Eduardo Avalista",
                "cpf_cnpj": "111.222.333-44",
                "papel": "AVALISTA",
                "estado_civil": "CASADO",
                "regime_bens": "SEPARACAO_TOTAL",
            }
        ]
    )
    assert res_sep["estrutura_societaria"]["outorga_conjugal"]["todas_conformes"] is True
    assert res_sep["estrutura_societaria"]["outorga_conjugal"]["itens"][0]["status"] == "DISPENSADA"

    # 3. Avalista casado em comunhão parcial com outorga obtida=True -> CONFORME
    _, res_ok = _eval(
        participantes=[
            {
                "nome": "Carlos Eduardo Avalista",
                "cpf_cnpj": "111.222.333-44",
                "papel": "AVALISTA",
                "estado_civil": "CASADO",
                "regime_bens": "COMUNHAO_PARCIAL",
                "conjuge_nome": "Maria Silva",
                "outorga_conjugal_obtida": True,
            }
        ]
    )
    assert res_ok["estrutura_societaria"]["outorga_conjugal"]["todas_conformes"] is True
    assert res_ok["estrutura_societaria"]["outorga_conjugal"]["itens"][0]["status"] == "CONFORME"


def test_carta_anuencia_anexo12_exige_assinatura_conjuge_e_socio_nao_servidor():
    """Carta de Anuência (Anexo 12) sem assinatura do cônjuge invalida o documento;
    Sócio-Administrador servidor público federal bloqueia FNO (NP 438 Anexo 10)."""
    inp, res = _eval(
        programa_fomento="FNO",
        participantes=[
            {
                "nome": "João Sócio Adm",
                "cpf_cnpj": "222.333.444-55",
                "papel": "SOCIO_ADMINISTRADOR",
                "cargo_funcao": "Diretor",
                "participacao_pct": 100.0,
                "nao_servidor_federal": False,  # Vedado FNO!
            },
            {
                "nome": "Fazendeiro Terceiro Anuente",
                "cpf_cnpj": "333.444.555-66",
                "papel": "PROPRIETARIO_IMOVEL",
                "estado_civil": "UNIAO_ESTAVEL",
                "regime_bens": "COMUNHAO_PARCIAL",
                "conjuge_nome": "Ana Companheira",
                "carta_anuencia_assinada": True,
                "outorga_conjugal_obtida": False,  # Sem assinatura do cônjuge -> invalida!
            },
        ],
    )
    est = res["estrutura_societaria"]
    assert est["apto_protocolo_societario"] is False
    assert est["carta_anuencia"]["aplicavel"] is True
    assert est["carta_anuencia"]["conforme"] is False
    assert len(est["bloqueios"]) >= 2

    rev = credit_review.build_credit_review(res, inp)
    assert rev["parecer"] == credit_review.PARECER_TRAVAR
    bloq_txt = " ".join(b["item"].lower() for b in rev["bloqueadores"])
    assert "servidor público federal" in bloq_txt
    assert "carta de anuência" in bloq_txt or "cônjuge" in bloq_txt


def test_grupo_economico_alimenta_bloco3_carta_consulta_e_enquadramento():
    """grupo_economico[] (>= 10% ou ingerência) eleva o porte no enquadramento oficial
    e popula o Bloco 3 da Carta Consulta e do Projeto Definitivo."""
    # Proponente tem ROB ~2,2M (EPP), mas coligada com 25% tem ROB 15M -> total ~17,2M (Médio I)
    inp, res = _eval(
        participantes=[
            {
                "nome": "Sócio Controlador",
                "cpf_cnpj": "444.555.666-77",
                "papel": "SOCIO_ADMINISTRADOR",
                "cargo_funcao": "Sócio-Diretor",
                "telefone": "(63) 99999-0001",
                "participacao_pct": 60.0,
                "participacao_rs": 120_000.0,
                "nao_servidor_federal": True,
            },
            {
                "nome": "Sócia Minoritária",
                "cpf_cnpj": "555.666.777-88",
                "papel": "SOCIO",
                "cargo_funcao": "Sócia",
                "participacao_pct": 40.0,
                "participacao_rs": 80_000.0,
            },
        ],
        grupo_economico=[
            {
                "cnpj": "98.765.432/0001-10",
                "razao_social": "Frigorífico Araguaia Participações S.A.",
                "pct_participacao": 25.0,
                "ingerencia": False,
                "rob_anual_rs": 15_000_000.0,
                "vinculo_societario": "Coligada (25% dos sócios)",
            },
            {
                "cnpj": "11.222.333/0001-44",
                "razao_social": "Investimento Passivo Ltda",
                "pct_participacao": 5.0,  # < 10% sem ingerência -> NÃO soma!
                "ingerencia": False,
                "rob_anual_rs": 50_000_000.0,
            },
        ],
    )
    enq = res["enquadramento_e_financiadores"]
    assert enq["porte_fno_codigo"] == "MEDIO_I"
    assert enq["enquadramento_detalhado"]["criterio_determinante"] == "GRUPO_ECONOMICO"

    est = res["estrutura_societaria"]
    assert est["soma_participacao_societaria_pct"] == 100.0
    assert est["grupo_economico"]["empresas_consideradas_qtd"] == 1
    assert est["grupo_economico"]["empresas_desconsideradas_qtd"] == 1

    # Carta Consulta Blocos 1-3 + Projeto Definitivo + PDF
    html_cc = documents.render_carta_consulta(res, inp)
    assert "Direção, Controle Societário e Grupo Econômico (Blocos 2 e 3)" in html_cc
    assert "Sócio Controlador" in html_cc
    assert "Frigorífico Araguaia Participações S.A." in html_cc

    html_def = documents.render_projeto_definitivo(res, inp)
    assert '<h2><span class="sec-num">26.</span> Auditoria do Grafo</h2>' in html_def
    assert "Quadro Societário, Multi-Participantes e Grupo Econômico" in html_def
    assert "Frigorífico Araguaia Participações S.A." in html_def

    pdf_cc = documents.render_pdf(res, inp, definitivo=False)
    assert pdf_cc[:5] == b"%PDF-"

    rev = credit_review.build_credit_review(res, inp)
    assert any("grupo econômico" in a["item"].lower() for a in rev["atencao_geral"])
    md = credit_review.render_parecer_markdown(rev, inp)
    assert "Multi-Participantes, Grupo Econômico e Capital Social" in md


def test_fip_controper_participantes_e_efno_payload():
    """FIP_CONTROPER gera titularPrincipal, proprietarios[] e demaisParticipantes[]
    conforme json_FIP_CONTROPER_modelo_03/04.json."""
    inp, res = _eval(
        dados_bancarios={
            "codigo_agencia_conta": "0152",
            "numero_conta_corrente": "998877",
            "debito_automatico": True,
            "id_pessoa_basa": 777001,
            "codigo_tipo_beneficiario_sicor": 1,
            "numero_dap_caf": "SDW0813694502062204190206",
        },
        participantes=[
            {
                "nome": "Produtor Titular",
                "cpf_cnpj": "123.456.789-01",
                "papel": "TITULAR",
                "id_pessoa_basa": 777001,
                "codigo_agencia_conta": "0152",
                "numero_conta_corrente": "998877",
                "debito_automatico": True,
                "numero_dap_caf": "SDW0813694502062204190206",
            },
            {
                "nome": "Cônjuge Coobrigada",
                "cpf_cnpj": "234.567.890-12",
                "papel": "CONJUGE",
                "id_pessoa_basa": 777002,
            },
            {
                "nome": "Avalista Solidário",
                "cpf_cnpj": "345.678.901-23",
                "papel": "AVALISTA",
                "id_pessoa_basa": 777003,
                "estado_civil": "SOLTEIRO",
            },
            {
                "nome": "Proprietário Terra Arrendada",
                "cpf_cnpj": "456.789.012-34",
                "papel": "PROPRIETARIO_IMOVEL",
                "id_pessoa_basa": 777004,
                "carta_anuencia_assinada": True,
                "estado_civil": "SOLTEIRO",
                "imoveis": [
                    {
                        "numeroCar": "TO-1721000-ABCDEF123456",
                        "numeroCib": 1234567,
                        "numeroSncr": 9876543,
                        "outorgaAgua": 0,
                        "percPreservacao": 35.0,
                    }
                ],
            },
        ],
    )
    fip = documents.generate_fip_controper_participantes(res, inp)
    assert fip["titularPrincipal"] == {
        "idPessoa": 777001,
        "codigoTipoBeneficiarioSicor": 1,
        "numeroDap": "SDW0813694502062204190206",
        "debitoAutomatico": True,
        "codigoAgenciaConta": 152,
        "numeroContaCorrente": 998877,
    }
    assert len(fip["demaisParticipantes"]) == 3
    cods = {p["idPessoa"]: p["codigoTipoParticipacao"] for p in fip["demaisParticipantes"]}
    assert cods[777002] == PAPEIS_CONTROPER_CODIGO["CONJUGE"]
    assert cods[777003] == PAPEIS_CONTROPER_CODIGO["AVALISTA"]
    assert cods[777004] == PAPEIS_CONTROPER_CODIGO["PROPRIETARIO_IMOVEL"]
    assert len(fip["proprietarios"]) == 1
    assert fip["proprietarios"][0]["idPessoa"] == 777004
    assert fip["proprietarios"][0]["imoveis"][0]["numeroCar"] == "TO-1721000-ABCDEF123456"

    efno = documents.generate_efno_payload(res, inp)
    assert "fip_controper_participantes" in efno
    assert efno["fip_controper_participantes"]["titularPrincipal"]["idPessoa"] == 777001
    assert efno["estrutura_societaria"]["qtd_participantes"] == 4


def test_domain_fco_api_e_migration_013_gap06(monkeypatch):
    """Valida modelos Pydantic em domain_fco, endpoints /api/v1/projects/{id}/participants
    e /projects/evaluate, além da migration SQL 013 com RLS endurecido."""
    monkeypatch.setenv("FCO_API_V1_ENABLED", "1")
    entities = domain_fco.get_duty_charque_baseline_entities(project_id="proj-gap06")
    entities["project"].capital_social = domain_fco.ShareCapitalModel(
        autorizado_rs=250_000.0,
        subscrito_rs=200_000.0,
        integralizado_rs=150_000.0,
        tipo_participacao="QUOTAS",
    )
    entities["participants"] = [
        domain_fco.ProjectParticipantModel(
            project_id="proj-gap06",
            cpf_cnpj="111.222.333-44",
            nome="Avalista Casado",
            papel=domain_fco.ParticipantRole.AVALISTA,
            estado_civil=domain_fco.MaritalStatus.CASADO,
            regime_bens=domain_fco.PropertyRegime.COMUNHAO_PARCIAL,
            outorga_conjugal_obtida=True,
        )
    ]
    entities["economic_group"] = [
        domain_fco.EconomicGroupMemberModel(
            project_id="proj-gap06",
            cnpj="22.333.444/0001-55",
            razao_social="Coligada Norte Ltda",
            pct_participacao=15.0,
            rob_anual_rs=3_000_000.0,
        )
    ]
    assert entities["economic_group"][0].qualificada_grupo is True
    dag_inp = domain_fco.compile_entities_to_dag_inputs(entities)
    assert len(dag_inp.participantes) == 1
    assert len(dag_inp.grupo_economico) == 1
    assert dag_inp.capital_social["integralizado_rs"] == 150_000.0

    client = TestClient(app)
    r_create = client.post(
        "/api/v1/projects",
        json={"company_name": "Agro Palmas Ltda", "cnpj_cpf": CNPJ_VALIDO, "program_code": "FNO"},
    )
    assert r_create.status_code == 200
    pid = r_create.json()["project_id"]

    r_put = client.put(
        f"/api/v1/projects/{pid}/participants",
        json={
            "participants": [
                {
                    "project_id": pid,
                    "cpf_cnpj": "111.222.333-44",
                    "nome": "Avalista Teste",
                    "papel": "AVALISTA",
                    "estado_civil": "CASADO",
                    "regime_bens": "COMUNHAO_PARCIAL",
                    "outorga_conjugal_obtida": False,
                }
            ],
            "economic_group": [
                {
                    "project_id": pid,
                    "cnpj": "22.333.444/0001-55",
                    "razao_social": "Grupo Tocantins S.A.",
                    "pct_participacao": 20.0,
                    "rob_anual_rs": 6_000_000.0,
                }
            ],
            "capital_social": {"autorizado_rs": 300_000.0, "subscrito_rs": 200_000.0, "integralizado_rs": 120_000.0},
        },
    )
    assert r_put.status_code == 200
    assert r_put.json()["total_participants"] == 1

    r_get = client.get(f"/api/v1/projects/{pid}")
    assert r_get.status_code == 200
    assert len(r_get.json()["participants"]) == 1
    assert len(r_get.json()["economic_group"]) == 1

    r_eval = client.post(
        "/projects/evaluate",
        json={
            "inputs": {
                "cnpj_ou_cpf": CNPJ_VALIDO,
                "capital_social": {"autorizado_rs": 200_000.0, "subscrito_rs": 150_000.0, "integralizado_rs": 100_000.0},
                "participantes": [{"nome": "Avalista Teste", "papel": "AVALISTA", "estado_civil": "SOLTEIRO"}],
                "grupo_economico": [{"razao_social": "Coligada A", "pct_participacao": 12.0, "rob_anual_rs": 5_000_000.0}],
            }
        },
    )
    assert r_eval.status_code == 200
    eval_data = r_eval.json()
    assert eval_data["estrutura_societaria"]["ativo"] is True
    assert eval_data["enquadramento_e_financiadores"]["porte_fno_codigo"] == "PEQUENO_MEDIO"

    mig = (REPO_ROOT / "supabase" / "migrations" / "013_participantes_arvore_societaria.sql").read_text(encoding="utf-8")
    assert "project_capital_structure" in mig
    assert "project_participants" in mig
    assert "project_economic_group" in mig
    assert "ENABLE ROW LEVEL SECURITY" in mig
    assert "service_role" in mig
    assert "GRANT ALL PRIVILEGES" in mig and "TO anon" not in mig
