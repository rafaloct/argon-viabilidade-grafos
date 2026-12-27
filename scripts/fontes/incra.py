"""Assentamentos do INCRA por município, pela cópia que o IBAMA publica.

Em 27/12/2026 os endereços do INCRA (acervofundiario, dadosabertos e certificacao.incra.gov.br)
não existiam no DNS. A cópia está no serviço aberto do IBAMA, camada ``assentamentos_incra``,
sem data. Ela repete assentamento: 348 linhas para 321 códigos no Tocantins. Conta-se o código.
Número de famílias não é pedido.

Rodar: ``python -m scripts.fontes.incra``
"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime

from scripts.fontes import comum

URL = ("https://pamgia.ibama.gov.br/server/rest/services/01_Publicacoes_Bases/"
       "assentamentos_incra/MapServer/1/query")
PEDIDO = {"where": "uf='TO'", "outFields": "cd_sipra,municipio,area_hecta,data_de_cr",
          "returnGeometry": "false", "f": "json"}


def montar(resposta: dict) -> dict:
    if resposta.get("exceededTransferLimit"):
        raise ValueError("resposta cortada")
    unicos: dict[str, dict] = {}
    for f in resposta.get("features") or []:
        a = f["attributes"]
        if unicos.setdefault(a["cd_sipra"], a) != a:
            raise ValueError(f"assentamento repetido com dado diferente: {a['cd_sipra']}")
    if not unicos:
        raise ValueError("resposta vazia")
    tabela = comum.municipios()
    grupos: dict[str, list[dict]] = defaultdict(list)
    for a in unicos.values():
        grupos[comum.codigo(a["municipio"], tabela)].append(a)
    municipios = {}
    for ibge, itens in grupos.items():
        areas = [float(a["area_hecta"]) for a in itens if str(a["area_hecta"] or "").strip()]
        municipios[ibge] = [comum.linha("Assentamentos na base", len(itens), "n")]
        if areas:
            rotulo = "Área somada" if len(areas) == len(itens) else f"Área informada em {len(areas)} deles"
            municipios[ibge].append(comum.linha(rotulo, round(sum(areas), 1), "ha"))
    ultimo = max(datetime.strptime(a["data_de_cr"], "%d/%m/%Y") for a in unicos.values() if a["data_de_cr"])
    return {
        "id": "incra", "nome": "INCRA", "titulo": "Assentamentos do INCRA",
        "pagina": URL.removesuffix("/1/query"),
        "licenca": "não informada no serviço; crédito INCRA",
        "definicao": "Assentamentos da reforma agrária que a base liga a este município.",
        "limite": f"A cópia não tem data, e o assentamento mais novo do estado nela é de {ultimo:%d/%m/%Y}. "
                  "Pode faltar assentamento. O limite de um imóvel só o INCRA confirma.",
        "vazio": "Sem assentamento ligado a este município nesta base, que é antiga.",
        "situacao": "lida", "motivo": "", "intermediario": "cópia publicada pelo IBAMA",
        "base": f"Sem data; último registro de {ultimo:%m/%Y}", "base_antiga": True,
        "lido_em": comum.agora(), "validade_dias": 90, "municipios": municipios,
    }


def main() -> None:
    print(comum.gravar(montar(comum.pedir(URL, PEDIDO))))


if __name__ == "__main__":
    main()
