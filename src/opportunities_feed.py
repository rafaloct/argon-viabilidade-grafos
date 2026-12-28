"""Ingestão live de oportunidades municipais, orçamentárias e regulatórias.

Milestone M85 — complementa o snapshot estático ``OPPORTUNITIES_DATABASE``
(src/opportunities.py) com fontes primárias vivas, no mesmo padrão do
conector IBGE de municípios (httpx + timeout + retries + None em qualquer
falha + cache ~24h + fallback garantido).

Fontes:
1. Transferegov — nova API pública (``api-publica.transferegov.gestao.gov.br``)
   de Transferências Especiais, em 2 passos: ``beneficiarios-especiais``
   filtrado por ``uf_beneficiario=TO`` e ``planos-acao-especiais`` por
   ``id_beneficiario`` (a API não oferece filtro de UF nos planos).
   URLs configuráveis via ``OPPS_TRANSFEREGOV_URL`` e
   ``OPPS_TRANSFEREGOV_BENEFICIARIOS_URL``.
2. Portal da Transparência — API de Dados ``/emendas`` (emendas parlamentares
   com localidade de gasto no TO). Requer a chave da API de Dados da CGU —
   ``PORTAL_TRANSPARENCIA_API_KEY`` ou o nome literal ``chave-api-dados``
   (env do Dokploy); sem chave a fonte é pulada ("sem_chave"). A API não
   filtra por destino: a coleta pagina por ``tipoEmenda`` × exercício e o
   filtro de localidade do TO é aplicado client-side.
3. Programas do Transferegov — ``discricionarias/todos-programas`` da mesma
   API pública, só os do Tocantins que recebem propostas voluntárias hoje.
   É a única fonte que traz o dia final do prazo.
4. DOE-TO — feed configurável via ``DOE_TO_FEED_URL`` (endpoint JSON do
   Diário Oficial / SICS). Sem URL a fonte é pulada ("nao_configurado").

Regra de honestidade: nunca inventar abrangência — ``municipios_elegiveis``
só é preenchido quando a fonte traz município/localidade; caso contrário
fica ``[]`` e o item carrega ``dados_parciais=True``.

Execução financeira lazy (M92): ``get_execucao_plano_acao(id_plano_acao)``
busca sob demanda (por plano, nunca em lote) ``empenhos-especiais`` e
``planos-trabalho-especiais`` na mesma ``api-publica``, agregando em um
dict honesto — ``disponivel: false`` quando a fonte falha ou não tem
dados, nunca valores inferidos a partir do plano. Cache próprio de 24h
(``_execucao_cache``) que sobrevive ao ``/opportunities/refresh``.
"""

from __future__ import annotations

import hashlib
import logging
import math
import os
import re
import threading
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from typing import Optional
from urllib.parse import urlencode

import httpx

from src import datas, oportunidades_copia

logger = logging.getLogger("desenvolveto")

TRANSFEREGOV_PLANOS_URL_DEFAULT = (
    "https://api-publica.transferegov.gestao.gov.br"
    "/especiais/planos-acao-especiais"
)
TRANSFEREGOV_BENEFICIARIOS_URL_DEFAULT = (
    "https://api-publica.transferegov.gestao.gov.br"
    "/especiais/beneficiarios-especiais"
)
# Base do módulo Transferências Especiais para as consultas lazy de
# execução (empenhos-especiais / planos-trabalho-especiais).
TRANSFEREGOV_EXECUCAO_URL_DEFAULT = (
    "https://api-publica.transferegov.gestao.gov.br/especiais"
)
TRANSFEREGOV_PROGRAMAS_URL_DEFAULT = (
    "https://api-publica.transferegov.gestao.gov.br"
    "/discricionarias/todos-programas"
)
TRANSFEREGOV_PROGRAMAS_PORTAL_URL = (
    "https://discricionarias.transferegov.sistema.gov.br"
    "/voluntarias/programa/ConsultarPrograma/ConsultarPrograma.do"
)
# Resposta de ~3 MB, lenta e com 502 ocasional: o tempo das outras não basta.
_PROGRAMAS_TIMEOUT_S = 45.0
_PROGRAMAS_RETRIES = 2
# A API só filtra data por igualdade; estas são as faixas dela ainda no prazo.
_PROGRAMAS_NO_PRAZO = (
    "EXPIRACAO_PROG_MUITO_PROX",
    "EXPIRACAO_PROG_PROX",
    "EXPIRACAO_PROG_DISTANTE",
)
EMENDAS_URL_DEFAULT = (
    "https://api.portaldatransparencia.gov.br/api-de-dados/emendas"
)
# Consulta pública de planos de ação do módulo Transferências Especiais
# (o domínio legado www.transferegov.sistema.gov.br foi descontinuado e o DNS
# não resolve mais — ERR_NAME_NOT_RESOLVED no navegador do usuário).
TRANSFEREGOV_PORTAL_URL = (
    "https://especiais.transferegov.sistema.gov.br"
    "/transferencia-especial/plano-acao/consulta"
)
DOE_PORTAL_URL = "https://diariooficial.to.gov.br"

FETCH_TIMEOUT_SECONDS = 8.0
FETCH_RETRIES = 1
_CACHE_TTL_S = 24 * 60 * 60  # ~24h
_RELER_FALHA_S = 30 * 60  # fonte que falhou é relida sozinha, sem esperar o dia
_TRANSFEREGOV_MAX_PAGINAS = 5
_TRANSFEREGOV_MAX_BENEFICIARIOS = 400
_TRANSFEREGOV_MAX_PAGINAS_PLANOS = 3
_TRANSFEREGOV_MAX_WORKERS = 8
TRANSFEREGOV_EXECUCAO_TTL = 24 * 60 * 60  # ~24h, mesmo padrão do feed
_TRANSFEREGOV_EXECUCAO_ERRO_TTL_S = 5 * 60  # erro upstream não fica "grudado" 24h
_TRANSFEREGOV_EXECUCAO_MAX_PAGINAS = 10  # cap: 10 páginas × 50 = 500 empenhos

# Portal da Transparência (CGU) — /api-de-dados/emendas (M99). A API só
# filtra por codigoEmenda/numeroEmenda/tipoEmenda/ano/codigoFuncao/pagina —
# NÃO por destino nem por autor (nomeAutor/uf/localidadeDoGasto/municipio
# são ignorados). Estratégia honesta: paginar por tipoEmenda × exercício e
# filtrar ``localidadeDoGasto`` no cliente.
_EMENDAS_TIPO_INDIVIDUAL = (
    "Emenda Individual - Transferências com Finalidade Definida"
)
_EMENDAS_TIPOS = (
    "Emenda de Bancada",
    "Emenda de Comissão",
    "Emenda de Relator",
    _EMENDAS_TIPO_INDIVIDUAL,
)
_EMENDAS_ANOS_ATRAS = 1          # exercício atual + anterior (RP a executar)
_EMENDAS_MAX_PAGINAS_COLETIVA = 20   # bancada ~10p; comissão ~2p; relator varia
_EMENDAS_MAX_PAGINAS_INDIVIDUAL = 60  # individual: ~60p × 15 = 900 lidos/ano
_EMENDAS_PAGINA_TAMANHO = 15     # tamanho fixo de página da API de Dados
_EMENDAS_WORKERS = 4

_oportunidades_cache: dict = {
    "expires_at": 0.0,
    "base": None,
    "live_items": None,
    "live": 0,
    "fontes": None,
    "fonte": None,
    "partes": {},  # origem -> (status, itens, lido em)
    "reler_em": 0.0,
}
_releitura_lock = threading.Lock()  # uma releitura por vez
_coleta_lock = threading.Lock()  # uma coleta completa por vez
_copia_pendente = True  # a cópia em disco só vale na primeira coleta do processo

# Cache lazy de execução por plano de ação: id_plano_acao ->
# {"expires_at": float, "payload": dict}. Separado de _oportunidades_cache
# de propósito: reset_oportunidades_cache() (refresh do feed) NÃO o limpa —
# os dados de execução são por plano e não dependem do ciclo do feed.
_execucao_cache: dict = {}
_EXECUCAO_CACHE_MAX = 512


def _execucao_cache_put(pid: int, expires_at: float, payload: dict) -> None:
    """Insere no cache com bound: estourando o cap, descarta expirados e,
    persistindo o excesso, a entrada mais velha (menor ``expires_at``)."""
    if len(_execucao_cache) >= _EXECUCAO_CACHE_MAX:
        now = time.monotonic()
        for k in [k for k, v in _execucao_cache.items()
                  if v["expires_at"] <= now]:
            _execucao_cache.pop(k, None)
        if len(_execucao_cache) >= _EXECUCAO_CACHE_MAX:
            mais_antigo = min(
                _execucao_cache, key=lambda k: _execucao_cache[k]["expires_at"])
            _execucao_cache.pop(mais_antigo, None)
    _execucao_cache[pid] = {"expires_at": expires_at, "payload": payload}


# ---------------------------------------------------------------------------
# HTTP helpers
# ---------------------------------------------------------------------------

