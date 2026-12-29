"""Testes do ativo geográfico estático IBGE Malhas v3 (FILA-GEO-01).

Valida:
- Existência e integridade de ``src/static/geo/to_municipios.geojson`` e
  ``src/static/geo/to_centroides.json``;
- Metadados ``_meta {fonte, url, gerado_em}`` e documentação da alternativa
  determinística sem ``shapely``;
- Exatamente 139 ``codigo_ibge`` únicos (UF 17) com 100% de match contra
  ``src/territorial.py`` (``MUNICIPALITIES_DATA``);
- ``bbox`` válido e ``label_point`` estritamente interno ao polígono real de
  cada um dos 139 municípios;
- Comportamento do algoritmo determinístico em polígono côncavo (em U),
  polígono com furo e MultiPolygon;
- Zero fetch live em runtime nos helpers de ``src/territorial.py`` e nas
  rotas ``/static/geo/*`` de ``src/api.py``.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from scripts.extract_ibge_geo import (
    GeoEtlError,
    build_geo_assets,
    compute_representative_point,
    deterministic_representative_point,
    point_in_geometry,
)
from src import territorial
from src.api import app

GEO_DIR = Path(__file__).resolve().parent.parent / "src" / "static" / "geo"
GEOJSON_PATH = GEO_DIR / "to_municipios.geojson"
CENTROIDES_PATH = GEO_DIR / "to_centroides.json"


def test_static_geo_artifacts_exist_and_only_static_files():
    assert GEO_DIR.is_dir(), "src/static/geo ausente — rodar scripts/extract_ibge_geo.py"
    assert GEOJSON_PATH.is_file(), "to_municipios.geojson ausente"
    assert CENTROIDES_PATH.is_file(), "to_centroides.json ausente"
    for item in GEO_DIR.iterdir():
        assert item.suffix in {".json", ".geojson"}, f"arquivo inesperado em {GEO_DIR}: {item.name}"


def test_meta_fields_present_in_both_artifacts():
    geojson = json.loads(GEOJSON_PATH.read_text(encoding="utf-8"))
    centroides = json.loads(CENTROIDES_PATH.read_text(encoding="utf-8"))

    for label, payload in [("to_municipios.geojson", geojson), ("to_centroides.json", centroides)]:
        meta = payload.get("_meta")
        assert isinstance(meta, dict), f"{label} sem _meta"
        for key in ("fonte", "url", "gerado_em"):
            assert meta.get(key), f"{label}._meta.{key} vazio ou ausente"
        assert "IBGE" in meta["fonte"]
        assert "servicodados.ibge.gov.br" in meta["url"]
        assert "estados/17" in meta["url"]
        assert meta.get("total_municipios") == 139

    c_meta = centroides["_meta"]
    assert c_meta.get("metodo_label_point") in {
        "deterministic_scanline_interior_point",
        "shapely.representative_point",
    }
    assert c_meta.get("alternativa_sem_shapely")


def test_exact_139_codigo_ibge_100pct_match_territorial():
    geojson = json.loads(GEOJSON_PATH.read_text(encoding="utf-8"))
    centroides = json.loads(CENTROIDES_PATH.read_text(encoding="utf-8"))

    features = geojson.get("features", [])
    items = centroides.get("municipios", [])

    assert geojson.get("type") == "FeatureCollection"
    assert len(features) == 139
    assert len(items) == 139

    geo_codes = {str(f["properties"]["codarea"]) for f in features}
    cent_codes = {str(c["codigo_ibge"]) for c in items}
    assert len(geo_codes) == 139
    assert geo_codes == cent_codes
    assert all(re.fullmatch(r"17\d{5}", code) for code in geo_codes)

    terr_by_key = {territorial._chave_nome(m["nome"]): m for m in territorial.MUNICIPALITIES_DATA}
    assert len(terr_by_key) == 139

    cent_by_key = {territorial._chave_nome(c["nome"]): c for c in items}
    geo_by_key = {territorial._chave_nome(f["properties"]["nome"]): f for f in features}

    assert set(cent_by_key) == set(terr_by_key), (
        f"Divergência centroides vs territorial: {set(cent_by_key) ^ set(terr_by_key)}"
    )
    assert set(geo_by_key) == set(terr_by_key), (
        f"Divergência geojson vs territorial: {set(geo_by_key) ^ set(terr_by_key)}"
    )


def test_every_bbox_and_label_point_is_valid_and_strictly_inside_polygon():
    geojson = json.loads(GEOJSON_PATH.read_text(encoding="utf-8"))
    centroides = json.loads(CENTROIDES_PATH.read_text(encoding="utf-8"))

    geom_by_code = {str(f["properties"]["codarea"]): f["geometry"] for f in geojson["features"]}

    for rec in centroides["municipios"]:
        code = str(rec["codigo_ibge"])
        assert rec["codarea"] == code
        bbox = rec["bbox"]
        lp = rec["label_point"]
        assert isinstance(bbox, list) and len(bbox) == 4
        minx, miny, maxx, maxy = bbox
        assert minx < maxx and miny < maxy
        # Tocantins fica entre lon [-51, -45] e lat [-14, -5]
        assert -52.0 <= minx < maxx <= -45.0, f"{code} lon fora do TO: {bbox}"
        assert -14.5 <= miny < maxy <= -4.5, f"{code} lat fora do TO: {bbox}"

        assert isinstance(lp, list) and len(lp) == 2
        lon, lat = lp
        assert minx <= lon <= maxx and miny <= lat <= maxy
        assert point_in_geometry(lon, lat, geom_by_code[code]), (
            f"label_point ({lon}, {lat}) caiu fora do polígono de {rec['nome']} ({code})"
        )


def test_deterministic_representative_point_concave_hole_and_multipolygon():
    # Polígono côncavo em U: o centro da bbox (5.0, 5.0) fica FORA do polígono
    u_poly = {
        "type": "Polygon",
        "coordinates": [
            [
                [0.0, 0.0],
                [10.0, 0.0],
                [10.0, 10.0],
                [8.0, 10.0],
                [8.0, 2.0],
                [2.0, 2.0],
                [2.0, 10.0],
                [0.0, 10.0],
                [0.0, 0.0],
            ]
        ],
    }
    lon, lat = deterministic_representative_point(u_poly)
    assert point_in_geometry(lon, lat, u_poly)
    assert not (2.0 < lon < 8.0 and lat > 2.0)

    # Polígono com furo central: o centro da bbox (5.0, 5.0) cai dentro do furo
    donut_poly = {
        "type": "Polygon",
        "coordinates": [
            [[0.0, 0.0], [10.0, 0.0], [10.0, 10.0], [0.0, 10.0], [0.0, 0.0]],
            [[3.0, 3.0], [7.0, 3.0], [7.0, 7.0], [3.0, 7.0], [3.0, 3.0]],
        ],
    }
    dlon, dlat = deterministic_representative_point(donut_poly)
    assert point_in_geometry(dlon, dlat, donut_poly)

    # MultiPolygon: deve escolher o componente de maior área
    multi = {
        "type": "MultiPolygon",
        "coordinates": [
            [[[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0], [0.0, 0.0]]],
            [[[20.0, 20.0], [30.0, 20.0], [30.0, 30.0], [20.0, 30.0], [20.0, 20.0]]],
        ],
    }
    pt, metodo = compute_representative_point(multi, prefer_shapely=False)
    assert metodo == "deterministic_scanline_interior_point"
    assert 20.0 < pt[0] < 30.0 and 20.0 < pt[1] < 30.0


def test_etl_rejects_incomplete_or_invalid_malha():
    with pytest.raises(GeoEtlError):
        build_geo_assets({"type": "FeatureCollection", "features": []}, [])


def test_zero_fetch_live_em_runtime_e_endpoints(monkeypatch):
    territorial.reset_municipios_cache()

    def _boom(*args, **kwargs):
        raise AssertionError("Fetch live proibido em runtime para ativos geográficos")

    monkeypatch.setattr(httpx, "get", _boom)
    monkeypatch.setattr(territorial.httpx, "get", _boom)

    centroides = territorial.load_to_centroides()
    assert len(centroides["municipios"]) == 139

    geojson = territorial.load_to_municipios_geojson()
    assert len(geojson["features"]) == 139

    palmas = territorial.get_municipality_geo("Palmas")
    assert palmas is not None
    assert palmas["codigo_ibge"] == 1721000
    assert territorial.get_municipality_geo(1721000)["nome"] == "Palmas"

    # Sem rede, get_municipalities() ainda entrega todos os 139 codigo_ibge offline
    muns = territorial.get_municipalities()
    assert len(muns) == 139
    assert all(isinstance(m.get("codigo_ibge"), int) for m in muns)
    # Base embutida continua imutada
    assert all("codigo_ibge" not in m for m in territorial.MUNICIPALITIES_DATA)

    client = TestClient(app)
    r_geo = client.get("/static/geo/to_municipios.geojson")
    assert r_geo.status_code == 200
    assert r_geo.headers["content-type"].startswith("application/geo+json")
    assert "max-age=86400" in r_geo.headers.get("cache-control", "")
    assert len(r_geo.json()["features"]) == 139

    r_cent = client.get("/static/geo/to_centroides.json")
    assert r_cent.status_code == 200
    assert "max-age=86400" in r_cent.headers.get("cache-control", "")
    assert len(r_cent.json()["municipios"]) == 139

    territorial.reset_municipios_cache()
