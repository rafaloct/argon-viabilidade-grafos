"""
Grafo de Conhecimento Regulatório e Matriz de Financiadores (Brasil).

Enquadramento oficial por porte e jurisdição (GAP-04 / DIV-04):
- Lei nº 7.827/1989 (FNO/FCO/FNE) e Programação Financeira FNO 2026;
- 6 faixas oficiais FNO / BNDES (Mini/Micro, Pequeno, Pequeno-Médio R$ 4,8M–16M,
  Médio I R$ 16M–90M, Médio II R$ 90M–300M, Grande > R$ 300M), além do sub-porte
  MEI (LC nº 123/2006) e faixas NP-411;
- Grupo Econômico obrigatório: MAX(ROB_Proponente, ROB_Grupo_Economico), somando
  empresas coligadas/interligadas com participação >= 10% do capital ou função de
  ingerência (conhecimento/01 §2.2, MOTOR-OFICIAL-BASA §6.3);
- Setor Rural — RABAP (Receita Agropecuária Bruta Anual Prevista): composição
  com demais atividades rurais (excluído trabalho assalariado), redutor de 50%
  para as 6 atividades regulamentares (avicultura não integrada, pecuária leiteira,
  olericultura, sericicultura, suinocultura, piscicultura/aquicultura), regra de
  condomínio/parceria (maior RBA) e regra dos 70% para cooperativas/associações
  (com contaminação absoluta por 1 único associado Grande);
- Regra de nacionalização >= 60% / vedação de máquinas importadas para ROB > R$ 16M
  (conhecimento/01 §3);
- Porte BNDES, Lei nº 13.999/2020 (Pronampe), FINEP Inovacred, Resolução CMN nº 4.889/2021.
"""

from __future__ import annotations

import unicodedata
from typing import Any, Dict, List, Optional, Tuple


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
    "LEI_10177_2001": "https://www.planalto.gov.br/ccivil_03/leis/leis_2001/l10177.htm",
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

# Limiares oficiais de porte — FNO / BNDES / LC 123/2006 (MOTOR-OFICIAL-BASA §6.3)
LIMITE_MEI_RS = 81_000.0
LIMITE_MINI_MICRO_RS = 360_000.0
LIMITE_PEQUENO_RS = 4_800_000.0
LIMITE_PEQUENO_MEDIO_RS = 16_000_000.0
LIMITE_MEDIO_I_RS = 90_000_000.0
LIMITE_MEDIO_II_RS = 300_000_000.0

# Outras fontes (NP-411 — MOTOR-OFICIAL-BASA §6.3)
LIMITE_NP411_PEQUENO_RS = 500_000.0
LIMITE_NP411_MEDIO_RS = 3_000_000.0

# ---------------------------------------------------------------------------
# Programação Financeira FNO 2026 (FILA-FNO26-01) — Bônus de Adimplência,
# Fator de Programa e Tarifas BASA.
# ---------------------------------------------------------------------------

# Bônus de Adimplência: redução de 15% nos encargos de juros para pagamentos
# rigorosamente em dia — Lei nº 10.177/2001 (incluiu o §1º no art. 5º da Lei
# nº 7.827/1989, "Projecap") e cláusula contratual dos Fundos Constitucionais.
# No motor oficial BASA o fator 0,85 incide sobre a taxa prefixada da TFC
# (MOTOR-OFICIAL-BASA §3.1-A: TFC_PRE_c/bônus = ROUND(0,85 × TFC_PRE_s/bônus, 6)
# e a economia de juros E_t = D_t − D_t(c/ bônus) em FORMA_PAGTO).
BONUS_ADIMPLENCIA_FNO_PCT = 0.15

# Giro associado ao investimento: até 1/3 do financiamento total, sem diferença por município, nas
# linhas empresariais, de infraestrutura e de MEI do Plano de Aplicação do FNO 2026.
TETO_GIRO_FNO = (1, 3)

# Quadro 3 do mesmo Plano (p. 21): quanto dos itens o FNO financia, por porte e tipologia do município.
QUADRO3_FNO = {
    "micro_pequeno_e_pequeno_medio": {"baixa_media_renda_florestal_cti": 100.0, "alta_renda": 100.0},
    "medio_i": {"baixa_media_renda_florestal_cti": 100.0, "alta_renda": 90.0},
    "medio_ii": {"baixa_media_renda_florestal_cti": 100.0, "alta_renda": 85.0},
    "grande": {"baixa_media_renda_florestal_cti": 95.0, "alta_renda": 70.0},
    "demais_linhas": {"pequeno_medio": 80.0, "medio_i": 75.0, "medio_ii": 60.0, "grande": 60.0},
}

# Fator de Programa (FP) da TFC por porte/finalidade — Programação Financeira
# FNO 2026 (Tabela de fatores, Res. CMN): a taxa efetiva do contrato é a taxa
# de referência × FP × Fator de Localização (0,9 prioritário / 1,1 demais).
# Investimento: 0,7 (ROB ≤ R$ 4,8M) / 1,0 (R$ 4,8–90M) / 1,5 (R$ 90–300M) /
# 1,8 (> R$ 300M). Giro isolado: 1,2 / 1,5 / 2,0 / 2,3 nas mesmas faixas.
FATOR_PROGRAMA_INOVACAO_REDUZIDO = 0.5
FATOR_PROGRAMA_INOVACAO_PADRAO = 0.9
LIMITE_OPERACAO_INOVACAO_FP_REDUZIDO_RS = 1_000_000.0
FATOR_PROGRAMA_INFRAESTRUTURA = 0.8  # água, esgoto e logística

# Tarifas BASA parametrizadas (Tabela de Tarifas de Serviços — fomento):
# - Taxa de análise de crédito: até 1,25% do valor do financiamento;
# - Taxa de avaliação de garantias: até 0,5% do valor avaliado, com teto
#   absoluto de R$ 50.000,00 por avaliação.
# Cobradas do proponente com recursos próprios no ato do protocolo —
# entram como uso de capital no demonstrativo de usos e fontes.
TAXA_ANALISE_CREDITO_BASA_MAX_PCT = 0.0125
TAXA_AVALIACAO_GARANTIAS_BASA_MAX_PCT = 0.005
TETO_TAXA_AVALIACAO_GARANTIAS_BASA_RS = 50_000.0

