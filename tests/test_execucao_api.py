"""Testes do endpoint GET /territorial/planos-acao/{id}/execucao (M92).

O endpoint expõe a execução financeira lazy por plano de ação
(``opportunities_feed.get_execucao_plano_acao``). O feed nunca levanta
exceção e devolve estados honestos (``disponivel: false``) — o endpoint
repassa o dict como está e ainda mantém um try/except de proteção que
transforma qualquer falha inesperada em ``{"disponivel": false, ...}``
com HTTP 200 (indisponibilidade de fonte upstream nunca é 5xx nosso).

Padrão de mock: ``monkeypatch`` em ``src.opportunities_feed`` (mesmo
objeto-módulo referenciado por ``src.api``), como em
``tests/test_credit_review_api.py``.
"""

import pytest
from fastapi.testclient import TestClient

from src import opportunities_feed as feed
from src.api import app


@pytest.fixture()
def client():
    return TestClient(app)


def _execucao_disponivel():
    return {
        "disponivel": True,
        "empenhos": {
            "total_empenhado_rs": 150000.50,
            "quantidade": 3,
            "ultima_emissao": "2026-03-10",
            "situacoes": ["EMITIDO"],
        },
        "plano_trabalho": {
            "situacao": "EM EXECUÇÃO",
            "inicio_execucao": "2026-01-15",
            "fim_execucao": "2026-12-15",
            "prazo_meses": 11,
        },
        "fonte_url": "https://especiais.transferegov.sistema.gov.br/x",
        "erro": None,
    }


def test_execucao_repassa_dict_do_feed(client, monkeypatch):
    capturado = {}

    def fake(id_plano_acao):
        capturado["id"] = id_plano_acao
        return _execucao_disponivel()

    monkeypatch.setattr(feed, "get_execucao_plano_acao", fake)
    res = client.get("/territorial/planos-acao/12345/execucao")
    assert res.status_code == 200
    body = res.json()
    assert body == _execucao_disponivel()
    assert capturado["id"] == 12345
    for chave in ("disponivel", "empenhos", "plano_trabalho", "fonte_url", "erro"):
        assert chave in body


def test_execucao_estado_indisponivel_honesto(client, monkeypatch):
    indisponivel = {
        "disponivel": False,
        "empenhos": {
            "total_empenhado_rs": 0.0,
            "quantidade": 0,
            "ultima_emissao": None,
            "situacoes": [],
        },
        "plano_trabalho": {
            "situacao": None,
            "inicio_execucao": None,
            "fim_execucao": None,
            "prazo_meses": None,
        },
        "fonte_url": "https://especiais.transferegov.sistema.gov.br/x",
        "erro": "fonte Transferegov indisponível",
    }
    monkeypatch.setattr(feed, "get_execucao_plano_acao", lambda _id: indisponivel)
    res = client.get("/territorial/planos-acao/999/execucao")
    assert res.status_code == 200
    body = res.json()
    assert body["disponivel"] is False
    assert body["erro"]


def test_execucao_feed_quebrando_ainda_retorna_200(client, monkeypatch):
    def _boom(_id):
        raise RuntimeError("falha catastrófica inesperada")

    monkeypatch.setattr(feed, "get_execucao_plano_acao", _boom)
    res = client.get("/territorial/planos-acao/777/execucao")
    assert res.status_code == 200
    body = res.json()
    assert body["disponivel"] is False
    assert "falha catastrófica" in body["erro"]


def test_execucao_id_nao_inteiro_422(client):
    res = client.get("/territorial/planos-acao/abc/execucao")
    assert res.status_code == 422
