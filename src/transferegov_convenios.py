"""Convênios e contratos de repasse das prefeituras, da API pública do Transferegov.

Complementa ``opportunities_feed``: lá ficam os programas que recebem proposta e as
emendas; aqui fica o que cada prefeitura já pediu e assinou.
Órgão do Estado e entidade privada com sede no município ficam de fora: na API, a
cidade é a da sede de quem pede, não a do lugar atendido.

A API responde devagar e às vezes estoura o tempo. Por isso a leitura é por município,
em segundo plano, e fica guardada em arquivo: só volta à fonte quando a própria API
informa que a base mudou (``/data-atualizacao``). Desligado por padrão; liga com
``TRANSFEREGOV_CONVENIOS_ATIVO=true``.

Não guarda e-mail, telefone, endereço, conta bancária nem nome de responsável, que a
API também devolve.
"""

from __future__ import annotations

import json
import logging
import os
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import httpx
from fastapi import APIRouter, HTTPException

from src import territorial

logger = logging.getLogger(__name__)
router = APIRouter(tags=["transferegov"])

BASE = "https://api-publica.transferegov.gestao.gov.br/discricionarias"
PAGINA = "https://api-publica.transferegov.gestao.gov.br"
ANOS = 4
VERSAO = 1
_TEMPO_S = 25
_PAUSA_S = 2
_PARALELO = 4
_ESPERA_RESPOSTA_S = 10
_MARCADOR_S = 60 * 60
_NOVA_TENTATIVA_S = 30 * 60
_ANTIGA_S = 48 * 60 * 60
_POR_PAGINA = 200

PREFEITURA = "Administração Pública Municipal"
# Ordem em que a tela mostra.
SITUACOES = {
    "andamento": "Em andamento",
    "aprovado": "Aprovado, sem assinatura",
    "contas": "Em prestação de contas",
    "analise": "Em análise",
    "encerrado": "Encerrado",
    "recusado": "Recusado",
}

_trava = threading.Lock()
_trava_marcador = threading.Lock()
_em_curso: dict[str, threading.Event] = {}
_falhou_em: dict[str, float] = {}
_marcador: dict = {"valor": None, "em": 0.0, "falhou": False}


class FonteFora(Exception):
    """A API não devolveu a lista de propostas do município."""


def ativo() -> bool:
    return os.environ.get("TRANSFEREGOV_CONVENIOS_ATIVO", "").strip().lower() in {"1", "true", "sim"}


def _hoje() -> date:
    return (datetime.now(timezone.utc) - timedelta(hours=3)).date()


def _arquivo(codigo: str) -> Path:
    pasta = os.environ.get("TRANSFEREGOV_CONVENIOS_PASTA", "").strip()
    raiz = Path(pasta) if pasta else Path(tempfile.gettempdir()) / "transferegov_convenios"
    return raiz / f"{codigo}.json"


def _pedir(rota: str, **parametros) -> dict | None:
    """Uma nova tentativa; nulo se a fonte não respondeu com o formato esperado."""
    for vez in range(2):
        if vez:
            time.sleep(_PAUSA_S)
        try:
            r = httpx.get(f"{BASE}/{rota}", params=parametros, timeout=_TEMPO_S)
            r.raise_for_status()
            corpo = r.json()
            if isinstance(corpo, dict):
                return corpo
        except (httpx.HTTPError, ValueError):
            continue
    return None


def marcador() -> str | None:
    """Data da última carga, segundo a própria API. Conferida no máximo a cada hora.

    Pode demorar: só é chamada de dentro de uma thread de coleta ou de conferência.
    """
    with _trava_marcador:
        if time.time() - _marcador["em"] > _MARCADOR_S:
            corpo = _pedir("data-atualizacao")
            _marcador["em"] = time.time()
            valor = (corpo or {}).get("data_ultima_atualizacao")
            _marcador["falhou"] = not valor
            if valor:
                _marcador["valor"] = valor
    return _marcador["valor"]


