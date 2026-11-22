"""Testes do GAP-05: Entidade Endividamento Prévio SCR (Quadro 12 colunas oficiais BASA)
+ Restritivos na data do protocolo (SERASA/CADIN/CIOB/SCR/Rating AA..H)
+ Dedução opt-in do serviço da dívida prévia no CFADS/CAPAG
+ Renderização no Projeto Definitivo (HTML/PDF), XLSX ('Quadro SCR') e Credit Review."""

from __future__ import annotations

import io
from pathlib import Path

import openpyxl
import pytest
from fastapi.testclient import TestClient

from src import documents
from src.api import app
from src.credit_review import (
    PARECER_RESSALVAS,
    PARECER_SEGUIR,
    PARECER_TRAVAR,
    build_credit_review,
    render_parecer_markdown,
)
from src.domain_fco import ProjectDebtSCRModel, ProjectRestrictivesModel
from src.endividamento_scr import (
    COLUNAS_QUADRO_SCR_OFICIAIS,
    RATING_RISCO_BASA_REDUTOR,
    avaliar_endividamento_scr,
    avaliar_restritivos_protocolo,
)
from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs
from src.export_xlsx import generate_viability_xlsx

CNPJ_TESTE = "11.222.333/0001-81"

CONTRATO_BASA_EXEMPLO = {
    "banco": "Banco da Amazônia S.A. (BASA)",
    "num_contrato": "FNO-2024-009812",
    "valor_contratado_rs": 180_000.0,
    "taxa_juros": 10.5,
    "finalidade": "Investimento Industrial",
    "imovel_objeto": "Lote 12 Distrito Industrial Palmas/TO",
    "garantias_vinculadas": "Hipoteca 1º grau + Alienação fiduciária",
    "num_parcelas": 36,
    "valor_parcela_rs": 4_500.0,
    "data_prox_parcela": "2026-12-15",
    "saldo_devedor_rs": 120_000.0,
    "data_vencimento_final": "2029-11-15",
    "basa_sn": True,
    "vencido_rs": 0.0,
    "prejuizo_rs": 0.0,
}

CONTRATO_OUTRO_BANCO_EXEMPLO = {
    "banco": "Banco do Brasil S.A.",
    "num_contrato": "BB-GIRO-77441",
    "valor_contratado_rs": 90_000.0,
    "taxa_juros": 14.0,
    "finalidade": "Capital de Giro",
    "imovel_objeto": "Sede Palmas/TO",
    "garantias_vinculadas": "Aval dos sócios",
    "num_parcelas": 24,
    "valor_parcela_rs": 2_500.0,
    "data_prox_parcela": "2026-12-10",
    "saldo_devedor_rs": 52_000.0,
    "data_vencimento_final": "2028-11-10",
    "basa_sn": False,
    "vencido_rs": 0.0,
    "prejuizo_rs": 0.0,
}


def test_golden_master_intacto_com_defaults_vazios_scr():
    """Defaults vazios (dividas_existentes_scr=[], restritivos={}) preservam
    integralmente o Golden Master (legado e corrigido) e o parecer SEGUIR."""
    inp_leg = MinimumViableProjectInputs(corrigir_bugs_planilha_legada=False)
    res_leg = FinancialViabilityDAG(inp_leg).evaluate()
    assert res_leg["indicadores_viabilidade"]["vpl_liquido_12aa_rs"] == 457_413.06
    assert res_leg["usos_e_fontes"]["financiamento_fomento_rs"] == 224_900.92
    assert res_leg["solvencia_bancaria"]["invariante_usos_fontes_residuo_rs"] == 0.0

    inp_cor = MinimumViableProjectInputs(cnpj_ou_cpf=CNPJ_TESTE)
    res_cor = FinancialViabilityDAG(inp_cor).evaluate()
    assert res_cor["indicadores_viabilidade"]["vpl_liquido_12aa_rs"] == 417_339.34
    assert res_cor["indicadores_viabilidade"]["tir_interna_6_anos_pct"] == 42.42
    assert res_cor["solvencia_bancaria"]["politica"]["dscr_minimo_observado"] == 2.97
    assert "deducao_scr_ativa" not in res_cor["solvencia_bancaria"]

    scr = res_cor["endividamento_scr"]
    assert scr["ativo"] is False
    assert scr["deduzir_divida_previa_cfads"] is False
    assert scr["resumo"]["qtd_contratos"] == 0
    assert scr["resumo"]["servico_anual_total_rs"] == [0.0] * 6
    assert scr["restritivos"]["bloqueado_protocolo"] is False

    review = build_credit_review(res_cor, inp_cor)
    assert review["parecer"] == PARECER_RESSALVAS  # AUD-MET-04: garantias Check_up NAO_CONFORME
    assert review["resumo"]["scr_ativo"] is False
    assert review["resumo"]["scr_bloqueado_protocolo"] is False


