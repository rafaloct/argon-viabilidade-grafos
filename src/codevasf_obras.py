"""Obras ligadas à CODEVASF no Tocantins, lidas do Obrasgov.br (dados abertos).

Por que o Obrasgov.br: o Geoportal da CODEVASF responde com desafio antirrobô e
nenhum serviço de obras dele pôde ser verificado. O inventário de bases da própria
CODEVASF diz que ela é obrigada a manter seus projetos no Obrasgov.br.

Desligado por padrão (``CODEVASF_OBRAS_ATIVA``). A coleta roda em segundo plano, no
máximo uma vez por semana, e a tela só lê a cópia guardada. Fontes, regras e limites:
``docs/CODEVASF_FONTES.md``.
"""

from __future__ import annotations

import json
import logging
import os
import re
import tempfile
import threading
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import Any, Optional

import httpx

from src import territorial

logger = logging.getLogger(__name__)

BASE_URL = "https://api-publica.obrasgov.gestao.gov.br/obras"
DOCUMENTACAO_URL = "https://api-publica.obrasgov.gestao.gov.br/obras/docs"
LICENCA_URL = "https://opendatacommons.org/licenses/odbl/1-0/"
VALIDADE_S = 7 * 24 * 3600
ESPERA_APOS_FALHA_S = 6 * 3600
TIMEOUT_S = 60.0
PAGINA = 200          # máximo aceito pela API
MAX_PAGINAS = 60
VERSAO_CACHE = 1

DEFINICOES = {
    "registrada": "Está no cadastro do Obrasgov.br. Não quer dizer que começou.",
    "em_execucao": "A fonte diz “Em execução”. O percentual é o último informado por quem cuida da obra.",
    "executada": "A fonte diz “Concluída”. Não foi conferida em campo.",
    "empenhada": "Dinheiro reservado no orçamento. Ainda não é pagamento.",
    "paga": "Só aparece quando a fonte traz valor pago. Zero ou vazio na fonte vira “sem registro na base”.",
}

_transporte: Optional[httpx.BaseTransport] = None   # só os testes trocam
_trava = threading.Lock()
_coletando = False
_falhou_em: Optional[float] = None

# Municípios cujo nome também é palavra comum: só valem com “município de” antes ou “TO” depois.
_NOMES_AMBIGUOS = {"peixe", "almas", "combinado", "centenario", "natividade"}
_TIPOS = (
    ("Poços", r"\bpocos?\b"),
    ("Cisternas", r"\bcisternas?\b"),
    ("Pavimentação", r"paviment|recape|asfalt|\bcbuq\b|\btsd\b|bloquete|qualificacao viaria"),
    ("Pontes", r"\bpontes?\b|viaduto|passage[mn]s? molhada"),
    ("Drenagem", r"drenagem"),
    ("Estradas vicinais", r"vicina(l|is)"),
)
_ESTADO = re.compile(r"\bestado d[eo] tocantins\b|\bsede/to\b")


def ativa() -> bool:
    return os.environ.get("CODEVASF_OBRAS_ATIVA", "").strip().lower() in {"1", "true", "yes", "on"}


def _caminho() -> str:
    return (os.environ.get("CODEVASF_OBRAS_CACHE_PATH", "").strip()
            or os.path.join(tempfile.gettempdir(), "desenvolve_codevasf_obras.json"))


def _norm(texto: Any) -> str:
    sem = unicodedata.normalize("NFKD", str(texto or "")).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", sem).strip().lower()


def _da_codevasf(nome: Any) -> bool:
    n = _norm(nome)
    return "codevasf" in n or "desenvolvimento dos vales do sao francisco" in n


# ---------------------------------------------------------------- regras
def _papel(projeto: dict) -> Optional[str]:
    executa = _da_codevasf(projeto.get("organizacao_resp")) or any(
        _da_codevasf(e.get("organizacao_executor")) for e in projeto.get("executores") or [])
    if executa:
        return "executa"
    if any(_da_codevasf(r.get("organizacao_repassador")) for r in projeto.get("repassadores") or []):
        return "repassa"
    return None


def classificar_tipos(projeto: dict) -> list[str]:
    """Tipo pela palavra do nome; sem palavra, pela descrição; sem as duas, pelo subtipo da fonte."""
    subtipos = " ".join(str(e.get("subtipo") or "") for e in projeto.get("eixos_tipos") or [])
    for texto in (projeto.get("desc_nome"), projeto.get("desc_projeto"), subtipos):
        achados = [nome for nome, regra in _TIPOS if re.search(regra, _norm(texto))]
        if achados:
            return achados
    return ["Outras"]


