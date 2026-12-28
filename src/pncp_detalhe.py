"""Itens, arquivos, resultados, contratos e termos de uma compra do PNCP, só quando alguém abre a compra.

Fonte: API de integração do Portal Nacional de Contratações Públicas, consultas abertas
e sem chave. Usa a mesma chave de ligar de ``pncp_compras`` e só atende compra que está
na lista dela. Regras e limites: ``docs/PNCP_DETALHE.md``.
"""

from __future__ import annotations

import logging
import re
import threading
import time
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import Any, Optional

import httpx

from src import pncp_compras

logger = logging.getLogger(__name__)

BASE_URL = "https://pncp.gov.br/api/pncp/v1/orgaos"
DOCUMENTACAO_URL = "https://pncp.gov.br/api/pncp/swagger-ui/index.html"
VALIDADE_S = 6 * 3600
VALIDADE_PARCIAL_S = 10 * 60    # leitura com falha é refeita logo
TIMEOUT_S = 12.0
GUARDADAS = 200
MAX_ITENS = 50
MAX_RESULTADOS = 10             # itens com resultado consultados por compra
MAX_CONTRATOS = 10              # contratos com termos consultados por compra

_transporte: Optional[httpx.BaseTransport] = None   # só os testes trocam
_CONTROLE = re.compile(r"^(\d{14})-1-(\d{6})/(\d{4})$")
_NUMERO_DE_PESSOA = re.compile(r"\d{3}\.?\d{3}\.?\d{3}-?\d{2}|\b\d{2}\.?\d{3}\.?\d{3}\b")
_EMPRESARIO_INDIVIDUAL = "2135"
_guardadas: OrderedDict[str, dict] = OrderedDict()
_trava = threading.Lock()
_travas: dict[str, threading.Lock] = {}


class _SemResposta(Exception):
    pass


def _ler(cliente: httpx.Client, caminho: str, vazio_404: bool = False, **parametros) -> Any:
    """204 é "sem registro". 404 também, mas só em contratos: é como a fonte responde ali."""
    try:
        r = cliente.get(f"{BASE_URL}/{caminho}", params=parametros)
        if r.status_code == 204 or (vazio_404 and r.status_code == 404):
            return []
        r.raise_for_status()
        return r.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise _SemResposta(caminho) from exc


def _valor(v: Any) -> Optional[float]:
    """A fonte usa 0 e 0,0001 quando o órgão não informa: não é preço."""
    try:
        return float(v) if float(v) >= 0.01 else None
    except (TypeError, ValueError):
        return None


def _texto(v: Any) -> Optional[str]:
    return pncp_compras._CPF.sub("[documento omitido]", re.sub(r"\s+", " ", str(v or "")).strip()) or None


def _fornecedor(x: dict) -> str:
    """Nome só de empresa. Pessoa física e empresário individual ficam sem nome."""
    nome = _texto(x.get("nomeRazaoSocialFornecedor"))
    if x.get("tipoPessoa") != "PJ":
        return "Pessoa física, nome omitido"
    if str(x.get("naturezaJuridicaId")) == _EMPRESARIO_INDIVIDUAL or _NUMERO_DE_PESSOA.search(nome or ""):
        return "Empresário individual, nome omitido"
    return nome or "Nome não informado"


def _itens(cliente: httpx.Client, base: str) -> dict:
    total = _ler(cliente, f"{base}/itens/quantidade")
    itens = _ler(cliente, f"{base}/itens", pagina=1, tamanhoPagina=MAX_ITENS)
    return {"total": max(total if isinstance(total, int) else 0, len(itens)), "lista": [{
        "numero": i["numeroItem"],
        "descricao": _texto(i.get("descricao")),
        "quantidade": i.get("quantidade"),
        "unidade": i.get("unidadeMedida"),
        "valor_unitario": None if i.get("orcamentoSigiloso") else _valor(i.get("valorUnitarioEstimado")),
        "sigiloso": bool(i.get("orcamentoSigiloso")),
        "situacao": i.get("situacaoCompraItemNome"),
        "tem_resultado": bool(i.get("temResultado")),
    } for i in itens]}


def _arquivos(cliente: httpx.Client, base: str) -> list[dict]:
    return [{"titulo": _texto(a.get("titulo")) or "Arquivo", "tipo": a.get("tipoDocumentoNome"), "url": a["url"]}
            for a in _ler(cliente, f"{base}/arquivos", pagina=1, tamanhoPagina=50)
            if a.get("statusAtivo", True) and str(a.get("url")).startswith("https://pncp.gov.br/")]


def _resultados(cliente: httpx.Client, base: str, numero: int) -> list[dict]:
    return [{"fornecedor": _fornecedor(r), "valor_unitario": _valor(r.get("valorUnitarioHomologado")),
             "quantidade": r.get("quantidadeHomologada"), "data": r.get("dataResultado")}
            for r in _ler(cliente, f"{base}/itens/{numero}/resultados") if not r.get("dataCancelamento")]


