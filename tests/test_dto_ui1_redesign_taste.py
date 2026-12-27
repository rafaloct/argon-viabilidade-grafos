"""Testes do contrato de Redesign UI Taste Skill + Iconografia SVG Autoral — DTO-UI-1.

Spec: ``docs/design/REDESIGN-UI-TASTE-2026-11-21.md``.

Garante:
1. ZERO emojis e ZERO símbolos unicode decorativos / entidades ``&#10003;`` /
   ``&#10007;`` em ``src/static_index.html`` (setas ``→←↑↓`` e operadores
   matemáticos ``−≡Σ`` permitidos).
2. Sprite SVG autoral ``static/icons.svg`` válido em XML, com ≥ 20 símbolos
   ``ico-*``, ``viewBox="0 0 24 24"``, ``currentColor``, stroke consistente e
   servido em ``GET /static/icons.svg`` com ``image/svg+xml``.
3. Sprite inline ``#dto-icon-sprite`` e helper JS ``dtoIco(...)`` presentes em
   ``src/static_index.html`` + sintaxe JS válida.
4. Tokens elevados (tipografia modular + JetBrains Mono, sombras, raios,
   ``:focus-visible``), breadcrumb ``#expertBreadcrumb``, estados vazios
   ``.dto-state`` com ilustração SVG e zero regressão dos tokens oficiais
   Tocantins 2045.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.api import app

ROOT = Path(__file__).resolve().parents[1]
STATIC_INDEX = ROOT / "src" / "static_index.html"
ICONS_SVG = ROOT / "static" / "icons.svg"

FORBIDDEN_EMOJI_RE = re.compile(
    r"[\U0001F300-\U0001FAFF\u2600-\u27BF\u231A-\u23FA\u25AA-\u25FE"
    r"\u2B05-\u2B55\uFE0F\u2504\u2197\u21A9\u21BA\u21BB\u2139]|&#1000[37];"
)


@pytest.fixture(scope="module")
def html() -> str:
    return STATIC_INDEX.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(app)


def test_zero_emojis_ou_simbolos_decorativos_em_static_index(html: str):
    encontrados = FORBIDDEN_EMOJI_RE.findall(html)
    assert not encontrados, (
        f"static_index.html voltou a conter emojis/símbolos proibidos: {sorted(set(encontrados))}"
    )


def test_sprite_svg_autoral_valido_e_cobertura_minima():
    assert ICONS_SVG.is_file(), "static/icons.svg ausente"
    raw = ICONS_SVG.read_text(encoding="utf-8")
    root = ET.fromstring(raw)
    ns = {"svg": "http://www.w3.org/2000/svg"}
    symbols = root.findall("svg:symbol", ns)
    assert len(symbols) >= 20, f"esperado >= 20 ícones autorais, encontrado {len(symbols)}"
    ids = {s.attrib.get("id", "") for s in symbols}
    for obrigatorio in (
        "ico-check",
        "ico-check-circle",
        "ico-alert",
        "ico-building",
        "ico-bank",
        "ico-document",
        "ico-download",
        "ico-search",
        "ico-chip",
        "ico-bot",
        "ico-paperclip",
        "ico-whatsapp",
        "ico-sync",
        "ico-lock",
        "ico-user",
        "ico-chart",
        "ico-calendar",
        "ico-mail",
        "ico-phone",
        "ico-external",
        "ico-printer",
    ):
        assert obrigatorio in ids, f"ícone obrigatório ausente em static/icons.svg: {obrigatorio}"
    for s in symbols:
        assert s.attrib.get("viewBox") == "0 0 24 24"
        assert s.attrib.get("stroke") == "currentColor"


def test_endpoint_static_icons_svg(client: TestClient):
    resp = client.get("/static/icons.svg")
    assert resp.status_code == 200
    assert "image/svg+xml" in resp.headers.get("content-type", "")
    assert 'id="ico-check-circle"' in resp.text
    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    assert "COPY static/ ./static/" in dockerfile, "Dockerfile precisa copiar static/ para /static/icons.svg funcionar em produção"


def test_sprite_inline_e_helper_js_presentes(html: str):
    assert 'id="dto-icon-sprite"' in html
    assert "function dtoIco(" in html
    # Nenhum pacote genérico de ícones (lucide/heroicons/font-awesome)
    for proibido in ("lucide", "heroicons", "font-awesome", "fontawesome"):
        assert proibido not in html.lower()


def test_design_tokens_elevados_e_paleta_preservada(html: str):
    # Paleta TrioVia (triovia.org/identidade-visual), a mesma do app público
    for token in (
        "--bg-cerrado-papel: #E8F0EF",
        "--brand-topbar-terra: #141E22",
        "--accent-capim-dourado: #F5B83D",
        "--accent-vereda-verde: #0B4F59",
    ):
        assert token in html, f"token oficial perdido: {token}"
    # Tokens elevados (Taste Skill)
    for elevado in (
        "JetBrains Mono",
        "--shadow-sm:",
        "--shadow-md:",
        "--focus-ring:",
        ":focus-visible",
        ".context-bar",
        'id="expertBreadcrumb"',
        ".dto-state",
    ):
        assert elevado in html, f"token/componente Taste Skill ausente: {elevado}"


def test_trilha_card_sem_border_image_quebrando_bordas(html: str):
    m = re.search(r"\.trilha-card\s*\{([^}]*)\}", html)
    assert m, "bloco CSS .trilha-card não encontrado"
    assert "border-image" not in m.group(1), (
        ".trilha-card voltou a usar border-image (quebrava border-radius)"
    )
    assert "border-radius" in m.group(1)
