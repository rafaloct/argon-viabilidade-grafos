"""Transparência municipal do Tocantins: que portal cada prefeitura usa e o que a API dele entrega.

O registro (``municipios.json``) sai da descoberta, que lê os próprios portais. Nada aqui é suposto: rota só entra se a
documentação pública daquele portal a descreve. Regras e limites: ``docs/TRANSPARENCIA_MUNICIPAL.md``.
"""

from __future__ import annotations

import json
import re
import unicodedata
from functools import lru_cache
from pathlib import Path
from typing import Any

ARQUIVO = Path(__file__).with_name("municipios.json")

CONFIRMADA = "confirmada"          # documentação pública e resposta sem credencial
API_PENDENTE = "api_pendente"      # sistema conhecido, mas a API pede credencial ou não tem documentação pública
SEM_ADAPTADOR = "sem_adaptador"    # nenhum sistema conhecido foi achado
SITUACOES = (CONFIRMADA, API_PENDENTE, SEM_ADAPTADOR)

SISTEMAS = {"nucleogov": "NucleoGov", "barco_digital": "Barco Digital", "megasoft": "Megasoft", "7focus": "7Focus",
            "govweb": "GovWeb", "prodata": "Prodata", "swagger": "Swagger"}


def norm(nome: object) -> str:
    sem = unicodedata.normalize("NFKD", str(nome or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z]", "", sem)


def conferir(d: dict) -> dict:
    """Recusa registro fora do contrato."""
    for ibge, m in d["municipios"].items():
        if m["situacao"] not in SITUACOES or not m["nome"] or not str(ibge).startswith("17"):
            raise ValueError(f"registro inválido em {ibge}")
        if set(m["sistemas"]) - set(SISTEMAS):
            raise ValueError(f"sistema desconhecido em {ibge}")
        if (m["situacao"] == CONFIRMADA) != bool(m.get("api")):
            raise ValueError(f"situação e API não combinam em {ibge}")
        if m["situacao"] != CONFIRMADA and not m["motivo"]:
            raise ValueError(f"falta o motivo em {ibge}")
    if len(d["municipios"]) != 139:
        raise ValueError("o registro tem de cobrir os 139 municípios")
    return d


@lru_cache(maxsize=1)
def registro() -> dict[str, Any]:
    return conferir(json.loads(ARQUIVO.read_text(encoding="utf-8")))


def achar(municipio: object) -> dict[str, Any] | None:
    """Pelo código do IBGE ou pelo nome, com ou sem acento e sem o “do Tocantins”. Nome que serve para dois não acha."""
    todos, pedido = registro()["municipios"], str(municipio or "").strip()
    if pedido in todos:
        return {"codigo_ibge": int(pedido), **todos[pedido]}
    n = norm(pedido)
    if not n:
        return None
    exatos = [i for i, m in todos.items() if norm(m["nome"]) == n]
    curtos = [i for i, m in todos.items() if re.sub(r"d[oe]tocantins$", "", norm(m["nome"])) == n]
    achados = exatos or curtos
    return {"codigo_ibge": int(achados[0]), **todos[achados[0]]} if len(achados) == 1 else None
