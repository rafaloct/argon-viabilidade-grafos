"""Pontos das fontes oficiais no mapa da ficha do município.

Cada camada é um arquivo em ``src/fontes_oficiais/pontos/``, gerado por ``scripts/pontos_mapa.py``. O servidor só lê
o arquivo. **Desligado por padrão:** ``FONTES_PONTOS`` diz quais camadas ligam (ids separados por vírgula, ou
``todas``). Ligar em produção é decisão do Rafael, separada do merge.

Duas formas, e a proteção está no dado, não na tela:

- ``ponto``: lugar público com nome oficial (estação, unidade de conservação, obra pública);
- ``quadricula``: o que pode apontar um imóvel ou uma comunidade. Só a contagem por quadrado de cerca de 11 km, sem
  nome. Quando a camada tem ``minimo``, quadrado com menos registros não é desenhado: entra só no total.
"""

from __future__ import annotations

import json
import logging
import os
from datetime import datetime
from functools import lru_cache
from pathlib import Path

from fastapi import APIRouter, HTTPException

from src.fontes_oficiais import _IBGE_TO

logger = logging.getLogger(__name__)
router = APIRouter()
PASTA = Path(__file__).resolve().parent / "fontes_oficiais" / "pontos"
LADO = 0.1  # graus: cerca de 11 km
TEXTOS = ("id", "nome", "titulo", "pagina", "licenca", "base", "escala", "limite", "um", "varios")
# Na ordem da ficha. "trava" ajuda a ler o que pode travar; "lugar" é contexto.
ORDEM = ("deter", "embargos-ibama", "embargos-icmbio", "unidades", "indigenas", "quilombolas", "queimadas", "estacoes", "obras")
SENSIVEIS = {"embargos-ibama", "embargos-icmbio", "indigenas", "quilombolas"}


def conferir(d: dict) -> dict:
    """Recusa arquivo fora do contrato, inclusive o que mostraria ponto onde só cabe contagem."""
    faltam = [c for c in TEXTOS if not str(d.get(c) or "").strip()]
    if faltam:
        raise ValueError(f"faltam campos: {', '.join(faltam)}")
    if d["id"] not in ORDEM or d.get("grupo") not in {"trava", "lugar"} or d.get("forma") not in {"ponto", "quadricula"}:
        raise ValueError("camada, grupo ou forma desconhecida")
    minimo = int(d.get("minimo") or 1)
    if d["id"] in SENSIVEIS and (d["forma"] != "quadricula" or minimo < 3):
        raise ValueError("camada sensível só em quadrícula, com pelo menos 3 registros")
    datetime.fromisoformat(d["lido_em"])
    if not d.get("municipios"):
        raise ValueError("camada sem município")
    for ibge, m in d["municipios"].items():
        if int(ibge) not in _IBGE_TO:
            raise ValueError(f"município fora do Tocantins: {ibge}")
        if set(m) != {"total", "itens"}:
            raise ValueError(f"campo a mais ou a menos em {ibge}")
        no_mapa = 0
        for i in m["itens"]:
            if not (-51 < i["lon"] < -45.5 and -13.6 < i["lat"] < -5):
                raise ValueError(f"ponto fora do estado em {ibge}")
            if d["forma"] == "ponto":
                if set(i) != {"lon", "lat", "nome", "tipo"} or not i["nome"].strip():
                    raise ValueError(f"ponto inválido em {ibge}")
                no_mapa += 1
                continue
            # Centro de quadrado, sempre: coordenada solta aqui seria o lugar exato.
            if set(i) != {"lon", "lat", "n"} or any(abs(i[c] / LADO % 1 - 0.5) > 1e-6 for c in ("lon", "lat")):
                raise ValueError(f"quadrícula inválida em {ibge}")
            if i["n"] < minimo:
                raise ValueError(f"quadrícula abaixo do mínimo em {ibge}")
            no_mapa += i["n"]
        if no_mapa > m["total"]:
            raise ValueError(f"mapa com mais que o total em {ibge}")
    return d


@lru_cache(maxsize=None)
def _ler(caminho: Path) -> dict | None:
    try:
        return conferir(json.loads(caminho.read_text(encoding="utf-8")))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        logger.error("camada de pontos %s ignorada: %s", caminho.name, exc)
        return None


def ligadas() -> list[dict]:
    pedido = {p.strip().lower() for p in os.environ.get("FONTES_PONTOS", "").split(",") if p.strip()}
    return [d for i in ORDEM if ("todas" in pedido or i in pedido) and (PASTA / f"{i}.json").exists()
            and (d := _ler(PASTA / f"{i}.json"))]


def do_municipio(codigo_ibge: str) -> dict:
    """As camadas ligadas para um município. ``total`` 0 é ausência na base, não prova de que não existe."""
    vazio = {"total": 0, "itens": []}
    return {"lado": LADO, "camadas": [
        {**{c: d[c] for c in (*TEXTOS, "grupo", "forma", "lido_em")}, "minimo": int(d.get("minimo") or 1),
         **d["municipios"].get(codigo_ibge, vazio)} for d in ligadas()]}


@router.get("/territorial/pontos/{codigo_ibge}")
def territorial_pontos(codigo_ibge: int) -> dict:
    """Pontos e contagens por quadrícula das fontes oficiais ligadas, para o mapa da ficha."""
    if codigo_ibge not in _IBGE_TO:
        raise HTTPException(status_code=404, detail="Município fora do Tocantins.")
    return do_municipio(str(codigo_ibge))