def _valor(v: object) -> float | None:
    try:
        return float(v) if v not in (None, "") else None
    except (TypeError, ValueError):
        return None


def _situacao(p: dict, i: dict | None) -> str:
    if i:
        grupo = str(i.get("sit_convenio_grupo") or "").casefold()
        if grupo == "finalizado":
            return "encerrado"
        if "contas" in grupo:
            return "contas"
        return "andamento" if i.get("ind_assinado") == "SIM" else "aprovado"
    return {"Aprovadas": "aprovado", "Rejeitadas": "recusado"}.get(
        p.get("sit_proposta_grupo"), "analise"
    )


def normalizar(p: dict, i: dict | None, respondeu: bool = True) -> dict:
    """Uma proposta com o convênio dela, se houver. Só campos sem dado pessoal."""
    s = _situacao(p, i)
    i = i or {}
    return {
        "proposta": p.get("nr_proposta"),
        "convenio": i.get("nr_convenio"),
        "ano": p.get("ano_prop"),
        "quem": p.get("nm_proponente"),
        "orgao": p.get("desc_orgao_sup") or p.get("desc_orgao"),
        "modalidade": p.get("modalidade"),
        "objeto": " ".join(str(p.get("objeto_proposta") or "").split()) or None,
        "situacao": s,
        "situacao_nome": SITUACOES[s],
        "situacao_fonte": i.get("sit_convenio") or p.get("sit_proposta"),
        "repasse_rs": _valor(i.get("vl_repasse_conv")) if i else _valor(p.get("vl_repasse_prop")),
        "contrapartida_rs": _valor(
            i.get("vl_contrapartida_conv") if i else p.get("vl_contrapartida_prop")
        ),
        "pago_rs": _valor(i.get("vl_desembolsado_conv")),
        "vigencia_fim": i.get("dia_fim_vigenc_conv") or p.get("dia_fim_vigencia_proposta"),
        # Falso: a fonte aprovou, mas não respondeu sobre assinatura e pagamento.
        "convenio_respondeu": respondeu,
    }


def _recente(p: dict, hoje: date) -> bool:
    """Dos últimos anos, ou ainda dentro da vigência."""
    try:
        if int(p.get("ano_prop") or 0) > hoje.year - ANOS:
            return True
    except (TypeError, ValueError):
        pass
    return (
        p.get("sit_proposta_grupo") == "Aprovadas"
        and str(p.get("dia_fim_vigencia_proposta") or "") >= hoje.isoformat()
    )


def coletar(codigo: str) -> dict:
    """Lê na fonte tudo de um município. Falha parcial fica contada, não escondida."""
    base = marcador()
    filtro = {
        "cod_munic_ibge": codigo,
        "natureza_juridica": PREFEITURA,
        "tamanho_da_pagina": _POR_PAGINA,
    }
    with ThreadPoolExecutor(_PARALELO) as fila:
        primeira = _pedir("propostas", pagina=1, **filtro)
        if primeira is None or not isinstance(primeira.get("data"), list):
            raise FonteFora(codigo)
        resto = list(
            fila.map(
                lambda n: _pedir("propostas", pagina=n, **filtro),
                range(2, int(primeira.get("total_pages") or 1) + 1),
            )
        )
        # Página que falta mudaria a contagem sem ninguém ver.
        if any(r is None for r in resto):
            raise FonteFora(codigo)
        hoje = _hoje()
        propostas = list(
            {
                p["id_proposta"]: p for r in [primeira, *resto] for p in r["data"] if _recente(p, hoje)
            }.values()
        )

        def convenio(p: dict) -> tuple[dict | None, bool]:
            if p.get("sit_proposta_grupo") != "Aprovadas":
                return None, True
            r = _pedir("instrumento", id_proposta=p["id_proposta"])
            if r is None:
                return None, False
            return next(iter(r.get("data") or []), None), True

        itens = [normalizar(p, i, ok) for p, (i, ok) in zip(propostas, fila.map(convenio, propostas))]
    ordem = list(SITUACOES)
    itens.sort(key=lambda x: (ordem.index(x["situacao"]), -(x["ano"] or 0), -(x["repasse_rs"] or 0)))
    return {
        "versao": VERSAO,
        "base": base,
        "lido_em": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "desde": hoje.year - ANOS + 1,
        "sem_resposta": sum(not x["convenio_respondeu"] for x in itens),
        "itens": itens,
    }


