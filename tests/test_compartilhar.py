"""Título e cartão das páginas servidas. Sem rede; build do app inventado."""

import re

import pytest
from fastapi.testclient import TestClient

from src import compartilhar as C
from src.api import app

cliente = TestClient(app)


@pytest.fixture(autouse=True)
def app_web(tmp_path, monkeypatch):
    (tmp_path / "index.html").write_text(
        '<!DOCTYPE html><html><head><base href="/flutter/"><meta name="description" content="antiga">'
        "<title>Antigo</title></head><body><script src=\"flutter_bootstrap.js\"></script></body></html>", encoding="utf-8")
    monkeypatch.setenv("FLUTTER_WEB_DIR", str(tmp_path))


def cartao(caminho, **params):
    r = cliente.get(caminho, params=params)
    assert r.status_code == 200
    topo = r.text.split("</head>")[0]
    m = dict(re.findall(r'<meta (?:property|name)="([^"]+)" content="([^"]*)">', topo))
    return re.findall(r"<title>(.*?)</title>", topo), m, r.text


def test_inicio_tem_um_titulo_uma_descricao_e_cartao_completo():
    titulos, m, texto = cartao("/")
    assert titulos == [C.INICIO[0]] == [m["og:title"]]
    assert texto.count('name="description"') == 1 and "antiga" not in texto
    assert m["description"] == m["og:description"] and m["og:url"] == C.ENDERECO + "/"
    assert m["og:image"].startswith("https://") and m["twitter:card"] == "summary_large_image"
    assert 'base href="/flutter/v-' in texto and "flutter_bootstrap.js" in texto


@pytest.mark.parametrize("pedido", ["São Valério", "sao valerio", "SAO VALERIO"])
def test_link_de_municipio_leva_o_nome_oficial(pedido):
    titulos, m, _ = cartao("/", aba="municipios", municipio=pedido)
    assert titulos == ["São Valério (TO): emendas, programas e dados oficiais"]
    assert m["og:url"] == C.ENDERECO + "/?aba=municipios&amp;municipio=S%C3%A3o+Val%C3%A9rio"


def test_apostrofo_e_todos_os_139_municipios():
    titulos, _, _ = cartao("/", municipio="Pau D'Arco")
    assert titulos[0].startswith("Pau D&#x27;Arco (TO)")
    nomes = list(C._municipios().values())
    assert len(nomes) == 139 and all(C.do_municipio(n)[0].startswith(n) for n in nomes)


@pytest.mark.parametrize("ruim", ["Atlântida", '"><script>alert(1)</script>', "x" * 5000, " "])
def test_endereco_estranho_mostra_o_cartao_geral_e_nao_entra_no_html(ruim):
    titulos, _, texto = cartao("/", municipio=ruim)
    assert titulos == [C.INICIO[0]] and "alert(1)" not in texto and "x" * 100 not in texto


def test_dominio_do_pedido_nao_muda_o_cartao():
    r = cliente.get("/", headers={"host": "outro.exemplo", "x-forwarded-host": "outro.exemplo"})
    assert "outro.exemplo" not in r.text and C.ENDERECO in r.text


def test_equipe_tem_cartao_e_continua_inteira():
    titulos, m, texto = cartao("/equipe")
    assert titulos == [C.EQUIPE[0]] and m["og:url"] == C.ENDERECO + "/equipe"
    assert "maplibre-gl.js" in texto and "{{APP_VERSION}}" not in texto


def test_imagem_existe_no_tamanho_declarado():
    r = cliente.get("/static/compartilhar.jpg")
    assert r.status_code == 200 and r.headers["content-type"] == "image/jpeg" and len(r.content) < 300_000
    b, i = r.content, 2   # lê a largura e a altura no próprio JPEG
    while b[i + 1] not in (0xC0, 0xC2):
        i += 2 + int.from_bytes(b[i + 2:i + 4])
    assert (int.from_bytes(b[i + 7:i + 9]), int.from_bytes(b[i + 5:i + 7])) == (C.IMAGEM_LARGURA, C.IMAGEM_ALTURA)


def test_pagina_sem_titulo_fica_como_esta():
    assert C.aplicar("<html><head></head></html>", "t", "d") == "<html><head></head></html>"
