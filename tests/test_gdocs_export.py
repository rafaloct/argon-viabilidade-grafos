"""Testes do export Google Doc editável (Carta Consulta / Projeto Definitivo).

Cobre ``src/gdocs_export.py`` (refresh OAuth, upload multipart/related com
conversão HTML → Google Doc, permissão ``anyone``) e os endpoints
``POST /projects/export/google-doc`` + ``POST /projects/{id}/export/google-doc``
— sem rede real: todo HTTP externo é simulado via monkeypatch e as
credenciais vêm de envs controladas pelos fixtures.
"""

import json

import pytest
from fastapi.testclient import TestClient

from src import gdocs_export as gdoc
from src.api import app

pytestmark = pytest.mark.usefixtures("auth_ok")  # FIX-CONF-02: rotas de dossiê exigem sessão

PROJECT_ID = "11111111-2222-3333-4444-555555555555"
GOOGLE_ENV = {
    "GOOGLE_OAUTH_CLIENT_ID": "cid-teste.apps.googleusercontent.com",
    "GOOGLE_OAUTH_CLIENT_SECRET": "secret-teste",
    "GOOGLE_OAUTH_REFRESH_TOKEN": "refresh-teste",
}
GOOGLE_VARS = ["GOOGLE_OAUTH_ACCESS_TOKEN"] + list(GOOGLE_ENV)


class _FakeResponse:
    def __init__(self, payload=None, status: int = 200, text: str = ""):
        self._payload = payload
        self.status_code = status
        self.text = text or (str(payload) if payload is not None else "")

    def json(self):
        return self._payload


class FakeSupabase:
    """Fake mínimo do SupabaseRest (select em projects/processos)."""

    def __init__(self, mvps_inputs=None, calculated_kpis=None, found=True):
        self.found = found
        self.row = {
            "id": PROJECT_ID,
            "mvps_inputs": {} if mvps_inputs is None else mvps_inputs,
            "calculated_kpis": {} if calculated_kpis is None else calculated_kpis,
            "status": "EVALUATED",
        }
        self.selects = []

    def select(self, table, params=None):
        self.selects.append({"table": table, "params": params})
        if table == "processos":
            return []
        return [self.row] if self.found else []


@pytest.fixture()
def client():
    return TestClient(app)


@pytest.fixture(autouse=True)
def _limpa_env_google(monkeypatch):
    """Ambiente limpo: sem credenciais e sem cache de token entre testes."""
    for var in GOOGLE_VARS:
        monkeypatch.delenv(var, raising=False)
    gdoc._token_cache["access_token"] = None
    gdoc._token_cache["expires_at"] = 0.0


@pytest.fixture()
def google_env(monkeypatch):
    for k, v in GOOGLE_ENV.items():
        monkeypatch.setenv(k, v)


def _fake_google_ok(calls):
    """Router httpx.post feliz: token → upload → permission."""

    def fake_post(url, params=None, headers=None, json=None, data=None,
                  content=None, timeout=None):
        calls.append({"url": url, "params": params, "headers": headers,
                      "json": json, "data": data, "content": content})
        if url == gdoc.GOOGLE_TOKEN_URL:
            return _FakeResponse({"access_token": "ya29.fresh", "expires_in": 3600})
        if url == gdoc.GOOGLE_DRIVE_UPLOAD_URL:
            return _FakeResponse({"id": "doc-123",
                                  "webViewLink": "https://docs.google.com/document/d/doc-123/edit"})
        if "/permissions" in url:
            return _FakeResponse({"id": "perm-1", "type": "anyone", "role": "writer"})
        raise AssertionError(f"URL inesperada: {url}")

    return fake_post


# ---------------------------------------------------------------------------
# Configuração e token OAuth
# ---------------------------------------------------------------------------


def test_configured_apenas_com_access_token(monkeypatch):
    monkeypatch.setenv("GOOGLE_OAUTH_ACCESS_TOKEN", "ya29.direto")
    assert gdoc.google_doc_export_configured()


def test_configured_com_trio_oauth(google_env):
    assert gdoc.google_doc_export_configured()


def test_not_configured_sem_env():
    assert not gdoc.google_doc_export_configured()