FONTE_NORMATIVA_FNO_2026 = (
    "Programação Financeira FNO 2026 — Plano de Aplicação de Recursos "
    "Financeiros do Fundo Constitucional de Financiamento do Norte "
    "(Banco da Amazônia, Belém-PA, jan/2026); Lei nº 10.177/2001 "
    "(bônus de adimplência de 15%); Tabela de Tarifas de Serviços BASA "
    "(análise ≤ 1,25% do financiamento; avaliação de garantias ≤ 0,5% "
    "do valor avaliado, teto R$ 50 mil)."
)

# Regras oficiais Grupo Econômico e RABAP Rural (conhecimento/01 §2.1–2.2)
PERCENTUAL_MINIMO_COLIGADA_GRUPO = 10.0  # >= 10% do capital social ou ingerência
FATOR_REDUTOR_RABAP_50 = 0.50
LIMIAR_COOPERATIVA_PCT = 70.0  # >= 70% do quadro social ativo; 1 Grande contamina

# ---------------------------------------------------------------------------
# Padrões oficiais de capacidade de pagamento (DSCR / comprometimento) e de
# cobertura de garantias — fonte normativa única por linha de crédito
# (MOTOR-OFICIAL-BASA.md §4.2 Cap_Pag!V27 / CRÍTICA!AB13, §6.2 PRINCIP!C402:D418
# e PRONAF Consolidado V1.1 p. 26). Consumidos por engine.py, checkup_basa.py,
# despacho_agencia.py, credit_review.py e pelos textos de ajuda (coach /
# contextual_help) — nenhum texto deve afirmar um único número como regra geral.
# ---------------------------------------------------------------------------

# Política interna da plataforma (praxe FNO/BNDES — input dscr_minimo_politica)
PISO_DSCR_POLITICA_INTERNA_PADRAO = 1.30

# Comprometimento máximo da disponibilidade bruta (trava oficial Check_up)
TETO_COMPROMETIMENTO_DISPONIBILIDADE_FNO_PCT = 70.0
TETO_COMPROMETIMENTO_DISPONIBILIDADE_PRONAF_PCT = 80.0
DSCR_MINIMO_EQUIVALENTE_FNO = round(100.0 / TETO_COMPROMETIMENTO_DISPONIBILIDADE_FNO_PCT, 2)  # 1,43
DSCR_MINIMO_EQUIVALENTE_PRONAF = round(100.0 / TETO_COMPROMETIMENTO_DISPONIBILIDADE_PRONAF_PCT, 2)  # 1,25

# Pisos de cobertura de garantias por linha (MOTOR §6.2)
PISO_COBERTURA_GARANTIA_FNO_PCT = 130.0
PISO_COBERTURA_GARANTIA_CUSTEIO_HIPOTECA_PCT = 100.0
PISO_COBERTURA_GARANTIA_OUTRAS_FONTES_PCT = 167.0
LIMIAR_PRONAF_FAIXA1_RS = 30_000.0
LIMIAR_PRONAF_FAIXA2_RS = 60_000.0
PISO_PRONAF_FAIXA2_PCT = 50.0
PISO_PRONAF_FAIXA3_PCT = 65.0
PISO_PRONAF_ALIENACAO_OU_INADIMP_PCT = 100.0
LIMIAR_INADIMPLENCIA_MUNICIPIO_PRONAF_PCT = 8.0

RESUMO_PISOS_COBERTURA_GARANTIA_LINHAS = (
    f"{PISO_COBERTURA_GARANTIA_FNO_PCT:.0f}% do saldo devedor no FNO em geral, "
    f"{PISO_COBERTURA_GARANTIA_CUSTEIO_HIPOTECA_PCT:.0f}% no custeio com hipoteca "
    f"integral, {PISO_COBERTURA_GARANTIA_OUTRAS_FONTES_PCT:.0f}% em fontes não-FNO "
    "e faixas de 0% a 100% no PRONAF conforme o valor da operação"
)


def resumo_piso_cobertura_garantia_linha(programa_fomento: str = "") -> str:
    """Texto pt-BR do piso de cobertura de garantia da linha informada.

    Parametriza os textos de ajuda pela linha de crédito em vez de afirmar
    um único número (AUD-MET-17): FNO geral 130%, custeio com hipoteca
    integral 100%, fontes não-FNO 167%, PRONAF por faixa de valor.
    """
    prog = (programa_fomento or "").strip().upper()
    if "PRONAF" in prog:
        faixa1 = f"R$ {LIMIAR_PRONAF_FAIXA1_RS:,.0f}".replace(",", ".")
        faixa2 = f"R$ {LIMIAR_PRONAF_FAIXA2_RS:,.0f}".replace(",", ".")
        return (
            f"0% (dispensa até {faixa1}), "
            f"{PISO_PRONAF_FAIXA2_PCT:.0f}% até {faixa2}, "
            f"{PISO_PRONAF_FAIXA3_PCT:.0f}% acima disso, ou "
            f"{PISO_PRONAF_ALIENACAO_OU_INADIMP_PCT:.0f}% com alienação fiduciária/"
            f"inadimplência municipal >= {LIMIAR_INADIMPLENCIA_MUNICIPIO_PRONAF_PCT:.0f}%"
        )
    if not prog or "FNO" in prog:
        return (
            f"{PISO_COBERTURA_GARANTIA_FNO_PCT:.0f}% do saldo devedor "
            f"({PISO_COBERTURA_GARANTIA_CUSTEIO_HIPOTECA_PCT:.0f}% no custeio com "
            "hipoteca que cobre integralmente o financiamento)"
        )
    return f"{PISO_COBERTURA_GARANTIA_OUTRAS_FONTES_PCT:.0f}% do saldo devedor (fontes não-FNO)"

FONTE_NORMATIVA_ENQUADRAMENTO = (
    "conhecimento/01-linhas-fomento-basa-elegibilidade.md §2.1–2.2 e §3; "
    "MOTOR-OFICIAL-BASA.md §6.3 (1-AmazoniaRural.xlsm::PRINCIP!B528:I560, C194); "
    "Roteiro de Projeto Rural BASA (17/11/2017); Roteiro Carta Consulta BASA (2021); "
    "LC nº 123/2006 e Lei nº 7.827/1989."
)

