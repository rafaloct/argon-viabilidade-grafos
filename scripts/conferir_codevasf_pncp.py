#!/usr/bin/env python3
"""Confere, na fonte oficial, o que o PNCP publica da CODEVASF para o Tocantins.

Uso manual: python scripts/conferir_codevasf_pncp.py 20260701 20260930
Só leitura e só API pública. Não grava nada e não mostra fornecedor. Não roda no CI nem no
sistema: serve para refazer a conferência descrita em docs/CODEVASF_PNCP_GIS.md.
"""

from __future__ import annotations

import sys
import time
from collections import Counter
from typing import Any, Iterator

import httpx

CNPJ = "00399857000126"
BASE = "https://pncp.gov.br/api"
PAGINA = 50          # página maior estourou o tempo de resposta em 27/12/2026
MAX_PAGINAS = 40
PAUSA_S = 1.0
# Única lista do que sai do contrato. Fornecedor, CPF e CNPJ de terceiro ficam de fora.
CAMPOS = ("numeroControlePNCP", "objetoContrato", "dataAssinatura", "valorGlobal")


class RespostaInesperada(RuntimeError):
    pass


def _json(cliente: httpx.Client, caminho: str, **params: Any) -> Any:
    r = cliente.get(f"{BASE}{caminho}", params=params)
    if r.status_code == 204:
        return None
    r.raise_for_status()
    return r.json()


def orgao(cliente: httpx.Client) -> dict[str, Any]:
    o = _json(cliente, f"/pncp/v1/orgaos/{CNPJ}")
    if o.get("cnpj") != CNPJ or o.get("esferaId") != "F":
        raise RespostaInesperada("o CNPJ não corresponde a um órgão federal no PNCP")
    return {"nome": o["razaoSocial"], "ativo": o.get("statusAtivo")}


def unidades(cliente: httpx.Client, uf: str = "TO") -> list[dict[str, str]]:
    return [{"codigo": u["codigoUnidade"], "nome": u["nomeUnidade"], "municipio": u["municipio"]["nome"]}
            for u in _json(cliente, f"/pncp/v1/orgaos/{CNPJ}/unidades") if u["municipio"]["uf"]["siglaUF"] == uf]


def contratos(cliente: httpx.Client, inicio: str, fim: str, **filtros: Any) -> Iterator[dict[str, Any]]:
    """Percorre todas as páginas. Se a conta não fechar com o total declarado, para com erro."""
    lidos = 0
    for pagina in range(1, MAX_PAGINAS + 1):
        corpo = _json(cliente, "/consulta/v1/contratos", dataInicial=inicio, dataFinal=fim, cnpjOrgao=CNPJ,
                      pagina=pagina, tamanhoPagina=PAGINA, **filtros)
        if corpo is None:
            return
        for c in corpo["data"]:
            lidos += 1
            yield {k: c.get(k) for k in CAMPOS} | {"uf_da_unidade": (c.get("unidadeOrgao") or {}).get("ufSigla")}
        if pagina >= corpo["totalPaginas"]:
            if lidos != corpo["totalRegistros"]:
                raise RespostaInesperada(f"lidos {lidos}, declarados {corpo['totalRegistros']}")
            return
        time.sleep(PAUSA_S)
    raise RespostaInesperada(f"mais de {MAX_PAGINAS} páginas: use um período menor")


def main(inicio: str, fim: str) -> int:
    with httpx.Client(timeout=60) as cliente:
        print("Órgão:", orgao(cliente))
        no_estado = unidades(cliente)
        print("Unidades no Tocantins:", no_estado)
        lista = list(contratos(cliente, inicio, fim))
        print(f"Contratos {inicio} a {fim}: {len(lista)}; unidade por UF:", dict(Counter(c["uf_da_unidade"] for c in lista)))
        citam = [c for c in lista if "tocantins" in (c["objetoContrato"] or "").lower()]
        print("Objeto cita Tocantins:", len(citam))
        for u in no_estado:
            n = sum(1 for _ in contratos(cliente, inicio, fim, codigoUnidadeAdministrativa=u["codigo"]))
            print(f"Contratos da unidade {u['codigo']}:", n)
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:3]) if len(sys.argv) == 3 else __doc__)