def test_quadro_scr_12_colunas_basa_sn_e_totalizacoes():
    """Valida as 12 colunas oficiais do Quadro SCR, inferência automática de basa_sn
    e consolidação de saldos BASA vs outros bancos."""
    assert len(COLUNAS_QUADRO_SCR_OFICIAIS) == 12
    assert COLUNAS_QUADRO_SCR_OFICIAIS[0] == "BANCO"
    assert COLUNAS_QUADRO_SCR_OFICIAIS[11] == "DATA VENCIMENTO FINAL"

    contrato_inferido = dict(CONTRATO_BASA_EXEMPLO)
    contrato_inferido.pop("basa_sn")  # deve inferir True a partir de "Banco da Amazônia"

    scr = avaliar_endividamento_scr(
        [contrato_inferido, CONTRATO_OUTRO_BANCO_EXEMPLO],
        {"data_consulta": "2026-11-21", "data_protocolo": "2026-11-21", "serasa_ok": True, "cadin_ok": True, "ciob_ok": True, "rating_risco_basa": "AA"},
        scr_data_base="2026-10",
        autorizacao_scr_assinada=True,
        n_years=6,
    )
    assert scr["ativo"] is True
    assert scr["scr_data_base"] == "2026-10"
    assert scr["autorizacao_scr_assinada"] is True
    assert scr["resumo"]["qtd_contratos"] == 2
    assert scr["resumo"]["qtd_contratos_basa"] == 1
    assert scr["resumo"]["qtd_contratos_outros_bancos"] == 1
    assert scr["dividas"][0]["basa_sn"] is True
    assert scr["dividas"][1]["basa_sn"] is False
    assert scr["resumo"]["valor_contratado_total_rs"] == 270_000.0
    assert scr["resumo"]["saldo_devedor_total_rs"] == 172_000.0
    assert scr["resumo"]["saldo_devedor_basa_rs"] == 120_000.0
    assert scr["resumo"]["saldo_devedor_outros_bancos_rs"] == 52_000.0

    # Serviço anual esperado:
    # Contrato 1: 36x R$ 4.500 = R$ 54.000/ano nos anos 1, 2, 3
    # Contrato 2: 24x R$ 2.500 = R$ 30.000/ano nos anos 1, 2
    assert scr["resumo"]["servico_anual_total_rs"] == [
        84_000.0,
        84_000.0,
        54_000.0,
        0.0,
        0.0,
        0.0,
    ]
    assert scr["resumo"]["servico_total_horizonte_rs"] == 222_000.0
    assert scr["restritivos"]["consulta_na_data_protocolo"] is True
    assert scr["restritivos"]["consulta_vencida"] is False
    assert scr["restritivos"]["bloqueado_protocolo"] is False