def _contratos(cliente: httpx.Client, cnpj: str, ano: str, sequencial: int) -> dict:
    r = _ler(cliente, f"{cnpj}/contratos/contratacao/{ano}/{sequencial}", vazio_404=True, pagina=1,
             tamanhoPagina=MAX_CONTRATOS)
    dados = r["data"] if isinstance(r, dict) else r
    return {"total": max(r.get("totalRegistros") or 0, len(dados)) if isinstance(r, dict) else 0, "lista": [{
        "numero": f"{c.get('numeroContratoEmpenho')}/{c.get('anoContrato')}",
        "fornecedor": _fornecedor(c),
        "valor": _valor(c.get("valorGlobal")),
        "inicio": c.get("dataVigenciaInicio"),
        "fim": c.get("dataVigenciaFim"),
        "url": f"https://pncp.gov.br/app/contratos/{c['orgaoEntidade']['cnpj']}/{c['anoContrato']}/{c['sequencialContrato']}",
        "_termos": f"{c['orgaoEntidade']['cnpj']}/contratos/{c['anoContrato']}/{c['sequencialContrato']}/termos",
    } for c in dados]}


def _termos(cliente: httpx.Client, caminho: str) -> list[dict]:
    return [{"tipo": t.get("tipoTermoContratoNome"), "objeto": _texto(t.get("objetoTermoContrato")),
             "data": t.get("dataAssinatura"), "valor_acrescido": _valor(t.get("valorAcrescido"))}
            for t in _ler(cliente, caminho, pagina=1, tamanhoPagina=50)]


def ler_na_fonte(cnpj: str, ano: str, sequencial: int) -> dict:
    """Cada parte falha sozinha: a que não respondeu vem nula e entra em ``falhas``."""
    falhas: list[str] = []
    base = f"{cnpj}/compras/{ano}/{sequencial}"
    with httpx.Client(timeout=TIMEOUT_S, transport=_transporte) as cliente, ThreadPoolExecutor(4) as fila:
        def pedir(parte: str, f, *a):
            def tarefa():
                try:
                    return f(cliente, *a)
                except (_SemResposta, KeyError, TypeError, AttributeError):
                    falhas.append(parte)
                    return None
            return fila.submit(tarefa)

        itens = pedir("itens", _itens, base)
        arquivos = pedir("arquivos", _arquivos, base)
        contratos = pedir("contratos", _contratos, cnpj, ano, sequencial)
        itens, arquivos, contratos = itens.result(), arquivos.result(), contratos.result()
        com_resultado = [i for i in (itens or {"lista": []})["lista"] if i["tem_resultado"]]
        resultados = [(i, pedir("resultados", _resultados, base, i["numero"])) for i in com_resultado[:MAX_RESULTADOS]]
        termos = [(c, pedir("termos", _termos, c.pop("_termos"))) for c in (contratos or {"lista": []})["lista"]]
        for i, r in resultados:
            i["resultados"] = r.result()
        for c, t in termos:
            c["termos"] = t.result()
    return {"itens": itens, "arquivos": arquivos, "contratos": contratos, "falhas": sorted(set(falhas)),
            "lido_em": datetime.now(timezone.utc).isoformat(timespec="seconds")}


def _conhecida(id_: str) -> Optional[dict]:
    return next((c for c in (pncp_compras.copia.ler() or {}).get("compras", []) if c["id"] == id_), None)


def consultar(id_: str) -> Optional[dict]:
    """Detalhe pelo número de controle do PNCP. Nulo se a compra não está na lista de compras abertas."""
    if not pncp_compras.copia.ativa():
        return {"ativa": False}
    controle = _CONTROLE.match(id_)
    compra = _conhecida(id_) if controle else None
    if not controle or not compra:
        return None
    with _trava:
        vez = _travas.setdefault(id_, threading.Lock())
    with vez:   # dois cliques na mesma compra fazem uma leitura só
        with _trava:
            guardada = _guardadas.get(id_)
        antiga = False
        validade = VALIDADE_PARCIAL_S if guardada and (guardada["dados"]["falhas"] or guardada["falhou"]) else VALIDADE_S
        if not guardada or time.monotonic() - guardada["em"] > validade:
            novo = ler_na_fonte(controle[1], controle[3], int(controle[2]))
            nada = all(novo[p] is None for p in ("itens", "arquivos", "contratos"))
            if nada:
                logger.warning("PNCP: detalhe sem resposta")
            # Fonte fora: fica a cópia anterior, dita como antiga.
            dados = guardada["dados"] if nada and guardada else novo
            guardada = {"dados": dados, "em": time.monotonic(), "falhou": nada}
            with _trava:
                _guardadas[id_] = guardada
                _guardadas.move_to_end(id_)
                while len(_guardadas) > GUARDADAS:
                    _travas.pop(_guardadas.popitem(last=False)[0], None)
        antiga = guardada["falhou"] and guardada["dados"]["itens"] is not None
    return {"ativa": True, "id": id_, "url": compra["url"], "copia_antiga": antiga, **guardada["dados"],
            "fonte": {"nome": "Portal Nacional de Contratações Públicas", "url": DOCUMENTACAO_URL}}
