"""Regressão BL-01: elimina dupla contagem da CSLL em csll_em_caixa=True e corrige alerta documental."""
from src import documents
from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs


def _eval(**overrides):
    inp = MinimumViableProjectInputs(**overrides)
    return inp, FinancialViabilityDAG(inp).evaluate()


def test_bl01_csll_em_caixa_sem_dupla_contagem_anual():
    """Diferir CSLL em 1 ano (csll_em_caixa=True) deve estornar CSLL na autogeração
    e lançá-la uma única vez em pagamentos_fc[t] = csll[t-1], elevando o VPL."""
    _, base = _eval(csll_em_caixa=False)
    _, opt = _eval(csll_em_caixa=True)

    # Golden Master (default) preservado
    assert abs(base["indicadores_viabilidade"]["vpl_liquido_12aa_rs"] - 417339.34) < 0.01
    assert abs(base["indicadores_viabilidade"]["tir_interna_6_anos_pct"] - 42.42) < 0.01

    csll_dre = base["dre_detalhada"]["csll_rs"]
    fc_b = base["fluxo_caixa_detalhado"]
    fc_o = opt["fluxo_caixa_detalhado"]

    # Soma nominal: o diferimento de +1 ano desloca csll[5] para fora do horizonte (igual ao IRPJ)
    soma_saldo_b = sum(fc_b["saldo_caixa_liquido_anual_rs"])
    soma_saldo_o = sum(fc_o["saldo_caixa_liquido_anual_rs"])
    assert abs((soma_saldo_o - soma_saldo_b) - csll_dre[-1]) < 0.05

    # Autogeração sobe exatamente pela CSLL estornada ano a ano
    for t in range(6):
        delta_autog = (
            fc_o["geracao_operacional_caixa_rs"][t]
            - fc_b["geracao_operacional_caixa_rs"][t]
        )
        assert abs(delta_autog - csll_dre[t]) < 0.02

    # VPL e TIR aumentam pelo valor do dinheiro no tempo + diferimento do último ano
    assert opt["indicadores_viabilidade"]["vpl_liquido_12aa_rs"] > base["indicadores_viabilidade"]["vpl_liquido_12aa_rs"]
    assert opt["indicadores_viabilidade"]["tir_interna_6_anos_pct"] > base["indicadores_viabilidade"]["tir_interna_6_anos_pct"]


def test_bl01_csll_em_caixa_reconciliacao_mensal():
    """Série mensal deve reconciliar com a série anual quando csll_em_caixa=True (sem dupla subtração)."""
    _, opt = _eval(csll_em_caixa=True)
    reconc = opt["projecao_mensal"]["reconciliacao"]
    assert reconc["reconciliado"] is True, f"Divergências mensais: {reconc.get('divergencias')}"


def test_bl01_alerta_csll_nao_afirma_superestimacao_de_caixa():
    """Com csll_em_caixa=False, o alerta deve explicar a dedução na autogeração sem afirmar caixa superestimado."""
    _, base = _eval(csll_em_caixa=False)
    msg = documents._alerta_csll_zero(base)
    assert msg.startswith("ALERTA CSLL:")
    assert "superestimado" not in msg.lower()
    assert "autogeração de caixa" in msg.lower()

    # Com csll_em_caixa=True, csll_pago > 0 → alerta não é disparado
    _, opt = _eval(csll_em_caixa=True)
    assert documents._alerta_csll_zero(opt) == ""
