"""Lê uma fonte de novo, ao vivo, e mostra o que mudou em relação ao arquivo gravado.

``python -m scripts.fontes.atualizar ibama``

Fonte fora do ar vira aviso, e o arquivo anterior fica. Dado fora do contrato é erro.
Não grava no repositório: quem quiser a leitura nova leva o arquivo por PR.
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
from importlib import import_module

import httpx

from scripts.fontes import comum


def _resumo(d: dict | None) -> str:
    if d is None:
        return "sem arquivo gravado"
    if d["situacao"] != "lida":
        return f"sem leitura: {d['motivo']}"
    return f"{len(d['municipios'])} municípios; {d['base']}; lida em {d['lido_em']}"


def _totais(d: dict | None) -> dict[str, float]:
    soma: dict[str, float] = {}
    for linhas in ((d or {}).get("municipios") or {}).values():
        for x in linhas:
            if x["unidade"] != "texto":
                # "Área informada em 12 deles" muda de nome a cada município: o número sai.
                rotulo = re.sub(r"\b\d{1,3}\b", "N", x["rotulo"])
                soma[rotulo] = soma.get(rotulo, 0) + x["valor"]
    return soma


def comparar(antes: dict | None, depois: dict) -> list[str]:
    a, b = (antes or {}).get("municipios") or {}, depois.get("municipios") or {}
    mudaram = [i for i in a.keys() & b.keys() if a[i] != b[i]]
    saida = [f"- Gravado: {_resumo(antes)}", f"- Lido agora: {_resumo(depois)}",
             f"- Municípios que entraram: {len(b.keys() - a.keys())}; que saíram: {len(a.keys() - b.keys())}; "
             f"com valor diferente: {len(mudaram)}"]
    velho, novo = _totais(antes), _totais(depois)
    if velho or novo:
        saida += ["", "| Total no estado | Gravado | Lido agora |", "|---|---:|---:|"]
        saida += [f"| {r} | {velho.get(r, 0):.10g} | {novo.get(r, 0):.10g} |" for r in sorted(velho.keys() | novo.keys())]
    return saida


def _publicar(linhas: list[str]) -> None:
    texto = "\n".join(linhas) + "\n"
    print(texto)
    if resumo := os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(resumo, "a", encoding="utf-8") as f:
            f.write(texto)


def atualizar(ident: str) -> bool:
    """True quando a fonte respondeu. Contrato quebrado sobe como exceção."""
    if not re.fullmatch(r"[a-z]+", ident) or ident in {"comum", "atualizar"}:
        raise ValueError(f"fonte desconhecida: {ident!r}")
    arquivo = comum.fontes_oficiais.PASTA / f"{ident}.json"
    antes = json.loads(arquivo.read_text(encoding="utf-8")) if arquivo.exists() else None
    leitor = import_module(f"scripts.fontes.{ident}")
    inicio = time.monotonic()
    argv, sys.argv = sys.argv, [ident]
    try:
        leitor.main()
    except (httpx.HTTPError, SystemExit) as exc:
        motivo = str(exc) if isinstance(exc, SystemExit) else type(exc).__name__
        _publicar([f"### {ident}: a fonte não respondeu", f"- {motivo}", f"- O arquivo anterior fica: {_resumo(antes)}"])
        print(f"::warning title={ident}::a fonte não respondeu; o arquivo anterior fica")
        return False
    finally:
        sys.argv = argv
    depois = json.loads(arquivo.read_text(encoding="utf-8"))
    _publicar([f"### {ident}: lida em {time.monotonic() - inicio:.0f} s", *comparar(antes, depois)])
    return True


if __name__ == "__main__":
    atualizar(sys.argv[1])
