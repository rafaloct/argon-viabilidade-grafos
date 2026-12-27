"""Situação de cada fonte pública: em dia, vencida, falhando ou desligada.

Desligado por padrão: só FONTES_SAUDE_ATIVO=true abre a rota. Apenas lê o que já está
guardado; nunca vai à fonte. Regras e limites: docs/OBSERVABILIDADE_FONTES.md.
"""

from __future__ import annotations

import logging
import os
import threading
import time
from datetime import datetime
from typing import Any, Optional

from src import opportunities_feed
from src.copia_local import COPIAS

logger = logging.getLogger(__name__)

FEED_VALIDADE_S = 36 * 3600      # o Radar recolhe uma vez por dia
PROBLEMAS = {"vencida", "falhando", "sem_leitura"}

_trava = threading.Lock()
_avisadas: dict[str, str] = {}


def ativo() -> bool:
    return os.environ.get("FONTES_SAUDE_ATIVO", "").strip().lower() in {"1", "true", "yes", "on"}


def _horas(segundos: Optional[float]) -> Optional[float]:
    return None if segundos is None else round(max(segundos, 0) / 3600, 1)


def _copias() -> list[dict[str, Any]]:
    saida = []
    for c in COPIAS:
        dados = c.ler() if c.ativa() else None
        idade = c.idade_s(dados) if dados else None
        falhou = c.falhou_em is not None
        if not c.ativa():
            situacao = "desligada"
        elif falhou:
            situacao = "falhando"
        elif idade is None:
            situacao = "sem_leitura"
        else:
            situacao = "vencida" if idade > c.validade_s else "em_dia"
        saida.append({"fonte": c.nome, "situacao": situacao, "tem_copia": dados is not None,
                      "idade_horas": _horas(idade), "validade_horas": _horas(c.validade_s)})
    return saida


def _radar() -> list[dict[str, Any]]:
    saida = []
    for nome, f in opportunities_feed.get_feed_status()["fontes"].items():
        idade = time.time() - datetime.fromisoformat(f["atualizado_em"]).timestamp()
        if f["status"] in {"sem_chave", "nao_configurado"}:
            situacao = "desligada"
        elif f["status"] != "ok":
            situacao = "falhando"
        else:
            situacao = "vencida" if idade > FEED_VALIDADE_S else "em_dia"
        saida.append({"fonte": f"radar {nome}", "situacao": situacao, "tem_copia": f["itens"] > 0,
                      "idade_horas": _horas(idade), "validade_horas": _horas(FEED_VALIDADE_S)})
    return saida


def saude() -> dict[str, Any]:
    if not ativo():
        return {"ativa": False}
    fontes = _copias() + _radar()
    problemas = [f for f in fontes if f["situacao"] in PROBLEMAS]
    _avisar(fontes)
    return {"ativa": True, "em_ordem": not problemas, "com_problema": len(problemas), "fontes": fontes}


def _avisar(fontes: list[dict[str, Any]]) -> None:
    """Registra só quando a situação muda, para não repetir a cada consulta."""
    with _trava:
        for f in fontes:
            antes, agora = _avisadas.get(f["fonte"]), f["situacao"]
            _avisadas[f["fonte"]] = agora
            if agora == antes:
                continue
            if agora in PROBLEMAS:
                logger.error("ALERTA fonte %s: %s (idade em horas: %s)", f["fonte"], agora, f["idade_horas"])
            elif antes in PROBLEMAS:
                logger.warning("fonte %s voltou: %s", f["fonte"], agora)