def _request_json(
    url: str,
    timeout: float = FETCH_TIMEOUT_SECONDS,
    retries: int = FETCH_RETRIES,
    headers: Optional[dict] = None,
) -> Optional[object]:
    """GET JSON robusto: None em QUALQUER falha (nunca levanta exceção)."""
    for _attempt in range(retries + 1):
        try:
            resp = httpx.get(url, timeout=timeout, headers=headers or {})
            resp.raise_for_status()
            return resp.json()
        except Exception:  # noqa: BLE001 - indisponibilidade nunca pode quebrar o observatório
            continue
    return None


def _extrair_lista(payload: object) -> Optional[list[dict]]:
    """Extrai a primeira lista de dicts de um payload (nu ou envelope).

    Aceita ``[...]``, ``{"dados": [...]}``, ``{"resultado": {"conteudo": [...]}}``
    e envelopes semelhantes. None quando não encontra lista de objetos.
    """
    if isinstance(payload, list):
        itens = [x for x in payload if isinstance(x, dict)]
        return itens or None
    if isinstance(payload, dict):
        for v in payload.values():
            if isinstance(v, (list, dict)):
                found = _extrair_lista(v)
                if found:
                    return found
    return None


# ---------------------------------------------------------------------------
# Fetchers — cada um retorna lista de itens brutos ou None
# ---------------------------------------------------------------------------

def _paginas(payload: object) -> int:
    if isinstance(payload, dict):
        tp = payload.get("total_pages")
        if isinstance(tp, int) and tp > 0:
            return tp
    return 1


def _beneficiarios_to(
    url_base: str,
    timeout: float,
    retries: int,
) -> Optional[dict[int, str]]:
    """id_beneficiario -> nome_beneficiario para UF=TO (paginado).

    None quando a primeira página falha — sinaliza fonte indisponível.
    """
    resultado: dict[int, str] = {}
    pagina, total = 1, 1
    while pagina <= total and pagina <= _TRANSFEREGOV_MAX_PAGINAS:
        payload = _request_json(
            f"{url_base}?uf_beneficiario=TO&pagina={pagina}&tamanho_da_pagina=200",
            timeout=timeout,
            retries=retries,
        )
        if payload is None:
            return None if pagina == 1 else resultado
        for b in _extrair_lista(payload) or []:
            bid, nome = b.get("id_beneficiario"), str(b.get("nome_beneficiario") or "").strip()
            if bid is not None and nome:
                resultado[bid] = nome
        total = _paginas(payload)
        pagina += 1
    return resultado


def _planos_de_beneficiario(
    url_base: str,
    id_beneficiario: int,
    timeout: float,
    retries: int,
) -> Optional[list[dict]]:
    """Planos de ação de um beneficiário (paginado). None = falha total."""
    itens: list[dict] = []
    pagina, total = 1, 1
    while pagina <= total and pagina <= _TRANSFEREGOV_MAX_PAGINAS_PLANOS:
        payload = _request_json(
            f"{url_base}?id_beneficiario={id_beneficiario}&pagina={pagina}&tamanho_da_pagina=200",
            timeout=timeout,
            retries=retries,
        )
        if payload is None:
            return None if pagina == 1 else itens
        itens += _extrair_lista(payload) or []
        total = _paginas(payload)
        pagina += 1
    return itens


def fetch_transferegov(
    timeout: float = FETCH_TIMEOUT_SECONDS,
    retries: int = FETCH_RETRIES,
) -> Optional[list[dict]]:
    """Planos de ação de Transferências Especiais para beneficiários do TO.

    API pública nova (``api-publica``): a consulta de planos não filtra por
    UF — primeiro lista-se ``beneficiarios-especiais?uf_beneficiario=TO`` e
    depois ``planos-acao-especiais?id_beneficiario=...`` em paralelo. Cada
    item retornado carrega ``_beneficiario_nome`` para mapeamento municipal.
    """
    url_planos = (
        os.environ.get("OPPS_TRANSFEREGOV_URL", "").strip()
        or TRANSFEREGOV_PLANOS_URL_DEFAULT
    )
    url_benef = (
        os.environ.get("OPPS_TRANSFEREGOV_BENEFICIARIOS_URL", "").strip()
        or TRANSFEREGOV_BENEFICIARIOS_URL_DEFAULT
    )
    beneficiarios = _beneficiarios_to(url_benef, timeout, retries)
    if beneficiarios is None:
        return None
    ids = list(beneficiarios)[:_TRANSFEREGOV_MAX_BENEFICIARIOS]
    with ThreadPoolExecutor(max_workers=_TRANSFEREGOV_MAX_WORKERS) as pool:
        respostas = list(
            pool.map(
                lambda b: _planos_de_beneficiario(url_planos, b, timeout, retries),
                ids,
            )
        )
    if ids and all(r is None for r in respostas):
        return None
    itens: list[dict] = []
    for bid, planos in zip(ids, respostas):
        for p in planos or []:
            item = dict(p)
            item["_beneficiario_nome"] = beneficiarios[bid]
            itens.append(item)
    return itens


def _transparencia_key() -> str:
    """Chave da API de Dados (CGU). Aceita o nome canônico e o nome literal
    ``chave-api-dados`` — é assim que o env do Dokploy está configurado."""
    return (
        os.environ.get("PORTAL_TRANSPARENCIA_API_KEY", "").strip()
        or os.environ.get("chave-api-dados", "").strip()
    )


def _emendas_pagina(
    url_base: str,
    key: str,
    tipo: str,
    ano: int,
    pagina: int,
    timeout: float,
    retries: int,
) -> Optional[list[dict]]:
    sep = "&" if "?" in url_base else "?"
    url = f"{url_base}{sep}" + urlencode(
        {"tipoEmenda": tipo, "ano": ano, "pagina": pagina}
    )
    data = _request_json(
        url,
        timeout=timeout,
        retries=retries,
        headers={"chave-api-dados": key, "Accept": "application/json"},
    )
    return _extrair_lista(data)


def fetch_emendas_portal_transparencia(
    timeout: float = FETCH_TIMEOUT_SECONDS,
    retries: int = FETCH_RETRIES,
) -> Optional[list[dict]]:
    """Emendas parlamentares nacionais por ``tipoEmenda`` × exercício.

    A API de Dados não filtra por destino — o recorte do TO (localidade do
    gasto) é aplicado na normalização. Sem chave CGU retorna None sem
    tentar HTTP. Paginação bounded: emendas coletivas até o fim real;
    individuais com cap por ano (cobertura honesta, não exaustiva).
    """
    key = _transparencia_key()
    if not key:
        return None
    url_base = (
        os.environ.get("OPPS_EMENDAS_URL", "").strip() or EMENDAS_URL_DEFAULT
    )
    ano_atual = datetime.now(timezone.utc).year
    jobs = [
        (tipo, ano, _EMENDAS_MAX_PAGINAS_INDIVIDUAL
         if tipo == _EMENDAS_TIPO_INDIVIDUAL else _EMENDAS_MAX_PAGINAS_COLETIVA)
        for ano in range(ano_atual, ano_atual - 1 - _EMENDAS_ANOS_ATRAS, -1)
        for tipo in _EMENDAS_TIPOS
    ]

    def _coletar(tipo: str, ano: int, cap: int) -> Optional[list[dict]]:
        coletados: list[dict] = []
        for pagina in range(1, cap + 1):
            pag = _emendas_pagina(
                url_base, key, tipo, ano, pagina, timeout, retries
            )
            if not pag:
                if pagina == 1 and pag is None:
                    return None
                break
            coletados.extend(pag)
            if len(pag) < _EMENDAS_PAGINA_TAMANHO:
                break
        return coletados

    itens: list[dict] = []
    with ThreadPoolExecutor(max_workers=_EMENDAS_WORKERS) as pool:
        respostas = list(pool.map(lambda j: _coletar(*j), jobs))
    # Nenhuma consulta trouxe nada: é a fonte fora do ar, não "zero emendas" no país.
    if all(r is None for r in respostas):
        return None
    for coletados in respostas:
        itens.extend(coletados or [])
    return itens


def fetch_doe_to(
    timeout: float = FETCH_TIMEOUT_SECONDS,
    retries: int = FETCH_RETRIES,
) -> Optional[list[dict]]:
    """Feed JSON do Diário Oficial do TO (DOE-TO / SICS) configurável.

    Sem ``DOE_TO_FEED_URL`` retorna None sem tentar HTTP.
    """
    url = os.environ.get("DOE_TO_FEED_URL", "").strip()
    if not url:
        return None
    return _extrair_lista(_request_json(url, timeout=timeout, retries=retries))


# ---------------------------------------------------------------------------
# Execução financeira lazy por plano de ação (M92)
# ---------------------------------------------------------------------------

def _to_int(v) -> Optional[int]:
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def _execucao_base_url() -> str:
    return (
        os.environ.get("OPPS_TRANSFEREGOV_EXECUCAO_URL", "").strip()
        or TRANSFEREGOV_EXECUCAO_URL_DEFAULT
    )


