"""Testes do contrato "manual sem artefatos nem links quebrados" — UXF-2.

Auditoria UX de produção (docs/vault/23_AUDITORIA_UX_PRODUCAO.md, bugs
críticos 2 e 3):

1. **Link quebrado**: o manual linkava ``./vault/INDEX_VAULT.md``, que
   resolvia para ``/vault/INDEX_VAULT.md`` — rota inexistente, retornando
   JSON ``{"detail":"Not Found"}``. O vault é documentação interna do
   repositório (privado); a correção foi remover o ``href`` mantendo a
   menção textual, em vez de expor docs internos publicamente.
2. **Separadores literais**: a conversão markdown→HTML do ebook gerou
   ``<p>---</p>`` literais no lugar de ``<hr>``. Agora são
   ``<hr class="sep">`` (semântico, oculto — a régua dourada do ``h2``
   já é o separador visual das seções).

Se alguém recolocar link para ``/vault/*``, reintroduzir ``---`` literal
no corpo do manual ou tornar ``hr.sep`` visível duplicando a linha do
``h2``, este teste quebra.
"""

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.api import app

STATIC_MANUAL = Path(__file__).resolve().parents[1] / "src" / "static_manual.html"


@pytest.fixture(scope="module")
def html() -> str:
    return STATIC_MANUAL.read_text(encoding="utf-8")


@pytest.fixture()
def client():
    return TestClient(app)


# ---------------------------------------------------------------------------
# Bug 1 — link quebrado para /vault/INDEX_VAULT.md
# ---------------------------------------------------------------------------


def test_manual_nao_linka_para_vault(html):
    assert "vault/" not in html, (
        "manual voltou a referenciar caminho /vault/* — rota inexistente "
        "em produção retorna JSON 404"
    )
    assert "INDEX_VAULT" not in html


def test_manual_mantem_mencao_textual_ao_vault(html):
    # A informação não sumiu — só o href quebrado foi removido.
    assert html.count("Vault de Conhecimento") >= 2


def test_endpoint_manual_sem_link_vault(client):
    resp = client.get("/manual")
    assert resp.status_code == 200
    body = resp.text
    assert not re.search(r'href="[^"]*vault/', body), (
        "endpoint /manual ainda serve âncora para /vault/* (404)"
    )


# ---------------------------------------------------------------------------
# Bug 2 — separadores '---' literais
# ---------------------------------------------------------------------------


def test_manual_sem_separadores_md_literais(html):
    assert "<p>---</p>" not in html
    assert not re.search(r">---<", html), (
        "manual voltou a exibir '---' literal — separador markdown não "
        "convertido na geração do HTML"
    )


def test_separadores_sao_hr_semantico_oculto(html):
    # Cada '---' do ebook virou <hr class="sep"> (10 seções + rodapé).
    assert html.count('<hr class="sep">') >= 10
    # Ocultos: a régua visual das seções é o border-top dourado do h2 —
    # hr visível criaria linha dupla.
    assert re.search(r"hr\.sep\s*\{\s*display:\s*none", html)


def test_estrutura_do_manual_preservada(html):
    # Remover os <p>---</p> não pode ter comido conteúdo: 10 seções h2
    # numeradas + subtítulo, tabelas e rodapé seguem presentes.
    for n in range(1, 11):
        assert re.search(rf"<h2>{n}\.", html), f"seção {n} do manual sumiu"
    assert html.count("<table") >= 2
    assert "Voltar para a plataforma" in html


def test_endpoint_manual_renderiza_limpo(client):
    resp = client.get("/manual")
    assert resp.status_code == 200
    assert "<p>---</p>" not in resp.text
    assert ">---<" not in resp.text
    # Links restantes são válidos (home e produção) — nada de âncora morta.
    for href in re.findall(r'href="([^"]+)"', resp.text):
        assert href == "/" or href.startswith("https://"), (
            f"href suspeito no manual: {href}"
        )