def municipios_citados(texto: Any, nomes: list[str]) -> list[str]:
    """Municípios escritos no texto. O nome mais longo vence e não conta duas vezes."""
    resto = _norm(texto)
    achados = []
    for nome in sorted(nomes, key=len, reverse=True):
        chave = re.escape(_norm(nome))
        if _norm(nome) in _NOMES_AMBIGUOS:
            regra = rf"(?:municipio de {chave}\b|\b{chave}\s*[-/(]\s*to\b)"
        else:
            regra = rf"\b{chave}\b"
        novo = re.sub(regra, " | ", resto)
        if novo != resto:
            achados.append(nome)
            resto = novo
    return sorted(achados)


def localizar(projeto: dict, pontos: list[str], nomes: list[str]) -> tuple[str, list[str], list[str]]:
    """(situação do local, municípios da obra, municípios citados no texto).

    O ponto do cadastro erra: há obra de Ananás com ponto em Wanderlândia e obra do
    estado inteiro com ponto na sede, em Palmas. Só entra no mapa o que não se contradiz.
    """
    texto = f"{projeto.get('desc_nome') or ''} . {projeto.get('desc_projeto') or ''}"
    # O nome da obra manda; a descrição só decide quando o nome não cita município.
    citados = municipios_citados(projeto.get("desc_nome"), nomes) or municipios_citados(texto, nomes)
    if citados:
        if not pontos or set(pontos) & set(citados):
            return "citado", citados, citados
        return "divergente", [], citados
    if _ESTADO.search(_norm(texto)) or (_papel(projeto) == "executa" and pontos in ([], ["Palmas"])):
        return "amplo", [], []
    if pontos:
        return "ponto", pontos, []
    return "sem_local", [], []


def _dinheiro(valores: list[Any]) -> Optional[float]:
    """Soma, ou None. A fonte usa 0 e 0,01 para “não informado”."""
    total = round(sum(float(v) for v in valores if v is not None), 2)
    return total if total >= 1 else None


def _empenhos(linhas: list[dict]) -> dict:
    unicos = {(l.get("ug_emitente"), l.get("nr_empenho") or l.get("id_minuta")): l for l in linhas}
    itens = list(unicos.values())
    return {
        "empenhado": _dinheiro([l.get("valor_empenho") for l in itens]),
        "pago": _dinheiro([l.get(k) for l in itens for k in ("pago", "rppago")]),
    }


def montar_obra(projeto: dict, geometrias: list[dict], execucoes: list[dict],
                empenhos: list[dict], por_codigo: dict[int, str]) -> dict:
    # Pelo código do IBGE: a fonte ainda escreve “Fortaleza do Tabocão”.
    pontos = sorted({por_codigo[g["cod_ibge"]] for g in geometrias if g.get("cod_ibge") in por_codigo})
    local, municipios, citados = localizar(projeto, pontos, list(por_codigo.values()))
    medidas = sorted((e for e in execucoes if e.get("percentual_execucao_fisica") is not None),
                     key=lambda e: str(e.get("dt_atualizacao_execucao") or ""))
    ultima = medidas[-1] if medidas else {}
    return {
        "id": projeto["id_projeto_investimento"],
        "nome": re.sub(r"\s+", " ", str(projeto.get("desc_nome") or "")).strip() or None,
        "tipos": classificar_tipos(projeto),
        "papel": _papel(projeto),
        "responsavel": projeto.get("organizacao_resp"),
        "situacao": projeto.get("situacao"),
        "local": local,
        "municipios": municipios,
        "ponto_da_fonte": pontos,
        "citados_no_texto": citados,
        "previsto": _dinheiro([i.get("vl_investimento_previsto")
                               for i in projeto.get("investimentos_previstos") or []]),
        **_empenhos(empenhos),
        "execucao_fisica": ultima.get("percentual_execucao_fisica"),
        "execucao_em": str(ultima.get("dt_atualizacao_execucao") or "")[:10] or None,
        "cadastrada_em": projeto.get("dt_cadastro"),
        "fim_previsto": projeto.get("dt_final_prevista"),
    }


