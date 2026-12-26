"""Testes de hardening mobile 375px e ergonomia de abas — FILA-MOB-06.

Valida o contrato de responsividade e ergonomia da SPA (``src/static_index.html``):
- ``.nav-tabs`` sem overflow horizontal (``flex-wrap: wrap`` preservado + compactação
  em ``<768px``);
- KPIs do Observatório compactados em grid 2x3 em ``<768px``;
- Filtros rápidos como chips + drawer colapsável (``#munFilterDrawer`` / ``#oppFilterDrawer``)
  sincronizados com ``<select>`` e chips removíveis (``#territorialActiveChips``);
- Mapa com altura ``58vh`` (``min-height: 340px``, para o estado inteiro caber legível) em ``<768px`` e ``scrollZoom``
  desabilitado em touch/mobile com zoom por pinça (``touchZoomRotate``);
- Bottom-sheet municipal (``#munDetailDrawer`` + ``#munDrawerBackdrop``) em ``<768px``;
- Breakpoints explícitos: ``<768px`` stack vs ``>=1024px`` split-view mapa 60% / painel 40%;
- Validação E2E em Chromium headless (375x812 touch e 1280x900 desktop) quando Playwright
  estiver disponível, com zero violações de CSP ou erros de console.
"""

from __future__ import annotations

import re
import shutil
import socket
import subprocess
import tempfile
import threading
import time
from pathlib import Path

import pytest
import uvicorn
from fastapi.testclient import TestClient

from src.api import app

ROOT = Path(__file__).resolve().parent.parent
STATIC_INDEX = ROOT / "src" / "static_index.html"


@pytest.fixture(scope="module")
def html() -> str:
    return STATIC_INDEX.read_text(encoding="utf-8")


def test_nav_tabs_and_mobile_ergonomics_contract(html: str):
    # Base .nav-tabs preserva flex-wrap sem overflow-x (compat UXF-4 e UXF-11)
    m_base = re.search(r"\.nav-tabs\s*\{([^}]+)\}", html)
    assert m_base
    assert "flex-wrap: wrap" in m_base.group(1)
    assert "overflow-x" not in m_base.group(1)

    # Media query <768px compacta .nav-tabs/.tab-btn e garante zero overflow
    m_767 = re.search(r"@media\s*\(\s*max-width:\s*767px\s*\)\s*\{(.*?)(?=\n\s*/\* =====|\Z)", html, re.S)
    assert m_767, "bloco @media (max-width: 767px) ausente"
    css_767 = m_767.group(1)
    assert ".nav-tabs" in css_767
    assert ".tab-btn" in css_767
    assert "max-width: 100%" in css_767


def test_kpi_2x3_grid_filters_chips_drawer_and_map_contract(html: str):
    # Grid 2x3 em <768px
    assert re.search(
        r"@media\s*\(\s*max-width:\s*767px\s*\).*?#territorialKpiGrid\s*\{[^}]*grid-template-columns:\s*repeat\(2,\s*minmax\(0,\s*1fr\)\)",
        html,
        re.S,
    ), "#territorialKpiGrid precisa virar grid 2x3 em <768px"

    # Chips e drawers colapsáveis de filtro
    for elem_id in (
        "territorialSplitLayout",
        "territorialSidePanel",
        "territorialActiveChips",
        "munFilterChips",
        "munFilterDrawer",
        "munFilterCountBadge",
        "oppFilterChips",
        "oppFilterDrawer",
        "oppFilterCountBadge",
        "munDrawerBackdrop",
    ):
        assert f'id="{elem_id}"' in html, f"Elemento FILA-MOB-06 ausente: {elem_id}"

    for fn in (
        "_isTouchPinchOnlyViewport",
        "_syncMapTouchZoomPolicy",
        "_syncFilterDrawersForViewport",
        "applyMunQuickChip",
        "applyOppQuickChip",
        "clearTerritorialFilterChip",
        "syncTerritorialFilterUI",
    ):
        assert f"function {fn}(" in html, f"Função {fn} ausente"

    # Mapa 58vh (min 340px) + scrollZoom por pinça
    assert "height: 58vh;" in html
    assert "min-height: 340px;" in html
    assert "scrollZoom: !touchPinchOnly" in html
    assert "touchZoomRotate: true" in html
    assert "disableRotation()" in html

    # Breakpoint >=1024px split-view 60% / 40%
    assert re.search(
        r"@media\s*\(\s*min-width:\s*1024px\s*\).*?\.dto-territorial-layout\s*\{[^}]*grid-template-columns:\s*minmax\(0,\s*60fr\)\s*minmax\(0,\s*40fr\)",
        html,
        re.S,
    ), "Split-view 60fr / 40fr em >=1024px ausente"

    # Bottom-sheet municipal em <768px
    assert re.search(
        r"@media\s*\(\s*max-width:\s*767px\s*\).*?#munDetailDrawer\s*\{[^}]*position:\s*fixed;[^}]*bottom:\s*0;",
        html,
        re.S,
    ), "Bottom-sheet municipal (#munDetailDrawer position:fixed bottom:0) ausente em <768px"