def test_not_configured_trio_incompleto(monkeypatch):
    monkeypatch.setenv("GOOGLE_OAUTH_CLIENT_ID", "cid")
    monkeypatch.setenv("GOOGLE_OAUTH_REFRESH_TOKEN", "rt")
    assert not gdoc.google_doc_export_configured()


def test_access_token_direto_sem_http(monkeypatch):
    monkeypatch.setenv("GOOGLE_OAUTH_ACCESS_TOKEN", "ya29.override")

    def boom(*a, **kw):
        raise AssertionError("não deveria chamar a rede")

    monkeypatch.setattr(gdoc.httpx, "post", boom)
    out = gdoc.get_access_token()
    assert out == {"ok": True, "access_token": "ya29.override"}


def test_access_token_refresh_flow(google_env, monkeypatch):
    calls = []
    monkeypatch.setattr(gdoc.httpx, "post", _fake_google_ok(calls))
    out = gdoc.get_access_token()
    assert out == {"ok": True, "access_token": "ya29.fresh"}
    assert calls[0]["url"] == gdoc.GOOGLE_TOKEN_URL
    assert calls[0]["data"]["grant_type"] == "refresh_token"
    assert calls[0]["data"]["refresh_token"] == GOOGLE_ENV["GOOGLE_OAUTH_REFRESH_TOKEN"]


def test_access_token_cache_evita_segundo_refresh(google_env, monkeypatch):
    calls = []
    monkeypatch.setattr(gdoc.httpx, "post", _fake_google_ok(calls))
    assert gdoc.get_access_token()["access_token"] == "ya29.fresh"
    assert gdoc.get_access_token()["access_token"] == "ya29.fresh"
    assert len([c for c in calls if c["url"] == gdoc.GOOGLE_TOKEN_URL]) == 1


def test_access_token_sem_credenciais_503():
    out = gdoc.get_access_token()
    assert out["ok"] is False and out["status"] == 503


def test_access_token_refresh_http_erro(google_env, monkeypatch):
    def fake_post(url, **kw):
        return _FakeResponse({"error": "invalid_grant"}, status=400,
                             text="invalid_grant")

    monkeypatch.setattr(gdoc.httpx, "post", fake_post)
    out = gdoc.get_access_token()
    assert out["ok"] is False and out["status"] == 400
    assert "invalid_grant" in out["erro"]


def test_access_token_refresh_falha_rede(google_env, monkeypatch):
    def boom(*a, **kw):
        raise ConnectionError("dns falhou")

    monkeypatch.setattr(gdoc.httpx, "post", boom)
    out = gdoc.get_access_token()
    assert out["ok"] is False and out["status"] == 502


# ---------------------------------------------------------------------------
# Upload multipart e permissão
# ---------------------------------------------------------------------------


def test_create_doc_multipart_shape(monkeypatch):
    calls = []
    monkeypatch.setattr(gdoc.httpx, "post", _fake_google_ok(calls))
    out = gdoc.create_google_doc_from_html("Título X", "<html><body>oi</body></html>", "ya29.x")
    assert out["ok"] and out["document_id"] == "doc-123"
    up = [c for c in calls if c["url"] == gdoc.GOOGLE_DRIVE_UPLOAD_URL][0]
    assert up["params"]["uploadType"] == "multipart"
    ctype = up["headers"]["Content-Type"]
    assert ctype.startswith("multipart/related; boundary=")
    boundary = ctype.split("boundary=")[1]
    body = up["content"].decode("utf-8")
    assert f"--{boundary}" in body
    meta = json.loads(body.split("application/json; charset=UTF-8")[1].split(boundary)[0].strip().rstrip("--"))
    assert meta == {"name": "Título X", "mimeType": "application/vnd.google-apps.document"}
    assert "<html><body>oi</body></html>" in body
    assert up["headers"]["Authorization"] == "Bearer ya29.x"


def test_create_doc_http_erro(monkeypatch):
    def fake_post(url, **kw):
        return _FakeResponse({"error": "forbidden"}, status=403, text="forbidden")

    monkeypatch.setattr(gdoc.httpx, "post", fake_post)
    out = gdoc.create_google_doc_from_html("t", "<html/>", "ya29.x")
    assert out["ok"] is False and out["status"] == 403


