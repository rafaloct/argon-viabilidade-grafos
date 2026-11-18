"""Testes do contrato "produto separado de infra" — UXF-3.

Auditoria UX de produção (docs/vault/23_AUDITORIA_UX_PRODUCAO.md, bug
crítico 4): a barra do Modo Técnico expunha botões de infraestrutura
(Swagger ``/docs``, ReDoc ``/redoc``, ``/health``) e a documentação
OpenAPI ficava pública em produção — catálogo completo das rotas
operacionais (webhooks n8n, exports, coleta WhatsApp) aberto a qualquer
visitante.

Contrato desta tarefa:

1. **UI**: ``src/static_index.html`` não linka ``/docs``, ``/redoc`` nem
   ``/health`` — a superfície do produto não aponta para endpoints de
   infraestrutura.
2. **API (fail-closed)**: sem ``EXPOSE_API_DOCS`` truthy no ambiente,
   ``/docs``, ``/redoc``, ``/openapi.json`` e ``/docs/oauth2-redirect``
   respondem 404 indistinguível de rota inexistente. Staging liga a flag
   no env Dokploy; produção fica sem.
3. **/health permanece aberto**: é usado pelo HEALTHCHECK do Dockerfile
   e pela verificação de deploy do protocolo — nunca entra no gate.

Se alguém recolocar link de infra na UI, remover o gate do middleware
ou derrubar o ``/health``, este teste quebra.
"""

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.api import _api_docs_enabled, app

STATIC_INDEX = Path(__file__).resolve().parents[1] / "src" / "static_index.html"

DOCS_PATHS = ("/docs", "/redoc", "/openapi.json", "/docs/oauth2-redirect")


@pytest.fixture(scope="module")
def html() -> str:
    return STATIC_INDEX.read_text(encoding="utf-8")


@pytest.fixture()
def client():
    return TestClient(app)


@pytest.fixture(autouse=True)
def _sem_flag_docs(monkeypatch):
    # Garante estado fail-closed mesmo se o ambiente de dev tiver a flag.
    monkeypatch.delenv("EXPOSE_API_DOCS", raising=False)


# ---------------------------------------------------------------------------
# 1. UI — barra do Modo Técnico sem botões de infra
# ---------------------------------------------------------------------------


def test_static_index_sem_links_de_infra(html):
    for path in ('href="/docs"', 'href="/redoc"', 'href="/health"'):
        assert path not in html, (
            f"static_index voltou a linkar {path} — botão de infra "
            "na superfície do produto (UXF-3)"
        )


def test_static_index_sem_mencao_swagger_redoc(html):
    assert "Swagger" not in html
    assert "ReDoc" not in html


def test_home_nao_expoe_docs(client):
    resp = client.get("/")
    assert resp.status_code == 200
    assert not re.search(r'href="/(docs|redoc|health)"', resp.text)


# ---------------------------------------------------------------------------
# 2. API — gate fail-closed dos endpoints de documentação
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("path", DOCS_PATHS)
def test_docs_404_sem_flag(client, path):
    resp = client.get(path)
    assert resp.status_code == 404
    # Mesma assinatura do 404 padrão do FastAPI — não revela que a rota
    # existe mas está bloqueada.
    assert resp.json() == {"detail": "Not Found"}


@pytest.mark.parametrize("flag", ["true", "1", "yes", "on", "TRUE"])
def test_docs_liberados_com_flag(client, monkeypatch, flag):
    monkeypatch.setenv("EXPOSE_API_DOCS", flag)
    assert _api_docs_enabled() is True
    resp = client.get("/docs")
    assert resp.status_code == 200
    assert "swagger" in resp.text.lower()


@pytest.mark.parametrize("flag", ["", "false", "0", "no", "off", "sim"])
def test_docs_bloqueados_flag_nao_truthy(client, monkeypatch, flag):
    monkeypatch.setenv("EXPOSE_API_DOCS", flag)
    assert _api_docs_enabled() is False
    assert client.get("/docs").status_code == 404


def test_openapi_json_liberado_com_flag(client, monkeypatch):
    monkeypatch.setenv("EXPOSE_API_DOCS", "true")
    resp = client.get("/openapi.json")
    assert resp.status_code == 200
    assert resp.json()["info"]["title"].startswith("Desenvolve TO")


def test_redoc_liberado_com_flag(client, monkeypatch):
    monkeypatch.setenv("EXPOSE_API_DOCS", "true")
    assert client.get("/redoc").status_code == 200


# ---------------------------------------------------------------------------
# 3. /health nunca entra no gate (HEALTHCHECK Docker + verificação de deploy)
# ---------------------------------------------------------------------------


def test_health_aberto_sem_flag(client):
    assert client.get("/health").status_code == 200


def test_health_aberto_com_flag(client, monkeypatch):
    monkeypatch.setenv("EXPOSE_API_DOCS", "true")
    assert client.get("/health").status_code == 200


def test_health_parity_aberto_sem_flag(client):
    # /health/parity compartilha o prefixo mas não é rota de docs.
    assert client.get("/health/parity").status_code == 200
