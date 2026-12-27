"""Unidades de conservação federais por município, do ICMBio.

Serviço aberto do ICMBio na INDE (WFS), camada ``limiteucsfederais_a``, de 15/12/2026, conferido em
27/12/2026. O serviço também publica embargos e autos com nome e CPF: não são lidos.

Rodar: ``python -m scripts.fontes.icmbio``
"""

from __future__ import annotations

import re
from collections import defaultdict

from scripts.fontes import comum

URL = "https://geoservicos.inde.gov.br/geoserver/ICMBio/ows"
CAMADA_DE = "Dez/2026"
PEDIDO = {"service": "WFS", "version": "2.0.0", "request": "GetFeature", "typeNames": "ICMBio:limiteucsfederais_a",
          "propertyName": "cd_cnuc,nome_uc,uf,municipio,grupo,pl_manejo", "count": "2000",
          "outputFormat": "application/json"}
_MINUSCULAS = {"de", "da", "do", "das", "dos", "e"}


def nome(maiusculo: str) -> str:
    ps = maiusculo.strip().lower().split()
    return " ".join(p if i and p in _MINUSCULAS else p.capitalize() for i, p in enumerate(ps))


def montar(resposta: dict) -> dict:
    itens = [f["properties"] for f in resposta.get("features") or []]
    if not itens:
        raise ValueError("resposta vazia")
    if len(itens) != resposta.get("numberMatched"):
        raise ValueError("resposta cortada")
    tabela = comum.municipios()
    grupos: dict[str, list[str]] = defaultdict(list)
    for u in sorted(itens, key=lambda u: comum.norm(u["nome_uc"])):
        do_to = re.findall(r"([^,()]+?)\s*\(TO\)", u["municipio"] or "")
        if bool(do_to) != ("TOCANTINS" in (u["uf"] or "").upper().split(", ")):
            raise ValueError(f"estado e município não batem: {u['nome_uc']}")
        if do_to and u["pl_manejo"] not in {"Sim", "Não"}:
            raise ValueError(f"plano de manejo ausente: {u['nome_uc']}")
        plano = "com plano de manejo" if u["pl_manejo"] == "Sim" else "sem plano de manejo na base"
        for m in do_to:
            grupos[comum.codigo(m, tabela)].append(f"{nome(u['nome_uc'])} ({u['grupo'].lower()}, {plano})")
    return {
        "id": "icmbio", "nome": "ICMBio", "titulo": "Unidades de conservação federais",
        "pagina": "https://www.gov.br/icmbio/pt-br/acesso-a-informacao/dados-abertos",
        "licenca": "sem taxa nem restrição de acesso declarada no serviço; crédito ICMBio",
        "definicao": "Unidades federais que têm alguma parte neste município.",
        "limite": "Não inclui unidade do estado nem da prefeitura. Não diz se um imóvel está dentro: "
                  "isso pede conferência do ICMBio.",
        "vazio": "Sem unidade federal neste município na base. Pode haver estadual ou municipal.",
        "situacao": "lida", "motivo": "", "intermediario": "", "base": f"Camada de {CAMADA_DE}",
        "lido_em": comum.agora(), "validade_dias": 60,
        "municipios": {i: [comum.linha("Unidades", "; ".join(n), "texto")] for i, n in grupos.items()},
    }


def main() -> None:
    # A data da camada só existe no título dela. Se mudar, alguém confere antes de gravar.
    capacidades = comum.httpx.get(URL, params={"service": "WFS", "version": "2.0.0", "request": "GetCapabilities"},
                                  timeout=60).text
    if f"Limites das Unidades de Conservação Federais - ICMBio ({CAMADA_DE})" not in capacidades:
        raise SystemExit("A camada mudou de data. Confira o título e atualize CAMADA_DE.")
    print(comum.gravar(montar(comum.pedir(URL, PEDIDO))))


if __name__ == "__main__":
    main()
