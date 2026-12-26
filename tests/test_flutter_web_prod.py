"""Flutter web na raiz sem perder API/login/processos (caminho natural).

Build sintético em tmp: nenhum dado real, nenhuma rede.
"""

import pytest
from fastapi.testclient import TestClient

from src.api import app


@pytest.fixture()
def flutter_dir(tmp_path, monkeypatch):
    (tmp_path / "index.html").write_text(
        '<!DOCTYPE html><html><head><base href="/flutter/">'
        "<title>Desenvolve TO — Viabilidade FNO</title></head>"
        '<body><script src="flutter_bootstrap.js" async></script></body></html>',
        encoding="utf-8",
    )
    (tmp_path / "flutter_bootstrap.js").write_text("// bootstrap", encoding="utf-8")
    (tmp_path / "main.dart.js").write_text("// app", encoding="utf-8")
    monkeypatch.setenv("FLUTTER_WEB_DIR", str(tmp_path))
    return tmp_path


@pytest.fixture()
def client():
    return TestClient(app)


def test_raiz_serve_flutter_quando_build_presente(client, flutter_dir):
    res = client.get("/")
    assert res.status_code == 200
    assert "Viabilidade FNO" in res.text
    assert 'base href="/flutter/"' in res.text


def test_equipe_preserva_interface_completa(client, flutter_dir):
    for rota in ("/equipe", "/legado"):
        res = client.get(rota)
        assert res.status_code == 200
        assert "Desenvolve TO — Argon Viabilidade" in res.text


def test_assets_flutter_e_traversal_bloqueado(client, flutter_dir):
    res = client.get("/flutter/flutter_bootstrap.js")
    assert res.status_code == 200
    assert "javascript" in res.headers["content-type"]
    assert client.get("/flutter/nao-existe.js").status_code == 404
    assert client.get("/flutter/%2e%2e/src/api.py").status_code == 404


def test_api_preservada_com_flutter_na_raiz(client, flutter_dir, monkeypatch):
    # Chave sintética só para o client existir; sem Bearer, auth nega (401)
    # antes de qualquer rede. Sem chave, o fail-closed seria 503.
    monkeypatch.setenv("SUPABASE_KEY", "sintetica-teste")
    assert client.get("/health").status_code == 200
    # Sem login: proposals/processos/intake continuam fechados.
    assert client.get("/proposals").status_code == 401
    assert client.get("/processos").status_code == 401
    assert client.post("/intake", json={}).status_code == 401


def test_raiz_fallback_legado_sem_build(client, tmp_path, monkeypatch):
    monkeypatch.setenv("FLUTTER_WEB_DIR", str(tmp_path / "ausente"))
    res = client.get("/")
    assert res.status_code == 200
    assert "Desenvolve TO — Argon Viabilidade" in res.text