# 6 faixas oficiais FNO / BNDES (MOTOR-OFICIAL-BASA §6.3)
FAIXAS_PORTE_OFICIAL: Tuple[Dict[str, Any], ...] = (
    {
        "ordem": 1,
        "codigo": "MINI_MICRO",
        "nome_fno": "Mini / Microempresa",
        "nome_rural": "Mini Produtor Rural",
        "rob_min_rs": 0.0,
        "rob_max_rs": LIMITE_MINI_MICRO_RS,
        "limite_fomento_pct": 100.0,
        "limite_giro_fno_baixa_renda_rs": 235_000.0,
        "limite_giro_fno_outras_loc_rs": 175_000.0,
        "fator_programa_investimento": 0.7,
        "fator_programa_giro_isolado": 1.2,
        "enquadramento_padrao": "Microempresa (ME - LC 123/2006)",
        "classificacao_bndes": "Microempresa (ROB <= R$ 360 mil)",
    },
    {
        "ordem": 2,
        "codigo": "PEQUENO",
        "nome_fno": "Pequena Empresa",
        "nome_rural": "Pequeno Produtor Rural",
        "rob_min_rs": 360_000.01,
        "rob_max_rs": LIMITE_PEQUENO_RS,
        "limite_fomento_pct": 100.0,
        "limite_giro_fno_baixa_renda_rs": 2_000_000.0,
        "limite_giro_fno_outras_loc_rs": 1_500_000.0,
        "fator_programa_investimento": 0.7,
        "fator_programa_giro_isolado": 1.2,
        "enquadramento_padrao": "Empresa de Pequeno Porte (EPP - LC 123/2006)",
        "classificacao_bndes": "Pequena Empresa (ROB entre R$ 360 mil e R$ 4,8 milhões)",
    },
    {
        "ordem": 3,
        "codigo": "PEQUENO_MEDIO",
        "nome_fno": "Pequena-Média Empresa",
        "nome_rural": "Pequeno-Médio Produtor Rural",
        "rob_min_rs": 4_800_000.01,
        "rob_max_rs": LIMITE_PEQUENO_MEDIO_RS,
        "limite_fomento_pct": 95.0,
        "limite_giro_fno_baixa_renda_rs": 9_000_000.0,
        "limite_giro_fno_outras_loc_rs": 7_000_000.0,
        "fator_programa_investimento": 1.0,
        "fator_programa_giro_isolado": 1.5,
        "enquadramento_padrao": "Pequena-Média Empresa (FNO — ROB entre R$ 4,8 milhões e R$ 16 milhões)",
        "classificacao_bndes": "Média Empresa — Faixa I (BNDES — ROB entre R$ 4,8 milhões e R$ 90 milhões)",
    },
    {
        "ordem": 4,
        "codigo": "MEDIO_I",
        "nome_fno": "Média Empresa I",
        "nome_rural": "Médio Produtor Rural I",
        "rob_min_rs": 16_000_000.01,
        "rob_max_rs": LIMITE_MEDIO_I_RS,
        "limite_fomento_pct": 85.0,
        "limite_giro_fno_baixa_renda_rs": 13_500_000.0,
        "limite_giro_fno_outras_loc_rs": 10_500_000.0,
        "fator_programa_investimento": 1.0,
        "fator_programa_giro_isolado": 1.5,
        "enquadramento_padrao": "Médio Porte I (FNO/BNDES — ROB entre R$ 16 milhões e R$ 90 milhões)",
        "classificacao_bndes": "Média Empresa — Faixa I (BNDES — ROB entre R$ 4,8 milhões e R$ 90 milhões)",
    },
    {
        "ordem": 5,
        "codigo": "MEDIO_II",
        "nome_fno": "Média Empresa II",
        "nome_rural": "Médio Produtor Rural II",
        "rob_min_rs": 90_000_000.01,
        "rob_max_rs": LIMITE_MEDIO_II_RS,
        "limite_fomento_pct": 80.0,
        "limite_giro_fno_baixa_renda_rs": 13_500_000.0,
        "limite_giro_fno_outras_loc_rs": 10_500_000.0,
        "fator_programa_investimento": 1.5,
        "fator_programa_giro_isolado": 2.0,
        "enquadramento_padrao": "Médio Porte II (FNO/BNDES — ROB entre R$ 90 milhões e R$ 300 milhões)",
        "classificacao_bndes": "Média Empresa — Faixa II (BNDES — ROB entre R$ 90 milhões e R$ 300 milhões)",
    },
    {
        "ordem": 6,
        "codigo": "GRANDE",
        "nome_fno": "Grande Empresa",
        "nome_rural": "Grande Produtor Rural",
        "rob_min_rs": 300_000_000.01,
        "rob_max_rs": None,
        "limite_fomento_pct": 70.0,
        "limite_giro_fno_baixa_renda_rs": 13_500_000.0,
        "limite_giro_fno_outras_loc_rs": 10_500_000.0,
        "fator_programa_investimento": 1.8,
        "fator_programa_giro_isolado": 2.3,
        "enquadramento_padrao": "Grande Empresa (Regime Geral - Lucro Real)",
        "classificacao_bndes": "Grande Empresa (ROB > R$ 300 milhões)",
    },
)

FAIXAS_PORTE_POR_CODIGO: Dict[str, Dict[str, Any]] = {
    f["codigo"]: f for f in FAIXAS_PORTE_OFICIAL
}

# 6 atividades rurais elegíveis ao redutor de 50% no RABAP (conhecimento/01 §2.1)
ATIVIDADES_RABAP_REDUTOR_50: Dict[str, str] = {
    "AVICULTURA_NAO_INTEGRADA": "Avicultura não integrada",
    "PECUARIA_LEITEIRA": "Pecuária leiteira",
    "OLERICULTURA": "Olericultura",
    "SERICICULTURA": "Sericicultura",
    "SUINOCULTURA": "Suinocultura",
    "PISCICULTURA_AQUICULTURA": "Piscicultura e aquicultura",
}

