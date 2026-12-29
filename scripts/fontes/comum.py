"""O que os scripts das fontes oficiais têm em comum: rede, município e gravação."""

from __future__ import annotations

import json
import re
import sys
import time
import unicodedata
from contextvars import ContextVar
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import httpx

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))

from src import fontes_oficiais  # noqa: E402

# Grafias da fonte que diferem do nome no IBGE.
GRAFIAS = {
    "couto de magalhaes": "couto magalhaes",
    "fortaleza do tabocao": "tabocao",
    "pau darco": "pau d arco",
    "sao valerio da natividade": "sao valerio",
}


@dataclass
class Captura:
    """O que uma leitura baixou e montou. Com ela ligada, ``gravar`` não toca no arquivo do projeto."""

    brutos: list[bytes] = field(default_factory=list)
    dados: dict | None = None


captura: ContextVar[Captura | None] = ContextVar("captura", default=None)


def norm(nome: object) -> str:
    sem = unicodedata.normalize("NFKD", str(nome or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z]+", " ", sem).strip()


def municipios() -> dict[str, str]:
    """Nome sem acento -> código do IBGE, dos 139 municípios do Tocantins."""
    d = json.loads((RAIZ / "src/static/geo/to_centroides.json").read_text(encoding="utf-8"))
    return {norm(m["nome"]): str(m["codigo_ibge"]) for m in d["municipios"]}


def codigo(nome: object, tabela: dict[str, str]) -> str:
    """Código do IBGE; nome desconhecido é erro, nunca descarte calado."""
    n = norm(nome)
    achado = tabela.get(n) or tabela.get(GRAFIAS.get(n, ""))
    if not achado:
        raise ValueError(f"município desconhecido: {nome!r}")
    return achado


def pedir(url: str, params: dict | None = None, tentativas: int = 3) -> dict:
    """JSON da fonte. Erro dentro de uma resposta 200, comum no ArcGIS, também é erro."""
    for n in range(tentativas):
        try:
            r = httpx.get(url, params=params, timeout=60, follow_redirects=True)
            r.raise_for_status()
            d = r.json()
            if isinstance(d, dict) and d.get("error"):
                raise ValueError(f"a fonte devolveu erro: {d['error']}")
            if c := captura.get():
                c.brutos.append(r.content)
            return d
        except (httpx.HTTPError, ValueError):
            if n == tentativas - 1:
                raise
            time.sleep(2 * (n + 1))
    raise AssertionError


def linha(rotulo: str, valor: object, unidade: str) -> dict:
    return {"rotulo": rotulo, "valor": valor, "unidade": unidade}


def agora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def gravar(d: dict) -> Path:
    """Confere o contrato e grava. Arquivo inválido não substitui o anterior."""
    fontes_oficiais.conferir(d)
    if c := captura.get():
        c.dados = d
        return Path(f"{d['id']}.json")
    destino = fontes_oficiais.PASTA / f"{d['id']}.json"
    provisorio = destino.with_suffix(".novo")
    provisorio.write_text(json.dumps(d, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    provisorio.replace(destino)
    return destino
