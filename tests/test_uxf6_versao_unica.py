"""Testes do contrato "versão única" — UXF-6.

Auditoria UX de produção (docs/vault/23_AUDITORIA_UX_PRODUCAO.md): três
superfícies exibiam números de versão divergentes — barra da UI ``v1.9.0``,
manual ``1.27`` e Swagger/``/health`` ``1.29.0``. A fonte única de verdade é
``src.__version__`` (``src/__init__.py``); os HTMLs carregam o placeholder
``{{APP_VERSION}}``, substituído em runtime por ``api._render_version`` ao
servir ``/`` e ``/manual``.

Se alguém voltar a hardcodar versão nos estáticos, remover o placeholder ou
divergir a versão exposta pela API, este teste quebra.
"""

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import src
from src.api import app

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
STATIC_INDEX = SRC_DIR / "static_index.html"
STATIC_MANUAL = SRC_DIR / "static_manual.html"


@pytest.fixture(scope="module")
def client():
    return TestClient(app)


# ---------------------------------------------------------------------------
# 1. Fonte única de verdade
# ---------------------------------------------------------------------------


def test_fonte_unica_e_semver():
    assert re.fullmatch(r"\d+\.\d+\.\d+", src.__version__)


def test_openapi_usa_versao_canonica():
    assert app.version == src.__version__


def test_health_expoe_versao_canonica(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["version"] == src.__version__


# ---------------------------------------------------------------------------
# 2. Superfícies servidas refletem a versão canônica
# ---------------------------------------------------------------------------


def test_barra_da_ui_serve_versao_canonica(client):
    resp = client.get("/")
    assert resp.status_code == 200
    assert f"(v{src.__version__})" in resp.text
    assert "{{APP_VERSION}}" not in resp.text
    assert "v1.9.0" not in resp.text


def test_manual_serve_versao_canonica(client):
    resp = client.get("/manual")
    assert resp.status_code == 200
    assert f"Versão:</strong> {src.__version__}" in resp.text
    assert "{{APP_VERSION}}" not in resp.text


def test_openapi_json_serve_versao_canonica(client, monkeypatch):
    monkeypatch.setenv("EXPOSE_API_DOCS", "1")
    resp = client.get("/openapi.json")
    assert resp.status_code == 200
    assert resp.json()["info"]["version"] == src.__version__


# ---------------------------------------------------------------------------
# 3. Guard: estáticos usam o placeholder — nunca versão hardcoded
# ---------------------------------------------------------------------------


def test_estaticos_usam_placeholder_sem_hardcode():
    for path in (STATIC_INDEX, STATIC_MANUAL):
        html = path.read_text(encoding="utf-8")
        assert "{{APP_VERSION}}" in html, (
            f"{path.name} perdeu o placeholder — _render_version não tem "
            "mais onde injetar a versão canônica"
        )
        assert not re.search(r"v\d+\.\d+\.\d+", html), (
            f"{path.name} tem versão semver hardcoded — usar "
            "{{{{APP_VERSION}}}} (UXF-6)"
        )
