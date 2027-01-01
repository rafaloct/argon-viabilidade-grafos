"""Testes do motor nativo em meses t=0..120 (FILA-MENSAL-01).

Aceite da fila:
- projeção mensal nativa (não só anual): série mês a mês com operações,
  serviço da dívida nativo e fluxo de caixa;
- convenção de contagem parametrizável: "30/360", "ACT/365" e "BUS/252";
- modo de juros na carência: "PAY_INTEREST" (paga juros) vs "CAPITALIZE"
  (capitaliza no saldo);
- saída anual reconcilia com a soma/derivação do mensal dentro da
  tolerância contábil (linhas estruturais exatas a R$ 0,05; timing de
  juros documentado; ponte de VPL com residual de centavos);
- Golden Master intacto (camada consultiva — VPL R$ 354.310,08 /
  TIR 40,25% e modo legado bit a bit).
"""

import pytest
import openpyxl

from src import engine_mensal
from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs
from src.export_xlsx import generate_viability_xlsx

GOLDEN = {"vpl": 354310.08, "tir": 40.25}
LEGADO = {"inv_total": 351712.47, "fin": 224900.92, "vp": 809125.53, "vpl": 457413.06}


def _evaluate(**kwargs):
    return FinancialViabilityDAG(MinimumViableProjectInputs(**kwargs)).evaluate()


# -----------------------------------------------------------------------------
# Convenções de contagem de dias (30/360, ACT/365, BUS/252)
# -----------------------------------------------------------------------------

def test_convencao_30360_fracao_uniforme():
    for mes in range(1, 13):
        assert engine_mensal.fracao_ano_mes("30/360", 2026, mes) == pytest.approx(1.0 / 12.0)
    assert engine_mensal.taxa_juros_mes(0.08, "30/360", 2026, 5) == pytest.approx(
        1.08 ** (1.0 / 12.0) - 1.0
    )


def test_convencao_act365_dias_reais():
    assert engine_mensal.fracao_ano_mes("ACT/365", 2026, 1) == pytest.approx(31.0 / 365.0)
    assert engine_mensal.fracao_ano_mes("ACT/365", 2026, 2) == pytest.approx(28.0 / 365.0)
    # 2028 é bissexto — fevereiro conta 29 dias
    assert engine_mensal.fracao_ano_mes("ACT/365", 2028, 2) == pytest.approx(29.0 / 365.0)
    # a taxa mensal deriva da anual pela fração real de dias
    assert engine_mensal.taxa_juros_mes(0.08, "ACT/365", 2026, 1) == pytest.approx(
        1.08 ** (31.0 / 365.0) - 1.0
    )


def test_convencao_bus252_dias_uteis():
    # Janeiro/2026: 22 dias de semana menos 01/01 (Confraternização Universal)
    assert engine_mensal.dias_uteis_mes(2026, 1) == 21
    assert engine_mensal.fracao_ano_mes("BUS/252", 2026, 1) == pytest.approx(21.0 / 252.0)
    # Abril/2026: 22 dias de semana menos Sexta-feira Santa (03/04, Páscoa 05/04)
    # e Tiradentes (21/04) → 20 dias úteis
    assert engine_mensal.dias_uteis_mes(2026, 4) == 20
    assert engine_mensal.fracao_ano_mes("BUS/252", 2026, 4) == pytest.approx(20.0 / 252.0)


def test_calendario_mes_ancora_ano_e_mes_base():
    assert engine_mensal.calendario_mes(2026, 1, 1) == (2026, 1)
    assert engine_mensal.calendario_mes(2026, 1, 13) == (2027, 1)
    assert engine_mensal.calendario_mes(2026, 11, 3) == (2027, 1)
    assert engine_mensal.calendario_mes(2026, 12, 1) == (2026, 12)


def test_convencao_invalida_rejeitada():
    with pytest.raises(ValueError):
        engine_mensal.fracao_ano_mes("30/365", 2026, 1)
    with pytest.raises(ValueError):
        engine_mensal.taxa_juros_mes(0.08, "BUS/250", 2026, 1)


