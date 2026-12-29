"""Testes do GAP-02: Motor Check_up BASA (12 travas oficiais),
comprometimento <= 70% (1,43x) / PRONAF <= 80% (1,25x) e fix do bug '12 anos'."""

from __future__ import annotations

import copy
import io

import openpyxl
from fastapi.testclient import TestClient

from src import documents
from src.api import app
from src.checkup_basa import (
    DSCR_MINIMO_BASA_FNO,
    DSCR_MINIMO_BASA_PRONAF,
    TETO_COMPROMETIMENTO_FNO_PCT,
    TETO_COMPROMETIMENTO_PRONAF_PCT,
    build_checkup_basa,
)
from src.credit_review import (
    PARECER_RESSALVAS,
    PARECER_SEGUIR,
    PARECER_TRAVAR,
    build_credit_review,
    render_parecer_markdown,
)
from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs
from src.export_xlsx import generate_viability_xlsx

CNPJ_TESTE = "12.345.678/0001-90"


def _eval(**kw):
    inp = MinimumViableProjectInputs(cnpj_ou_cpf=CNPJ_TESTE, **kw)
    return inp, FinancialViabilityDAG(inp).evaluate()


def test_golden_master_intacto_e_checkup_com_12_travas():
    """Golden Master preservado bit-a-bit e bloco checkup_basa presente com 12 travas."""
    inp_leg = MinimumViableProjectInputs(corrigir_bugs_planilha_legada=False)
    res_leg = FinancialViabilityDAG(inp_leg).evaluate()
    assert res_leg["indicadores_viabilidade"]["vpl_liquido_12aa_rs"] == 457413.06
    assert res_leg["usos_e_fontes"]["financiamento_fomento_rs"] == 224900.92
    assert res_leg["solvencia_bancaria"]["invariante_usos_fontes_residuo_rs"] == 0.0

    inp, res = _eval()
    assert res["indicadores_viabilidade"]["vpl_liquido_12aa_rs"] == 354310.08
    assert res["indicadores_viabilidade"]["tir_interna_6_anos_pct"] == 40.25
    assert res["solvencia_bancaria"]["politica"]["piso_dscr"] == 1.30
    assert res["solvencia_bancaria"]["politica"]["dscr_minimo_observado"] == 2.97
    assert res["solvencia_bancaria"]["politica"]["aprovado"] is True

    ck = res["checkup_basa"]
    assert ck["total_travas"] == 12
    assert len(ck["travas"]) == 12
    assert [t["numero"] for t in ck["travas"]] == list(range(1, 13))
    assert ck["teto_comprometimento_pct"] == TETO_COMPROMETIMENTO_FNO_PCT == 70.0
    assert ck["dscr_minimo_basa_equivalente"] == DSCR_MINIMO_BASA_FNO == 1.43
    # Golden Master: TIR 40,25% > 35% -> ALERTA no Check_up BASA; comprometimento ~33,67% -> OK
    assert ck["travas_por_codigo"]["tir"]["veredito"] == "ALERTA"
    assert ck["travas_por_codigo"]["ponto_nivelamento"]["veredito"] == "OK"
    assert ck["travas_por_codigo"]["capital_giro_financiamento"]["veredito"] == "OK"
    assert ck["travas_por_codigo"]["redito_receita"]["veredito"] == "OK"
    assert ck["travas_por_codigo"]["comprometimento_disponibilidade_bruta"]["veredito"] == "OK"
    assert ck["travas_por_codigo"]["capital_social_endividamento"]["veredito"] == "Prejudicado"
    assert ck["travas_por_codigo"]["receita_atual_media_12m"]["veredito"] == "Prejudicado"
    assert ck["travas_por_codigo"]["redito_atual_lair_dre"]["veredito"] == "Prejudicado"
    # Determinismo estrito
    assert build_checkup_basa(res, inp) == ck


