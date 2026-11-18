"""Testes do contrato "nenhuma aba visível fica vazia" — UXF-1.

Auditoria UX de produção (docs/vault/23_AUDITORIA_UX_PRODUCAO.md, bug
crítico 1): as abas ``Painel da Planilha (14 Abas K-Dense)`` e ``Grafo DAG
(Cytoscape)`` do Modo Técnico renderizavam só cabeçalho/filtros com o
canvas em branco.

Causas e o que este arquivo trava:

1. **Grafo DAG**: ``switchTab('grafo')`` nunca disparava o renderer — o
   ``#cy`` ficava vazio até o usuário adivinhar o botão "Visão Executiva".
   Agora ``switchTab`` chama ``ensureGraphTabRendered()``, que renderiza
   na 1ª abertura e re-renderiza quando os inputs mudam (cache zerado em
   ``evaluateProject``), sem refazer fetch quando nada mudou.
2. **Painel da Planilha**: ``loadSheetSections()`` engolia qualquer falha
   em ``console.error`` — grids vazios para sempre. Agora há estado
   visível de carregando, erro com botão "Tentar novamente" e estado
   vazio honesto em ``#sheetTabStatus``.
3. **Erro do grafo**: o catch do ``renderGraphView`` ganhou retry visível
   e zera ``cyInstance``/``graphDataCache`` para a próxima tentativa
   refazer o fetch em vez de reutilizar dados ruins.

Se alguém remover o auto-render da aba do grafo, os estados visíveis da
aba da planilha ou os botões de retry, este teste quebra.
"""

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.api import app

STATIC_INDEX = Path(__file__).resolve().parents[1] / "src" / "static_index.html"


@pytest.fixture(autouse=True)
def _no_supabase_key(monkeypatch):
    monkeypatch.delenv("SUPABASE_KEY", raising=False)


@pytest.fixture(scope="module")
def html() -> str:
    return STATIC_INDEX.read_text(encoding="utf-8")


@pytest.fixture()
def client():
    return TestClient(app)


def _fn_body(html: str, name: str) -> str:
    """Extrai o corpo aproximado de ``function name(...) { ... }``."""
    m = re.search(rf"function {name}\s*\([^)]*\)\s*\{{", html)
    assert m, f"função {name} não encontrada no static_index.html"
    start = m.end()
    depth, i = 1, start
    while i < len(html) and depth:
        if html[i] == "{":
            depth += 1
        elif html[i] == "}":
            depth -= 1
        i += 1
    return html[start : i - 1]


# ---------------------------------------------------------------------------
# Aba Grafo DAG — nunca abre em branco
# ---------------------------------------------------------------------------


def test_switch_tab_dispara_render_do_grafo(html):
    body = _fn_body(html, "switchTab")
    assert re.search(r"name\s*===\s*'grafo'", body), (
        "switchTab não trata a aba 'grafo' — o #cy volta a abrir em branco"
    )
    assert "ensureGraphTabRendered" in body


def test_ensure_graph_tab_rendered_com_guardas(html):
    body = _fn_body(html, "ensureGraphTabRendered")
    # Guarda de cache: revisita sem mudança de inputs não refaz o fetch.
    assert "cyInstance" in body and "graphDataCache" in body
    # Guarda de concorrência: cliques rápidos na aba não disparam 2 POSTs.
    assert "_graphRendering" in body
    assert "renderGraphView(graphViewMode)" in body


def test_view_in_cytoscape_sem_fetch_duplicado(html):
    body = _fn_body(html, "viewInCytoscape")
    assert "switchTab('grafo')" in body
    # O fluxo antigo chamava switchTab + loadCytoscapeGraph, o que com o
    # auto-render da aba geraria POST /projects/graph duplicado.
    assert "loadCytoscapeGraph" not in body
    assert "loadCytoscapeGraph" not in html


def test_erro_do_grafo_tem_retry_e_invalida_cache(html):
    body = _fn_body(html, "renderGraphView")
    assert "Tentar novamente" in body
    assert "renderGraphView(graphViewMode)" in body
    # No catch: zera instância e cache para o retry refazer o fetch.
    catch = body.split("catch (e)", 1)[1]
    assert "cyInstance = null" in catch
    assert "graphDataCache = null" in catch


# ---------------------------------------------------------------------------
# Aba Painel da Planilha — estados visíveis, nunca grids vazios
# ---------------------------------------------------------------------------


def test_planilha_tem_elemento_de_status(html):
    assert 'id="sheetTabStatus"' in html
    m = re.search(r'id="sheetTabStatus"[^>]*role="status"', html)
    assert m, "sheetTabStatus precisa de role=status para acessibilidade"


def test_load_sheet_sections_mostra_carregando(html):
    body = _fn_body(html, "loadSheetSections")
    assert "sheetTabStatus" in body
    assert "Carregando" in body


def test_load_sheet_sections_erro_visivel_com_retry(html):
    body = _fn_body(html, "loadSheetSections")
    assert "catch (e)" in body
    assert "Não foi possível carregar" in body
    # Retry força novo fetch (force=True ignora o cache).
    assert "loadSheetSections(true)" in body
    assert "Tentar novamente" in body


def test_load_sheet_sections_estado_vazio_honesto(html):
    body = _fn_body(html, "loadSheetSections")
    # API sem seções → mensagem honesta em vez de grids vazios.
    assert re.search(r"secoes\.length\s*===\s*0", body)
    assert "ainda não tem seções" in body


def test_abas_do_modo_tecnico_existem(html):
    assert "switchTab('planilha')" in html
    assert "switchTab('grafo')" in html
    assert 'id="tab-planilha"' in html
    assert 'id="tab-grafo"' in html
    assert 'id="anchorCardsGrid"' in html
    assert 'id="sectionPills"' in html
    assert 'id="cy"' in html


# ---------------------------------------------------------------------------
# Contrato dos endpoints que alimentam as duas abas
# ---------------------------------------------------------------------------


def test_endpoint_sheet_sections_alimenta_aba(client):
    resp = client.get("/sheet-sections")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["secoes"]) == 14
    assert data["celulas_ancora"], "sem âncoras o grid de células fica vazio"


def test_endpoint_graph_alimenta_aba(client):
    resp = client.post("/projects/graph", json={"inputs": {}})
    assert resp.status_code == 200
    data = resp.json()
    assert data["graph"]["nodes"], "sem nós o canvas do grafo fica vazio"
    assert data["graph"]["edges"]
