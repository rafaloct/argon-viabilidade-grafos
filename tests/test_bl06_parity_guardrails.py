"""Regressão BL-06: guardrails n_years > 6 (amortização limitada ao saldo) e payback indefinido."""
import pytest

from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs


@pytest.mark.parametrize("n_anos", [7, 8, 10])
def test_bl06_amortizacao_limitada_ao_saldo_devedor_em_horizontes_longos(n_anos):
    curva = [0.5, 0.6, 0.7, 0.8, 0.9] + [0.9] * (n_anos - 5)
    inp = MinimumViableProjectInputs(curva_ocupacao_capacidade=curva)
    res = FinancialViabilityDAG(inp).evaluate(include_stress=False)

    crono = res["cronograma_divida"]
    assert len(crono) == n_anos
    fin_total = res["resumo_investimento"]["financiamento_fomento_rs"]

    # Soma total amortizada nunca ultrapassa o principal financiado
    soma_amort = sum(a["amortizacao_principal_rs"] for a in crono)
    assert soma_amort == pytest.approx(fin_total, abs=0.05)

    # Anos 7..N devem ter amortização e juros zerados após quitação no ano 6
    for ano in crono[6:]:
        assert ano["amortizacao_principal_rs"] == 0.0
        assert ano["juros_fno_rs"] == 0.0
        assert ano["saldo_devedor_final_rs"] == 0.0


def test_bl06_golden_master_6_anos_inalterado():
    inp = MinimumViableProjectInputs()
    res = FinancialViabilityDAG(inp).evaluate(include_stress=False)
    assert res["indicadores_viabilidade"]["vpl_liquido_12aa_rs"] == pytest.approx(354310.08, abs=0.01)
    assert res["indicadores_viabilidade"]["tir_interna_6_anos_pct"] == pytest.approx(40.25, abs=0.01)
    assert res["cronograma_divida"][-1]["saldo_devedor_final_rs"] == 0.0


def test_bl06_payback_indefinido_quando_investimento_nao_recupera():
    inp = MinimumViableProjectInputs(preco_venda_principal_kg=0.50)
    res = FinancialViabilityDAG(inp).evaluate(include_stress=False)
    ind = res["indicadores_viabilidade"]
    assert ind["payback_descontado_anos"] is None
    assert ind["payback_descontado_meses"] is None
    assert ind["payback_status"] == "nao_recupera"
