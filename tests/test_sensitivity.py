"""Testes da Análise de Sensibilidade & Diagrama de Tornado (Milestone M13)."""

from fastapi.testclient import TestClient
from src.api import app
from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs


def test_sensitivity_engine_default_tornado_ranking():
    inputs = MinimumViableProjectInputs()
    dag = FinancialViabilityDAG(inputs)
    res = dag.sensitivity_analysis()

    assert "base" in res
    assert res["base"]["vpl_rs"] > 0
    assert "tornado_ranking" in res
    ranking = res["tornado_ranking"]
    assert len(ranking) >= 4

    # Verifica ordenação decrescente por amplitude
    amplitudes = [item["amplitude_vpl_rs"] for item in ranking]
    assert amplitudes == sorted(amplitudes, reverse=True)

    # Preço de venda geralmente é a variável de maior elasticidade
    first_item = ranking[0]
    assert "preco_venda" in first_item["parametro"] or "preco_materia_prima" in first_item["parametro"]
    assert first_item["elasticidade"] != 0


def test_sensitivity_price_increase_raises_vpl():
    inputs = MinimumViableProjectInputs()
    dag = FinancialViabilityDAG(inputs)
    res = dag.sensitivity_analysis(variations=[-0.10, 0.10], parameters=["preco_venda_principal_kg"])
    ranking = res["tornado_ranking"]
    assert len(ranking) == 1
    curva = ranking[0]["curva"]
    assert len(curva) == 2
    vpl_minus10 = curva[0]["vpl_rs"]
    vpl_plus10 = curva[1]["vpl_rs"]
    assert vpl_plus10 > vpl_minus10


def test_sensitivity_endpoint():
    client = TestClient(app)
    resp = client.post("/projects/sensitivity", json={"inputs": {}})
    assert resp.status_code == 200
    data = resp.json()
    assert "base" in data
    assert "tornado_ranking" in data
    assert len(data["tornado_ranking"]) > 0