def test_dscr_135x_sinaliza_insatisfatorio_no_checkup_e_credit_review():
    """DIV-02: projeto com DSCR 1,35x passa o piso legado 1,30x, mas compromete 74,07% (> 70%)
    e DEVE sinalizar 'Insatisfatório' no Check_up BASA e no parecer pré-protocolo."""
    inp, res = _eval()
    mut = copy.deepcopy(res)
    mut["solvencia_bancaria"]["icsd_cfads_ano_a_ano"] = [2.10, 1.35, 1.60, 1.80, 2.00, 2.20]
    mut["solvencia_bancaria"]["media_icsd_cfads"] = 1.84
    mut["solvencia_bancaria"]["politica"] = {
        "piso_dscr": 1.30,
        "dscr_minimo_observado": 1.35,
        "anos_abaixo_do_piso": [],
        "aprovado": True,  # piso legado 1,30 aprovaria!
    }

    ck = build_checkup_basa(mut, inp)
    tr12 = ck["travas_por_codigo"]["comprometimento_disponibilidade_bruta"]
    assert tr12["valor"] == 74.07
    assert tr12["veredito"] == "Insatisfatório"
    assert tr12["status"] == "NAO_CONFORME"

    review = build_credit_review(mut, inp)
    assert review["checkup_basa"]["travas_por_codigo"]["comprometimento_disponibilidade_bruta"]["veredito"] == "Insatisfatório"
    assert review["parecer"] == PARECER_RESSALVAS
    assert any(
        "Insatisfatório" in v["item"] and "70%" in v["item"]
        for v in review["verificacoes_prioritarias"]
    )


def test_cenario_real_dag_dscr_entre_130_e_142_sinaliza_insatisfatorio():
    """Cenário real calculado pelo DAG (sem mutação artificial) com DSCR ~1,34x:
    política legada (1,30x) aprova, mas Check_up BASA (<=70% / 1,43x) sinaliza Insatisfatório.
    AUD-MET-17: os dois vereditos ficam explícitos e o sinal consolidado reprova."""
    inp, res = _eval(
        obras_civis_total_rs=134_221.86 * 2.1,
        maquinas_equipamentos_total_rs=78_623.50 * 2.1,
    )
    pol = res["solvencia_bancaria"]["politica"]
    assert 1.30 <= pol["dscr_minimo_observado"] < 1.43
    assert pol["aprovado_politica_interna"] is True
    assert pol["aprovado_checkup_basa"] is False
    assert pol["aprovado"] is False  # consolidado: nunca aprovado com trava oficial Insatisfatório
    tr12 = res["checkup_basa"]["travas_por_codigo"]["comprometimento_disponibilidade_bruta"]
    assert tr12["valor"] > 70.0
    assert tr12["veredito"] == "Insatisfatório"
    assert res["solvencia_bancaria"]["comprometimento_basa_veredito"] == "Insatisfatório"
    rev = build_credit_review(res, inp)
    assert rev["parecer"] == PARECER_RESSALVAS
    assert any("Insatisfatório" in v["item"] for v in rev["verificacoes_prioritarias"])
    dv = rev["resumo"]["dscr_vereditos"]
    assert dv["aprovado_politica_interna"] is True
    assert dv["aprovado_checkup_basa"] is False
    assert dv["aprovado_consolidado"] is False
    md = render_parecer_markdown(rev, inp)
    assert "Vereditos DSCR" in md and "política interna" in md


