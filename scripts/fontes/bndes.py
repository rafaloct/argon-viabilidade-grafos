"""Desembolsos do BNDES por município, somados do arquivo mensal oficial.

Conjunto "Desembolsos Mensais" (dadosabertos.bndes.gov.br, licença ODbL), conferido em 27/12/2026.
O arquivo não traz nome nem documento de quem recebeu. A consulta pela API do portal para em
800.000 linhas: não serve para somar. Por isso lê-se o CSV inteiro (770 MB) e confere-se cada ano
com o arquivo oficial "Por UF", em milhões de reais.

Baixe os dois CSV do portal e rode:
``python -m scripts.fontes.bndes desembolsos-mensais.csv por-uf.csv``
"""

from __future__ import annotations

import csv
import sys
from collections import defaultdict
from collections.abc import Iterable
from decimal import Decimal

from scripts.fontes import comum

SEM_MUNICIPIO = "9999998"   # a fonte escreve "DIVERSOS"
CAMPOS = {"ano", "mes", "uf", "municipio_codigo", "desembolsos_reais"}
MESES = ("janeiro fevereiro março abril maio junho julho agosto setembro outubro novembro dezembro").split()
TOLERANCIA = Decimal("0.01")   # em milhões, por ano


def _numero(texto: str) -> Decimal:
    return Decimal(texto.strip().replace(",", "."))


def montar(mensais: Iterable[str], por_uf: Iterable[str]) -> dict:
    validos = set(comum.municipios().values())
    soma: dict[str, dict[int, Decimal]] = defaultdict(lambda: defaultdict(Decimal))
    leitor = csv.DictReader(mensais, delimiter=";")
    if not CAMPOS <= set(leitor.fieldnames or []):
        raise ValueError("o arquivo mensal mudou de colunas")
    ultimo = (0, 0)
    for r in leitor:
        if r["uf"] != "TOCANTINS":
            continue
        ibge, ano = r["municipio_codigo"], int(r["ano"])
        if ibge != SEM_MUNICIPIO and ibge not in validos:
            raise ValueError(f"município desconhecido: {ibge}")
        soma[ibge][ano] += _numero(r["desembolsos_reais"])
        ultimo = max(ultimo, (ano, int(r["mes"])))
    if not soma:
        raise ValueError("nenhuma linha do Tocantins")

    oficial: dict[int, Decimal] = defaultdict(Decimal)
    fim = (0, 0)
    for r in csv.DictReader(por_uf, delimiter=";"):
        oficial[int(r["ano"])] += _numero(r["tocantins"])
        fim = max(fim, (int(r["ano"]), int(r["mes"])))
    for ano, total in oficial.items():
        meu = sum((v.get(ano, Decimal(0)) for v in soma.values()), Decimal(0)) / 1_000_000
        if abs(meu - total) > TOLERANCIA:
            raise ValueError(f"{ano} não bate com o total oficial: {meu:.2f} e {total:.2f} milhões")

    ano, mes = fim
    if ultimo > fim:
        raise ValueError("o arquivo por UF está mais velho que o mensal")
    sem = soma.pop(SEM_MUNICIPIO, {})
    municipios = {}
    for ibge, anos in soma.items():
        linhas = [comum.linha(r, float(round(v, 2)), "rs") for r, v in (
            (f"Em {ano}, até {MESES[mes - 1]}", anos.get(ano)), (f"Em {ano - 1}", anos.get(ano - 1)),
            (f"De {ano - 5} a {ano - 1}", sum((anos.get(a, Decimal(0)) for a in range(ano - 5, ano)), Decimal(0))),
        ) if v]
        if linhas:
            municipios[ibge] = linhas
    fora = f"{sem.get(ano, Decimal(0)) / 1_000_000:.1f}".replace(".", ",")
    return {
        "id": "bndes", "nome": "BNDES", "titulo": "Financiamento do BNDES",
        "pagina": "https://dadosabertos.bndes.gov.br/dataset/desembolsos-mensais",
        "licenca": "Open Database License (ODbL)",
        "definicao": "Dinheiro que o BNDES liberou para projetos no município, direto ou por outro banco.",
        "limite": f"Não é crédito disponível nem diz quem recebeu. Em {ano}, R$ {fora} milhões do estado "
                  "vieram sem município e ficam fora da conta.",
        "vazio": f"Sem liberação do BNDES neste município desde {ano - 5}, na base.",
        "situacao": "lida", "motivo": "", "intermediario": "", "base": f"Até {MESES[mes - 1]} de {ano}",
        "lido_em": comum.agora(), "validade_dias": 60, "municipios": municipios,
    }


def main() -> None:
    mensais, por_uf = sys.argv[1:]
    with open(mensais, encoding="utf-8-sig", errors="replace", newline="") as a, \
         open(por_uf, encoding="utf-8-sig", errors="replace", newline="") as b:
        print(comum.gravar(montar(a, b)))


if __name__ == "__main__":
    main()
