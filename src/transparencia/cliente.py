"""Pedidos aos portais: poucos ao mesmo tempo, com prazo, nova tentativa espaçada, memória curta e só no host do registro."""

from __future__ import annotations

import asyncio
import json
import time
from collections import OrderedDict
from datetime import datetime, timezone
from typing import Any, Optional
from urllib.parse import urlsplit

import httpx

AGENTE = "Mozilla/5.0 (compatible; DesenvolveTO/1.0)"
PRAZO_S, TENTATIVAS, ESPERA_S = 20.0, 3, 1.0
AO_MESMO_TEMPO, POR_PORTAL = 8, 2
MEMORIA_S, MEMORIA_ITENS = 900, 256
LIMITE_BYTES = 5 * 1024 * 1024
_REPETE = {429, 500, 502, 503, 504}


class FalhaPortal(Exception):
    """Motivo já em português, sem endereço nem detalhe técnico."""


class Cliente:
    def __init__(self, transporte: Optional[httpx.AsyncBaseTransport] = None, espera_s: float = ESPERA_S,
                 ao_mesmo_tempo: int = AO_MESMO_TEMPO) -> None:
        self._http = httpx.AsyncClient(timeout=httpx.Timeout(PRAZO_S, connect=8), headers={"User-Agent": AGENTE},
                                       follow_redirects=False, transport=transporte)
        self._geral, self._portais = asyncio.Semaphore(ao_mesmo_tempo), {}
        self._memoria: OrderedDict[str, tuple[float, Any, str]] = OrderedDict()
        self._espera_s = espera_s

    async def __aenter__(self) -> "Cliente":
        return self

    async def __aexit__(self, *_: object) -> None:
        await self._http.aclose()

    async def _tentar(self, metodo: str, url: str, **k: Any) -> httpx.Response:
        portal = self._portais.setdefault(urlsplit(url).netloc, asyncio.Semaphore(POR_PORTAL))
        for n in range(TENTATIVAS):
            ultima = n == TENTATIVAS - 1
            try:
                async with self._geral, portal:
                    r = await self._http.request(metodo, url, **k)
                if r.status_code not in _REPETE or ultima:
                    return r
                pedida = r.headers.get("retry-after", "")
                espera = min(float(pedida), 10.0) if pedida.isdigit() else self._espera_s * 2 ** n
            except httpx.TimeoutException:
                if ultima:
                    raise FalhaPortal("o portal demorou demais") from None
                espera = self._espera_s * 2 ** n
            except httpx.HTTPError:
                if ultima:
                    raise FalhaPortal("o portal não respondeu") from None
                espera = self._espera_s * 2 ** n
            await asyncio.sleep(espera)
        raise AssertionError

    async def json(self, metodo: str, url: str, *, params: Optional[dict] = None, corpo: Optional[dict] = None,
                   cabecalhos: Optional[dict] = None) -> tuple[Any, str, bool]:
        """(dados, hora da leitura, veio da memória). Erro do portal nunca vira lista vazia."""
        chave = json.dumps([metodo, url, params, corpo], sort_keys=True)
        guardado = self._memoria.get(chave)
        if guardado and time.monotonic() - guardado[0] < MEMORIA_S:
            return guardado[1], guardado[2], True
        r = await self._tentar(metodo, url, params=params, json=corpo, headers={"Accept": "application/json", **(cabecalhos or {})})
        if r.status_code in {401, 403}:
            raise FalhaPortal("o portal recusou o pedido sem credencial")
        if r.status_code != 200:
            raise FalhaPortal(f"o portal respondeu com erro ({r.status_code})")
        if len(r.content) > LIMITE_BYTES:
            raise FalhaPortal("a resposta passou do tamanho aceito")
        try:
            dados = r.json()
        except ValueError:
            raise FalhaPortal("o portal respondeu fora do formato documentado") from None
        lido_em = datetime.now(timezone.utc).isoformat(timespec="seconds")
        self._memoria[chave] = (time.monotonic(), dados, lido_em)
        while len(self._memoria) > MEMORIA_ITENS:
            self._memoria.popitem(last=False)
        return dados, lido_em, False

    async def pagina(self, url: str) -> Optional[str]:
        """HTML de uma página pública, seguindo o redirecionamento; nulo se não abriu. Só a descoberta usa."""
        try:
            async with self._geral:
                r = await self._http.get(url, follow_redirects=True)
            return r.text if r.status_code == 200 else None
        except httpx.HTTPError:
            return None
