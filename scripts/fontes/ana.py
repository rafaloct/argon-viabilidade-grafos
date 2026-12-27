"""Área irrigada por município, do Atlas Irrigação 2021 da ANA.

Serviço aberto da ANA, camada ``AtlasIrrigacao2021_DAShape``. Em 27/12/2026 ela descreveu os campos,
mas não respondeu a nenhuma consulta de dado, nem pelo download do portal. Por isso o arquivo
gravado diz "sem leitura". Quando voltar a responder, este script troca o arquivo pelos números.

Rodar: ``python -m scripts.fontes.ana``
"""

from __future__ import annotations

import httpx

from scripts.fontes import comum

URL = ("https://www.snirh.gov.br/arcgis/rest/services/SPR/"
       "AtlasIrrigacao2021_DAShape/FeatureServer/0/query")
PEDIDO = {"where": "ufsg='TO'", "outFields": "muncd,nmmun,totirrha,pivoha", "returnGeometry": "false", "f": "json"}
MOTIVO = "O serviço da ANA não respondeu à consulta em 27/12/2026."

COMUM = {
    "id": "ana", "nome": "ANA", "titulo": "Área irrigada",
    "pagina": "https://dadosabertos.ana.gov.br/datasets/78603a9cf4514c8c84ebf620ec5cbf84_0",
    "licenca": "sem restrição de licença, segundo a ANA; crédito ANA",
    "definicao": "Área irrigada estimada pela ANA para o Atlas Irrigação de 2021.",
    "limite": "É estimativa por município, não medida do seu imóvel. Não diz se há água disponível "
              "nem substitui a outorga.",
    "vazio": "Sem área irrigada deste município na base da ANA.",
    "intermediario": "",
}


def sem_leitura(motivo: str = MOTIVO) -> dict:
    return {**COMUM, "situacao": "sem_leitura", "motivo": motivo, "municipios": {}}


def montar(resposta: dict) -> dict:
    if resposta.get("exceededTransferLimit"):
        raise ValueError("resposta cortada")
    itens = [f["attributes"] for f in resposta.get("features") or []]
    if not itens:
        raise ValueError("resposta vazia")
    tabela = comum.municipios()
    municipios: dict[str, list[dict]] = {}
    for a in itens:
        ibge = comum.codigo(a["nmmun"], tabela)
        if str(a["muncd"]) != ibge:
            raise ValueError(f"nome e código não batem: {a['nmmun']} {a['muncd']}")
        if ibge in municipios:
            raise ValueError(f"município repetido: {a['nmmun']}")
        municipios[ibge] = [comum.linha(r, round(float(a[c]), 1), "ha")
                            for r, c in (("Área irrigada", "totirrha"), ("Por pivô central", "pivoha"))
                            if a[c] is not None]
    return {**COMUM, "situacao": "lida", "motivo": "", "base": "Atlas Irrigação 2021", "base_antiga": True,
            "lido_em": comum.agora(), "validade_dias": 365, "municipios": municipios}


def main() -> None:
    try:
        d = montar(comum.pedir(URL, PEDIDO))
    except httpx.HTTPError as exc:
        if (comum.fontes_oficiais.PASTA / "ana.json").exists():
            raise SystemExit(f"A ANA não respondeu ({type(exc).__name__}). O arquivo anterior fica.") from exc
        d = sem_leitura()
    print(comum.gravar(d))


if __name__ == "__main__":
    main()