def test_share_anyone_writer_body(monkeypatch):
    calls = []
    monkeypatch.setattr(gdoc.httpx, "post", _fake_google_ok(calls))
    out = gdoc.share_anyone("doc-123", "ya29.x", role="writer")
    assert out["ok"]
    perm = [c for c in calls if "/permissions" in c["url"]][0]
    assert perm["url"] == f"{gdoc.GOOGLE_DRIVE_FILES_URL}/doc-123/permissions"
    assert perm["json"] == {"type": "anyone", "role": "writer"}


# ---------------------------------------------------------------------------
# Orquestração export_html_to_google_doc
# ---------------------------------------------------------------------------


def test_export_fluxo_completo_writer(google_env, monkeypatch):
    calls = []
    monkeypatch.setattr(gdoc.httpx, "post", _fake_google_ok(calls))
    out = gdoc.export_html_to_google_doc("Projeto Definitivo — X", "<html/>", share="anyone_writer")
    assert out["ok"] and out["document_id"] == "doc-123"
    assert out["share"] == "anyone_writer"
    assert out["edit_link"].endswith("/doc-123/edit")
    assert [c["url"] for c in calls] == [
        gdoc.GOOGLE_TOKEN_URL,
        gdoc.GOOGLE_DRIVE_UPLOAD_URL,
        f"{gdoc.GOOGLE_DRIVE_FILES_URL}/doc-123/permissions",
    ]


def test_export_reader_role(google_env, monkeypatch):
    calls = []
    monkeypatch.setattr(gdoc.httpx, "post", _fake_google_ok(calls))
    out = gdoc.export_html_to_google_doc("t", "<html/>", share="anyone_reader")
    assert out["ok"] and out["share"] == "anyone_reader"
    perm = [c for c in calls if "/permissions" in c["url"]][0]
    assert perm["json"]["role"] == "reader"


def test_export_restricted_pula_permissao(google_env, monkeypatch):
    calls = []
    monkeypatch.setattr(gdoc.httpx, "post", _fake_google_ok(calls))
    out = gdoc.export_html_to_google_doc("t", "<html/>", share="restricted")
    assert out["ok"] and out["share"] == "restricted"
    assert not [c for c in calls if "/permissions" in c["url"]]


def test_export_share_invalido(google_env):
    out = gdoc.export_html_to_google_doc("t", "<html/>", share="dominio_publico")
    assert out["ok"] is False and out["status"] == 422


def test_export_sem_credenciais_propaga_503():
    out = gdoc.export_html_to_google_doc("t", "<html/>")
    assert out["ok"] is False and out["status"] == 503


def test_export_default_share_e_restricted(google_env, monkeypatch):
    """AUD-CONF-04: sem ``share`` explícito o export NÃO concede permissão
    pública — o Doc fica restrito à conta Google da equipe (nenhuma chamada
    a /permissions)."""
    import inspect
    assert inspect.signature(gdoc.export_html_to_google_doc).parameters["share"].default == "restricted"
    calls = []
    monkeypatch.setattr(gdoc.httpx, "post", _fake_google_ok(calls))
    out = gdoc.export_html_to_google_doc("t", "<html/>")
    assert out["ok"] and out["share"] == "restricted"
    assert not [c for c in calls if "/permissions" in c["url"]]


def test_export_falha_permissao_retorna_doc_restrito(google_env, monkeypatch):
    def fake_post(url, **kw):
        if url == gdoc.GOOGLE_TOKEN_URL:
            return _FakeResponse({"access_token": "ya29.fresh", "expires_in": 3600})
        if url == gdoc.GOOGLE_DRIVE_UPLOAD_URL:
            return _FakeResponse({"id": "doc-9"})
        if "/permissions" in url:
            return _FakeResponse({"error": "policy"}, status=403, text="policy")
        raise AssertionError(url)

    monkeypatch.setattr(gdoc.httpx, "post", fake_post)
    out = gdoc.export_html_to_google_doc("t", "<html/>", share="anyone_writer")
    assert out["ok"] is True
    assert out["document_id"] == "doc-9"
    assert out["share"] == "restricted"
    assert "aviso" in out


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------


def test_endpoint_direto_503_sem_credenciais(client):
    resp = client.post("/projects/export/google-doc?kind=definitivo",
                       json={"inputs": {}})
    assert resp.status_code == 503