# ---------------------------------------------------------------- coleta
def _paginas(cliente: httpx.Client, recurso: str, **filtros: Any) -> list[dict]:
    """Todas as páginas ou erro: lista pela metade nunca é guardada."""
    linhas: list[dict] = []
    pagina = 1
    while True:
        r = cliente.get(f"{BASE_URL}/{recurso}",
                        params={**filtros, "pagina": pagina, "tamanho_da_pagina": PAGINA})
        r.raise_for_status()
        corpo = r.json()
        linhas += corpo["data"]
        if pagina >= corpo["total_pages"]:
            break
        pagina += 1
        if pagina > MAX_PAGINAS:
            raise ValueError(f"{recurso}: mais páginas que o esperado")
    if len(linhas) != corpo["total_items"]:
        raise ValueError(f"{recurso}: vieram {len(linhas)} de {corpo['total_items']}")
    return linhas


def coletar() -> dict:
    por_codigo = {int(m["codigo_ibge"]): m["nome"] for m in territorial.load_to_centroides()["municipios"]}
    with httpx.Client(timeout=TIMEOUT_S, transport=_transporte) as cliente:
        r = cliente.get(f"{BASE_URL}/data-atualizacao")
        r.raise_for_status()
        data_base = str(r.json()["data_ultima_atualizacao"])[:10]
        # A API filtra por responsável, não por repassador: por isso lê o estado todo.
        projetos = [p for p in _paginas(cliente, "projeto-investimento", uf_principal="TO") if _papel(p)]

        def completar(p: dict) -> dict:
            chave = {"id_projeto_investimento": p["id_projeto_investimento"]}
            return montar_obra(p, _paginas(cliente, "geometria", **chave),
                               _paginas(cliente, "execucao-fisica", **chave),
                               _paginas(cliente, "empenho", **chave), por_codigo)

        with ThreadPoolExecutor(max_workers=3) as fila:
            obras = list(fila.map(completar, projetos))
    obras.sort(key=lambda o: _norm(o["nome"]))
    return {"versao": VERSAO_CACHE, "data_base": data_base,
            "coletado_em": datetime.now(timezone.utc).isoformat(timespec="seconds"), "obras": obras}


def _ler() -> Optional[dict]:
    try:
        with open(_caminho(), encoding="utf-8") as f:
            guardado = json.load(f)
        return guardado if guardado.get("versao") == VERSAO_CACHE else None
    except (OSError, ValueError, AttributeError):
        return None


def _gravar(dados: dict) -> None:
    destino = _caminho()
    provisorio = f"{destino}.{os.getpid()}.novo"
    with open(provisorio, "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False)
    os.replace(provisorio, destino)


def _idade_s(dados: dict) -> float:
    return time.time() - datetime.fromisoformat(dados["coletado_em"]).timestamp()


def atualizar() -> bool:
    """Coleta e guarda. Falha mantém a cópia anterior e segura nova tentativa por 6 horas."""
    global _coletando, _falhou_em
    try:
        _gravar(coletar())
        _falhou_em = None
        return True
    except (httpx.HTTPError, ValueError, KeyError, TypeError, OSError) as exc:
        _falhou_em = time.time()
        logger.warning("obras CODEVASF: coleta falhou (%s)", type(exc).__name__)
        return False
    finally:
        _coletando = False


def _disparar() -> None:
    global _coletando
    with _trava:
        espera = _falhou_em is not None and time.time() - _falhou_em < ESPERA_APOS_FALHA_S
        if _coletando or espera:
            return
        _coletando = True
    threading.Thread(target=atualizar, daemon=True).start()


def consultar() -> dict:
    """O que a tela lê. Nunca espera pela fonte."""
    if not ativa():
        return {"ativa": False}
    dados = _ler()
    vencida = dados is None or _idade_s(dados) > VALIDADE_S
    if vencida:
        _disparar()
    return {
        "ativa": True,
        "situacao": "pronta" if dados else "buscando" if _coletando else "indisponivel",
        "desatualizada": bool(dados) and vencida,
        "data_base": dados and dados["data_base"],
        "coletado_em": dados and dados["coletado_em"],
        "obras": dados["obras"] if dados else [],
        "definicoes": DEFINICOES,
        "fonte": {"nome": "Obrasgov.br, dados abertos", "url": DOCUMENTACAO_URL,
                  "licenca": "ODbL 1.0", "licenca_url": LICENCA_URL},
    }
