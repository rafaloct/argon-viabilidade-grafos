"""Tira segredo e dado pessoal dos registros (logs), antes de qualquer saída.

Vale para todo ``logging`` do processo, inclusive bibliotecas, sem depender de quem
escreveu a mensagem. É a última barreira: a regra continua sendo não registrar o dado.

O IP do visitante fica só no registro de acesso do servidor web, onde o art. 15 do Marco
Civil (Lei 12.965/2014) trata da guarda. Nas demais mensagens ele sai.
"""

from __future__ import annotations

import logging
import re
import traceback

from src.pii_recognizers import mask_pii

_NOMES = r"[\w-]*(?:token|senha|password|passwd|secret|segredo|api[_-]?key|apikey|chave[_-]api|authorization|cookie)[\w-]*"
_REGRAS = (
    (re.compile(r"\beyJ[\w-]{5,}\.[\w-]{5,}\.[\w-]*"), "[segredo_removido]"),
    (re.compile(r"\b(?:sb_secret_|sk-|ghp_|github_pat_|glpat-|xox[bap]-|AKIA|AIza)[\w-]{10,}"), "[segredo_removido]"),
    (re.compile(r"(?i)\b(bearer|basic)\s+[\w.~+/=-]{8,}"), r"\1 [segredo_removido]"),
    (re.compile(r"(?i)(://[^\s:/@]*:)[^\s@/]+(?=@)"), r"\1[segredo_removido]"),
    (re.compile(rf"(?i)(\b{_NOMES}[\"']?\s*[=:]\s*[\"']?)(?!(?<=tokens[=:])\d+\b)(?!\[segredo|bearer|basic)[^\s\"'&,;)}}]+"), r"\1[segredo_removido]"),
    (re.compile(r"(?i)\b((?:phone|telefone|fone|whatsapp|cpf|cnpj|email|nome)=)[^\s&\"']+"), r"\1[removido]"),
    # Telefone como o WhatsApp manda: 55, DDD e número, sem separador.
    (re.compile(r"(?<![\w-])55[1-9]{2}9?\d{8}(?:@[\w.]+)?(?![\w-])"), "[fone_removido]"),
)
_IP = re.compile(r"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.])")
_CONSULTA = re.compile(r"(\?)\S+")
_fabrica_original = logging.getLogRecordFactory()


def limpar(texto: str, *, tirar_ip: bool = True) -> str:
    for padrao, troca in _REGRAS:
        texto = padrao.sub(troca, texto)
    if tirar_ip:
        # Antes do detector de documentos, para um IP não virar "RG".
        texto = _IP.sub(lambda m: m[0] if m[0] in {"127.0.0.1", "0.0.0.0"} else "[ip_removido]", texto)
    return mask_pii(texto)[0]


def _registro(*args, **kwargs) -> logging.LogRecord:
    r = _fabrica_original(*args, **kwargs)
    try:
        if r.name == "uvicorn.access" and isinstance(r.args, tuple) and len(r.args) == 5:
            # (IP e porta, método, caminho, versão, status): some tudo o que vem depois do "?".
            cliente, metodo, caminho, versao, status = r.args
            caminho = limpar(_CONSULTA.sub(r"\1[removido]", str(caminho)))
            r.args = (cliente, metodo, caminho, versao, status)
            return r
        original = r.getMessage()
        limpo = limpar(original)
        if limpo != original:
            r.msg, r.args = limpo, ()
        if r.exc_info and r.exc_info[0]:
            # Quem formata usa exc_text quando ele já existe.
            r.exc_text = limpar("".join(traceback.format_exception(*r.exc_info))).rstrip()
    except Exception:
        # Na dúvida, não deixa passar o texto cru.
        r.msg, r.args, r.exc_info, r.exc_text = "[mensagem retida: falha ao limpar]", (), None, None
    return r


def instalar() -> None:
    logging.setLogRecordFactory(_registro)
