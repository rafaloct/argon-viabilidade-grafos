#!/usr/bin/env python3
"""ETL FILA-GEO-01 — Enriquecimento geográfico oficial IBGE (UF 17 — Tocantins).

Consome as APIs oficiais do IBGE (Malhas Geográficas v3 + Localidades v1) em
tempo de desenvolvimento/build e gera dois ativos estáticos versionados em
``src/static/geo/`` para consumo 100% offline em runtime (zero fetch live):

- ``src/static/geo/to_municipios.geojson``: 139 polígonos municipais oficiais
  (`qualidade=intermediaria`, `properties.codarea` de 7 dígitos preservado para
  `promoteId` no MapLibre GL JS, além de `codigo_ibge` e `nome`), com `_meta`.
- ``src/static/geo/to_centroides.json``: 139 registros com `codigo_ibge`,
  `codarea`, `nome`, `bbox` (`[minx, miny, maxx, maxy]`) e `label_point`
  (`[lon, lat]` estritamente interno ao polígono), com `_meta`.

Alternativa determinística sem ``shapely``:
    Quando ``shapely`` não está instalado no ambiente, o cálculo de
    ``label_point`` usa uma implementação pura em Python equivalente ao
    ``InteriorPointArea`` / ``PointOnSurface`` do GEOS (base de
    ``shapely.geometry.shape(geom).representative_point()``):
    1. Para ``MultiPolygon``, seleciona o componente de maior área (Shoelace).
    2. Coleta todas as coordenadas Y distintas dos vértices (anel externo +
       furos), ordena-as e gera linhas de varredura horizontais nos pontos médios
       ``(y[i] + y[i+1]) / 2`` — garantindo que nenhuma linha passe exatamente
       sobre um vértice ou aresta horizontal (elimina degenerescências).
    3. Na faixa vertical central (25%..75% da altura da bbox, ou todas as linhas
       se necessário), calcula as interseções exatas com todas as arestas pela
       regra par-ímpar (Jordan Curve Theorem), pareia os intervalos internos
       ``[x[2k], x[2k+1]]`` e escolhe o ponto médio do maior segmento horizontal
       interno (desempate pela proximidade ao centro vertical da bbox).
    4. Valida explicitamente ``point_in_polygon(lon, lat)`` antes de emitir.

Uso:
    python3 scripts/extract_ibge_geo.py [--out src/static/geo] \
        [--malha-file /tmp/malha.json] [--localidades-file /tmp/loc.json]
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

import httpx

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.territorial import MUNICIPALITIES_DATA, TOTAL_MUNICIPIOS_TO, _chave_nome  # noqa: E402

UF_TOCANTINS = "17"
MALHA_URL = (
    "https://servicodados.ibge.gov.br/api/v3/malhas/estados/17"
    "?formato=application/vnd.geo+json&intrarregiao=municipio&qualidade=intermediaria"
)
LOCALIDADES_URL = (
    "https://servicodados.ibge.gov.br/api/v1/localidades/estados/17/municipios"
)
DEFAULT_OUT = REPO_ROOT / "src" / "static" / "geo"
FONTE_DESCRICAO = "IBGE Malhas Geográficas v3 + Localidades v1 (UF 17 — Tocantins)"
ALTERNATIVA_SEM_SHAPELY = (
    "Varredura horizontal determinística (equivalente GEOS InteriorPointArea): "
    "pontos médios entre ordenadas Y distintas na faixa central (25%-75% da bbox), "
    "regra par-ímpar sobre anel externo e furos, seleção do maior segmento interno "
    "e verificação explícita point_in_polygon."
)


class GeoEtlError(RuntimeError):
    """Falha fatal na extração, validação ou geração dos ativos geográficos."""


def _fetch_json(url: str, timeout: float = 20.0) -> Any:
    resp = httpx.get(url, timeout=timeout, follow_redirects=True)
    resp.raise_for_status()
    return resp.json()


def _ring_area(ring: List[List[float]]) -> float:
    """Área absoluta de um anel linear 2D via fórmula de Shoelace."""
    n = len(ring)
    if n < 3:
        return 0.0
    acc = 0.0
    for i in range(n):
        x1, y1 = ring[i][0], ring[i][1]
        x2, y2 = ring[(i + 1) % n][0], ring[(i + 1) % n][1]
        acc += x1 * y2 - x2 * y1
    return abs(acc) * 0.5


def _polygon_area(rings: List[List[List[float]]]) -> float:
    if not rings:
        return 0.0
    outer = _ring_area(rings[0])
    holes = sum(_ring_area(h) for h in rings[1:])
    return max(0.0, outer - holes)


def _iter_coords(geometry: Dict[str, Any]) -> Iterable[Tuple[float, float]]:
    gtype = geometry.get("type")
    coords = geometry.get("coordinates") or []
    if gtype == "Polygon":
        for ring in coords:
            for pt in ring:
                yield float(pt[0]), float(pt[1])
    elif gtype == "MultiPolygon":
        for poly in coords:
            for ring in poly:
                for pt in ring:
                    yield float(pt[0]), float(pt[1])
    else:
        raise GeoEtlError(f"Tipo de geometria não suportado: {gtype!r}")


def compute_bbox(geometry: Dict[str, Any]) -> List[float]:
    """Calcula bounding box ``[minx, miny, maxx, maxy]`` da geometria."""
    xs: List[float] = []
    ys: List[float] = []
    for x, y in _iter_coords(geometry):
        xs.append(x)
        ys.append(y)
    if not xs:
        raise GeoEtlError("Geometria sem coordenadas.")
    return [round(min(xs), 6), round(min(ys), 6), round(max(xs), 6), round(max(ys), 6)]


def point_in_rings(lon: float, lat: float, rings: List[List[List[float]]]) -> bool:
    """Verifica estritamente se ``(lon, lat)`` está dentro do polígono (even-odd)."""
    inside = False
    for ring in rings:
        n = len(ring)
        if n < 3:
            continue
        for i in range(n):
            x1, y1 = float(ring[i][0]), float(ring[i][1])
            x2, y2 = float(ring[(i + 1) % n][0]), float(ring[(i + 1) % n][1])
            if (y1 > lat) != (y2 > lat):
                x_cross = x1 + (lat - y1) * (x2 - x1) / (y2 - y1)
                if lon < x_cross:
                    inside = not inside
    return inside


def point_in_geometry(lon: float, lat: float, geometry: Dict[str, Any]) -> bool:
    """Verifica se ``(lon, lat)`` está contido em um Polygon ou MultiPolygon."""
    gtype = geometry.get("type")
    coords = geometry.get("coordinates") or []
    if gtype == "Polygon":
        return point_in_rings(lon, lat, coords)
    if gtype == "MultiPolygon":
        return any(point_in_rings(lon, lat, poly) for poly in coords)
    raise GeoEtlError(f"Tipo de geometria não suportado: {gtype!r}")


def _scanline_widest_midpoint(rings: List[List[List[float]]]) -> Tuple[float, float]:
    """Retorna um ponto estritamente interno ao polígono por varredura horizontal.

    Equivalente determinístico ao ``InteriorPointArea`` do GEOS (``representative_point``).
    """
    all_ys = sorted({float(pt[1]) for ring in rings for pt in ring})
    if len(all_ys) < 2:
        raise GeoEtlError("Polígono degenerado sem extensão vertical.")

    miny, maxy = all_ys[0], all_ys[-1]
    y_center = (miny + maxy) * 0.5
    height = maxy - miny
    band_low = miny + 0.25 * height
    band_high = maxy - 0.25 * height

    mids = [(all_ys[i] + all_ys[i + 1]) * 0.5 for i in range(len(all_ys) - 1)]
    central_mids = [y for y in mids if band_low <= y <= band_high]
    candidates = central_mids if central_mids else mids

    best_width = -1.0
    best_dist = float("inf")
    best_point: Optional[Tuple[float, float]] = None

    for y in candidates:
        xs: List[float] = []
        for ring in rings:
            n = len(ring)
            for i in range(n):
                x1, y1 = float(ring[i][0]), float(ring[i][1])
                x2, y2 = float(ring[(i + 1) % n][0]), float(ring[(i + 1) % n][1])
                if (y1 > y) != (y2 > y):
                    xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for j in range(0, len(xs) - 1, 2):
            span = xs[j + 1] - xs[j]
            if span <= 0.0:
                continue
            dist = abs(y - y_center)
            if span > best_width or (span == best_width and dist < best_dist):
                best_width = span
                best_dist = dist
                best_point = ((xs[j] + xs[j + 1]) * 0.5, y)

    if best_point is None:
        raise GeoEtlError("Não foi possível localizar segmento interno pela varredura horizontal.")
    return round(best_point[0], 6), round(best_point[1], 6)


def deterministic_representative_point(geometry: Dict[str, Any]) -> Tuple[float, float]:
    """Calcula ponto interno determinístico sem depender de ``shapely``."""
    gtype = geometry.get("type")
    coords = geometry.get("coordinates") or []
    if gtype == "Polygon":
        rings = coords
    elif gtype == "MultiPolygon":
        if not coords:
            raise GeoEtlError("MultiPolygon vazio.")
        rings = max(coords, key=_polygon_area)
    else:
        raise GeoEtlError(f"Tipo de geometria não suportado: {gtype!r}")

    lon, lat = _scanline_widest_midpoint(rings)
    if not point_in_rings(lon, lat, rings):
        raise GeoEtlError(
            f"Ponto calculado ({lon}, {lat}) falhou na validação point_in_rings."
        )
    return lon, lat


def compute_representative_point(
    geometry: Dict[str, Any],
    *,
    prefer_shapely: bool = True,
) -> Tuple[List[float], str]:
    """Retorna ``([lon, lat], metodo)`` usando Shapely se disponível, ou fallback determinístico."""
    if prefer_shapely:
        try:
            from shapely.geometry import shape  # type: ignore[import-not-found]

            pt = shape(geometry).representative_point()
            return [round(float(pt.x), 6), round(float(pt.y), 6)], "shapely.representative_point"
        except ImportError:
            pass

    lon, lat = deterministic_representative_point(geometry)
    return [lon, lat], "deterministic_scanline_interior_point"


def build_geo_assets(
    malha_geojson: Dict[str, Any],
    localidades: List[Dict[str, Any]],
    *,
    prefer_shapely: bool = True,
    gerado_em: Optional[str] = None,
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Valida e constrói os dicionários finais de ``to_municipios.geojson`` e ``to_centroides.json``."""
    if not isinstance(malha_geojson, dict) or malha_geojson.get("type") != "FeatureCollection":
        raise GeoEtlError("Malha IBGE inválida: esperado GeoJSON FeatureCollection.")
    features_raw = malha_geojson.get("features")
    if not isinstance(features_raw, list):
        raise GeoEtlError("Malha IBGE inválida: 'features' ausente ou não é lista.")
    if len(features_raw) != TOTAL_MUNICIPIOS_TO:
        raise GeoEtlError(
            f"Esperados {TOTAL_MUNICIPIOS_TO} polígonos na malha IBGE, recebidos {len(features_raw)}."
        )

    if not isinstance(localidades, list) or len(localidades) != TOTAL_MUNICIPIOS_TO:
        raise GeoEtlError(
            f"Esperados {TOTAL_MUNICIPIOS_TO} municípios em Localidades IBGE, recebidos {len(localidades) if isinstance(localidades, list) else type(localidades).__name__}."
        )

    loc_by_code: Dict[str, str] = {}
    for item in localidades:
        code = str(item.get("id", "")).strip()
        nome = str(item.get("nome", "")).strip()
        if not code.isdigit() or len(code) != 7 or not code.startswith(UF_TOCANTINS):
            raise GeoEtlError(f"codigo_ibge inválido em Localidades IBGE: {code!r}")
        if not nome:
            raise GeoEtlError(f"Nome vazio em Localidades IBGE para código {code}.")
        loc_by_code[code] = nome

    if len(loc_by_code) != TOTAL_MUNICIPIOS_TO:
        raise GeoEtlError("Códigos IBGE duplicados em Localidades IBGE.")

    terr_by_key = {_chave_nome(m["nome"]): m for m in MUNICIPALITIES_DATA}
    if len(terr_by_key) != TOTAL_MUNICIPIOS_TO:
        raise GeoEtlError(
            f"MUNICIPALITIES_DATA tem {len(terr_by_key)} chaves únicas, esperado {TOTAL_MUNICIPIOS_TO}."
        )

    raw_bytes = json.dumps(malha_geojson, ensure_ascii=False, sort_keys=True).encode("utf-8")
    sha256_malha = hashlib.sha256(raw_bytes).hexdigest()
    timestamp = gerado_em or datetime.now(timezone.utc).replace(microsecond=0).isoformat()

    enriched_features: List[Dict[str, Any]] = []
    centroides: List[Dict[str, Any]] = []
    seen_codes: set[str] = set()
    metodos_usados: set[str] = set()

    for feat in features_raw:
        props = feat.get("properties") or {}
        codarea = str(props.get("codarea", "")).strip()
        if codarea not in loc_by_code:
            raise GeoEtlError(
                f"codarea {codarea!r} da malha ausente da lista oficial de Localidades IBGE."
            )
        if codarea in seen_codes:
            raise GeoEtlError(f"codarea duplicado na malha IBGE: {codarea!r}")
        seen_codes.add(codarea)

        nome_ibge = loc_by_code[codarea]
        terr_rec = terr_by_key.get(_chave_nome(nome_ibge))
        if terr_rec is None:
            raise GeoEtlError(
                f"Município {nome_ibge!r} ({codarea}) não encontrado em src/territorial.py."
            )

        geom = feat.get("geometry")
        if not isinstance(geom, dict):
            raise GeoEtlError(f"Feature {codarea} sem geometria válida.")

        bbox = compute_bbox(geom)
        label_point, metodo = compute_representative_point(
            geom, prefer_shapely=prefer_shapely
        )
        metodos_usados.add(metodo)

        enriched_features.append(
            {
                "type": "Feature",
                "properties": {
                    "codarea": codarea,
                    "codigo_ibge": int(codarea),
                    "nome": terr_rec["nome"],
                    "regiao": terr_rec.get("regiao"),
                },
                "geometry": geom,
            }
        )
        centroides.append(
            {
                "codigo_ibge": int(codarea),
                "codarea": codarea,
                "nome": terr_rec["nome"],
                "bbox": bbox,
                "label_point": label_point,
            }
        )

    if len(seen_codes) != TOTAL_MUNICIPIOS_TO:
        raise GeoEtlError(
            f"Cobertura final divergente: {len(seen_codes)} != {TOTAL_MUNICIPIOS_TO}."
        )

    enriched_features.sort(key=lambda f: f["properties"]["codarea"])
    centroides.sort(key=lambda c: c["codarea"])
    metodo_label = sorted(metodos_usados)[0] if len(metodos_usados) == 1 else "+".join(sorted(metodos_usados))

    geojson_out = {
        "type": "FeatureCollection",
        "_meta": {
            "fonte": FONTE_DESCRICAO,
            "url": MALHA_URL,
            "url_localidades": LOCALIDADES_URL,
            "uf": UF_TOCANTINS,
            "intrarregiao": "municipio",
            "qualidade": "intermediaria",
            "total_municipios": len(enriched_features),
            "sha256_malha": sha256_malha,
            "gerado_em": timestamp,
        },
        "features": enriched_features,
    }

    centroides_out = {
        "_meta": {
            "fonte": FONTE_DESCRICAO,
            "url": MALHA_URL,
            "url_localidades": LOCALIDADES_URL,
            "uf": UF_TOCANTINS,
            "total_municipios": len(centroides),
            "metodo_label_point": metodo_label,
            "alternativa_sem_shapely": ALTERNATIVA_SEM_SHAPELY,
            "sha256_malha": sha256_malha,
            "gerado_em": timestamp,
        },
        "municipios": centroides,
    }
    return geojson_out, centroides_out


