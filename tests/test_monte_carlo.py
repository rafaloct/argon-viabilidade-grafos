"""Simulação de Risco de Crédito — Quasi-Monte Carlo (FILA-QMC-01).

O amostrador pseudo-aleatório (``random.Random``, M15) foi substituído por
``scipy.stats.qmc.Sobol(scramble=True)`` com ``N = 2**m`` + bloco antitético:
o total de avaliações solicitado é coagido à potência de 2 superior e o
bloco ``metodo`` reporta o amostrador efetivo.
"""

from fastapi.testclient import TestClient
from src.api import app
from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs
from src.qmc import eh_potencia_2


def test_monte_carlo_qmc_n_potencia_de_2_e_deterministico():
    inputs = MinimumViableProjectInputs()
    dag = FinancialViabilityDAG(inputs)
    res1 = dag.monte_carlo_simulation(iterations=50, seed=123)
    res2 = dag.monte_carlo_simulation(iterations=50, seed=123)

    # N solicitado 50 → 64 efetivos (potência de 2 ≥ solicitado)
    assert res1["iteracoes"] == 64
    assert res1["iteracoes_solicitadas"] == 50
    assert res1["iteracoes_planejadas"] == 64
    assert eh_potencia_2(res1["iteracoes"])

    metodo = res1["metodo"]
    assert metodo["amostrador"] == "sobol_scramble_scipy"
    assert metodo["antiteticas"] is True
    assert eh_potencia_2(metodo["n_base_pow2"])
    assert metodo["n_total"] == 64

    # Reprodutibilidade do scramble por seed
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
    assert total_freq == res1["iteracoes"]


def test_monte_carlo_qmc_solicitacao_ja_potencia_de_2():
    dag = FinancialViabilityDAG(MinimumViableProjectInputs())
    res = dag.monte_carlo_simulation(iterations=2048, seed=7)
    assert res["iteracoes"] == 2048
    assert res["metodo"]["n_base_pow2"] == 1024  # metade Sobol + metade antitética


def test_monte_carlo_endpoint():
    client = TestClient(app)
    resp = client.post("/projects/monte-carlo", json={"inputs": {}, "iterations": 30, "seed": 42})
    assert resp.status_code == 200
    data = resp.json()
    # 30 solicitado → 32 efetivos (2^5)
    assert data["iteracoes"] == 32
    assert data["iteracoes_solicitadas"] == 30
    assert eh_potencia_2(data["iteracoes"])
    assert "probabilidade_vpl_positivo_pct" in data
    assert "percentis" in data
    assert "histograma" in data
    assert data["metodo"]["antiteticas"] is True


def test_monte_carlo_endpoint_default_2048():
    client = TestClient(app)
    resp = client.post("/projects/monte-carlo", json={"inputs": {}})
    assert resp.status_code == 200
    data = resp.json()
    assert data["iteracoes"] == 2048
    assert data["metodo"]["n_base_pow2"] == 1024
