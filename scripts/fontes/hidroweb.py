"""Estações de chuva e de rio por município, do cadastro da ANA (HidroWeb Service).

O serviço pede login. O leitor usa ``ANA_HIDROWEB_IDENTIFICADOR`` e ``ANA_HIDROWEB_SENHA`` do
ambiente e nunca as mostra; sem elas, avisa e não troca o arquivo. O servidor não usa a
credencial: lê só o arquivo gravado aqui.

Rodar: ``python -m scripts.fontes.hidroweb``
"""

from __future__ import annotations

import os
import time
from collections import Counter

import httpx

from scripts.fontes import comum

BASE = "https://www.ana.gov.br/hidrowebservice"
LINHAS = (
    ("Estações em operação", lambda e: True),
    ("Medem chuva", lambda e: e["Tipo_Estacao"] == "Pluviometrica"),
    ("Medem rio", lambda e: e["Tipo_Estacao"] == "Fluviometrica"),
    ("Enviam dado à distância", lambda e: e["Tipo_Estacao_Telemetrica"] == "1"),
)


def montar(estacoes: list[dict]) -> dict:
    if not estacoes:
        raise ValueError("resposta vazia")
    codigos = [e["codigoestacao"] for e in estacoes]
    if len(set(codigos)) != len(codigos):
        raise ValueError("estação repetida")
    tabela = comum.municipios()
    contas: dict[str, Counter] = {}
    for e in estacoes:
        if e["UF_Estacao"] != "TO" or e["Tipo_Estacao"] not in {"Pluviometrica", "Fluviometrica"} \
                or e["Operando"] not in {"0", "1"}:
            raise ValueError(f"estação fora do esperado: {e['codigoestacao']}")
        ibge = comum.codigo(e["Municipio_Nome"], tabela)
        if e["Operando"] == "1":
            contas.setdefault(ibge, Counter()).update(r for r, vale in LINHAS if vale(e))
    lido = comum.agora()
    return {
        "id": "hidroweb", "nome": "ANA", "titulo": "Estações de chuva e de rio",
        "pagina": "https://www.snirh.gov.br/hidroweb/",
        "licenca": "não informada pelo serviço; crédito ANA",
        "definicao": "Estações que o cadastro da ANA dá como em operação no município. "
                     "Medem a chuva ou o nível e a vazão do rio.",
        "limite": "É o cadastro, não a medição: estação em operação pode estar sem enviar dado. "
                  "Não diz se há água disponível nem substitui a outorga.",
        "vazio": "Sem estação em operação neste município no cadastro da ANA.",
        "intermediario": "", "situacao": "lida", "motivo": "",
        "base": f"Cadastro lido em {'/'.join(reversed(lido[:10].split('-')))}",
        "lido_em": lido, "validade_dias": 180,
        "municipios": {i: [comum.linha(r, c[r], "n") for r, _ in LINHAS] for i, c in contas.items()},
    }


def _pedir(caminho: str, cabecalhos: dict, params: dict | None = None) -> dict:
    for n in range(3):
        try:
            r = httpx.get(f"{BASE}/EstacoesTelemetricas/{caminho}", headers=cabecalhos, params=params, timeout=60)
            r.raise_for_status()
            return r.json()
        except httpx.HTTPError:
            if n == 2:
                raise
            time.sleep(2 * (n + 1))
    raise AssertionError


def main() -> None:
    ident, senha = (os.environ.get(f"ANA_HIDROWEB_{n}", "").strip() for n in ("IDENTIFICADOR", "SENHA"))
    if not ident or not senha:
        raise SystemExit("Sem a credencial da HidroWeb neste ambiente. O arquivo anterior fica.")
    token = (_pedir("OAUth/v1", {"Identificador": ident, "Senha": senha}).get("items") or {}).get("tokenautenticacao")
    if not token:
        raise SystemExit("A HidroWeb recusou a credencial. O arquivo anterior fica.")
    d = _pedir("HidroInventarioEstacoes/v1", {"Authorization": f"Bearer {token}"}, {"Unidade Federativa": "TO"})
    print(comum.gravar(montar(d.get("items") or [])))


if __name__ == "__main__":
    main()
