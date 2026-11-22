"""Testes dos endpoints /projects/credit-review (POST direto + GET persistido).

POST recebe inputs MVPS diretos, avalia no motor e devolve o pacote de
revisão pré-protocolo (JSON) ou o parecer em markdown (``?formato=md``).
GET busca o projeto persistido (``mvps_inputs`` + ``calculated_kpis``) —
o padrão de Supabase fake segue ``tests/test_persist.py`` (monkeypatch em
``src.db.get_client``).
"""

import dataclasses

import pytest
from fastapi.testclient import TestClient

from src.api import app
from src.credit_review import (
    PARECER_RESSALVAS,
    PARECER_SEGUIR,
    PARECER_TRAVAR,
)
from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs

pytestmark = pytest.mark.usefixtures("auth_ok")  # FIX-CONF-02: rotas de dossiê exigem sessão

PROJECT_ID = "11111111-2222-3333-4444-555555555555"
CNPJ_TESTE = "12.345.678/0001-90"

PARECERES = {PARECER_SEGUIR, PARECER_RESSALVAS, PARECER_TRAVAR}

# Inputs do caso-base charque com o nó-raiz de identificação preenchido —
# reproduz o parecer "seguir" do motor de revisão (ver tests/test_credit_review.py).
CHARQUE_INPUTS = {
    "razao_social": "Charque Teste",
    "municipio": "Palmas",
    "produto_principal": "Charque (kg)",
    "cnpj_ou_cpf": CNPJ_TESTE,
}


@pytest.fixture()
def client():
    return TestClient(app)


class _FakeClient:
    """Supabase fake no padrão de tests/test_persist.py."""

    def __init__(self, row=None):
        self.row = row

    def select(self, table, params=None):
        if table == "projects" and self.row is not None:
            return [self.row]
        return []


def _row_persistido():
    inp = MinimumViableProjectInputs(**CHARQUE_INPUTS)
    return {
        "id": PROJECT_ID,
        "mvps_inputs": dataclasses.asdict(inp),
        "calculated_kpis": FinancialViabilityDAG(inp).evaluate(),
    }


def test_post_credit_review_json(client):
    res = client.post("/projects/credit-review", json={"inputs": CHARQUE_INPUTS})
    assert res.status_code == 200
    body = res.json()
    assert body["parecer"] in PARECERES
    assert body["parecer"] == PARECER_RESSALVAS  # AUD-MET-04: garantias Check_up NAO_CONFORME
    assert body["disclaimer"]
    assert body["proponente"] == "Charque Teste"
    assert body["municipio"] == "Palmas"
    for chave in (
        "bloqueadores",
        "verificacoes_prioritarias",
        "atencao_geral",
        "gaps_evidencia",
        "complementos_solicitados",
        "perguntas_cliente",
        "mitigacao_sugerida",
        "resumo",
    ):
        assert chave in body


def test_post_credit_review_markdown(client):
    res = client.post(
        "/projects/credit-review?formato=md",
        json={"inputs": CHARQUE_INPUTS},
    )
    assert res.status_code == 200
    assert res.headers["content-type"].startswith("text/markdown")
    assert "PARECER" in res.text
    assert PARECER_SEGUIR in res.text


def test_post_credit_review_unknown_field_422(client):
    res = client.post(
        "/projects/credit-review",
        json={"inputs": {"campo_inexistente": 1}},
    )
    assert res.status_code == 422


def test_get_credit_review_persisted(client, monkeypatch):
    monkeypatch.setattr("src.db.get_client", lambda: _FakeClient(_row_persistido()))
    res = client.get(f"/projects/{PROJECT_ID}/credit-review")
    assert res.status_code == 200
    body = res.json()
    assert body["parecer"] in PARECERES
    assert body["parecer"] == PARECER_RESSALVAS  # AUD-MET-04: garantias Check_up NAO_CONFORME
    assert body["disclaimer"]
    assert body["proponente"] == "Charque Teste"


def test_get_credit_review_markdown(client, monkeypatch):
    monkeypatch.setattr("src.db.get_client", lambda: _FakeClient(_row_persistido()))
    res = client.get(f"/projects/{PROJECT_ID}/credit-review?formato=md")
    assert res.status_code == 200
    assert res.headers["content-type"].startswith("text/markdown")
    assert "PARECER" in res.text


def test_get_credit_review_not_found(client, monkeypatch):
    monkeypatch.setattr("src.db.get_client", lambda: _FakeClient())
    res = client.get(f"/projects/{PROJECT_ID}/credit-review")
    assert res.status_code == 404


def test_get_credit_review_without_client_503(client, monkeypatch):
    monkeypatch.setattr("src.db.get_client", lambda: None)
    res = client.get(f"/projects/{PROJECT_ID}/credit-review")
    assert res.status_code == 503
