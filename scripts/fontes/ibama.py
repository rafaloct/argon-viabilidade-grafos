"""Embargos do IBAMA por município: só o total e a área, somados pelo próprio serviço.

Serviço aberto do IBAMA (PAMGIA), camada ``adm_embargos_ibama_a``, conferido em 27/12/2026.
A camada tem nome, CPF e processo do embargado. Esses campos não são pedidos: a conta por
município é feita no servidor do IBAMA e só os totais chegam aqui.

Rodar: ``python -m scripts.fontes.ibama``
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from scripts.fontes import comum

URL = ("https://pamgia.ibama.gov.br/server/rest/services/01_Publicacoes_Bases/"
       "adm_embargos_ibama_a/MapServer/0/query")


def _somas(*campos: tuple[str, str, str]) -> str:
    return json.dumps([{"statisticType": t, "onStatisticField": c, "outStatisticFieldName": n}
                       for t, c, n in campos])


PEDIDO_MUNICIPIOS = {
    "where": "uf='TO'", "groupByFieldsForStatistics": "cod_municipio",
    "outStatistics": _somas(("count", "objectid", "total"), ("count", "qtd_area_embargada", "com_area"),
                            ("sum", "qtd_area_embargada", "area")),
    "f": "json",
}
PEDIDO_DATA = {"where": "1=1", "outStatistics": _somas(("max", "dat_ult_alteracao", "alterado")), "f": "json"}


def _atributos(resposta: dict) -> list[dict]:
    if resposta.get("exceededTransferLimit"):
        raise ValueError("resposta cortada")
    linhas = [f["attributes"] for f in resposta.get("features") or []]
    if not linhas:
        raise ValueError("resposta vazia")
    return linhas


def montar(por_municipio: dict, data: dict) -> dict:
    validos = set(comum.municipios().values())
    municipios = {}
    for a in _atributos(por_municipio):
        ibge = str(a["cod_municipio"])
        if ibge not in validos:
            raise ValueError(f"município desconhecido: {ibge}")
        linhas = [comum.linha("Embargos no cadastro", a["total"], "n")]
        if a["com_area"] and a["area"] is not None:
            linhas.append(comum.linha(f"Área informada em {a['com_area']} deles", round(a["area"], 1), "ha"))
        municipios[ibge] = linhas
    alterado = _atributos(data)[0]["alterado"]
    dia = datetime.fromtimestamp(alterado / 1000, timezone(timedelta(hours=-3)))
    return {
        "id": "ibama", "nome": "IBAMA", "titulo": "Embargos do IBAMA",
        "pagina": URL.removesuffix("/0/query"),
        "licenca": "não informada no serviço; crédito IBAMA/CENIMA",
        "definicao": "Embargo é a ordem do IBAMA para parar uma atividade em uma área. "
                     "Aqui está só o total do município.",
        "limite": "O cadastro não diz se cada embargo ainda vale. O total não aponta culpado e não "
                  "responde sobre um imóvel. Para isso, consulte o IBAMA.",
        "vazio": "Sem embargo deste município na base do IBAMA. Pode haver do estado ou da prefeitura.",
        "situacao": "lida", "motivo": "", "intermediario": "",
        "base": f"Base alterada até {dia:%d/%m/%Y}", "lido_em": comum.agora(), "validade_dias": 30,
        "municipios": municipios,
    }


def main() -> None:
    print(comum.gravar(montar(comum.pedir(URL, PEDIDO_MUNICIPIOS), comum.pedir(URL, PEDIDO_DATA))))


if __name__ == "__main__":
    main()
