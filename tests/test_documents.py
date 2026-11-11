"""Testes dos documentos (Carta Consulta / Projeto Definitivo) em HTML e PDF."""

import dataclasses

import pytest
from fastapi.testclient import TestClient

from src import documents
from src.api import app
from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs

PROJECT_ID = "99999999-8888-7777-6666-555555555555"


@pytest.fixture()
def client():
    return TestClient(app)


def _result_and_inputs():
    inp = MinimumViableProjectInputs()
    result = FinancialViabilityDAG(inp).evaluate()
    return result, inp


class FakeDocsClient:
    def __init__(self, row):
        self._row = row

    def select(self, table, params=None):
        return [self._row] if self._row else []


def _row():
    result, inp = _result_and_inputs()
    return {
        "id": PROJECT_ID,
        "calculated_kpis": result,
        "mvps_inputs": dataclasses.asdict(inp),
    }


def test_render_carta_consulta_html():
    result, inp = _result_and_inputs()
    html = documents.render_carta_consulta(result, inp)
    assert "Carta Consulta" in html
    assert "Usos e Fontes" in html
    assert "VPL" in html
    assert "Enquadramento" in html
    assert inp.razao_social in html
    assert "<html" in html


def test_render_projeto_definitivo_html():
    result, inp = _result_and_inputs()
    html = documents.render_projeto_definitivo(result, inp)
    assert "Projeto Definitivo" in html
    assert "Projeção Anual" in html
    assert "Auditoria" in html
    assert "Usos e Fontes" in html


def test_render_pdf_bytes():
    result, inp = _result_and_inputs()
    pdf = documents.render_pdf(result, inp)
    assert pdf[:5] == b"%PDF-"
    pdf_def = documents.render_pdf(result, inp, definitivo=True)
    assert pdf_def[:5] == b"%PDF-"
    assert len(pdf_def) > len(pdf)


def test_documents_endpoint_html(client, monkeypatch):
    monkeypatch.setattr("src.db.get_client", lambda: FakeDocsClient(_row()))
    res = client.get(f"/projects/{PROJECT_ID}/documents?kind=carta_consulta&format=html")
    assert res.status_code == 200
    assert res.headers["content-type"].startswith("text/html")
    assert "Carta Consulta" in res.text
    assert "Usos e Fontes" in res.text


def test_documents_endpoint_definitivo(client, monkeypatch):
    monkeypatch.setattr("src.db.get_client", lambda: FakeDocsClient(_row()))
    res = client.get(f"/projects/{PROJECT_ID}/documents?kind=definitivo&format=html")
    assert res.status_code == 200
    assert "Projeto Definitivo" in res.text
    assert "Auditoria" in res.text


def test_documents_endpoint_pdf(client, monkeypatch):
    monkeypatch.setattr("src.db.get_client", lambda: FakeDocsClient(_row()))
    res = client.get(f"/projects/{PROJECT_ID}/documents?kind=carta_consulta&format=pdf")
    assert res.status_code == 200
    assert res.headers["content-type"] == "application/pdf"
    assert res.content[:5] == b"%PDF-"


def test_documents_endpoint_not_found(client, monkeypatch):
    monkeypatch.setattr("src.db.get_client", lambda: FakeDocsClient(None))
    res = client.get(f"/projects/{PROJECT_ID}/documents")
    assert res.status_code == 404


def test_documents_endpoint_invalid_params(client, monkeypatch):
    monkeypatch.setattr("src.db.get_client", lambda: FakeDocsClient(_row()))
    assert client.get(f"/projects/{PROJECT_ID}/documents?kind=x").status_code == 422
    assert client.get(f"/projects/{PROJECT_ID}/documents?format=docx").status_code == 422


def test_documents_endpoint_without_client_503(client, monkeypatch):
    monkeypatch.setattr("src.db.get_client", lambda: None)
    res = client.get(f"/projects/{PROJECT_ID}/documents")
    assert res.status_code == 503
