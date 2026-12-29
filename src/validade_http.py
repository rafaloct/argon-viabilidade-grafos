"""Etiqueta de versão (ETag) nas respostas públicas que o navegador baixava inteiras a cada visita.

``no-cache`` não proíbe guardar: manda perguntar antes de usar. Sem mudança, a resposta é um 304 sem corpo; com
mudança, vem a versão nova na hora. A tela nunca mostra dado mais velho por causa disto.
"""

from __future__ import annotations

import hashlib
import re

from fastapi import Request, Response

# Só leitura pública, igual para todo mundo. Rota com login, de estado ou de ação fica fora.
_ROTAS = re.compile(
    r"/(equipe|legado|manual|presets/to|costs/references|territorial/(municipalities(/[^/]+(/(opportunities|convenios|credito-rural|conab|ficha|transparencia))?)?"
    r"|opportunities|capag|fomento|codevasf|fontes-oficiais(/.+)?|pontos/\d+))")
LIMITE = 4 * 1024 * 1024


async def etiquetar(request: Request, call_next) -> Response:
    resposta = await call_next(request)
    if (request.method != "GET" or resposta.status_code != 200 or request.headers.get("authorization")
            or not _ROTAS.fullmatch(request.url.path)
            or "cache-control" in resposta.headers or "set-cookie" in resposta.headers):
        return resposta
    corpo = b"".join([p async for p in resposta.body_iterator])
    cabecalhos = dict(resposta.headers)
    if len(corpo) <= LIMITE:
        # Fraca de propósito: a Cloudflare comprime no caminho e mantém só a etiqueta fraca.
        etiqueta = f'W/"{hashlib.sha256(corpo).hexdigest()[:20]}"'
        cabecalhos.update({"etag": etiqueta, "cache-control": "no-cache"})
        pedidas = {e.strip() for e in request.headers.get("if-none-match", "").split(",")}
        if etiqueta in pedidas or etiqueta[2:] in pedidas:
            return Response(status_code=304, headers={"etag": etiqueta, "cache-control": "no-cache"})
    cabecalhos.pop("content-length", None)
    return Response(corpo, status_code=200, headers=cabecalhos)
