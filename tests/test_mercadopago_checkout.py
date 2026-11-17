"""Testes do checkout Mercado Pago da taxa de elaboração.

Cobre ``src/mercadopago_checkout.py`` (preferência Checkout Pro, assinatura
HMAC do webhook, reconsulta de pagamento) e os endpoints
``/pagamentos/*`` — sem rede real: todo HTTP externo é simulado via
monkeypatch e as credenciais vêm de envs controladas pelos fixtures.
"""

import hashlib
import hmac

import pytest
from fastapi.testclient import TestClient

from src import mercadopago_checkout as mp
from src.api import app
from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs

PROJECT_ID = "11111111-2222-3333-4444-555555555555"
SECRET = "whsec-teste-123"
ACCESS_TOKEN = "APP_USR-teste"

def _taxa_esperada() -> float:
    dag = FinancialViabilityDAG(MinimumViableProjectInputs())
    dag.evaluate(include_stress=False)
    return round(float(dag.nodes["custo_projeto_total"]), 2)


class _FakeResponse:
    def __init__(self, payload=None, status: int = 200, text: str = ""):
        self._payload = payload
        self.status_code = status
        self.text = text or (str(payload) if payload is not None else "")

    def raise_for_status(self):
        import httpx

        if self.status_code >= 400:
            raise httpx.HTTPStatusError("erro", request=None, response=None)

    def json(self):
        return self._payload


class FakeSupabase:
    """Fake mínimo do SupabaseRest (select/update em projects)."""

    def __init__(self, mvps_inputs=None, calculated_kpis=None, found=True):
        self.found = found
        self.row = {
            "id": PROJECT_ID,
            "mvps_inputs": {} if mvps_inputs is None else mvps_inputs,
            "calculated_kpis": {} if calculated_kpis is None else calculated_kpis,
            "status": "EVALUATED",
        }
        self.updates = []

    def select(self, table, params=None):
        return [self.row] if self.found else []

    def update(self, table, params=None, patch=None):
        self.updates.append({"table": table, "params": params, "patch": patch})
        self.row.update(patch or {})
        return [self.row]


@pytest.fixture()
def client():
    return TestClient(app)


@pytest.fixture()
def mp_env(monkeypatch):
    """Credenciais MP controladas — nunca dependem do ambiente real."""
    monkeypatch.setenv("MERCADOPAGO_ACCESS_TOKEN", ACCESS_TOKEN)
    monkeypatch.setenv("MERCADOPAGO_PUBLIC_KEY", "APP_USR-pub-teste")
    monkeypatch.setenv("MERCADOPAGO_WEBHOOK_SECRET", SECRET)


@pytest.fixture(autouse=True)
def _limpa_env_mp(monkeypatch):
    """Garante ambiente sem credenciais quando o teste não usa mp_env."""
    for var in (
        "MERCADOPAGO_ACCESS_TOKEN",
        "MERCADOPAGO_PUBLIC_KEY",
        "MERCADOPAGO_WEBHOOK_SECRET",
    ):
        monkeypatch.delenv(var, raising=False)


def _signature_headers(data_id: str, secret: str = SECRET,
                       ts: str = "1704908010",
                       request_id: str = "req-abc-123") -> dict:
    manifest = f"id:{data_id};request-id:{request_id};ts:{ts};"
    v1 = hmac.new(secret.encode(), manifest.encode(), hashlib.sha256).hexdigest()
    return {
        "x-signature": f"ts={ts},v1={v1}",
        "x-request-id": request_id,
    }


# ---------------------------------------------------------------------------
# verify_webhook_signature
# ---------------------------------------------------------------------------


def test_assinatura_valida(mp_env):
    h = _signature_headers("123456")
    assert mp.verify_webhook_signature(h["x-signature"], h["x-request-id"], "123456")


def test_assinatura_invalida_rejeita(mp_env):
    h = _signature_headers("123456")
    assert not mp.verify_webhook_signature(h["x-signature"], h["x-request-id"], "999999")
    assert not mp.verify_webhook_signature("ts=1,v1=deadbeef", h["x-request-id"], "123456")


def test_assinatura_pecas_ausentes_rejeita(mp_env):
    assert not mp.verify_webhook_signature(None, "req", "123")
    assert not mp.verify_webhook_signature("ts=1,v1=x", None, "123")
    assert not mp.verify_webhook_signature("ts=1,v1=x", "req", None)
    assert not mp.verify_webhook_signature("lixo-sem-igual", "req", "123")


def test_assinatura_sem_segredo_sempre_falsa():
    h = _signature_headers("123")
    assert not mp.verify_webhook_signature(h["x-signature"], h["x-request-id"], "123")


