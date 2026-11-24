"""Expansão de Fontes de Fomento, Roteamento por Vocação e BCB MDCR/SICOR (FILA-FOM-05).

Baseado na revisão sistemática ``docs/research/TERRITORIAL-OBSERVATORIO-REVIEW-2026-11-23.md``
(seções 5.1, 5.2, 6 e 7):

1. Separação explícita entre **FAPTO** (fundação de apoio universitária —
   UFT/Unitins/IFTO, ``fapto.org.br``) e **FAPT-TO** (Fundação de Amparo à
   Pesquisa do Estado do Tocantins — FAP estadual, ``to.gov.br/fapt``).
2. Tabela estática versionada (``FOMENTO_TABLE_VERSION``) cobrindo:
   - FNO 2026 (Agricultura Familiar R$ 2,1 bi confirmado no MIDR; fallback gov.br);
   - Plano Safra 2026/27: Pronaf (MDA, R$ 85,2 bi), Pronamp (MAPA, R$ 72,6 bi) e
     Proirriga / Linhas Empresariais de Investimento (MAPA, R$ 140,2 bi de R$ 525,1 bi);
   - FINEP: Inovacred (até R$ 30 mi/operação) e Não Reembolsável (Centelha/Tecnova/Pró Amazônia);
   - BNDES Finame (via agentes credenciados, 100% CFI, giro 30%, 60m);
   - CEF FINISA (municípios/estado, limite por CAPAG/STN + LRF);
   - SUDAM: FDA e Incentivos Fiscais IRPJ (75% redução fixa + 30% reinvestimento);
   - Sistema S no Tocantins: SENAR-TO (ATeG), SENAI-TO e SENAC-TO (fomento não financeiro);
   - Leis estaduais TO (PROINDÚSTRIA, PROSPERAR, PROLOGÍSTICA) alinhadas a ``regional_policies.py``.
3. Roteamento por ``vocacao_tags`` (taxonomia fechada de 10 tags de ``src/territorial.py``).
4. Registro explícito de pendências (``PENDENCIAS_VERIFICACAO_FONTES``): nenhum item
   marcado ``[NÃO CONFIRMADO]`` na spec (§5.2/§7) é convertido em número fixo.
5. Coletores resilientes com fallback para fontes ``gov.br`` e cache de 24h.
6. Conector **BCB MDCR/SICOR** (API OData ``olinda.bcb.gov.br`` /
   ``dadosabertos.bcb.gov.br``) como indicador de crédito rural realizado por
   município (``CusteioMunicipioProduto`` + ``InvestMunicipioProduto``).
"""

from __future__ import annotations

import math
import os
import re
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from html import unescape
from typing import Any, Optional
from urllib.parse import quote

import httpx

from src import territorial

FOMENTO_TABLE_VERSION = "2026.11-fom05"
FOMENTO_TABLE_UPDATED_AT = "2026-11-23"

FETCH_TIMEOUT_SECONDS = 6.0
FETCH_RETRIES = 1
_COLLECT_CACHE_TTL_S = 24 * 60 * 60
_BCB_CACHE_TTL_S = 24 * 60 * 60
_BCB_ERROR_TTL_S = 5 * 60
_BCB_CACHE_MAX = 512

# URLs oficiais e fallbacks gov.br (Spec §5.2 e §7)
FNO_BASA_URL_DEFAULT = "https://www.bancoamazonia.com.br/fno"
FNO_GOV_BR_FALLBACK_URL = "https://www.gov.br/sudam/pt-br/fno/"
FNO_MIDR_AF_URL_DEFAULT = (
    "https://www.gov.br/mdr/pt-br/noticias/fno-destina-r-2-1-bilhoes-para-agricultura-familiar"
)
FAPTO_EDITAIS_URL_DEFAULT = "https://fapto.org.br/site/edital/vigentes"
FAPT_TO_URL_DEFAULT = "https://www.to.gov.br/fapt"
PLANO_SAFRA_MDA_URL_DEFAULT = (
    "https://www.gov.br/mda/pt-br/noticias/2026/07/plano-safra-da-agricultura-familiar-2026-2027"
)
PLANO_SAFRA_MAPA_URL_DEFAULT = (
    "https://www.gov.br/agricultura/pt-br/assuntos/politica-agricola/plano-safra/2026-2027"
)
PLANO_SAFRA_MAPA_INOVADOR_URL_DEFAULT = (
    "https://www.gov.br/agricultura/pt-br/assuntos/politica-agricola/plano-safra/2026-2027/credito-inovador"
)
FINEP_CREDITO_URL_DEFAULT = "https://www.finep.gov.br/credito-operado-por-agentes"
FINEP_NAO_REEMB_URL_DEFAULT = (
    "https://www.finep.gov.br/financiamento-nao-reembolsavel-operado-por-agentes"
)
BNDES_PORTAL_URL_DEFAULT = "https://www.bndes.gov.br/wps/portal/site/home"
CEF_FINISA_URL_DEFAULT = (
    "https://www.caixa.gov.br/poder-publico/modernizacao-gestao/finisa/Paginas/default.aspx"
)
SUDAM_FDA_URL_DEFAULT = "https://www.gov.br/sudam/pt-br/assuntos/fda"
SUDAM_INCENTIVOS_URL_DEFAULT = "https://www.gov.br/sudam/pt-br/incentivos-fiscais/"
SISTEMA_S_SENAR_URL_DEFAULT = "https://sistemafaetsenar.org.br/"
SISTEMA_S_SENAI_URL_DEFAULT = "http://senai-to.com.br/"
SISTEMA_S_SENAC_URL_DEFAULT = "https://www.to.senac.br/"
SICS_TO_URL_DEFAULT = "https://www.to.gov.br/sics/incentivos-fiscais/6b9wypu38j6p"

BCB_SICOR_ODATA_BASE_DEFAULT = (
    "https://olinda.bcb.gov.br/olinda/servico/SICOR/versao/v2/odata"
)
BCB_MDCR_DATASET_URL = (
    "https://dadosabertos.bcb.gov.br/dataset/matrizdadoscreditorural"
)

_ALL_TO_REGIONS = [
    "Central",
    "Vale do Araguaia",
    "Norte",
    "Meio Norte",
    "Bico do Papagaio",
    "Sul",
    "Sudeste",
    "Jalapão",
]
_ALL_139_MUN_LABEL = ["Todos os 139 municípios do Tocantins"]


# ==============================================================================
# REGISTRO DE PENDÊNCIAS DE VERIFICAÇÃO (Spec §5.2 e §7)
# Itens marcados [NÃO CONFIRMADO] NÃO viram número fixo no código.
# ==============================================================================

PENDENCIAS_VERIFICACAO_FONTES: list[dict[str, Any]] = [
    {
        "id": "PEND-FNO-2026",
        "programa": "FNO 2026 (BASA)",
        "item_nao_confirmado": (
            "Orçamento total FNO 2026, cota estadual específica do Tocantins e "
            "tetos/taxas 2026 por sublinha (custeio, investimento, florestal, "
            "pesca/aquicultura, irrigação) — apenas R$ 2,1 bi para agricultura "
            "familiar foi confirmado via MIDR."
        ),
        "url_tentada": "https://www.bancoamazonia.com.br/",
        "erro_auditoria": "HTTP 503 / erro de rede no teste automatizado (23/11/2026)",
        "fallback_gov_br": FNO_GOV_BR_FALLBACK_URL,
        "acao_humana_necessaria": (
            "Validar manualmente o PDF Programacao_Financeira_FNO_2026 em rede local "
            "e confirmar cota TO e sublinhas antes de fixar valores."
        ),
        "numero_fixo_aplicado": False,
    },
    {
        "id": "PEND-SUDAM-FDA-2026",
        "programa": "SUDAM — FDA (Fundo de Desenvolvimento da Amazônia)",
        "item_nao_confirmado": (
            "Orçamento anual FDA 2026 não confirmado em documento oficial HTTP 200 "
            "(menções de imprensa não são convertidas em número fixo)."
        ),
        "url_tentada": SUDAM_FDA_URL_DEFAULT,
        "erro_auditoria": "Orçamento 2026 ausente da página institucional HTTP 200",
        "fallback_gov_br": SUDAM_INCENTIVOS_URL_DEFAULT,
        "acao_humana_necessaria": (
            "Confirmar dotação LOA/SUDAM 2026 do FDA na resolução oficial CONDEL/SUDAM."
        ),
        "numero_fixo_aplicado": False,
    },
    {
        "id": "PEND-FAPT-TO-2026",
        "programa": "FAPT-TO (Fundação de Amparo à Pesquisa do Estado do Tocantins)",
        "item_nao_confirmado": (
            "Orçamento anual 2026 da FAPT-TO e tetos por projeto/chamada estadual "
            "(Centelha III, Tecnova, Rede Amazônia Legal)."
        ),
        "url_tentada": FAPT_TO_URL_DEFAULT,
        "erro_auditoria": "Timeout na verificação automatizada em to.gov.br/fapt",
        "fallback_gov_br": FINEP_NAO_REEMB_URL_DEFAULT,
        "acao_humana_necessaria": (
            "Consultar localmente os editais vigentes da FAPT-TO em navegador/rede BR "
            "e distinguir chamadas FAPT-TO (FAP estadual) das chamadas FAPTO (fundação de apoio)."
        ),
        "numero_fixo_aplicado": False,
    },
    {
        "id": "PEND-SICS-LEIS-TO",
        "programa": "PROSPERAR, PROINDÚSTRIA e PROLOGÍSTICA (SICS-TO)",
        "item_nao_confirmado": (
            "Valores consolidados de renúncia fiscal ICMS 2026 e verificação de "
            "eventuais alterações normativas recentes nas Leis 1.355/2002, 1.385/2003 e 2.679/2012."
        ),
        "url_tentada": SICS_TO_URL_DEFAULT,
        "erro_auditoria": "Timeout em to.gov.br/sics e erro de conexão em al.to.leg.br",
        "fallback_gov_br": None,
        "acao_humana_necessaria": (
            "Validar textos consolidados na Assembleia Legislativa do TO e DOE-TO local."
        ),
        "numero_fixo_aplicado": False,
    },
    {
        "id": "PEND-CEF-FINISA",
        "programa": "CEF FINISA (Caixa Econômica Federal)",
        "item_nao_confirmado": (
            "URL final ativa após redirecionamento HTTP 302 e condições vigentes "
            "do FINISA Verde / Selo CAIXA Gestão Sustentável; teto varia por CAPAG/STN e LRF."
        ),
        "url_tentada": CEF_FINISA_URL_DEFAULT,
        "erro_auditoria": "HTTP 302 no teste automatizado",
        "fallback_gov_br": None,
        "acao_humana_necessaria": (
            "Confirmar URL final no navegador e parâmetros atualizados do FINISA Verde."
        ),
        "numero_fixo_aplicado": False,
    },
    {
        "id": "PEND-BNDES-FINEM-2026",
        "programa": "BNDES Finem (linhas diretas 2026)",
        "item_nao_confirmado": (
            "Tetos diretos 2026 do BNDES Finem por sublinha (indústria, infraestrutura, meio ambiente)."
        ),
        "url_tentada": BNDES_PORTAL_URL_DEFAULT,
        "erro_auditoria": "Fichas específicas por sublinha Finem 2026 pendentes de verificação",
        "fallback_gov_br": BNDES_PORTAL_URL_DEFAULT,
        "acao_humana_necessaria": (
            "Verificar fichas de produto BNDES Finem 2026 para taxas e valores mínimos/tetos."
        ),
        "numero_fixo_aplicado": False,
    },
    {
        "id": "PEND-SISTEMA-S-2026",
        "programa": "Sistema S Tocantins (SENAR-TO / SENAI-TO)",
        "item_nao_confirmado": (
            "Orçamentos anuais 2026 e cotas municipais de ATeG (SENAR-TO) e "
            "Brasil Mais Produtivo (SENAI-TO)."
        ),
        "url_tentada": SISTEMA_S_SENAR_URL_DEFAULT,
        "erro_auditoria": "Cotas municipais não publicadas nas páginas principais HTTP 200",
        "fallback_gov_br": None,
        "acao_humana_necessaria": (
            "Confirmar chamadas estaduais vigentes junto a FAET/SENAR-TO e FIETO/SENAI-TO."
        ),
        "numero_fixo_aplicado": False,
    },
    {
        "id": "PEND-SAFRA-PRONAF-SUBLINHAS",
        "programa": "Plano Safra 2026/2027 — Sublinhas Pronaf e Proirriga isolado",
        "item_nao_confirmado": (
            "Tetos individuais por sublinha do Pronaf 2026/27 no MCR/BCB e dotação "
            "isolada do Proirriga dentro do bloco de R$ 140,2 bi de investimento MAPA."
        ),
        "url_tentada": PLANO_SAFRA_MDA_URL_DEFAULT,
        "erro_auditoria": "Portais MDA/MAPA publicam totais agregados; sublinhas exigem MCR/BCB",
        "fallback_gov_br": PLANO_SAFRA_MAPA_URL_DEFAULT,
        "acao_humana_necessaria": (
            "Conferir tabelas do Manual de Crédito Rural (MCR/BCB) para tetos por beneficiário."
        ),
        "numero_fixo_aplicado": False,
    },
]