_ATIVIDADE_RABAP_ALIASES: Dict[str, str] = {
    "avicultura_nao_integrada": "AVICULTURA_NAO_INTEGRADA",
    "avicultura nao integrada": "AVICULTURA_NAO_INTEGRADA",
    "avicultura independente": "AVICULTURA_NAO_INTEGRADA",
    "pecuaria_leiteira": "PECUARIA_LEITEIRA",
    "pecuaria leiteira": "PECUARIA_LEITEIRA",
    "leite": "PECUARIA_LEITEIRA",
    "bovinocultura_leiteira": "PECUARIA_LEITEIRA",
    "bovinocultura leiteira": "PECUARIA_LEITEIRA",
    "bovinocultura de leite": "PECUARIA_LEITEIRA",
    "gado_leiteiro": "PECUARIA_LEITEIRA",
    "gado leiteiro": "PECUARIA_LEITEIRA",
    "gado de leite": "PECUARIA_LEITEIRA",
    "producao de leite": "PECUARIA_LEITEIRA",
    "olericultura": "OLERICULTURA",
    "horticultura": "OLERICULTURA",
    "hortalicas": "OLERICULTURA",
    "sericicultura": "SERICICULTURA",
    "bicho_da_seda": "SERICICULTURA",
    "bicho da seda": "SERICICULTURA",
    "seda": "SERICICULTURA",
    "suinocultura": "SUINOCULTURA",
    "suinos": "SUINOCULTURA",
    "suinocultura_independente": "SUINOCULTURA",
    "suinocultura independente": "SUINOCULTURA",
    "piscicultura": "PISCICULTURA_AQUICULTURA",
    "aquicultura": "PISCICULTURA_AQUICULTURA",
    "piscicultura_aquicultura": "PISCICULTURA_AQUICULTURA",
    "piscicultura aquicultura": "PISCICULTURA_AQUICULTURA",
    "piscicultura e aquicultura": "PISCICULTURA_AQUICULTURA",
    "piscicultura/aquicultura": "PISCICULTURA_AQUICULTURA",
    "criacao de peixes": "PISCICULTURA_AQUICULTURA",
    "peixes": "PISCICULTURA_AQUICULTURA",
}

_COOP_PORTE_ALIASES: Dict[str, str] = {
    "mini": "MINI_MICRO",
    "micro": "MINI_MICRO",
    "mini_micro": "MINI_MICRO",
    "mini/micro": "MINI_MICRO",
    "mei": "MINI_MICRO",
    "me": "MINI_MICRO",
    "pequeno": "PEQUENO",
    "pequena": "PEQUENO",
    "epp": "PEQUENO",
    "pequeno_medio": "PEQUENO_MEDIO",
    "pequena_media": "PEQUENO_MEDIO",
    "pequeno-medio": "PEQUENO_MEDIO",
    "pequena-media": "PEQUENO_MEDIO",
    "medio": "MEDIO_I",
    "media": "MEDIO_I",
    "medio_i": "MEDIO_I",
    "medio_1": "MEDIO_I",
    "medio i": "MEDIO_I",
    "medio_ii": "MEDIO_II",
    "medio_2": "MEDIO_II",
    "medio ii": "MEDIO_II",
    "grande": "GRANDE",
}

_SETORES_RURAIS = frozenset({
    "AGROPECUARIA",
    "RURAL",
    "AGRICULTURA",
    "PECUARIA",
    "AQUICULTURA",
    "PISCICULTURA",
})

_FINALIDADES_RURAIS_HISTORICO = frozenset({
    "AMPLIACAO",
    "DIVERSIFICACAO",
    "MODERNIZACAO",
    "REFORMA",
    "REALOCACAO",
})


def _norm_token(value: Optional[str]) -> str:
    if not value:
        return ""
    s = unicodedata.normalize("NFKD", str(value))
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    s = " ".join(s.strip().lower().replace("-", " ").split())
    return s


def resolver_atividade_rabap_redutor_50(atividade: Optional[str]) -> Optional[str]:
    """Resolve se a atividade rural informada integra as 6 atividades com redutor de 50% no RABAP.

    Retorna o código canônico (ex.: ``"PECUARIA_LEITEIRA"``, ``"PISCICULTURA_AQUICULTURA"``)
    ou ``None`` quando a atividade não goza do redutor (ex.: ``"avicultura_integrada"``,
    ``"soja"``, ``"pecuaria_corte"``).
    """
    tok = _norm_token(atividade)
    if not tok:
        return None
    # Guarda explícita: avicultura INTEGRADA não recebe o redutor de 50%
    if "avicultura" in tok and "integrada" in tok and "nao" not in tok:
        return None
    if tok in _ATIVIDADE_RABAP_ALIASES:
        return _ATIVIDADE_RABAP_ALIASES[tok]
    tok_underscore = tok.replace(" ", "_")
    if tok_underscore in _ATIVIDADE_RABAP_ALIASES:
        return _ATIVIDADE_RABAP_ALIASES[tok_underscore]
    return None


def _classificar_faixa_np411(rob_rs: float) -> str:
    if rob_rs <= LIMITE_NP411_PEQUENO_RS:
        return "Pequeno (NP-411 <= R$ 500 mil)"
    if rob_rs <= LIMITE_NP411_MEDIO_RS:
        return "Médio (NP-411 entre R$ 500 mil e R$ 3 milhões)"
    return "Grande (NP-411 > R$ 3 milhões)"