def test_dscr_135x_pronaf_aceita_ate_80pct_e_reprova_120x():
    """No modo PRONAF (Manual Consolidado V1.1 p. 26), teto de comprometimento é 80% (DSCR >= 1,25x)
    e há monitoramento de Custo/Receita <= 60% e vedação de reinversão de lucro."""
    inp, res = _eval(programa_fomento="PRONAF Mais Alimentos")
    assert res["checkup_basa"]["modalidade"] == "PRONAF"
    assert res["checkup_basa"]["teto_comprometimento_pct"] == TETO_COMPROMETIMENTO_PRONAF_PCT == 80.0
    assert res["checkup_basa"]["dscr_minimo_basa_equivalente"] == DSCR_MINIMO_BASA_PRONAF == 1.25
    assert res["checkup_basa"]["pronaf"]["ativo"] is True
    assert res["checkup_basa"]["pronaf"]["teto_custo_receita_pct"] == 60.0
    assert res["checkup_basa"]["pronaf"]["reinversao_lucro_permitida"] is False

    # DSCR 1,35x (74,07%) <= 80% -> OK no PRONAF
    mut_ok = copy.deepcopy(res)
    mut_ok["solvencia_bancaria"]["icsd_cfads_ano_a_ano"] = [2.0, 1.35, 1.5, 1.7, 1.9, 2.0]
    mut_ok["solvencia_bancaria"]["politica"]["dscr_minimo_observado"] = 1.35
    ck_ok = build_checkup_basa(mut_ok, inp)
    assert ck_ok["travas_por_codigo"]["comprometimento_disponibilidade_bruta"]["veredito"] == "OK"

    # DSCR 1,20x (83,33%) > 80% -> Insatisfatório no PRONAF
    mut_fail = copy.deepcopy(res)
    mut_fail["solvencia_bancaria"]["icsd_cfads_ano_a_ano"] = [2.0, 1.20, 1.5, 1.7, 1.9, 2.0]
    mut_fail["solvencia_bancaria"]["politica"]["dscr_minimo_observado"] = 1.20
    ck_fail = build_checkup_basa(mut_fail, inp)
    assert ck_fail["travas_por_codigo"]["comprometimento_disponibilidade_bruta"]["veredito"] == "Insatisfatório"