def list_pendencias_verificacao() -> list[dict[str, Any]]:
    """Retorna cópia imutável das pendências de verificação oficial (Spec §5.2/§7)."""
    return [dict(p) for p in PENDENCIAS_VERIFICACAO_FONTES]


# ==============================================================================
# TABELA ESTÁTICA VERSIONADA DE FONTES DE FOMENTO (2025–2026/27)
# ==============================================================================

FOMENTO_PROGRAMS_TABLE: list[dict[str, Any]] = [
    {
        "id": "FOM-FNO-AF-2026",
        "oportunidade_id": "OPP-FNO-AF-024",
        "codigo": "FNO_AGRICULTURA_FAMILIAR_2026",
        "programa": "FNO — Agricultura Familiar 2026",
        "titulo": "FNO Agricultura Familiar 2026 (Programação Regional Norte — MIDR)",
        "descricao": (
            "Linha constitucional do FNO voltada a agricultores familiares (Pronaf/CAF) nos 139 municípios "
            "do Tocantins. Dotação de R$ 2,1 bilhões confirmada pelo MIDR para a Região Norte em 2026; "
            "cota estadual TO e tetos de sublinhas aguardam confirmação do PDF BASA (pendência registrada)."
        ),
        "esfera": "federal",
        "categoria": "Linha Constitucional FNO (BASA)",
        "tipo_fomento": "credito_reembolsavel",
        "orgao_operador": "Banco da Amazônia S.A. (BASA) / MIDR / SUDAM",
        "entidade_distinta": "basa_fno",
        "ambito": "regional_norte_139",
        "municipios_elegiveis": list(_ALL_139_MUN_LABEL),
        "regioes": list(_ALL_TO_REGIONS),
        "url_oficial": FNO_BASA_URL_DEFAULT,
        "url_fallback_gov_br": FNO_MIDR_AF_URL_DEFAULT,
        "http_status_auditoria": "200 (MIDR gov.br) / 503 (bancoamazonia.com.br)",
        "publico_alvo": "Agricultores familiares (CAF ativo), assentados, extrativistas e aquicultores (139 mun. TO).",
        "dotacao_confirmada_rs": 2_100_000_000.0,
        "teto_operacao_rs": None,
        "contrapartida_minima_pct": 0.0,
        "condicoes_confirmadas": {
            "dotacao_norte_af_2026_rs": 2_100_000_000.0,
            "abrangencia": "Região Norte (inclui 139 municípios do Tocantins)",
            "nota_nao_confirmado": "Orçamento total FNO 2026 e cota TO pendentes (BASA HTTP 503).",
        },
        "prazo_submissao": "Exercício 2026 (Contínuo e-FNO)",
        "status": "Confirmado MIDR (R$ 2,1 bi AF) · sublinhas BASA pendentes",
        "vocacao_tags": [
            "pecuaria_corte_leite",
            "piscicultura_pesca",
            "irrigacao_fruticultura",
            "silvicultura_bioeconomia",
            "agroindustria_alimentos",
        ],
        "pendencias_verificacao": ["PEND-FNO-2026"],
        "versao_tabela": FOMENTO_TABLE_VERSION,
    },
    {
        "id": "FOM-FAPTO-01",
        "oportunidade_id": "OPP-TRIP-010",
        "codigo": "FAPTO_APOIO_UNIVERSITARIO",
        "programa": "FAPTO (Fundação de Apoio Científico e Tecnológico do Tocantins)",
        "titulo": "FAPTO — Editais de Extensão Tecnológica, Bolsistas e Incubação (UFT / Unitins / IFTO)",
        "descricao": (
            "Fundação de apoio vinculada às ICTs/universidades do Tocantins (UFT, Unitins, IFTO): "
            "projetos de pesquisa/extensão, bolsistas e incubação/aceleração (INOVAFAPTO, Editais 051–054/2026). "
            "Entidade distinta da FAPT-TO (FAP estadual)."
        ),
        "esfera": "estadual",
        "categoria": "Fomento Científico e Tecnológico Tripartite",
        "tipo_fomento": "subvencao_nao_reembolsavel",
        "orgao_operador": "FAPTO / Unitins / UFT / IFTO",
        "entidade_distinta": "fapto_fundacao_apoio",
        "ambito": "polos_universitarios",
        "municipios_elegiveis": [
            "Palmas",
            "Porto Nacional",
            "Araguaína",
            "Gurupi",
            "Araguatins",
            "Dianópolis",
            "Tocantinópolis",
            "Paraíso do Tocantins",
        ],
        "regioes": ["Central", "Vale do Araguaia", "Norte", "Meio Norte", "Sul", "Bico do Papagaio", "Sudeste"],
        "url_oficial": FAPTO_EDITAIS_URL_DEFAULT,
        "url_fallback_gov_br": None,
        "http_status_auditoria": "200 (fapto.org.br)",
        "publico_alvo": "Pesquisadores, bolsistas, projetos de extensão UFT/Unitins/IFTO e empresas incubadas (INOVAFAPTO).",
        "dotacao_confirmada_rs": None,
        "teto_operacao_rs": None,
        "contrapartida_minima_pct": 0.0,
        "condicoes_confirmadas": {
            "editais_referencia": "Seleção contínua (Editais 051–054/2026 verificados em fapto.org.br)",
            "natureza_juridica": "Fundação de Apoio (Lei nº 8.958/1994) — não confundir com FAPT-TO",
        },
        "prazo_submissao": "Fluxo contínuo / Editais vigentes FAPTO",
        "status": "Editais Contínuos Ativos (fapto.org.br HTTP 200)",
        "vocacao_tags": [
            "industria_servicos_urbanos",
            "agroindustria_alimentos",
            "silvicultura_bioeconomia",
            "energia_solar_renovavel",
        ],
        "pendencias_verificacao": [],
        "versao_tabela": FOMENTO_TABLE_VERSION,
    },
    {
        "id": "FOM-FAPT-TO-01",
        "oportunidade_id": "OPP-FAPT-TO-011",
        "codigo": "FAPT_TO_FAP_ESTADUAL",
        "programa": "FAPT-TO (Fundação de Amparo à Pesquisa do Estado do Tocantins)",
        "titulo": "FAPT-TO — Editais Estaduais de CT&I, Centelha III, Tecnova e Rede Amazônia Legal",
        "descricao": (
            "Fundação de Amparo à Pesquisa estadual (Governo do Tocantins), distinta da FAPTO: "
            "opera editais estaduais para pesquisadores, ICTs e startups do TO em parceria com FINEP/CNPq "
            "(Centelha III, Tecnova, Rede Amazônia Legal). Orçamento 2026 e teto por projeto aguardam "
            "confirmação oficial devido a timeout em to.gov.br/fapt."
        ),
        "esfera": "estadual",
        "categoria": "Fomento Científico Estadual (FAPT-TO)",
        "tipo_fomento": "subvencao_nao_reembolsavel",
        "orgao_operador": "FAPT-TO (Governo do Estado do Tocantins)",
        "entidade_distinta": "fapt_to_estadual",
        "ambito": "estadual_139",
        "municipios_elegiveis": list(_ALL_139_MUN_LABEL),
        "regioes": list(_ALL_TO_REGIONS),
        "url_oficial": FAPT_TO_URL_DEFAULT,
        "url_fallback_gov_br": FINEP_NAO_REEMB_URL_DEFAULT,
        "http_status_auditoria": "Timeout em to.gov.br/fapt (fallback FINEP gov.br HTTP 200)",
        "publico_alvo": "Pesquisadores, ICTs e startups inovadoras sediadas nos 139 municípios do Tocantins.",
        "dotacao_confirmada_rs": None,
        "teto_operacao_rs": None,
        "contrapartida_minima_pct": 0.0,
        "condicoes_confirmadas": {
            "natureza_juridica": "FAP Estadual (FAPT-TO) — distinta da fundação de apoio FAPTO",
            "parcerias_federais": ["FINEP Centelha III", "FINEP Tecnova", "Rede Amazônia Legal"],
        },
        "prazo_submissao": "Conforme editais estaduais FAPT-TO (verificar disponibilidade)",
        "status": "Pendência de verificação (to.gov.br/fapt timeout)",
        "vocacao_tags": [
            "industria_servicos_urbanos",
            "agroindustria_alimentos",
            "silvicultura_bioeconomia",
            "energia_solar_renovavel",
        ],
        "pendencias_verificacao": ["PEND-FAPT-TO-2026"],
        "versao_tabela": FOMENTO_TABLE_VERSION,
    },
    {
        "id": "FOM-SAFRA-PRONAF-2627",
        "oportunidade_id": "OPP-SAFRA-PRONAF-012",
        "codigo": "PLANO_SAFRA_2026_2027_PRONAF",
        "programa": "Plano Safra da Agricultura Familiar 2026/2027 — Pronaf",
        "titulo": "Pronaf 2026/2027 — Plano Safra da Agricultura Familiar (MDA)",
        "descricao": (
            "Programa Nacional de Fortalecimento da Agricultura Familiar com previsão de R$ 85,2 bilhões "
            "para a safra 2026/2027 (MDA), operando via BASA, Banco do Brasil, Caixa e cooperativas de crédito "
            "para custeio e investimento de agricultores familiares com CAF ativo."
        ),
        "esfera": "federal",
        "categoria": "Plano Safra 2026/2027 (MDA / MAPA)",
        "tipo_fomento": "credito_reembolsavel",
        "orgao_operador": "MDA / BASA / Banco do Brasil / Caixa / Cooperativas",
        "entidade_distinta": "mda_pronaf",
        "ambito": "nacional",
        "municipios_elegiveis": list(_ALL_139_MUN_LABEL),
        "regioes": list(_ALL_TO_REGIONS),
        "url_oficial": PLANO_SAFRA_MDA_URL_DEFAULT,
        "url_fallback_gov_br": PLANO_SAFRA_MDA_URL_DEFAULT,
        "http_status_auditoria": "200 (gov.br/mda)",
        "publico_alvo": (
            "Agricultores familiares (CAF ativo), assentados, pescadores artesanais, "
            "aquicultores, extrativistas e quilombolas."
        ),
        "dotacao_confirmada_rs": 85_200_000_000.0,
        "teto_operacao_rs": None,
        "contrapartida_minima_pct": 0.0,
        "condicoes_confirmadas": {
            "dotacao_nacional_2026_2027_rs": 85_200_000_000.0,
            "taxa_juros_referencia_investimento_25_26_pct": 3.0,
            "nota_sublinhas": "Tetos individuais por sublinha 2026/27 pendentes de verificação no MCR/BCB.",
        },
        "prazo_submissao": "Ano Safra 2026/2027",
        "status": "Vigente / Recursos Confirmados (MDA)",
        "vocacao_tags": [
            "pecuaria_corte_leite",
            "piscicultura_pesca",
            "irrigacao_fruticultura",
            "silvicultura_bioeconomia",
            "agroindustria_alimentos",
        ],
        "pendencias_verificacao": ["PEND-SAFRA-PRONAF-SUBLINHAS"],
        "versao_tabela": FOMENTO_TABLE_VERSION,
    },
    {
        "id": "FOM-SAFRA-PRONAMP-2627",
        "oportunidade_id": "OPP-SAFRA-PRONAMP-013",
        "codigo": "PLANO_SAFRA_2026_2027_PRONAMP",
        "programa": "Plano Safra 2026/2027 — Pronamp (Médio Produtor)",
        "titulo": "Pronamp 2026/2027 — Programa Nacional de Apoio ao Médio Produtor Rural (MAPA)",
        "descricao": (
            "Linha empresarial do Plano Safra 2026/2027 (MAPA) dedicada ao médio produtor rural, com "
            "dotação nacional confirmada de R$ 72,6 bilhões e taxa de custeio de 9% a.a."
        ),
        "esfera": "federal",
        "categoria": "Plano Safra 2026/2027 (MDA / MAPA)",
        "tipo_fomento": "credito_reembolsavel",
        "orgao_operador": "MAPA / Banco do Brasil / BASA / BNDES / Rede Bancária",
        "entidade_distinta": "mapa_pronamp",
        "ambito": "nacional",
        "municipios_elegiveis": list(_ALL_139_MUN_LABEL),
        "regioes": list(_ALL_TO_REGIONS),
        "url_oficial": PLANO_SAFRA_MAPA_INOVADOR_URL_DEFAULT,
        "url_fallback_gov_br": PLANO_SAFRA_MAPA_URL_DEFAULT,
        "http_status_auditoria": "200 (gov.br/agricultura)",
        "publico_alvo": "Médios produtores rurais enquadrados nos critérios de renda bruta do Pronamp/MCR.",
        "dotacao_confirmada_rs": 72_600_000_000.0,
        "teto_operacao_rs": None,
        "contrapartida_minima_pct": 0.0,
        "condicoes_confirmadas": {
            "dotacao_nacional_2026_2027_rs": 72_600_000_000.0,
            "taxa_custeio_aa_pct": 9.0,
            "taxa_investimento_empresarial_min_aa_pct": 8.5,
            "taxa_investimento_empresarial_max_aa_pct": 12.5,
        },
        "prazo_submissao": "Ano Safra 2026/2027",
        "status": "Vigente / Recursos Confirmados (MAPA)",
        "vocacao_tags": [
            "graos_soja_milho",
            "pecuaria_corte_leite",
            "irrigacao_fruticultura",
            "logistica_armazenagem",
            "silvicultura_bioeconomia",
        ],
        "pendencias_verificacao": [],
        "versao_tabela": FOMENTO_TABLE_VERSION,
    },
    {
        "id": "FOM-SAFRA-PROIRRIGA-2627",
        "oportunidade_id": "OPP-SAFRA-PROIRRIGA-014",
        "codigo": "PLANO_SAFRA_2026_2027_PROIRRIGA_EMPRESARIAL",
        "programa": "Plano Safra 2026/2027 — Proirriga, PCA, RenovAgro e Moderfrota",
        "titulo": "Proirriga e Linhas de Investimento Plano Safra 2026/2027 (MAPA)",
        "descricao": (
            "Programas empresariais de investimento do Plano Safra 2026/2027 (R$ 525,1 bi totais, sendo "
            "R$ 140,2 bi para investimento a taxas entre 8,5% e 12,5% a.a.): Proirriga (agricultura irrigada), "
            "PCA (armazenagem e silos), RenovAgro (baixo carbono) e Moderfrota (máquinas agrícolas)."
        ),
        "esfera": "federal",
        "categoria": "Plano Safra 2026/2027 (MDA / MAPA)",
        "tipo_fomento": "credito_reembolsavel",
        "orgao_operador": "MAPA / BNDES / Banco do Brasil / BASA",
        "entidade_distinta": "mapa_investimento",
        "ambito": "nacional",
        "municipios_elegiveis": list(_ALL_139_MUN_LABEL),
        "regioes": list(_ALL_TO_REGIONS),
        "url_oficial": PLANO_SAFRA_MAPA_URL_DEFAULT,
        "url_fallback_gov_br": PLANO_SAFRA_MAPA_INOVADOR_URL_DEFAULT,
        "http_status_auditoria": "200 (gov.br/agricultura)",
        "publico_alvo": "Produtores rurais e cooperativas (irrigação, armazenagem, baixo carbono e maquinário).",
        "dotacao_confirmada_rs": 140_200_000_000.0,
        "teto_operacao_rs": None,
        "contrapartida_minima_pct": 0.0,
        "condicoes_confirmadas": {
            "plano_safra_empresarial_total_2026_2027_rs": 525_100_000_000.0,
            "envelope_investimento_2026_2027_rs": 140_200_000_000.0,
            "envelope_custeio_comercializacao_2026_2027_rs": 384_900_000_000.0,
            "taxa_investimento_min_aa_pct": 8.5,
            "taxa_investimento_max_aa_pct": 12.5,
            "subprogramas": ["Proirriga", "PCA", "RenovAgro", "Moderfrota", "Inovagro"],
        },
        "prazo_submissao": "Ano Safra 2026/2027",
        "status": "Vigente / Envelope de Investimento Confirmado (MAPA)",
        "vocacao_tags": [
            "graos_soja_milho",
            "irrigacao_fruticultura",
            "logistica_armazenagem",
            "silvicultura_bioeconomia",
            "pecuaria_corte_leite",
        ],
        "pendencias_verificacao": ["PEND-SAFRA-PRONAF-SUBLINHAS"],
        "versao_tabela": FOMENTO_TABLE_VERSION,
    },
    {
        "id": "FOM-FINEP-INOVACRED",
        "oportunidade_id": "OPP-FINEP-INOVACRED-015",
        "codigo": "FINEP_INOVACRED",
        "programa": "FINEP Inovacred (Crédito Operado por Agentes)",
        "titulo": "FINEP Inovacred — Crédito para Inovação Operado por Agentes Credenciados",
        "descricao": (
            "Financiamento FINEP descentralizado por agentes regionais para projetos de inovação em produtos, "
            "processos ou serviços: teto de até R$ 30 milhões por operação, prazo de até 60 meses, participação "
            "de até 100% para produtores rurais e cooperativas e taxas a partir de TR + 5,560% a.a."
        ),
        "esfera": "federal",
        "categoria": "FINEP Inovação (Crédito / Subvenção)",
        "tipo_fomento": "credito_reembolsavel",
        "orgao_operador": "FINEP / Agentes Financeiros Credenciados (BASA, BNDES/bancos regionais)",
        "entidade_distinta": "finep_inovacred",
        "ambito": "nacional",
        "municipios_elegiveis": list(_ALL_139_MUN_LABEL),
        "regioes": list(_ALL_TO_REGIONS),
        "url_oficial": FINEP_CREDITO_URL_DEFAULT,
        "url_fallback_gov_br": FINEP_CREDITO_URL_DEFAULT,
        "http_status_auditoria": "200 (finep.gov.br)",
        "publico_alvo": "Micro, pequenas, médias e grandes empresas; produtores rurais e cooperativas.",
        "dotacao_confirmada_rs": None,
        "teto_operacao_rs": 30_000_000.0,
        "contrapartida_minima_pct": 0.0,
        "condicoes_confirmadas": {
            "teto_operacao_rs": 30_000_000.0,
            "taxa_referencia_empresas": "TR + até 5,560% a.a. (ou até TR + 7,120% a.a.)",
            "prazo_max_meses": 60,
            "participacao_max_rural_coop_pct": 100.0,
        },
        "prazo_submissao": "Fluxo contínuo via agentes repassadores",
        "status": "Condições Ativas (FINEP HTTP 200)",
        "vocacao_tags": [
            "agroindustria_alimentos",
            "industria_servicos_urbanos",
            "silvicultura_bioeconomia",
            "energia_solar_renovavel",
        ],
        "pendencias_verificacao": [],
        "versao_tabela": FOMENTO_TABLE_VERSION,
    },
    {
        "id": "FOM-FINEP-NAOREEMB",
        "oportunidade_id": "OPP-FINEP-NAO-REEMB-016",
        "codigo": "FINEP_CENTELHA_TECNOVA",
        "programa": "FINEP Centelha / Tecnova / Pró Amazônia Empreende",
        "titulo": "FINEP Não Reembolsável — Centelha III, Tecnova e Pró Amazônia Empreende",
        "descricao": (
            "Subvenção econômica operada em parceria com FAPs estaduais (no Tocantins, via FAPT-TO). "
            "Os tetos por projeto variam conforme cada chamada estadual; chamada estadual no TO aguarda "
            "confirmação de edital FAPT-TO."
        ),
        "esfera": "federal",
        "categoria": "FINEP Inovação (Crédito / Subvenção)",
        "tipo_fomento": "subvencao_nao_reembolsavel",
        "orgao_operador": "FINEP / FAPT-TO (Parceira Estadual)",
        "entidade_distinta": "finep_nao_reembolsavel",
        "ambito": "estadual_139",
        "municipios_elegiveis": list(_ALL_139_MUN_LABEL),
        "regioes": list(_ALL_TO_REGIONS),
        "url_oficial": FINEP_NAO_REEMB_URL_DEFAULT,
        "url_fallback_gov_br": FINEP_NAO_REEMB_URL_DEFAULT,
        "http_status_auditoria": "200 (finep.gov.br) / timeout (to.gov.br/fapt)",
        "publico_alvo": "Startups e MPEs inovadoras (Centelha III, Tecnova, Pró Amazônia Empreende).",
        "dotacao_confirmada_rs": None,
        "teto_operacao_rs": None,
        "contrapartida_minima_pct": 0.0,
        "condicoes_confirmadas": {
            "modalidades": ["Centelha III", "Tecnova", "Pró Amazônia Empreende"],
            "parceiro_estadual_to": "FAPT-TO (não confundir com FAPTO)",
        },
        "prazo_submissao": "Conforme abertura de editais estaduais (FAPT-TO)",
        "status": "Ativo na FINEP · chamada TO com pendência FAPT-TO",
        "vocacao_tags": [
            "agroindustria_alimentos",
            "industria_servicos_urbanos",
            "silvicultura_bioeconomia",
            "energia_solar_renovavel",
        ],
        "pendencias_verificacao": ["PEND-FAPT-TO-2026"],
        "versao_tabela": FOMENTO_TABLE_VERSION,
    },
    {
        "id": "FOM-BNDES-FINAME",
        "oportunidade_id": "OPP-BNDES-FINAME-017",
        "codigo": "BNDES_FINAME",
        "programa": "BNDES Finame (Máquinas e Equipamentos CFI)",
        "titulo": "BNDES Finame — Aquisição de Máquinas, Equipamentos e Sistemas Industriais (CFI)",
        "descricao": (
            "Financiamento via rede credenciada (BASA, Banco do Brasil, Caixa) para aquisição de máquinas, "
            "equipamentos, caminhões e sistemas industriais cadastrados no CFI BNDES: até 100% do bem, capital "
            "de giro associado até 30%, prazo até 60 meses (carência até 6m), IOF 0% e taxa TLP/TMS + spread."
        ),
        "esfera": "federal",
        "categoria": "BNDES Finame / Investimento",
        "tipo_fomento": "credito_reembolsavel",
        "orgao_operador": "BNDES / Agentes Credenciados (BASA, BB, CEF)",
        "entidade_distinta": "bndes_finame",
        "ambito": "nacional",
        "municipios_elegiveis": list(_ALL_139_MUN_LABEL),
        "regioes": list(_ALL_TO_REGIONS),
        "url_oficial": BNDES_PORTAL_URL_DEFAULT,
        "url_fallback_gov_br": BNDES_PORTAL_URL_DEFAULT,
        "http_status_auditoria": "200 (bndes.gov.br)",
        "publico_alvo": "Empresas de todos os portes, produtores rurais e entes públicos (itens credenciados CFI).",
        "dotacao_confirmada_rs": None,
        "teto_operacao_rs": None,
        "contrapartida_minima_pct": 0.0,
        "condicoes_confirmadas": {
            "participacao_max_bem_cfi_pct": 100.0,
            "capital_giro_associado_max_pct": 30.0,
            "prazo_max_meses": 60,
            "carencia_max_meses": 6,
            "iof_pct": 0.0,
            "linha_mais_mobilidade_teto_rs": 50_000_000.0,
            "nota_finem": "Tetos diretos 2026 do BNDES Finem pendentes de verificação.",
        },
        "prazo_submissao": "Contínuo via agentes financeiros credenciados",
        "status": "Disponível via Agentes (BASA / BB / CEF)",
        "vocacao_tags": [
            "agroindustria_alimentos",
            "logistica_armazenagem",
            "industria_servicos_urbanos",
            "energia_solar_renovavel",
            "graos_soja_milho",
        ],
        "pendencias_verificacao": ["PEND-BNDES-FINEM-2026"],
        "versao_tabela": FOMENTO_TABLE_VERSION,
    },
    {
        "id": "FOM-CEF-FINISA",
        "oportunidade_id": "OPP-CEF-FINISA-018",
        "codigo": "CEF_FINISA",
        "programa": "CEF FINISA (Financiamento à Infraestrutura e ao Saneamento)",
        "titulo": "CAIXA FINISA — Crédito para Prefeituras Municipais (Infraestrutura, Mobilidade e Energia)",
        "descricao": (
            "Linha de crédito da Caixa Econômica Federal para Prefeituras dos 139 municípios do TO e Governo Estadual "
            "investirem em infraestrutura urbana, viária, mobilidade, energia e saneamento. Sem teto fixo único: "
            "o limite contratável depende da Capacidade de Pagamento (CAPAG/STN) e da LRF."
        ),
        "esfera": "federal",
        "categoria": "CEF FINISA (Crédito Municipal)",
        "tipo_fomento": "credito_reembolsavel",
        "orgao_operador": "Caixa Econômica Federal (CAIXA)",
        "entidade_distinta": "cef_finisa",
        "ambito": "estadual_139",
        "municipios_elegiveis": list(_ALL_139_MUN_LABEL),
        "regioes": list(_ALL_TO_REGIONS),
        "url_oficial": CEF_FINISA_URL_DEFAULT,
        "url_fallback_gov_br": None,
        "http_status_auditoria": "302 (caixa.gov.br — confirmar URL final)",
        "publico_alvo": "Prefeituras Municipais (139 municípios do Tocantins) e Governo do Estado.",
        "dotacao_confirmada_rs": None,
        "teto_operacao_rs": None,
        "contrapartida_minima_pct": 0.0,
        "condicoes_confirmadas": {
            "regra_limite": "Condicionado à CAPAG/STN e aos limites da Lei de Responsabilidade Fiscal (LRF)",
            "diferencial": "Condições diferenciadas para municípios com Selo CAIXA Gestão Sustentável",
        },
        "prazo_submissao": "Contínuo junto à GIGOV / CAIXA",
        "status": "Ativo · confirmar URL final FINISA Verde (HTTP 302)",
        "vocacao_tags": [
            "logistica_armazenagem",
            "industria_servicos_urbanos",
            "turismo_ecoturismo",
        ],
        "pendencias_verificacao": ["PEND-CEF-FINISA"],
        "versao_tabela": FOMENTO_TABLE_VERSION,
    },
    {
        "id": "FOM-SUDAM-FDA",
        "oportunidade_id": "OPP-SUDAM-FDA-019",
        "codigo": "SUDAM_FDA",
        "programa": "SUDAM — FDA (Fundo de Desenvolvimento da Amazônia)",
        "titulo": "SUDAM FDA — Financiamento de Projetos Estruturantes e Infraestrutura na Amazônia Legal",
        "descricao": (
            "Fundo gerido pela SUDAM (operado via BASA, BB e Caixa) para projetos estruturantes e de infraestrutura "
            "nos municípios do Tocantins (Amazônia Legal). Orçamento FDA 2026 não confirmado em documento oficial "
            "HTTP 200 (registrado como pendência — sem número fixo)."
        ),
        "esfera": "federal",
        "categoria": "SUDAM (FDA e Incentivos IRPJ)",
        "tipo_fomento": "credito_reembolsavel",
        "orgao_operador": "SUDAM / BASA / Banco do Brasil / Caixa",
        "entidade_distinta": "sudam_fda",
        "ambito": "regional_norte_139",
        "municipios_elegiveis": list(_ALL_139_MUN_LABEL),
        "regioes": list(_ALL_TO_REGIONS),
        "url_oficial": SUDAM_FDA_URL_DEFAULT,
        "url_fallback_gov_br": SUDAM_FDA_URL_DEFAULT,
        "http_status_auditoria": "200 (gov.br/sudam)",
        "publico_alvo": "Pessoas jurídicas com projetos estruturantes/infraestrutura na Amazônia Legal (TO).",
        "dotacao_confirmada_rs": None,
        "teto_operacao_rs": None,
        "contrapartida_minima_pct": 0.0,
        "condicoes_confirmadas": {
            "base_legal": "MP nº 2.157-5/2001 / Res. CONDEL/SUDAM",
            "nota_orcamento_2026": "Orçamento FDA 2026 [NÃO CONFIRMADO EM FONTE OFICIAL HTTP 200].",
        },
        "prazo_submissao": "Fluxo de consulta prévia SUDAM / agente operador",
        "status": "Ativo na SUDAM · orçamento 2026 pendente de confirmação oficial",
        "vocacao_tags": [
            "agroindustria_alimentos",
            "logistica_armazenagem",
            "energia_solar_renovavel",
            "industria_servicos_urbanos",
        ],
        "pendencias_verificacao": ["PEND-SUDAM-FDA-2026"],
        "versao_tabela": FOMENTO_TABLE_VERSION,
    },
    {
        "id": "FOM-SUDAM-IRPJ",
        "oportunidade_id": "OPP-SUDAM-IRPJ-020",
        "codigo": "SUDAM_INCENTIVO_IRPJ",
        "programa": "SUDAM — Incentivos Fiscais (Redução de 75% do IRPJ)",
        "titulo": "SUDAM Incentivos Fiscais — Redução de 75% e Reinvestimento de 30% do IRPJ (Lucro Real)",
        "descricao": (
            "Incentivo fiscal federal administrado pela SUDAM para empreendimentos em setores prioritários na Amazônia Legal "
            "(Decreto nº 4.212/2002, Lei nº 9.532/1997, Res. Condel/Sudam nº 136/2025): redução fixa de 75% do IRPJ "
            "e reinvestimento de 30% do IRPJ (exclusivo para empresas tributadas pelo Lucro Real)."
        ),
        "esfera": "federal",
        "categoria": "SUDAM (FDA e Incentivos IRPJ)",
        "tipo_fomento": "incentivo_fiscal",
        "orgao_operador": "SUDAM / Receita Federal do Brasil",
        "entidade_distinta": "sudam_irpj",
        "ambito": "regional_norte_139",
        "municipios_elegiveis": list(_ALL_139_MUN_LABEL),
        "regioes": list(_ALL_TO_REGIONS),
        "url_oficial": SUDAM_INCENTIVOS_URL_DEFAULT,
        "url_fallback_gov_br": SUDAM_INCENTIVOS_URL_DEFAULT,
        "http_status_auditoria": "200 (gov.br/sudam)",
        "publico_alvo": "Empresas tributadas pelo Lucro Real em setores prioritários no Tocantins (Amazônia Legal).",
        "dotacao_confirmada_rs": None,
        "teto_operacao_rs": None,
        "contrapartida_minima_pct": 0.0,
        "condicoes_confirmadas": {
            "reducao_fixa_irpj_pct": 75.0,
            "reinvestimento_irpj_pct": 30.0,
            "exige_lucro_real": True,
            "fonte_confirmacao": "Relatório de Gestão SUDAM 2025 / gov.br/sudam",
        },
        "prazo_submissao": "Fluxo contínuo via Sistema de Pleitos SUDAM",
        "status": "Vigente (Benefício Tributário Confirmado — Lucro Real)",
        "vocacao_tags": [
            "agroindustria_alimentos",
            "logistica_armazenagem",
            "energia_solar_renovavel",
            "industria_servicos_urbanos",
        ],
        "pendencias_verificacao": [],
        "versao_tabela": FOMENTO_TABLE_VERSION,
    },
    {
        "id": "FOM-SISTEMAS-SENAR",
        "oportunidade_id": "OPP-SISTEMAS-SENAR-021",
        "codigo": "SISTEMA_S_SENAR_TO",
        "programa": "Sistema S — SENAR-TO (ATeG e Capacitação Rural)",
        "titulo": "SENAR-TO / FAET — Assistência Técnica e Gerencial (ATeG) e Formação Rural",
        "descricao": (
            "Fomento não financeiro do Sistema FAET/SENAR-TO para produtores e trabalhadores rurais: cursos técnicos, "
            "Senar Play e ATeG. Uso restrito a capacitação/assistência técnica (nunca como referência de preço de mercado). "
            "Cotas municipais e orçamento 2026 pendentes de confirmação."
        ),
        "esfera": "paraestatal",
        "categoria": "Sistema S (Capacitação e ATeG)",
        "tipo_fomento": "capacitacao_nao_financeira",
        "orgao_operador": "Sistema FAET / SENAR-TO",
        "entidade_distinta": "sistema_s_senar",
        "ambito": "estadual_139",
        "municipios_elegiveis": list(_ALL_139_MUN_LABEL),
        "regioes": list(_ALL_TO_REGIONS),
        "url_oficial": SISTEMA_S_SENAR_URL_DEFAULT,
        "url_fallback_gov_br": None,
        "http_status_auditoria": "200 (sistemafaetsenar.org.br)",
        "publico_alvo": "Produtores rurais, trabalhadores rurais e agropecuaristas dos 139 municípios do TO.",
        "dotacao_confirmada_rs": None,
        "teto_operacao_rs": None,
        "contrapartida_minima_pct": 0.0,
        "condicoes_confirmadas": {
            "fomento_nao_financeiro": True,
            "uso_como_preco_mercado": False,
            "modalidades": ["ATeG", "Formação Profissional Rural", "Senar Play EAD"],
        },
        "prazo_submissao": "Calendário contínuo via sindicatos rurais e portal SENAR-TO",
        "status": "Ativo (Capacitação) · cotas municipais pendentes",
        "vocacao_tags": [
            "graos_soja_milho",
            "pecuaria_corte_leite",
            "piscicultura_pesca",
            "irrigacao_fruticultura",
        ],
        "pendencias_verificacao": ["PEND-SISTEMA-S-2026"],
        "versao_tabela": FOMENTO_TABLE_VERSION,
    },
    {
        "id": "FOM-SISTEMAS-SENAI",
        "oportunidade_id": "OPP-SISTEMAS-SENAI-022",
        "codigo": "SISTEMA_S_SENAI_TO",
        "programa": "Sistema S — SENAI-TO (Educação Técnica e Inovação Industrial)",
        "titulo": "SENAI-TO / FIETO — Qualificação Industrial, Metrologia e Brasil Mais Produtivo",
        "descricao": (
            "Fomento não financeiro do SENAI Tocantins para indústrias, agroindústrias e trabalhadores industriais "
            "(qualificação técnica, consultoria de produtividade e inovação). Orçamento e cotas estaduais 2026 pendentes."
        ),
        "esfera": "paraestatal",
        "categoria": "Sistema S (Capacitação e ATeG)",
        "tipo_fomento": "capacitacao_nao_financeira",
        "orgao_operador": "Sistema FIETO / SENAI-TO",
        "entidade_distinta": "sistema_s_senai",
        "ambito": "estadual_139",
        "municipios_elegiveis": list(_ALL_139_MUN_LABEL),
        "regioes": list(_ALL_TO_REGIONS),
        "url_oficial": SISTEMA_S_SENAI_URL_DEFAULT,
        "url_fallback_gov_br": None,
        "http_status_auditoria": "200 (senai-to.com.br)",
        "publico_alvo": "Indústrias, agroindústrias e trabalhadores industriais no Tocantins.",
        "dotacao_confirmada_rs": None,
        "teto_operacao_rs": None,
        "contrapartida_minima_pct": 0.0,
        "condicoes_confirmadas": {
            "fomento_nao_financeiro": True,
            "uso_como_preco_mercado": False,
            "programas": ["Educação Técnica", "Brasil Mais Produtivo", "Serviços Tecnológicos"],
        },
        "prazo_submissao": "Fluxo contínuo SENAI-TO",
        "status": "Ativo (Capacitação / Inovação) · cotas 2026 pendentes",
        "vocacao_tags": [
            "agroindustria_alimentos",
            "industria_servicos_urbanos",
        ],
        "pendencias_verificacao": ["PEND-SISTEMA-S-2026"],
        "versao_tabela": FOMENTO_TABLE_VERSION,
    },
    {
        "id": "FOM-SISTEMAS-SENAC",
        "oportunidade_id": "OPP-SISTEMAS-SENAC-023",
        "codigo": "SISTEMA_S_SENAC_TO",
        "programa": "Sistema S — SENAC-TO (Comércio, Turismo e Programa Senac de Gratuidade)",
        "titulo": "SENAC-TO / Fecomércio — Capacitação em Turismo, Comércio, Serviços e PSG",
        "descricao": (
            "Fomento não financeiro do SENAC Tocantins para comércio, serviços e turismo, incluindo o "
            "Programa Senac de Gratuidade (PSG) com mais de 500 vagas gratuitas confirmadas para nov–dez/2026."
        ),
        "esfera": "paraestatal",
        "categoria": "Sistema S (Capacitação e ATeG)",
        "tipo_fomento": "capacitacao_nao_financeira",
        "orgao_operador": "Sistema Fecomércio / SENAC-TO",
        "entidade_distinta": "sistema_s_senac",
        "ambito": "estadual_139",
        "municipios_elegiveis": list(_ALL_139_MUN_LABEL),
        "regioes": list(_ALL_TO_REGIONS),
        "url_oficial": SISTEMA_S_SENAC_URL_DEFAULT,
        "url_fallback_gov_br": None,
        "http_status_auditoria": "200 (to.senac.br)",
        "publico_alvo": "Empreendedores e trabalhadores do comércio, serviços e turismo no Tocantins.",
        "dotacao_confirmada_rs": None,
        "teto_operacao_rs": None,
        "contrapartida_minima_pct": 0.0,
        "condicoes_confirmadas": {
            "fomento_nao_financeiro": True,
            "uso_como_preco_mercado": False,
            "vagas_gratuitas_psg_confirmadas": 500,
            "periodo_vagas": "nov–dez/2026",
        },
        "prazo_submissao": "Calendário PSG / SENAC-TO",
        "status": "Ativo (+500 vagas gratuitas PSG confirmadas)",
        "vocacao_tags": [
            "turismo_ecoturismo",
            "industria_servicos_urbanos",
        ],
        "pendencias_verificacao": [],
        "versao_tabela": FOMENTO_TABLE_VERSION,
    },
]