def _execucao_indisponivel(erro: Optional[str]) -> dict:
    return {
        "disponivel": False,
        "empenhos": {
            "total_empenhado_rs": 0.0,
            "quantidade": 0,
            "ultima_emissao": None,
            "situacoes": [],
        },
        "plano_trabalho": {
            "situacao": None,
            "inicio_execucao": None,
            "fim_execucao": None,
            "prazo_meses": None,
        },
        "fonte_url": TRANSFEREGOV_PORTAL_URL,
        "erro": erro,
    }


def _empenhos_plano_acao(
    base: str,
    id_plano_acao: int,
    timeout: float,
    retries: int,
) -> tuple[list[dict], bool, bool, bool]:
    """Empenhos de um plano (paginado, tamanhoPagina=50, cap honesto).

    Devolve ``(itens, truncado, falhou_total, falhou_parcial)``:
    ``falhou_total`` quando a 1ª página não responde; falha em página
    posterior preserva o que já veio mas é propagada como
    ``falhou_parcial`` (+ ``truncado``) — nunca silenciada nem
    confundida com truncamento por cap.
    """
    itens: list[dict] = []
    pagina, total = 1, 1
    truncado = False
    falhou_parcial = False
    while pagina <= total and pagina <= _TRANSFEREGOV_EXECUCAO_MAX_PAGINAS:
        payload = _request_json(
            f"{base}/empenhos-especiais?id_plano_acao={id_plano_acao}"
            f"&pagina={pagina}&tamanhoPagina=50",
            timeout=timeout,
            retries=retries,
        )
        if payload is None:
            if pagina == 1:
                return [], False, True, False
            truncado = True  # perdemos páginas restantes por falha
            falhou_parcial = True
            break
        lote = _extrair_lista(payload) or []
        itens += lote
        total = _paginas(payload)
        pagina += 1
        if not lote:
            break
    if pagina <= total:
        truncado = True  # cap de páginas atingido com dados restantes
    return itens, truncado, False, falhou_parcial


def _plano_trabalho_plano_acao(
    base: str,
    id_plano_acao: int,
    timeout: float,
    retries: int,
) -> tuple[Optional[dict], bool]:
    """Primeiro plano de trabalho do plano de ação. ``(registro, falhou)``."""
    payload = _request_json(
        f"{base}/planos-trabalho-especiais?id_plano_acao={id_plano_acao}",
        timeout=timeout,
        retries=retries,
    )
    if payload is None:
        return None, True
    itens = _extrair_lista(payload) or []
    return (itens[0] if itens else None), False


def get_execucao_plano_acao(
    id_plano_acao,
    timeout: float = FETCH_TIMEOUT_SECONDS,
    retries: int = FETCH_RETRIES,
) -> dict:
    """Execução financeira lazy de um plano de ação (empenhos + plano trabalho).

    Consulta sob demanda — nunca em lote (o único filtro server-side
    válido é ``id_plano_acao``). Nunca levanta exceção: falha total ou
    resposta vazia devolvem ``{"disponivel": False, ...}`` honesto;
    nenhum valor é inferido a partir dos valores do plano. Cache de 24h
    por plano (5 min em erro), sobrevivente ao refresh do feed.
    """
    pid = _to_int(str(id_plano_acao).strip()) if id_plano_acao is not None else None
    if pid is None or pid <= 0:
        return _execucao_indisponivel(
            f"id_plano_acao inválido: {id_plano_acao!r}"
        )

    now = time.monotonic()
    hit = _execucao_cache.get(pid)
    if hit and now < hit["expires_at"]:
        return hit["payload"]

    base = _execucao_base_url()
    empenhos_raw, truncado, falhou_emp, falhou_emp_parcial = (
        _empenhos_plano_acao(base, pid, timeout, retries)
    )
    pt_raw, falhou_pt = _plano_trabalho_plano_acao(base, pid, timeout, retries)

    if falhou_emp and falhou_pt:
        payload = _execucao_indisponivel(
            "fonte Transferegov indisponível (empenhos e plano de trabalho)"
        )
        _execucao_cache_put(pid, now + _TRANSFEREGOV_EXECUCAO_ERRO_TTL_S,
                            payload)
        return payload

    total_emp = 0.0
    emissoes: list[str] = []
    situacoes: list[str] = []
    for e in empenhos_raw:
        v = _to_float(e.get("valor_empenho"))
        if v is not None:
            total_emp += v
        d = e.get("data_emissao_empenho")
        if d:
            emissoes.append(str(d))
        s = e.get("descricao_situacao_empenho") or e.get("situacao_empenho")
        if s and str(s) not in situacoes:
            situacoes.append(str(s))

    empenhos = {
        "total_empenhado_rs": round(total_emp, 2),
        "quantidade": len(empenhos_raw),
        "ultima_emissao": max(emissoes) if emissoes else None,
        "situacoes": situacoes,
    }
    if truncado:
        empenhos["truncado"] = True

    pt = {
        "situacao": None,
        "inicio_execucao": None,
        "fim_execucao": None,
        "prazo_meses": None,
    }
    if pt_raw:
        pt = {
            "situacao": pt_raw.get("situacao_plano_trabalho"),
            "inicio_execucao": pt_raw.get("data_inicio_execucao_plano_trabalho"),
            "fim_execucao": pt_raw.get("data_fim_execucao_plano_trabalho"),
            "prazo_meses": _to_int(pt_raw.get("prazo_execucao_meses_plano_trabalho")),
        }

    falhas: list[str] = []
    if falhou_emp:
        falhas.append("consulta de empenhos indisponível")
    elif falhou_emp_parcial:
        falhas.append("falha ao paginar empenhos")
    if falhou_pt:
        falhas.append("consulta de plano de trabalho indisponível")
    erro = " ; ".join(falhas) + " (dados parciais)" if falhas else None

    payload = {
        "disponivel": bool(empenhos_raw or pt_raw),
        "empenhos": empenhos,
        "plano_trabalho": pt,
        "fonte_url": TRANSFEREGOV_PORTAL_URL,
        "erro": erro,
    }
    ttl = (
        TRANSFEREGOV_EXECUCAO_TTL
        if payload["disponivel"] and not erro
        else _TRANSFEREGOV_EXECUCAO_ERRO_TTL_S
    )
    _execucao_cache_put(pid, now + ttl, payload)
    return payload


def reset_execucao_cache() -> None:
    """Limpa o cache de execução (testes). Intencionalmente NÃO é chamado
    por ``reset_oportunidades_cache`` — o refresh do feed não deve derrubar
    as entradas lazy por plano."""
    _execucao_cache.clear()


# ---------------------------------------------------------------------------
# Normalização — item bruto -> schema de oportunidade do produto
# ---------------------------------------------------------------------------

_MUNICIPIO_KEYS = (
    "municipio",
    "municipioBeneficiado",
    "municipio_beneficiado",
    "localidade",
    "cidade",
    "localidadeDoGasto",
)
_MUNICIPIO_INVALIDO = {
    "",
    "to",
    "tocantins",
    "não especificado",
    "nao especificado",
    "não informado",
    "nao informado",
}


def _slug(texto: str, limite: int = 40) -> str:
    nfkd = unicodedata.normalize("NFKD", str(texto).strip().lower())
    base = "".join(c for c in nfkd if c.isalnum())
    return base[:limite] or "item"


def _hash_curto(*partes: str) -> str:
    return hashlib.md5("|".join(str(p) for p in partes).encode("utf-8")).hexdigest()[:10]


def _pick(item: dict, *keys: str):
    for k in keys:
        v = item.get(k)
        if v not in (None, ""):
            return v
    return None


def _to_float(v) -> Optional[float]:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    # "nan"/"inf" passam por float() mas quebrariam somas e JSON estrito.
    return f if math.isfinite(f) else None


def _to_float_br(v) -> Optional[float]:
    """Monetário brasileiro: ``"1.234.567,89"`` → ``1234567.89``.

    A API de Dados da CGU serializa valores sempre com ``.`` como milhar e
    ``,`` como decimal. Aceita numérico direto e string US como fallback;
    inválido/não-finito → None (nunca fabrica zero).
    """
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        f = float(v)
        return f if math.isfinite(f) else None
    s = re.sub(r"[^\d,.\-+]", "", str(v or "").strip())
    if not s:
        return None
    sign = ""
    if s[0] in ("+", "-"):
        sign, s = s[0], s[1:]
    if not s:
        return None
    if "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif re.fullmatch(r"\d{1,3}(,\d{3})+", s):
        s = s.replace(",", "")
    elif re.fullmatch(r"\d{1,3}(\.\d{3})+", s):
        s = s.replace(".", "")
    elif "," in s:
        s = s.replace(",", ".")
    try:
        f = float(sign + s)
    except ValueError:
        return None
    return f if math.isfinite(f) else None


_MUNICIPIOS_CANONICOS: Optional[dict] = None
_PREFIXOS_BENEFICIARIO = (
    "PREFEITURA MUNICIPAL DE ",
    "PREFEITURA DE ",
    "MUNICIPIO DE ",
    "MUNICÍPIO DE ",
    "CAMARA MUNICIPAL DE ",
    "CÂMARA MUNICIPAL DE ",
)


