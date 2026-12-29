"""Refaz o retrato que vem no projeto: ``python -m scripts.transparencia.ler``. A mudança entra por PR."""

from __future__ import annotations

import asyncio
import json
from collections import Counter

from src.transparencia import leituras


def main() -> None:
    antes = json.loads(leituras.ARQUIVO.read_text(encoding="utf-8")) if leituras.ARQUIVO.exists() else None
    d = asyncio.run(leituras.ler_todos(antes))
    provisorio = leituras.ARQUIVO.with_suffix(".novo")
    provisorio.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    provisorio.replace(leituras.ARQUIVO)
    print(len(d["municipios"]), "municípios;", dict(Counter((r, x["situacao"]) for m in d["municipios"].values() for r, x in m.items())))


if __name__ == "__main__":
    main()