def _validate_static_table() -> None:
    """Invariante de carregamento: todas as vocacao_tags na tabela são da taxonomia fechada."""
    for prog in FOMENTO_PROGRAMS_TABLE:
        tags = prog.get("vocacao_tags") or []
        invalid = set(tags) - territorial.VALID_VOCACAO_TAGS
        if invalid:
            raise ValueError(f"Programa {prog.get('id')} possui vocacao_tags inválidas: {sorted(invalid)}")


_validate_static_table()


def list_fomento_programs(
    vocacao_tag: Optional[str] = None,
    tipo_fomento: Optional[str] = None,
    esfera: Optional[str] = None,
) -> list[dict[str, Any]]:
    """Lista a tabela estática versionada de fontes de fomento com filtros opcionais."""
    items = [dict(p) for p in FOMENTO_PROGRAMS_TABLE]
    if vocacao_tag and vocacao_tag.strip():
        t_clean = vocacao_tag.strip().lower()
        items = [p for p in items if t_clean in (p.get("vocacao_tags") or [])]
    if tipo_fomento and tipo_fomento.strip():
        tf_clean = tipo_fomento.strip().lower()
        items = [p for p in items if (p.get("tipo_fomento") or "").lower() == tf_clean]
    if esfera and esfera.strip():
        es_clean = esfera.strip().lower()
        items = [p for p in items if (p.get("esfera") or "").lower() == es_clean]
    return items