def _sem_acento_casefold(texto: str) -> str:
    nfkd = unicodedata.normalize("NFKD", texto.strip())
    return "".join(c for c in nfkd if not unicodedata.combining(c)).casefold()


def _chave_beneficiario(nome: str) -> str:
    n = nome.strip().upper()
    for prefixo in _PREFIXOS_BENEFICIARIO:
        if n.startswith(prefixo):
            n = n[len(prefixo):]
            break
    return _sem_acento_casefold(n)


def _municipios_canonicos() -> dict:
    """nome normalizado -> nome canônico (acentuado) dos 139 municípios do TO."""
    global _MUNICIPIOS_CANONICOS
    if _MUNICIPIOS_CANONICOS is None:
        from src.territorial import IBGE_COMPLEMENTO_SNAPSHOT, MUNICIPALITIES_DATA

        mapa = {
            _sem_acento_casefold(m["nome"]): m["nome"] for m in MUNICIPALITIES_DATA
        }
        for nome in IBGE_COMPLEMENTO_SNAPSHOT:
            mapa.setdefault(_sem_acento_casefold(nome), nome)
        # O Transferegov ainda usa a grafia antiga; sem isto a emenda fica sem
        # município e o mapa mostra o lugar como vazio.
        mapa.setdefault("couto de magalhaes", "Couto Magalhães")
        _MUNICIPIOS_CANONICOS = mapa
    return _MUNICIPIOS_CANONICOS


def _municipios_do_item(item: dict) -> list[str]:
    """Extrai municípios quando a fonte os fornece explicitamente.

    Nunca infere abrangência: sem campo de município/localidade confiável,
    devolve lista vazia (o item fica fora de consultas por município).
    """
    for k in _MUNICIPIO_KEYS:
        v = item.get(k)
        if not v:
            continue
        if isinstance(v, list):
            nomes = [str(x).strip() for x in v if str(x).strip()]
        else:
            nomes = [p.strip() for p in re.split(r";|/", str(v)) if p.strip()]
        limpos = []
        for n in nomes:
            n = re.sub(r"\s*-\s*TO$", "", n).strip()
            chave = n.strip().lower()
            if chave and chave not in _MUNICIPIO_INVALIDO:
                limpos.append(n)
        if limpos:
            return limpos
    return []


_PROPONENTE = {
    "administracao publica municipal": "Prefeituras e órgãos municipais",
    "administracao publica estadual ou do distrito federal": (
        "Governo do Estado e órgãos estaduais"
    ),
    "organizacao da sociedade civil": "Organizações da sociedade civil",
    "consorcio publico": "Consórcios públicos",
    "empresa publica/sociedade de economia mista": (
        "Empresas públicas e sociedades de economia mista"
    ),
}


def _hoje_brasilia() -> date:
    return datas.hoje()


def _data_iso(v: object) -> Optional[date]:
    try:
        return date.fromisoformat(str(v or "")[:10])
    except ValueError:
        return None


def _programa_recebe_proposta(item: dict, hoje: date) -> bool:
    """Disponível no Transferegov, para o TO e com hoje dentro da janela."""
    ini = _data_iso(item.get("dt_prog_ini_receb_prop"))
    fim = _data_iso(item.get("dt_prog_fim_receb_prop"))
    return (
        item.get("sit_programa") == "DISPONIBILIZADO"
        and item.get("uf_programa") == "TO"
        and ini is not None
        and fim is not None
        and ini <= hoje <= fim
    )


def fetch_transferegov_programas(
    timeout: float = _PROGRAMAS_TIMEOUT_S,
    retries: int = _PROGRAMAS_RETRIES,
) -> Optional[list[dict]]:
    """Programas que recebem propostas do TO hoje. None se faltar uma parte.

    Uma resposta incompleta não vira lista: a tela diria que há menos prazos
    vencendo do que há.
    """
    url = (
        os.environ.get("OPPS_TRANSFEREGOV_PROGRAMAS_URL", "").strip()
        or TRANSFEREGOV_PROGRAMAS_URL_DEFAULT
    )

    def _faixa(faixa: str) -> Optional[list[dict]]:
        itens: list[dict] = []
        pagina, total = 1, 1
        while pagina <= total:
            if pagina > _TRANSFEREGOV_MAX_PAGINAS:
                return None
            filtro = urlencode(
                {
                    "uf_programa": "TO",
                    "sit_programa": "DISPONIBILIZADO",
                    "expiracao_prog_prop_voluntaria": faixa,
                    "pagina": pagina,
                    "tamanho_da_pagina": 200,
                }
            )
            payload = _request_json(f"{url}?{filtro}", timeout, retries)
            # "data" vazia é resposta válida; sem "data" a fonte falhou.
            if not isinstance(payload, dict) or not isinstance(
                payload.get("data"), list
            ):
                return None
            itens += [x for x in payload["data"] if isinstance(x, dict)]
            total = _paginas(payload)
            pagina += 1
        return itens

    with ThreadPoolExecutor(max_workers=len(_PROGRAMAS_NO_PRAZO)) as pool:
        partes = list(pool.map(_faixa, _PROGRAMAS_NO_PRAZO))
    if any(p is None for p in partes):
        return None
    hoje = _hoje_brasilia()
    # A fonte repete o programa em várias linhas; os proponentes se somam.
    por_id: dict = {}
    for p in (p for parte in partes for p in parte or []):
        if p.get("id_programa") and _programa_recebe_proposta(p, hoje):
            rec = por_id.setdefault(p["id_programa"], {**p, "_naturezas": []})
            natureza = str(p.get("natureza_juridica_programa") or "").strip()
            if natureza and natureza not in rec["_naturezas"]:
                rec["_naturezas"].append(natureza)
    return list(por_id.values())


def _normalizar_programa(item: dict) -> dict:
    naturezas = {_sem_acento_casefold(n): n for n in item.get("_naturezas") or []}
    fim = _data_iso(item.get("dt_prog_fim_receb_prop"))
    ini = _data_iso(item.get("dt_prog_ini_receb_prop"))
    rec = {
        "titulo": " ".join(str(item.get("nome_programa") or "").split()),
        "descricao": " ".join(str(item.get("descricao") or "").split()),
        "orgao": item.get("desc_orgao_sup_programa"),
        "prazo": f"Até {fim:%d/%m/%Y}" if fim else None,
        "status": "Aberto para propostas",
    }
    # Qualquer prefeitura do TO pode propor; para os demais proponentes a fonte
    # não liga o programa a município.
    if "administracao publica municipal" in naturezas:
        rec["municipio"] = ["Todos os 139 municípios do Tocantins"]
    pares = [
        ("publico_alvo", "; ".join(_PROPONENTE.get(k, n) for k, n in naturezas.items())),
        ("codigo_programa", item.get("cod_programa")),
        ("modalidade", item.get("modalidade_programa")),
        ("inicio_propostas", f"{ini:%d/%m/%Y}" if ini else None),
        ("fim_propostas", f"{fim:%d/%m/%Y}" if fim else None),
        (
            "criterios_selecao",
            " ".join(str(item.get("criterios_de_selecao") or "").split()),
        ),
    ]
    return _oportunidade(
        id_=f"OPP-TGOV-PROG-{item['id_programa']}",
        categoria="Programa federal com prazo",
        fonte="API Transferegov (live)",
        item=rec,
        titulo_keys=("titulo",),
        descricao_keys=("descricao",),
        valor_keys=(),
        orgao_keys=("orgao",),
        status_keys=("status",),
        prazo_keys=("prazo",),
        link_default=TRANSFEREGOV_PROGRAMAS_PORTAL_URL,
        detalhes={k: v for k, v in pares if v},
    )


def _oportunidade(
    *,
    id_: str,
    categoria: str,
    fonte: str,
    item: dict,
    titulo_keys: tuple[str, ...],
    descricao_keys: tuple[str, ...],
    valor_keys: tuple[str, ...],
    orgao_keys: tuple[str, ...] = (),
    link_keys: tuple[str, ...] = (),
    status_keys: tuple[str, ...] = (),
    prazo_keys: tuple[str, ...] = (),
    link_default: str = "",
    detalhes: dict | None = None,
) -> dict:
    titulo = _pick(item, *titulo_keys)
    descricao = _pick(item, *descricao_keys)
    valor = _to_float(_pick(item, *valor_keys))
    parcial = not (titulo and descricao and valor is not None)
    out = {
        "id": id_,
        "categoria": categoria,
        "fonte": fonte,
        "orgao_concessor": _pick(item, *orgao_keys) or "",
        "titulo": titulo or "Oportunidade sem título (verificar fonte)",
        "descricao": descricao or "",
        "municipios_elegiveis": _municipios_do_item(item),
        "regioes": [],
        "valor_global": valor,
        # Ausente na fonte = None (desconhecida), nunca 0.0 fabricado —
        # mesmo contrato de valor_global. 0 explícito na fonte fica 0.0.
        "contrapartida_minima_pct": _to_float(
            _pick(item, "contrapartida_minima_pct", "contrapartida")
        ),
        "prazo_submissao": _pick(item, *prazo_keys) or "Verificar na fonte",
        "status": _pick(item, *status_keys) or "Verificar na fonte",
        "link_oficial": _pick(item, *link_keys) or link_default,
        "dados_parciais": parcial,
        "cobertura": "live",
    }
    if detalhes:
        out["detalhes"] = detalhes
    return out


