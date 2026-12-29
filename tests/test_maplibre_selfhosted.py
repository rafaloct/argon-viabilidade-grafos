"""Testes da camada de mapa self-hosted MapLibre GL JS (FILA-MAP-03).

Valida:
- Vendorização completa em ``src/static/vendor/maplibre/`` (sem CDN);
- Rotas ``GET /static/vendor/maplibre/*`` em ``src/api.py`` com MIME correto,
  ``Cache-Control: immutable`` e allowlist estrita contra path traversal;
- Contrato do mapa em ``src/static_index.html``: ``maplibregl.setWorkerUrl``
  chamado antes de ``new maplibregl.Map``, style JSON local (fundo neutro,
  ``fill``/``line`` dos 139 municípios e ``symbol`` para cidades-polo),
  seletor de 4 camadas (Região, PNDR III, Prioritário FNO, Oportunidades) via
  ``promoteId: 'codarea'`` + ``setFeatureState``, tooltip rico e clique
  abrindo detalhe municipal + ``fitBounds``;
- Validação sintática do JS embutido na SPA quando ``node`` está disponível.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from fastapi.testclient import TestClient

from src.api import app

ROOT = Path(__file__).resolve().parent.parent
VENDOR_DIR = ROOT / "src" / "static" / "vendor" / "maplibre"
STATIC_INDEX = ROOT / "src" / "static_index.html"


def test_maplibre_vendor_files_exist_and_nonempty():
    assert VENDOR_DIR.is_dir(), "src/static/vendor/maplibre ausente"
    for fname in (
        "maplibre-gl.js",
        "maplibre-gl-csp-worker.js",
        "maplibre-gl.css",
        "LICENSE.txt",
        "VENDOR_INFO.json",
    ):
        fpath = VENDOR_DIR / fname
        assert fpath.is_file(), f"Arquivo vendorizado ausente: {fpath}"
        assert fpath.stat().st_size > 0, f"Arquivo vazio: {fpath}"

    # Confirma build CSP-safe sem Blob worker inline no bundle JS principal
    js_head = (VENDOR_DIR / "maplibre-gl.js").read_text(encoding="utf-8", errors="ignore")
    assert "setWorkerUrl" in js_head
    assert "workerBundleString" not in js_head


def test_maplibre_vendor_endpoints_and_allowlist():
    client = TestClient(app)

    r_js = client.get("/static/vendor/maplibre/maplibre-gl.js")
    assert r_js.status_code == 200
    assert "javascript" in r_js.headers["content-type"]
    assert "max-age=86400" in r_js.headers.get("cache-control", "")

    r_wk = client.get("/static/vendor/maplibre/maplibre-gl-csp-worker.js")
    assert r_wk.status_code == 200
    assert "javascript" in r_wk.headers["content-type"]
    assert "max-age=86400" in r_wk.headers.get("cache-control", "")

    r_css = client.get("/static/vendor/maplibre/maplibre-gl.css")
    assert r_css.status_code == 200
    assert "text/css" in r_css.headers["content-type"]
    assert "max-age=86400" in r_css.headers.get("cache-control", "")

    # Allowlist estrita: arquivo fora do mapa MIME deve retornar 404
    assert client.get("/static/vendor/maplibre/LICENSE.txt").status_code == 404
    assert client.get("/static/vendor/maplibre/..%2F..%2Fapi.py").status_code in (400, 404)


def test_static_index_selfhosted_maplibre_contract_no_cdn():
    html = STATIC_INDEX.read_text(encoding="utf-8")

    # Zero referência CDN para maplibre
    assert not re.search(r"https?://[^\s\"']*maplibre", html, re.IGNORECASE)
    assert 'href="/static/vendor/maplibre/maplibre-gl.css"' in html
    assert 'src="/static/vendor/maplibre/maplibre-gl.js"' in html

    # setWorkerUrl precisa ser chamado antes de new maplibregl.Map(...)
    idx_worker = html.find("maplibregl.setWorkerUrl('/static/vendor/maplibre/maplibre-gl-csp-worker.js')")
    idx_map = html.find("new maplibregl.Map(")
    assert idx_worker != -1, "setWorkerUrl ausente"
    assert idx_map != -1, "new maplibregl.Map ausente"
    assert idx_worker < idx_map, "setWorkerUrl deve preceder new maplibregl.Map"

    # Style JSON local com fundo neutro, fill/line, symbol cidades-polo, promoteId e setFeatureState
    assert "promoteId: 'codarea'" in html
    assert "type: 'background'" in html
    assert "id: 'mun-fill'" in html and "type: 'fill'" in html
    assert "id: 'mun-line'" in html and "type: 'line'" in html
    assert "id: 'polo-labels'" in html and "type: 'symbol'" in html
    assert "setFeatureState(" in html
    assert "fitBounds(" in html

    # 4 camadas + tooltip + gaveta municipal
    for layer in ("regiao", "pndr", "fno", "oportunidades"):
        assert f'data-layer="{layer}"' in html
    assert 'id="mapTooltip"' in html
    assert 'id="munDetailDrawer"' in html
    assert "openMunicipalityOpportunities(" in html


def test_static_index_embedded_js_syntax_valid():
    node_bin = shutil.which("node")
    if not node_bin:
        return
    html = STATIC_INDEX.read_text(encoding="utf-8")
    scripts = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", html, flags=re.DOTALL)
    assert scripts, "Nenhum script inline encontrado em static_index.html"
    combined = "\n;\n".join(scripts)
    with tempfile.NamedTemporaryFile("w", suffix=".js", encoding="utf-8", delete=False) as tmp:
        tmp.write(combined)
        tmp_path = Path(tmp.name)
    try:
        res = subprocess.run([node_bin, "--check", str(tmp_path)], capture_output=True, text=True)
        assert res.returncode == 0, f"Erro de sintaxe JS em static_index.html: {res.stderr}"
    finally:
        tmp_path.unlink(missing_ok=True)
