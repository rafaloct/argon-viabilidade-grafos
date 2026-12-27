"""Rotas internas da Embrapa AgroAPI, só para a equipe autenticada (operador+)."""

from __future__ import annotations

import threading
import time
from datetime import date
from typing import Any, Callable, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query

from src import auth, embrapa_agroapi as agro

router = APIRouter(prefix="/interno/agro", tags=["interno-agro"])

# O orçamento é da equipe inteira: uma pessoa (ou tela em laço) não o consome sozinha.
LIMITE_POR_PESSOA_HORA = 30
_pedidos: Dict[str, List[float]] = {}
_trava = threading.Lock()


def _com_limite(somente_cache: bool = Query(False),
                ctx: auth.AuthCtx = Depends(auth.require_role("operador"))) -> None:
    if somente_cache:
        return   # não sai chamada: não há orçamento a proteger
    agora = time.monotonic()
    with _trava:
        recentes = [t for t in _pedidos.get(ctx.user["id"], []) if agora - t < 3600]
        if len(recentes) >= LIMITE_POR_PESSOA_HORA:
            raise HTTPException(429, "Muitas consultas em uma hora. Tente mais tarde.")
        _pedidos[ctx.user["id"]] = recentes + [agora]


def _responder(consulta: Callable[..., Dict[str, Any]], *args: Any) -> Dict[str, Any]:
    try:
        return consulta(*args)
    except agro.AgroEntradaInvalida as exc:
        raise HTTPException(422, str(exc)) from None
    except agro.AgroGastariaQuota as exc:
        raise HTTPException(409, {"motivo": "gastaria_quota", "mensagem": str(exc), "custo": exc.custo}) from None
    except agro.AgroIndisponivel as exc:
        raise HTTPException(503, {"motivo": exc.motivo, "mensagem": str(exc)}) from None


@router.get("/situacao", dependencies=[Depends(auth.require_role("operador"))])
def situacao() -> dict:
    """Ligada ou não, consultas usadas e restantes. Não consulta a Embrapa."""
    return _responder(agro.situacao)


@router.get("/culturas", dependencies=[Depends(_com_limite)])
def culturas(somente_cache: bool = Query(False)) -> dict:
    """Com ``somente_cache=true`` nunca consulta a Embrapa: 409 com o ``custo`` se não estiver guardada."""
    return _responder(agro.culturas, somente_cache)


@router.get("/zarc", dependencies=[Depends(_com_limite)])
def zarc(municipio: str = Query(..., max_length=80), cultura_id: int = Query(..., ge=1),
         plantio: Optional[date] = Query(None), somente_cache: bool = Query(False)) -> dict:
    """``somente_cache`` como em ``/culturas``."""
    return _responder(agro.zarc, municipio, cultura_id, plantio, somente_cache)


@router.get("/clima", dependencies=[Depends(_com_limite)])
def clima(municipio: str = Query(..., max_length=80)) -> dict:
    return _responder(agro.clima, municipio)