def _detalhes_transferegov(item: dict, municipio: str | None) -> dict:
    """Campos complementares do plano de ação para a ficha expandida do card.

    Só inclui chaves com valor presente — nada de ``None``/vazio na resposta.
    O portal público do Transferegov não expõe deep-link estável por plano;
    esses dados permitem localizar o instrumento na consulta oficial.
    """
    pares = [
        ("id_plano_acao", item.get("id_plano_acao")),
        ("codigo_plano_acao", item.get("codigo_plano_acao")),
        ("exercicio", item.get("ano_plano_acao")),
        ("situacao", item.get("situacao_plano_acao")),
        ("data_aceite", item.get("data_aceite_plano_acao")),
        ("parlamentar", item.get("nome_parlamentar_emenda_plano_acao")),
        ("numero_emenda", item.get("numero_emenda_parlamentar_plano_acao")),
        ("categoria_despesa", item.get("categoria_despesa_plano_acao")),
        ("areas_politicas", item.get("codigo_descricao_areas_politicas_publicas_plano_acao")),
        ("programacao_orcamentaria", item.get("descricao_programacao_orcamentaria_plano_acao")),
        ("valor_investimento", _to_float(item.get("valor_investimento_plano_acao"))),
        ("valor_custeio", _to_float(item.get("valor_custeio_plano_acao"))),
        ("banco", item.get("nome_banco_plano_acao")),
        ("situacao_conta", item.get("descricao_situacao_dado_bancario_plano_acao")),
        ("motivo_impedimento", item.get("motivo_impedimento_plano_acao")),
        ("beneficiario", municipio or item.get("_beneficiario_nome")),
    ]
    return {k: v for k, v in pares if v not in (None, "", [], {})}


def _normalizar_transferegov(item: dict) -> dict:
    rec = dict(item)
    canonico = _municipios_canonicos().get(
        _chave_beneficiario(str(item.get("_beneficiario_nome") or ""))
    )
    if canonico:
        rec["municipio"] = canonico
    investimento = _to_float(item.get("valor_investimento_plano_acao"))
    custeio = _to_float(item.get("valor_custeio_plano_acao"))
    if investimento is not None or custeio is not None:
        rec["valor_tgov"] = round((investimento or 0.0) + (custeio or 0.0), 2)
    if item.get("ano_plano_acao"):
        rec["exercicio"] = f"Exercício {item['ano_plano_acao']}"
    return _oportunidade(
        id_=str(
            item.get("id_plano_acao") and f"OPP-TGOV-PA-{item['id_plano_acao']}"
            or item.get("id")
            or f"OPP-TGOV-{_hash_curto('tgov', str(item.get('codigo_plano_acao', item)))}"
        ),
        categoria="Transferência Especial (Transferegov)",
        fonte="API Transferegov (live)",
        item=rec,
        titulo_keys=(
            "nome_objeto",
            "detalhamento_objeto",
            "codigo_emenda_parlamentar_formatado_plano_acao",
            "nomePrograma",
            "programa",
            "titulo",
            "planoAcao",
            "objeto",
        ),
        descricao_keys=(
            "detalhamento_objeto",
            "nome_objeto",
            "descricao_programacao_orcamentaria_plano_acao",
            "codigo_descricao_areas_politicas_publicas_plano_acao",
            "objeto",
            "descricao",
            "resumo",
            "finalidade",
        ),
        valor_keys=(
            "valor_tgov",
            "valorGlobal",
            "valor_global",
            "valorRepasse",
            "valor",
            "valorInvestimento",
        ),
        orgao_keys=(
            "nome_parlamentar_emenda_plano_acao",
            "orgaoConcessor",
            "orgao",
            "unidadeGestoraConcedente",
        ),
        link_keys=("link", "url", "linkOficial"),
        status_keys=("situacao_plano_acao", "situacao", "status"),
        prazo_keys=("exercicio", "dataFimVigencia", "vigencia", "prazo", "dataLimite"),
        link_default=TRANSFEREGOV_PORTAL_URL,
        detalhes=_detalhes_transferegov(item, canonico),
    )


_TIPO_EMENDA_ROTULO = {
    "Emenda de Bancada": "de Bancada",
    "Emenda de Comissão": "de Comissão",
    "Emenda de Relator": "de Relator",
    _EMENDAS_TIPO_INDIVIDUAL: "Individual",
}
_LOCALIDADES_NAO_TO = {"nacional", "multiplo", "exterior", ""}


def _destino_to_emenda(item: dict) -> Optional[tuple[str, list[str]]]:
    """Classifica ``localidadeDoGasto`` da emenda no recorte do radar.

    Retorna ``("municipal", [nome canônico])`` para "MUNICÍPIO - TO" (ou nome
    nu que canonicalize em município do TO), ``("estadual", [])`` para
    "TOCANTINS (UF)". Qualquer outro destino (outros estados, Nacional,
    Múltiplo) → ``None`` — a emenda não é oportunidade do recorte TO e é
    descartada na coleta (a API não filtra por destino).
    """
    loc = str(item.get("localidadeDoGasto") or "").strip()
    base = _sem_acento_casefold(re.sub(r"\s*\(uf\)\s*$", "", loc, flags=re.I))
    if base == "tocantins":
        return ("estadual", [])
    if base in _LOCALIDADES_NAO_TO:
        return None
    m = re.match(r"^(.*?)\s*-\s*TO$", loc, flags=re.I)
    nome = (m.group(1) if m else loc).strip()
    canonico = _municipios_canonicos().get(_sem_acento_casefold(nome))
    if canonico:
        return ("municipal", [canonico])
    # sufixo "- TO" sem match canônico: município do TO fora da base — mantém
    # o nome declarado pela fonte, sem inferir forma oficial.
    if m and nome:
        return ("municipal", [nome.title()])
    return None


def _normalizar_emenda(item: dict) -> Optional[dict]:
    """Emenda da API de Dados (CGU) → oportunidade, ou ``None`` quando o
    destino não é o TO (a API não filtra — o recorte é client-side)."""
    destino = _destino_to_emenda(item)
    if destino is None:
        return None
    escopo, municipios = destino

    rec = dict(item)
    rec["municipio"] = municipios
    rec.pop("localidadeDoGasto", None)  # já tratado acima (evita "(UF)" solto)

    tipo = str(item.get("tipoEmenda") or "").strip()
    rotulo_tipo = _TIPO_EMENDA_ROTULO.get(tipo, tipo or "Parlamentar")
    autor = _pick(item, "autor", "nomeAutor", "autorEmenda") or "autor não informado"
    numero = str(item.get("numeroEmenda") or "").strip()
    codigo = str(item.get("codigoEmenda") or "").strip()
    ano = item.get("ano")
    rotulo_num = numero if numero and numero != "S/I" else codigo or "S/I"
    # Sufixo anti-colisão: mesmo (ano, tipo, número) de autores/localidades
    # distintos são emendas distintas — codigoEmenda quando presente, senão
    # hash de autor+localidade.
    sufixo = _slug(codigo, 24) if codigo else _hash_curto(
        "emenda", _sem_acento_casefold(str(autor)),
        _sem_acento_casefold(str(item.get("localidadeDoGasto") or "")),
    )
    id_ = (
        f"OPP-EMENDA-{_slug(str(ano))}-{_slug(rotulo_tipo, 12)}-"
        f"{_slug(rotulo_num, 16)}-{sufixo}"
        if re.sub(r"\D", "", rotulo_num)
        else f"OPP-EMENDA-LIVE-{_hash_curto('emenda', str(ano), tipo, autor, str(item.get('localidadeDoGasto')), codigo)}"
    )
    titulo = f"Emenda {rotulo_tipo} {rotulo_num}/{ano or 'S/A'} — {autor}"
    valor = _to_float_br(_pick(
        item, "valorEmpenhado", "valorLiquidado", "valorPago", "valor"))

    partes = [p for p in (
        _pick(item, "funcao"), _pick(item, "subfuncao"),
        f"destino {item.get('localidadeDoGasto')}"
        if item.get("localidadeDoGasto") else None,
    ) if p]
    rec["descricao_emenda"] = " · ".join(str(p) for p in partes) or None

    detalhes = {
        k: v for k, v in {
            "tipo_emenda": tipo or None,
            "autor": autor,
            "numero_emenda": numero or None,
            "codigo_emenda": codigo or None,
            "exercicio": ano,
            "localidade_gasto": item.get("localidadeDoGasto"),
            "escopo": escopo,
            "valor_empenhado_rs": _to_float_br(item.get("valorEmpenhado")),
            "valor_liquidado_rs": _to_float_br(item.get("valorLiquidado")),
            "valor_pago_rs": _to_float_br(item.get("valorPago")),
            "valor_restos_inscritos_rs": _to_float_br(item.get("valorRestoInscrito")),
            "valor_restos_pagos_rs": _to_float_br(item.get("valorRestoPago")),
        }.items() if v not in (None, "", [], {})
    }

    out = _oportunidade(
        id_=id_,
        categoria="Emenda Parlamentar Federal",
        fonte="Portal da Transparência / API de Dados CGU (live)",
        item=rec,
        titulo_keys=("descricao_emenda",),
        descricao_keys=("descricao_emenda",),
        valor_keys=("valorEmpenhado", "valorLiquidado", "valorPago", "valor"),
        link_keys=("link", "url"),
        status_keys=("situacao", "status"),
        link_default="https://www.portaltransparencia.gov.br/emendas",
        detalhes=detalhes,
    )
    out["titulo"] = titulo
    out["valor_global"] = valor
    out["dados_parciais"] = valor is None
    return out


