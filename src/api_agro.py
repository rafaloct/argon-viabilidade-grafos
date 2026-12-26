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


def _com_limite(ctx: auth.AuthCtx = Depends(auth.require_role("operador"))) -> None:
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
    except agro.AgroIndisponivel as exc:
        raise HTTPException(503, {"motivo": exc.motivo, "mensagem": str(exc)}) from None


@router.get("/situacao", dependencies=[Depends(auth.require_role("operador"))])
def situacao() -> dict:
    """Ligada ou não, consultas usadas e restantes. Não consulta a Embrapa."""
    return _responder(agro.situacao)


@router.get("/culturas", dependencies=[Depends(_com_limite)])
def culturas() -> dict:
    return _responder(agro.culturas)


@router.get("/zarc", dependencies=[Depends(_com_limite)])
def zarc(municipio: str = Query(..., max_length=80), cultura_id: int = Query(..., ge=1),
         plantio: Optional[date] = Query(None)) -> dict:
    return _responder(agro.zarc, municipio, cultura_id, plantio)


@router.get("/clima", dependencies=[Depends(_com_limite)])
def clima(municipio: str = Query(..., max_length=80)) -> dict:
    return _responder(agro.clima, municipio)
