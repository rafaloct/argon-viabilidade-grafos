#!/usr/bin/env python3
"""Extrai da planilha oficial da CAPAG as linhas dos 139 municípios do Tocantins.

O Tesouro publica a planilha do país inteiro (cerca de 24 MB) a cada quadrimestre.
Baixar isso em produção não compensa: este script roda na mão a cada publicação e
grava ``src/tesouro_data/capag_to.json``, que o servidor lê sem rede.

Uso:
    python3 scripts/extract_capag.py                 # baixa a posição mais nova
    python3 scripts/extract_capag.py --arquivo x.xlsx --url URL --posicao 2026-09-01

Fonte e licença: Tesouro Nacional, conjunto ``capag-municipios`` do Tesouro
Transparente, ODbL. O recorte gravado continua sob ODbL.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import tempfile
import urllib.request
from pathlib import Path

import openpyxl

CONJUNTO = "https://www.tesourotransparente.gov.br/ckan/api/3/action/package_show?id=capag-municipios"
PAGINA = "https://www.tesourotransparente.gov.br/ckan/dataset/capag-municipios"
SAIDA = Path(__file__).resolve().parents[1] / "src" / "tesouro_data" / "capag_to.json"
COLUNAS = (
    "Código Município Completo", "Nome_Município", "UF", "CAPAG", "Indicador 1", "Nota 1",
    "Indicador 2", "Nota 2", "Indicador 3", "Nota 3", "ICF", "Observação",
    "Origem da Nota Final",
)
_DATA = re.compile(r"(\d{2})/(\d{2})/(\d{4})")


def recurso_mais_novo(pacote: dict) -> tuple[str, str]:
    """(url, posição ISO) da planilha com a data mais recente no nome."""
    achados = []
    for r in pacote["result"]["resources"]:
        m = _DATA.search(r.get("name") or "")
        if m and str(r.get("url", "")).endswith(".xlsx"):
            achados.append((f"{m[3]}-{m[2]}-{m[1]}", r["url"]))
    if not achados:
        raise SystemExit("Nenhuma planilha com data no nome; informe --arquivo, --url e --posicao.")
    posicao, url = max(achados)
    return url, posicao


def _numero(v: object) -> float | None:
    """Indicador numérico; "n.d." ou vazio fica nulo, nunca zero."""
    return round(float(v), 6) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def extrair(caminho: Path) -> tuple[str, dict[str, dict]]:
    """(ano-base, {código IBGE: linha}) da aba "Prévia da CAPAG"."""
    aba = openpyxl.load_workbook(caminho, read_only=True, data_only=True)["Prévia da CAPAG"]
    onde: dict[str, int] = {}
    anos, saida = set(), {}
    for linha in aba.iter_rows(values_only=True):
        if not onde:
            if linha and linha[0] == COLUNAS[0]:
                # A aba repete colunas à direita; vale a primeira.
                onde = {c: linha.index(c) for c in COLUNAS}
            continue
        r = {c: linha[i] for c, i in onde.items()}
        if r["UF"] != "TO":
            continue
        anos.add(str(r["Origem da Nota Final"] or ""))
        saida[str(r["Código Município Completo"])] = {
            "municipio": r["Nome_Município"],
            "nota": str(r["CAPAG"]).strip(),
            "endividamento": {"valor": _numero(r["Indicador 1"]), "nota": r["Nota 1"]},
            "poupanca_corrente": {"valor": _numero(r["Indicador 2"]), "nota": r["Nota 2"]},
            "liquidez_relativa": {"valor": _numero(r["Indicador 3"]), "nota": r["Nota 3"]},
            "icf": r["ICF"],
            "observacao": re.sub(r"\s+", " ", r["Observação"] or "").strip() or None,
        }
    if len(saida) != 139 or len(anos) != 1:
        raise SystemExit(f"Esperava 139 municípios e um ano-base; vieram {len(saida)} e {sorted(anos)}.")
    return anos.pop()[-4:], dict(sorted(saida.items()))


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--arquivo", type=Path)
    p.add_argument("--url")
    p.add_argument("--posicao", help="data da posição, AAAA-MM-DD")
    a = p.parse_args()
    if a.arquivo and not (a.url and a.posicao):
        p.error("--arquivo exige --url e --posicao")
    with tempfile.TemporaryDirectory() as pasta:
        url, posicao, arquivo = a.url, a.posicao, a.arquivo
        if arquivo is None:
            with urllib.request.urlopen(CONJUNTO, timeout=60) as r:  # noqa: S310
                url, posicao = recurso_mais_novo(json.load(r))
            arquivo = Path(pasta) / "capag.xlsx"
            with urllib.request.urlopen(url, timeout=300) as r:  # noqa: S310
                arquivo.write_bytes(r.read())
        ano, municipios = extrair(arquivo)
        meta = {
            "fonte": "Tesouro Nacional, CAPAG dos municípios",
            "pagina": PAGINA,
            "arquivo": url,
            "sha256": hashlib.sha256(arquivo.read_bytes()).hexdigest(),
            "licenca": "ODbL",
            "posicao": posicao,
            "ano_base": ano,
        }
    SAIDA.parent.mkdir(exist_ok=True)
    SAIDA.write_text(
        json.dumps({**meta, "municipios": municipios}, ensure_ascii=False, indent=1) + "\n",
        encoding="utf-8",
    )
    print(f"{SAIDA}: posição {posicao}, ano-base {ano}, {len(municipios)} municípios")


if __name__ == "__main__":
    main()