# ---------------------------------------------------------------------------
# M102 — extração de atos de fomento dos PDFs das edições DOE-TO
# ---------------------------------------------------------------------------
#
# A edição inteira (M101) é informativa; o sinal real está nos atos internos
# (decretos de incentivo, editais, extratos de convênio). Extração bounded:
# ``DOE_TO_ATOS_MAX_EDICOES`` edições mais recentes (default 3, 0 desliga),
# ``DOE_TO_ATOS_MAX_PAGINAS`` páginas por PDF (default 80) e
# ``DOE_TO_ATOS_MAX_PDF_MB`` de payload (default 8). Qualquer falha é não
# fatal — a edição normalizada permanece no radar.

_ATO_TIPOS = (
    "DECRETO", "LEI", "MEDIDA PROVIS[ÓO]RIA", "PORTARIA", "RESOLU[ÇC][ÃA]O",
    "INSTRU[ÇC][ÃA]O NORMATIVA", "EDITAL", "CHAMADA P[ÚU]BLICA",
    "AVISO DE LICITA[ÇC][ÃA]O", "EXTRATO DE CONV[ÊE]NIO",
    "TERMO DE CONV[ÊE]NIO", "CONTRATO DE RATEIO",
)
_ATO_HEADER_RE = re.compile(
    r"(?m)^\s{0,10}((?:" + "|".join(_ATO_TIPOS) + r")\b[^\n]{0,160}?N[ºOo°]?\s*"
    r"[\d][\d./-]*[^\n]{0,160}?)\s*$"
)
# Keyword forte: sinal inequívoco de fomento — sozinha mantém qualquer ato.
# Keyword fraca: "convênio"/"concessão"/"habilitação" aparecem em atos de
# pessoal (ex.: designação de "Fiscal de Convênio") — só mantêm atos cujo
# tipo é um instrumento de fomento (edital, chamada, extrato de convênio).
_ATO_KW_FORTE_RE = re.compile(
    r"incentiv|fomento|financiament|icms|prosperar|proind[úu]stria|"
    r"fund[o0] constitucional|fno\b|subven[çc]|isen[çc][ãa]o|diferiment|"
    r"cr[ée]dito presumido|regime (especial|diferenciado)|tare\b|"
    r"chamada p[úu]blica|sele[çc][ãa]o p[úu]blica|capital de giro",
    re.IGNORECASE,
)
_ATO_KW_FRACO_RE = re.compile(
    r"cr[ée]dit|edital|concess[ãa]o|repasse|conv[êe]nio|habilita[çc][ãa]o|"
    r"licita[çc][ãa]o|preg[ãa]o",
    re.IGNORECASE,
)
_ATO_TIPOS_INSTRUMENTO = (
    "EDITAL", "CHAMADA", "EXTRATO", "TERMO", "CONTRATO", "AVISO",
)
# Intimações/citações fiscais não são fomento (ruído real: ~40% dos headers da
# Ed.7182) — só passam se houver keyword forte.
_ATO_EXCLUSAO_RE = re.compile(r"NOTIFICA[ÇC][ÃA]O|CITA[ÇC][ÃA]O|INTIMA[ÇC][ÃA]O", re.IGNORECASE)
_ATO_MAX_TITULO = 180
_ATO_MAX_EMENTA = 400


def _request_bytes(
    url: str,
    timeout: float = FETCH_TIMEOUT_SECONDS,
    retries: int = FETCH_RETRIES,
    max_bytes: int = 8 * 1024 * 1024,
) -> Optional[bytes]:
    """GET binário robusto com cap de tamanho — None em qualquer falha."""
    for _attempt in range(retries + 1):
        try:
            with httpx.stream("GET", url, timeout=timeout) as resp:
                resp.raise_for_status()
                buf = bytearray()
                for chunk in resp.iter_bytes(64 * 1024):
                    buf += chunk
                    if len(buf) > max_bytes:
                        return None
                return bytes(buf)
        except Exception:  # noqa: BLE001 - indisponibilidade nunca quebra o radar
            continue
    return None


def _pdf_texto_paginas(conteudo: bytes, max_paginas: int) -> Optional[str]:
    """Texto de até ``max_paginas`` via pypdf — None sem texto/ausência da lib."""
    try:
        import io

        from pypdf import PdfReader
    except ImportError:
        return None
    try:
        reader = PdfReader(io.BytesIO(conteudo))
        partes = [p.extract_text() or "" for p in reader.pages[:max_paginas]]
        texto = "\n".join(partes).strip()
        return texto or None
    except Exception:  # noqa: BLE001
        return None


def extrair_atos_doe(texto: str) -> list[dict]:
    """Segmenta atos oficiais do texto de uma edição e filtra por sinal de fomento.

    Retorna ``[{ato_titulo, ementa}]`` ordenado por aparição. Somente atos cujo
    cabeçalho+ementa contenham keyword de fomento (incentivo, edital, convênio,
    crédito, ICMS etc.) — nomeações/exonerações são descartadas.
    """
    if not texto:
        return []
    matches = list(_ATO_HEADER_RE.finditer(texto))
    atos: list[dict] = []
    for i, m in enumerate(matches):
        titulo = re.sub(r"\s+", " ", m.group(1)).strip(" .")[:_ATO_MAX_TITULO]
        inicio = m.end()
        fim = matches[i + 1].start() if i + 1 < len(matches) else inicio + 2000
        bloco = re.sub(r"\s+", " ", texto[inicio:fim]).strip()
        ementa = bloco[:_ATO_MAX_EMENTA]
        alvo = titulo + " " + ementa
        forte = _ATO_KW_FORTE_RE.search(alvo)
        instrumento = titulo.upper().startswith(_ATO_TIPOS_INSTRUMENTO)
        if not forte and not (instrumento and _ATO_KW_FRACO_RE.search(alvo)):
            continue
        if _ATO_EXCLUSAO_RE.search(titulo) and not forte:
            continue
        atos.append({
            "ato_titulo": titulo,
            "ementa": ementa,
            # valor buscado no bloco inteiro — extratos trazem "Valor global:
            # R$ X" depois de Objeto/Base Legal, fora da janela de 400 chars
            "valor": _valor_citado_ato(titulo, bloco[:4000]),
        })
    # dedup por título+ementa idênticos (atos replicados por município com
    # ementas distintas permanecem — são oportunidades diferentes)
    vistos: set[tuple[str, str]] = set()
    return [
        a for a in atos
        if (k := (a["ato_titulo"], a["ementa"])) not in vistos and not vistos.add(k)
    ]


_MUN_PALAVRA = r"[A-ZÀ-Ý][a-zà-ÿ']+"
_MUN_NOME = rf"{_MUN_PALAVRA}(?:\s+(?:{_MUN_PALAVRA}|d[a-z]+))*"
_MUN_CAPS = r"[A-ZÀ-Ý]{3,}(?:\s+[A-ZÀ-Ý]+)*"
_MUN_CITADO_RES = (
    re.compile(rf"({_MUN_NOME})\s*/\s*TO\b"),
    re.compile(rf"({_MUN_CAPS})\s*/\s*TO\b"),
    re.compile(rf"Munic[íi]pio\s+d[a-z]{{1,3}}\s+({_MUN_NOME})", re.IGNORECASE),
)


def _municipios_citados_ato(titulo: str, ementa: str) -> list[str]:
    """Municípios do TO citados no título+ementa do ato (canonicalizados).

    Três padrões: ``Nome/TO`` title-case, ``NOME/TO`` caps e ``Município de X``.
    Só nomes que batem na base canônica de 139 — capturas amplas falsas
    ("COPA DOS CAMPEÕES 2026 em Araguaína") caem no filtro canônico. Cap de 3.
    """
    alvo = titulo + " " + ementa
    out: list[str] = []
    canon = _municipios_canonicos()
    for rx in _MUN_CITADO_RES:
        for m in rx.finditer(alvo):
            nome = m.group(1).strip(" ,.")
            if len(nome) < 3:
                continue
            oficial = canon.get(_sem_acento_casefold(nome))
            if oficial and oficial not in out:
                out.append(oficial)
            if len(out) == 3:
                return out
    return out


