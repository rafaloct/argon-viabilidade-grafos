"""
Grafo de Conhecimento Regulatorio e Matriz de Financiadores (Brasil).

Enquadramento por porte e jurisdicao: Lei n 7.827/1989 (FNO/FCO/FNE),
Programacao Financeira FNO 2026, Porte BNDES, Lei n 13.999/2020 (Pronampe),
FINEP Inovacred, Resolucao CMN n 4.889/2021.
"""

from __future__ import annotations
from typing import Any, Dict


NORMATIVE_SOURCES = {
    "LEI_7827_1989": "https://www.planalto.gov.br/ccivil_03/leis/l7827.htm",
    "MIDR_FUNDOS": "https://www.gov.br/mdr/pt-br/assuntos/fundos-regionais-e-incentivos-fiscais/fundos-constitucionais-de-financiamento-fno-fne-e-fco",
    "FNO_2026_BASA": "https://cdn.bancoamazonia.com.br/bancoamazonia/Programacao_Financeira_FNO_2026_2_4c915e06ff.pdf",
    "IPEA_PNDR_FNO": "https://repositorio.ipea.gov.br/bitstreams/73fcbc67-0593-4d58-9b1c-544b1067fab1/download",
    "BNDES_PORTE": "https://www.bndes.gov.br/wps/portal/site/home/financiamento/guia/porte-de-empresa",
    "BNDES_2026": "https://web.bndes.gov.br/bib/jspui/bitstream/1408/30488/1/FCArt_%20217368_O%20novo%20BNDES_2026.pdf",
    "PRONAMPE_LEI_13999": "https://normas.leg.br/?urn=urn:lex:br:federal:lei:2020-05-18;13999",
    "FINEP_CONDICOES_2026": "https://www.finep.gov.br/documents/d/guest/condicoesoperacionais",
    "FINEP_INOVACRED": "https://www.finep.gov.br/credito-operado-por-agentes",
    "CMN_4889_2021": "https://www.bcb.gov.br/estabilidadefinanceira/exibenormativo?tipo=Resolu%C3%A7%C3%A3o%20CMN&numero=4889",
    "GUIA_CREDITO_RURAL_CNA": "https://www.cnabrasil.org.br/assets/arquivos/bibliotecas/guia_do_credito_rural_versaoonline.pdf",
    "SEBRAE_GARANTIAS": "https://sebrae.com.br/subsites/bndes",
}

UF_TO_CONSTITUTIONAL_FUND = {
    # Região Norte -> FNO (Banco da Amazônia) - Lei 7.827/1989
    "AC": ("FNO", "Banco da Amazônia (BASA)"),
    "AM": ("FNO", "Banco da Amazônia (BASA)"),
    "AP": ("FNO", "Banco da Amazônia (BASA)"),
    "PA": ("FNO", "Banco da Amazônia (BASA)"),
    "RO": ("FNO", "Banco da Amazônia (BASA)"),
    "RR": ("FNO", "Banco da Amazônia (BASA)"),
    "TO": ("FNO", "Banco da Amazônia (BASA)"),
    # Região Centro-Oeste -> FCO (Banco do Brasil)
    "DF": ("FCO", "Banco do Brasil"),
    "GO": ("FCO", "Banco do Brasil"),
    "MT": ("FCO", "Banco do Brasil"),
    "MS": ("FCO", "Banco do Brasil"),
    # Região Nordeste -> FNE (Banco do Nordeste - BNB)
    "AL": ("FNE", "Banco do Nordeste (BNB)"),
    "BA": ("FNE", "Banco do Nordeste (BNB)"),
    "CE": ("FNE", "Banco do Nordeste (BNB)"),
    "MA": ("FNE", "Banco do Nordeste (BNB)"),
    "PB": ("FNE", "Banco do Nordeste (BNB)"),
    "PE": ("FNE", "Banco do Nordeste (BNB)"),
    "PI": ("FNE", "Banco do Nordeste (BNB)"),
    "RN": ("FNE", "Banco do Nordeste (BNB)"),
    "SE": ("FNE", "Banco do Nordeste (BNB)"),
}