def test_assinatura_data_id_alfanumerico_minusculo(mp_env):
    data_id = "ABC123def"
    manifest = f"id:{data_id.lower()};request-id:r1;ts:1;"
    v1 = hmac.new(SECRET.encode(), manifest.encode(), hashlib.sha256).hexdigest()
    assert mp.verify_webhook_signature(f"ts=1,v1={v1}", "r1", data_id)


# ---------------------------------------------------------------------------
# parse_webhook_notification
# ---------------------------------------------------------------------------


def test_parse_webhook_json_payment():
    notif = mp.parse_webhook_notification(
        {"data.id": "777", "type": "payment"},
        {"action": "payment.updated", "type": "payment", "data": {"id": "777"}},
    )
    assert notif["tipo"] == "payment"
    assert notif["data_id"] == "777"
    assert notif["acao"] == "payment.updated"


def test_parse_webhook_ipn_legado():
    notif = mp.parse_webhook_notification({"topic": "payment", "id": "888"}, {})
    assert notif["tipo"] == "payment"
    assert notif["data_id"] == "888"


def test_parse_webhook_merchant_order():
    notif = mp.parse_webhook_notification({"topic": "merchant_order", "id": "55"}, {})
    assert notif["tipo"] == "merchant_order"
    assert notif["data_id"] == "55"


def test_parse_webhook_body_data_id_quando_sem_query():
    notif = mp.parse_webhook_notification(
        {}, {"type": "payment", "data": {"id": "321"}, "live_mode": False}
    )
    assert notif["data_id"] == "321"
    assert notif["live_mode"] is False


# ---------------------------------------------------------------------------
# create_preference / fetch_payment (HTTP simulado)
# ---------------------------------------------------------------------------


def test_create_preference_sucesso(mp_env, monkeypatch):
    calls = {}

    def fake_post(url, headers=None, json=None, timeout=None):
        calls["url"] = url
        calls["json"] = json
        calls["headers"] = headers
        return _FakeResponse(
            {"id": "pref-1", "init_point": "https://mp/go", "sandbox_init_point": "https://mp/sb"}
        )

    monkeypatch.setattr(mp.httpx, "post", fake_post)
    out = mp.create_preference(
        valor_rs=4427.18,
        external_reference=PROJECT_ID,
        notification_url="https://x/pagamentos/mercadopago/webhook",
        payer_email="p@x.com",
    )
    assert out["ok"] and out["preference_id"] == "pref-1"
    assert out["init_point"] == "https://mp/go"
    item = calls["json"]["items"][0]
    assert item["unit_price"] == 4427.18 and item["currency_id"] == "BRL"
    assert calls["json"]["external_reference"] == PROJECT_ID
    assert calls["json"]["notification_url"].endswith("/pagamentos/mercadopago/webhook")
    assert calls["headers"]["Authorization"] == f"Bearer {ACCESS_TOKEN}"


def test_create_preference_sem_token():
    out = mp.create_preference(valor_rs=10.0, external_reference="x")
    assert out["ok"] is False and out["status"] == 503


def test_create_preference_http_erro(mp_env, monkeypatch):
    monkeypatch.setattr(mp.httpx, "post", lambda *a, **k: _FakeResponse(status=400, text="bad"))
    out = mp.create_preference(valor_rs=10.0, external_reference="x")
    assert out["ok"] is False and out["status"] == 400


def test_create_preference_rede_falha(mp_env, monkeypatch):
    import httpx

    def boom(*a, **k):
        raise httpx.ConnectError("sem rede")

    monkeypatch.setattr(mp.httpx, "post", boom)
    out = mp.create_preference(valor_rs=10.0, external_reference="x")
    assert out["ok"] is False and out["status"] == 502


def test_fetch_payment_retorna_dict(mp_env, monkeypatch):
    monkeypatch.setattr(
        mp.httpx, "get",
        lambda *a, **k: _FakeResponse({"id": 1, "status": "approved"}),
    )
    assert mp.fetch_payment("1")["status"] == "approved"


def test_fetch_payment_falha_retorna_none(mp_env, monkeypatch):
    import httpx

    def boom(*a, **k):
        raise httpx.ReadTimeout("t")

    monkeypatch.setattr(mp.httpx, "get", boom)
    assert mp.fetch_payment("1") is None
    monkeypatch.delenv("MERCADOPAGO_ACCESS_TOKEN")
    assert mp.fetch_payment("1") is None


# ---------------------------------------------------------------------------
# POST /pagamentos/taxa-elaboracao/preferencia
# ---------------------------------------------------------------------------


def test_preferencia_sem_token_503(client):
    res = client.post("/pagamentos/taxa-elaboracao/preferencia", json={"inputs": {}})
    assert res.status_code == 503


