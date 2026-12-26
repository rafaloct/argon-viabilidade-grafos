"""Vetores estrategicos Tocantins 2045 e linha de base 1993-2010.

Fonte primaria: tabela `viabilidade_graph.strategic_vectors` (Supabase).
Fallback embutido: resumo dos vetores descritos no AGENTS.md, secao 2.
"""

from __future__ import annotations
from datetime import datetime, timezone
from functools import lru_cache
import json
from pathlib import Path
import re
import time
import unicodedata
from typing import Optional, Union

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


# ==============================================================================
# OBSERVATÓRIO TERRITORIAL DOS 139 MUNICÍPIOS DO TOCANTINS (Milestone M16)
# ==============================================================================

MUNICIPALITIES_DATA: list[dict] = [
    # Fontes oficiais (M97):
    # - regiao: Portaria SEPLAN nº 91/GASEC (DOE 6682, 22/10/2024) — 8 Regiões
    #   de Planejamento oficiais do Tocantins (REGIC 2018 IBGE).
    # - tipologia_pndr: Tipologia PNDR III completa (MIDR, Estudo Técnico Nº1,
    #   lista de municípios, série 2009-2021).
    # - prioritario_fno: regra oficial do Fator de Localização FNO — Baixa Renda
    #   (qualquer dinamismo) ou Média Renda e Baixo/Médio Dinamismo → 74 municípios.
    # - vocação: não fica aqui. Vem de src/vocacoes_to.json (IBGE, ANEEL e MTur),
    #   com indicador, ano e fonte. O texto livre antigo não tinha fonte por
    #   município e saiu; ver docs/auditoria/VOCACOES-139-MUNICIPIOS.md.
    # Região de Planejamento Bico do Papagaio (Portaria SEPLAN 91/2024)
    {"nome": "Aguiarnópolis", "regiao": "Bico do Papagaio", "tipologia_pndr": "Média Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR", "PROINDÚSTRIA"]},
    {"nome": "Ananás", "regiao": "Bico do Papagaio", "tipologia_pndr": "Média Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Angico", "regiao": "Bico do Papagaio", "tipologia_pndr": "Média Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Araguatins", "regiao": "Bico do Papagaio", "tipologia_pndr": "Baixa Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR", "PROINDÚSTRIA"]},
    {"nome": "Augustinópolis", "regiao": "Bico do Papagaio", "tipologia_pndr": "Baixa Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR", "PROINDÚSTRIA"]},
    {"nome": "Axixá do Tocantins", "regiao": "Bico do Papagaio", "tipologia_pndr": "Baixa Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Buriti do Tocantins", "regiao": "Bico do Papagaio", "tipologia_pndr": "Baixa Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Cachoeirinha", "regiao": "Bico do Papagaio", "tipologia_pndr": "Média Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Carrasco Bonito", "regiao": "Bico do Papagaio", "tipologia_pndr": "Baixa Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Darcinópolis", "regiao": "Bico do Papagaio", "tipologia_pndr": "Média Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Esperantina", "regiao": "Bico do Papagaio", "tipologia_pndr": "Baixa Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Itaguatins", "regiao": "Bico do Papagaio", "tipologia_pndr": "Baixa Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Luzinópolis", "regiao": "Bico do Papagaio", "tipologia_pndr": "Média Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Maurilândia do Tocantins", "regiao": "Bico do Papagaio", "tipologia_pndr": "Média Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Nazaré", "regiao": "Bico do Papagaio", "tipologia_pndr": "Média Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Palmeiras do Tocantins", "regiao": "Bico do Papagaio", "tipologia_pndr": "Média Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Praia Norte", "regiao": "Bico do Papagaio", "tipologia_pndr": "Baixa Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Riachinho", "regiao": "Bico do Papagaio", "tipologia_pndr": "Média Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Sampaio", "regiao": "Bico do Papagaio", "tipologia_pndr": "Baixa Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Santa Terezinha do Tocantins", "regiao": "Bico do Papagaio", "tipologia_pndr": "Média Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "São Bento do Tocantins", "regiao": "Bico do Papagaio", "tipologia_pndr": "Baixa Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "São Miguel do Tocantins", "regiao": "Bico do Papagaio", "tipologia_pndr": "Baixa Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "São Sebastião do Tocantins", "regiao": "Bico do Papagaio", "tipologia_pndr": "Baixa Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Sítio Novo do Tocantins", "regiao": "Bico do Papagaio", "tipologia_pndr": "Baixa Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Tocantinópolis", "regiao": "Bico do Papagaio", "tipologia_pndr": "Média Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR"]},
    # Região de Planejamento Norte (Portaria SEPLAN 91/2024)
    {"nome": "Aragominas", "regiao": "Norte", "tipologia_pndr": "Média Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Araguanã", "regiao": "Norte", "tipologia_pndr": "Média Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Araguaína", "regiao": "Norte", "tipologia_pndr": "Média Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR", "PROINDÚSTRIA"]},
    {"nome": "Babaçulândia", "regiao": "Norte", "tipologia_pndr": "Média Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Barra do Ouro", "regiao": "Norte", "tipologia_pndr": "Média Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Campos Lindos", "regiao": "Norte", "tipologia_pndr": "Média Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Carmolândia", "regiao": "Norte", "tipologia_pndr": "Média Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Filadélfia", "regiao": "Norte", "tipologia_pndr": "Média Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Goiatins", "regiao": "Norte", "tipologia_pndr": "Média Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Muricilândia", "regiao": "Norte", "tipologia_pndr": "Média Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Nova Olinda", "regiao": "Norte", "tipologia_pndr": "Média Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Piraquê", "regiao": "Norte", "tipologia_pndr": "Média Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Santa Fé do Araguaia", "regiao": "Norte", "tipologia_pndr": "Média Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Wanderlândia", "regiao": "Norte", "tipologia_pndr": "Média Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Xambioá", "regiao": "Norte", "tipologia_pndr": "Média Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR", "PROINDÚSTRIA"]},
    # Região de Planejamento Meio Norte (Portaria SEPLAN 91/2024)
    {"nome": "Arapoema", "regiao": "Meio Norte", "tipologia_pndr": "Média Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Bandeirantes do Tocantins", "regiao": "Meio Norte", "tipologia_pndr": "Média Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Bernardo Sayão", "regiao": "Meio Norte", "tipologia_pndr": "Média Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Bom Jesus do Tocantins", "regiao": "Meio Norte", "tipologia_pndr": "Média Renda e Alto Dinamismo", "prioritario_fno": False, "incentivos_estaduais": ["PROSPERAR", "PROINDÚSTRIA"]},
    {"nome": "Brasilândia do Tocantins", "regiao": "Meio Norte", "tipologia_pndr": "Média Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Centenário", "regiao": "Meio Norte", "tipologia_pndr": "Média Renda e Alto Dinamismo", "prioritario_fno": False, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Colinas do Tocantins", "regiao": "Meio Norte", "tipologia_pndr": "Média Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR", "PROINDÚSTRIA"]},
    {"nome": "Colméia", "regiao": "Meio Norte", "tipologia_pndr": "Média Renda e Alto Dinamismo", "prioritario_fno": False, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Couto Magalhães", "regiao": "Meio Norte", "tipologia_pndr": "Média Renda e Alto Dinamismo", "prioritario_fno": False, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Goianorte", "regiao": "Meio Norte", "tipologia_pndr": "Média Renda e Alto Dinamismo", "prioritario_fno": False, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Guaraí", "regiao": "Meio Norte", "tipologia_pndr": "Média Renda e Alto Dinamismo", "prioritario_fno": False, "incentivos_estaduais": ["PROSPERAR", "PROINDÚSTRIA"]},
    {"nome": "Itacajá", "regiao": "Meio Norte", "tipologia_pndr": "Média Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Itapiratins", "regiao": "Meio Norte", "tipologia_pndr": "Média Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Itaporã do Tocantins", "regiao": "Meio Norte", "tipologia_pndr": "Média Renda e Alto Dinamismo", "prioritario_fno": False, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Juarina", "regiao": "Meio Norte", "tipologia_pndr": "Média Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Palmeirante", "regiao": "Meio Norte", "tipologia_pndr": "Média Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR", "PROINDÚSTRIA"]},
    {"nome": "Pau D'Arco", "regiao": "Meio Norte", "tipologia_pndr": "Média Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Pedro Afonso", "regiao": "Meio Norte", "tipologia_pndr": "Média Renda e Alto Dinamismo", "prioritario_fno": False, "incentivos_estaduais": ["PROSPERAR", "PROINDÚSTRIA"]},
    {"nome": "Pequizeiro", "regiao": "Meio Norte", "tipologia_pndr": "Média Renda e Alto Dinamismo", "prioritario_fno": False, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Presidente Kennedy", "regiao": "Meio Norte", "tipologia_pndr": "Média Renda e Alto Dinamismo", "prioritario_fno": False, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Recursolândia", "regiao": "Meio Norte", "tipologia_pndr": "Média Renda e Alto Dinamismo", "prioritario_fno": False, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Santa Maria do Tocantins", "regiao": "Meio Norte", "tipologia_pndr": "Média Renda e Alto Dinamismo", "prioritario_fno": False, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Tabocão", "regiao": "Meio Norte", "tipologia_pndr": "Média Renda e Alto Dinamismo", "prioritario_fno": False, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Tupirama", "regiao": "Meio Norte", "tipologia_pndr": "Média Renda e Alto Dinamismo", "prioritario_fno": False, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Tupiratins", "regiao": "Meio Norte", "tipologia_pndr": "Média Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR"]},
    # Região de Planejamento Vale do Araguaia (Portaria SEPLAN 91/2024)
    {"nome": "Abreulândia", "regiao": "Vale do Araguaia", "tipologia_pndr": "Média Renda e Alto Dinamismo", "prioritario_fno": False, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Araguacema", "regiao": "Vale do Araguaia", "tipologia_pndr": "Média Renda e Alto Dinamismo", "prioritario_fno": False, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Barrolândia", "regiao": "Vale do Araguaia", "tipologia_pndr": "Média Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Caseara", "regiao": "Vale do Araguaia", "tipologia_pndr": "Média Renda e Alto Dinamismo", "prioritario_fno": False, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Chapada de Areia", "regiao": "Vale do Araguaia", "tipologia_pndr": "Média Renda e Alto Dinamismo", "prioritario_fno": False, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Cristalândia", "regiao": "Vale do Araguaia", "tipologia_pndr": "Média Renda e Alto Dinamismo", "prioritario_fno": False, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Divinópolis do Tocantins", "regiao": "Vale do Araguaia", "tipologia_pndr": "Média Renda e Alto Dinamismo", "prioritario_fno": False, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Dois Irmãos do Tocantins", "regiao": "Vale do Araguaia", "tipologia_pndr": "Média Renda e Alto Dinamismo", "prioritario_fno": False, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Lagoa da Confusão", "regiao": "Vale do Araguaia", "tipologia_pndr": "Média Renda e Alto Dinamismo", "prioritario_fno": False, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Marianópolis do Tocantins", "regiao": "Vale do Araguaia", "tipologia_pndr": "Média Renda e Alto Dinamismo", "prioritario_fno": False, "incentivos_estaduais": ["PROSPERAR", "PROINDÚSTRIA"]},
    {"nome": "Monte Santo do Tocantins", "regiao": "Vale do Araguaia", "tipologia_pndr": "Média Renda e Alto Dinamismo", "prioritario_fno": False, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Nova Rosalândia", "regiao": "Vale do Araguaia", "tipologia_pndr": "Média Renda e Alto Dinamismo", "prioritario_fno": False, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Paraíso do Tocantins", "regiao": "Vale do Araguaia", "tipologia_pndr": "Média Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR", "PROINDÚSTRIA"]},
    {"nome": "Pium", "regiao": "Vale do Araguaia", "tipologia_pndr": "Média Renda e Alto Dinamismo", "prioritario_fno": False, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Pugmil", "regiao": "Vale do Araguaia", "tipologia_pndr": "Média Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR"]},
    # Região de Planejamento Central (Portaria SEPLAN 91/2024)
    {"nome": "Aparecida do Rio Negro", "regiao": "Central", "tipologia_pndr": "Média Renda e Alto Dinamismo", "prioritario_fno": False, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Brejinho de Nazaré", "regiao": "Central", "tipologia_pndr": "Média Renda e Alto Dinamismo", "prioritario_fno": False, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Fátima", "regiao": "Central", "tipologia_pndr": "Média Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Ipueiras", "regiao": "Central", "tipologia_pndr": "Média Renda e Baixo Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Lajeado", "regiao": "Central", "tipologia_pndr": "Média Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Miracema do Tocantins", "regiao": "Central", "tipologia_pndr": "Média Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Miranorte", "regiao": "Central", "tipologia_pndr": "Média Renda e Alto Dinamismo", "prioritario_fno": False, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Monte do Carmo", "regiao": "Central", "tipologia_pndr": "Média Renda e Alto Dinamismo", "prioritario_fno": False, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Oliveira de Fátima", "regiao": "Central", "tipologia_pndr": "Média Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Palmas", "regiao": "Central", "tipologia_pndr": "Alta Renda", "prioritario_fno": False, "incentivos_estaduais": ["PROSPERAR", "PROINDÚSTRIA"]},
    {"nome": "Porto Nacional", "regiao": "Central", "tipologia_pndr": "Média Renda e Alto Dinamismo", "prioritario_fno": False, "incentivos_estaduais": ["PROSPERAR", "PROINDÚSTRIA"]},
    {"nome": "Rio dos Bois", "regiao": "Central", "tipologia_pndr": "Média Renda e Alto Dinamismo", "prioritario_fno": False, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Silvanópolis", "regiao": "Central", "tipologia_pndr": "Média Renda e Alto Dinamismo", "prioritario_fno": False, "incentivos_estaduais": ["PROSPERAR", "PROINDÚSTRIA"]},
    {"nome": "Tocantínia", "regiao": "Central", "tipologia_pndr": "Baixa Renda e Alto Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR"]},
    # Região de Planejamento Jalapão (Portaria SEPLAN 91/2024)
    {"nome": "Lagoa do Tocantins", "regiao": "Jalapão", "tipologia_pndr": "Média Renda e Alto Dinamismo", "prioritario_fno": False, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Lizarda", "regiao": "Jalapão", "tipologia_pndr": "Média Renda e Alto Dinamismo", "prioritario_fno": False, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Mateiros", "regiao": "Jalapão", "tipologia_pndr": "Média Renda e Alto Dinamismo", "prioritario_fno": False, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Novo Acordo", "regiao": "Jalapão", "tipologia_pndr": "Média Renda e Alto Dinamismo", "prioritario_fno": False, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Pindorama do Tocantins", "regiao": "Jalapão", "tipologia_pndr": "Média Renda e Alto Dinamismo", "prioritario_fno": False, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Ponte Alta do Tocantins", "regiao": "Jalapão", "tipologia_pndr": "Média Renda e Alto Dinamismo", "prioritario_fno": False, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Rio Sono", "regiao": "Jalapão", "tipologia_pndr": "Média Renda e Alto Dinamismo", "prioritario_fno": False, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Santa Tereza do Tocantins", "regiao": "Jalapão", "tipologia_pndr": "Média Renda e Alto Dinamismo", "prioritario_fno": False, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "São Félix do Tocantins", "regiao": "Jalapão", "tipologia_pndr": "Média Renda e Alto Dinamismo", "prioritario_fno": False, "incentivos_estaduais": ["PROSPERAR"]},
    # Região de Planejamento Sul (Portaria SEPLAN 91/2024)
    {"nome": "Aliança do Tocantins", "regiao": "Sul", "tipologia_pndr": "Média Renda e Alto Dinamismo", "prioritario_fno": False, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Alvorada", "regiao": "Sul", "tipologia_pndr": "Média Renda e Alto Dinamismo", "prioritario_fno": False, "incentivos_estaduais": ["PROSPERAR", "PROINDÚSTRIA"]},
    {"nome": "Araguaçu", "regiao": "Sul", "tipologia_pndr": "Média Renda e Alto Dinamismo", "prioritario_fno": False, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Cariri do Tocantins", "regiao": "Sul", "tipologia_pndr": "Média Renda e Alto Dinamismo", "prioritario_fno": False, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Crixás do Tocantins", "regiao": "Sul", "tipologia_pndr": "Média Renda e Alto Dinamismo", "prioritario_fno": False, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Dueré", "regiao": "Sul", "tipologia_pndr": "Média Renda e Alto Dinamismo", "prioritario_fno": False, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Figueirópolis", "regiao": "Sul", "tipologia_pndr": "Média Renda e Alto Dinamismo", "prioritario_fno": False, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Formoso do Araguaia", "regiao": "Sul", "tipologia_pndr": "Média Renda e Alto Dinamismo", "prioritario_fno": False, "incentivos_estaduais": ["PROSPERAR", "PROINDÚSTRIA"]},
    {"nome": "Gurupi", "regiao": "Sul", "tipologia_pndr": "Média Renda e Alto Dinamismo", "prioritario_fno": False, "incentivos_estaduais": ["PROSPERAR", "PROINDÚSTRIA"]},
    {"nome": "Jaú do Tocantins", "regiao": "Sul", "tipologia_pndr": "Média Renda e Alto Dinamismo", "prioritario_fno": False, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Palmeirópolis", "regiao": "Sul", "tipologia_pndr": "Média Renda e Alto Dinamismo", "prioritario_fno": False, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Peixe", "regiao": "Sul", "tipologia_pndr": "Média Renda e Alto Dinamismo", "prioritario_fno": False, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Sandolândia", "regiao": "Sul", "tipologia_pndr": "Média Renda e Alto Dinamismo", "prioritario_fno": False, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Santa Rita do Tocantins", "regiao": "Sul", "tipologia_pndr": "Média Renda e Alto Dinamismo", "prioritario_fno": False, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Sucupira", "regiao": "Sul", "tipologia_pndr": "Média Renda e Alto Dinamismo", "prioritario_fno": False, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "São Salvador do Tocantins", "regiao": "Sul", "tipologia_pndr": "Média Renda e Alto Dinamismo", "prioritario_fno": False, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Talismã", "regiao": "Sul", "tipologia_pndr": "Média Renda e Alto Dinamismo", "prioritario_fno": False, "incentivos_estaduais": ["PROSPERAR"]},
    # Região de Planejamento Sudeste (Portaria SEPLAN 91/2024)
    {"nome": "Almas", "regiao": "Sudeste", "tipologia_pndr": "Média Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR", "PROINDÚSTRIA"]},
    {"nome": "Arraias", "regiao": "Sudeste", "tipologia_pndr": "Média Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Aurora do Tocantins", "regiao": "Sudeste", "tipologia_pndr": "Média Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Chapada da Natividade", "regiao": "Sudeste", "tipologia_pndr": "Média Renda e Alto Dinamismo", "prioritario_fno": False, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Combinado", "regiao": "Sudeste", "tipologia_pndr": "Média Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Conceição do Tocantins", "regiao": "Sudeste", "tipologia_pndr": "Média Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Dianópolis", "regiao": "Sudeste", "tipologia_pndr": "Média Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR", "PROINDÚSTRIA"]},
    {"nome": "Lavandeira", "regiao": "Sudeste", "tipologia_pndr": "Média Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Natividade", "regiao": "Sudeste", "tipologia_pndr": "Média Renda e Alto Dinamismo", "prioritario_fno": False, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Novo Alegre", "regiao": "Sudeste", "tipologia_pndr": "Média Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Novo Jardim", "regiao": "Sudeste", "tipologia_pndr": "Média Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Paranã", "regiao": "Sudeste", "tipologia_pndr": "Média Renda e Alto Dinamismo", "prioritario_fno": False, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Ponte Alta do Bom Jesus", "regiao": "Sudeste", "tipologia_pndr": "Média Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Porto Alegre do Tocantins", "regiao": "Sudeste", "tipologia_pndr": "Média Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Rio da Conceição", "regiao": "Sudeste", "tipologia_pndr": "Média Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Santa Rosa do Tocantins", "regiao": "Sudeste", "tipologia_pndr": "Média Renda e Alto Dinamismo", "prioritario_fno": False, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "São Valério", "regiao": "Sudeste", "tipologia_pndr": "Média Renda e Alto Dinamismo", "prioritario_fno": False, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Taguatinga", "regiao": "Sudeste", "tipologia_pndr": "Média Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR"]},
    {"nome": "Taipas do Tocantins", "regiao": "Sudeste", "tipologia_pndr": "Média Renda e Médio Dinamismo", "prioritario_fno": True, "incentivos_estaduais": ["PROSPERAR"]},
]


# ==============================================================================
# TAXONOMIA CONTROLADA DE VOCAÇÕES PRODUTIVAS (FILA-TAX-02, Spec §5.1)
# ==============================================================================

VOCACAO_TAXONOMIA: tuple[dict[str, str], ...] = (
    {
        "id": "graos_soja_milho",
        "label": "Grãos e Fibras (MATOPIBA)",
        "descricao": "Grãos e fibras — soja, milho, sorgo e arroz (eixo MATOPIBA)",
    },
    {
        "id": "pecuaria_corte_leite",
        "label": "Pecuária (Corte e Leite)",
        "descricao": "Pecuária bovina de corte, leite, caprinocultura e avicultura",
    },
    {
        "id": "piscicultura_pesca",
        "label": "Piscicultura e Pesca",
        "descricao": "Aquicultura (tambaqui/peixes nativos) e pesca",
    },
    {
        "id": "agroindustria_alimentos",
        "label": "Agroindústria e Alimentos",
        "descricao": "Frigoríficos, laticínios, beneficiamento de grãos, mandioca e frutas",
    },
    {
        "id": "irrigacao_fruticultura",
        "label": "Irrigação e Fruticultura",
        "descricao": "Polos irrigados (Formoso, Lagoa da Confusão, Manuel Alves) e fruticultura",
    },
    {
        "id": "silvicultura_bioeconomia",
        "label": "Silvicultura e Bioeconomia",
        "descricao": "Florestas plantadas, extrativismo sustentável, iLPF e bioeconomia",
    },
    {
        "id": "energia_solar_renovavel",
        "label": "Energia Solar e Renovável",
        "descricao": "GD fotovoltaica, biomassa, bioenergia/etanol e geração hidrelétrica",
    },
    {
        "id": "logistica_armazenagem",
        "label": "Logística e Armazenagem",
        "descricao": "Silos, armazéns, terminais intermodais e transporte rodoviário/ferroviário/portuário",
    },
    {
        "id": "turismo_ecoturismo",
        "label": "Turismo e Ecoturismo",
        "descricao": "Jalapão, Cantão, Serras Gerais, Ilha do Bananal, praias fluviais e patrimônio",
    },
    {
        "id": "industria_servicos_urbanos",
        "label": "Indústria, Comércio e Serviços",
        "descricao": "Manufatura urbana, mineração, comércio, serviços, inovação e gestão pública",
    },
)

VALID_VOCACAO_TAGS: frozenset[str] = frozenset(t["id"] for t in VOCACAO_TAXONOMIA)

_VOCACAO_TAG_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "graos_soja_milho",
        re.compile(r"\b(soja|milho|sorgo|graos|matopiba|arroz|arrozeira)\b"),
    ),
    (
        "pecuaria_corte_leite",
        re.compile(
            r"\b(pecuaria|agropecuaria|bovina|bovino|leite|leiteira|caprina|gado|rebanho|confinamento)\b"
        ),
    ),
    (
        "piscicultura_pesca",
        re.compile(r"\b(piscicultura|pesca|aquicultura|tanques-rede)\b"),
    ),
    (
        "agroindustria_alimentos",
        re.compile(
            r"\b(agroindustria|agroindustrial|frigorificos?|laticinios?|queijos?|esmagamento|racoes|mel|derivados do leite|derivados de mandioca|mandiocultura|mandioca|bunge|farinha)\b"
        ),
    ),
    (
        "irrigacao_fruticultura",
        re.compile(
            r"\b(irrigad[oa]|irrigacao|fruticultura|abacaxi|melancia|cultivos de ciclo curto)\b"
        ),
    ),
    (
        "silvicultura_bioeconomia",
        re.compile(
            r"\b(silvicultura|extrativismo|extracao sustentavel|babacu|buriti|agroecologia|agrofloresta|capim dourado|xerente|kraho|quilombolas?|quilombos)\b"
        ),
    ),
    (
        "energia_solar_renovavel",
        re.compile(
            r"\b(energia|hidreletrica|uhe|etanol|sucroalcooleiro|solar|fotovoltaica|biomassa|bioenergia)\b"
        ),
    ),
    (
        "logistica_armazenagem",
        re.compile(
            r"\b(terminal|ferroviari[oa]|ferrovia|fns|silos|armazenagem|armazenamento|rodoviari[oa]|viario|logistica|logistico|distribuicao|ponte|patio integrador|transbordo|br-153|br-226|conexao com imperatriz)\b"
        ),
    ),
    (
        "turismo_ecoturismo",
        re.compile(
            r"\b(turismo|ecoturismo|jalapao|cantao|praias?|cachoeiras?|lazer fluvial|nautico|hotelaria|fervedouros|fosseis|patrimonio historico|cultura historica|cavalhadas|bananal)\b"
        ),
    ),
    (
        "industria_servicos_urbanos",
        re.compile(
            r"\b(comercio|servicos|universitari[oa]|educacional|medico|tecnologia|industria(?:\s+leve|\s+ceramica|\s+de)|ceramica|cimento|mineracao|calcario|aurifera|ourivesaria|calcados|artesanato|biotecnologia|zpe|fertilizantes|capital economica|hub comercial)\b"
        ),
    ),
)


def _sem_acentos_lower(texto: str) -> str:
    nfkd = unicodedata.normalize("NFKD", texto.strip().lower())
    return "".join(c for c in nfkd if not unicodedata.combining(c))


def normalize_vocacao_tags(vocacao_principal: Optional[str]) -> list[str]:
    """Normaliza ``vocacao_principal`` em lista ordenada na taxonomia fechada de 10 tags."""
    if not vocacao_principal:
        return []
    texto = _sem_acentos_lower(vocacao_principal)
    if not texto or texto == "nao mapeado":
        return []
    return [tag for tag, pat in _VOCACAO_TAG_PATTERNS if pat.search(texto)]


def list_vocacao_taxonomia() -> list[dict[str, str]]:
    """Retorna a taxonomia fechada das 10 tags de vocação produtiva (Spec §5.1)."""
    return [dict(item) for item in VOCACAO_TAXONOMIA]


VOCACOES_JSON_PATH = Path(__file__).resolve().parent / "vocacoes_to.json"
SEM_VOCACAO_REGISTRADA = "Sem registro acima da média nas fontes oficiais"


@lru_cache(maxsize=1)
def _vocacoes_oficiais() -> dict:
    """Vocações por município, geradas por scripts/gerar_vocacoes_to.py."""
    return json.loads(VOCACOES_JSON_PATH.read_text(encoding="utf-8"))


def metodologia_vocacoes() -> dict[str, str]:
    """Regra, limite e data da consulta às fontes oficiais."""
    return {k: _vocacoes_oficiais()[k] for k in ("regra", "limite", "consultado_em")}


def _aplicar_vocacoes(rec: dict) -> None:
    """Preenche a vocação só com o que tem fonte primária; sem registro, diz isso."""
    evidencias = _vocacoes_oficiais()["municipios"].get(str(rec.get("codigo_ibge")), [])
    rotulos = {t["id"]: t["label"] for t in VOCACAO_TAXONOMIA}
    rec["vocacao_evidencias"] = [{**e, "rotulo": rotulos[e["tag"]]} for e in evidencias]
    rec["vocacao_tags"] = list(dict.fromkeys(e["tag"] for e in evidencias))
    rec["vocacao_principal"] = rotulos[evidencias[0]["tag"]] if evidencias else SEM_VOCACAO_REGISTRADA


# ==============================================================================
# CONECTOR IBGE LOCALIDADES — cobertura oficial dos 139 municípios (UF 17)
# ==============================================================================
# A base embutida (MUNICIPALITIES_DATA) cobre ~119 dos 139 municípios com
# vocação, tipologia PNDR e prioridade FNO auditadas. O conector abaixo completa
# a cobertura com a lista oficial do IBGE, SEM inventar dados: municípios que
# existem só no IBGE entram com registro mínimo honesto (dados_parciais=True).

IBGE_MUNICIPIOS_URL = (
    "https://servicodados.ibge.gov.br/api/v1/localidades/estados/17/municipios"
)
IBGE_TIMEOUT_SECONDS = 5.0
IBGE_RETRIES = 1
TOTAL_MUNICIPIOS_TO = 139  # total oficial de municípios do Tocantins (IBGE)
_MUNICIPIOS_CACHE_TTL_S = 24 * 60 * 60  # ~24h

# Snapshot offline de nomes oficiais IBGE (UF 17) ausentes da base enriquecida.
# M97: os 20 municípios que faltavam foram promovidos a registro completo com
# fontes oficiais (PNDR III + Portaria SEPLAN 91/2024) — a lista fica vazia.
# O mecanismo é mantido: se o IBGE criar/renomear municípios no futuro, nomes
# novos entram aqui com registro mínimo honesto (dados_parciais=True) em vez
# de inventar tipologia/vocação/prioridade.
IBGE_COMPLEMENTO_SNAPSHOT: list[str] = []

_municipios_cache: dict = {
    "expires_at": 0.0,
    "base": None,
    "fonte": None,
    "atualizado_em": None,
}


def fetch_municipios_ibge(
    timeout: float = IBGE_TIMEOUT_SECONDS,
    retries: int = IBGE_RETRIES,
) -> Optional[list[dict]]:
    """Consulta a lista oficial de municípios do Tocantins na API de Localidades do IBGE.

    Retorna lista de dicts ``{"id": <codigo_ibge>, "nome": <nome>}`` ou ``None``
    em QUALQUER falha (sem rede, timeout, status != 2xx, payload inesperado).
    Nunca levanta exceção: o ambiente pode não ter rede e a base embutida é o
    fallback garantido.
    """
    for _attempt in range(retries + 1):
        try:
            resp = httpx.get(IBGE_MUNICIPIOS_URL, timeout=timeout)
            resp.raise_for_status()
            data = resp.json()
        except Exception:  # noqa: BLE001 - indisponibilidade de rede nunca pode quebrar o observatório
            continue
        if not isinstance(data, list):
            return None
        items = [
            {"id": m.get("id"), "nome": str(m["nome"]).strip()}
            for m in data
            if isinstance(m, dict) and m.get("nome")
        ]
        return items or None
    return None


def _chave_nome(nome: str) -> str:
    """Normaliza nome de município para deduplicação (sem acento/caixa/pontuação)."""
    nfkd = unicodedata.normalize("NFKD", nome.strip().lower())
    return "".join(c for c in nfkd if c.isalnum())


def _registro_ibge_apenas(item: dict, origem: str = "ibge_apenas") -> dict:
    """Registro mínimo e honesto para município conhecido apenas via IBGE.

    Nenhuma tipologia PNDR, vocação ou prioridade FNO é inferida — campos
    desconhecidos ficam None/"não mapeado" até auditoria territorial humana.
    ``origem`` diferencia "ibge_apenas" (fetch live) de "ibge_snapshot"
    (lista oficial offline).
    """
    return {
        "nome": item["nome"],
        "codigo_ibge": item.get("id"),
        "regiao": "não mapeado",
        "tipologia_pndr": None,
        "vocacao_principal": "não mapeado",
        "vocacao_tags": [],
        "vocacao_evidencias": [],
        "prioritario_fno": None,
        "incentivos_estaduais": [],
        "dados_parciais": True,
        "cobertura": origem,
    }


def _merge_municipios_ibge(
    ibge_items: list[dict], origem: str = "ibge_apenas"
) -> list[dict]:
    """Mescla a lista oficial do IBGE com a base enriquecida embutida.

    - Municípios já mapeados preservam todos os campos ricos (vocação,
      tipologia PNDR, prioridade FNO, incentivos) e ganham ``codigo_ibge``.
    - Municípios presentes só no IBGE entram com registro mínimo
      (``dados_parciais=True``, ``cobertura="ibge_apenas"``).
    """
    merged: list[dict] = []
    by_key: dict[str, dict] = {}
    for m in MUNICIPALITIES_DATA:
        rec = dict(m)
        rec.setdefault("dados_parciais", False)
        rec.setdefault("cobertura", "base_enriquecida")
        merged.append(rec)
        by_key[_chave_nome(rec["nome"])] = rec

    novos: list[dict] = []
    for item in ibge_items:
        existente = by_key.get(_chave_nome(item["nome"]))
        if existente is not None:
            if item.get("id") is not None:
                existente["codigo_ibge"] = item.get("id")
        else:
            novos.append(_registro_ibge_apenas(item, origem=origem))

    # Completa codigo_ibge offline via ativo estatico versionado (zero fetch live)
    geo_codes = _offline_codigo_ibge_by_key()
    for rec in merged:
        if rec.get("codigo_ibge") is None:
            code = geo_codes.get(_chave_nome(rec["nome"]))
            if code is not None:
                rec["codigo_ibge"] = code
        _aplicar_vocacoes(rec)

    merged.extend(sorted(novos, key=lambda r: r["nome"]))
    return merged


# ==============================================================================
# ATIVOS GEOGRÁFICOS ESTÁTICOS VERSIONADOS (IBGE Malhas v3 — zero fetch live)
# ==============================================================================

GEO_STATIC_DIR = Path(__file__).resolve().parent / "static" / "geo"
TO_MUNICIPIOS_GEOJSON_PATH = GEO_STATIC_DIR / "to_municipios.geojson"
TO_CENTROIDES_JSON_PATH = GEO_STATIC_DIR / "to_centroides.json"


@lru_cache(maxsize=1)
def load_to_centroides() -> dict:
    """Carrega offline ``src/static/geo/to_centroides.json`` (zero fetch em runtime)."""
    return json.loads(TO_CENTROIDES_JSON_PATH.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def load_to_municipios_geojson() -> dict:
    """Carrega offline ``src/static/geo/to_municipios.geojson`` (zero fetch em runtime)."""
    return json.loads(TO_MUNICIPIOS_GEOJSON_PATH.read_text(encoding="utf-8"))


def _offline_codigo_ibge_by_key() -> dict[str, int]:
    if not TO_CENTROIDES_JSON_PATH.is_file():
        return {}
    try:
        payload = load_to_centroides()
    except Exception:  # noqa: BLE001
        return {}
    return {
        _chave_nome(item["nome"]): int(item["codigo_ibge"])
        for item in payload.get("municipios", [])
        if item.get("nome") and item.get("codigo_ibge") is not None
    }


def get_municipality_geo(codigo_ibge_or_name: Union[int, str]) -> Optional[dict]:
    """Busca bbox e label_point oficiais de um município no ativo estático offline."""
    payload = load_to_centroides()
    municipios = payload.get("municipios", [])
    target = str(codigo_ibge_or_name).strip()
    if target.isdigit():
        for item in municipios:
            if str(item.get("codigo_ibge")) == target or item.get("codarea") == target:
                return item
    key = _chave_nome(target)
    for item in municipios:
        if _chave_nome(item.get("nome", "")) == key:
            return item
    return None


def reset_municipios_cache() -> None:
    """Limpa o cache em memória da base de municípios (testes / refresh forçado)."""
    _municipios_cache.update({"expires_at": 0.0, "base": None, "fonte": None, "atualizado_em": None})


def _municipalities_base() -> list[dict]:
    """Base efetiva de municípios, com cache ~24h e três camadas de fallback.

    1. Fetch live do IBGE mesclado à base enriquecida (``ibge+base_enriquecida``);
    2. Sem rede: snapshot oficial de nomes IBGE cobre os 139 municípios
       (``snapshot_ibge+base_enriquecida``) — registros parciais honestos;
    3. Sem cache algum disponível: base embutida intacta (``base_embutida``).

    Nunca quebra por falta de rede.
    """
    now = time.monotonic()
    cache = _municipios_cache
    if cache["base"] is not None and now < cache["expires_at"]:
        return cache["base"]
    ts_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")
    ibge_items = fetch_municipios_ibge()
    if ibge_items:
        cache["base"] = _merge_municipios_ibge(ibge_items)
        cache["fonte"] = "ibge+base_enriquecida"
        cache["atualizado_em"] = ts_iso
    elif cache["base"] is None:
        snapshot_items = [
            {"id": None, "nome": nome} for nome in IBGE_COMPLEMENTO_SNAPSHOT
        ]
        cache["base"] = _merge_municipios_ibge(
            snapshot_items, origem="ibge_snapshot"
        )
        cache["fonte"] = "snapshot_ibge+base_enriquecida"
        cache["atualizado_em"] = ts_iso
    # falha de fetch com cache anterior: preserva base, fonte e timestamp já cacheados
    cache["expires_at"] = now + _MUNICIPIOS_CACHE_TTL_S
    return cache["base"]


def get_municipalities_coverage() -> dict:
    """Resumo de cobertura do Observatório: registros ricos vs. total oficial IBGE."""
    base = _municipalities_base()
    ricos = sum(1 for m in base if not m.get("dados_parciais"))
    return {
        "mapeados_ricos": ricos,
        "total_ibge": TOTAL_MUNICIPIOS_TO,
        "total_base": len(base),
        "fonte": _municipios_cache.get("fonte") or "base_embutida",
        "atualizado_em": _municipios_cache.get("atualizado_em"),
    }


def get_municipalities(
    region: Optional[str] = None,
    search: Optional[str] = None,
    vocacao_tag: Optional[str] = None,
) -> list[dict]:
    """Retorna municípios do Tocantins com filtros opcionais por região, busca e tag de vocação."""
    results = _municipalities_base()
    if region and region.strip():
        reg_clean = region.strip().lower()
        results = [m for m in results if reg_clean in (m.get("regiao") or "").lower()]
    if vocacao_tag and vocacao_tag.strip():
        tag_clean = vocacao_tag.strip().lower()
        results = [
            m for m in results
            if tag_clean in (m.get("vocacao_tags") or [])
        ]
    if search and search.strip():
        s_clean = search.strip().lower()
        results = [
            m for m in results
            if s_clean in m["nome"].lower()
            or any(s_clean in e["rotulo"].lower() or s_clean in e["indicador"].lower()
                   for e in m.get("vocacao_evidencias") or [])
        ]
    return results


def get_municipality_profile(name: str) -> Optional[dict]:
    """Busca o perfil socioeconômico e vocacional de um município específico."""
    key = _chave_nome(name)
    for m in _municipalities_base():
        if _chave_nome(m["nome"]) == key:
            return m
    return None

