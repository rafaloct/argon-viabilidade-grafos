"""Testes da Simulação Estocástica de Risco de Crédito via Monte Carlo (Milestone M15)."""

from fastapi.testclient import TestClient
from src.api import app
from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs


def test_monte_carlo_engine_deterministic_seed():
    inputs = MinimumViableProjectInputs()
    dag = FinancialViabilityDAG(inputs)
    res1 = dag.monte_carlo_simulation(iterations=50, seed=123)
    res2 = dag.monte_carlo_simulation(iterations=50, seed=123)

    assert res1["iteracoes"] == 50
    assert res1["media_vpl_rs"] == res2["media_vpl_rs"]
    assert res1["desvio_padrao_rs"] == res2["desvio_padrao_rs"]
    assert res1["probabilidade_vpl_positivo_pct"] == res2["probabilidade_vpl_positivo_pct"]
    assert res1["value_at_risk_95_rs"] == res2["value_at_risk_95_rs"]

    # Percentis devem ser monotonicamente crescentes
    pcts = res1["percentis"]
    assert pcts["p5"] <= pcts["p10"] <= pcts["p25"] <= pcts["p50_mediana"] <= pcts["p75"] <= pcts["p90"] <= pcts["p95"]

    # Histograma deve conter 10 faixas
    hist = res1["histograma"]
    assert len(hist) == 10
    total_freq = sum(b["frequencia"] for b in hist)
    assert total_freq == 50


def test_monte_carlo_endpoint():
    client = TestClient(app)
    resp = client.post("/projects/monte-carlo", json={"inputs": {}, "iterations": 30, "seed": 42})
    assert resp.status_code == 200
    data = resp.json()
    assert data["iteracoes"] == 30
    assert "probabilidade_vpl_positivo_pct" in data
    assert "percentis" in data
    assert "histograma" in data
