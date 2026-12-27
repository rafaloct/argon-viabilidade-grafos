"""Fontes oficiais por município: um arquivo por fonte, com origem, data e limite.

Cada fonte é um JSON em ``dados/<id>.json``, gravado pelo script dela em
``scripts/fontes/``. O servidor não consulta o órgão: lê só a cópia gravada. Assim a
tela nunca espera pela fonte e nada de pessoa passa por aqui.

Desligado por padrão. ``FONTES_OFICIAIS=bndes,ibama`` liga só as citadas;
``FONTES_OFICIAIS=todas`` liga todas. Contrato: ``docs/FONTES_OFICIAIS.md``.
"""

from __future__ import annotations

import json
import logging
import os
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path

from fastapi import APIRouter, HTTPException

logger = logging.getLogger(__name__)

PASTA = Path(__file__).with_name("dados")
UNIDADES = {"rs", "ha", "n", "texto"}
TEXTOS = ("id", "nome", "titulo", "pagina", "licenca", "definicao", "limite", "vazio")
_IBGE_TO = range(1_700_000, 1_800_000)

router = APIRouter(tags=["fontes oficiais"])


def conferir(d: dict) -> dict:
    """Recusa arquivo fora do contrato. Erro aqui é de quem gravou, não da fonte."""
    faltam = [c for c in TEXTOS if not str(d.get(c) or "").strip()]
    if faltam:
        raise ValueError(f"faltam campos: {', '.join(faltam)}")
    if d.get("situacao") not in {"lida", "sem_leitura"}:
        raise ValueError("situação desconhecida")
    if d["situacao"] == "sem_leitura":
        if d.get("municipios") or not str(d.get("motivo") or "").strip():
            raise ValueError("fonte sem leitura pede motivo e não traz dado")
        return d
    if not str(d.get("base") or "").strip() or int(d.get("validade_dias") or 0) <= 0:
        raise ValueError("faltam a data-base ou a validade")
    datetime.fromisoformat(d["lido_em"])
    if not d.get("municipios"):
        raise ValueError("fonte lida sem nenhum município")
    for ibge, linhas in d["municipios"].items():
        if int(ibge) not in _IBGE_TO:
            raise ValueError(f"município fora do Tocantins: {ibge}")
        for linha in linhas:
            if set(linha) != {"rotulo", "valor", "unidade"} or linha["unidade"] not in UNIDADES:
                raise ValueError(f"linha inválida em {ibge}")
            esperado = str if linha["unidade"] == "texto" else (int, float)
            if isinstance(linha["valor"], bool) or not isinstance(linha["valor"], esperado):
                raise ValueError(f"valor inválido em {ibge}: {linha['rotulo']}")
    return d


@lru_cache(maxsize=None)
def _ler(caminho: Path) -> dict | None:
    try:
        d = conferir(json.loads(caminho.read_text(encoding="utf-8")))
        if d["id"] != caminho.stem:
            raise ValueError("o id não bate com o nome do arquivo")
        return d
    except (OSError, ValueError, KeyError, TypeError) as exc:
        logger.error("fonte oficial %s ignorada: %s", caminho.name, exc)
        return None


def ligadas() -> list[dict]:
    """As fontes pedidas em FONTES_OFICIAIS que têm arquivo válido."""
    pedido = {p.strip().lower() for p in os.environ.get("FONTES_OFICIAIS", "").split(",") if p.strip()}
    if not pedido:
        return []
    return [d for c in sorted(PASTA.glob("*.json"))
            if ("todas" in pedido or c.stem in pedido) and (d := _ler(c))]


def _resumo(d: dict, agora: datetime) -> dict:
    lida = d["situacao"] == "lida"
    return {
        **{c: d[c] for c in TEXTOS},
        **{c: d.get(c) or "" for c in ("situacao", "motivo", "base", "lido_em", "intermediario")},
        # A leitura pode ser de hoje e a base, velha: quem gravou diz em "base_antiga".
        "pode_haver_mais_nova": lida
        and (d.get("base_antiga") is True
             or agora - datetime.fromisoformat(d["lido_em"]) > timedelta(days=int(d["validade_dias"]))),
        "municipios_com_registro": sum(1 for v in d["municipios"].values() if v) if lida else 0,
        # Fonte que só tem nomes (terra indígena, unidade federal) não pinta o mapa.
        "camada": lida and any(_principal(d, v) for v in d["municipios"].values()),
    }


def consultar(ibge: str | None = None, agora: datetime | None = None) -> dict:
    agora = agora or datetime.now(timezone.utc)
    fontes = []
    for d in ligadas():
        r = _resumo(d, agora)
        if ibge is not None:
            r["linhas"] = (d.get("municipios") or {}).get(ibge, [])
        fontes.append(r)
    return {"ativa": bool(fontes), "fontes": fontes}


def _principal(d: dict, linhas: list[dict]) -> dict | None:
    """A contagem que resume o município. Nas queimadas, a do ano corrente vem por último."""
    contagens = [x for x in linhas if x["unidade"] == "n"]
    if not contagens:
        return None
    return contagens[-1] if d["id"] == "queimadas" else contagens[0]


def _faixas(valores: list[float]) -> list[dict]:
    """Até quatro faixas com número parecido de municípios. Valor repetido não divide faixa."""
    v = sorted(valores)
    topos = sorted({v[len(v) * i // 4] for i in (1, 2, 3)} | {v[-1]})
    return [{"de": v[0] if i == 0 else topos[i - 1] + 1, "ate": topo} for i, topo in enumerate(topos)]


def camada(ident: str, agora: datetime | None = None) -> dict | None:
    """Um número por município, para o mapa. None se a fonte está desligada ou não tem contagem."""
    d = next((f for f in ligadas() if f["id"] == ident and f["situacao"] == "lida"), None)
    if d is None:
        return None
    por = {ibge: x for ibge, linhas in d["municipios"].items() if (x := _principal(d, linhas))}
    if not por:
        return None
    valores = {ibge: x["valor"] for ibge, x in por.items()}
    # Quem não está em "valores" não tem registro na base: a tela não mostra zero.
    return {**_resumo(d, agora or datetime.now(timezone.utc)), "medida": next(iter(por.values()))["rotulo"],
            "valores": valores, "total": sum(valores.values()), "faixas": _faixas(list(valores.values()))}


@router.get("/territorial/fontes-oficiais")
def territorial_fontes_oficiais() -> dict:
    """Estado, data e licença de cada fonte ligada."""
    return consultar()


@router.get("/territorial/fontes-oficiais/camadas/{ident}")
def territorial_fontes_oficiais_camada(ident: str) -> dict:
    """Uma fonte ligada como camada do mapa: valor por município e faixas da legenda."""
    if (d := camada(ident)) is None:
        raise HTTPException(status_code=404, detail="Camada desligada ou inexistente.")
    return d


@router.get("/territorial/fontes-oficiais/{codigo_ibge}")
def territorial_fontes_oficiais_municipio(codigo_ibge: int) -> dict:
    """O que cada fonte ligada registra para um município do Tocantins."""
    return consultar(str(codigo_ibge))
