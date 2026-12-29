"""Terras indígenas por município, pela planilha que a própria FUNAI publica.

A planilha (ODS) está entre os downloads da página oficial, fora do ``geoserver.funai.gov.br``, que recusou
a leitura em 27/12/2026. Em 29/12/2026 ela abria e tinha sido gerada no mesmo dia. Até ali a fonte era uma
cópia do IBAMA com registros até 04/2022, sem a terra Crim Patehi. Entram só nome oficial, fase, município e
data. A planilha também traz a etnia: a coluna é descartada na leitura. Aldeias e terras em estudo ficam em
outras planilhas, que não são lidas.

Rodar: ``python -m scripts.fontes.funai``
"""

from __future__ import annotations

import io
import re
import time
import zipfile
from collections import defaultdict
from datetime import datetime
from xml.etree import ElementTree

import httpx

from scripts.fontes import comum

URL = "https://mapas2.funai.gov.br/portal_mapas/ods/tis_poligonais.ods"
CAMPOS = ("terrai_codigo", "terrai_nome", "municipio_nome", "uf_sigla", "fase_ti", "data_atualizacao")
# Sigla da planilha -> como a FUNAI escreve por extenso. RI ainda não foi concluída.
FASES = {"encaminhada ri": "encaminhada como reserva indígena"}
_T = "{urn:oasis:names:tc:opendocument:xmlns:table:1.0}"
_P = "{urn:oasis:names:tc:opendocument:xmlns:text:1.0}p"


def ler_ods(corpo: bytes) -> list[dict]:
    """As linhas da planilha, só com os CAMPOS. Página de erro com código 200 também é erro."""
    try:
        with zipfile.ZipFile(io.BytesIO(corpo)) as z:
            raiz = ElementTree.fromstring(z.read("content.xml"))
    except (zipfile.BadZipFile, KeyError, ElementTree.ParseError) as exc:
        raise ValueError("a resposta não é a planilha esperada") from exc
    tabela = []
    for linha in raiz.iter(f"{_T}table-row"):
        celulas: list[str] = []
        for c in linha.findall(f"{_T}table-cell"):
            texto = " ".join("".join(p.itertext()) for p in c.findall(_P)).strip()
            celulas += [texto] * min(int(c.get(f"{_T}number-columns-repeated", 1)), 50)
        tabela.append(celulas)
    if not tabela or not set(CAMPOS) <= set(tabela[0]):
        raise ValueError("a planilha mudou de colunas")
    onde = {c: tabela[0].index(c) for c in CAMPOS}
    return [{c: (r[i] if i < len(r) else "") for c, i in onde.items()} for r in tabela[1:] if any(r)]


def _nomes(texto: str) -> list[str]:
    # A planilha separa por vírgula em umas linhas e por " e " em outras. Nenhum município do estado tem " e " no nome.
    return [n.strip() for n in re.split(r",|\s+e\s+", texto) if n.strip()]


def montar(linhas: list[dict]) -> dict:
    terras = {t["terrai_codigo"]: t for t in linhas if "TO" in [u.strip() for u in t["uf_sigla"].split(",")]}
    if not terras:
        raise ValueError("nenhuma terra do Tocantins na planilha")
    tabela = comum.municipios()
    grupos: dict[str, list[str]] = defaultdict(list)
    for t in sorted(terras.values(), key=lambda t: comum.norm(t["terrai_nome"])):
        nomes, so_to = _nomes(t["municipio_nome"]), t["uf_sigla"].strip() == "TO"
        fase = t["fase_ti"].strip().lower()
        if not nomes or not fase:
            raise ValueError(f"terra sem município ou fase: {t['terrai_nome']}")
        achados = 0
        for n in nomes:
            try:
                ibge = comum.codigo(n, tabela)
            except ValueError:
                if so_to:
                    raise
                continue  # município do estado vizinho
            achados += 1
            grupos[ibge].append(f"{t['terrai_nome'].strip()} ({FASES.get(fase, fase)})")
        if not achados:
            raise ValueError(f"nenhum município do Tocantins em {t['terrai_nome']}")
    datas = [datetime.strptime(t["data_atualizacao"].strip(), "%d/%m/%Y") for t in terras.values()
             if t["data_atualizacao"].strip()]
    if not datas:
        raise ValueError("planilha sem nenhuma data de atualização")
    return {
        "id": "funai", "nome": "FUNAI", "titulo": "Terras indígenas",
        "pagina": "https://www.gov.br/funai/pt-br/atuacao/terras-indigenas/geoprocessamento-e-mapas",
        "licenca": "reprodução permitida pela FUNAI, com citação da fonte",
        "definicao": "Nome oficial e fase do processo de cada terra indígena que a base liga ao município.",
        "limite": "Terra em estudo não entra. Não mostra o limite e não diz se um imóvel está dentro ou encosta em "
                  "terra indígena. Quem responde é a FUNAI.",
        "vazio": "Sem terra indígena ligada a este município na planilha da FUNAI. Pode haver terra em estudo.",
        "situacao": "lida", "motivo": "", "intermediario": "",
        "base": f"Registros atualizados de {min(datas):%m/%Y} a {max(datas):%m/%Y}",
        "lido_em": comum.agora(), "validade_dias": 90,
        "municipios": {i: [comum.linha("Terras indígenas", "; ".join(n), "texto")] for i, n in grupos.items()},
    }


def baixar(tentativas: int = 3) -> bytes:
    for n in range(tentativas):
        try:
            r = httpx.get(URL, timeout=60, follow_redirects=True)
            r.raise_for_status()
            return r.content
        except httpx.HTTPError:
            if n == tentativas - 1:
                raise
            time.sleep(2 * (n + 1))
    raise AssertionError


def main() -> None:
    print(comum.gravar(montar(ler_ods(baixar()))))


if __name__ == "__main__":
    main()
