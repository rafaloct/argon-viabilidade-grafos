"""Conector da taxa Selic (meta) do Banco Central do Brasil.

Fonte primaria: API SGS (Sistema Gerenciador de Series Temporais) do BCB,
serie 432 = Meta Selic definida pelo Copom, % ao ano.

Uso previsto: alimentar o metodo de TMA ``selic_premio`` do motor
(``FinancialViabilityDAG``), via ``tma_selic_premio``. O wiring no motor e
feito pelo orquestrador; este modulo e autossuficiente e nunca levanta
excecao — o ambiente de deploy pode nao ter saida para a internet.
"""

from __future__ import annotations

import time
from typing import Optional

import httpx

SELIC_META_URL = (
    "https://api.bcb.gov.br/dados/serie/bcdata.sgs.432/dados/ultimos/1?formato=json"
)
SELIC_TIMEOUT_SECONDS = 5.0
SELIC_RETRIES = 1
SELIC_CACHE_TTL_SEGUNDOS = 86400  # 24h — a meta Selic muda apenas nas reunioes do Copom

# Cache em memoria: {"valor": <float % a.a. ou None>, "timestamp": <time.monotonic()>}
_selic_cache: dict = {"valor": None, "timestamp": 0.0}


def fetch_selic_meta(
    timeout: float = SELIC_TIMEOUT_SECONDS,
    retries: int = SELIC_RETRIES,
) -> Optional[float]:
    """Consulta a meta Selic vigente (% a.a.) na API SGS do BCB (serie 432).

    Retorna o valor como float em percentual ao ano (ex.: ``10.50``) ou
    ``None`` em QUALQUER falha (sem rede, timeout, status != 2xx, JSON
    invalido, lista vazia, valor nao numerico). Nunca levanta excecao.
    """
    for _attempt in range(retries + 1):
        try:
            resp = httpx.get(SELIC_META_URL, timeout=timeout)
            resp.raise_for_status()
            data = resp.json()
            if not isinstance(data, list) or not data:
                return None
            valor = float(data[-1]["valor"])
        except Exception:  # noqa: BLE001 - indisponibilidade de rede nunca pode quebrar a avaliacao
            continue
        return valor
    return None


def selic_cached(ttl_segundos: float = SELIC_CACHE_TTL_SEGUNDOS) -> Optional[float]:
    """Retorna a meta Selic (% a.a.) com cache em memoria e TTL.

    Dentro do TTL, responde do cache sem novo fetch. Expirado o TTL, tenta
    atualizar; em falha, devolve o ultimo valor cacheado (stale) se houver,
    ou ``None`` se nunca houve sucesso.
    """
    agora = time.monotonic()
    if _selic_cache["valor"] is not None and (agora - _selic_cache["timestamp"]) < ttl_segundos:
        return _selic_cache["valor"]
    valor = fetch_selic_meta()
    if valor is not None:
        _selic_cache["valor"] = valor
        _selic_cache["timestamp"] = agora
        return valor
    return _selic_cache["valor"]  # stale ou None


def tma_selic_premio(premio_anual: float, fallback: float = 0.12) -> float:
    """TMA pelo metodo Selic + premio de risco (decimal ao ano).

    Se a Selic estiver disponivel (via ``selic_cached``), retorna
    ``selic_decimal + premio_anual`` — ex.: Selic 10,50% a.a. e premio de
    2 p.p. resultam em ``0.125``. Sem Selic, retorna ``fallback``
    (padrao 12% a.a., mesma TMA parametrica legada da planilha).
    """
    selic_pct = selic_cached()
    if selic_pct is None:
        return fallback
    return selic_pct / 100.0 + premio_anual
