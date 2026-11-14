"""Testes da notificação de nós-raiz faltantes (n8n webhook / Evolution)."""

import httpx
import pytest
from fastapi.testclient import TestClient

from src.api import app

NOTIFY_ENVS = (
    "N8N_MISSING_INPUTS_WEBHOOK",
    "N8N_WEBHOOK_AUTH_VALUE",
    "EVOLUTION_API_URL",
    "EVOLUTION_API_KEY",
    "EVOLUTION_INSTANCE",
)


@pytest.fixture(autouse=True)
def _clean_notify_env(monkeypatch):
    for var in NOTIFY_ENVS:
        monkeypatch.delenv(var, raising=False)


@pytest.fixture()
def client():
    return TestClient(app)


def _fake_post(calls, status=200):
    def fake(url, **kwargs):
        calls.append((url, kwargs))
        return httpx.Response(status, json={"ok": True})

    return fake


def test_missing_inputs_no_channels_notified_false(client):
    res = client.post("/projects/missing-inputs", json={})
    assert res.status_code == 200
    body = res.json()
    assert body["notified"] is False
    assert body["complete"] is False
    assert len(body["missing"]) == 7


def test_missing_inputs_n8n_webhook(client, monkeypatch):
    monkeypatch.setenv("N8N_MISSING_INPUTS_WEBHOOK", "https://n8n.example.com/webhook/desenvolve-to-missing-inputs")
    calls = []
    monkeypatch.setattr(httpx, "post", _fake_post(calls))

    res = client.post(
        "/projects/missing-inputs",
        json={"phone": "63999990000", "nome": "Maria"},
    )
    assert res.status_code == 200
    assert res.json()["notified"] is True
    assert len(calls) == 1
    url, kwargs = calls[0]
    assert url == "https://n8n.example.com/webhook/desenvolve-to-missing-inputs"
    assert kwargs["json"]["origem"] == "desenvolveto-api"
    assert kwargs["json"]["phone"] == "63999990000"
    assert kwargs["json"]["nome"] == "Maria"
    assert len(kwargs["json"]["missing"]) == 7


def test_missing_inputs_evolution_whatsapp(client, monkeypatch):
    monkeypatch.setenv("EVOLUTION_API_URL", "https://evo.example.com")
    monkeypatch.setenv("EVOLUTION_API_KEY", "evo-key-123")
    monkeypatch.setenv("EVOLUTION_INSTANCE", "desenvolve-to")
    calls = []
    monkeypatch.setattr(httpx, "post", _fake_post(calls))

    res = client.post("/projects/missing-inputs", json={"phone": "63999990000"})
    assert res.status_code == 200
    assert res.json()["notified"] is True
    assert len(calls) == 1
    url, kwargs = calls[0]
    assert url == "https://evo.example.com/message/sendText/desenvolve-to"
    assert kwargs["headers"]["apikey"] == "evo-key-123"
    assert kwargs["headers"]["Authorization"] == "Bearer evo-key-123"
    assert kwargs["json"]["number"] == "63999990000"
    assert "Desenvolve TO" in kwargs["json"]["text"]
    assert "CNPJ" in kwargs["json"]["text"]


def test_missing_inputs_evolution_requires_phone(client, monkeypatch):
    monkeypatch.setenv("EVOLUTION_API_URL", "https://evo.example.com")
    monkeypatch.setenv("EVOLUTION_API_KEY", "evo-key-123")
    monkeypatch.setenv("EVOLUTION_INSTANCE", "desenvolve-to")
    calls = []
    monkeypatch.setattr(httpx, "post", _fake_post(calls))

    res = client.post("/projects/missing-inputs", json={})
    assert res.json()["notified"] is False
    assert calls == []


def test_missing_inputs_notify_failure_swallowed(client, monkeypatch):
    monkeypatch.setenv("N8N_MISSING_INPUTS_WEBHOOK", "https://n8n.example.com/hook")

    def boom(url, **kwargs):
        raise httpx.ConnectError("n8n fora do ar")

    monkeypatch.setattr(httpx, "post", boom)
    res = client.post("/projects/missing-inputs", json={})
    assert res.status_code == 200
    assert res.json()["notified"] is False


def test_missing_inputs_webhook_auth_header(client, monkeypatch):
    monkeypatch.setenv("N8N_MISSING_INPUTS_WEBHOOK", "https://n8n.example.com/hook")
    monkeypatch.setenv("N8N_WEBHOOK_AUTH_VALUE", "segredo-x")
    calls = []
    monkeypatch.setattr(httpx, "post", _fake_post(calls))

    res = client.post("/projects/missing-inputs", json={"phone": "63999990000"})
    assert res.json()["notified"] is True
    _url, kwargs = calls[0]
    assert kwargs["headers"]["X-DTO-Webhook-Auth"] == "segredo-x"


def test_missing_inputs_webhook_sem_auth_sem_header(client, monkeypatch):
    monkeypatch.setenv("N8N_MISSING_INPUTS_WEBHOOK", "https://n8n.example.com/hook")
    calls = []
    monkeypatch.setattr(httpx, "post", _fake_post(calls))

    client.post("/projects/missing-inputs", json={})
    _url, kwargs = calls[0]
    assert "X-DTO-Webhook-Auth" not in kwargs["headers"]