# -----------------------------------------------------------------------------
# Bloco projecao_mensal no resultado — estrutura e reconciliação (default)
# -----------------------------------------------------------------------------

def test_bloco_projecao_mensal_presente_72_meses():
    res = _evaluate()
    pm = res["projecao_mensal"]
    assert pm["versao"].startswith("motor_mensal")
    assert pm["convencao_contagem"] == "30/360"
    assert pm["modo_juros_carencia"] == "PAY_INTEREST"
    assert pm["meses"] == 72
    assert len(pm["serie_mensal"]) == 72
    for i, x in enumerate(pm["serie_mensal"], start=1):
        assert x["mes"] == i
        assert x["ano"] == (i - 1) // 12 + 1


def test_reconciliado_no_baseline_e_linhas_exatas():
    pm = _evaluate()["projecao_mensal"]
    rec = pm["reconciliacao"]
    assert rec["reconciliado"] is True
    metodos = set()
    for bloco in rec["por_ano"]:
        for linha in bloco["linhas"]:
            metodos.add(linha["metodo"])
            if linha["metodo"] == "soma_exata":
                assert abs(linha["diff_rs"]) <= rec["tolerancia_abs_rs"]
                assert linha["status"] == "ok"
    assert "soma_exata" in metodos
    assert "timing_saldo_intraanual" in metodos


def test_reconciliacao_juros_timing_documentada():
    pm = _evaluate()["projecao_mensal"]
    j = pm["reconciliacao"]["linhas_globais"]["juros_financiamento"]
    # o mensal é estritamente mais fino: incide sobre o saldo intra-anual
    # decrescente; o anual (convenção certificada) cobra i a.a. sobre o saldo
    # de abertura do ano — diferença esperada e documentada, nunca inversa.
    assert j["mensal_total_rs"] < j["anual_total_rs"]
    assert j["metodo"] == "timing_saldo_intraanual"
    assert j["status"] == "divergencia_timing_documentada"


def test_reconciliacao_amortizacao_e_operacional_exatos():
    res = _evaluate()
    pm = res["projecao_mensal"]
    fin = res["resumo_investimento"]["financiamento_fomento_rs"]
    # todo o principal é amortizado até o fim do cronograma (m≤72)
    total_amort = sum(x["amortizacao_rs"] for x in pm["serie_mensal"])
    assert total_amort == pytest.approx(fin, abs=1.0)
    # soma mensal de ROB por ano == série anual do motor
    rob_anual = res["projecao_anual"]["rob_rs"]
    for y, rob_y in enumerate(rob_anual):
        soma = sum(x["rob_rs"] for x in pm["serie_mensal"][y * 12:(y + 1) * 12])
        assert soma == pytest.approx(rob_y, abs=0.05)


def test_reconciliacao_vpl_ponte_residual_centavos():
    res = _evaluate()
    v = res["projecao_mensal"]["reconciliacao"]["vpl"]
    # ponte auditável: anual + efeito timing de juros + efeito mid-year
    # reconstrói o VPL mensal com resíduo de centavos
    assert abs(v["residual_ponte_rs"]) <= 0.05
    # a convenção de desconto "ano-fim" agrega os fluxos mensais no fim do
    # ano — diferença residual só do timing de juros (< 5% relativo)
    diff_rel = abs(v["convencao_ano_fim_rs"] - v["anual_rs"]) / abs(v["anual_rs"])
    assert diff_rel < 0.05


def test_reconciliacao_saldo_caixa_identidade_timing():
    pm = _evaluate()["projecao_mensal"]
    # dif do saldo de caixa por ano = dif de juros (única fonte de divergência
    # no baseline 30/360 + PAY_INTEREST) — identidade estrutural da ponte.
    for bloco in pm["reconciliacao"]["por_ano"]:
        linhas = {l["nome"]: l for l in bloco["linhas"]}
        diff_caixa = linhas["saldo_caixa"]["diff_rs"]
        diff_juros = linhas["juros_financiamento"]["diff_rs"]
        assert diff_caixa == pytest.approx(-diff_juros, abs=0.05)
        assert linhas["saldo_caixa"]["status"] == "ok"