def test_deducao_optin_servico_divida_previa_no_cfads_e_capag():
    """Em modo opt-in (deduzir_divida_previa_cfads=True), o serviço da dívida prévia
    SCR é deduzido do CFADS/CAPAG, reduzindo ICSD-CFADS e acionando Trava #12 BASA
    quando o comprometimento ultrapassa 70%. Com deduzir_divida_previa_cfads=False,
    CFADS/ICSD preservam o baseline."""
    inp_base = MinimumViableProjectInputs(cnpj_ou_cpf=CNPJ_TESTE)
    res_base = FinancialViabilityDAG(inp_base).evaluate()
    cfads_base = res_base["solvencia_bancaria"]["cfads_rs"]
    dscr_base = res_base["solvencia_bancaria"]["politica"]["dscr_minimo_observado"]

    # Contrato pesado: R$ 11.000/mês por 48 meses = R$ 132.000/ano nos anos 1..4
    divida_pesada = {
        **CONTRATO_BASA_EXEMPLO,
        "valor_contratado_rs": 500_000.0,
        "saldo_devedor_rs": 420_000.0,
        "num_parcelas": 48,
        "valor_parcela_rs": 11_000.0,
    }
    inp_com_scr = MinimumViableProjectInputs(
        cnpj_ou_cpf=CNPJ_TESTE,
        scr_data_base="2026-10",
        autorizacao_scr_assinada=True,
        dividas_existentes_scr=[divida_pesada],
        deduzir_divida_previa_cfads=True,
    )
    res_com_scr = FinancialViabilityDAG(inp_com_scr).evaluate()
    sol_scr = res_com_scr["solvencia_bancaria"]
    assert sol_scr["deducao_scr_ativa"] is True
    assert sol_scr["cfads_antes_scr_rs"] == cfads_base
    assert sol_scr["servico_divida_previa_scr_rs"] == [132_000.0, 132_000.0, 132_000.0, 132_000.0, 0.0, 0.0]
    for t in range(4):
        assert round(sol_scr["cfads_rs"][t], 2) == round(cfads_base[t] - 132_000.0, 2)
    assert sol_scr["politica"]["dscr_minimo_observado"] < dscr_base
    assert sol_scr["comprometimento_disponibilidade_bruta_pct"] > 70.0
    assert res_com_scr["checkup_basa"]["travas_por_codigo"]["comprometimento_disponibilidade_bruta"]["veredito"] == "Insatisfatório"

    # VPL do projeto permanece intacto (dedução SCR atua sobre solvência/CFADS/CAPAG)
    assert res_com_scr["indicadores_viabilidade"]["vpl_liquido_12aa_rs"] == res_base["indicadores_viabilidade"]["vpl_liquido_12aa_rs"]

    # Modo informativo (deduzir_divida_previa_cfads=False): CFADS e ICSD iguais ao baseline
    inp_sem_ded = MinimumViableProjectInputs(
        cnpj_ou_cpf=CNPJ_TESTE,
        dividas_existentes_scr=[divida_pesada],
        deduzir_divida_previa_cfads=False,
    )
    res_sem_ded = FinancialViabilityDAG(inp_sem_ded).evaluate()
    assert res_sem_ded["endividamento_scr"]["ativo"] is True
    assert res_sem_ded["endividamento_scr"]["deduzir_divida_previa_cfads"] is False
    assert res_sem_ded["solvencia_bancaria"]["cfads_rs"] == cfads_base
    assert res_sem_ded["solvencia_bancaria"]["politica"]["dscr_minimo_observado"] == dscr_base


@pytest.mark.parametrize(
    "vencido,prejuizo",
    [
        (1_500.0, 0.0),
        (0.0, 800.0),
        (2_000.0, 500.0),
    ],
)
def test_trava_vencido_mais_prejuizo_maior_que_zero_bloqueia_protocolo(vencido, prejuizo):
    """Regra M_ProcessarSCR_GravarParticipantes: (vencido_rs + prejuizo_rs) > 0
    ativa SCR_SN='Sim' e gera bloqueador no build_credit_review (parecer='travar')."""
    divida_inad = {
        **CONTRATO_BASA_EXEMPLO,
        "vencido_rs": vencido,
        "prejuizo_rs": prejuizo,
    }
    inp = MinimumViableProjectInputs(
        cnpj_ou_cpf=CNPJ_TESTE,
        dividas_existentes_scr=[divida_inad],
        restritivos={"data_consulta": "2026-11-21", "data_protocolo": "2026-11-21", "rating_risco_basa": "A"},
    )
    res = FinancialViabilityDAG(inp).evaluate()
    rest = res["endividamento_scr"]["restritivos"]
    assert rest["scr_sn"] == "Sim"
    assert rest["trava_vencido_prejuizo_ativa"] is True
    assert rest["bloqueado_protocolo"] is True

    review = build_credit_review(res, inp)
    assert review["parecer"] == PARECER_TRAVAR
    assert review["resumo"]["scr_bloqueado_protocolo"] is True
    assert any("SCR com saldo vencido ou em prejuízo ativo" in b["item"] for b in review["bloqueadores"])


