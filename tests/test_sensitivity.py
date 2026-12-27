"""Sensibilidade global por índices de Sobol + Tornado (FILA-QMC-01).

A varredura OAT (M13) foi substituída pelo design de Saltelli sobre
``scipy.stats.qmc.Sobol(scramble=True)``: o ``tornado_ranking`` passa a ser
ordenado pela amplitude condicional (média do VPL por faixa da grade) e cada
parâmetro carrega os índices ``s1`` (primeira ordem) e ``st`` (ordem total)
com IC 95% por bootstrap — estimadores equivalentes ao SALib.
"""

import pytest
from fastapi.testclient import TestClient
from src.api import app
from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs
from src.qmc import eh_potencia_2, scipy_disponivel

pytestmark = pytest.mark.skipif(
    not scipy_disponivel(), reason="scipy ausente — caminho Sobol indisponível"
)


def test_sensitivity_engine_sobol_ranking_e_indices():
    inputs = MinimumViableProjectInputs()
    dag = FinancialViabilityDAG(inputs)
    res = dag.sensitivity_analysis(sobol_n=64)

    assert "base" in res
    assert res["base"]["vpl_rs"] > 0
    assert "tornado_ranking" in res
    ranking = res["tornado_ranking"]
    assert len(ranking) >= 4

    # Ordenação decrescente por amplitude condicional
    amplitudes = [item["amplitude_vpl_rs"] for item in ranking]
    assert amplitudes == sorted(amplitudes, reverse=True)

    # Preço de venda é a variável de maior efeito no VPL (S1 e ST dominantes)
    first_item = ranking[0]
    assert "preco_venda" in first_item["parametro"] or "preco_materia_prima" in first_item["parametro"]
    sob = first_item["sobol"]
    assert sob["s1_primeira_ordem"] is not None
    assert sob["st_ordem_total"] is not None
    assert sob["s1_primeira_ordem"] > 0.2  # preço explica fatia dominante da variância
    assert sob["st_ordem_total"] >= sob["s1_primeira_ordem"] - 0.05

    # Índices presentes e coerentes em todos os parâmetros
    s1_total = 0.0
    for item in ranking:
        s = item["sobol"]
        assert s["s1_primeira_ordem"] is not None
        assert s["st_ordem_total"] is not None
        assert s["s1_ic95"] is None or s["s1_ic95"][0] <= s["s1_ic95"][1]
        s1_total += s["s1_primeira_ordem"]
    # Soma dos efeitos principais não pode exceder a variância total (com folga numérica)
    assert s1_total <= 1.10

    metodo = res["metodo"]
    assert metodo["amostrador"] == "saltelli_sobol_scramble"
    assert eh_potencia_2(metodo["n_base"])
    assert metodo["avaliacoes_modelo"] == metodo["n_base"] * (metodo["dimensoes"] + 2)  # F11: avalia A, B e A_B(i) = N(d+2)


def test_sensitivity_sobol_n_coagido_a_potencia_de_2():
    dag = FinancialViabilityDAG(MinimumViableProjectInputs())
    res = dag.sensitivity_analysis(sobol_n=50, parameters=["preco_venda_principal_kg"])
    assert res["metodo"]["n_base"] == 64


def test_sensitivity_price_increase_raises_vpl():
    inputs = MinimumViableProjectInputs()
    dag = FinancialViabilityDAG(inputs)
    res = dag.sensitivity_analysis(
        variations=[-0.10, 0.10],
        parameters=["preco_venda_principal_kg"],
        sobol_n=64,
    )
    ranking = res["tornado_ranking"]
    assert len(ranking) == 1
    curva = ranking[0]["curva"]
    assert len(curva) == 2
    vpl_minus10 = curva[0]["vpl_rs"]
    vpl_plus10 = curva[1]["vpl_rs"]
    # Média condicional do VPL na faixa +10% deve superar a da faixa -10%
    assert vpl_plus10 is not None and vpl_minus10 is not None
    assert vpl_plus10 > vpl_minus10
    # Índices de Sobol reportados também para o recorte de 1 parâmetro
    assert ranking[0]["sobol"]["s1_primeira_ordem"] is not None


def test_sensitivity_curva_cobre_grade_padrao():
    dag = FinancialViabilityDAG(MinimumViableProjectInputs())
    res = dag.sensitivity_analysis(sobol_n=32, parameters=["preco_venda_principal_kg"])
    curva = res["tornado_ranking"][0]["curva"]
    assert [c["variacao_pct"] for c in curva] == [-20.0, -10.0, 0.0, 10.0, 20.0]
    assert all(c["vpl_rs"] is not None for c in curva)
    assert curva[-1]["vpl_rs"] > curva[0]["vpl_rs"]


def test_sensitivity_endpoint():
    client = TestClient(app)
    resp = client.post("/projects/sensitivity", json={"inputs": {}, "amostras_sobol": 32})
    assert resp.status_code == 200
    data = resp.json()
    assert "base" in data
    assert "tornado_ranking" in data
    assert len(data["tornado_ranking"]) > 0
    assert data["metodo"]["amostrador"] == "saltelli_sobol_scramble"
    assert data["tornado_ranking"][0]["sobol"]["st_ordem_total"] is not None
