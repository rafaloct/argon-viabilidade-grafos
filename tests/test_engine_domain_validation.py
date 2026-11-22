"""FIX-MET-01 — validação fail-closed do domínio de entrada (AUD-MET-01).

O núcleo (``MinimumViableProjectInputs.validate`` chamado no topo de
``FinancialViabilityDAG.evaluate``) rejeita valores fora do domínio econômico
com ``ValueError``; a API mapeia para HTTP 422.
"""

import pytest
from fastapi.testclient import TestClient

from src.api import app
from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs


@pytest.fixture(autouse=True)
def _no_supabase_key(monkeypatch):
    monkeypatch.delenv("SUPABASE_KEY", raising=False)


@pytest.fixture()
def client():
    return TestClient(app)


@pytest.mark.parametrize(
    "campo,valor",
    [
        ("preco_venda_principal_kg", -5.0),
        ("capacidade_instalada_anual_kg", -1000.0),
        ("pct_financiamento_fomento", 5.0),
        ("pct_financiamento_fomento", -0.5),
        ("preco_venda_principal_kg", 1e300),
        ("tma_desconto_anual", -1.0),
        ("preco_venda_principal_kg", float("nan")),
        ("taxa_juros_anual_pos_carencia", -0.5),
    ],
)
def test_evaluate_rejeita_fora_do_dominio(campo, valor):
    with pytest.raises(ValueError):
        FinancialViabilityDAG(
            MinimumViableProjectInputs(**{campo: valor})
        ).evaluate()


@pytest.mark.parametrize("curva", [[5.0] * 6, [-1.0] * 6])
def test_evaluate_rejeita_curva_fora_de_0_1(curva):
    with pytest.raises(ValueError):
        FinancialViabilityDAG(
            MinimumViableProjectInputs(curva_ocupacao_capacidade=curva)
        ).evaluate()


@pytest.mark.parametrize("curva", [[], [0.5]])
def test_evaluate_rejeita_curva_curta_com_valueerror(curva):
    """Curva com <2 anos deve ser ValueError de domínio, não IndexError cru."""
    with pytest.raises(ValueError):
        FinancialViabilityDAG(
            MinimumViableProjectInputs(curva_ocupacao_capacidade=curva)
        ).evaluate()


def test_tma_menos_1_e_valueerror_nao_zerodivision():
    with pytest.raises(ValueError):
        FinancialViabilityDAG(
            MinimumViableProjectInputs(tma_desconto_anual=-1.0)
        ).evaluate()


@pytest.mark.parametrize(
    "inputs",
    [
        {"preco_venda_principal_kg": -5.0},
        {"capacidade_instalada_anual_kg": -1000.0},
        {"pct_financiamento_fomento": 5.0},
        {"pct_financiamento_fomento": -0.5},
        {"preco_venda_principal_kg": 1e300},
        {"tma_desconto_anual": -1.0},
        {"taxa_juros_anual_pos_carencia": -0.5},
        {"curva_ocupacao_capacidade": [5.0] * 6},
        {"curva_ocupacao_capacidade": []},
    ],
)
def test_api_evaluate_rejeita_fora_do_dominio_422(client, inputs):
    res = client.post("/projects/evaluate", json={"inputs": inputs})
    assert res.status_code == 422, res.text


def test_api_evaluate_rejeita_nan_422(client):
    res = client.post(
        "/projects/evaluate",
        content='{"inputs": {"preco_venda_principal_kg": NaN}}',
        headers={"content-type": "application/json"},
    )
    assert res.status_code == 422, res.text


def test_defaults_ainda_avaliam(client):
    res = client.post("/projects/evaluate", json={})
    assert res.status_code == 200
    r = FinancialViabilityDAG(MinimumViableProjectInputs()).evaluate()
    assert r["indicadores_viabilidade"]["vpl_liquido_12aa_rs"] == pytest.approx(
        res.json()["indicadores_viabilidade"]["vpl_liquido_12aa_rs"]
    )