@pytest.mark.parametrize("rating_bloqueado", ["D", "E", "F", "G", "H"])
def test_trava_rating_d_a_h_bloqueia_protocolo(rating_bloqueado):
    """Ratings D..H zeram redutor (0%) e bloqueiam protocolo (PIOR_RISCO > 4)."""
    inp = MinimumViableProjectInputs(
        cnpj_ou_cpf=CNPJ_TESTE,
        restritivos={
            "data_consulta": "2026-11-21",
            "data_protocolo": "2026-11-21",
            "serasa_ok": True,
            "cadin_ok": True,
            "ciob_ok": True,
            "rating_risco_basa": rating_bloqueado,
        },
    )
    res = FinancialViabilityDAG(inp).evaluate()
    rest = res["endividamento_scr"]["restritivos"]
    assert rest["rating_risco_basa"] == rating_bloqueado
    assert rest["rating_redutor_fator"] == 0.0
    assert rest["trava_rating_bloqueado"] is True
    assert rest["bloqueado_protocolo"] is True

    review = build_credit_review(res, inp)
    assert review["parecer"] == PARECER_TRAVAR
    assert any(f"Rating de risco BASA '{rating_bloqueado}'" in b["item"] for b in review["bloqueadores"])


@pytest.mark.parametrize(
    "rating_ok,redutor_esperado",
    [("AA", 1.00), ("A", 0.95), ("B", 0.90), ("C", 0.85)],
)
def test_ratings_aa_a_c_elegiveis_com_redutor_oficial(rating_ok, redutor_esperado):
    """Ratings AA..C permanecem elegíveis com o redutor oficial (100/95/90/85%)."""
    assert RATING_RISCO_BASA_REDUTOR[rating_ok] == redutor_esperado
    inp = MinimumViableProjectInputs(
        cnpj_ou_cpf=CNPJ_TESTE,
        restritivos={
            "data_consulta": "2026-11-21",
            "data_protocolo": "2026-11-21",
            "serasa_ok": True,
            "cadin_ok": True,
            "ciob_ok": True,
            "rating_risco_basa": rating_ok,
        },
    )
    res = FinancialViabilityDAG(inp).evaluate()
    rest = res["endividamento_scr"]["restritivos"]
    assert rest["trava_rating_bloqueado"] is False
    assert rest["bloqueado_protocolo"] is False
    assert rest["rating_redutor_fator"] == redutor_esperado

    review = build_credit_review(res, inp)
    assert review["parecer"] == PARECER_RESSALVAS  # AUD-MET-04: garantias Check_up NAO_CONFORME
    if rating_ok in ("A", "B", "C"):
        assert any("reduz teto financiável" in a["item"] for a in review["atencao_geral"])


def test_restritivos_serasa_cadin_ciob_e_reconsulta_na_data_protocolo():
    """Valida bloqueio por SERASA/CADIN/CIOB sem tratamento ATENDIDO, liberação com
    tratamento ATENDIDO, e verificação prioritária quando data_consulta < data_protocolo."""
    # 1. SERASA + CADIN ativos sem tratamento -> bloqueia
    inp_rest = MinimumViableProjectInputs(
        cnpj_ou_cpf=CNPJ_TESTE,
        restritivos={
            "data_consulta": "2026-11-21",
            "data_protocolo": "2026-11-21",
            "serasa_ok": False,
            "cadin_ok": False,
            "ciob_ok": True,
            "rating_risco_basa": "B",
        },
    )
    res_rest = FinancialViabilityDAG(inp_rest).evaluate()
    rev_rest = build_credit_review(res_rest, inp_rest)
    assert rev_rest["parecer"] == PARECER_TRAVAR
    assert any("SERASA, CADIN" in b["item"] for b in rev_rest["bloqueadores"])

    # 2. Restritivo com tratamento formal ATENDIDO -> não bloqueia
    r_atendido = avaliar_restritivos_protocolo(
        {
            "data_consulta": "2026-11-21",
            "data_protocolo": "2026-11-21",
            "serasa_ok": False,
            "tratamento_restricao": "ATENDIDO",
            "rating_risco_basa": "B",
        }
    )
    assert r_atendido["bloqueado_por_restritivo_cadastral"] is False
    assert r_atendido["bloqueado_protocolo"] is False

    # 3. Consulta vencida (2 dias antes do protocolo) + autorização SCR não assinada -> RESSALVAS
    inp_def = MinimumViableProjectInputs(
        cnpj_ou_cpf=CNPJ_TESTE,
        autorizacao_scr_assinada=False,
        restritivos={
            "data_consulta": "2026-11-19",
            "data_protocolo": "2026-11-21",
            "serasa_ok": True,
            "cadin_ok": True,
            "ciob_ok": True,
            "rating_risco_basa": "AA",
        },
    )
    res_def = FinancialViabilityDAG(inp_def).evaluate()
    assert res_def["endividamento_scr"]["restritivos"]["consulta_vencida"] is True
    assert res_def["endividamento_scr"]["restritivos"]["dias_defasagem_consulta"] == 2
    rev_def = build_credit_review(res_def, inp_def)
    assert rev_def["parecer"] == PARECER_RESSALVAS
    assert any("fora da data do protocolo" in v["item"] for v in rev_def["verificacoes_prioritarias"])
    assert any("Autorização de Consulta ao SCR" in v["item"] for v in rev_def["verificacoes_prioritarias"])