def write_geo_assets(
    out_dir: Path,
    geojson_out: Dict[str, Any],
    centroides_out: Dict[str, Any],
) -> Tuple[Path, Path]:
    """Grava ``to_municipios.geojson`` e ``to_centroides.json`` em ``out_dir``."""
    out_dir.mkdir(parents=True, exist_ok=True)
    geojson_path = out_dir / "to_municipios.geojson"
    centroides_path = out_dir / "to_centroides.json"

    geojson_bytes = json.dumps(
        geojson_out, ensure_ascii=False, separators=(",", ":")
    ).encode("utf-8")
    centroides_bytes = (
        json.dumps(centroides_out, ensure_ascii=False, indent=2) + "\n"
    ).encode("utf-8")

    geojson_path.write_bytes(geojson_bytes)
    centroides_path.write_bytes(centroides_bytes)

    gz_size = len(gzip.compress(geojson_bytes))
    print(
        f"[geo] gravado {geojson_path} "
        f"({len(geojson_bytes) / 1024:.1f} KB bruto, {gz_size / 1024:.1f} KB gzip)"
    )
    print(
        f"[geo] gravado {centroides_path} "
        f"({len(centroides_bytes) / 1024:.1f} KB bruto, "
        f"metodo={centroides_out['_meta']['metodo_label_point']})"
    )
    return geojson_path, centroides_path


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="ETL geográfico oficial IBGE (UF 17 — Tocantins) -> src/static/geo/"
    )
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="Diretório de saída")
    parser.add_argument("--malha-file", type=Path, default=None, help="GeoJSON local opcional")
    parser.add_argument(
        "--localidades-file", type=Path, default=None, help="JSON local opcional de Localidades"
    )
    parser.add_argument("--timeout", type=float, default=20.0, help="Timeout HTTP em segundos")
    parser.add_argument(
        "--no-shapely",
        action="store_true",
        help="Força uso da alternativa determinística pura em Python mesmo se shapely existir",
    )
    args = parser.parse_args(argv)

    if args.malha_file is not None:
        malha = json.loads(args.malha_file.read_text(encoding="utf-8"))
    else:
        print(f"[fetch] {MALHA_URL}")
        malha = _fetch_json(MALHA_URL, timeout=args.timeout)

    if args.localidades_file is not None:
        localidades = json.loads(args.localidades_file.read_text(encoding="utf-8"))
    else:
        print(f"[fetch] {LOCALIDADES_URL}")
        localidades = _fetch_json(LOCALIDADES_URL, timeout=args.timeout)

    geojson_out, centroides_out = build_geo_assets(
        malha,
        localidades,
        prefer_shapely=not args.no_shapely,
    )
    write_geo_assets(args.out, geojson_out, centroides_out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