def get_fapto_vs_fapt_to() -> dict[str, Any]:
    """Retorna a separação institucional explícita entre FAPTO e FAPT-TO (Spec §5.2)."""
    by_id = {p["id"]: p for p in FOMENTO_PROGRAMS_TABLE}
    fapto = dict(by_id["FOM-FAPTO-01"])
    fapt_to = dict(by_id["FOM-FAPT-TO-01"])
    return {
        "distintas": True,
        "fapto": fapto,
        "fapt_to": fapt_to,
        "regra_distincao": (
            "FAPTO é a fundação de apoio privado-pública vinculada a UFT/Unitins/IFTO "
            "(pesquisa, extensão, bolsistas e INOVAFAPTO); FAPT-TO é a Fundação de Amparo "
            "à Pesquisa do Estado do Tocantins (FAP estadual, editais Centelha III/Tecnova)."
        ),
    }


def to_opportunity_records() -> list[dict[str, Any]]:
    """Converte a tabela versionada de fomento para o schema padrão de oportunidades."""
    records: list[dict[str, Any]] = []
    for p in FOMENTO_PROGRAMS_TABLE:
        dot = p.get("dotacao_confirmada_rs")
        teto_op = p.get("teto_operacao_rs")
        detalhes: dict[str, Any] = {
            "codigo_programa": p["codigo"],
            "tipo_fomento": p["tipo_fomento"],
            "esfera": p["esfera"],
            "entidade_distinta": p["entidade_distinta"],
            "publico_alvo": p["publico_alvo"],
            "condicoes_confirmadas": dict(p["condicoes_confirmadas"]),
            "versao_tabela": p["versao_tabela"],
        }
        if teto_op is not None:
            detalhes["teto_operacao_rs"] = teto_op
        if p.get("url_fallback_gov_br"):
            detalhes["url_fallback_gov_br"] = p["url_fallback_gov_br"]
        if p.get("pendencias_verificacao"):
            detalhes["pendencias_verificacao"] = list(p["pendencias_verificacao"])
        records.append(
            {
                "id": p["oportunidade_id"],
                "categoria": p["categoria"],
                "fonte": f"Tabela Versionada Fomento {p['versao_tabela']} ({p['orgao_operador']})",
                "orgao_concessor": p["orgao_operador"],
                "titulo": p["titulo"],
                "descricao": p["descricao"],
                "municipios_elegiveis": list(p["municipios_elegiveis"]),
                "regioes": list(p["regioes"]),
                "valor_global": dot,
                "contrapartida_minima_pct": float(p.get("contrapartida_minima_pct") or 0.0),
                "prazo_submissao": p["prazo_submissao"],
                "status": p["status"],
                "link_oficial": p["url_oficial"],
                "vocacao_tags": list(p["vocacao_tags"]),
                "tipo_fomento": p["tipo_fomento"],
                "entidade_distinta": p["entidade_distinta"],
                "pendencias_verificacao": list(p.get("pendencias_verificacao") or []),
                "dados_parciais": dot is None,
                "cobertura": "snapshot",
                "detalhes": detalhes,
            }
        )
    return records


