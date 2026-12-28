"""Compras públicas do Tocantins que ainda recebem proposta, lidas do PNCP.

Fonte: API de consulta do Portal Nacional de Contratações Públicas, aberta e sem
chave. Desligado por padrão (``PNCP_COMPRAS_ATIVA``). Regras, limites e as demais
fontes avaliadas: ``docs/MATRIZ_APIS_PUBLICAS.md``.
"""

from __future__ import annotations

import re
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

import httpx

from src import territorial
from src.copia_local import CopiaLocal

BASE_URL = "https://pncp.gov.br/api/consulta"
DOCUMENTACAO_URL = "https://pncp.gov.br/api/consulta/swagger-ui/index.html"
VALIDADE_S = 6 * 3600
DESCARTE_S = 72 * 3600        # prazo e situação mudam: cópia mais velha não é mostrada
ESPERA_APOS_FALHA_S = 600     # instabilidade do PNCP costuma passar em minutos
ESPERAS_S = (2.0, 6.0, 15.0)  # antes de pedir de novo a mesma página
TEMPORARIOS = {408, 425, 429, 500, 502, 503, 504}
TIMEOUT_S = 60.0
PAGINA = 50                   # 500 devolve erro 400
MAX_PAGINAS = 60
ANOS_A_FRENTE = 15            # há credenciamento com prazo de vários anos
VALOR_A_CONFERIR = 1e9        # a fonte traz edital municipal de R$ 26,9 bilhões
BRASILIA = timezone(timedelta(hours=-3))

_transporte: Optional[httpx.BaseTransport] = None   # só os testes trocam
_CPF = re.compile(r"\b\d{3}\.?\d{3}\.?\d{3}-\d{2}\b")
_PORTAL = re.compile(r"^\s*\[([^\]]{2,60})\]\s*-\s*")

copia = CopiaLocal(
    nome="compras PNCP", var_ativa="PNCP_COMPRAS_ATIVA", var_caminho="PNCP_COMPRAS_CACHE_PATH",
    arquivo="desenvolve_pncp_compras.json", validade_s=VALIDADE_S, espera_s=ESPERA_APOS_FALHA_S,
    versao=1, coletar=lambda: coletar())


def _agora() -> datetime:
    return datetime.now(BRASILIA).replace(tzinfo=None)


def _tipo(modalidade: str) -> str:
    m = modalidade.lower()
    if "credenciamento" in m or "pré-qualificação" in m:
        return "Credenciamento"
    if "dispensa" in m:
        return "Dispensa"
    return "Licitação"


def montar_compra(c: dict, por_codigo: dict[str, str]) -> Optional[dict]:
    """Uma compra aberta, ou None quando está suspensa, anulada, revogada ou sem município do estado."""
    unidade, orgao = c["unidadeOrgao"], c["orgaoEntidade"]
    municipio = por_codigo.get(str(unidade.get("codigoIbge")))
    if c.get("situacaoCompraId") != 1 or not municipio:
        return None
    datetime.fromisoformat(c["dataEncerramentoProposta"])   # data ruim derruba a coleta, não vira prazo errado
    texto = str(c.get("objetoCompra") or "")
    valor = float(c.get("valorTotalEstimado") or 0)
    numero = str(c.get("numeroCompra") or "")
    return {
        "id": c["numeroControlePNCP"],
        "objeto": _CPF.sub("[documento omitido]", re.sub(r"\s+", " ", _PORTAL.sub("", texto)).strip()) or None,
        "municipio": municipio,
        "orgao": orgao.get("razaoSocial"),
        "unidade": unidade.get("nomeUnidade"),
        "modalidade": c.get("modalidadeNome"),
        "tipo": _tipo(str(c.get("modalidadeNome") or "")),
        "numero": numero if str(c["anoCompra"]) in numero else f"{numero}/{c['anoCompra']}",
        "abre_em": c.get("dataAberturaProposta"),
        "encerra_em": c["dataEncerramentoProposta"],
        "valor_estimado": valor if valor >= 1 else None,
        "valor_a_conferir": valor >= VALOR_A_CONFERIR,
        "url": f"https://pncp.gov.br/app/editais/{orgao['cnpj']}/{c['anoCompra']}/{c['sequencialCompra']}",
    }


def _ler_pagina(cliente: httpx.Client, params: dict[str, Any]) -> httpx.Response:
    """Uma página da lista. Erro passageiro é pedido de novo: sem isso, uma página
    que falha descarta a coleta inteira. Recusa definitiva (400, 403…) sobe na hora."""
    url = f"{BASE_URL}/v1/contratacoes/proposta"
    for espera in ESPERAS_S:
        try:
            r = cliente.get(url, params=params)
        except httpx.TransportError:   # rede ou tempo esgotado
            r = None
        if r is not None and r.status_code not in TEMPORARIOS:
            break
        pedida = r.headers.get("retry-after", "") if r is not None else ""
        time.sleep(min(float(pedida), 60.0) if pedida.isdigit() else espera)
    else:
        r = cliente.get(url, params=params)
    r.raise_for_status()
    return r


def coletar() -> dict:
    por_codigo = {str(m["codigo_ibge"]): m["nome"] for m in territorial.load_to_centroides()["municipios"]}
    limite = _agora().replace(month=12, day=31, year=_agora().year + ANOS_A_FRENTE)
    unicas: dict[str, dict] = {}
    with httpx.Client(timeout=TIMEOUT_S, transport=_transporte) as cliente:
        pagina = total = 1
        registros = 0
        while pagina <= total:
            r = _ler_pagina(cliente, {
                "uf": "TO", "dataFinal": limite.strftime("%Y%m%d"), "pagina": pagina, "tamanhoPagina": PAGINA})
            if r.status_code == 204:      # sem conteúdo: vazio de verdade só na primeira página
                if pagina > 1:
                    raise ValueError("PNCP: página do meio veio vazia")
                break
            corpo = r.json()
            total, registros = corpo["totalPaginas"], corpo["totalRegistros"]
            if total > MAX_PAGINAS or (pagina < total and len(corpo["data"]) != PAGINA):
                raise ValueError("PNCP: página incompleta ou resposta maior que o esperado")
            unicas |= {c["numeroControlePNCP"]: c for c in corpo["data"]}
            pagina += 1
    # A lista muda enquanto é lida: aceita diferença de até 1%.
    if len(unicas) < registros * 0.99:
        raise ValueError(f"PNCP: vieram {len(unicas)} de {registros}")
    compras = [x for x in (montar_compra(c, por_codigo) for c in unicas.values()) if x]
    compras.sort(key=lambda x: (x["encerra_em"], x["id"]))
    return {"versao": 1, "coletado_em": datetime.now(timezone.utc).isoformat(timespec="seconds"), "compras": compras}


def consultar() -> dict[str, Any]:
    """O que a tela lê. Nunca espera pela fonte e nunca devolve compra com prazo encerrado."""
    if not copia.ativa():
        return {"ativa": False}
    dados, vencida, situacao = copia.consultar()
    if dados and copia.idade_s(dados) > DESCARTE_S:
        dados, situacao = None, "buscando" if copia.coletando else "indisponivel"
    agora = _agora().isoformat(timespec="seconds")
    return {
        "ativa": True,
        "situacao": situacao,
        "desatualizada": bool(dados) and vencida,
        "coletado_em": dados and dados["coletado_em"],
        "compras": [c for c in dados["compras"] if c["encerra_em"] > agora] if dados else [],
        "fonte": {"nome": "Portal Nacional de Contratações Públicas", "url": DOCUMENTACAO_URL},
    }