_VALOR_RS_RE = re.compile(
    r"R\$\s*([\d][\d.]*,\d{2})"
    r"|valor (?:global|total|estimado)[:\s]*(?:R\$\s*)?([\d][\d.]*,\d{2})",
    re.IGNORECASE,
)


def _valor_citado_ato(titulo: str, ementa: str) -> Optional[float]:
    """Primeiro valor R$ explícito na ementa — None quando ausente/ambíguo."""
    m = _VALOR_RS_RE.search(titulo + " " + ementa)
    if not m:
        return None
    return _to_float_br(m.group(1) or m.group(2))


def _expandir_atos_doe(item: dict) -> list[dict]:
    """Baixa o PDF de uma edição e devolve itens de atos de fomento.

    Fail-open total: sem link, PDF inalcançável, PDF escaneado ou sem atos
    relevantes → ``[]`` (a edição normalizada continua no radar).
    """
    link = str(item.get("link") or item.get("url") or "").strip()
    if not link.lower().endswith((".pdf", "/download")) and "download" not in link.lower():
        return []
    edicao_id = item.get("id")
    if edicao_id is None:
        return []
    try:
        max_mb = int(os.environ.get("DOE_TO_ATOS_MAX_PDF_MB", "8"))
        max_pag = int(os.environ.get("DOE_TO_ATOS_MAX_PAGINAS", "80"))
    except ValueError:
        max_mb, max_pag = 8, 80
    pdf = _request_bytes(link, max_bytes=max_mb * 1024 * 1024)
    if not pdf or not pdf.startswith(b"%PDF"):
        return []
    texto = _pdf_texto_paginas(pdf, max_pag)
    if not texto:
        return []
    edicao = str(item.get("edicao") or edicao_id)
    out: list[dict] = []
    for seq, ato in enumerate(extrair_atos_doe(texto)[:30], start=1):
        citados = _municipios_citados_ato(ato["ato_titulo"], ato["ementa"])
        item_ato = {
            "titulo": ato["ato_titulo"],
            "descricao": ato["ementa"],
            "link": link,
        }
        if ato.get("valor") is not None:
            item_ato["valor"] = ato["valor"]
        if citados:
            item_ato["municipio"] = "; ".join(citados)
        out.append(_oportunidade(
            id_=f"OPP-DOE-ATO-{edicao_id}-{seq:02d}",
            categoria="Ato Oficial Estadual",
            fonte=f"DOE-TO Ed.{edicao} / api.json+pdf",
            item=item_ato,
            titulo_keys=("titulo",),
            descricao_keys=("descricao",),
            valor_keys=("valor_global", "valor"),
            link_keys=("link",),
            link_default=DOE_PORTAL_URL,
        ))
    return out


def _atos_max_edicoes() -> int:
    try:
        return max(0, int(os.environ.get("DOE_TO_ATOS_MAX_EDICOES", "3")))
    except ValueError:
        return 3


def _normalizar_doe(item: dict) -> dict:
    """Item do feed DOE-TO → oportunidade.

    Dois shapes suportados:
    - Edição da API pública (``api.json``): ``id/edicao/data/data_iso8601/
      suplemento/paginas/tamanho/downloads/link`` — publicação diária inteira,
      entra como item informativo estadual (sem município nem valor).
    - Item genérico de feed customizado via ``DOE_TO_FEED_URL``.
    """
    seed = str(_pick(item, "titulo", "title", "manchete", "resumo") or item)
    rec = dict(item)
    edicao = str(item.get("edicao") or "").strip()
    if edicao and not _pick(item, "titulo", "title", "manchete"):
        data_pub = str(item.get("data") or item.get("data_iso8601") or "").strip()
        supl = " (suplemento)" if item.get("suplemento") else ""
        rec["titulo"] = f"DOE-TO — Edição nº {edicao}{supl}" + (
            f" · {data_pub}" if data_pub else "")
        meta = [
            f"{item['paginas']} pág." if item.get("paginas") else None,
            str(item["tamanho"]) if item.get("tamanho") else None,
            "edição diária do Diário Oficial do Estado do Tocantins",
        ]
        rec["descricao_doe"] = " · ".join(p for p in meta if p)
    return _oportunidade(
        id_=str(
            item.get("id") and f"OPP-DOE-{item['id']}"
            or f"OPP-DOE-LIVE-{_hash_curto('doe', seed)}"
        ),
        categoria="Publicação Oficial Estadual",
        fonte="DOE-TO / api.json (live)",
        item=rec,
        titulo_keys=("titulo", "title", "manchete", "ato", "portaria"),
        descricao_keys=(
            "descricao_doe", "resumo", "ementa", "descricao", "texto", "conteudo"),
        valor_keys=("valor_global", "valor", "montante"),
        orgao_keys=("orgao", "secretaria", "emissor"),
        link_keys=("link", "url", "link_oficial"),
        status_keys=("situacao", "status"),
        prazo_keys=("prazo", "dataLimite", "vigencia"),
        link_default=DOE_PORTAL_URL,
    )


# ---------------------------------------------------------------------------
# Merge e cache
# ---------------------------------------------------------------------------

def _numero_emenda_norm(valor) -> Optional[str]:
    """Número de emenda comparável entre fontes: alfanumérico, sem zeros à
    esquerda (``"0010"`` == ``"10"``). ``"S/I"``/vazio → ``None``."""
    s = re.sub(r"[^0-9A-Za-z]", "", str(valor or "")).upper()
    if not s or s == "SI":
        return None
    return s.lstrip("0") or "0"


def _chave_semantica_emenda(o: dict) -> Optional[tuple]:
    """Chave semântica de emenda ``(ano, numero, autor)`` normalizada.

    Só quando os três estão presentes em ``detalhes`` — Portal da
    Transparência usa ``autor``/``exercicio``; Transferegov usa
    ``parlamentar``/``exercicio``. Sem os três, ``None`` (dedup só por id,
    nunca funde registros por palpite).
    """
    det = o.get("detalhes") or {}
    numero = _numero_emenda_norm(det.get("numero_emenda"))
    autor = det.get("autor") or det.get("parlamentar")
    ano_bruto = det.get("exercicio") or det.get("ano")
    m = re.search(r"\d{4}", str(ano_bruto or ""))
    if not (numero and autor and m):
        return None
    autor_norm = " ".join(
        re.sub(r"[^\w\s]", " ", _sem_acento_casefold(str(autor))).split()
    )
    if not autor_norm:
        return None
    return (m.group(0), numero, autor_norm)


def _riqueza(o: dict) -> tuple:
    """Score de completude p/ dedup: nº de campos preenchidos (detalhes
    contam) e, no desempate, maior ``valor_global``."""
    campos = 0
    for v in o.values():
        if v in (None, "", [], {}):
            continue
        campos += len(v) if isinstance(v, dict) else 1
    valor = o.get("valor_global")
    return (campos, valor if isinstance(valor, (int, float)) else 0.0)


def _merge_opportunities(static_base: list[dict], live_items: list[dict]) -> list[dict]:
    """Mescla itens live à base estática (piso garantido), com dedup.

    Dedup por ``id`` e pela chave semântica de emenda
    (:func:`_chave_semantica_emenda`) — a mesma emenda vinda do Portal da
    Transparência e do Transferegov (ids distintos) entra uma vez só.
    Em colisão fica o registro mais rico (mais campos; desempate por
    valor); empate mantém o que já estava (estático entra primeiro, logo
    prevalece em empate). Nunca muta ``static_base``.
    """
    merged: list[dict] = []
    por_id: dict = {}
    por_chave: dict = {}

    def _registrar(idx: int, o: dict) -> None:
        if o.get("id"):
            por_id[o["id"]] = idx
        chave = _chave_semantica_emenda(o)
        if chave:
            por_chave[chave] = idx

    def _adicionar(o: dict) -> None:
        idxs = set()
        if o.get("id") and o["id"] in por_id:
            idxs.add(por_id[o["id"]])
        chave = _chave_semantica_emenda(o)
        if chave and chave in por_chave:
            idxs.add(por_chave[chave])
        if not idxs:
            _registrar(len(merged), o)
            merged.append(o)
            return
        # Colisão (id e/ou chave semântica): fica o mais rico na 1ª posição.
        alvo = min(idxs)
        candidatos = [merged[i] for i in sorted(idxs)] + [o]
        vencedor = max(candidatos, key=_riqueza)
        for i in sorted(idxs, reverse=True):
            if i != alvo:
                del merged[i]
        merged[alvo] = vencedor
        # Índices podem ter mudado com a remoção: reconstrói os mapas.
        por_id.clear()
        por_chave.clear()
        for i, rec in enumerate(merged):
            _registrar(i, rec)

    for o in static_base:
        rec = dict(o)
        rec.setdefault("cobertura", "snapshot")
        _adicionar(rec)
    for o in live_items:
        if o.get("id"):
            _adicionar(o)
    return merged