def _ler(codigo: str) -> dict | None:
    try:
        d = json.loads(_arquivo(codigo).read_text(encoding="utf-8"))
        return d if d.get("versao") == VERSAO else None
    except (OSError, ValueError, AttributeError):
        return None


def _gravar(codigo: str, d: dict) -> None:
    destino = _arquivo(codigo)
    destino.parent.mkdir(parents=True, exist_ok=True)
    novo = destino.with_suffix(f".{os.getpid()}.novo")
    novo.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    novo.replace(destino)


def _idade_s(d: dict) -> float:
    return time.time() - datetime.fromisoformat(d["lido_em"]).timestamp()


def _precisa(d: dict | None) -> bool:
    if d is None:
        return True
    if d["sem_resposta"] and _idade_s(d) > _NOVA_TENTATIVA_S:
        return True
    atual = _marcador["valor"]
    return atual is not None and atual != d["base"]


def _conferir_base() -> None:
    """Confere a data por trás: quem abriu a ficha com cópia guardada não espera."""
    if time.time() - _marcador["em"] > _MARCADOR_S and not _trava_marcador.locked():
        threading.Thread(target=marcador, daemon=True).start()


def _disparar(codigo: str) -> threading.Event | None:
    """Coleta em segundo plano, uma por município. Nulo se acabou de falhar."""
    with _trava:
        if codigo in _em_curso:
            return _em_curso[codigo]
        if time.time() - _falhou_em.get(codigo, 0) < _NOVA_TENTATIVA_S:
            return None
        pronto = _em_curso[codigo] = threading.Event()

    def trabalho() -> None:
        try:
            _gravar(codigo, coletar(codigo))
            _falhou_em.pop(codigo, None)
        except Exception as exc:  # noqa: BLE001 - a thread nunca pode deixar o evento preso
            _falhou_em[codigo] = time.time()
            logger.warning("Convênios do Transferegov %s: %s", codigo, type(exc).__name__)
        finally:
            with _trava:
                _em_curso.pop(codigo, None)
            pronto.set()

    threading.Thread(target=trabalho, daemon=True).start()
    return pronto


def consultar(codigo: str, espera_s: float = _ESPERA_RESPOSTA_S) -> dict:
    """Cópia guardada na hora; sem ela, espera um pouco e avisa que ainda está lendo."""
    fonte = {
        "ativo": True,
        "fonte": "Transferegov, transferências discricionárias",
        "pagina": PAGINA,
        "licenca": "ODbL",
    }
    d = _ler(codigo)
    if d is not None:
        _conferir_base()
    if _precisa(d):
        pronto = _disparar(codigo)
        if d is None and pronto is not None:
            terminou = pronto.wait(espera_s)
            d = _ler(codigo)
            if d is None and not terminou:
                return {**fonte, "situacao": "buscando"}
    if d is None:
        return {**fonte, "situacao": "indisponivel"}
    antiga = _idade_s(d) > _ANTIGA_S and (_precisa(d) or _marcador["falhou"])
    return {**fonte, "situacao": "pronta", "copia_antiga": antiga, **d}


@router.get("/territorial/municipalities/{name}/convenios")
def municipio_convenios(name: str) -> dict:
    """Convênios e contratos de repasse da prefeitura, com situação e valor pago."""
    if not ativo():
        return {"ativo": False}
    perfil = territorial.get_municipality_profile(name)
    if perfil is None:
        raise HTTPException(status_code=404, detail=f"Município '{name}' não encontrado no Tocantins.")
    return {"municipio": perfil["nome"], **consultar(str(perfil["codigo_ibge"]))}