def test_kpis_mensais_vpl_tir_payback():
    res = _evaluate()
    k = res["projecao_mensal"]["kpis_mensais"]
    assert k["vpl_mensal_rs"] > 0.0
    assert k["tir_mensal_pct"] > 0.0
    assert k["tir_anualizada_pct"] > 0.0
    # a TIR anualizada do mensal difere da anual pelo efeito combinado do
    # timing de juros + desconto intra-anual — divergência documentada
    tir_anual = res["indicadores_viabilidade"]["tir_interna_6_anos_pct"]
    assert abs(k["tir_anualizada_pct"] - tir_anual) < 20.0
    assert k["payback_meses"] is not None


def test_horizonte_estendido_120_meses():
    pm = _evaluate(projecao_mensal_meses=120)["projecao_mensal"]
    assert pm["meses"] == 120
    assert len(pm["serie_mensal"]) == 120
    # a dívida está liquidada antes de m120 — fase final sem saldo
    assert pm["serie_mensal"][-1]["saldo_devedor_rs"] == pytest.approx(0.0, abs=0.05)


def test_desembolsos_e_capex_no_fluxo_mensal():
    res = _evaluate()
    pm = res["projecao_mensal"]
    # cronograma da dívida nativo espelha os 3 desembolsos da implantação
    desemb = {x["mes"]: x["desembolso_rs"] for x in pm["cronograma_divida"]}
    assert desemb[1] > 0.0 and desemb[3] > 0.0 and desemb[4] > 0.0
    assert sum(desemb.values()) == pytest.approx(
        res["resumo_investimento"]["financiamento_fomento_rs"], abs=0.05
    )


# -----------------------------------------------------------------------------
# Modo de juros na carência: PAY_INTEREST vs CAPITALIZE
# -----------------------------------------------------------------------------

def test_modo_pay_interest_paga_juros_sem_tocar_saldo_na_carencia():
    pm = _evaluate(modo_juros_carencia="PAY_INTEREST")["projecao_mensal"]
    serie = pm["serie_mensal"]
    assert sum(x["juros_pago_rs"] for x in serie[:12]) > 0.0
    fin = 224900.92
    assert serie[11]["saldo_devedor_rs"] == pytest.approx(fin, abs=0.05)


def test_modo_capitalize_acumula_juros_no_saldo():
    res = _evaluate(modo_juros_carencia="CAPITALIZE")
    pm = res["projecao_mensal"]
    serie = pm["serie_mensal"]
    fin = res["resumo_investimento"]["financiamento_fomento_rs"]
    # nenhum juro pago na carência (meses 1-12) — tudo capitalizado no saldo
    assert sum(x["juros_pago_rs"] for x in serie[:12]) == 0.0
    assert pm["divida"]["juros_capitalizados_rs"] > 0.0
    # saldo no fim da carência = principal + juros capitalizados
    assert serie[11]["saldo_devedor_rs"] == pytest.approx(
        fin + pm["divida"]["juros_capitalizados_rs"], abs=0.05
    )
    # o principal amortizado cobre financiamento + juros capitalizados
    total_amort = sum(x["amortizacao_rs"] for x in serie)
    assert total_amort == pytest.approx(
        fin + pm["divida"]["juros_capitalizados_rs"], abs=1.0
    )
    assert serie[-1]["saldo_devedor_rs"] == pytest.approx(0.0, abs=0.05)


