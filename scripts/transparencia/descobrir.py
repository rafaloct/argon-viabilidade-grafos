"""Refaz o registro dos portais municipais: ``python -m scripts.transparencia.descobrir``. Leva cerca de um minuto.

A mudança entra por PR. Município que não abriu nesta leitura fica com o que já tinha.
"""

from __future__ import annotations

import asyncio
import json
import sys
from collections import Counter
from datetime import datetime, timezone

from scripts.fontes import comum
from src import transparencia
from src.transparencia.cliente import Cliente
from src.transparencia.descoberta import descobrir


async def refazer() -> dict:
    centros = json.loads((comum.RAIZ / "src/static/geo/to_centroides.json").read_text(encoding="utf-8"))["municipios"]
    antes = json.loads(transparencia.ARQUIVO.read_text(encoding="utf-8"))["municipios"] if transparencia.ARQUIVO.exists() else {}
    # Cada município é outro servidor: dá para ler vários juntos sem pesar em nenhum.
    async with Cliente(ao_mesmo_tempo=24) as c:
        achados = await asyncio.gather(*[descobrir(c, m["nome"]) for m in centros])
    saida = {}
    for m, novo in zip(centros, achados):
        ibge = str(m["codigo_ibge"])
        saida[ibge] = novo or antes.get(ibge) or {
            "nome": m["nome"], "situacao": transparencia.SEM_ADAPTADOR, "motivo": "O portal não abriu na leitura.", "portal": "",
            "sistemas": [], "evidencias": [], "api": None}
        if novo is None:
            print(f"não abriu: {m['nome']}", file=sys.stderr)
        elif (velho := antes.get(ibge)) and (velho["situacao"], velho["sistemas"]) != (novo["situacao"], novo["sistemas"]):
            print(f"mudou: {m['nome']}: {velho['situacao']} {velho['sistemas']} -> {novo['situacao']} {novo['sistemas']}", file=sys.stderr)
    return transparencia.conferir({"conferido_em": datetime.now(timezone.utc).isoformat(timespec="seconds"), "municipios": dict(sorted(saida.items()))})


def main() -> None:
    d = asyncio.run(refazer())
    provisorio = transparencia.ARQUIVO.with_suffix(".novo")
    provisorio.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    provisorio.replace(transparencia.ARQUIVO)
    todos = d["municipios"].values()
    print(dict(Counter(m["situacao"] for m in todos)), dict(Counter(s for m in todos for s in m["sistemas"])),
          dict(Counter(m["api"]["adaptador"] for m in todos if m["api"])))


if __name__ == "__main__":
    main()