def test_travas_giro_capital_social_redito_tir_pn_historico_e_garantias():
    """Cobre cada uma das travas #3 a #11 dentro e fora da faixa oficial BASA."""
    # 1. Trava #3 Giro/Financiamento (> 50% FNO -> Acima Limite FNO; > 30% FINAME -> Acima Limite FINAME)
    inp_giro, res_giro = _eval(pct_capital_giro_associado=1.20)
    assert res_giro["checkup_basa"]["travas_por_codigo"]["capital_giro_financiamento"]["veredito"] == "Acima Limite FNO"
    rev_giro = build_credit_review(res_giro, inp_giro)
    # FIX-MET-11: giro 120% leva a DSCR 0,88 / comprometimento 122% (> teto) => travar
    assert rev_giro["parecer"] == PARECER_TRAVAR
    assert any("Acima Limite FNO" in v["item"] for v in rev_giro["verificacoes_prioritarias"])

    _, res_finame = _eval(programa_fomento="BNDES FINAME", pct_capital_giro_associado=0.55)
    assert res_finame["checkup_basa"]["travas_por_codigo"]["capital_giro_financiamento"]["veredito"] == "Acima Limite FINAME"

    # 2. Trava #4 Capital Social / Endividamento (>= 30% OK vs < 30% Insuficiente)
    _, res_cs_ok = _eval(capital_social_integralizado_rs=100_000.0)  # 100k / 224.9k = 44.46% >= 30%
    assert res_cs_ok["checkup_basa"]["travas_por_codigo"]["capital_social_endividamento"]["veredito"] == "OK"

    inp_cs_low, res_cs_low = _eval(capital_social_integralizado_rs=40_000.0)  # 40k / 224.9k = 17.79% < 30%
    assert res_cs_low["checkup_basa"]["travas_por_codigo"]["capital_social_endividamento"]["veredito"] == "Insuficiente"
    rev_cs = build_credit_review(res_cs_low, inp_cs_low)
    assert any("Capital Social / Endividamento" in v["item"] for v in rev_cs["verificacoes_prioritarias"])

    # 3. Trava #5 Relação Rédito / Receita (< 10% -> Insatisfatório)
    inp_base, res_base = _eval()
    mut_red = copy.deepcopy(res_base)
    mut_red["dre_detalhada"]["lucro_liquido_rs"] = [50_000.0] * 6
    mut_red["dre_detalhada"]["irpj_rs"] = [10_000.0] * 6
    mut_red["dre_detalhada"]["csll_rs"] = [5_000.0] * 6
    ck_red = build_checkup_basa(mut_red, inp_base)
    assert ck_red["travas_por_codigo"]["redito_receita"]["veredito"] == "Insatisfatório"

    # 4. Trava #6 TIR dentro [15%, 35%] -> OK; < 15% -> ALERTA; > 35% -> ALERTA
    for tir_val, esperado in [(24.5, "OK"), (11.0, "ALERTA"), (40.25, "ALERTA")]:
        m = copy.deepcopy(res_base)
        m["indicadores_viabilidade"]["tir_interna_6_anos_pct"] = tir_val
        assert build_checkup_basa(m, inp_base)["travas_por_codigo"]["tir"]["veredito"] == esperado

    # 5. Trava #7 Ponto de Nivelamento [5%, 40%] -> OK; fora -> ALERTA
    for peo_ratio, esperado in [(0.20, "OK"), (0.03, "ALERTA"), (0.55, "ALERTA")]:
        m = copy.deepcopy(res_base)
        rob_last = m["projecao_anual"]["rob_rs"][-1]
        m["projecao_anual"]["peo_rs"][-1] = rob_last * peo_ratio
        assert build_checkup_basa(m, inp_base)["travas_por_codigo"]["ponto_nivelamento"]["veredito"] == esperado

    # 6. Travas #8 e #9 Receita / LAIR histórico
    rob1 = res_base["dre_detalhada"]["receita_bruta_rs"][0]
    lair1 = (
        res_base["dre_detalhada"]["lucro_liquido_rs"][0]
        + res_base["dre_detalhada"]["irpj_rs"][0]
        + res_base["dre_detalhada"]["csll_rs"][0]
    )
    _, res_hist_ok = _eval(
        faturamento_ultimos_12m_rs=rob1 / 1.10,
        lair_dre_ultimo_exercicio_rs=lair1 / 1.00,
    )
    assert res_hist_ok["checkup_basa"]["travas_por_codigo"]["receita_atual_media_12m"]["veredito"] == "OK"
    assert res_hist_ok["checkup_basa"]["travas_por_codigo"]["redito_atual_lair_dre"]["veredito"] == "OK"

    _, res_hist_div = _eval(
        faturamento_ultimos_12m_rs=rob1 / 1.80,  # 1,80 > 1,2 -> Verificar
        lair_dre_ultimo_exercicio_rs=lair1 / 0.50,  # 0,50 < 0,8 -> Verificar
    )
    assert res_hist_div["checkup_basa"]["travas_por_codigo"]["receita_atual_media_12m"]["veredito"] == "Verificar"
    assert res_hist_div["checkup_basa"]["travas_por_codigo"]["redito_atual_lair_dre"]["veredito"] == "Verificar"

    # 7. Travas #10 e #11 Garantias Inicial (exclui obras) vs Final (inclui obras)
    # Duty Charque: terreno+maq+mov = 104,7k / 224,9k = 46,55% (<130 -> Ver Normativo); Final = 106,23% (<130 -> Insuficiente)
    assert res_base["checkup_basa"]["travas_por_codigo"]["garantia_inicial_financiamento"]["veredito"] == "Ver Normativo"
    assert res_base["checkup_basa"]["travas_por_codigo"]["garantia_final_financiamento"]["veredito"] == "Insuficiente"

    # Com terreno robusto que já cobre > 130% do financiamento na contratação: ambas OK
    _, res_gar_ok = _eval(terreno_realizado_rs=350_000.0)
    assert res_gar_ok["checkup_basa"]["travas_por_codigo"]["garantia_inicial_financiamento"]["veredito"] == "OK"
    assert res_gar_ok["checkup_basa"]["travas_por_codigo"]["garantia_final_financiamento"]["veredito"] == "OK"


