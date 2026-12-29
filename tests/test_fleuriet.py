"""Testes da dinâmica de Fleuriet mensal (FILA-FLEUR-01).

Aceite da fila:
- série mensal NCG = ACC − PCC e ST = CDG − NCG presente nos outputs
  (motor, memorial e export .xlsx);
- alerta de efeito tesoura dispara em cenário sintético
  (ST < 0 com ΔNCG > ΔCDG);
- ΔNCG reconcilia com a série var_cap_giro que alimenta o CFADS;
- Golden Master intacto (baseline não dispara o alerta e mantém
  VPL R$ 354.310,08 / TIR 40,25%).
"""

import openpyxl
import pytest

from src import documents, fleuriet
from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs
from src.export_xlsx import generate_viability_xlsx

GOLDEN = {"vpl": 354310.08, "tir": 40.25}


def _evaluate(**kwargs):
    return FinancialViabilityDAG(MinimumViableProjectInputs(**kwargs)).evaluate()


def _tesoura_kwargs():
    """Cenário sintético de efeito tesoura: margem quase nula (resultado
    retido ≈ 0) + giro cíclico pesado e crescente — a NCG cresce acima da
    cobertura permanente e o CDG só decai pela amortização da dívida."""
    return dict(
        preco_venda_principal_kg=1.10,
        preco_venda_subproduto_kg=0.02,
        prazo_medio_vendas_dias=90.0,
        pct_vendas_a_prazo=0.95,
        prazo_estoque_mp_dias=45.0,
        prazo_estoque_ms_dias=45.0,
        prazo_estoque_pa_dias=45.0,
        prazo_caixa_minimo_dias=20.0,
        prazo_fornecedores_dias=7.0,
        pct_rob_desconto_duplicatas=0.05,
    )


# -----------------------------------------------------------------------------
# Identidades da série mensal — NCG = ACC − PCC e ST = CDG − NCG, mês a mês
# -----------------------------------------------------------------------------

def test_serie_mensal_presente_72_meses_e_identidades():
    res = _evaluate()
    fl = res["fleuriet_mensal"]
    serie = fl["serie_mensal"]
    assert fl["meses"] == 72
    assert len(serie) == 72
    for i, x in enumerate(serie, start=1):
        assert x["mes"] == i
        assert x["ano"] == (i - 1) // 12 + 1
        assert x["ncg_rs"] == pytest.approx(x["acc_rs"] - x["pcc_rs"], abs=0.05)
        assert x["saldo_tesouraria_rs"] == pytest.approx(
            x["cdg_rs"] - x["ncg_rs"], abs=0.05
        )


def test_cdg_inicial_identidade_usos_fontes():
    """Pela invariante Usos == Fontes, CDG₀ = NCG₁ − desconto_duplicatas₁."""
    res = _evaluate()
    fl = res["fleuriet_mensal"]
    cg = res["capital_giro_detalhado"]
    ncg_ano1 = fl["serie_mensal"][0]["ncg_rs"]
    esperado = ncg_ano1 - cg["desconto_duplicatas_rs"][0]
    assert fl["cdg_inicial_rs"] == pytest.approx(esperado, abs=0.05)


def test_ncg_constante_no_ano_e_resumo_anual_reconcilia():
    res = _evaluate()
    fl = res["fleuriet_mensal"]
    cg = res["capital_giro_detalhado"]
    ncg_anual = [
        res["projecao_anual"]["necessidade_giro_rs"][t]
        - cg["credito_fornecedores_rs"][t]
        - cg["impostos_a_recolher_rs"][t]
        for t in range(6)
    ]
    for r, esperado in zip(fl["resumo_anual"], ncg_anual):
        assert r["ncg_fim_ano_rs"] == pytest.approx(esperado, abs=0.05)
        bloco = fl["serie_mensal"][(r["ano"] - 1) * 12: r["ano"] * 12]
        # NCG constante dentro do ano (saldos médios anuais — convenção doc.)
        assert len({x["ncg_rs"] for x in bloco}) == 1
        assert bloco[-1]["ncg_rs"] == r["ncg_fim_ano_rs"]
        assert bloco[-1]["cdg_rs"] == r["cdg_fim_ano_rs"]
        assert bloco[-1]["saldo_tesouraria_rs"] == r["saldo_tesouraria_fim_ano_rs"]


