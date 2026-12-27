"""Terras indígenas por município, pela cópia da FUNAI que o IBAMA publica.

Em 27/12/2026 o serviço da FUNAI (geoserver.funai.gov.br) recusou a leitura automática com 403,
inclusive no link de download da página dela. A recusa não foi contornada. A cópia está no
serviço aberto do IBAMA, camada ``lim_terra_indigena_a``. Entram só nome oficial, fase e
município. Aldeia, povo e população não são pedidos.

Rodar: ``python -m scripts.fontes.funai``
"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime

from scripts.fontes import comum

URL = ("https://pamgia.ibama.gov.br/server/rest/services/01_Publicacoes_Bases/"
       "lim_terra_indigena_a/MapServer/12/query")
PEDIDO = {"where": "uf_sigla like '%TO%'", "outFields": "terrai_cod,terrai_nom,municipio_,uf_sigla,fase_ti,data_atual",
          "returnGeometry": "false", "f": "json"}


def montar(resposta: dict) -> dict:
    if resposta.get("exceededTransferLimit"):
        raise ValueError("resposta cortada")
    terras = {f["attributes"]["terrai_cod"]: f["attributes"] for f in resposta.get("features") or []}
    if not terras:
        raise ValueError("resposta vazia")
    tabela = comum.municipios()
    grupos: dict[str, list[str]] = defaultdict(list)
    for t in sorted(terras.values(), key=lambda t: comum.norm(t["terrai_nom"])):
        nomes = [n.strip() for n in str(t["municipio_"] or "").split(",") if n.strip()]
        so_to = t["uf_sigla"].strip() == "TO"
        if not nomes or not str(t["fase_ti"] or "").strip():
            raise ValueError(f"terra sem município ou fase: {t['terrai_nom']}")
        achados = 0
        for n in nomes:
            try:
                ibge = comum.codigo(n, tabela)
            except ValueError:
                if so_to:
                    raise
                continue  # município do estado vizinho
            achados += 1
            grupos[ibge].append(f"{t['terrai_nom'].strip()} ({t['fase_ti'].strip().lower()})")
        if not achados:
            raise ValueError(f"nenhum município do Tocantins em {t['terrai_nom']}")
    datas = [datetime.strptime(t["data_atual"].strip(), "%d/%m/%Y") for t in terras.values()
             if str(t["data_atual"] or "").strip()]
    return {
        "id": "funai", "nome": "FUNAI", "titulo": "Terras indígenas",
        "pagina": "https://www.gov.br/funai/pt-br/atuacao/terras-indigenas/geoprocessamento-e-mapas",
        "licenca": "reprodução permitida pela FUNAI, com citação da fonte",
        "definicao": "Nome oficial e fase do processo de cada terra indígena que a base liga ao município.",
        "limite": "Não mostra o limite e não diz se um imóvel está dentro ou encosta em terra indígena. "
                  "Quem responde é a FUNAI.",
        "vazio": "Sem terra indígena ligada a este município nesta base, que é antiga.",
        "situacao": "lida", "motivo": "", "intermediario": "cópia publicada pelo IBAMA",
        "base": f"Registros de {min(datas):%m/%Y} a {max(datas):%m/%Y}", "base_antiga": True,
        "lido_em": comum.agora(), "validade_dias": 90,
        "municipios": {i: [comum.linha("Terras indígenas", "; ".join(n), "texto")] for i, n in grupos.items()},
    }


def main() -> None:
    print(comum.gravar(montar(comum.pedir(URL, PEDIDO))))


if __name__ == "__main__":
    main()