def test_pmt_fallback_e_desconsiderar_analise():
    """Quando valor_parcela_rs=0 e saldo_devedor_rs>0, calcula PMT PRICE; contrato
    com desconsiderar_analise=True entra no quadro mas não consome CFADS."""
    scr = avaliar_endividamento_scr(
        [
            {
                "banco": "Caixa Econômica Federal",
                "num_contrato": "CEF-001",
                "valor_contratado_rs": 60_000.0,
                "taxa_juros": 12.0,
                "num_parcelas": 12,
                "valor_parcela_rs": 0.0,
                "saldo_devedor_rs": 60_000.0,
            },
            {
                "banco": "Sicredi",
                "num_contrato": "SIC-DESC",
                "valor_contratado_rs": 50_000.0,
                "num_parcelas": 12,
                "valor_parcela_rs": 4_000.0,
                "saldo_devedor_rs": 48_000.0,
                "desconsiderar_analise": True,
            },
        ],
        n_years=6,
    )
    assert scr["resumo"]["qtd_contratos"] == 2
    # Contrato 1 (~63.6k no ano 1 via PMT 12% a.a.); Contrato 2 zerado no serviço
    assert 63_000.0 < scr["dividas"][0]["servico_anual_rs"][0] < 64_500.0
    assert scr["dividas"][1]["servico_anual_rs"] == [0.0] * 6
    assert scr["resumo"]["servico_anual_total_rs"][0] == scr["dividas"][0]["servico_anual_rs"][0]