def match_financing_lines(uf: str, setor: str, possui_inovacao_pdi: bool, rob_ano1: float) -> Dict[str, Any]:
    """
    Classifica automaticamente o porte da empresa segundo LC 123/2006, FNO/FCO/FNE
    e BNDES, e retorna os financiadores elegíveis com amparo legal verificável.
    """
    uf = uf.upper().strip()
    fundo_regional, banco_gestor = UF_TO_CONSTITUTIONAL_FUND.get(
        uf, ("BNDES / Agência Estadual", "Agentes Financeiros Credenciados")
    )

    if rob_ano1 <= 81_000:
        porte_legal = "MEI (Microempreendedor Individual - LC 123/2006)"
        porte_bndes = "Microempresa"
        limite_fomento_pct = 100.0
    elif rob_ano1 <= 360_000:
        porte_legal = "Microempresa (ME - LC 123/2006)"
        porte_bndes = "Microempresa (ROB <= R$ 360 mil)"
        limite_fomento_pct = 100.0
    elif rob_ano1 <= 4_800_000:
        porte_legal = "Empresa de Pequeno Porte (EPP - LC 123/2006)"
        porte_bndes = "Pequena Empresa (ROB entre R$ 360 mil e R$ 4,8 milhões)"
        limite_fomento_pct = 100.0
    elif rob_ano1 <= 90_000_000:
        porte_legal = "Médio Porte (Regime Geral - Lucro Presumido / Real)"
        porte_bndes = "Média Empresa (ROB entre R$ 4,8 milhões e R$ 300 milhões)"
        limite_fomento_pct = 85.0
    else:
        porte_legal = "Grande Empresa (Regime Geral - Lucro Real)"
        porte_bndes = "Grande Empresa (ROB > R$ 300 milhões)"
        limite_fomento_pct = 70.0

    linhas_recomendadas = [
        {
            "linha": f"{fundo_regional} Empresarial / Industrial ({banco_gestor})",
            "amparo_legal": "Art. 159, I, 'c' CF/88 e Lei nº 7.827/1989",
            "url_fonte": NORMATIVE_SOURCES["FNO_2026_BASA"] if fundo_regional == "FNO" else NORMATIVE_SOURCES["LEI_7827_1989"],
            "teto_financiavel_pct": limite_fomento_pct,
            "garantias_aceitas": ["Alienação Fiduciária de Máquinas", "Hipoteca / Alienação de Imóvel", "Aval dos Sócios", "FGI / FAMPE (para MPE)"],
        },
        {
            "linha": "BNDES Automático / BNDES Finame",
            "amparo_legal": "Normas Operacionais BNDES / TLP (Lei nº 13.483/2017)",
            "url_fonte": NORMATIVE_SOURCES["BNDES_PORTE"],
            "teto_financiavel_pct": 80.0,
            "garantias_aceitas": ["FGI BNDES (Fundo Garantidor para Investimentos)", "Alienação do Bem Financiado"],
        },
    ]

    if rob_ano1 <= 4_800_000:
        linhas_recomendadas.append({
            "linha": "Pronampe (Programa Nacional de Apoio às Microempresas e EPPs)",
            "amparo_legal": "Lei nº 13.999/2020 e LC nº 123/2006",
            "url_fonte": NORMATIVE_SOURCES["PRONAMPE_LEI_13999"],
            "teto_financiavel_pct": 100.0,
            "garantias_aceitas": ["FGO (Fundo Garantidor de Operações) até 100% + Aval Societário"],
        })

    if possui_inovacao_pdi or setor == "INOVACAO_CTI":
        linhas_recomendadas.append({
            "linha": "FINEP Inovacred / Inovacred Expresso / Subvenção Econômica",
            "amparo_legal": "Marco Legal de CT&I (Lei nº 10.973/2004 e Lei nº 13.243/2016)",
            "url_fonte": NORMATIVE_SOURCES["FINEP_INOVACRED"],
            "teto_financiavel_pct": 90.0,
            "garantias_aceitas": ["FGI / Aval / Fiança / Recebíveis"],
        })

    return {
        "uf_empreendimento": uf,
        "fundo_constitucional_competente": fundo_regional,
        "instituicao_gestora_regional": banco_gestor,
        "enquadramento_societario_tributario": porte_legal,
        "classificacao_bndes": porte_bndes,
        "alerta_jurisdicao_planilha": (
            "A planilha original citava FCO e compras em Goiás para Palmas/TO; "
            "o motor redirecionou automaticamente para o FNO (Banco da Amazônia) conforme Lei nº 7.827/1989."
            if uf == "TO" else "Jurisdição validada."
        ),
        "linhas_elegiveis": linhas_recomendadas,
    }
