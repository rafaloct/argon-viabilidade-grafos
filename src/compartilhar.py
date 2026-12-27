"""Título, descrição e cartão de compartilhamento das páginas que o servidor entrega.

Quem mostra a prévia de um link (WhatsApp, buscadores) lê o HTML e não roda o app. Por isso
o servidor escreve aqui o nome da página. Nada do que vem no endereço entra no HTML: o
município é procurado na lista oficial, e o nome escrito é o da lista.
"""

from __future__ import annotations

import re
import unicodedata
from functools import lru_cache
from html import escape
from urllib.parse import quote_plus

from src import territorial

# Fixo de propósito: montar pelo cabeçalho do pedido deixaria outro site se passar por este.
ENDERECO = "https://desenvolveto.ipexdesenvolvimento.cloud"
IMAGEM = f"{ENDERECO}/static/compartilhar.jpg"
IMAGEM_LARGURA, IMAGEM_ALTURA = 1200, 630
IMAGEM_TEXTO = "Desenvolve TO: mapa do Tocantins e o nome do site."

INICIO = ("Desenvolve TO: programas, emendas e crédito no Tocantins",
          "Procure programas com prazo, emendas e linhas de crédito para o seu município e veja se o seu projeto "
          "fica de pé. Cada dado traz a fonte e a data.")
EQUIPE = ("Desenvolve TO: monte o seu projeto em 4 passos",
          "Responda perguntas simples e receba a conta do projeto e os documentos para conferência. "
          "Não é promessa de crédito.")


def _norm(nome: str) -> str:
    sem = unicodedata.normalize("NFKD", nome).encode("ascii", "ignore").decode().lower()
    return " ".join(re.sub(r"[^a-z]+", " ", sem).split())


@lru_cache(maxsize=1)
def _municipios() -> dict[str, str]:
    return {_norm(m["nome"]): m["nome"] for m in territorial.load_to_centroides()["municipios"]}


def do_municipio(pedido: str) -> tuple[str, str, str] | None:
    """(título, descrição, endereço) quando o município existe; senão None."""
    nome = _municipios().get(_norm(pedido[:80])) if pedido else None
    if nome is None:
        return None
    # Sem número: o cartão fica guardado em outros sites e envelheceria sem aviso.
    return (f"{nome} (TO): emendas, programas e dados oficiais",
            f"O que as fontes públicas registram para {nome}, com a data de cada uma, e o que vale para montar um "
            "projeto no município.",
            f"/?aba=municipios&municipio={quote_plus(nome)}")


def aplicar(pagina: str, titulo: str, descricao: str, caminho: str = "/") -> str:
    """Troca título e descrição do ``<head>`` e acrescenta o cartão."""
    t, d, u = escape(titulo), escape(descricao), escape(ENDERECO + caminho)
    linhas = [f"<title>{t}</title>", f'<meta name="description" content="{d}">', f'<link rel="canonical" href="{u}">']
    linhas += [f'<meta property="{p}" content="{v}">' for p, v in (
        ("og:type", "website"), ("og:site_name", "Desenvolve TO"), ("og:locale", "pt_BR"), ("og:title", t),
        ("og:description", d), ("og:url", u), ("og:image", IMAGEM), ("og:image:width", IMAGEM_LARGURA),
        ("og:image:height", IMAGEM_ALTURA), ("og:image:alt", escape(IMAGEM_TEXTO)))]
    linhas.append('<meta name="twitter:card" content="summary_large_image">')
    topo, fecha, resto = pagina.partition("</head>")
    topo = re.sub(r'\s*<meta name="description"[^>]*>', "", topo)
    topo, trocas = re.subn(r"<title>.*?</title>", lambda _: "\n  ".join(linhas), topo, count=1, flags=re.S)
    return topo + fecha + resto if trocas and fecha else pagina
