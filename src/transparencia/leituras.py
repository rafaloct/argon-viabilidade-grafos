"""O que a ficha mostra do portal de cada prefeitura: um retrato gravado, lido em segundo plano.

Abrir a ficha nunca consulta portal. ``TRANSPARENCIA_MUNICIPAL=true`` mostra o retrato que vem no projeto;
``TRANSPARENCIA_ATUALIZAR=true`` faz o servidor reler os portais uma vez por dia e guardar no volume.
Cada recurso tem a própria hora: o que falhar fica com a última leitura boa, e o erro aparece.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import textwrap
import threading
import time
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any, Optional

from src.transparencia import CONFIRMADA, SISTEMAS, registro
from src.transparencia.adaptadores import RECURSOS, dia
from src.transparencia.cliente import Cliente
from src.transparencia.servico import consultar_dados_abertos

logger = logging.getLogger(__name__)
ARQUIVO = Path(__file__).with_name("leituras.json")
PASTA_PADRAO = Path("/app/estado")   # volume que sobrevive à publicação
DIA_S, VALIDADE = 86_400, timedelta(days=7)
POR_ANO = {"licitacoes", "contratos", "dispensas"}
SESSOES = 5


def _ligada(nome: str) -> bool:
    return os.environ.get(nome, "").strip().lower() in {"1", "true", "yes", "on"}


def ativa() -> bool:
    return _ligada("TRANSPARENCIA_MUNICIPAL")


def hoje_brasilia() -> date:
    return (datetime.now(timezone.utc) - timedelta(hours=3)).date()


async def _licitacoes_abertas(c: Cliente, ibge: str, ano: int, hoje: date) -> dict[str, Any]:
    """Quantas do ano mostrado o portal marca como abertas, e as próximas datas. Vazio se o portal não documenta o filtro.

    Licitação numerada em um ano tem sessão no seguinte: as datas vêm do ano corrente e do anterior.
    """
    lidas = dict(zip((hoje.year, hoje.year - 1), await asyncio.gather(*[
        consultar_dados_abertos(c, ibge, "licitacoes", a, 1, 50, True) for a in (hoje.year, hoje.year - 1)])))
    r = lidas[ano]
    if r["situacao"] != "ok" or r["total"] is None:
        return {}
    sessoes = []
    for x in [x for lida in lidas.values() if lida["situacao"] == "ok" for x in lida["registros"]]:
        quando = max((d for k in ("data_abertura", "data_julgamento") if (d := dia(x.get(k)))), default=None)
        if quando and quando >= hoje:
            sessoes.append({"data": quando.isoformat(), "numero": str(x.get("numero") or ""), "modalidade": str(x.get("modalidade") or ""),
                            "objeto": textwrap.shorten(str(x.get("descricao") or x.get("objeto") or ""), 240, placeholder="…")})
    # Portal que ignore o filtro de ano devolveria a mesma licitação nas duas leituras.
    unicas = {tuple(s.values()): s for s in sessoes}.values()
    return {"abertas": r["total"], "sessoes": sorted(unicas, key=lambda s: s["data"])[:SESSOES]}


async def ler_municipio(c: Cliente, ibge: str, recursos: list[str], antes: dict, hoje: date) -> dict[str, Any]:
    async def um(recurso: str) -> tuple[str, dict]:
        ano = hoje.year if recurso in POR_ANO else None
        r = await consultar_dados_abertos(c, ibge, recurso, ano, 1, 1)
        if r["situacao"] == "falha_no_portal" and "filtro" in r["motivo"]:
            ano, r = None, await consultar_dados_abertos(c, ibge, recurso, None, 1, 1)
        elif ano and r["situacao"] == "ok" and not r["total"]:
            # Começo de ano: sem nada no corrente, vale o anterior, com o ano escrito na tela.
            passado = await consultar_dados_abertos(c, ibge, recurso, ano - 1, 1, 1)
            if passado["situacao"] == "ok" and passado["total"]:
                ano, r = ano - 1, passado
        if r["situacao"] != "ok":
            velho = antes.get(recurso) or {}
            return recurso, {**velho, "situacao": velho.get("situacao", "falha"), "erro": r["motivo"]}
        novo = {"situacao": "lida" if r["total"] else "vazia", "total": r["total"] or None, "ano": ano, "lido_em": r["origem"]["lido_em"], "erro": ""}
        if recurso == "licitacoes" and r["total"] and ano:
            novo |= await _licitacoes_abertas(c, ibge, ano, hoje)
        return recurso, novo
    return dict(await asyncio.gather(*[um(r) for r in recursos]))


async def ler_todos(antes: Optional[dict] = None, cliente: Optional[Cliente] = None, hoje: Optional[date] = None) -> dict[str, Any]:
    velhos, hoje = (antes or {}).get("municipios", {}), hoje or hoje_brasilia()
    alvos = {i: [r for r in m["api"]["rotas"] if r in RECURSOS] for i, m in registro()["municipios"].items() if m["situacao"] == CONFIRMADA}
    async with cliente or Cliente(ao_mesmo_tempo=16) as c:
        lidos = await asyncio.gather(*[ler_municipio(c, i, rs, velhos.get(i, {}), hoje) for i, rs in alvos.items()])
    return {"lido_em": datetime.now(timezone.utc).isoformat(timespec="seconds"), "municipios": dict(zip(alvos, lidos))}


def _copia() -> Optional[Path]:
    pedido = os.environ.get("TRANSPARENCIA_COPIA_PATH", "").strip()
    return Path(pedido) if pedido else PASTA_PADRAO / "transparencia.json" if PASTA_PADRAO.is_dir() else None


@lru_cache(maxsize=4)
def _abrir(caminho: Path, _mudou: float) -> Optional[dict]:
    try:
        d = json.loads(caminho.read_text(encoding="utf-8"))
        datetime.fromisoformat(d["lido_em"])
        return d if isinstance(d["municipios"], dict) else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def atual() -> dict[str, Any]:
    """O retrato mais novo entre o do projeto e o do volume. Cópia quebrada não derruba a tela."""
    achados = [d for p in (ARQUIVO, _copia()) if p and p.exists() and (d := _abrir(p, p.stat().st_mtime))]
    return max(achados, key=lambda d: datetime.fromisoformat(d["lido_em"]), default={"lido_em": None, "municipios": {}})


def consultar(ibge: object, agora: Optional[datetime] = None) -> dict[str, Any]:
    m = registro()["municipios"].get(str(ibge))
    if not ativa() or m is None:
        return {"ativa": False}
    agora = agora or datetime.now(timezone.utc)
    hoje = (agora - timedelta(hours=3)).date().isoformat()
    api, recursos = m["api"], []
    for ident, r in atual()["municipios"].get(str(ibge), {}).items() if api else ():
        antiga = bool(r.get("lido_em")) and agora - datetime.fromisoformat(r["lido_em"]) > VALIDADE
        # Sessão que já passou some sozinha, mesmo sem leitura nova.
        extra = {"sessoes": [s for s in r["sessoes"] if s["data"] >= hoje]} if "sessoes" in r else {}
        recursos.append({"id": ident, "nome": RECURSOS[ident], **r, **extra, "antiga": antiga})
    return {"ativa": True, "situacao": m["situacao"], "motivo": m["motivo"], "portal": m["portal"], "sistemas": [SISTEMAS[s] for s in m["sistemas"]],
            "api": SISTEMAS[api["adaptador"]] if api else "", "documentacao": api["documentacao"] if api else "",
            "conferido_em": registro()["conferido_em"], "recursos": recursos}


def atualizar() -> bool:
    """Relê os portais e guarda no volume. Sem volume não há onde guardar, e nada é lido."""
    destino = _copia()
    if destino is None:
        return False
    novo = asyncio.run(ler_todos(atual()))
    provisorio = destino.with_name(f"{destino.name}.{os.getpid()}.novo")
    provisorio.write_text(json.dumps(novo, ensure_ascii=False), encoding="utf-8")
    os.replace(provisorio, destino)
    return True


def atualiza_sozinha() -> bool:
    return ativa() and _ligada("TRANSPARENCIA_ATUALIZAR") and _copia() is not None


def na_hora() -> bool:
    """Passou um dia da última leitura, ou este servidor nunca leu: a primeira sai logo que a chave é ligada."""
    copia, lido = _copia(), atual()["lido_em"]
    if copia is None or not lido or not copia.exists():
        return copia is not None
    return (datetime.now(timezone.utc) - datetime.fromisoformat(lido)).total_seconds() >= DIA_S


def iniciar() -> bool:
    if not atualiza_sozinha():
        return False

    def ciclo() -> None:
        while True:
            if na_hora():
                try:
                    atualizar()
                except Exception as exc:  # noqa: BLE001 - a tarefa de fundo não pode morrer
                    logger.warning("transparência municipal: leitura falhou (%s)", type(exc).__name__)
            time.sleep(3600)

    threading.Thread(target=ciclo, daemon=True, name="transparencia").start()
    return True