def test_capitalize_custa_mais_juros_que_pay_interest():
    base = _evaluate()["projecao_mensal"]
    cap = _evaluate(modo_juros_carencia="CAPITALIZE")["projecao_mensal"]
    # custo total de juros = juros pagos + juros capitalizados (que viram
    # principal e são quitados via amortização): sob CAPITALIZE o juro da
    # carência incide juro sobre juro durante a amortização — estritamente
    # mais caro que pagar a carência mês a mês.
    j_base = sum(x["juros_pago_rs"] for x in base["serie_mensal"])
    j_cap_total = (
        sum(x["juros_pago_rs"] for x in cap["serie_mensal"])
        + cap["divida"]["juros_capitalizados_rs"]
    )
    assert j_cap_total > j_base
    # divergência de cenário documentada na reconciliação
    assert cap["reconciliacao"]["modo_juros_carencia"] == "CAPITALIZE"
    assert any(
        l["metodo"] == "cenario_capitalize"
        for bloco in cap["reconciliacao"]["por_ano"]
        for l in bloco["linhas"]
    )


# -----------------------------------------------------------------------------
# Convenções alternativas mudam o serviço da dívida (parametrização efetiva)
# -----------------------------------------------------------------------------

def test_convencoes_produzem_juros_distintos():
    # Ano fixo: janeiro de 2028 tem 21 dias úteis, e 21/252 é igual a 1/12 por coincidência do calendário.
    s_30 = _evaluate(ano_inicio_operacao=2026)["projecao_mensal"]["serie_mensal"]
    s_act = _evaluate(convencao_contagem="ACT/365", ano_inicio_operacao=2026)["projecao_mensal"]["serie_mensal"]
    s_bus = _evaluate(convencao_contagem="BUS/252", ano_inicio_operacao=2026)["projecao_mensal"]["serie_mensal"]
    # a convenção governa a alocação intra-anual do accrual — o serviço
    # mensal da dívida difere claramente entre convenções (meses ≥ 13).
    j13_30 = s_30[12]["juros_pago_rs"]
    j13_act = s_act[12]["juros_pago_rs"]
    j13_bus = s_bus[12]["juros_pago_rs"]
    assert j13_act != pytest.approx(j13_30, rel=1e-3)
    assert j13_bus != pytest.approx(j13_30, rel=1e-3)
    assert j13_bus != pytest.approx(j13_act, rel=1e-3)
    # nos totais, ACT/365 e 30/360 quase coincidem (ambos anualizam à
    # mesma taxa efetiva — só o timing intra-ano muda); BUS/252 diverge
    # porque 252 dias úteis não fecham o ano civil.
    j_30 = sum(x["juros_pago_rs"] for x in s_30)
    j_bus = sum(x["juros_pago_rs"] for x in s_bus)
    assert j_bus != pytest.approx(j_30, rel=1e-4)


def test_act365_reconciliacao_continua_documentada():
    pm = _evaluate(convencao_contagem="ACT/365")["projecao_mensal"]
    assert pm["convencao_contagem"] == "ACT/365"
    assert pm["reconciliacao"]["reconciliado"] is True


# -----------------------------------------------------------------------------
# Curva de ocupação mensal customizada (sazonalidade intra-ano)
# -----------------------------------------------------------------------------

def test_curva_ocupacao_mensal_sazonal_preserva_totais_do_ano():
    curva_anual = [0.50, 0.60, 0.70, 0.80, 0.90, 0.90]
    curva_mensal = []
    for cap in curva_anual:
        # sazonal: 6 meses a 90% do nível do ano + 6 meses a 110% — média
        # preservada e teto físico ≤ 100% → totais anuais reconciliam
        curva_mensal += [cap * 0.9] * 6 + [cap * 1.1] * 6
    res = _evaluate(curva_ocupacao_mensal=curva_mensal)
    pm = res["projecao_mensal"]
    assert pm["reconciliacao"]["reconciliado"] is True
    rob_anual = res["projecao_anual"]["rob_rs"]
    for y, rob_y in enumerate(rob_anual):
        soma = sum(x["rob_rs"] for x in pm["serie_mensal"][y * 12:(y + 1) * 12])
        assert soma == pytest.approx(rob_y, abs=0.05)
    # shape intra-ano realmente muda (não é uniforme): pico/baixa = 11/9
    rob_meses_y1 = [x["rob_rs"] for x in pm["serie_mensal"][:12]]
    assert max(rob_meses_y1) / min(rob_meses_y1) == pytest.approx(11.0 / 9.0, rel=0.01)


