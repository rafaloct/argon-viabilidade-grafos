"""Nenhum segredo ou dado pessoal chega à saída do log. Valores todos inventados."""

import io
import logging

import pytest

from src import log_seguro

SEGREDOS = {
    "Authorization: Bearer abcdef1234567890": "abcdef1234567890",
    "GET https://x.gov.br/api?api_key=QWERTY987&uf=TO": "QWERTY987",
    "chave-api-dados: 0f1e2d3c4b5a": "0f1e2d3c4b5a",
    "{'client_secret': 'nao-pode-sair'}": "nao-pode-sair",
    "postgres://usuario:minhasenha@host/db": "minhasenha",
    "jwt eyJhbGciOiJIUzI1NiJ9.eyJyb2xlIjoieCJ9.assinatura123": "assinatura123",
    "sb_secret_abcdefghijklmnop": "abcdefghijklmnop",
    "cliente CPF 529.982.247-25 ok": "529.982.247-25",
    "fulano@exemplo.com.br pediu": "fulano@exemplo",
    "de 5563999990000@s.whatsapp.net": "5563999990000",
    "contexto phone=63999990000": "63999990000",
    "pedido de 203.0.113.7 negado": "203.0.113.7",
}


@pytest.fixture
def saida():
    log_seguro.instalar()
    destino, h = io.StringIO(), None
    h = logging.StreamHandler(destino)
    raiz = logging.getLogger()
    nivel = raiz.level
    raiz.addHandler(h)
    raiz.setLevel(logging.INFO)
    yield destino
    raiz.removeHandler(h)
    raiz.setLevel(nivel)


@pytest.mark.parametrize("texto,proibido", SEGREDOS.items())
def test_mensagem_argumento_e_excecao_saem_limpos(saida, texto, proibido):
    log = logging.getLogger("biblioteca.qualquer")
    log.info(texto.replace("%", "%%"))
    log.info("dado: %s", texto)
    try:
        raise RuntimeError(texto)
    except RuntimeError:
        log.exception("falhou")
    assert proibido not in saida.getvalue()
    assert "RuntimeError" in saida.getvalue() and "removid" in saida.getvalue()


@pytest.mark.parametrize("texto", [
    "wa inbound ok — project_id=7f3c1a52-9b1e-4c55-8a51-0d5a6b7c8d9e parsed=3",
    "feed warm-up concluído em 12.3s — 214 itens (transferegov=ok)",
    "município 1721000, 277423.627 km², data 2026-12-27T02:00:00+00:00",
    "Uvicorn running on http://0.0.0.0:8000", "tokens=1532 custo=0.02",
])
def test_mensagem_comum_nao_muda(texto):
    assert log_seguro.limpar(texto) == texto


def test_registro_de_acesso_guarda_ip_e_caminho_mas_nao_a_consulta():
    r = log_seguro._registro("uvicorn.access", logging.INFO, "x", 1, '%s - "%s %s HTTP/%s" %d',
                             ("203.0.113.7:5000", "GET", "/projects/context-by-phone?phone=63999990000&x=1", "1.1", 200), None)
    assert r.getMessage() == '203.0.113.7:5000 - "GET /projects/context-by-phone?[removido] HTTP/1.1" 200'


def test_se_a_limpeza_quebra_o_texto_cru_nao_sai(monkeypatch):
    monkeypatch.setattr(log_seguro, "limpar", lambda t: 1 / 0)
    r = log_seguro._registro("x", logging.INFO, "x", 1, "senha=abc", (), None)
    assert "abc" not in r.getMessage()
