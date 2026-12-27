"""Avisos de desmatamento do DETER por município, somados aqui. Sem mapa e sem lista de avisos.

Serviço aberto do INPE (TerraBrasilis, WFS). O Tocantins está em dois biomas, e cada um tem a
sua camada. O pedido traz só classe, data, área e município: a geometria não é pedida, e o
resumo por município é tudo o que fica.

Rodar: ``python -m scripts.fontes.deter``
"""

from __future__ import annotations

import csv
import io
import time
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

import httpx

from scripts.fontes import comum

SERVICO = "https://terrabrasilis.dpi.inpe.br/geoserver"
CAMADAS = (("deter-cerrado-nb", "deter_cerrado"), ("deter-amz", "deter_amz"))
CAMPOS = "classname,view_date,areamunkm,municipality"
CORTE = {"DESMATAMENTO_CR", "DESMATAMENTO_VEG", "MINERACAO"}
# Não é corte raso. Classe fora das duas listas é erro, para nenhuma sumir calada.
FORA = {"DEGRADACAO", "CICATRIZ_DE_QUEIMADA", "CS_DESORDENADO", "CS_GEOMETRICO", "CORTE_SELETIVO"}
LIMITE = 20_000
MOTIVO = "O serviço do INPE (TerraBrasilis) não respondeu às consultas em 27/12/2026."

COMUM = {
    "id": "deter", "nome": "INPE DETER", "titulo": "Avisos de desmatamento (DETER)",
    "pagina": "https://terrabrasilis.dpi.inpe.br/",
    "licenca": "CC BY-SA 4.0; crédito INPE, TerraBrasilis. Totais por município calculados aqui.",
    "definicao": "Aviso é um sinal rápido de corte da vegetação visto por satélite, para orientar a fiscalização.",
    "limite": "Não é a medida oficial do desmatamento, que é a do PRODES. O aviso não diz se o corte tinha "
              "licença, não aponta culpado e não responde sobre um imóvel.",
    "vazio": "Sem aviso deste município no período, nas bases do Cerrado e da Amazônia.",
    "intermediario": "",
}


def pedido(camada: str, nome: str, de: date, ate: date) -> tuple[str, dict]:
    return f"{SERVICO}/{camada}/{nome}/ows", {
        "service": "WFS", "version": "2.0.0", "request": "GetFeature", "typeName": f"{camada}:{nome}",
        "propertyName": CAMPOS, "outputFormat": "csv", "count": LIMITE,
        "CQL_FILTER": f"uf='TO' AND view_date>='{de}' AND view_date<'{ate}'"}


def ler_csv(texto: str, de: date, ate: date) -> list[tuple[str, float]]:
    """(município, km²) de cada aviso de corte. Página de erro com código 200 também é erro."""
    linhas = list(csv.DictReader(io.StringIO(texto)))
    if not texto.lstrip("\ufeff").startswith("FID,") or not set(CAMPOS.split(",")) <= set(texto.splitlines()[0].split(",")):
        raise ValueError("a resposta não é a tabela esperada")
    if len(linhas) >= LIMITE:
        raise ValueError("resposta cortada")
    saida = []
    for r in linhas:
        if not str(de) <= r["view_date"][:10] < str(ate):
            raise ValueError(f"data fora do pedido: {r['view_date']}")
        if r["classname"] not in CORTE | FORA:
            raise ValueError(f"classe desconhecida: {r['classname']}")
        if r["classname"] in CORTE:
            saida.append((r["municipality"], float(r["areamunkm"])))
    return saida


def meses(fim: date) -> list[tuple[date, date]]:
    """Os 12 meses completos antes do mês de ``fim``, um pedido por mês."""
    marcos = [date(a, m + 1, 1) for a, m in (divmod(fim.year * 12 + fim.month - 1 - n, 12) for n in range(13))]
    return sorted(zip(marcos[1:], marcos))


def sem_leitura(motivo: str = MOTIVO) -> dict:
    return {**COMUM, "situacao": "sem_leitura", "motivo": motivo, "municipios": {}}


def montar(avisos: list[tuple[str, float]], de: date, ate: date) -> dict:
    if not avisos:
        raise ValueError("nenhum aviso no estado em 12 meses: conferir o serviço")
    tabela, total, area = comum.municipios(), defaultdict(int), defaultdict(float)
    for nome, km2 in avisos:
        ibge = comum.codigo(nome, tabela)
        total[ibge] += 1
        area[ibge] += km2
    ultimo = ate - timedelta(days=1)
    return {**COMUM, "situacao": "lida", "motivo": "",
            "base": f"Imagens de {de:%d/%m/%Y} a {ultimo:%d/%m/%Y}", "lido_em": comum.agora(), "validade_dias": 45,
            "municipios": {i: [comum.linha("Avisos em 12 meses", total[i], "n"),
                               comum.linha("Área somada dos avisos", round(area[i] * 100, 1), "ha")]
                           for i in sorted(total)}}


def baixar(url: str, params: dict, tentativas: int = 6) -> str:
    for n in range(tentativas):
        try:
            r = httpx.get(url, params=params, timeout=120)
            r.raise_for_status()
            return r.text
        except httpx.HTTPError:
            if n == tentativas - 1:
                raise
            time.sleep(10 * (n + 1))
    raise AssertionError


def main() -> None:
    periodo = meses(datetime.now(timezone(timedelta(hours=-3))).date())
    try:
        avisos = []
        for camada, nome in CAMADAS:
            for de, ate in periodo:
                avisos += ler_csv(baixar(*pedido(camada, nome, de, ate)), de, ate)
                time.sleep(1)
        d = montar(avisos, periodo[0][0], periodo[-1][1])
    except httpx.HTTPError as exc:
        if (comum.fontes_oficiais.PASTA / "deter.json").exists():
            raise SystemExit(f"O INPE não respondeu ({type(exc).__name__}). O arquivo anterior fica.") from exc
        d = sem_leitura()
    print(comum.gravar(d))


if __name__ == "__main__":
    main()