# ==============================================================================
# ROTEAMENTO POR VOCAÇÃO (vocacao_tags)
# ==============================================================================

_TEXT_TO_VOCACAO_RULES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("graos_soja_milho", re.compile(r"\b(soja|milho|graos|arroz|sorgo|matopiba|safra|moderfrota)\b")),
    ("pecuaria_corte_leite", re.compile(r"\b(pecuari|bovin|gado|leite|laticin|frigorif|charque|carne|corte)\b")),
    ("piscicultura_pesca", re.compile(r"\b(piscicult|aquicult|pesca|peixe|tambaqui|tilapia|tanques-rede)\b")),
    ("agroindustria_alimentos", re.compile(r"\b(agroindustr|beneficiamento|alimento|farinha|frigorif|laticin|processamento)\b")),
    ("irrigacao_fruticultura", re.compile(r"\b(irrigac|irrigad|proirriga|fruticult|frutas|abacaxi|melancia)\b")),
    ("silvicultura_bioeconomia", re.compile(r"\b(silvicult|florest|bioeconom|renovagro|extrativ|agroecolog|biodiversidade)\b")),
    ("energia_solar_renovavel", re.compile(r"\b(solar|fotovoltaic|biogas|energia renovavel|bioenergia|biomassa)\b")),
    ("logistica_armazenagem", re.compile(r"\b(logistic|armazen|silo|pca\b|estradas|rodovi|ferrovi|ponte|portu)\b")),
    ("turismo_ecoturismo", re.compile(r"\b(turism|ecoturism|prosperar|hotel|jalapao|cantao|bananal)\b")),
    ("industria_servicos_urbanos", re.compile(r"\b(proindustria|inovac|industrial|senai|senac|finisa|urbana|startup|tecnolog|fapto|fapt-to|finep)\b")),
)


