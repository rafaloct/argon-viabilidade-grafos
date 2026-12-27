"""Focos de queimada por município, contados pelo satélite de referência do INPE.

Arquivos abertos do Programa Queimadas, conferidos em 27/12/2026: um por ano fechado
(só o satélite de referência) e um por mês (todos os satélites, filtrados aqui).
Cada linha da fonte tem a coordenada do foco. Ela não é guardada: a leitura soma por
município e descarta a linha.

Rodar: ``python -m scripts.fontes.queimadas``
"""

from __future__ import annotations

import csv
import io
import time
import zipfile
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from typing import Iterable, Iterator

import httpx

from scripts.fontes import comum

BASE = "https://dataserver-coids.inpe.br/queimadas/queimadas/focos/csv"
SATELITE = "AQUA_M-T"   # referência do INPE desde 2002, para comparar um ano com outro
MESES = ("janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro",
         "outubro", "novembro", "dezembro")


def _do_mes(ano: int, mes: int) -> str:
    return f"{BASE}/mensal/Brasil/focos_mensal_br_{ano}{mes:02d}.csv"


def _do_ano(ano: int) -> str:
    return f"{BASE}/anual/Brasil_sat_ref/focos_br_ref_{ano}.zip"


def contar(linhas: Iterable[str], periodo: str) -> Counter:
    """Focos do Tocantins por código do IBGE. ``periodo`` (2026 ou 2026-11) confere a data de cada linha."""
    tabela, total, lidas = comum.municipios(), Counter(), 0
    for r in csv.DictReader(linhas):
        lidas += 1
        quando = r.get("data_hora_gmt") or r.get("data_pas") or ""
        if not quando.startswith(periodo):
            raise ValueError(f"data fora de {periodo}: {quando!r}")
        # O arquivo do ano já vem só com o satélite de referência e não traz a coluna.
        if "satelite" in r and r["satelite"] != SATELITE:
            continue
        if comum.norm(r["estado"]) == "tocantins":
            # O nome está nos dois arquivos; o código do IBGE, só no do mês.
            total[comum.codigo(r["municipio"], tabela)] += 1
    if not lidas:
        raise ValueError(f"arquivo vazio: {periodo}")
    if not total:
        raise ValueError(f"nenhum foco no estado em {periodo}: conferir o arquivo")
    return total


def baixar(url: str, tentativas: int = 3) -> bytes:
    for n in range(tentativas):
        try:
            r = httpx.get(url, timeout=120, follow_redirects=True)
            r.raise_for_status()
            return r.content
        except httpx.HTTPError:
            if n == tentativas - 1:
                raise
            time.sleep(3 * (n + 1))
    raise AssertionError


def _linhas_zip(conteudo: bytes) -> Iterator[str]:
    with zipfile.ZipFile(io.BytesIO(conteudo)) as z:
        nomes = [n for n in z.namelist() if n.endswith(".csv")]
        if len(nomes) != 1:
            raise ValueError(f"esperava um CSV no arquivo do ano, vieram {len(nomes)}")
        with z.open(nomes[0]) as f:
            yield from io.TextIOWrapper(f, "utf-8", newline="")


def montar(ano: int, no_ano: Counter, ate_mes: int, no_atual: Counter) -> dict:
    """``ate_mes`` é o último mês completo do ano seguinte a ``ano``; 0 quando ainda não há."""
    fim = MESES[ate_mes - 1] if ate_mes else ""
    periodo = f"janeiro a {fim} de {ano + 1}" if ate_mes > 1 else f"{fim} de {ano + 1}"
    municipios = {}
    for ibge in sorted(no_ano.keys() | no_atual.keys()):
        # Zero aqui é contagem: o satélite passou, e a base cobre o estado inteiro.
        linhas = [comum.linha(f"Focos em {ano}", no_ano[ibge], "n")]
        if ate_mes:
            linhas.append(comum.linha(f"Focos de {periodo}", no_atual[ibge], "n"))
        municipios[ibge] = linhas
    return {
        "id": "queimadas", "nome": "INPE Queimadas", "titulo": "Focos de queimada",
        "pagina": "https://data.inpe.br/queimadas/dados-abertos/",
        "licenca": "CC BY-SA 4.0; crédito INPE, Programa Queimadas. Totais por município calculados aqui.",
        "definicao": "Foco é um ponto quente visto pelo satélite de referência, que passa no começo da tarde. "
                     "Serve para comparar anos e municípios.",
        "limite": "Um foco não é um incêndio: um fogo grande pode ter vários, e um pequeno pode não aparecer. "
                  "O total não diz a causa, a área queimada nem o responsável.",
        "vazio": "Nenhum foco deste município nos arquivos do satélite de referência.",
        "situacao": "lida", "motivo": "", "intermediario": "",
        "base": f"Janeiro de {ano} a {periodo.split(' a ')[-1]}" if ate_mes else f"Ano de {ano}",
        "lido_em": comum.agora(), "validade_dias": 45, "municipios": municipios,
    }


def main() -> None:
    hoje = datetime.now(timezone(timedelta(hours=-3))).date()
    completo = date(hoje.year, hoje.month, 1) - timedelta(days=1)   # último dia do mês anterior
    ano = completo.year - 1
    no_ano = contar(_linhas_zip(baixar(_do_ano(ano))), str(ano))
    atual = Counter()
    for mes in range(1, completo.month + 1):
        # Um mês por vez: o de setembro passa de 200 MB.
        texto = io.TextIOWrapper(io.BytesIO(baixar(_do_mes(completo.year, mes))), "utf-8", newline="")
        atual += contar(texto, f"{completo.year}-{mes:02d}")
    print(comum.gravar(montar(ano, no_ano, completo.month, atual)))


if __name__ == "__main__":
    main()
