"""Compara o contrato gravado com o openapi atual do Obrasgov.br. Só leitura.

Sai com 1 se sumiu rota, filtro ou campo. Campo novo é só avisado.
Uso: python scripts/conferir_obrasgov.py
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import httpx

ARQUIVO = Path(__file__).resolve().parents[1] / "tests/fixtures/obrasgov_contrato.json"


def _campos(esquemas: dict, nome: str) -> dict:
    saida = {}
    for campo, tipo in esquemas[nome].get("properties", {}).items():
        dentro = re.search(r"schemas/(\w+Embedded)", json.dumps(tipo))
        saida[campo] = _campos(esquemas, dentro[1]) if dentro else None
    return saida


def contrato(openapi: dict) -> dict:
    rotas = {}
    for rota, metodos in openapi["paths"].items():
        g = metodos["get"]
        nome = re.search(r"schemas/(\w+)", json.dumps(g["responses"]["200"]))[1].removeprefix("Paginated")
        rotas[rota] = {"filtros": [p["name"] for p in g.get("parameters", [])],
                       "campos": _campos(openapi["components"]["schemas"], nome)}
    return rotas


def _plano(rotas: dict) -> set[str]:
    def campos(prefixo: str, d: dict):
        for k, v in d.items():
            yield f"{prefixo}.{k}"
            if v:
                yield from campos(f"{prefixo}.{k}", v)
    return {x for rota, r in rotas.items()
            for x in [rota, *(f"{rota}?{f}" for f in r["filtros"]), *campos(rota, r["campos"])]}


def main() -> int:
    gravado = json.loads(ARQUIVO.read_text(encoding="utf-8"))
    r = httpx.get(gravado["origem"], timeout=60)
    r.raise_for_status()
    antes, agora = _plano(gravado["rotas"]), _plano(contrato(r.json()))
    for x in sorted(agora - antes):
        print("novo:", x)
    for x in sorted(antes - agora):
        print("SUMIU:", x)
    print(f"{len(antes & agora)} itens iguais aos conferidos em {gravado['conferido_em']}.")
    return 1 if antes - agora else 0


if __name__ == "__main__":
    sys.exit(main())