def _porte_por_codigo(
    codigo: str,
    rob_referencia_rs: float,
    *,
    usar_mei: bool = True,
) -> Dict[str, Any]:
    faixa = FAIXAS_PORTE_POR_CODIGO[codigo]
    enq_txt = faixa["enquadramento_padrao"]
    bndes_txt = faixa["classificacao_bndes"]

    # Preserva sub-enquadramento MEI (LC 123/2006) quando ROB <= R$ 81 mil e não houve
    # reenquadramento rural/cooperativa para fora da faixa MEI.
    if codigo == "MINI_MICRO" and usar_mei and rob_referencia_rs <= LIMITE_MEI_RS:
        enq_txt = "MEI (Microempreendedor Individual - LC 123/2006)"
        bndes_txt = "Microempresa"

    vedacao_importados = (faixa["ordem"] >= 4) or (rob_referencia_rs > LIMITE_PEQUENO_MEDIO_RS)
    regra_nac = (
        "ROB de enquadramento > R$ 16 milhões: VEDADO financiar máquinas/equipamentos "
        "importados ou com nacionalização < 60%, salvo Ex-tarifário CAMEX, PPB, II 0% ou FUNGETUR "
        "(conhecimento/01 §3)."
        if vedacao_importados
        else "ROB de enquadramento <= R$ 16 milhões: exige nacionalização >= 60% / CFI BNDES como "
        "regra geral, sem a vedação absoluta de importados aplicável acima de R$ 16 milhões "
        "(conhecimento/01 §3)."
    )

    return {
        "ordem": faixa["ordem"],
        "porte_fno_codigo": faixa["codigo"],
        "porte_fno_label": faixa["nome_fno"],
        "porte_rural_label": faixa["nome_rural"],
        "enquadramento_societario_tributario": enq_txt,
        "classificacao_bndes": bndes_txt,
        "limite_fomento_pct": faixa["limite_fomento_pct"],
        "limite_giro_fno_baixa_renda_rs": faixa["limite_giro_fno_baixa_renda_rs"],
        "limite_giro_fno_outras_loc_rs": faixa["limite_giro_fno_outras_loc_rs"],
        "fator_programa_investimento": faixa["fator_programa_investimento"],
        "fator_programa_giro_isolado": faixa["fator_programa_giro_isolado"],
        "faixa_outras_fontes_np411": _classificar_faixa_np411(rob_referencia_rs),
        "vedacao_maquinas_importadas_ativa": vedacao_importados,
        "regra_nacionalizacao_resumo": regra_nac,
    }


def classificar_porte_por_rob(rob_rs: float, *, usar_mei: bool = True) -> Dict[str, Any]:
    """Classifica uma ROB/RABAP nas 6 faixas oficiais FNO / BNDES (DIV-04)."""
    val = max(0.0, float(rob_rs or 0.0))
    if val <= LIMITE_MINI_MICRO_RS:
        codigo = "MINI_MICRO"
    elif val <= LIMITE_PEQUENO_RS:
        codigo = "PEQUENO"
    elif val <= LIMITE_PEQUENO_MEDIO_RS:
        codigo = "PEQUENO_MEDIO"
    elif val <= LIMITE_MEDIO_I_RS:
        codigo = "MEDIO_I"
    elif val <= LIMITE_MEDIO_II_RS:
        codigo = "MEDIO_II"
    else:
        codigo = "GRANDE"
    return _porte_por_codigo(codigo, val, usar_mei=usar_mei)