def test_curva_ocupacao_mensal_inconsistente_sinaliza_divergencia():
    # média mensal ≠ curva anual → reconciliação deve apontar divergência
    res = _evaluate(curva_ocupacao_mensal=[0.9] * 72)
    pm = res["projecao_mensal"]
    assert pm["reconciliacao"]["reconciliado"] is False


def test_curva_ocupacao_mensal_tamanho_errado_rejeitado():
    with pytest.raises(ValueError):
        _evaluate(curva_ocupacao_mensal=[0.5] * 10)


# -----------------------------------------------------------------------------
# Validação de domínio dos novos parâmetros (fail-closed)
# -----------------------------------------------------------------------------

def test_validacao_parametros_motor_mensal():
    with pytest.raises(ValueError):
        _evaluate(convencao_contagem="30/365")
    with pytest.raises(ValueError):
        _evaluate(modo_juros_carencia="capitalize")  # case-sensitive canon
    with pytest.raises(ValueError):
        _evaluate(projecao_mensal_meses=121)
    with pytest.raises(ValueError):
        _evaluate(projecao_mensal_meses=-3)
    with pytest.raises(ValueError):
        _evaluate(curva_ocupacao_mensal=[1.5] * 72)


# -----------------------------------------------------------------------------
# Golden Master intacto — camada consultiva não altera a matemática certificada
# -----------------------------------------------------------------------------

def test_golden_master_intacto():
    res = _evaluate()
    assert res["indicadores_viabilidade"]["vpl_liquido_12aa_rs"] == pytest.approx(
        GOLDEN["vpl"], abs=0.05
    )
    assert res["indicadores_viabilidade"]["tir_interna_6_anos_pct"] == pytest.approx(
        GOLDEN["tir"], abs=0.05
    )
    leg = FinancialViabilityDAG(
        MinimumViableProjectInputs(corrigir_bugs_planilha_legada=False)
    ).evaluate()
    assert leg["resumo_investimento"]["inv_total_empreendimento_rs"] == pytest.approx(
        LEGADO["inv_total"], abs=0.05
    )
    assert leg["resumo_investimento"]["financiamento_fomento_rs"] == pytest.approx(
        LEGADO["fin"], abs=0.05
    )
    assert leg["indicadores_viabilidade"]["vp_fluxos_descontados_rs"] == pytest.approx(
        LEGADO["vp"], abs=0.05
    )
    assert leg["indicadores_viabilidade"]["vpl_liquido_12aa_rs"] == pytest.approx(
        LEGADO["vpl"], abs=0.05
    )


def test_projecao_mensal_nao_altera_nos_certificados():
    base = _evaluate()
    cap = _evaluate(modo_juros_carencia="CAPITALIZE", convencao_contagem="BUS/252")
    assert base["indicadores_viabilidade"] == cap["indicadores_viabilidade"]
    assert base["projecao_anual"] == cap["projecao_anual"]
    assert base["fluxo_caixa_detalhado"] == cap["fluxo_caixa_detalhado"]


def test_no_dag_projecao_mensal_registrado():
    dag = FinancialViabilityDAG(MinimumViableProjectInputs())
    dag.evaluate()
    assert "projecao_mensal" in dag.nodes


# -----------------------------------------------------------------------------
# Superfícies: aba no .xlsx e seção no memorial do Projeto Definitivo
# -----------------------------------------------------------------------------

def test_xlsx_aba_projecao_mensal():
    res = _evaluate()
    xlsx = generate_viability_xlsx(res, MinimumViableProjectInputs())
    wb = openpyxl.load_workbook(xlsx)
    assert "Projeção Mensal" in wb.sheetnames
    ws = wb["Projeção Mensal"]
    assert ws.max_row > 80  # cabeçalho + resumo + série de 72 meses


def test_memorial_definitivo_contem_reconciliacao_mensal():
    from src import documents
    res = _evaluate()
    html = documents.render_projeto_definitivo(res, MinimumViableProjectInputs())
    assert "mensal" in html.lower()
    assert "reconcili" in html.lower()
