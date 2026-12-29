"""Empacota uma camada estável de ``src/geo_camadas.py`` em um arquivo PMTiles, com a versão no nome.

    pip install pmtiles==3.8.2 && python -m scripts.pmtiles_camadas municipios PASTA

Um arquivo só, lido aos pedaços pelo navegador (HTTP Range), sem servidor de mapa. **Nenhuma tela usa ainda.**
"""

from __future__ import annotations

import gzip
import math
import sys
from pathlib import Path

from src import geo_camadas

ZOOM_MAX = 9  # acima disso o mapa amplia o último bloco; a malha é simplificada e não ganha detalhe


def blocos(ident: str, ate: int = ZOOM_MAX):
    """(z, x, y, corpo) dos blocos com conteúdo."""
    camada = geo_camadas.CAMADAS[ident]
    p = camada.pronta()
    x1, y1 = min(f[3][0] for f in p.feicoes), min(f[3][1] for f in p.feicoes)
    x2, y2 = max(f[3][2] for f in p.feicoes), max(f[3][3] for f in p.feicoes)
    for z in range(camada.zoom[0], ate + 1):
        for x in range(math.floor(x1 * 2 ** z), math.floor(x2 * 2 ** z) + 1):
            for y in range(math.floor(y1 * 2 ** z), math.floor(y2 * 2 ** z) + 1):
                if corpo := geo_camadas.desenhar(camada, p, z, x, y):
                    yield z, x, y, corpo


def gerar(ident: str, pasta: Path) -> Path:
    from pmtiles.tile import Compression, TileType, zxy_to_tileid
    from pmtiles.writer import Writer
    camada = geo_camadas.CAMADAS[ident]
    destino = pasta / f"{ident}.{camada.pronta().versao}.pmtiles"
    pasta.mkdir(parents=True, exist_ok=True)
    with destino.open("wb") as f:
        w = Writer(f)
        maior = quantos = 0
        for i, corpo in sorted((zxy_to_tileid(z, x, y), c) for z, x, y, c in blocos(ident)):
            g = gzip.compress(corpo, mtime=0)
            w.write_tile(i, g)
            maior, quantos = max(maior, len(g)), quantos + 1
        w.finalize({"tile_type": TileType.MVT, "tile_compression": Compression.GZIP, "min_zoom": camada.zoom[0], "max_zoom": ZOOM_MAX,
                    "min_lon_e7": int(-50.8e7), "min_lat_e7": int(-13.5e7), "max_lon_e7": int(-45.6e7), "max_lat_e7": int(-5.1e7),
                    "center_zoom": 6, "center_lon_e7": int(-48.3e7), "center_lat_e7": int(-9.5e7)},
                   {"name": camada.nome, "attribution": camada.credito,
                    "vector_layers": [{"id": ident, "fields": {c: "" for c in camada.campos}}]})
    print(f"{destino.name}: {destino.stat().st_size/1024:.0f} KB, {quantos} blocos, maior bloco {maior/1024:.1f} KB")
    return destino


if __name__ == "__main__":
    gerar(sys.argv[1], Path(sys.argv[2]))