def test_embedded_js_syntax_valid_after_mob06(html: str):
    node_bin = shutil.which("node")
    if not node_bin:
        pytest.skip("node não disponível")
    scripts = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", html, flags=re.DOTALL)
    assert scripts
    combined = "\n;\n".join(scripts)
    with tempfile.NamedTemporaryFile("w", suffix=".js", encoding="utf-8", delete=False) as tmp:
        tmp.write(combined)
        tmp_path = Path(tmp.name)
    try:
        res = subprocess.run([node_bin, "--check", str(tmp_path)], capture_output=True, text=True)
        assert res.returncode == 0, f"Erro de sintaxe JS em static_index.html: {res.stderr}"
    finally:
        tmp_path.unlink(missing_ok=True)


def test_home_serves_mob06_layout_and_breakpoints():
    client = TestClient(app)
    resp = client.get("/")
    assert resp.status_code == 200
    assert 'id="territorialSplitLayout"' in resp.text
    assert 'id="munFilterDrawer"' in resp.text
    assert 'id="munDrawerBackdrop"' in resp.text
    assert "@media (min-width: 1024px)" in resp.text


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def test_e2e_chromium_375px_and_1280px_split_view(monkeypatch):
    pw = pytest.importorskip("playwright.sync_api")

    from src import fomento_sources, opportunities_feed, territorial

    territorial.reset_municipios_cache()
    opportunities_feed.reset_oportunidades_cache()
    fomento_sources.reset_fomento_collect_cache()
    fomento_sources.reset_bcb_sicor_cache()
    monkeypatch.setattr(territorial, "fetch_municipios_ibge", lambda **k: None)
    monkeypatch.setattr(opportunities_feed, "fetch_transferegov", lambda **k: None)
    monkeypatch.setattr(opportunities_feed, "fetch_transferegov_programas", lambda **k: None)
    monkeypatch.setattr(opportunities_feed, "fetch_emendas_portal_transparencia", lambda **k: None)
    monkeypatch.setattr(opportunities_feed, "fetch_doe_to", lambda **k: None)
    monkeypatch.setattr(
        fomento_sources,
        "fetch_bcb_sicor_municipio",
        lambda codigo_ibge, **k: {
            "disponivel": False,
            "codigo_ibge": codigo_ibge,
            "erro": "offline_test",
        },
    )

    port = _free_port()
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    # Aguardar /health responder
    base_url = f"http://127.0.0.1:{port}"
    import urllib.request

    for _ in range(40):
        try:
            with urllib.request.urlopen(f"{base_url}/health", timeout=1) as r:
                if r.status == 200:
                    break
        except Exception:
            time.sleep(0.1)
    else:
        server.should_exit = True
        pytest.fail("Servidor uvicorn de teste não iniciou a tempo")

    try:
        with pw.sync_playwright() as p:
            browser = p.chromium.launch()
            try:
                # -------------------------------------------------------
                # 1. Viewport Mobile 375x812 (touch)
                # -------------------------------------------------------
                ctx_mob = browser.new_context(
                    viewport={"width": 375, "height": 812},
                    has_touch=True,
                    is_mobile=True,
                )
                page = ctx_mob.new_page()
                page_errors: list[str] = []
                bad_responses: list[tuple[int, str]] = []
                csp_errors: list[str] = []
                page.on("pageerror", lambda err: page_errors.append(str(err)))
                page.on(
                    "response",
                    lambda resp: bad_responses.append((resp.status, resp.url))
                    if resp.status >= 400 and ("/static/" in resp.url or "/territorial/" in resp.url or resp.url.rstrip("/") == base_url)
                    else None,
                )
                page.on(
                    "console",
                    lambda msg: csp_errors.append(msg.text)
                    if msg.type == "error" and "Content Security Policy" in msg.text
                    else None,
                )

                page.goto(base_url, wait_until="domcontentloaded")
                page.click('button:has-text("Visão do Analista")')
                page.wait_for_selector(".nav-tabs", state="visible")
                # No celular as abas ficam em uma linha e o resto entra em "Mais"
                page.click(".tab-mais")
                page.click('.tab-btn:has-text("139 Municípios")')
                page.wait_for_function(
                    "() => window.__dtoMapDebug && window.__dtoMapDebug.loaded === true",
                    timeout=15000,
                )
                page.wait_for_timeout(400)

                mob = page.evaluate(
                    """() => {
                      const doc = document.scrollingElement;
                      const nav = document.querySelector('.nav-tabs');
                      const kpi = document.getElementById('territorialKpiGrid');
                      const map = document.getElementById('toMapContainer');
                      const mapPanel = document.getElementById('territorialMapPanel');
                      const sidePanel = document.getElementById('territorialSidePanel');
                      const munDrawer = document.getElementById('munFilterDrawer');
                      const kpiCols = getComputedStyle(kpi).gridTemplateColumns.trim().split(/\\s+/).length;
                      return {
                        scrollW: doc.scrollWidth,
                        clientW: doc.clientWidth,
                        navScrollW: nav.scrollWidth,
                        navClientW: nav.clientWidth,
                        navHeight: nav.getBoundingClientRect().height,
                        kpiCols,
                        mapHeight: map.getBoundingClientRect().height,
                        touchPinchAttr: map.dataset.touchPinchOnly,
                        scrollZoomEnabled: window.__dtoMapDebug.isScrollZoomEnabled(),
                        touchZoomEnabled: window.__dtoMapDebug.isTouchZoomEnabled(),
                        munDrawerOpen: munDrawer.open,
                        mapBottom: mapPanel.getBoundingClientRect().bottom,
                        sideTop: sidePanel.getBoundingClientRect().top,
                      };
                    }"""
                )
                assert mob["scrollW"] <= 375, f"Overflow horizontal mobile: {mob}"
                assert mob["navScrollW"] <= mob["navClientW"], f"nav-tabs com overflow: {mob}"
                assert mob["navHeight"] < 210, f"nav-tabs muito alta em 375px: {mob['navHeight']}"
                assert mob["kpiCols"] == 2, f"KPIs devem estar em grid 2x3 em <768px: {mob['kpiCols']}"
                assert 340 <= mob["mapHeight"] <= 460, f"Altura do mapa fora de 58vh, entre 340 e 460px: {mob['mapHeight']}"
                assert mob["touchPinchAttr"] == "true"
                assert mob["scrollZoomEnabled"] is False, "scrollZoom deve ficar desligado no touch"
                assert mob["touchZoomEnabled"] is True, "touchZoomRotate (pinça) deve ficar ativo"
                assert mob["munDrawerOpen"] is False, "Drawer de filtros deve iniciar colapsado em 375px"
                assert mob["sideTop"] >= mob["mapBottom"] - 2, "Layout <768px deve empilhar mapa acima do painel"

                # Chip rápido filtra e cria chip ativo removível
                page.click('#munFilterChips button[data-chip-val="Jalapão"]')
                page.wait_for_timeout(400)
                active_chips_txt = page.locator("#territorialActiveChips").inner_text()
                assert "Jalapão" in active_chips_txt
                assert page.locator("#munFilterCountBadge").inner_text() == "1 ativo"
                page.click('#territorialActiveChips button:has-text("Jalapão")')
                page.wait_for_timeout(300)

                # Abrir drawer de filtros manualmente
                page.click("#munFilterDrawer > summary")
                assert page.evaluate("() => document.getElementById('munFilterDrawer').open") is True

                # Selecionar município -> bottom-sheet fixo no rodapé
                page.evaluate("() => window.__dtoMapDebug.selectByCode('1721000')")
                page.wait_for_selector("#munDetailDrawer", state="visible")
                page.wait_for_timeout(400)
                sheet = page.evaluate(
                    """() => {
                      const d = document.getElementById('munDetailDrawer');
                      const b = document.getElementById('munDrawerBackdrop');
                      const cs = getComputedStyle(d);
                      const r = d.getBoundingClientRect();
                      return {
                        position: cs.position,
                        bottomGap: Math.abs(window.innerHeight - r.bottom),
                        backdropOpen: b.classList.contains('open'),
                        scrollW: document.scrollingElement.scrollWidth,
                      };
                    }"""
                )
                assert sheet["position"] == "fixed"
                assert sheet["bottomGap"] <= 2
                assert sheet["backdropOpen"] is True
                assert sheet["scrollW"] <= 375

                # Fechar via Escape
                page.keyboard.press("Escape")
                page.wait_for_timeout(150)
                assert page.locator("#munDetailDrawer").is_hidden()

                # Sub-visão Radar de Oportunidades em 375px: drawer colapsado + chips + zero overflow
                page.click("#btnViewOpp")
                page.wait_for_timeout(400)
                opp_mob = page.evaluate(
                    """() => ({
                      scrollW: document.scrollingElement.scrollWidth,
                      oppDrawerOpen: document.getElementById('oppFilterDrawer').open,
                    })"""
                )
                assert opp_mob["scrollW"] <= 375, f"Overflow mobile no Radar: {opp_mob}"
                assert opp_mob["oppDrawerOpen"] is False
                page.click('#oppFilterChips button[data-chip-val="Plano Safra"]')
                page.wait_for_timeout(350)
                assert "Plano Safra" in page.locator("#territorialActiveChips").inner_text()
                assert page.locator("#oppFilterCountBadge").inner_text() == "1 ativo"

                # Cartão mostra situação, valor, prazo e lugar; impedimento em destaque
                page.evaluate(
                    """() => {
                      const base = {categoria: 'Transferência Especial (Transferegov)', descricao: 'Texto',
                        contrapartida_minima_pct: 0, fonte: 'Fonte', orgao_concessor: 'Órgão', id: 'SINT',
                        prazo_submissao: 'Exercício 2026', municipios_elegiveis: ['Almas'], link_oficial: 'https://exemplo.invalid'};
                      _oppItems = [
                        {...base, titulo: 'Ponte', status: 'IMPEDIDO', valor_global: 398000,
                          detalhes: {motivo_impedimento: 'Faltou o plano de trabalho no prazo do comunicado'}},
                        {...base, titulo: 'Linha', categoria: 'Linha Constitucional FNO (BASA)', status: 'Vigente',
                          valor_global: null, pendencias_verificacao: ['PEND']},
                        {...base, titulo: 'Edição', categoria: 'Publicação Oficial Estadual', status: 'Verificar na fonte'},
                      ];
                      renderOppGroups();
                      document.querySelectorAll('.opp-card details').forEach(d => { d.open = true; });
                    }"""
                )
                assert page.locator(".opp-group-head h3").all_inner_texts() == [
                    "Linhas, programas e incentivos",
                    "Emendas e transferências",
                    "Publicações do Diário Oficial",
                ]
                impedida = page.locator("#opportunitiesGrid .opp-card.opp-ruim")
                assert impedida.count() == 1
                texto = impedida.inner_text()
                for esperado in ("IMPEDIDO", "398.000,00", "Exercício 2026", "Almas", "Faltou o plano"):
                    assert esperado in texto
                assert "Pendência de verificação" in page.locator("#opportunitiesGrid .opp-card.opp-bom").inner_text()
                assert page.evaluate("document.scrollingElement.scrollWidth") <= 375

                assert page_errors == [], f"pageErrors mobile: {page_errors}"
                assert bad_responses == [], f"respostas HTTP >=400 no fluxo mobile: {bad_responses}"
                assert csp_errors == [], f"violações CSP mobile: {csp_errors}"
                ctx_mob.close()

                # -------------------------------------------------------
                # 2. Viewport Desktop 1280x900 (>=1024px split-view 60/40)
                # -------------------------------------------------------
                ctx_desk = browser.new_context(viewport={"width": 1280, "height": 900})
                dpage = ctx_desk.new_page()
                d_errors: list[str] = []
                dpage.on("pageerror", lambda err: d_errors.append(str(err)))

                dpage.goto(base_url, wait_until="domcontentloaded")
                dpage.click('button:has-text("Visão do Analista")')
                dpage.click('.tab-btn:has-text("139 Municípios")')
                dpage.wait_for_function(
                    "() => window.__dtoMapDebug && window.__dtoMapDebug.loaded === true",
                    timeout=15000,
                )
                dpage.wait_for_timeout(400)

                desk = dpage.evaluate(
                    """() => {
                      const mapCol = document.querySelector('.dto-territorial-map-col').getBoundingClientRect();
                      const sideCol = document.querySelector('.dto-territorial-side-col').getBoundingClientRect();
                      const munDrawer = document.getElementById('munFilterDrawer');
                      return {
                        mapW: mapCol.width,
                        sideW: sideCol.width,
                        mapLeft: mapCol.left,
                        sideLeft: sideCol.left,
                        topDiff: Math.abs(mapCol.top - sideCol.top),
                        munDrawerOpen: munDrawer.open,
                        scrollZoomEnabled: window.__dtoMapDebug.isScrollZoomEnabled(),
                      };
                    }"""
                )
                ratio = desk["mapW"] / (desk["mapW"] + desk["sideW"])
                assert 0.56 <= ratio <= 0.64, f"Proporção split-view esperada ~60%: {ratio:.3f} ({desk})"
                assert desk["sideLeft"] > desk["mapLeft"] + 200
                assert desk["topDiff"] < 20
                assert desk["munDrawerOpen"] is True
                assert desk["scrollZoomEnabled"] is True
                assert d_errors == [], f"pageErrors desktop: {d_errors}"
                ctx_desk.close()
            finally:
                browser.close()
    finally:
        server.should_exit = True
        thread.join(timeout=5)
        territorial.reset_municipios_cache()
        opportunities_feed.reset_oportunidades_cache()
        fomento_sources.reset_fomento_collect_cache()
        fomento_sources.reset_bcb_sicor_cache()