def test_endpoint_direto_200(google_env, monkeypatch, client):
    calls = []
    monkeypatch.setattr(gdoc.httpx, "post", _fake_google_ok(calls))
    resp = client.post("/projects/export/google-doc?kind=carta_consulta",
                       json={"inputs": {}})
    assert resp.status_code == 200
    data = resp.json()
    assert data["ok"] and data["document_id"] == "doc-123"
    assert data["kind"] == "carta_consulta"
    assert "Carta Consulta" in data["titulo"]
    # AUD-CONF-04: sem share explícito o endpoint defaulta a restricted —
    # nenhuma chamada a /permissions.
    assert data["share"] == "restricted"
    assert not [c for c in calls if "/permissions" in c["url"]]
    # Upload carrega o HTML oficial da Carta Consulta
    up = [c for c in calls if c["url"] == gdoc.GOOGLE_DRIVE_UPLOAD_URL][0]
    assert "Carta Consulta" in up["content"].decode("utf-8")


def test_endpoint_direto_anyone_writer_apenas_optin(google_env, monkeypatch, client):
    """``share=anyone_writer`` continua disponível, mas somente por opt-in
    explícito na query — nunca como default (AUD-CONF-04)."""
    calls = []
    monkeypatch.setattr(gdoc.httpx, "post", _fake_google_ok(calls))
    resp = client.post("/projects/export/google-doc?share=anyone_writer",
                       json={"inputs": {}})
    assert resp.status_code == 200
    data = resp.json()
    assert data["ok"] and data["share"] == "anyone_writer"
    perm = [c for c in calls if "/permissions" in c["url"]][0]
    assert perm["json"] == {"type": "anyone", "role": "writer"}


def test_endpoint_direto_valida_kind_e_share(client):
    assert client.post("/projects/export/google-doc?kind=foo",
                       json={"inputs": {}}).status_code == 422
    assert client.post("/projects/export/google-doc?share=world",
                       json={"inputs": {}}).status_code == 422


def test_endpoint_direto_inputs_invalidos_422(google_env, client):
    resp = client.post("/projects/export/google-doc",
                       json={"inputs": {"campo_inexistente": 1}})
    assert resp.status_code == 422


def test_endpoint_persistido_503_sem_db(monkeypatch, client):
    monkeypatch.setattr("src.api.db.get_client", lambda: None)
    resp = client.post(f"/projects/{PROJECT_ID}/export/google-doc")
    assert resp.status_code == 503


def test_endpoint_persistido_404_sem_projeto(monkeypatch, client):
    fake = FakeSupabase(found=False)
    monkeypatch.setattr("src.api.db.get_client", lambda: fake)
    resp = client.post(f"/projects/{PROJECT_ID}/export/google-doc")
    assert resp.status_code == 404


def test_endpoint_persistido_200(google_env, monkeypatch, client):
    calls = []
    monkeypatch.setattr(gdoc.httpx, "post", _fake_google_ok(calls))
    fake = FakeSupabase()
    monkeypatch.setattr("src.api.db.get_client", lambda: fake)
    resp = client.post(f"/projects/{PROJECT_ID}/export/google-doc?kind=definitivo")
    assert resp.status_code == 200
    data = resp.json()
    assert data["ok"] and data["document_id"] == "doc-123"
    assert data["kind"] == "definitivo"
    assert data["project_id"] == PROJECT_ID
    assert PROJECT_ID[:8] in data["titulo"]
    # AUD-CONF-04: default restricted — sem chamada a /permissions.
    assert data["share"] == "restricted"
    assert not [c for c in calls if "/permissions" in c["url"]]
    up = [c for c in calls if c["url"] == gdoc.GOOGLE_DRIVE_UPLOAD_URL][0]
    assert "Projeto Definitivo" in up["content"].decode("utf-8")


def test_endpoint_persistido_propaga_erro_google(google_env, monkeypatch, client):
    def fake_post(url, **kw):
        if url == gdoc.GOOGLE_TOKEN_URL:
            return _FakeResponse({"access_token": "ya29.fresh", "expires_in": 3600})
        return _FakeResponse({"error": "quota"}, status=429, text="quota")

    monkeypatch.setattr(gdoc.httpx, "post", fake_post)
    monkeypatch.setattr("src.api.db.get_client", lambda: FakeSupabase())
    resp = client.post(f"/projects/{PROJECT_ID}/export/google-doc")
    assert resp.status_code == 429
