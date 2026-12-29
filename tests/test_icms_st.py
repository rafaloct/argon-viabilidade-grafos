"""Testes da camada consultiva ICMS-ST (Substituição Tributária, opt-in).

Invariante: aplicar_icms_st=False (default) não altera nenhum valor do
resultado — o bloco "icms_st" nem é emitido e o Golden Master certificado
(VPL R$ 354.310,08 / TIR 40,25% / payback 2,92) permanece intacto.
"""

import pytest

from src.engine import (
    FinancialViabilityDAG,
    MinimumViableProjectInputs,
)

GOLDEN = {"vpl": 354310.08, "tir": 40.25, "payback": 2.92}
ROB_ANO1 = 2_227_000.0  # ROB ano 1 do caso-base (Duty Charque)


def _evaluate(**kwargs):
    return FinancialViabilityDAG(MinimumViableProjectInputs(**kwargs)).evaluate()


def _kpis(res):
    return res["indicadores_viabilidade"]


def test_flag_off_golden_master_unchanged_and_no_block():
    res = _evaluate()
    ind = _kpis(res)
    assert ind["vpl_liquido_12aa_rs"] == GOLDEN["vpl"]
    assert ind["tir_interna_6_anos_pct"] == GOLDEN["tir"]
    assert ind["payback_descontado_anos"] == GOLDEN["payback"]
    # Camada estritamente aditiva: sem a flag, a chave nem existe no contrato.
    assert "icms_st" not in res
    assert res["auditoria_grafo"]["icms_st_consultivo"] is False


def test_flag_on_emits_consultive_block_and_preserves_baseline():
    res = _evaluate(aplicar_icms_st=True, pct_vendas_interestaduais=0.30)
    # O bloco é consultivo: os KPIs do baseline não podem se mover.
    ind = _kpis(res)
    assert ind["vpl_liquido_12aa_rs"] == GOLDEN["vpl"]
    assert ind["tir_interna_6_anos_pct"] == GOLDEN["tir"]
    assert ind["payback_descontado_anos"] == GOLDEN["payback"]

    st = res["icms_st"]
    rob_inter = ROB_ANO1 * 0.30                      # 668.100,00
    base_st = rob_inter * 1.40                       # PVPA: MVA default 40%
    devido = base_st * 0.17                          # alíquota interna destino = aliquota_icms_vendas
    proprio = rob_inter * 0.04                       # alíquota interestadual default 4%
    a_recolher = devido - proprio                    # 132.283,80

    assert st["base_st_rs"][0] == pytest.approx(round(base_st, 2))
    assert st["icms_st_devido_rs"][0] == pytest.approx(round(devido, 2))
    assert st["icms_proprio_interestadual_rs"][0] == pytest.approx(round(proprio, 2))
    assert st["icms_st_a_recolher_rs"][0] == pytest.approx(round(a_recolher, 2))
    assert st["icms_st_a_recolher_rs"][0] == pytest.approx(132283.80)
    # Séries de 6 anos alinhadas com projecao_anual
    assert len(st["base_st_rs"]) == 6
    assert len(st["icms_st_a_recolher_rs"]) == 6
    assert st["mva_utilizada"] == 0.40
    assert st["aplicavel"] is True
    assert "consultivo" in st["observacao"].lower()
    # auditoria_grafo sinaliza a natureza consultiva da camada
    assert res["auditoria_grafo"]["icms_st_consultivo"] is True
    assert "consultiva" in res["auditoria_grafo"]["icms_st_nota"]


def test_flag_on_custom_parameters_hand_computed():
    """Exemplo calculado à mão: MVA 50%, destino 19%, interestadual 12%, 40% da ROB."""
    res = _evaluate(
        aplicar_icms_st=True,
        pct_vendas_interestaduais=0.40,
        mva_ajustada_pct=0.50,
        aliquota_icms_interna_destino=0.19,
        aliquota_icms_interestadual=0.12,
        cnae_principal="10.11-2-01",
    )
    st = res["icms_st"]
    rob_inter = ROB_ANO1 * 0.40                      # 890.800,00
    base_st = rob_inter * 1.50                       # 1.336.200,00
    devido = base_st * 0.19                          # 253.878,00
    proprio = rob_inter * 0.12                       # 106.896,00
    a_recolher = devido - proprio                    # 146.982,00

    assert st["rob_interestadual_rs"][0] == pytest.approx(round(rob_inter, 2))
    assert st["base_st_rs"][0] == pytest.approx(round(base_st, 2))
    assert st["icms_st_devido_rs"][0] == pytest.approx(round(devido, 2))
    assert st["icms_proprio_interestadual_rs"][0] == pytest.approx(round(proprio, 2))
    assert st["icms_st_a_recolher_rs"][0] == pytest.approx(round(a_recolher, 2))
    assert st["mva_utilizada"] == 0.50
    assert st["aliquota_icms_interna_destino_efetiva"] == 0.19
    assert st["aliquota_icms_interestadual"] == 0.12
    assert st["cnae_principal"] == "10.11-2-01"


def test_zero_interstate_sales_not_applicable():
    """pct_vendas_interestaduais=0 → ST só incide em operação interestadual."""
    res = _evaluate(aplicar_icms_st=True, pct_vendas_interestaduais=0.0)
    st = res["icms_st"]
    assert st["aplicavel"] is False
    assert st["base_st_rs"] == [0.0] * 6
    assert st["icms_proprio_interestadual_rs"] == [0.0] * 6
    assert st["icms_st_devido_rs"] == [0.0] * 6
    assert st["icms_st_a_recolher_rs"] == [0.0] * 6
    assert "não se aplica" in st["observacao"].lower()


def test_mva_default_documented_in_observacao():
    """mva_ajustada_pct=None → usa o padrão documental de 40% e o registra."""
    res = _evaluate(aplicar_icms_st=True, pct_vendas_interestaduais=0.25)
    st = res["icms_st"]
    assert st["mva_utilizada"] == 0.40
    assert "40%" in st["observacao"]
    assert "padrão" in st["observacao"].lower()


def test_graph_nodes_added_only_when_flag_on():
    dag_off = FinancialViabilityDAG(MinimumViableProjectInputs())
    dag_off.evaluate()
    nos_off = set(dag_off.nodes)

    dag_on = FinancialViabilityDAG(
        MinimumViableProjectInputs(aplicar_icms_st=True, pct_vendas_interestaduais=0.30)
    )
    res_on = dag_on.evaluate()
    assert {"icms_st_base_st", "icms_st_devido", "icms_st_a_recolher"} <= set(dag_on.nodes)
    assert "icms_st_base_st" not in nos_off

    payload = dag_on.build_graph_payload(res_on)
    node_keys = {n["node_key"] for n in payload["nodes"]}
    assert "pct_vendas_interestaduais" in node_keys
    assert "mva_ajustada_pct" in node_keys
    assert "aliquota_icms_interestadual" in node_keys
    assert "icms_st_a_recolher" in node_keys
