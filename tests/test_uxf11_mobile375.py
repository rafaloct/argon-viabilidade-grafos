"""Testes do contrato "mobile 375px sem overflow de página" — UXF-11.

Auditoria mobile executada com navegador real (Chromium headless, viewport
375×812) sobre a Trilha do Produtor (Etapas 1–4), o Modo Técnico (11 abas)
e o ``/manual``. Achados medidos (``document.scrollingElement.scrollWidth``):

1. **``#tblTrilhaItens`` (Etapa 3, "detalhar item a item")** — scrollWidth=378.
   ``.disc-table`` (width:100% + selects com largura intrínseca do texto da
   opção) estoura a ``.disc-panel`` em ~25 px.
2. **Tornado com dados** — scrollWidth=471. ``.tornado-bar-container`` é flex
   sem wrap: label ``flex: 0 0 260px`` + barra + valor ``flex: 0 0 120px``
   ≈ 392 px > ~319 px úteis do painel.
3. **Monte Carlo com dados** — scrollWidth=1006. ``.hist-container`` sem
   scroll; labels de faixa (``-R$ 11.220.800,44``) forçam cada coluna a ~88 px.
4. **``/manual``** — scrollWidth=418. As ``<table>`` geradas do ebook
   (casos-base, indicadores) têm conteúdo mínimo maior que o viewport.

Falso positivo documentado: ``.step-item`` dentro de ``.stepper-bar``
(``overflow-x: auto``) rola por design — scrollWidth da página segue 375.

Contrato desta correção (CSS mínimo, sem mexer no motor nem no JS):

- ``.disc-table`` vira bloco rolável em viewport estreito (scroll interno,
  nunca overflow da página) — cobre itens da Trilha e tabelas do orçamento
  discriminado/quadro de pessoal do modo técnico.
- ``.tornado-bar-container`` pode quebrar linha: label passa a linha própria,
  barra+valor dividem a segunda.
- ``.hist-container`` ganha ``overflow-x: auto`` — o histograma rola na
  horizontal em vez de estourar o layout.
- ``static_manual.html``: ``table`` rolável no mesmo breakpoint.
- Regressão: card ``#trilhaLive`` continua sticky (não fixed), ``.nav-tabs``
  continua ``flex-wrap: wrap``, ``.trilha-nav`` continua quebrando.
"""

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.api import app

ROOT = Path(__file__).resolve().parents[1]
STATIC_INDEX = ROOT / "src" / "static_index.html"
STATIC_MANUAL = ROOT / "src" / "static_manual.html"


@pytest.fixture(scope="module")
def html() -> str:
    return STATIC_INDEX.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def manual() -> str:
    return STATIC_MANUAL.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def mobile_block(html: str) -> str:
    """Concatena o corpo de todos os @media mobile do CSS embutido."""
    blocks = re.findall(
        r"@media\s*\(\s*max-width:\s*(?:480|560|640)px\s*\)\s*\{(.*?)\n\s*\}",
        html,
        re.S,
    )
    assert blocks, "nenhum bloco @media mobile encontrado em static_index.html"
    return "\n".join(blocks)


@pytest.fixture()
def client():
    return TestClient(app)


# ---------------------------------------------------------------------------
# 1. Tabelas .disc-table roláveis em viewport estreito (Etapa 3 + modo técnico)
# ---------------------------------------------------------------------------


def test_disc_table_vira_bloco_rolavel_no_mobile(mobile_block):
    m = re.search(r"\.disc-table\s*\{([^}]*)\}", mobile_block)
    assert m, (
        "falta regra mobile para .disc-table — a tabela de itens da Etapa 3 "
        "(#tblTrilhaItens) estourava a página em 3 px a 375 px"
    )
    corpo = m.group(1)
    assert "display: block" in corpo, (
        ".disc-table precisa virar display:block no mobile para o "
        "overflow-x agir sobre o table box interno"
    )
    assert re.search(r"overflow-x:\s*auto", corpo), (
        ".disc-table sem overflow-x:auto — a tabela volta a estourar o viewport"
    )


# ---------------------------------------------------------------------------
# 2. Tornado quebra linha (label linha própria, barra+valor na segunda)
# ---------------------------------------------------------------------------