def _norm_ascii(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", str(text or "").lower())
    return "".join(c for c in nfkd if not unicodedata.combining(c))


def infer_vocacao_tags_from_text(*parts: Optional[str]) -> list[str]:
    """Infere tags da taxonomia fechada a partir de texto livre (determinístico)."""
    joined = _norm_ascii(" ".join(str(p or "") for p in parts))
    if not joined.strip():
        return []
    return [tag for tag, rx in _TEXT_TO_VOCACAO_RULES if rx.search(joined)]


def route_fomento_by_vocacao(
    vocacao_tags: list[str],
    *,
    include_capacitacao: bool = True,
) -> list[dict[str, Any]]:
    """Ordena e filtra os programas de fomento conforme ``vocacao_tags``.

    Retorna apenas programas que possuem interseção com ``vocacao_tags`` (quando
    fornecidas) ordenados por maior sobreposição (``score_vocacao``), separando
    claramente linhas financeiras, incentivos e capacitação Sistema S.
    """
    clean_tags = [
        t.strip().lower()
        for t in (vocacao_tags or [])
        if isinstance(t, str) and t.strip().lower() in territorial.VALID_VOCACAO_TAGS
    ]
    tag_set = set(clean_tags)

    routed: list[tuple[int, int, dict[str, Any]]] = []
    for prog in FOMENTO_PROGRAMS_TABLE:
        if not include_capacitacao and prog["tipo_fomento"] == "capacitacao_nao_financeira":
            continue
        p_tags = list(prog.get("vocacao_tags") or [])
        matched = [t for t in p_tags if t in tag_set] if tag_set else []
        if tag_set and not matched:
            continue
        rec = dict(prog)
        rec["vocacao_match"] = matched
        rec["score_vocacao"] = len(matched)
        # Prioriza crédito/subvenção/incentivo sobre capacitação em empate
        prio = 1 if prog["tipo_fomento"] != "capacitacao_nao_financeira" else 0
        routed.append((len(matched), prio, rec))

    routed.sort(key=lambda item: (item[0], item[1], item[2]["dotacao_confirmada_rs"] or 0.0), reverse=True)
    return [item[2] for item in routed]


# ==============================================================================
# COLETORES RESILIENTES + FALLBACK GOV.BR (CACHE 24H)
# ==============================================================================

_fomento_collect_cache: dict[str, Any] = {
    "expires_at": 0.0,
    "payload": None,
}


def _agora_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _extract_html_title(body: str) -> Optional[str]:
    if not body:
        return None
    m = re.search(r"<title[^>]*>(.*?)</title>", body, flags=re.IGNORECASE | re.DOTALL)
    if not m:
        return None
    clean = unescape(re.sub(r"\s+", " ", m.group(1))).strip()
    return clean[:180] or None


def _probe_url(
    url: str,
    *,
    timeout: float = FETCH_TIMEOUT_SECONDS,
    retries: int = FETCH_RETRIES,
) -> dict[str, Any]:
    """Executa GET HTTP resiliente retornando metadados sem nunca levantar exceção."""
    last_err: Optional[str] = None
    for _ in range(retries + 1):
        try:
            resp = httpx.get(url, timeout=timeout, follow_redirects=True)
            status = int(resp.status_code)
            if 200 <= status < 300:
                return {
                    "ok": True,
                    "http_status": status,
                    "final_url": str(resp.url),
                    "titulo_pagina": _extract_html_title(resp.text[:32768]),
                    "erro": None,
                }
            last_err = f"HTTP {status}"
        except Exception as exc:  # noqa: BLE001 - falha de portal gov/estadual nunca derruba API
            last_err = str(exc) or exc.__class__.__name__
    return {
        "ok": False,
        "http_status": None,
        "final_url": url,
        "titulo_pagina": None,
        "erro": last_err or "falha de rede",
    }


def _coletor_specs() -> list[dict[str, Any]]:
    """Lista de coletores configuráveis por env com fallback gov.br quando aplicável."""
    return [
        {
            "key": "fno_basa",
            "programa_id": "FOM-FNO-AF-2026",
            "url_primaria": os.environ.get("FNO_BASA_URL", "").strip() or FNO_BASA_URL_DEFAULT,
            "url_fallback_gov_br": os.environ.get("FNO_GOV_BR_FALLBACK_URL", "").strip() or FNO_MIDR_AF_URL_DEFAULT,
        },
        {
            "key": "fapto",
            "programa_id": "FOM-FAPTO-01",
            "url_primaria": os.environ.get("FAPTO_EDITAIS_URL", "").strip() or FAPTO_EDITAIS_URL_DEFAULT,
            "url_fallback_gov_br": None,
        },
        {
            "key": "fapt_to",
            "programa_id": "FOM-FAPT-TO-01",
            "url_primaria": os.environ.get("FAPT_TO_URL", "").strip() or FAPT_TO_URL_DEFAULT,
            "url_fallback_gov_br": os.environ.get("FINEP_NAO_REEMB_URL", "").strip() or FINEP_NAO_REEMB_URL_DEFAULT,
        },
        {
            "key": "plano_safra_mda_pronaf",
            "programa_id": "FOM-SAFRA-PRONAF-2627",
            "url_primaria": os.environ.get("PLANO_SAFRA_MDA_URL", "").strip() or PLANO_SAFRA_MDA_URL_DEFAULT,
            "url_fallback_gov_br": None,
        },
        {
            "key": "plano_safra_mapa",
            "programa_id": "FOM-SAFRA-PROIRRIGA-2627",
            "url_primaria": os.environ.get("PLANO_SAFRA_MAPA_URL", "").strip() or PLANO_SAFRA_MAPA_URL_DEFAULT,
            "url_fallback_gov_br": PLANO_SAFRA_MAPA_INOVADOR_URL_DEFAULT,
        },
        {
            "key": "finep_inovacred",
            "programa_id": "FOM-FINEP-INOVACRED",
            "url_primaria": os.environ.get("FINEP_CREDITO_URL", "").strip() or FINEP_CREDITO_URL_DEFAULT,
            "url_fallback_gov_br": None,
        },
        {
            "key": "finep_nao_reembolsavel",
            "programa_id": "FOM-FINEP-NAOREEMB",
            "url_primaria": os.environ.get("FINEP_NAO_REEMB_URL", "").strip() or FINEP_NAO_REEMB_URL_DEFAULT,
            "url_fallback_gov_br": None,
        },
        {
            "key": "bndes_finame",
            "programa_id": "FOM-BNDES-FINAME",
            "url_primaria": os.environ.get("BNDES_PORTAL_URL", "").strip() or BNDES_PORTAL_URL_DEFAULT,
            "url_fallback_gov_br": None,
        },
        {
            "key": "cef_finisa",
            "programa_id": "FOM-CEF-FINISA",
            "url_primaria": os.environ.get("CEF_FINISA_URL", "").strip() or CEF_FINISA_URL_DEFAULT,
            "url_fallback_gov_br": None,
        },
        {
            "key": "sudam_fda",
            "programa_id": "FOM-SUDAM-FDA",
            "url_primaria": os.environ.get("SUDAM_FDA_URL", "").strip() or SUDAM_FDA_URL_DEFAULT,
            "url_fallback_gov_br": SUDAM_INCENTIVOS_URL_DEFAULT,
        },
        {
            "key": "sudam_incentivos",
            "programa_id": "FOM-SUDAM-IRPJ",
            "url_primaria": os.environ.get("SUDAM_INCENTIVOS_URL", "").strip() or SUDAM_INCENTIVOS_URL_DEFAULT,
            "url_fallback_gov_br": None,
        },
        {
            "key": "sistema_s_senar",
            "programa_id": "FOM-SISTEMAS-SENAR",
            "url_primaria": os.environ.get("SISTEMA_S_SENAR_URL", "").strip() or SISTEMA_S_SENAR_URL_DEFAULT,
            "url_fallback_gov_br": None,
        },
        {
            "key": "sistema_s_senai",
            "programa_id": "FOM-SISTEMAS-SENAI",
            "url_primaria": os.environ.get("SISTEMA_S_SENAI_URL", "").strip() or SISTEMA_S_SENAI_URL_DEFAULT,
            "url_fallback_gov_br": None,
        },
        {
            "key": "sistema_s_senac",
            "programa_id": "FOM-SISTEMAS-SENAC",
            "url_primaria": os.environ.get("SISTEMA_S_SENAC_URL", "").strip() or SISTEMA_S_SENAC_URL_DEFAULT,
            "url_fallback_gov_br": None,
        },
    ]


def _collect_single_source(spec: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    ts = _agora_iso()
    primary = _probe_url(spec["url_primaria"])
    if primary["ok"]:
        return spec["key"], {
            "programa_id": spec["programa_id"],
            "status": "ok",
            "disponivel": True,
            "fallback_usado": False,
            "url_utilizada": primary["final_url"],
            "http_status": primary["http_status"],
            "titulo_pagina": primary["titulo_pagina"],
            "atualizado_em": ts,
            "erro": None,
        }

    fb_url = spec.get("url_fallback_gov_br")
    if fb_url:
        fb = _probe_url(fb_url)
        if fb["ok"]:
            return spec["key"], {
                "programa_id": spec["programa_id"],
                "status": "ok_fallback_gov_br",
                "disponivel": True,
                "fallback_usado": True,
                "url_primaria_erro": primary["erro"],
                "url_utilizada": fb["final_url"],
                "http_status": fb["http_status"],
                "titulo_pagina": fb["titulo_pagina"],
                "atualizado_em": ts,
                "erro": None,
            }
        return spec["key"], {
            "programa_id": spec["programa_id"],
            "status": "falha",
            "disponivel": False,
            "fallback_usado": True,
            "url_utilizada": fb_url,
            "http_status": fb["http_status"],
            "titulo_pagina": None,
            "atualizado_em": ts,
            "erro": f"primaria={primary['erro']}; fallback={fb['erro']}",
        }

    return spec["key"], {
        "programa_id": spec["programa_id"],
        "status": "falha",
        "disponivel": False,
        "fallback_usado": False,
        "url_utilizada": spec["url_primaria"],
        "http_status": primary["http_status"],
        "titulo_pagina": None,
        "atualizado_em": ts,
        "erro": primary["erro"],
    }


def collect_fomento_sources(force_refresh: bool = False) -> dict[str, Any]:
    """Executa coletores das fontes de fomento com cache 24h e stale-on-error fallback."""
    now = time.monotonic()
    cached = _fomento_collect_cache.get("payload")
    if not force_refresh and cached is not None and now < _fomento_collect_cache["expires_at"]:
        return cached

    specs = _coletor_specs()
    fontes: dict[str, dict[str, Any]] = {}
    with ThreadPoolExecutor(max_workers=6) as pool:
        for key, res in pool.map(_collect_single_source, specs):
            fontes[key] = res

    disponiveis = sum(1 for f in fontes.values() if f["disponivel"])
    fallbacks = sum(1 for f in fontes.values() if f.get("fallback_usado") and f["disponivel"])

    # Stale-on-error: se TODAS as fontes falharem e houver cache anterior saudável, preserva-o
    if disponiveis == 0 and cached is not None and cached.get("fontes_disponiveis", 0) > 0:
        stale_copy = dict(cached)
        stale_copy["stale_cache"] = True
        stale_copy["atualizado_em_tentativa"] = _agora_iso()
        _fomento_collect_cache["expires_at"] = now + _BCB_ERROR_TTL_S
        return stale_copy

    payload = {
        "versao_tabela": FOMENTO_TABLE_VERSION,
        "modo": "live+snapshot" if disponiveis > 0 else "snapshot_degradado",
        "total_fontes": len(fontes),
        "fontes_disponiveis": disponiveis,
        "fallbacks_gov_br_ativos": fallbacks,
        "stale_cache": False,
        "atualizado_em": _agora_iso(),
        "fontes": fontes,
    }
    ttl = _COLLECT_CACHE_TTL_S if disponiveis > 0 else _BCB_ERROR_TTL_S
    _fomento_collect_cache["payload"] = payload
    _fomento_collect_cache["expires_at"] = now + ttl
    return payload


def get_fomento_collect_status() -> dict[str, Any]:
    """Status atual dos coletores de fomento sem disparar rede em cache frio."""
    cached = _fomento_collect_cache.get("payload")
    if cached is None:
        return {
            "versao_tabela": FOMENTO_TABLE_VERSION,
            "modo": "snapshot",
            "total_fontes": len(_coletor_specs()),
            "fontes_disponiveis": 0,
            "fallbacks_gov_br_ativos": 0,
            "stale_cache": False,
            "atualizado_em": FOMENTO_TABLE_UPDATED_AT,
            "fontes": {},
        }
    return cached


def reset_fomento_collect_cache() -> None:
    _fomento_collect_cache["expires_at"] = 0.0
    _fomento_collect_cache["payload"] = None


# ==============================================================================
# BCB MDCR/SICOR — API ODATA (dadosabertos.bcb.gov.br / olinda.bcb.gov.br)
# ==============================================================================

_bcb_sicor_cache: dict[str, dict[str, Any]] = {}


def _bcb_cache_put(key: str, expires_at: float, payload: dict[str, Any]) -> None:
    if len(_bcb_sicor_cache) >= _BCB_CACHE_MAX:
        now = time.monotonic()
        for k in [k for k, v in _bcb_sicor_cache.items() if v["expires_at"] <= now]:
            _bcb_sicor_cache.pop(k, None)
        if len(_bcb_sicor_cache) >= _BCB_CACHE_MAX:
            oldest = min(_bcb_sicor_cache, key=lambda k: _bcb_sicor_cache[k]["expires_at"])
            _bcb_sicor_cache.pop(oldest, None)
    _bcb_sicor_cache[key] = {"expires_at": expires_at, "payload": payload}


def _safe_finite_float(value: Any) -> float:
    try:
        num = float(value)
    except (TypeError, ValueError):
        return 0.0
    return num if math.isfinite(num) else 0.0


def _odata_get_json(
    url: str,
    *,
    timeout: float = FETCH_TIMEOUT_SECONDS,
    retries: int = FETCH_RETRIES,
) -> tuple[Optional[dict[str, Any]], Optional[str]]:
    """Consulta GET OData JSON com tolerância total a erro/timeout."""
    last_err: Optional[str] = None
    for _ in range(retries + 1):
        try:
            resp = httpx.get(
                url,
                timeout=timeout,
                headers={"Accept": "application/json"},
                follow_redirects=True,
            )
            resp.raise_for_status()
            data = resp.json()
            if isinstance(data, dict) and isinstance(data.get("value"), list):
                return data, None
            if isinstance(data, dict) and data.get("codigo"):
                last_err = f"BCB OData erro {data.get('codigo')}: {data.get('mensagem')}"
            else:
                last_err = "payload OData sem campo 'value'"
        except Exception as exc:  # noqa: BLE001 - falha OData nunca derruba observatório
            last_err = str(exc) or exc.__class__.__name__
    return None, last_err or "indisponivel"


def _resolve_municipio_to(municipio_ou_ibge: str) -> Optional[dict[str, str]]:
    """Resolve nome ou código IBGE (7 dígitos) para {nome, codigo_ibge} canônicos do TO."""
    raw = str(municipio_ou_ibge or "").strip()
    if not raw:
        return None
    digits = re.sub(r"\D", "", raw)
    if len(digits) == 7 and digits.startswith("17"):
        for m in territorial.get_municipalities():
            if str(m.get("codigo_ibge") or "") == digits:
                return {"nome": m["nome"], "codigo_ibge": digits}
        return None
    prof = territorial.get_municipality_profile(raw)
    if prof and prof.get("codigo_ibge"):
        return {"nome": prof["nome"], "codigo_ibge": str(prof["codigo_ibge"])}
    return None


def _clean_sicor_produto(raw: Any) -> str:
    s = str(raw or "").strip().strip('"').strip("'")
    return s or "Produto não especificado"


def fetch_bcb_sicor_municipio(
    municipio_ou_ibge: str,
    *,
    ano: Optional[int] = None,
    timeout: float = FETCH_TIMEOUT_SECONDS,
    retries: int = FETCH_RETRIES,
) -> dict[str, Any]:
    """Consulta o indicador de crédito rural realizado (MDCR/SICOR OData) por município.

    Consulta ``CusteioMunicipioProduto`` (via ``codIbge``) e
    ``InvestMunicipioProduto`` (via ``Municipio``), agrega os valores por
    finalidade, produto e código de programa, e nunca inventa ``0.0`` quando a
    API OData do BCB está indisponível (retorna ``disponivel=False`` e valores ``None``).
    """
    resolved = _resolve_municipio_to(municipio_ou_ibge)
    if resolved is None:
        return {
            "municipio": str(municipio_ou_ibge or "").strip(),
            "codigo_ibge": None,
            "uf": "TO",
            "ano_referencia": str(ano) if ano else None,
            "disponivel": False,
            "fonte": "BCB MDCR/SICOR (API OData)",
            "dataset_url": BCB_MDCR_DATASET_URL,
            "total_custeio_rs": None,
            "total_investimento_rs": None,
            "total_credito_rural_rs": None,
            "area_financiada_ha": None,
            "qtd_registros_custeio": 0,
            "qtd_registros_investimento": 0,
            "principais_produtos": [],
            "por_programa": [],
            "atualizado_em": _agora_iso(),
            "stale_cache": False,
            "erro": "Município não encontrado no Tocantins.",
        }

    codigo_ibge = resolved["codigo_ibge"]
    nome = resolved["nome"]
    ano_efetivo = int(ano) if ano is not None else datetime.now(timezone.utc).year
    base_url = (
        os.environ.get("BCB_SICOR_ODATA_URL", "").strip().rstrip("/")
        or BCB_SICOR_ODATA_BASE_DEFAULT
    )

    nome_odata = nome.upper().replace("'", "''")
    filtro_custeio = f"codIbge eq '{codigo_ibge}' and AnoEmissao eq '{ano_efetivo}'"
    filtro_invest = f"Municipio eq '{nome_odata}' and AnoEmissao eq '{ano_efetivo}'"

    url_custeio = (
        f"{base_url}/CusteioMunicipioProduto"
        f"?$top=500&$filter={quote(filtro_custeio, safe='')}&$format=json"
    )
    url_invest = (
        f"{base_url}/InvestMunicipioProduto"
        f"?$top=500&$filter={quote(filtro_invest, safe='')}&$format=json"
    )

    custeio_data, err_c = _odata_get_json(url_custeio, timeout=timeout, retries=retries)
    invest_data, err_i = _odata_get_json(url_invest, timeout=timeout, retries=retries)

    if custeio_data is None and invest_data is None:
        return {
            "municipio": nome,
            "codigo_ibge": codigo_ibge,
            "uf": "TO",
            "ano_referencia": str(ano_efetivo),
            "disponivel": False,
            "fonte": "BCB MDCR/SICOR (API OData)",
            "dataset_url": BCB_MDCR_DATASET_URL,
            "odata_base_url": base_url,
            "total_custeio_rs": None,
            "total_investimento_rs": None,
            "total_credito_rural_rs": None,
            "area_financiada_ha": None,
            "qtd_registros_custeio": 0,
            "qtd_registros_investimento": 0,
            "principais_produtos": [],
            "por_programa": [],
            "atualizado_em": _agora_iso(),
            "stale_cache": False,
            "erro": f"BCB OData indisponível (custeio={err_c}; investimento={err_i})",
        }

    rows_custeio = (custeio_data or {}).get("value") or []
    rows_invest = (invest_data or {}).get("value") or []

    total_custeio = 0.0
    total_invest = 0.0
    area_total = 0.0
    produtos_agg: dict[str, float] = {}
    programas_agg: dict[str, float] = {}

    for row in rows_custeio:
        if not isinstance(row, dict):
            continue
        val = _safe_finite_float(row.get("VlCusteio"))
        area = _safe_finite_float(row.get("AreaCusteio"))
        total_custeio += val
        area_total += area
        prod = _clean_sicor_produto(row.get("nomeProduto"))
        produtos_agg[prod] = produtos_agg.get(prod, 0.0) + val
        prog = str(row.get("cdPrograma") or "NA").strip() or "NA"
        programas_agg[prog] = programas_agg.get(prog, 0.0) + val

    for row in rows_invest:
        if not isinstance(row, dict):
            continue
        val = _safe_finite_float(row.get("VlInvest"))
        area = _safe_finite_float(row.get("AreaInvest"))
        total_invest += val
        area_total += area
        prod = _clean_sicor_produto(row.get("nomeProduto"))
        produtos_agg[prod] = produtos_agg.get(prod, 0.0) + val
        prog = str(row.get("cdPrograma") or "NA").strip() or "NA"
        programas_agg[prog] = programas_agg.get(prog, 0.0) + val

    principais_produtos = [
        {"produto": k, "valor_rs": round(v, 2)}
        for k, v in sorted(produtos_agg.items(), key=lambda kv: kv[1], reverse=True)[:5]
    ]
    por_programa = [
        {"cd_programa": k, "valor_rs": round(v, 2)}
        for k, v in sorted(programas_agg.items(), key=lambda kv: kv[1], reverse=True)[:8]
    ]

    falhas_parciais = []
    if custeio_data is None and err_c:
        falhas_parciais.append(f"custeio indisponível ({err_c})")
    if invest_data is None and err_i:
        falhas_parciais.append(f"investimento indisponível ({err_i})")

    return {
        "municipio": nome,
        "codigo_ibge": codigo_ibge,
        "uf": "TO",
        "ano_referencia": str(ano_efetivo),
        "disponivel": True,
        "dados_parciais": bool(falhas_parciais),
        "fonte": "BCB MDCR/SICOR (API OData)",
        "dataset_url": BCB_MDCR_DATASET_URL,
        "odata_base_url": base_url,
        "total_custeio_rs": round(total_custeio, 2) if custeio_data is not None else None,
        "total_investimento_rs": round(total_invest, 2) if invest_data is not None else None,
        "total_credito_rural_rs": round(total_custeio + total_invest, 2),
        "area_financiada_ha": round(area_total, 2),
        "qtd_registros_custeio": len(rows_custeio),
        "qtd_registros_investimento": len(rows_invest),
        "principais_produtos": principais_produtos,
        "por_programa": por_programa,
        "atualizado_em": _agora_iso(),
        "stale_cache": False,
        "erro": "; ".join(falhas_parciais) if falhas_parciais else None,
    }


def get_credito_rural_municipio(
    municipio_ou_ibge: str,
    *,
    ano: Optional[int] = None,
    force_refresh: bool = False,
) -> dict[str, Any]:
    """Retorna o indicador BCB MDCR/SICOR com cache de 24h e fallback stale-on-error."""
    resolved = _resolve_municipio_to(municipio_ou_ibge)
    if resolved is None:
        return fetch_bcb_sicor_municipio(municipio_ou_ibge, ano=ano)

    ano_efetivo = int(ano) if ano is not None else datetime.now(timezone.utc).year
    cache_key = f"{resolved['codigo_ibge']}:{ano_efetivo}"
    now = time.monotonic()
    hit = _bcb_sicor_cache.get(cache_key)
    if not force_refresh and hit and now < hit["expires_at"]:
        return hit["payload"]

    fresh = fetch_bcb_sicor_municipio(resolved["codigo_ibge"], ano=ano_efetivo)
    if fresh.get("disponivel"):
        _bcb_cache_put(cache_key, now + _BCB_CACHE_TTL_S, fresh)
        return fresh

    # Stale-on-error: se havia dado válido anterior para este município/ano, devolve marcado stale
    if hit and hit["payload"].get("disponivel"):
        stale = dict(hit["payload"])
        stale["stale_cache"] = True
        stale["erro"] = fresh.get("erro")
        _bcb_cache_put(cache_key, now + _BCB_ERROR_TTL_S, stale)
        return stale

    _bcb_cache_put(cache_key, now + _BCB_ERROR_TTL_S, fresh)
    return fresh


def reset_bcb_sicor_cache() -> None:
    _bcb_sicor_cache.clear()
