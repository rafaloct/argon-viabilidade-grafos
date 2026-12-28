"""A ficha do município em um pedido só (docs/FICHA_ROTA_UNICA.md).

Cada seção devolve em ``dados`` o mesmo que a rota própria dela devolve hoje. As seções correm ao
mesmo tempo e com prazo: fonte lenta ou com erro vira ``indisponivel`` e não segura as outras.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as Demorou

from fastapi import APIRouter, HTTPException

from src import conab_referencias, fomento_sources, territorial

logger = logging.getLogger(__name__)
router = APIRouter(tags=["ficha"])

PRAZO_S = 8.0

# Fonte nova entra com uma linha aqui: id -> (leitura a partir do perfil, como saber o estado).
# Quem lê deve usar cache próprio; aqui nada é guardado.
Leitura = Callable[[dict], dict]
Estado = Callable[[dict], str]
SECOES: dict[str, tuple[Leitura, Estado]] = {
    "credito_rural": (
        lambda p: fomento_sources.get_credito_rural_municipio(p["nome"]),
        lambda d: "ok" if d.get("disponivel") else "indisponivel",
    ),
    "conab": (
        lambda p: {"municipio": p["nome"], **conab_referencias.consultar(p.get("codigo_ibge"))},
        lambda d: "desligada" if not d.get("ativa") else "ok" if d.get("situacao") == "pronta" else "indisponivel",
    ),
}

# Fixo e pequeno: leitura que passa do prazo termina sozinha e enche o cache da fonte.
_grupo = ThreadPoolExecutor(max_workers=8, thread_name_prefix="ficha")


def montar(perfil: dict, prazo_s: float = PRAZO_S) -> dict:
    fim = time.monotonic() + prazo_s
    pedidos = {ident: _grupo.submit(ler, perfil) for ident, (ler, _) in SECOES.items()}
    secoes = {}
    for ident, pedido in pedidos.items():
        try:
            dados = pedido.result(timeout=max(0.0, fim - time.monotonic()))
            secoes[ident] = {"estado": SECOES[ident][1](dados), "dados": dados}
        except Demorou:
            pedido.cancel()
            secoes[ident] = {"estado": "indisponivel", "motivo": "a fonte demorou a responder", "dados": None}
        except Exception as exc:  # noqa: BLE001 - uma fonte com erro não derruba a ficha
            # O texto do erro pode trazer endereço interno: só o tipo vai para o log.
            logger.warning("ficha: seção %s falhou (%s)", ident, type(exc).__name__)
            secoes[ident] = {"estado": "indisponivel", "motivo": "falha ao ler a fonte", "dados": None}
    return {"municipio": perfil, "secoes": secoes}


@router.get("/territorial/municipalities/{name}/ficha")
def territorial_municipality_ficha(name: str) -> dict:
    """Perfil do município e, em ``secoes``, o que cada fonte da ficha respondeu."""
    perfil = territorial.get_municipality_profile(name)
    if perfil is None:
        raise HTTPException(status_code=404, detail=f"Município '{name}' não encontrado no Tocantins.")
    return montar(perfil)