def test_delta_ncg_anual_reconcilia_com_serie():
    res = _evaluate()
    fl = res["fleuriet_mensal"]
    deltas = fl["delta_ncg_anual_rs"]
    assert deltas[0] == pytest.approx(fl["resumo_anual"][0]["ncg_fim_ano_rs"], abs=0.05)
    for y in range(1, 6):
        assert deltas[y] == pytest.approx(
            fl["resumo_anual"][y]["ncg_fim_ano_rs"]
            - fl["resumo_anual"][y - 1]["ncg_fim_ano_rs"],
            abs=0.05,
        )


def test_delta_ncg_alimenta_cfads_via_var_cap_giro():
    """ΔNCG → CFADS: a reconciliação expõe var_cap_giro, a série que o
    fluxo de caixa deduz de cfads (ebitda − ir_pago − max(0, ΔNCG efetiva))."""
    res = _evaluate()
    fl = res["fleuriet_mensal"]
    var_giro = fl["reconciliacao_cfads"]["var_cap_giro_anual_rs"]
    assert len(var_giro) == 6
    # var_cap_giro = ΔNCG − Δ(desconto de duplicatas) − recurso de giro FCO
    cg = res["capital_giro_detalhado"]
    ncg = [x["ncg_fim_ano_rs"] for x in res["fleuriet_mensal"]["resumo_anual"]]
    dup = cg["desconto_duplicatas_rs"]
    fco = cg["fco_capital_giro_associado_rs"]
    for t in range(6):
        esperado = ncg[t] - dup[t] - fco[t]
        if t > 0:
            esperado -= (ncg[t - 1] - dup[t - 1])
        assert var_giro[t] == pytest.approx(esperado, abs=0.10)
    # CFADS efetivamente deduz max(0, var_cap_giro) do EBITDA − IR pago.
    dre = res["dre_detalhada"]
    fc = res["fluxo_caixa_detalhado"]
    solv = res["solvencia_bancaria"]
    for t in range(6):
        esperado_cfads = (
            dre["ebitda_lajida_rs"][t] - fc["ir_pago_rs"][t] - max(0.0, var_giro[t])
        )
        assert solv["cfads_rs"][t] == pytest.approx(esperado_cfads, abs=0.10)


def test_cdg_evolui_por_resultado_retido_menos_amortizacao():
    res = _evaluate()
    fl = res["fleuriet_mensal"]
    dre = res["dre_detalhada"]
    amort = [d["amortizacao_rs"] for d in res["cronograma_mensal_divida"]]
    cdg_prev = fl["cdg_inicial_rs"]
    for x in fl["serie_mensal"]:
        y = x["ano"] - 1
        retido_mes = (dre["lucro_liquido_rs"][y] + dre["depreciacao_fiscal_rs"][y]) / 12.0
        esperado = cdg_prev + retido_mes - (amort[x["mes"] - 1] if x["mes"] <= len(amort) else 0.0)
        assert x["cdg_rs"] == pytest.approx(esperado, abs=0.10)
        cdg_prev = x["cdg_rs"]


# -----------------------------------------------------------------------------
# Efeito tesoura — baseline não dispara; cenário sintético dispara
# -----------------------------------------------------------------------------

def test_baseline_sem_efeito_tesoura_e_golden_master_intacto():
    res = _evaluate()
    fl = res["fleuriet_mensal"]
    assert fl["efeito_tesoura"]["detectado"] is False
    assert fl["efeito_tesoura"]["meses"] == []
    assert fl["alertas"] == []
    assert all(not x["efeito_tesoura"] for x in fl["serie_mensal"])
    # O canal canônico de alertas não carrega o aviso de Fleuriet no baseline.
    assert res["indicadores_viabilidade"]["alertas_viabilidade"] == []
    # Golden Master certificado intacto (bloco é estritamente aditivo).
    ind = res["indicadores_viabilidade"]
    assert ind["vpl_liquido_12aa_rs"] == pytest.approx(GOLDEN["vpl"], abs=0.05)
    assert ind["tir_interna_6_anos_pct"] == pytest.approx(GOLDEN["tir"], abs=0.05)
    # Invariante de auditoria do grafo expõe a camada como consultiva.
    assert res["auditoria_grafo"]["fleuriet_mensal_ativo"] is True
    assert res["auditoria_grafo"]["fleuriet_efeito_tesoura_detectado"] is False