def reset_oportunidades_cache() -> None:
    """Limpa o cache do feed (testes / refresh forçado via endpoint)."""
    global _copia_pendente
    _copia_pendente = False  # quem pede atualização quer a fonte, não a cópia
    _oportunidades_cache.update(
        {
            "expires_at": 0.0,
            "base": None,
            "live_items": None,
            "live": 0,
            "fontes": None,
            "fonte": None,
            "partes": {},
            "reler_em": 0.0,
        }
    )


def _agora_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _st(status: str, itens: int, ts: str) -> dict:
    return {"status": status, "itens": itens, "atualizado_em": ts}


def _coletar_fonte(origem: str) -> tuple[str, list[dict], str]:
    """Lê uma fonte: status, itens normalizados e hora da leitura."""
    ts = _agora_iso()
    if origem == "transferegov":
        raw = fetch_transferegov()
        itens = [_normalizar_transferegov(r) for r in raw or []]
    elif origem == "portal_transparencia":
        if not _transparencia_key():
            return "sem_chave", [], ts
        raw = fetch_emendas_portal_transparencia()
        itens = [r for r in (_normalizar_emenda(i) for i in raw or []) if r]
    elif origem == "doe_to":
        if not os.environ.get("DOE_TO_FEED_URL", "").strip():
            return "nao_configurado", [], ts
        raw = fetch_doe_to()
        itens = [_normalizar_doe(r) for r in raw or []]
        max_ed = _atos_max_edicoes()
        if raw and max_ed:
            with ThreadPoolExecutor(max_workers=min(3, max_ed)) as pool:
                for l in pool.map(_expandir_atos_doe, raw[:max_ed]):
                    itens += l
    else:
        raw = fetch_transferegov_programas()
        itens = [_normalizar_programa(r) for r in raw or []]
    return ("ok" if raw is not None else "falha"), itens, ts


_FONTES = ("transferegov", "portal_transparencia", "doe_to", "transferegov_programas")


def _coletar_partes() -> dict:
    # Programas é a fonte lenta: corre junto com as outras para não somar tempo.
    with ThreadPoolExecutor(max_workers=1) as pool:
        programas = pool.submit(_coletar_fonte, "transferegov_programas")
        partes = {
            origem: _coletar_fonte(origem)
            for origem in _FONTES[:3]
        }
        partes["transferegov_programas"] = programas.result()
    return partes


def _juntar_partes(partes: dict) -> tuple[list[dict], dict]:
    """Itens de todas as fontes, sem repetição, e o status de cada uma.

    ``fontes[*]["itens"]`` conta o que de fato entrou no radar: pós-
    normalização (descartes de recorte fora) e pós-dedup (id + chave
    semântica de emenda, inclusive entre fontes) — não o payload bruto.
    """
    fontes = {origem: _st(status, 0, ts) for origem, (status, _, ts) in partes.items()}
    itens = _merge_opportunities(
        [],
        [
            {**r, "_fonte_origem": origem}
            for origem, (_, recs, _) in partes.items()
            for r in recs
        ],
    )
    for r in itens:
        fontes[r.pop("_fonte_origem")]["itens"] += 1
    return itens, fontes


def _coletar_live() -> tuple[list[dict], dict]:
    """Tenta todas as fontes live; devolve itens normalizados + status por fonte."""
    return _juntar_partes(_coletar_partes())


def _guardar(partes: dict, static_base: list[dict], now: float) -> None:
    c = _oportunidades_cache
    live, fontes = _juntar_partes(partes)
    c.update(
        partes=partes,
        live_items=live,
        fontes=fontes,
        live=len(live),
        base=_merge_opportunities(static_base, live),
        fonte="live+snapshot" if live else "snapshot",
        reler_em=now + _RELER_FALHA_S,
    )


def _reler_falhas(static_base: list[dict]) -> None:
    """Relê só as fontes que falharam; as outras ficam como estão."""
    try:
        partes = _oportunidades_cache["partes"]
        relidas = {
            origem: _coletar_fonte(origem)
            for origem, (status, _, _) in partes.items()
            if status == "falha"
        }
        # Uma recoleta completa no meio do caminho vale mais que esta releitura.
        if _oportunidades_cache["partes"] is not partes:
            return
        # Falhou de novo: mantém o que já estava guardado daquela fonte.
        boas = {o: lida for o, lida in relidas.items() if lida[0] == "ok"}
        _guardar({**partes, **boas}, static_base, time.monotonic())
        oportunidades_copia.gravar(_oportunidades_cache["partes"])
    finally:
        _releitura_lock.release()


def _reler_se_preciso(static_base: list[dict], now: float) -> None:
    c = _oportunidades_cache
    if now < c["reler_em"] or not any(p[0] == "falha" for p in c["partes"].values()):
        return
    if _releitura_lock.acquire(blocking=False):
        c["reler_em"] = now + _RELER_FALHA_S  # vale também se a releitura quebrar
        threading.Thread(target=_reler_falhas, args=(static_base,), daemon=True).start()


def _vencido(o: dict, hoje: date) -> bool:
    """Programa cujo último dia de propostas já passou no horário de Brasília."""
    fim = (o.get("detalhes") or {}).get("fim_propostas")
    return bool(fim) and datetime.strptime(fim, "%d/%m/%Y").date() < hoje


def _coletar_tudo(static_base: list[dict], now: float) -> None:
    c = _oportunidades_cache
    partes = _coletar_partes()
    if c["partes"] and all(p[0] != "ok" for p in partes.values()):
        partes = {
            origem: (status, c["partes"][origem][1], c["partes"][origem][2])
            for origem, (status, _, _) in partes.items()
        }
    _guardar(partes, static_base, now)
    c["expires_at"] = now + _CACHE_TTL_S
    oportunidades_copia.gravar(partes)


def _usar_copia(static_base: list[dict], now: float) -> bool:
    """Começa pela cópia em disco. Fonte sem cópia conta como falha e é relida logo."""
    global _copia_pendente
    if not _copia_pendente:
        return False
    _copia_pendente = False
    lidas = oportunidades_copia.ler()
    if not lidas:
        return False
    ts = _agora_iso()
    _guardar({o: lidas.get(o, ("falha", [], ts)) for o in _FONTES}, static_base, now)
    idade = max(datetime.now(timezone.utc) - datetime.fromisoformat(p[2]) for p in lidas.values())
    _oportunidades_cache["expires_at"] = now + max(0.0, _CACHE_TTL_S - idade.total_seconds())
    _oportunidades_cache["reler_em"] = now
    return True


def _recoletar(static_base: list[dict], now: float) -> None:
    try:
        if now >= _oportunidades_cache["expires_at"]:
            _coletar_tudo(static_base, now)
    except Exception:
        _oportunidades_cache["expires_at"] = now + _RELER_FALHA_S  # tenta de novo mais tarde
        logger.exception("recoleta de oportunidades falhou; vale a base anterior")
    finally:
        _coleta_lock.release()


def get_opportunities(static_base: list[dict]) -> list[dict]:
    """Base efetiva de oportunidades: snapshot estático + itens live, cache ~24h.

    Em falha total das fontes com base cacheada, preserva a base anterior;
    sem cache algum, devolve a base estática como piso — nunca quebra.
    O prazo é conferido a cada chamada: programa vencido sai sem esperar o cache.
    """
    now = time.monotonic()
    c = _oportunidades_cache
    if c["base"] is None:
        # Primeira coleta: quem chega espera por ela.
        with _coleta_lock:
            if c["base"] is None and not _usar_copia(static_base, now):
                _coletar_tudo(static_base, now)
    elif now >= c["expires_at"]:
        # Base vencida: ninguém espera. Uma coleta por vez, em segundo plano;
        # até ela terminar, vale a base anterior.
        if _coleta_lock.acquire(blocking=False):
            threading.Thread(target=_recoletar, args=(static_base, now), daemon=True).start()
    else:
        _reler_se_preciso(static_base, now)
    hoje = _hoje_brasilia()
    return [o for o in c["base"] if not _vencido(o, hoje)]


def get_feed_status() -> dict:
    """Status das fontes live para o endpoint /territorial/opportunities/status.

    Não dispara recoleta: em cache frio (recém-deploy) responde
    ``"inicializando"`` — o warm-up em background da API popula o cache.
    """
    c = _oportunidades_cache
    if c["fontes"] is None:
        return {"fonte": "inicializando", "live": c["live"], "fontes": {}}
    # Os vencidos já saíram da lista; a contagem tem de bater com ela.
    hoje = _hoje_brasilia()
    n = sum(_vencido(o, hoje) for o in c["live_items"])
    fontes = dict(c["fontes"])
    if n:
        prog = fontes["transferegov_programas"]
        fontes["transferegov_programas"] = {**prog, "itens": prog["itens"] - n}
    return {"fonte": c["fonte"], "live": c["live"] - n, "fontes": fontes,
            "copia_em_disco": oportunidades_copia.situacao()}
