"""Testes do redesenho dos 6 KPIs dinâmicos, estados vazios e freshness (FILA-KPI-04).

Valida:
- Exposição de ``atualizado_em`` em ``get_municipalities_coverage()`` /
  ``GET /territorial/municipalities`` (retrocompatível);
- Substituição dos 4 cards genéricos pelos 6 KPIs dinâmicos da Spec §4.2
  em ``src/static_index.html``;
- Recálculo sincronizado com filtros ativos e seleção/reset no mapa;
- Separação explícita entre oportunidades municipalizadas e programas
  estaduais/federais;
- Distinção entre "0 oportunidades" (deserto de captação) e "fonte
  indisponível" + badge de data de última coleta por fonte;
- Ausência de ``R$ 0,00`` enganoso quando emendas não têm valor informado;
- Validação sintática do JS embutido via ``node --check``.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from fastapi.testclient import TestClient

from src import territorial
from src.api import app

ROOT = Path(__file__).resolve().parent.parent
STATIC_INDEX = ROOT / "src" / "static_index.html"


def test_coverage_exposes_atualizado_em_preserving_schema(monkeypatch):
    territorial.reset_municipios_cache()
    monkeypatch.setattr(territorial, "fetch_municipios_ibge", lambda **k: None)
    try:
        client = TestClient(app)
        resp = client.get("/territorial/municipalities")
        assert resp.status_code == 200
        cov = resp.json()["cobertura"]
        assert cov["total_ibge"] == 139
        assert cov["mapeados_ricos"] == 139
        assert cov["atualizado_em"], "atualizado_em deve estar preenchido para freshness"
        assert "T" in cov["atualizado_em"]
    finally:
        territorial.reset_municipios_cache()


def test_six_kpis_replaced_four_legacy_cards():
    html = STATIC_INDEX.read_text(encoding="utf-8")

    # 4 IDs legados substituídos
    for legacy_id in ("oppTotalDotacao", "munCoverageKpi", "oppTotalBadge", "munPrioritariosKpi"):
        assert f'id="{legacy_id}"' not in html, f"Card legado ainda presente: {legacy_id}"

    # 6 KPIs da Spec §4.2 presentes com data-kpi + IDs dedicados
    expected_kpis = (
        ("recorte-cobertura", "kpiRecorteCobertura"),
        ("prioritarios-fno", "kpiPrioritariosFno"),
        ("pndr-iii", "kpiPndrAlta"),
        ("media-oportunidades", "kpiMediaOportunidades"),
        ("ticket-emendas", "kpiTicketEmendas"),
        ("incentivos-vocacao", "kpiIncentivosVocacao"),
    )
    for data_kpi, elem_id in expected_kpis:
        assert f'data-kpi="{data_kpi}"' in html, f"KPI ausente: {data_kpi}"
        assert f'id="{elem_id}"' in html, f"Elemento KPI ausente: {elem_id}"

    assert 'id="kpiPndrMiniBar"' in html
    assert 'id="kpiTicketBadge"' in html
    assert 'id="territorialFreshnessBar"' in html
    assert 'id="territorialSliceBanner"' in html


def test_kpi_recompute_empty_states_and_freshness_contract():
    html = STATIC_INDEX.read_text(encoding="utf-8")

    # Recálculo conectado a filtros e seleção/reset no mapa
    assert "recomputeTerritorialKpis()" in html
    for fn in (
        "filterMunicipalities",
        "filterOpportunities",
        "selectMunicipalityOnMap",
        "resetTerritorialMapView",
    ):
        m = re.search(rf"function\s+{fn}\s*\([^)]*\)\s*\{{", html)
        assert m, f"Função {fn} não encontrada"
        window = html[m.start() : m.start() + 3500]
        assert "recomputeTerritorialKpis()" in window, f"{fn} não dispara recomputeTerritorialKpis()"

    # Distinção explícita 0 oportunidades vs fonte indisponível + separação municipalizado vs estadual/federal
    assert "Deserto de captação" in html
    assert "Fonte indisponível" in html
    assert "Sem emendas com valor no recorte" in html
    assert "Vocação não categorizada" in html
    assert "Valor não informado na fonte" in html
    assert "_isStatewideOpportunity(" in html
    assert "Estaduais/Federais (139 mun.)" in html
    assert "renderTerritorialFreshness()" in html
    assert "data-source=" in html


def test_static_index_embedded_js_syntax_valid_after_kpi_redesign():
    node_bin = shutil.which("node")
    if not node_bin:
        return
    html = STATIC_INDEX.read_text(encoding="utf-8")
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