def test_cenario_sintetico_efeito_tesoura_dispara_alerta():
    res = _evaluate(**_tesoura_kwargs())
    fl = res["fleuriet_mensal"]
    et = fl["efeito_tesoura"]
    assert et["detectado"] is True
    assert et["meses"], "cenário sintético deve listar meses de tesoura"
    flagged = set(et["meses"])
    for x in fl["serie_mensal"]:
        esperado = x["mes"] > 1 and x["saldo_tesouraria_rs"] < 0.0 and (
            x["delta_ncg_rs"] > x["delta_cdg_rs"]
        )
        assert x["efeito_tesoura"] == esperado
        assert (x["mes"] in flagged) == x["efeito_tesoura"]
    # O mês 1 nunca participa da detecção (formação do giro financiada).
    assert 1 not in flagged
    # Alerta no bloco e no canal canônico consumido por UI/Carta/XLSX.
    assert any("Efeito tesoura" in a for a in fl["alertas"])
    assert any(
        "Efeito tesoura" in a
        for a in res["indicadores_viabilidade"]["alertas_viabilidade"]
    )
    assert res["auditoria_grafo"]["fleuriet_efeito_tesoura_detectado"] is True
    assert all(r["efeito_tesoura_no_ano"] for r in fl["resumo_anual"][:1])


def test_efeito_tesoura_unitario_serie_minima():
    """Cenário mínimo a nível de módulo: NCG crescente, CDG em queda."""
    bloco = fleuriet.build_fleuriet_mensal(
        acc_anual=[100.0, 200.0],
        pcc_anual=[10.0, 10.0],
        cdg_inicial=95.0,
        resultado_retido_anual=[0.0, 0.0],
        amortizacao_mensal=[0.0] * 24,
        var_cap_giro_anual=[90.0, 100.0],
    )
    assert bloco["efeito_tesoura"]["detectado"] is True
    assert bloco["efeito_tesoura"]["meses"] == [13]
    x13 = bloco["serie_mensal"][12]
    assert x13["ncg_rs"] == pytest.approx(190.0)
    assert x13["saldo_tesouraria_rs"] < 0.0
    assert x13["delta_ncg_rs"] == pytest.approx(100.0)
    assert x13["delta_cdg_rs"] == pytest.approx(0.0)
    assert bloco["alertas"]


# -----------------------------------------------------------------------------
# Exposição nos outputs — memorial (documents.py) e export .xlsx
# -----------------------------------------------------------------------------

def test_memorial_definitivo_renderiza_fleuriet():
    inp = MinimumViableProjectInputs()
    res = _evaluate()
    html = documents.render_projeto_definitivo(res, inp)
    assert "Fleuriet" in html
    assert "Saldo de Tesouraria" in html
    assert "NCG fim de ano" in html
    assert "CDG fim de ano" in html
    # Série mensal completa presente (72 linhas na tabela mensal).
    assert ">72</td>" in html


def test_memorial_definitivo_alerta_tesoura():
    inp = MinimumViableProjectInputs(**_tesoura_kwargs())
    res = _evaluate(**_tesoura_kwargs())
    html = documents.render_projeto_definitivo(res, inp)
    assert "Efeito tesoura detectado" in html


def test_export_xlsx_aba_fleuriet_mensal():
    inp = MinimumViableProjectInputs()
    res = _evaluate()
    buffer = generate_viability_xlsx(res, inp)
    wb = openpyxl.load_workbook(buffer)
    assert "Fleuriet Mensal" in wb.sheetnames
    ws = wb["Fleuriet Mensal"]
    assert "FLEURIET" in ws["A1"].value
    # Série mensal: 72 linhas de dados (mês 1..72 na coluna A).
    meses = {
        row[0].value for row in ws.iter_rows()
        if isinstance(row[0].value, (int, float)) and 1 <= row[0].value <= 72
    }
    assert len(meses) == 72
    # Resumo anual: a linha "Ano 6" aparece uma vez (fim da série).
    assert "não detectado" in {
        str(c.value) for row in ws.iter_rows() for c in row
        if isinstance(c.value, str) and "detectado" in c.value
    }