def test_preferencia_sem_inputs_nem_project_422(client, mp_env):
    res = client.post("/pagamentos/taxa-elaboracao/preferencia", json={})
    assert res.status_code == 422


def test_preferencia_com_inputs_cria_checkout(client, mp_env, monkeypatch):
    def fake_post(url, headers=None, json=None, timeout=None):
        return _FakeResponse(
            {"id": "pref-9", "init_point": "https://mp/init", "sandbox_init_point": "https://mp/sb"}
        )

    monkeypatch.setattr(mp.httpx, "post", fake_post)
    res = client.post("/pagamentos/taxa-elaboracao/preferencia", json={"inputs": {}})
    assert res.status_code == 200
    body = res.json()
    assert body["preference_id"] == "pref-9"
    assert body["init_point"] == "https://mp/init"
    # Taxa = nó custo_projeto_total do DAG no caso-base (2% do financiamento)
    assert body["valor_cobrado_rs"] == pytest.approx(_taxa_esperada(), abs=0.01)
    assert body["external_reference"].startswith("DTO-TAXA-")


def test_preferencia_project_id_grava_checkout(client, mp_env, monkeypatch):
    fake = FakeSupabase(mvps_inputs={}, calculated_kpis={"resumo_investimento": {}})
    monkeypatch.setattr("src.db.get_client", lambda: fake)

    def fake_post(url, headers=None, json=None, timeout=None):
        assert json["external_reference"] == PROJECT_ID
        return _FakeResponse({"id": "pref-10", "init_point": "https://mp/i"})

    monkeypatch.setattr(mp.httpx, "post", fake_post)
    res = client.post(
        "/pagamentos/taxa-elaboracao/preferencia", json={"project_id": PROJECT_ID}
    )
    assert res.status_code == 200
    assert res.json()["valor_cobrado_rs"] == pytest.approx(_taxa_esperada(), abs=0.01)
    assert len(fake.updates) == 1
    pag = fake.updates[0]["patch"]["calculated_kpis"]["pagamento_taxa_elaboracao"]
    assert pag["status"] == "checkout_criado"
    assert pag["preference_id"] == "pref-10"
    # kpis pré-existentes preservados (merge não destrutivo)
    assert "resumo_investimento" in fake.updates[0]["patch"]["calculated_kpis"]


def test_preferencia_project_inexistente_404(client, mp_env, monkeypatch):
    fake = FakeSupabase(found=False)
    monkeypatch.setattr("src.db.get_client", lambda: fake)
    res = client.post(
        "/pagamentos/taxa-elaboracao/preferencia", json={"project_id": PROJECT_ID}
    )
    assert res.status_code == 404


def test_preferencia_mp_falha_502(client, mp_env, monkeypatch):
    monkeypatch.setattr(mp.httpx, "post", lambda *a, **k: _FakeResponse(status=500))
    res = client.post("/pagamentos/taxa-elaboracao/preferencia", json={"inputs": {}})
    assert res.status_code == 502


# ---------------------------------------------------------------------------
# POST /pagamentos/mercadopago/webhook
# ---------------------------------------------------------------------------


def _payment_body(data_id="123456"):
    return {
        "action": "payment.updated",
        "type": "payment",
        "data": {"id": data_id},
        "live_mode": True,
    }


def test_webhook_assinatura_invalida_401(client, mp_env):
    res = client.post(
        "/pagamentos/mercadopago/webhook?data.id=123456&type=payment",
        json=_payment_body(),
        headers={"x-signature": "ts=1,v1=bad", "x-request-id": "r"},
    )
    assert res.status_code == 401


def test_webhook_payment_approved_atualiza_projeto(client, mp_env, monkeypatch):
    fake = FakeSupabase(calculated_kpis={"x": 1})
    monkeypatch.setattr("src.db.get_client", lambda: fake)
    monkeypatch.setattr(
        mp, "fetch_payment",
        lambda pid: {
            "id": pid,
            "status": "approved",
            "status_detail": "accredited",
            "transaction_amount": _taxa_esperada(),
            "payment_method_id": "pix",
            "external_reference": PROJECT_ID,
            "date_approved": "2026-11-17T12:00:00Z",
        },
    )
    headers = _signature_headers("123456")
    res = client.post(
        "/pagamentos/mercadopago/webhook?data.id=123456&type=payment",
        json=_payment_body(),
        headers=headers,
    )
    assert res.status_code == 200
    body = res.json()
    assert body["processed"] is True
    assert body["payment_status"] == "approved"
    assert body["project_updated"] is True
    patch = fake.updates[0]["patch"]
    pag = patch["calculated_kpis"]["pagamento_taxa_elaboracao"]
    assert pag["status"] == "approved"
    assert pag["payment_id"] == "123456"
    assert pag["assinatura_validada"] is True
    assert patch["status"] == "TAXA_ELABORACAO_PAGA"
    # kpis pré-existentes preservados
    assert patch["calculated_kpis"]["x"] == 1


