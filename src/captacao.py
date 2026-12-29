"""Leitura das fontes públicas em segundo plano: o bruto vai para o bucket, o resumo para o banco.

Desligado por padrão: só ``CAPTACAO_ATIVA=true`` liga, e ainda depende da proposta 026 aplicada no banco e de cada
fonte ativa na tabela. **A tela não usa este resultado.** Ela segue nos arquivos do projeto até o Rafael decidir.

Uma volta: pega uma fonte da fila, lê, guarda o bruto com o endereço do próprio conteúdo
(``captacao/<fonte>/<sha256>.json.gz``) e registra. Conteúdo igual ao da última leitura não é guardado de novo.
"""

from __future__ import annotations

import gzip
import hashlib
import logging
import os
import threading
import time
from importlib import import_module
from typing import Any, Callable, Optional

import httpx

from src import db, r2

logger = logging.getLogger("desenvolveto.captacao")
FONTES = ("ibama", "icmbio", "funai", "incra", "ana")
ESPERA_S = 600
_ultima: dict[str, Any] = {"em": None, "erro": None}


def ativa() -> bool:
    return os.environ.get("CAPTACAO_ATIVA", "").strip().lower() in {"1", "true", "yes", "on"}


def motivo(exc: Exception) -> str:
    """O erro em português e sem endereço, que pode trazer parâmetro."""
    if isinstance(exc, httpx.HTTPStatusError):
        c = exc.response.status_code
        return f"a fonte recusou a leitura ({c})" if c in {401, 403} else f"a fonte está com erro ({c})" if c >= 500 \
            else f"a fonte respondeu {c}"
    if isinstance(exc, httpx.TimeoutException):
        return "a fonte demorou demais"
    if isinstance(exc, httpx.HTTPError):
        return "a fonte não respondeu"
    if isinstance(exc, r2.FalhaR2):
        return "o bucket não aceitou o arquivo"
    return "a resposta da fonte mudou de formato" if isinstance(exc, (ValueError, KeyError, TypeError)) else "erro interno na leitura"


def ler(fonte: str) -> tuple[list[bytes], dict]:
    """Roda o leitor da fonte sem gravar no projeto. Devolve o que ele baixou e o que montou."""
    if fonte not in FONTES:
        raise ValueError(f"fonte fora da lista: {fonte}")
    comum = import_module("scripts.fontes.comum")
    c = comum.Captura()
    marca = comum.captura.set(c)
    try:
        import_module(f"scripts.fontes.{fonte}").main()
    finally:
        comum.captura.reset(marca)
    if not c.brutos or not c.dados or c.dados.get("situacao") != "lida":
        raise ValueError("leitura sem dado")
    return c.brutos, c.dados


def _soma(brutos: list[bytes]) -> str:
    somas = [hashlib.sha256(b).hexdigest() for b in brutos]
    return somas[0] if len(somas) == 1 else hashlib.sha256("\n".join(somas).encode()).hexdigest()


def uma_volta(banco: Any, bucket: r2.R2, leitor: Callable[[str], tuple[list[bytes], dict]] = ler) -> Optional[str]:
    """Trata uma fonte da fila. Devolve o que aconteceu, ou ``None`` com a fila vazia."""
    pegas = banco.rpc("captacao_pegar") or []
    if not pegas:
        return None
    m = pegas[0]
    try:
        brutos, dados = leitor(m["fonte"])
        sha = _soma(brutos)
        igual = banco.rpc("captacao_ultimo_sha", {"p_fonte": m["fonte"]}) == sha
        chaves = []
        for b in [] if igual else brutos:
            chave = f"captacao/{m['fonte']}/{hashlib.sha256(b).hexdigest()}.json.gz"
            # mtime fixo: o mesmo conteúdo gera sempre os mesmos bytes.
            bucket.grava(chave, gzip.compress(b, mtime=0), "application/gzip",
                         {"tipo": "captacao", "fonte": m["fonte"], "sha256_bruto": hashlib.sha256(b).hexdigest(), "bytes_bruto": len(b)})
            chaves.append(chave)
        situacao = "igual" if igual else "completa"
        banco.rpc("captacao_concluir", {
            "p_mensagem": m["mensagem"], "p_fonte": m["fonte"], "p_situacao": situacao, "p_sha256": sha,
            "p_bytes": sum(map(len, brutos)), "p_chaves": chaves, "p_registros": len(dados["municipios"]),
            "p_base": dados["base"], "p_municipios": {} if igual else dados["municipios"]})
        return situacao
    except Exception as exc:  # uma fonte ruim não para a fila
        logger.warning("captação de %s falhou: %s", m["fonte"], type(exc).__name__)
        banco.rpc("captacao_falhar", {"p_mensagem": m["mensagem"], "p_fonte": m["fonte"], "p_tentativa": m["tentativa"],
                                      "p_motivo": motivo(exc)})
        return "falhou"


def _trabalhar() -> None:
    while True:
        try:
            banco, bucket = db.get_service_role_client(), r2.do_ambiente()
            if banco is None or bucket is None:
                raise RuntimeError("banco ou bucket não configurado")
            while uma_volta(banco, bucket):
                pass
            _ultima.update(em=time.time(), erro=None)
        except Exception as exc:  # banco sem a proposta 026 cai aqui: avisa e espera
            _ultima.update(em=time.time(), erro=type(exc).__name__)
            logger.warning("fila de captação parada: %s", type(exc).__name__)
        time.sleep(ESPERA_S)


def iniciar() -> bool:
    if not ativa():
        return False
    threading.Thread(target=_trabalhar, daemon=True, name="captacao").start()
    return True