def test_tornado_container_pode_quebrar_no_mobile(mobile_block):
    m = re.search(r"\.tornado-bar-container\s*\{([^}]*)\}", mobile_block)
    assert m, "falta regra mobile para .tornado-bar-container"
    assert "flex-wrap: wrap" in m.group(1), (
        "tornado sem wrap: label 260 px + valor 120 px + barra ≈ 392 px "
        "estouravam o painel a 375 px (scrollWidth=471 medido)"
    )


def test_tornado_label_linha_propria_no_mobile(mobile_block):
    m = re.search(r"\.tornado-label\s*\{([^}]*)\}", mobile_block)
    assert m, "falta regra mobile para .tornado-label"
    assert re.search(r"flex:\s*1\s+1\s+100%", m.group(1)) or "100%" in m.group(1), (
        "label do tornado precisa ocupar a linha inteira no mobile para a "
        "barra e o valor caberem na linha seguinte"
    )


def test_tornado_valor_nao_fixo_no_mobile(mobile_block):
    m = re.search(r"\.tornado-val\s*\{([^}]*)\}", mobile_block)
    assert m, "falta regra mobile para .tornado-val"
    assert "120px" not in m.group(1), (
        ".tornado-val continua com base fixa 120 px no mobile — soma 260+120 "
        "estoura o painel"
    )


# ---------------------------------------------------------------------------
# 3. Histograma do Monte Carlo rolável
# ---------------------------------------------------------------------------


def test_hist_container_rolavel(html):
    m = re.search(r"\.hist-container\s*\{([^}]*)\}", html)
    assert m, ".hist-container não encontrado"
    assert re.search(r"overflow-x:\s*auto", m.group(1)), (
        "histograma sem scroll horizontal — labels de faixa forçavam "
        "scrollWidth=1006 a 375 px"
    )


# ---------------------------------------------------------------------------
# 4. Manual: tabelas roláveis no mobile
# ---------------------------------------------------------------------------


def test_manual_tabela_rolavel_no_mobile(manual):
    m = re.search(
        r"@media\s*\(\s*max-width:\s*(?:480|560|640)px\s*\)\s*\{(.*?)\n\s*\}",
        manual,
        re.S,
    )
    assert m, "nenhum bloco @media mobile em static_manual.html"
    corpo = m.group(1)
    mt = re.search(r"table\s*\{([^}]*)\}", corpo)
    assert mt, "falta regra mobile para table no manual"
    assert "display: block" in mt.group(1)
    assert re.search(r"overflow-x:\s*auto", mt.group(1)), (
        "tabelas do manual sem scroll horizontal — casos-base e indicadores "
        "estouravam a página (scrollWidth=418 medido)"
    )


# ---------------------------------------------------------------------------
# 5. Regressão dos fixes UXF anteriores relacionados a mobile
# ---------------------------------------------------------------------------


def test_previa_ao_vivo_continua_sticky_nao_fixed(html):
    m = re.search(r"\.trilha-live\s*\{([^}]*)\}", html)
    assert m
    assert "position: fixed" not in m.group(1)
    assert "position: sticky" in m.group(1) or "-webkit-sticky" in m.group(1)


def test_nav_tabs_continua_com_wrap(html):
    m = re.search(r"\.nav-tabs\s*\{([^}]*)\}", html)
    assert m
    assert "flex-wrap: wrap" in m.group(1), (
        "barra de abas sem wrap volta a cortar rótulos no mobile"
    )


def test_trilha_nav_continua_com_wrap(html):
    m = re.search(r"\.trilha-nav\s*\{([^}]*)\}", html)
    assert m
    assert "flex-wrap: wrap" in m.group(1)


# ---------------------------------------------------------------------------
# 6. As duas páginas servem as regras
# ---------------------------------------------------------------------------


def test_home_serve_regras_mobile(client):
    resp = client.get("/")
    assert resp.status_code == 200
    assert "@media (max-width:" in resp.text
    assert "overflow-x: auto" in resp.text


def test_manual_serve_regra_mobile(client):
    resp = client.get("/manual")
    assert resp.status_code == 200
    assert "@media (max-width:" in resp.text
    m = re.search(
        r"@media\s*\(\s*max-width:\s*(?:480|560|640)px\s*\)\s*\{(.*?)\n\s*\}",
        resp.text,
        re.S,
    )
    assert m and "table" in m.group(1)