def test_webhook_payment_rejected_nao_muda_status(client, mp_env, monkeypatch):
    fake = FakeSupabase()
    monkeypatch.setattr("src.db.get_client", lambda: fake)
    monkeypatch.setattr(
        mp, "fetch_payment",
        lambda pid: {"id": pid, "status": "rejected",
                     "external_reference": PROJECT_ID},
    )
    res = client.post(
        "/pagamentos/mercadopago/webhook?data.id=123456&type=payment",
        json=_payment_body(),
        headers=_signature_headers("123456"),
    )
    assert res.status_code == 200
    patch = fake.updates[0]["patch"]
    assert patch["calculated_kpis"]["pagamento_taxa_elaboracao"]["status"] == "rejected"
    assert "status" not in patch  # só 'approved' promove o status do projeto


def test_webhook_nao_payment_ack_sem_processar(client, mp_env):
    res = client.post(
        "/pagamentos/mercadopago/webhook?topic=merchant_order&id=55", json={}
    )
    assert res.status_code == 200
    assert res.json()["processed"] is False


def test_webhook_sem_segredo_processa_com_reconsulta(client, monkeypatch):
    # Sem MERCADOPAGO_WEBHOOK_SECRET: webhook aceito, mas o status vem da API do MP
    monkeypatch.setenv("MERCADOPAGO_ACCESS_TOKEN", ACCESS_TOKEN)
    monkeypatch.setattr("src.db.get_client", lambda: None)
    monkeypatch.setattr(
        mp, "fetch_payment",
        lambda pid: {"id": pid, "status": "approved", "external_reference": "X"},
    )
    res = client.post(
        "/pagamentos/mercadopago/webhook?data.id=1&type=payment", json=_payment_body("1")
    )
    assert res.status_code == 200
    assert res.json()["payment_status"] == "approved"


def test_webhook_fetch_falha_ack_sem_update(client, mp_env, monkeypatch):
    monkeypatch.setattr(mp, "fetch_payment", lambda pid: None)
    res = client.post(
        "/pagamentos/mercadopago/webhook?data.id=123456&type=payment",
        json=_payment_body(),
        headers=_signature_headers("123456"),
    )
    assert res.status_code == 200
    assert res.json()["processed"] is False


def test_webhook_ext_ref_nao_uuid_nao_tenta_projeto(client, mp_env, monkeypatch):
    fake = FakeSupabase()
    monkeypatch.setattr("src.db.get_client", lambda: fake)
    monkeypatch.setattr(
        mp, "fetch_payment",
        lambda pid: {"id": pid, "status": "approved", "external_reference": "DTO-TAXA-AB12"},
    )
    res = client.post(
        "/pagamentos/mercadopago/webhook?data.id=123456&type=payment",
        json=_payment_body(),
        headers=_signature_headers("123456"),
    )
    assert res.status_code == 200
    assert res.json()["project_updated"] is False
    assert fake.updates == []


# ---------------------------------------------------------------------------
# GET /pagamentos/taxa-elaboracao/{project_id} e /config/public
# ---------------------------------------------------------------------------


def test_status_pagamento_do_projeto(client, monkeypatch):
    fake = FakeSupabase(
        calculated_kpis={"pagamento_taxa_elaboracao": {"status": "approved", "payment_id": "7"}}
    )
    monkeypatch.setattr("src.db.get_client", lambda: fake)
    res = client.get(f"/pagamentos/taxa-elaboracao/{PROJECT_ID}")
    assert res.status_code == 200
    assert res.json()["pagamento"]["status"] == "approved"


def test_status_pagamento_nao_iniciado(client, monkeypatch):
    fake = FakeSupabase()
    monkeypatch.setattr("src.db.get_client", lambda: fake)
    res = client.get(f"/pagamentos/taxa-elaboracao/{PROJECT_ID}")
    assert res.status_code == 200
    assert res.json()["pagamento"]["status"] == "nao_iniciado"


def test_config_public_expoe_public_key(client, mp_env):
    res = client.get("/config/public")
    assert res.status_code == 200
    body = res.json()
    assert body["mercadopago_public_key"] == "APP_USR-pub-teste"
    assert body["mercadopago_checkout_enabled"] is True
    # Access token NUNCA exposto
    assert ACCESS_TOKEN not in str(body)


def test_config_public_sem_credenciais(client):
    res = client.get("/config/public")
    body = res.json()
    assert body["mercadopago_public_key"] == ""
    assert body["mercadopago_checkout_enabled"] is False
