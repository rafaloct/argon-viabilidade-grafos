"""Flutter web na raiz sem perder API/login/processos (caminho natural).

Build sintético em tmp: nenhum dado real, nenhuma rede.
"""

import os
import re
from pathlib import Path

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
    assert "flutter_bootstrap.js" in res.text
    assert 'base href="/flutter/v-' in res.text


def _endereco(client):
    return re.search(r'base href="(/flutter/v-[0-9a-f]{16}/)"', client.get("/").text)[1]


def test_cada_build_tem_endereco_proprio_e_o_antigo_nao_fica_guardado(
    client, flutter_dir
):
    """Fonte e código antigos ficavam no navegador e na CDN depois do deploy."""
    fonte = flutter_dir / "assets" / "icones.otf"
    fonte.parent.mkdir()
    fonte.write_bytes(b"antiga")
    os.utime(flutter_dir / "index.html", ns=(1, 1))
    antigo = _endereco(client)
    assert _endereco(client) == antigo
    res = client.get(antigo + "assets/icones.otf")
    assert res.content == b"antiga"
    assert "immutable" in res.headers["cache-control"]

    fonte.write_bytes(b"nova")
    os.utime(flutter_dir / "index.html", ns=(2, 2))
    novo = _endereco(client)
    assert novo != antigo
    assert client.get(novo + "assets/icones.otf").content == b"nova"
    # Página aberta antes do deploy continua funcionando, sem guardar nada.
    res = client.get(antigo + "assets/icones.otf")
    assert res.status_code == 200
    assert res.headers["cache-control"] == "no-store"


def test_motor_grafico_guarda_o_endereco_entre_publicacoes(client, flutter_dir):
    """Dois megabytes que não mudam: só o Flutter novo faz baixar de novo."""
    assert "motor-grafico" not in client.get("/").text  # build sem CanvasKit usa o padrão
    motor = flutter_dir / "canvaskit" / "chromium" / "canvaskit.wasm"
    motor.parent.mkdir(parents=True)
    motor.write_bytes(b"motor 1")
    os.utime(flutter_dir / "index.html", ns=(1, 1))

    def _motor():
        return re.search(r'name="motor-grafico" content="(/flutter/motor-[0-9a-f]{16}/)"', client.get("/").text)[1]

    antes, pagina = _motor(), _endereco(client)
    res = client.get(antes + "chromium/canvaskit.wasm")
    assert res.content == b"motor 1" and res.headers["content-type"] == "application/wasm"
    assert "immutable" in res.headers["cache-control"]

    (flutter_dir / "main.dart.js").write_text("// app novo", encoding="utf-8")
    os.utime(flutter_dir / "index.html", ns=(2, 2))
    assert _endereco(client) != pagina and _motor() == antes

    motor.write_bytes(b"motor 2")
    os.utime(flutter_dir / "index.html", ns=(3, 3))
    assert _motor() != antes
    assert client.get(antes + "chromium/canvaskit.wasm").headers["cache-control"] == "no-store"
    # O endereço do motor só abre a pasta dele.
    assert client.get(_motor() + "main.dart.js").status_code == 404
    assert client.get(_motor() + "%2e%2e/main.dart.js").status_code == 404


def test_tela_de_abertura_some_no_primeiro_quadro():
    web = Path(__file__).resolve().parents[1] / "apps" / "desenvolve_to_flutter" / "web"
    pagina = (web / "index.html").read_text(encoding="utf-8")
    assert 'id="abertura" role="status"' in pagina and "flutter-first-frame" in pagina
    assert "prefers-reduced-motion" in pagina and "<noscript>" in pagina
    bootstrap = (web / "flutter_bootstrap.js").read_text(encoding="utf-8")
    assert "{{flutter_js}}" in bootstrap and "{{flutter_build_config}}" in bootstrap and "canvasKitBaseUrl" in bootstrap


def test_endereco_com_versao_nao_abre_caminho_fora_do_build(client, flutter_dir):
    base = _endereco(client)
    assert client.get(base + "%2e%2e/src/api.py").status_code == 404
    assert client.get(base + "%2e%2e/%2e%2e/etc/passwd").status_code == 404
    assert client.get(base).status_code == 404


def test_equipe_preserva_interface_completa(client, flutter_dir):
    for rota in ("/equipe", "/legado"):
        res = client.get(rota)
        assert res.status_code == 200
        assert "— Argon Viabilidade</span></h1>" in res.text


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
    assert "— Argon Viabilidade</span></h1>" in res.text
