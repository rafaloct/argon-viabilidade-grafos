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
   com localidade de gasto no TO). Requer ``PORTAL_TRANSPARENCIA_API_KEY``
   (header ``chave-api-dados``); sem chave a fonte é pulada ("sem_chave").
3. DOE-TO — feed configurável via ``DOE_TO_FEED_URL`` (endpoint JSON do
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
import math
import os
import re
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import Optional

import httpx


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
EMENDAS_URL_DEFAULT = (
    "https://api.portaldatransparencia.gov.br"
    "/api-de-dados/emendas?uf=TO&pagina=1"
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
_TRANSFEREGOV_MAX_PAGINAS = 5
_TRANSFEREGOV_MAX_BENEFICIARIOS = 400
_TRANSFEREGOV_MAX_PAGINAS_PLANOS = 3
_TRANSFEREGOV_MAX_WORKERS = 8
TRANSFEREGOV_EXECUCAO_TTL = 24 * 60 * 60  # ~24h, mesmo padrão do feed
_TRANSFEREGOV_EXECUCAO_ERRO_TTL_S = 5 * 60  # erro upstream não fica "grudado" 24h
_TRANSFEREGOV_EXECUCAO_MAX_PAGINAS = 10  # cap: 10 páginas × 50 = 500 empenhos

_oportunidades_cache: dict = {
    "expires_at": 0.0,
    "base": None,
    "live_items": None,
    "live_expires_at": 0.0,
    "live": 0,
    "fontes": None,
    "fonte": None,
}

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


def fetch_emendas_portal_transparencia(
    timeout: float = FETCH_TIMEOUT_SECONDS,
    retries: int = FETCH_RETRIES,
) -> Optional[list[dict]]:
    """Emendas parlamentares com UF=TO via API de Dados do Portal da Transparência.

    Sem ``PORTAL_TRANSPARENCIA_API_KEY`` retorna None sem tentar HTTP.
    """
    key = os.environ.get("PORTAL_TRANSPARENCIA_API_KEY", "").strip()
    if not key:
        return None
    url = os.environ.get("OPPS_EMENDAS_URL", "").strip() or EMENDAS_URL_DEFAULT
    data = _request_json(
        url,
        timeout=timeout,
        retries=retries,
        headers={"chave-api-dados": key, "Accept": "application/json"},
    )
    return _extrair_lista(data)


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
        "contrapartida_minima_pct": _to_float(
            _pick(item, "contrapartida_minima_pct", "contrapartida")
        ) or 0.0,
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


def _normalizar_emenda(item: dict) -> dict:
    codigo = _pick(item, "codigoEmenda", "numeroEmenda")
    autor = _pick(item, "autor", "nomeAutor", "autorEmenda")
    numero = re.sub(r"\D", "", str(codigo)) if codigo else ""
    id_ = (
        f"OPP-EMENDA-{numero}"
        if numero
        else f"OPP-EMENDA-LIVE-{_hash_curto('emenda', str(autor), str(item.get('ano', '')))}"
    )
    rec = _oportunidade(
        id_=id_,
        categoria="Emenda Parlamentar Federal",
        fonte="Portal da Transparência / API Emendas (live)",
        item=item,
        titulo_keys=("titulo", "nome"),
        descricao_keys=("funcao", "acao", "descricao", "finalidade", "subfuncao"),
        valor_keys=("valorEmpenhado", "valorLiquidado", "valorPago", "valor"),
        orgao_keys=("localizadorDoGasto", "orgao"),
        link_keys=("link", "url"),
        status_keys=("situacao", "status"),
        link_default="https://www.portaltransparencia.gov.br/emendas",
    )
    if not _pick(item, "titulo", "nome"):
        rotulo = codigo or "sem número"
        rec["titulo"] = f"Emenda {rotulo} — {autor or 'autor não informado'}"
    return rec


def _normalizar_doe(item: dict) -> dict:
    seed = str(_pick(item, "titulo", "title", "manchete", "resumo") or item)
    return _oportunidade(
        id_=str(item.get("id") or f"OPP-DOE-LIVE-{_hash_curto('doe', seed)}"),
        categoria="Incentivo Fiscal Estadual",
        fonte="DOE-TO / SICS (live)",
        item=item,
        titulo_keys=("titulo", "title", "manchete", "ato", "portaria"),
        descricao_keys=("resumo", "ementa", "descricao", "texto", "conteudo"),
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

def _merge_opportunities(static_base: list[dict], live_items: list[dict]) -> list[dict]:
    """Mescla itens live à base estática (piso garantido), dedup por ``id``.

    A base estática prevalece em colisão de id (registros enriquecidos
    manualmente são mais auditáveis). Nunca muta ``static_base``.
    """
    merged = []
    for o in static_base:
        rec = dict(o)
        rec.setdefault("cobertura", "snapshot")
        merged.append(rec)
    seen = {o.get("id") for o in merged}
    for o in live_items:
        oid = o.get("id")
        if oid and oid not in seen:
            merged.append(o)
            seen.add(oid)
    return merged


def reset_oportunidades_cache() -> None:
    """Limpa o cache do feed (testes / refresh forçado via endpoint)."""
    _oportunidades_cache.update(
        {
            "expires_at": 0.0,
            "base": None,
            "live_items": None,
            "live_expires_at": 0.0,
            "live": 0,
            "fontes": None,
            "fonte": None,
        }
    )


def _agora_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _st(status: str, itens: int, ts: str) -> dict:
    return {"status": status, "itens": itens, "atualizado_em": ts}


def _coletar_live() -> tuple[list[dict], dict]:
    """Tenta todas as fontes live; devolve itens normalizados + status por fonte."""
    ts = _agora_iso()
    itens: list[dict] = []
    fontes: dict[str, dict] = {}

    raw = fetch_transferegov()
    fontes["transferegov"] = _st("ok" if raw is not None else "falha", len(raw or []), ts)
    itens += [_normalizar_transferegov(r) for r in raw or []]

    if os.environ.get("PORTAL_TRANSPARENCIA_API_KEY", "").strip():
        raw = fetch_emendas_portal_transparencia()
        fontes["portal_transparencia"] = _st(
            "ok" if raw is not None else "falha", len(raw or []), ts
        )
        itens += [_normalizar_emenda(r) for r in raw or []]
    else:
        fontes["portal_transparencia"] = _st("sem_chave", 0, ts)

    if os.environ.get("DOE_TO_FEED_URL", "").strip():
        raw = fetch_doe_to()
        fontes["doe_to"] = _st("ok" if raw is not None else "falha", len(raw or []), ts)
        itens += [_normalizar_doe(r) for r in raw or []]
    else:
        fontes["doe_to"] = _st("nao_configurado", 0, ts)

    return itens, fontes


def _live_items(now: float) -> tuple[list[dict], dict]:
    """Itens live do cache (~24h) ou de uma coleta nova."""
    c = _oportunidades_cache
    if c["live_items"] is not None and now < c["live_expires_at"]:
        return c["live_items"], c["fontes"]
    live, fontes = _coletar_live()
    c["live_items"] = live
    c["fontes"] = fontes
    c["live"] = len(live)
    c["live_expires_at"] = now + _CACHE_TTL_S
    return live, fontes


def get_opportunities(static_base: list[dict]) -> list[dict]:
    """Base efetiva de oportunidades: snapshot estático + itens live, cache ~24h.

    Em falha total das fontes com base cacheada, preserva a base anterior;
    sem cache algum, devolve a base estática como piso — nunca quebra.
    """
    now = time.monotonic()
    c = _oportunidades_cache
    if c["base"] is not None and now < c["expires_at"]:
        return c["base"]
    live, fontes = _live_items(now)
    sem_fonte = not live and all(f["status"] != "ok" for f in fontes.values())
    if sem_fonte and c["base"] is not None:
        c["expires_at"] = now + _CACHE_TTL_S
        return c["base"]
    c["base"] = _merge_opportunities(static_base, live)
    c["fonte"] = "live+snapshot" if live else "snapshot"
    c["expires_at"] = now + _CACHE_TTL_S
    return c["base"]


def get_feed_status() -> dict:
    """Status das fontes live para o endpoint /territorial/opportunities/status."""
    c = _oportunidades_cache
    if c["fontes"] is None:
        _live_items(time.monotonic())
    return {
        "fonte": c["fonte"] or ("live+snapshot" if c["live"] else "snapshot"),
        "live": c["live"],
        "fontes": c["fontes"] or {},
    }