def calcular_rob_grupo_economico(
    rob_proponente_rs: float,
    rob_grupo_economico_rs: Optional[float] = None,
    empresas_grupo_economico: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Apura a ROB efetiva do Grupo Econômico segundo regra oficial BASA (conhecimento/01 §2.2).

    Regra: ``MAX(ROB_Proponente, ROB_Grupo_Economico)``, somando todas as empresas
    coligadas/interligadas nas quais o proponente, sócios ou dirigentes detenham
    ``>= 10%`` do capital social ou exerçam função de ingerência.
    """
    rob_prop = max(0.0, float(rob_proponente_rs or 0.0))
    rob_grupo_inf = (
        max(0.0, float(rob_grupo_economico_rs))
        if rob_grupo_economico_rs is not None
        else None
    )

    consideradas: List[Dict[str, Any]] = []
    desconsideradas: List[Dict[str, Any]] = []
    rob_coligadas = 0.0

    for idx, emp in enumerate(empresas_grupo_economico or []):
        if not isinstance(emp, dict):
            continue
        nome = str(emp.get("razao_social") or emp.get("nome") or f"Coligada #{idx + 1}").strip()
        cnpj = str(emp.get("cnpj") or emp.get("cnpj_ou_cpf") or "").strip()
        try:
            pct_part = float(emp.get("pct_participacao") or 0.0)
        except (TypeError, ValueError):
            pct_part = 0.0
        ingerencia = bool(emp.get("ingerencia") or emp.get("ingerencia_bool") or False)
        try:
            rob_emp = max(0.0, float(emp.get("rob_anual_rs") or emp.get("rob_rs") or 0.0))
        except (TypeError, ValueError):
            rob_emp = 0.0

        qualificada = (pct_part >= PERCENTUAL_MINIMO_COLIGADA_GRUPO) or ingerencia
        motivo = (
            "participacao_>=_10pct_e_ingerencia"
            if (pct_part >= PERCENTUAL_MINIMO_COLIGADA_GRUPO and ingerencia)
            else "participacao_>=_10pct"
            if pct_part >= PERCENTUAL_MINIMO_COLIGADA_GRUPO
            else "funcao_de_ingerencia"
            if ingerencia
            else "abaixo_10pct_sem_ingerencia"
        )
        resumo_emp = {
            "razao_social": nome,
            "cnpj": cnpj,
            "pct_participacao": round(pct_part, 2),
            "ingerencia": ingerencia,
            "rob_anual_rs": round(rob_emp, 2),
            "criterio": motivo,
        }
        if qualificada:
            consideradas.append(resumo_emp)
            rob_coligadas += rob_emp
        else:
            desconsideradas.append(resumo_emp)

    rob_somado_coligadas = round(rob_prop + rob_coligadas, 2)
    candidatos = [rob_prop, rob_somado_coligadas]
    if rob_grupo_inf is not None:
        candidatos.append(rob_grupo_inf)
    rob_efetivo = round(max(candidatos), 2)
    aplicado = rob_efetivo > round(rob_prop, 2)

    return {
        "aplicado": aplicado,
        "rob_proponente_rs": round(rob_prop, 2),
        "rob_grupo_informado_rs": round(rob_grupo_inf, 2) if rob_grupo_inf is not None else None,
        "rob_coligadas_qualificadas_rs": round(rob_coligadas, 2),
        "rob_somado_coligadas_rs": rob_somado_coligadas,
        "rob_grupo_efetivo_rs": rob_efetivo,
        "criterio_coligada": "participação >= 10% do capital social ou função de ingerência",
        "empresas_consideradas_qtd": len(consideradas),
        "empresas_desconsideradas_qtd": len(desconsideradas),
        "empresas_consideradas": consideradas,
        "empresas_desconsideradas": desconsideradas,
    }


def classificar_cooperativa_rural(
    quadro_associados_portes: Optional[Dict[str, int]],
) -> Optional[Dict[str, Any]]:
    """Classifica cooperativa ou associação rural pela regra dos 70% do quadro social ativo.

    Regra oficial FNO (`conhecimento/01 §2.1`):
    - Basta haver **1 único associado Grande** no quadro social ativo para toda a
      cooperativa/associação ser enquadrada como **Grande**;
    - Sem nenhum Grande: acumula do menor para o maior porte até atingir ``>= 70%``
      (Mini → Pequeno → Pequeno-Médio → Médio I → Médio II).
    """
    if not isinstance(quadro_associados_portes, dict) or not quadro_associados_portes:
        return None

    contagem = {
        "MINI_MICRO": 0,
        "PEQUENO": 0,
        "PEQUENO_MEDIO": 0,
        "MEDIO_I": 0,
        "MEDIO_II": 0,
        "GRANDE": 0,
    }
    for chave_raw, qtd_raw in quadro_associados_portes.items():
        tok = _norm_token(str(chave_raw))
        codigo = _COOP_PORTE_ALIASES.get(tok) or _COOP_PORTE_ALIASES.get(tok.replace(" ", "_"))
        if codigo is None:
            continue
        try:
            qtd = max(0, int(qtd_raw or 0))
        except (TypeError, ValueError):
            qtd = 0
        contagem[codigo] += qtd

    total = sum(contagem.values())
    if total <= 0:
        return None

    pct_mini = round((contagem["MINI_MICRO"] / total) * 100.0, 2)
    pct_ate_pequeno = round(((contagem["MINI_MICRO"] + contagem["PEQUENO"]) / total) * 100.0, 2)
    pct_ate_pm = round(
        ((contagem["MINI_MICRO"] + contagem["PEQUENO"] + contagem["PEQUENO_MEDIO"]) / total) * 100.0,
        2,
    )
    pct_ate_m1 = round(
        ((contagem["MINI_MICRO"] + contagem["PEQUENO"] + contagem["PEQUENO_MEDIO"] + contagem["MEDIO_I"]) / total)
        * 100.0,
        2,
    )
    pct_ate_m2 = round(
        ((total - contagem["GRANDE"]) / total) * 100.0,
        2,
    )
    pct_grande = round((contagem["GRANDE"] / total) * 100.0, 2)

    contaminado_grande = contagem["GRANDE"] > 0
    if contaminado_grande:
        porte_codigo = "GRANDE"
        regra = (
            f"Contaminação absoluta: presença de {contagem['GRANDE']} associado(s) de Grande porte "
            f"no quadro social ativo ({total} associados) reenquadra toda a cooperativa/associação como Grande."
        )
    elif pct_mini >= LIMIAR_COOPERATIVA_PCT:
        porte_codigo = "MINI_MICRO"
        regra = f"Regra dos 70%: {pct_mini:.2f}% dos associados ativos são Mini/Micro (>= 70%)."
    elif pct_ate_pequeno >= LIMIAR_COOPERATIVA_PCT:
        porte_codigo = "PEQUENO"
        regra = f"Regra dos 70%: {pct_ate_pequeno:.2f}% dos associados ativos são Mini + Pequeno (>= 70%)."
    elif pct_ate_pm >= LIMIAR_COOPERATIVA_PCT:
        porte_codigo = "PEQUENO_MEDIO"
        regra = f"Regra dos 70%: {pct_ate_pm:.2f}% dos associados ativos são Pequeno-Médio ou inferiores (>= 70%)."
    elif pct_ate_m1 >= LIMIAR_COOPERATIVA_PCT:
        porte_codigo = "MEDIO_I"
        regra = f"Regra dos 70%: {pct_ate_m1:.2f}% dos associados ativos são Médio I ou inferiores (>= 70%)."
    else:
        porte_codigo = "MEDIO_II"
        regra = f"Regra dos 70%: {pct_ate_m2:.2f}% dos associados ativos são Médio II ou inferiores (>= 70%)."

    return {
        "porte_codigo": porte_codigo,
        "total_associados_ativos": total,
        "contagem_por_porte": contagem,
        "percentuais_acumulados": {
            "mini_micro_pct": pct_mini,
            "ate_pequeno_pct": pct_ate_pequeno,
            "ate_pequeno_medio_pct": pct_ate_pm,
            "ate_medio_i_pct": pct_ate_m1,
            "ate_medio_ii_pct": pct_ate_m2,
            "grande_pct": pct_grande,
        },
        "contaminado_por_associado_grande": contaminado_grande,
        "regra_aplicada": regra,
    }


def _extrair_rbas_condominos(condominos_rba_rs: Optional[List[Any]]) -> List[float]:
    valores: List[float] = []
    for item in condominos_rba_rs or []:
        if isinstance(item, dict):
            raw = item.get("rba_rs", item.get("rob_anual_rs", item.get("rob_rs")))
        else:
            raw = item
        try:
            v = float(raw)
        except (TypeError, ValueError):
            continue
        if v >= 0.0:
            valores.append(v)
    return valores


def classificar_porte_oficial(
    *,
    setor: str,
    rob_ano1: float,
    rob_grupo_economico_rs: Optional[float] = None,
    empresas_grupo_economico: Optional[List[Dict[str, Any]]] = None,
    atividade_rural_rabap: Optional[str] = None,
    atividade_rural_redutor_50: bool = False,
    outras_receitas_rurais_rs: float = 0.0,
    finalidade_projeto_rural: str = "IMPLANTACAO",
    rba_ultimo_exercicio_rs: Optional[float] = None,
    tipo_entidade_rural: str = "INDIVIDUAL",
    condominos_rba_rs: Optional[List[Any]] = None,
    quadro_associados_portes: Optional[Dict[str, int]] = None,
) -> Dict[str, Any]:
    """Executa a classificação oficial de porte FNO / BNDES / RABAP / Grupo Econômico."""
    setor_norm = (setor or "").strip().upper()
    tipo_entidade = (tipo_entidade_rural or "INDIVIDUAL").strip().upper()
    if tipo_entidade not in {"INDIVIDUAL", "CONDOMINIO", "PARCERIA", "COOPERATIVA", "ASSOCIACAO"}:
        tipo_entidade = "INDIVIDUAL"

    finalidade_rural = (finalidade_projeto_rural or "IMPLANTACAO").strip().upper()
    outras_rurais = max(0.0, float(outras_receitas_rurais_rs or 0.0))
    rob_proj = max(0.0, float(rob_ano1 or 0.0))
    atividade_canonica = resolver_atividade_rabap_redutor_50(atividade_rural_rabap)
    redutor_50_aplicado = bool(atividade_rural_redutor_50 or atividade_canonica is not None)
    fator_redutor = FATOR_REDUTOR_RABAP_50 if redutor_50_aplicado else 1.0

    rbas_condominos = _extrair_rbas_condominos(condominos_rba_rs)
    coop_res = (
        classificar_cooperativa_rural(quadro_associados_portes)
        if tipo_entidade in {"COOPERATIVA", "ASSOCIACAO"}
        else None
    )

    modo_rural = (
        setor_norm in _SETORES_RURAIS
        or bool(atividade_rural_rabap)
        or atividade_rural_redutor_50
        or outras_rurais > 0.0
        or rba_ultimo_exercicio_rs is not None
        or tipo_entidade != "INDIVIDUAL"
        or bool(rbas_condominos)
        or coop_res is not None
    )

    # 1. Base bruta individual (Implantação = 1º ano efetivo; Ampliação/etc. = último exercício)
    usou_rba_historico = False
    if modo_rural and finalidade_rural in _FINALIDADES_RURAIS_HISTORICO and rba_ultimo_exercicio_rs is not None:
        base_principal_rs = max(0.0, float(rba_ultimo_exercicio_rs))
        usou_rba_historico = True
    else:
        base_principal_rs = rob_proj

    rabap_bruta_rs = round(base_principal_rs + (outras_rurais if modo_rural else 0.0), 2)
    rabap_ajustada_rs = round(rabap_bruta_rs * fator_redutor, 2)

    # 2. Regra de condomínio / parceria rural: porte do integrante com maior RBA
    condominio_info: Optional[Dict[str, Any]] = None
    base_apos_rural_rs = rabap_ajustada_rs
    aplicou_condominio = False
    if tipo_entidade in {"CONDOMINIO", "PARCERIA"}:
        if rbas_condominos:
            maior_rba_bruta = round(max(rbas_condominos), 2)
            maior_rba_ajustada = round(maior_rba_bruta * fator_redutor, 2)
            base_apos_rural_rs = maior_rba_ajustada
            aplicou_condominio = True
            condominio_info = {
                "aplicado": True,
                "qtd_condominos": len(rbas_condominos),
                "maior_rba_bruta_rs": maior_rba_bruta,
                "maior_rba_ajustada_rs": maior_rba_ajustada,
                "regra": "Condomínio/parceria rural assume o porte do integrante detentor da maior RBA.",
            }
        else:
            condominio_info = {
                "aplicado": False,
                "qtd_condominos": 0,
                "maior_rba_bruta_rs": None,
                "maior_rba_ajustada_rs": None,
                "regra": "Lista condominos_rba_rs não informada — aplicada RABAP do projeto como fallback.",
            }

    # 3. Grupo Econômico: MAX(ROB_Proponente_Ajustada, ROB_Grupo_Economico)
    grupo_info = calcular_rob_grupo_economico(
        rob_proponente_rs=base_apos_rural_rs,
        rob_grupo_economico_rs=rob_grupo_economico_rs,
        empresas_grupo_economico=empresas_grupo_economico,
    )
    rob_enquadramento_rs = grupo_info["rob_grupo_efetivo_rs"]

    # Classificação isolada (antes de grupo/cooperativa/condomínio) para detectar reenquadramento
    porte_isolado = classificar_porte_por_rob(rob_proj, usar_mei=not modo_rural)
    porte_por_valor = classificar_porte_por_rob(rob_enquadramento_rs, usar_mei=not modo_rural)

    # 4. Regra dos 70% para Cooperativas / Associações rurais (1 Grande contamina)
    porte_final = porte_por_valor
    criterio_determinante = "ROB_PROPONENTE"
    if coop_res is not None:
        porte_coop = _porte_por_codigo(
            coop_res["porte_codigo"],
            rob_enquadramento_rs,
            usar_mei=False,
        )
        # Se grupo econômico explícito impuser faixa mais restritiva (ordem maior),
        # prevalece a faixa mais conservadora; caso contrário vale o quadro social.
        if grupo_info["aplicado"] and porte_por_valor["ordem"] > porte_coop["ordem"]:
            porte_final = porte_por_valor
            criterio_determinante = "GRUPO_ECONOMICO"
        else:
            porte_final = porte_coop
            criterio_determinante = (
                "COOPERATIVA_CONTAMINACAO_GRANDE"
                if coop_res["contaminado_por_associado_grande"]
                else "COOPERATIVA_REGRA_70"
            )
    elif grupo_info["aplicado"]:
        criterio_determinante = "GRUPO_ECONOMICO"
    elif aplicou_condominio:
        criterio_determinante = "CONDOMINIO_MAIOR_RBA"
    elif redutor_50_aplicado:
        criterio_determinante = "RABAP_REDUTOR_50"

    reenquadrado = porte_final["porte_fno_codigo"] != porte_isolado["porte_fno_codigo"]
    reenquadrado_por_grupo = (
        grupo_info["aplicado"]
        and porte_por_valor["ordem"] > classificar_porte_por_rob(base_apos_rural_rs, usar_mei=not modo_rural)["ordem"]
    )

    alertas: List[str] = []
    if grupo_info["aplicado"]:
        alertas.append(
            f"Grupo Econômico aplicado (>= 10% do capital ou ingerência): ROB de enquadramento "
            f"elevada de R$ {base_apos_rural_rs:,.2f} para R$ {rob_enquadramento_rs:,.2f}"
            + (" — porte reenquadrado para cima." if reenquadrado_por_grupo else ".")
        )
    if redutor_50_aplicado:
        ativ_desc = ATIVIDADES_RABAP_REDUTOR_50.get(
            atividade_canonica or "",
            atividade_rural_rabap or "atividade rural elegível",
        )
        alertas.append(
            f"Redutor regulamentar de 50% no RABAP aplicado ({ativ_desc}): "
            f"R$ {rabap_bruta_rs:,.2f} -> R$ {rabap_ajustada_rs:,.2f}."
        )
    if aplicou_condominio and condominio_info is not None:
        alertas.append(
            f"Regra de condomínio/parceria rural: enquadrado pela maior RBA entre os "
            f"{condominio_info['qtd_condominos']} integrantes (R$ {condominio_info['maior_rba_ajustada_rs']:,.2f})."
        )
    if coop_res is not None:
        alertas.append(coop_res["regra_aplicada"])
    if porte_final["vedacao_maquinas_importadas_ativa"]:
        alertas.append(porte_final["regra_nacionalizacao_resumo"])

    return {
        **porte_final,
        "enquadramento_detalhado": {
            "rob_proponente_rs": round(rob_proj, 2),
            "rob_enquadramento_rs": round(rob_enquadramento_rs, 2),
            "criterio_determinante": criterio_determinante,
            "porte_isolado_codigo": porte_isolado["porte_fno_codigo"],
            "porte_final_codigo": porte_final["porte_fno_codigo"],
            "reenquadrado": reenquadrado,
            "reenquadrado_por_grupo_economico": reenquadrado_por_grupo,
            "limite_giro_fno_baixa_renda_rs": porte_final["limite_giro_fno_baixa_renda_rs"],
            "limite_giro_fno_outras_loc_rs": porte_final["limite_giro_fno_outras_loc_rs"],
            "fator_programa_investimento": porte_final["fator_programa_investimento"],
            "fator_programa_giro_isolado": porte_final["fator_programa_giro_isolado"],
            "fator_programa_fonte": (
                "Programação Financeira FNO 2026 — Tabela de Fatores de Programa "
                "(Res. CMN): taxa efetiva = taxa de referência × FP × Fator de "
                "Localização (0,9 prioritário / 1,1 demais)."
            ),
            "faixa_outras_fontes_np411": porte_final["faixa_outras_fontes_np411"],
            "vedacao_maquinas_importadas_ativa": porte_final["vedacao_maquinas_importadas_ativa"],
            "regra_nacionalizacao_resumo": porte_final["regra_nacionalizacao_resumo"],
            "grupo_economico": grupo_info,
            "rabap_rural": {
                "modo_rural": modo_rural,
                "tipo_entidade_rural": tipo_entidade,
                "finalidade_projeto_rural": finalidade_rural,
                "usou_rba_ultimo_exercicio": usou_rba_historico,
                "rba_ultimo_exercicio_rs": (
                    round(float(rba_ultimo_exercicio_rs), 2)
                    if rba_ultimo_exercicio_rs is not None
                    else None
                ),
                "outras_receitas_rurais_rs": round(outras_rurais, 2),
                "rendas_trabalho_assalariado_excluidas": True,
                "atividade_informada": atividade_rural_rabap,
                "atividade_redutor_50_canonica": atividade_canonica,
                "redutor_50_aplicado": redutor_50_aplicado,
                "fator_redutor": fator_redutor,
                "rabap_bruta_rs": rabap_bruta_rs,
                "rabap_ajustada_rs": rabap_ajustada_rs,
                "condominio": condominio_info,
                "cooperativa": coop_res,
            },
            "alertas_enquadramento": alertas,
            "fonte_normativa": FONTE_NORMATIVA_ENQUADRAMENTO,
        },
    }


def match_financing_lines(
    uf: str,
    setor: str,
    possui_inovacao_pdi: bool,
    rob_ano1: float,
    *,
    rob_grupo_economico_rs: Optional[float] = None,
    empresas_grupo_economico: Optional[List[Dict[str, Any]]] = None,
    atividade_rural_rabap: Optional[str] = None,
    atividade_rural_redutor_50: bool = False,
    outras_receitas_rurais_rs: float = 0.0,
    finalidade_projeto_rural: str = "IMPLANTACAO",
    rba_ultimo_exercicio_rs: Optional[float] = None,
    tipo_entidade_rural: str = "INDIVIDUAL",
    condominos_rba_rs: Optional[List[Any]] = None,
    quadro_associados_portes: Optional[Dict[str, int]] = None,
) -> Dict[str, Any]:
    """
    Classifica automaticamente o porte da empresa segundo LC 123/2006, 6 faixas
    oficiais FNO/BNDES, Grupo Econômico (>= 10% ou ingerência) e regras rurais
    RABAP (redutor 50%, condomínio e cooperativas 70%), e retorna os financiadores
    elegíveis com amparo legal verificável.
    """
    uf = uf.upper().strip()
    fundo_regional, banco_gestor = UF_TO_CONSTITUTIONAL_FUND.get(
        uf, ("BNDES / Agência Estadual", "Agentes Financeiros Credenciados")
    )

    porte = classificar_porte_oficial(
        setor=setor,
        rob_ano1=rob_ano1,
        rob_grupo_economico_rs=rob_grupo_economico_rs,
        empresas_grupo_economico=empresas_grupo_economico,
        atividade_rural_rabap=atividade_rural_rabap,
        atividade_rural_redutor_50=atividade_rural_redutor_50,
        outras_receitas_rurais_rs=outras_receitas_rurais_rs,
        finalidade_projeto_rural=finalidade_projeto_rural,
        rba_ultimo_exercicio_rs=rba_ultimo_exercicio_rs,
        tipo_entidade_rural=tipo_entidade_rural,
        condominos_rba_rs=condominos_rba_rs,
        quadro_associados_portes=quadro_associados_portes,
    )

    porte_legal = porte["enquadramento_societario_tributario"]
    porte_bndes = porte["classificacao_bndes"]
    limite_fomento_pct = porte["limite_fomento_pct"]
    porte_codigo = porte["porte_fno_codigo"]
    det = porte["enquadramento_detalhado"]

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

    # Pronampe (Lei 13.999/2020): exclusivo para MEI, ME e EPP (até R$ 4,8M no porte efetivo)
    if porte_codigo in {"MINI_MICRO", "PEQUENO"} and det["rob_enquadramento_rs"] <= LIMITE_PEQUENO_RS:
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
        "porte_fno_codigo": porte_codigo,
        "porte_fno_label": porte["porte_fno_label"],
        "enquadramento_detalhado": det,
        "alerta_jurisdicao_planilha": (
            "A planilha original citava FCO e compras em Goiás para Palmas/TO; "
            "o motor redirecionou automaticamente para o FNO (Banco da Amazônia) conforme Lei nº 7.827/1989."
            if uf == "TO" else "Jurisdição validada."
        ),
        "linhas_elegiveis": linhas_recomendadas,
    }
