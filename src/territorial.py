"""Vetores estrategicos Tocantins 2045 e linha de base 1993-2010.

Fonte primaria: tabela `viabilidade_graph.strategic_vectors` (Supabase).
Fallback embutido: resumo dos vetores descritos no AGENTS.md, secao 2.
"""

from __future__ import annotations
from typing import Optional

import httpx

from src import db


FALLBACK_VECTORS: list[dict] = [
    {
        "code": "PET_1993_2010",
        "horizon": "1993-2010",
        "title": "Matriz Fundacional — Plano Estratégico do Tocantins (ASPLAN)",
        "summary": (
            "Tese da Reestruturação Social Produtiva: Eixo Vertical (agricultura moderna de "
            "exportação integrada ao corredor intermodal Ferrovia Norte-Sul + Hidrovia "
            "Tocantins-Araguaia + BR-235 + BR-242, com economia de frete de US$ 30/t rumo ao "
            "Porto de Itaqui) e Eixo Horizontal (mercado interno, emprego e agroindustrialização, "
            "com +70% de empregos diretos e indiretos via pré-industrialização agropecuária). "
            "US$ 368,64 milhões em 12 projetos estruturantes — incluindo Irrigação/Projeto Soja "
            "(US$ 68,70 M para 257.750 ha e 140 mil empregos) e PROGER-TO (US$ 59,40 M para 50 mil "
            "empregos a US$ 1.000/emprego) — sobre quatro pilares institucionais, entre eles o "
            "Banco de Desenvolvimento do Tocantins e a UNITINS."
        ),
        "source_doc": "T2D00003.pdf",
    },
    {
        "code": "EMPIRICO_FNO_2026",
        "horizon": "2026",
        "title": "Camada Empírica Atual — FNO, Agroindústria e Diagnóstico de Campo",
        "summary": (
            "A planilha 'anexo 3 planilhas para apoio de elaboração a projetos empresariais.xls' "
            "(indústria de charque em Palmas/TO) materializa a diretriz de verticalização pecuária "
            "da pág. 18 do Plano de 1993. Complementam a base de mutuários 'FNO - Palmas.xlsx' e as "
            "34 variáveis produtivas levantadas nos municípios do estado."
        ),
        "source_doc": "anexo 3 planilhas para apoio de elaboração a projetos empresariais.xls",
    },
    {
        "code": "TOCANTINS_2045",
        "horizon": "2045",
        "title": "Visão de Futuro — Tocantins 2045 (SICS + Unitins + UFT + FAPTO)",
        "summary": (
            "Governança tripartite (Estado/SICS, Academia/Unitins e UFT, Fundação de Apoio/FAPTO) "
            "voltada à diversificação e sofisticação econômica, vocações regionais, inovação "
            "tecnológica, qualificação humana, sustentabilidade ambiental e inclusão social."
        ),
        "source_doc": "Tocantins 2045: Planejamento Estratégico de Desenvolvimento Econômico Sustentável",
    },
]

TABLE = "strategic_vectors"


def _fallback(warning: Optional[str] = None) -> dict:
    result = {"source": "fallback", "vectors": FALLBACK_VECTORS}
    if warning:
        result["warning"] = warning
    return result


def get_strategic_vectors(client=None) -> dict:
    if client is None:
        client = db.get_client()
    if client is None:
        return _fallback()
    try:
        rows = client.select(TABLE)
    except httpx.HTTPError as exc:
        return _fallback(warning=f"Supabase indisponível ({type(exc).__name__}): {exc}")
    if not rows:
        return _fallback(warning="Tabela strategic_vectors vazia no Supabase; usando vetores embutidos.")
    return {"source": "supabase", "vectors": rows}