def test_e2e_api_projeto_definitivo_html_pdf_xlsx_efno_e_migration():
    """Valida integração completa em /projects/evaluate, /projects/credit-review,
    Projeto Definitivo (HTML preservando seção 26 + PDF), aba 'Quadro SCR' no XLSX,
    payload e-FNO, modelos Pydantic e migration 012."""
    payload_inputs = {
        "cnpj_ou_cpf": CNPJ_TESTE,
        "scr_data_base": "2026-10",
        "autorizacao_scr_assinada": True,
        "dividas_existentes_scr": [CONTRATO_BASA_EXEMPLO, CONTRATO_OUTRO_BANCO_EXEMPLO],
        "restritivos": {
            "data_consulta": "2026-11-21",
            "data_protocolo": "2026-11-21",
            "serasa_ok": True,
            "cadin_ok": True,
            "ciob_ok": True,
            "rating_risco_basa": "A",
        },
        "deduzir_divida_previa_cfads": True,
    }
    client = TestClient(app)
    r_eval = client.post("/projects/evaluate", json={"inputs": payload_inputs})
    assert r_eval.status_code == 200
    body_eval = r_eval.json()
    assert body_eval["endividamento_scr"]["ativo"] is True
    assert body_eval["endividamento_scr"]["resumo"]["qtd_contratos"] == 2
    assert body_eval["solvencia_bancaria"]["deducao_scr_ativa"] is True

    r_rev = client.post("/projects/credit-review", json={"inputs": payload_inputs})
    assert r_rev.status_code == 200
    body_rev = r_rev.json()
    assert body_rev["endividamento_scr"]["resumo"]["saldo_devedor_total_rs"] == 172_000.0
    md = render_parecer_markdown(body_rev, MinimumViableProjectInputs(**payload_inputs))
    assert "## Endividamento Prévio (SCR) e Restritivos na Data do Protocolo" in md

    inp = MinimumViableProjectInputs(**payload_inputs)
    res = FinancialViabilityDAG(inp).evaluate()

    # HTML Projeto Definitivo: preserva seção 26 e renderiza seção 29 Quadro SCR
    html_def = documents.render_projeto_definitivo(res, inp)
    assert '<h2><span class="sec-num">26.</span> Auditoria do Grafo</h2>' in html_def
    assert "Quadro de Endividamento — SCR e Restritivos" in html_def
    assert "FNO-2024-009812" in html_def
    assert "BB-GIRO-77441" in html_def
    assert "Serviço anual da dívida prévia (SCR)" in html_def
    assert "Restritivos na Data do Protocolo e Rating de Risco BASA" in html_def

    # PDF Projeto Definitivo
    pdf_bytes = documents.render_pdf(res, inp, definitivo=True)
    assert pdf_bytes[:5] == b"%PDF-"
    lines_pdf = documents._pdf_lines(res, inp, definitivo=True)
    assert any("QUADRO DE ENDIVIDAMENTO SCR E RESTRITIVOS" in ln for ln in lines_pdf)
    assert any("FNO-2024-009812" in ln for ln in lines_pdf)

    # XLSX: aba 'Quadro SCR' com 12 colunas oficiais + BASA/Vencido/Prejuízo + Total
    buf = generate_viability_xlsx(res, inp)
    wb = openpyxl.load_workbook(io.BytesIO(buf.getvalue()))
    assert "Quadro SCR" in wb.sheetnames
    ws_scr = wb["Quadro SCR"]
    headers_row = [ws_scr.cell(4, c).value for c in range(1, 16)]
    assert headers_row[0] == "BANCO"
    assert headers_row[1] == "Nº CONTRATO"
    assert headers_row[11] == "DATA VENCIMENTO FINAL"
    assert headers_row[12] == "BASA (S/N)"
    assert headers_row[13] == "VENCIDO (R$)"
    assert headers_row[14] == "PREJUÍZO (R$)"
    assert ws_scr.cell(5, 2).value == "FNO-2024-009812"
    assert ws_scr.cell(5, 13).value == "Sim"
    assert ws_scr.cell(6, 2).value == "BB-GIRO-77441"
    assert ws_scr.cell(6, 13).value == "Não"
    assert ws_scr.cell(7, 1).value == "TOTAL GERAL SCR"
    assert ws_scr.cell(7, 11).value == 172_000.0

    # Payload e-FNO inclui bloco endividamento_scr
    efno = documents.generate_efno_payload(res, inp)
    assert efno["endividamento_scr"]["resumo"]["saldo_devedor_total_rs"] == 172_000.0

    # Modelos Pydantic de domínio (domain_fco)
    m_debt = ProjectDebtSCRModel(project_id="p-1", **CONTRATO_BASA_EXEMPLO)
    assert m_debt.basa_sn is True
    assert m_debt.saldo_devedor_rs == 120_000.0
    m_rest = ProjectRestrictivesModel(project_id="p-1", rating_risco_basa="A", serasa_ok=True)
    assert m_rest.rating_risco_basa == "A"

    # Migration 012 versionada com tabelas, colunas oficiais e RLS
    mig_path = Path("supabase/migrations/012_endividamento_scr_restritivos.sql")
    assert mig_path.exists()
    sql = mig_path.read_text(encoding="utf-8")
    for token in (
        "viabilidade_graph.project_debts_scr",
        "viabilidade_graph.project_restrictives",
        "valor_contratado_rs",
        "garantias_vinculadas",
        "data_vencimento_final",
        "basa_sn",
        "vencido_rs",
        "prejuizo_rs",
        "rating_risco_basa",
        "ENABLE ROW LEVEL SECURITY",
    ):
        assert token in sql