def test_fix_bug_textual_12_anos_em_credit_review_e_markdown():
    """DIV-05: elimina 'horizonte de 12 anos' e 'VPL líquido (12 anos)' de credit_review.py."""
    inp, res = _eval()
    mut = copy.deepcopy(res)
    mut["indicadores_viabilidade"]["vpl_liquido_12aa_rs"] = -50_000.0
    review = build_credit_review(mut, inp)

    vpl_items = [v for v in review["verificacoes_prioritarias"] if "VPL negativo" in v["item"]]
    assert vpl_items
    assert "horizonte do projeto (6 anos)" in vpl_items[0]["por_que_importa"]
    assert "12 anos" not in vpl_items[0]["por_que_importa"]

    md = render_parecer_markdown(review, inp)
    assert "VPL líquido (6 anos)" in md
    assert "12 anos" not in md
    assert "## Check_up BASA (12 Travas Oficiais)" in md


def test_checkup_basa_em_api_documentos_html_pdf_e_xlsx():
    """Verifica propagação fim a fim em /projects/evaluate, /projects/credit-review,
    Projeto Definitivo (HTML/PDF preservando seção 26) e aba Check_up BASA no XLSX."""
    client = TestClient(app)
    r_eval = client.post("/projects/evaluate", json={"inputs": {"cnpj_ou_cpf": CNPJ_TESTE}})
    assert r_eval.status_code == 200
    body_eval = r_eval.json()
    assert "checkup_basa" in body_eval
    assert body_eval["checkup_basa"]["total_travas"] == 12
    assert "comprometimento_disponibilidade_bruta_pct" in body_eval["solvencia_bancaria"]

    r_rev = client.post("/projects/credit-review", json={"inputs": {"cnpj_ou_cpf": CNPJ_TESTE}})
    assert r_rev.status_code == 200
    body_rev = r_rev.json()
    assert body_rev["parecer"] == PARECER_RESSALVAS  # AUD-MET-04: garantias Check_up NAO_CONFORME
    assert body_rev["checkup_basa"]["total_travas"] == 12

    # HTML Projeto Definitivo: seção 26 preservada + seção Check_up BASA renderizada
    inp, res = _eval()
    html_def = documents.render_projeto_definitivo(res, inp)
    assert '<h2><span class="sec-num">26.</span> Auditoria do Grafo</h2>' in html_def
    assert "Check_up BASA" in html_def
    assert "Comprometimento Máximo da Disponibilidade Bruta" in html_def

    # PDF Projeto Definitivo contém o bloco Check_up BASA
    pdf_bytes = documents.render_pdf(res, inp, definitivo=True)
    assert pdf_bytes[:5] == b"%PDF-"
    lines_pdf = documents._pdf_lines(res, inp, definitivo=True)
    assert any("CHECK_UP BASA (12 TRAVAS OFICIAIS)" in ln for ln in lines_pdf)

    # XLSX: aba Check_up BASA com 12 travas e veredito Insatisfatório para DSCR 1,35x
    mut_135 = copy.deepcopy(res)
    mut_135["solvencia_bancaria"]["icsd_cfads_ano_a_ano"] = [2.0, 1.35, 1.6, 1.8, 2.0, 2.1]
    mut_135["solvencia_bancaria"]["politica"]["dscr_minimo_observado"] = 1.35
    mut_135["checkup_basa"] = build_checkup_basa(mut_135, inp)

    buf = generate_viability_xlsx(mut_135, inp)
    wb = openpyxl.load_workbook(io.BytesIO(buf.getvalue()))
    assert "Check_up BASA" in wb.sheetnames
    ws_ck = wb["Check_up BASA"]
    rows_ck = [
        [ws_ck.cell(r, c).value for c in range(1, 7)]
        for r in range(5, 17)
    ]
    assert len(rows_ck) == 12
    assert rows_ck[11][0] == "12"
    assert rows_ck[11][4] == "Insatisfatório"

    ws_solv = wb["6. Solvência Bancária (ICSD)"]
    solv_texts = [
        str(ws_solv.cell(r, c).value or "")
        for r in range(1, ws_solv.max_row + 1)
        for c in range(1, 6)
    ]
    assert any("Comprometimento BASA" in t for t in solv_texts)
    assert any("Insatisfatório" in t for t in solv_texts)
