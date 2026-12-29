"""Módulo de Políticas de Desenvolvimento Regional e Incentivos Fiscais (Tocantins 2045 / PNDR / FNO).

Implementa a avaliação algorítmica de:
- Enquadramento na PNDR III (Decreto Federal nº 11.962/2024; Portaria MIDR nº 3.934/2025) e diretrizes FNO/BASA;
- Catálogo oficial das 7 leis estaduais de incentivos fiscais de ICMS do Tocantins (SICS-TO):
  1. PROINDÚSTRIA — Lei Estadual nº 1.385/2003 (Indústria: isenções + crédito presumido de 75% do ICMS apurado);
  2. Comércio via Internet / Correspondência — Lei Estadual nº 1.641/2005 (ICMS efetivo de 1% interestadual; 5 anos);
  3. Complexos Agroindustriais — Lei Estadual nº 1.695/2006 (aves, suínos, caprinos, ovinos e ovos);
  4. Atacadista Farmacêutico — Lei Estadual nº 1.790/2007 (70% transporte + 1% importação + ressarcimento);
  5. Indústria de Confecção — Lei Estadual nº 2.229/2009 (isenção de ICMS em MP/insumos/ativo fixo);
  6. PROLOGÍSTICA — Lei Estadual nº 2.679/2012 alterada pela Lei Estadual nº 3.074/2016 (75% saldo devedor + portos);
  7. PROSPERAR — Lei Estadual nº 1.355/2002 (restrito exclusivamente à indústria do turismo);
- Incentivo federal FINAM / SUDAM (Lei Federal nº 9.532/1997 — Amazônia Legal, exclusivo Lucro Real);
- Alerta obrigatório de transição tributária ICMS → IBS (2029–2032, EC nº 132/2023 e LC nº 214/2025);
- Score de Impacto Regional e Alinhamento Estratégico Tocantins 2045.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Any, Dict, List, Optional

from src import fno2026
from src.engine import MinimumViableProjectInputs
from src.territorial import get_municipality_profile

FONTE_OFICIAL_SICS_TO = "https://www.to.gov.br/sics/incentivos-fiscais/6b9wypu38j6p"

UFS_AMAZONIA_LEGAL = frozenset({"AC", "AM", "AP", "MA", "MT", "PA", "RO", "RR", "TO"})

ALERTA_TRANSICAO_IBS_2029_2032: Dict[str, Any] = {
    "ativo": True,
    "periodo_transicao": "2029-2032",
    "ano_extincao_icms": 2033,
    "base_legal": "EC nº 132/2023 e LC nº 214/2025 (arts. 343–348)",
    "cronograma_reducao_icms_pct": {
        "2029": 90.0,
        "2030": 80.0,
        "2031": 70.0,
        "2032": 60.0,
        "2033": 0.0,
    },
    "mensagem": (
        "Atenção — Reforma Tributária (EC nº 132/2023 e LC nº 214/2025): os incentivos estaduais de ICMS "
        "do Tocantins (leis SICS-TO) sofrem redução gradual entre 2029 e 2032 (90% → 60% do ICMS) com extinção "
        "definitiva do ICMS em 2033. Benefícios fiscais de ICMS não se perpetuam automaticamente no IBS "
        "pós-2032; projetos de longo prazo devem ser validados também sob o regime IVA Dual."
    ),
}

# Catálogo oficial das 7 leis estaduais de incentivos fiscais de ICMS do Tocantins (SICS-TO)
LEIS_INCENTIVOS_ICMS_TO: List[Dict[str, Any]] = [
    {
        "codigo": "PROINDUSTRIA",
        "programa": "PROINDÚSTRIA",
        "nome_completo": "Programa de Industrialização Direcionada (PROINDÚSTRIA)",
        "lei": "Lei Estadual nº 1.385/2003",
        "data_lei": "2003-07",
        "setor_alvo": "Indústria",
        "beneficios": (
            "Isenção de ICMS sobre transporte interestadual/intermunicipal e comunicação, matéria-prima e insumos "
            "industriais (mantido crédito do remetente), bens de ativo fixo (operações internas e importação), "
            "energia elétrica e vendas a órgãos públicos; crédito fiscal presumido de 75% sobre o ICMS apurado "
            "em escrituração fiscal própria e 100% sobre o ICMS no transporte interestadual com produtos industrializados."
        ),
        "condicoes": "Indústrias enquadradas no programa estadual junto à SICS-TO / CDE-TO e TARE-TO na SEFAZ-TO.",
        "cnaes_prefixos": [f"{d:02d}" for d in range(10, 34)],  # Seção C CNAE 2.0 (Indústrias de Transformação)
        "fonte": FONTE_OFICIAL_SICS_TO,
    },
    {
        "codigo": "LEI_INTERNET_1641",
        "programa": "Comércio via Internet / Correspondência",
        "nome_completo": "Incentivo ao Comércio via Internet ou Correspondência",
        "lei": "Lei Estadual nº 1.641/2005",
        "data_lei": "2005",
        "setor_alvo": "Comércio via Internet ou Correspondência (E-Commerce)",
        "beneficios": (
            "Crédito fiscal presumido de forma que o ICMS efetivo seja de apenas 1% nas vendas para outros Estados brasileiros."
        ),
        "condicoes": (
            "Pessoa jurídica regularmente inscrita no cadastro de contribuintes do Tocantins, com obrigação de "
            "permanência mínima de 5 anos estabelecida e operando no Estado."
        ),
        "cnaes_prefixos": ["4791"],
        "fonte": FONTE_OFICIAL_SICS_TO,
    },
    {
        "codigo": "LEI_AGROINDUSTRIA_1695",
        "programa": "Complexos Agroindustriais",
        "nome_completo": "Incentivo a Complexos Agroindustriais (Aves, Suínos, Caprinos, Ovinos e Ovos)",
        "lei": "Lei Estadual nº 1.695/2006",
        "data_lei": "2006-06",
        "setor_alvo": "Agronegócio — Complexos Agroindustriais (aves, suínos, caprinos, ovinos e ovos)",
        "beneficios": (
            "Crédito presumido de 16,5% da base de cálculo nas operações internas com produtos resultantes do abate "
            "(aves e gado em geral) e ração; 11,5% do valor da operação nas saídas interestaduais com ovos férteis "
            "ou não, pintos de 1 dia e produtos de abate; e 11% nas saídas interestaduais de aves vivas."
        ),
        "condicoes": "Complexos agroindustriais de industrialização e comercialização de aves, suínos, caprinos, ovinos e ovos.",
        "cnaes_prefixos": ["1012", "0153", "0154", "0155"],
        "fonte": FONTE_OFICIAL_SICS_TO,
    },
    {
        "codigo": "LEI_FARMACEUTICO_1790",
        "programa": "Atacadista Farmacêutico",
        "nome_completo": "Incentivo ao Comércio Atacadista de Produtos Farmacêuticos",
        "lei": "Lei Estadual nº 1.790/2007",
        "data_lei": "2007-05-15",
        "setor_alvo": "Comércio Atacadista de Produtos Farmacêuticos",
        "beneficios": (
            "Crédito fiscal presumido de 70% sobre o ICMS apurado no transporte interestadual e intermunicipal; "
            "redução da base de cálculo nas importações para revenda resultando em 1% de ICMS; e ressarcimento "
            "do ICMS retido e recolhido ao Tocantins na entrada de mercadorias."
        ),
        "condicoes": "Contribuinte com atividade econômica no comércio atacadista de produtos farmacêuticos no TO.",
        "cnaes_prefixos": ["4644"],
        "fonte": FONTE_OFICIAL_SICS_TO,
    },
    {
        "codigo": "LEI_CONFECCAO_2229",
        "programa": "Indústria de Confecção",
        "nome_completo": "Incentivo à Indústria de Confecção do Tocantins",
        "lei": "Lei Estadual nº 2.229/2009",
        "data_lei": "2009-12-03",
        "setor_alvo": "Indústria de Confecção",
        "beneficios": (
            "Isenção do ICMS nas operações internas e importações para matéria-prima, insumos e produtos "
            "industrializados (acabados ou semielaborados) utilizados na industrialização, máquinas e equipamentos "
            "para ativo fixo, vendas internas a órgãos públicos e transporte interno com produtos industrializados."
        ),
        "condicoes": "Indústrias de confecção instaladas no Estado do Tocantins.",
        "cnaes_prefixos": ["14"],
        "fonte": FONTE_OFICIAL_SICS_TO,
    },
    {
        "codigo": "PROLOGISTICA",
        "programa": "PROLOGÍSTICA",
        "nome_completo": "Programa de Apoio à Logística, Distribuição, Transporte Aéreo e Portos (PROLOGÍSTICA)",
        "lei": "Lei Estadual nº 2.679/2012 (alterada pela Lei Estadual nº 3.074/2016)",
        "data_lei": "2012-12",
        "setor_alvo": "Logística, Distribuição, Transporte Aéreo e Instalações Portuárias (Rios Tocantins e Araguaia)",
        "beneficios": (
            "Crédito fiscal presumido de 75% aplicado sobre o saldo devedor do ICMS nas operações internas e "
            "interestaduais, alcançando também instalações portuárias nos rios Tocantins e Araguaia (Lei nº 3.074/2016)."
        ),
        "condicoes": (
            "Empresas de logística, transporte aéreo, estocagem/distribuição de produtos sujeitos a Agências "
            "Reguladoras e portos fluviais; condicionado ao recolhimento tempestivo do imposto devido no calendário fiscal."
        ),
        "cnaes_prefixos": ["49", "50", "51", "52"],
        "fonte": FONTE_OFICIAL_SICS_TO,
    },
    {
        "codigo": "PROSPERAR",
        "programa": "PROSPERAR",
        "nome_completo": "Programa Estadual de Incentivo à Indústria do Turismo (PROSPERAR)",
        "lei": "Lei Estadual nº 1.355/2002",
        "data_lei": "2002-12-19",
        "setor_alvo": "Turismo (Ecoturismo, Turismo de Aventura e Serviços Turísticos)",
        "beneficios": (
            "Incentivos fiscais estaduais voltados ao desenvolvimento da atividade turística (ecoturismo, turismo "
            "de aventura, geração de emprego, renda e redistribuição de riquezas no Estado)."
        ),
        "condicoes": "Restrito exclusivamente a empreendimentos da indústria do turismo no Tocantins (não aplicável a indústria manufatureira ou comércio genérico).",
        "cnaes_prefixos": ["55", "79", "932"],
        "fonte": FONTE_OFICIAL_SICS_TO,
    },
]

_LEIS_BY_CODE: Dict[str, Dict[str, Any]] = {item["codigo"]: item for item in LEIS_INCENTIVOS_ICMS_TO}


def _norm_text(value: Optional[str]) -> str:
    if not value:
        return ""
    text = unicodedata.normalize("NFKD", str(value))
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return text.lower().strip()


def _cnae_digits(cnae: Optional[str]) -> str:
    if not cnae:
        return ""
    return re.sub(r"\D", "", str(cnae))


def _has_any_kw(text_norm: str, keywords: tuple[str, ...]) -> bool:
    return any(re.search(rf"\b{re.escape(kw)}", text_norm) is not None for kw in keywords)


def _has_cnae_prefix(digits: str, prefixes: tuple[str, ...]) -> bool:
    return bool(digits) and any(digits.startswith(p) for p in prefixes)


def evaluate_finam_sudam_incentive(inputs: MinimumViableProjectInputs) -> Dict[str, Any]:
    """Avalia elegibilidade ao incentivo federal FINAM / SUDAM (Lei nº 9.532/1997).

    Guarda obrigatória: empresas no Simples Nacional ou Lucro Presumido NÃO são
    elegíveis — exige apuração pelo Lucro Real (ou lucro estimado) na Amazônia Legal.
    """
    uf = str(getattr(inputs, "uf", "TO") or "TO").strip().upper()
    regime_raw = str(getattr(inputs, "regime_tributario", "legado") or "legado").strip().lower()
    uf_amazonia_legal = uf in UFS_AMAZONIA_LEGAL
    regime_lucro_real = regime_raw in ("lucro_real", "lucro_estimado")
    elegivel = uf_amazonia_legal and regime_lucro_real

    if not uf_amazonia_legal:
        motivo = (
            f"UF '{uf}' fora da área de atuação da Amazônia Legal / SUDAM "
            "(AC, AM, AP, MA, MT, PA, RO, RR, TO)."
        )
    elif regime_lucro_real:
        motivo = (
            "Elegível ao FINAM / SUDAM (Lei Federal nº 9.532/1997): empreendimento na Amazônia Legal "
            "tributado pelo Lucro Real, habilitado à destinação de 18% do IR ao FINAM e redução de 75% do IRPJ."
        )
    else:
        motivo = (
            f"Inelegível no regime tributário atual ('{regime_raw}'): os benefícios do FINAM e a redução de "
            "75% do IRPJ (Lei Federal nº 9.532/1997) são exclusivos para pessoas jurídicas tributadas pelo "
            "Lucro Real (ou lucro estimado), vedados ao Simples Nacional e ao Lucro Presumido."
        )

    return {
        "programa": "FINAM / SUDAM (Amazônia Legal)",
        "base_legal": "Lei Federal nº 9.532/1997",
        "uf": uf,
        "uf_amazonia_legal": uf_amazonia_legal,
        "regime_tributario_informado": regime_raw,
        "exige_lucro_real": True,
        "elegivel": elegivel,
        "motivo_enquadramento": motivo,
        "destinacao_ir_finam_pct": 18.0 if elegivel else 0.0,
        "reducao_irpj_pct": 75.0 if elegivel else 0.0,
        "beneficios_normativos": {
            "destinacao_ir_finam_pct": 18.0,
            "reducao_irpj_pct": 75.0,
            "modalidades": ["implantação", "modernização", "ampliação", "diversificação"],
        },
        "requisitos_basa": [
            "Relatório de Análise ADA/SUDAM",
            "Declaração/Certidão de Regularidade junto à CVM e ao FINAM/UGEFIN (NP 438 — Anexo 11)",
        ],
        "fonte_oficial": FONTE_OFICIAL_SICS_TO,
    }


def evaluate_to_icms_incentives(inputs: MinimumViableProjectInputs) -> Dict[str, Any]:
    """Enquadra o projeto nas 7 leis estaduais de incentivos fiscais de ICMS do Tocantins (SICS-TO).

    Regras oficiais (`conhecimento/07-incentivos-fiscais-distritos-industriais-to-sics.md`):
    - Aplicável exclusivamente a empreendimentos no Estado do Tocantins (UF == "TO").
    - PROSPERAR (Lei nº 1.355/2002) é restrito exclusivamente à indústria do turismo.
    - PROINDÚSTRIA (Lei nº 1.385/2003) concede isenções e crédito presumido de 75% do ICMS apurado para indústrias.
    - Inclui as demais 5 leis setoriais (Internet 1.641/2005, Agroindústria 1.695/2006, Farmacêutico 1.790/2007,
      Confecção 2.229/2009 e PROLOGÍSTICA 2.679/2012 + 3.074/2016) e o alerta de transição IBS 2029–2032.
    """
    uf = str(getattr(inputs, "uf", "TO") or "TO").strip().upper()
    setor_norm = _norm_text(getattr(inputs, "setor", "INDUSTRIA")).upper()
    cnae_dig = _cnae_digits(getattr(inputs, "cnae_principal", None))
    texto_atividade = " ".join(
        filter(
            None,
            [
                _norm_text(getattr(inputs, "produto_principal", "")),
                _norm_text(getattr(inputs, "razao_social", "")),
            ],
        )
    )
    aliquota_nominal_pct = round(float(getattr(inputs, "aliquota_icms_vendas", 0.17) or 0.17) * 100.0, 2)

    matched_codes: List[str] = []

    if uf == "TO":
        # 1. PROSPERAR — Lei nº 1.355/2002 (RESTRITO A TURISMO)
        is_turismo = (
            setor_norm in {"TURISMO", "HOTELARIA", "ECOTURISMO"}
            or "TURISM" in setor_norm
            or _has_cnae_prefix(cnae_dig, ("55", "79", "932"))
            or _has_any_kw(
                texto_atividade,
                (
                    "turism",
                    "ecoturism",
                    "pousada",
                    "hotel",
                    "resort",
                    "agencia de viag",
                    "operadora turistic",
                    "passeio turistic",
                    "parque aquatico",
                ),
            )
        )
        if is_turismo:
            matched_codes.append("PROSPERAR")

        # 2. Comércio via Internet ou Correspondência — Lei nº 1.641/2005
        is_internet = (
            setor_norm in {"ECOMMERCE", "INTERNET", "COMERCIO_ELETRONICO"}
            or _has_cnae_prefix(cnae_dig, ("4791",))
            or _has_any_kw(
                texto_atividade,
                (
                    "e-commerce",
                    "ecommerce",
                    "comercio eletronico",
                    "loja virtual",
                    "venda online",
                    "vendas online",
                    "venda pela internet",
                    "vendas pela internet",
                    "correspondencia",
                    "marketplace",
                ),
            )
        )
        if is_internet:
            matched_codes.append("LEI_INTERNET_1641")

        # 3. Complexos Agroindustriais (aves, suínos, caprinos, ovinos e ovos) — Lei nº 1.695/2006
        is_agro_1695 = (
            _has_cnae_prefix(cnae_dig, ("1012", "0153", "0154", "0155"))
            or _has_any_kw(
                texto_atividade,
                (
                    "aves",
                    "frango",
                    "avicult",
                    "suino",
                    "suinocult",
                    "caprino",
                    "ovino",
                    "ovos",
                    "pintos",
                    "complexo agroindustrial",
                ),
            )
        )
        if is_agro_1695:
            matched_codes.append("LEI_AGROINDUSTRIA_1695")

        # 4. Atacadista Farmacêutico — Lei nº 1.790/2007
        is_farma = (
            _has_cnae_prefix(cnae_dig, ("4644",))
            or _has_any_kw(
                texto_atividade,
                (
                    "farmaceutic",
                    "medicament",
                    "atacadista farm",
                    "distribuidora de remedio",
                    "drogaria atacad",
                ),
            )
        )
        if is_farma:
            matched_codes.append("LEI_FARMACEUTICO_1790")

        # 5. Indústria de Confecção — Lei nº 2.229/2009
        is_confeccao = (
            _has_cnae_prefix(cnae_dig, ("14",))
            or _has_any_kw(
                texto_atividade,
                (
                    "confecc",
                    "vestuario",
                    "camisaria",
                    "malharia",
                    "uniforme",
                    "faccao textil",
                    "moda textil",
                ),
            )
        )
        if is_confeccao:
            matched_codes.append("LEI_CONFECCAO_2229")

        # 6. PROLOGÍSTICA — Lei nº 2.679/2012 alterada pela Lei nº 3.074/2016
        is_logistica = (
            setor_norm in {"LOGISTICA", "TRANSPORTE", "PORTOS"}
            or _has_cnae_prefix(cnae_dig, ("49", "50", "51", "52"))
            or _has_any_kw(
                texto_atividade,
                (
                    "logistica",
                    "centro de distribuicao",
                    "transporte aereo",
                    "portuar",
                    "porto fluvial",
                    "armazenagem",
                    "armazem geral",
                    "estocagem",
                ),
            )
        )
        if is_logistica:
            matched_codes.append("PROLOGISTICA")

        # 7. PROINDÚSTRIA — Lei nº 1.385/2003 (Indústria e agroindústria transformadora)
        cnae_div_2d = int(cnae_dig[:2]) if len(cnae_dig) >= 2 else -1
        is_cnae_industria = 10 <= cnae_div_2d <= 33
        is_agro_industrializada = setor_norm == "AGROPECUARIA" and _has_any_kw(
            texto_atividade,
            (
                "frigorific",
                "charque",
                "laticin",
                "queij",
                "farinha",
                "abate",
                "beneficiament",
                "agroindustr",
                "processament",
                "racao",
                "esmagador",
            ),
        )
        is_industria = (
            setor_norm in {"INDUSTRIA", "AGROINDUSTRIA"}
            or is_cnae_industria
            or is_agro_industrializada
            or is_confeccao
        )
        # Se CNAE pertence explicitamente a outro setor não-industrial (turismo, e-commerce, farma, logística)
        # sem CNAE industrial, não adiciona PROINDÚSTRIA por engano.
        if is_industria and not (is_turismo and not is_cnae_industria and setor_norm not in {"INDUSTRIA", "AGROINDUSTRIA"}):
            matched_codes.append("PROINDUSTRIA")

    # Monta detalhes calculados de cada lei aplicável
    leis_aplicaveis: List[Dict[str, Any]] = []
    for code in matched_codes:
        meta = dict(_LEIS_BY_CODE[code])
        if code == "PROINDUSTRIA":
            meta["aliquota_efetiva_estimada_pct"] = round(aliquota_nominal_pct * 0.25, 2)
            meta["mecanismo_calculo"] = "Crédito fiscal presumido de 75% sobre o ICMS apurado (+ isenções de MP, ativo fixo, energia e importação)."
        elif code == "PROLOGISTICA":
            meta["aliquota_efetiva_estimada_pct"] = round(aliquota_nominal_pct * 0.25, 2)
            meta["mecanismo_calculo"] = "Crédito fiscal presumido de 75% sobre o saldo devedor de ICMS (condicionado ao recolhimento tempestivo)."
        elif code == "LEI_INTERNET_1641":
            meta["aliquota_efetiva_estimada_pct"] = 1.0
            meta["mecanismo_calculo"] = "Crédito fiscal presumido resultando em ICMS efetivo de 1% nas vendas interestaduais (permanência mínima de 5 anos no TO)."
        elif code == "LEI_FARMACEUTICO_1790":
            meta["aliquota_efetiva_estimada_pct"] = 1.0
            meta["mecanismo_calculo"] = "Redução de base na importação para revenda resultando em 1% de ICMS + crédito presumido de 70% no transporte + ressarcimento de ICMS retido."
        elif code == "LEI_AGROINDUSTRIA_1695":
            meta["aliquota_efetiva_estimada_pct"] = round(max(0.0, aliquota_nominal_pct - 16.5), 2)
            meta["mecanismo_calculo"] = "Crédito presumido de 16,5% (operações internas de abate/ração), 11,5% (saídas interestaduais ovos/pintos/abate) e 11% (aves vivas)."
        elif code == "LEI_CONFECCAO_2229":
            meta["aliquota_efetiva_estimada_pct"] = round(aliquota_nominal_pct * 0.25, 2) if "PROINDUSTRIA" in matched_codes else 0.0
            meta["mecanismo_calculo"] = "Isenção de ICMS sobre MP, insumos, ativo fixo, vendas internas a órgãos públicos e transporte interno (combinável com opção industrial em TARE-TO)."
        elif code == "PROSPERAR":
            meta["aliquota_efetiva_estimada_pct"] = None
            meta["mecanismo_calculo"] = "Incentivos fiscais específicos da indústria do turismo (Lei nº 1.355/2002), parametrizados por projeto no CDE-TO / TARE-TO."
        leis_aplicaveis.append(meta)

    elegivel_proindustria = "PROINDUSTRIA" in matched_codes
    elegivel_prosperar = "PROSPERAR" in matched_codes

    # Alíquota efetiva recomendada: menor taxa numérica dentre as leis elegíveis (ou nominal se nenhuma)
    taxas_numericas = [
        float(item["aliquota_efetiva_estimada_pct"])
        for item in leis_aplicaveis
        if item.get("aliquota_efetiva_estimada_pct") is not None
    ]
    if taxas_numericas:
        aliquota_efetiva_recomendada_pct = round(min(taxas_numericas), 2)
    else:
        aliquota_efetiva_recomendada_pct = aliquota_nominal_pct

    principal = leis_aplicaveis[0] if leis_aplicaveis else None
    programas_elegiveis = [item["programa"] for item in leis_aplicaveis]

    if principal is not None:
        beneficio_estimado = f"{principal['programa']} ({principal['lei']}): {principal['mecanismo_calculo']}"
    elif uf != "TO":
        beneficio_estimado = (
            f"Empreendimento localizado em {uf}: fora da jurisdição das 7 leis estaduais de ICMS do Tocantins (SICS-TO)."
        )
    else:
        beneficio_estimado = (
            "Nenhuma das 7 leis estaduais específicas de ICMS do Tocantins (SICS-TO) enquadrada automaticamente "
            "para este setor/CNAE; verificar enquadramento específico junto à SICS-TO / SEFAZ-TO."
        )

    return {
        "uf": uf,
        "elegivel": len(leis_aplicaveis) > 0,
        "programas_elegiveis": programas_elegiveis,
        "leis_aplicaveis": leis_aplicaveis,
        "catalogo_7_leis_to_total": len(LEIS_INCENTIVOS_ICMS_TO),
        "programa_principal": principal["programa"] if principal else None,
        "lei_principal": principal["lei"] if principal else None,
        "aliquota_icms_nominal_pct": aliquota_nominal_pct,
        "aliquota_efetiva_recomendada_pct": aliquota_efetiva_recomendada_pct,
        "aliquota_efetiva_com_proindustria_pct": round(aliquota_nominal_pct * 0.25, 2) if elegivel_proindustria else None,
        "aliquota_efetiva_com_prosperar_pct": None,
        "elegivel_proindustria": elegivel_proindustria,
        "elegivel_prosperar": elegivel_prosperar,
        "restricao_prosperar": (
            "PROSPERAR (Lei Estadual nº 1.355/2002) é restrito exclusivamente à indústria do turismo no Tocantins."
        ),
        "beneficio_estimado": beneficio_estimado,
        "alerta_transicao_ibs_2029_2032": dict(ALERTA_TRANSICAO_IBS_2029_2032),
        "fonte_oficial": FONTE_OFICIAL_SICS_TO,
    }


def evaluate_regional_policy_benefits(
    inputs: MinimumViableProjectInputs,
    evaluated_result: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Avalia os impactos e benefícios das políticas de desenvolvimento regional
    (PNDR, FNO, 7 leis estaduais de ICMS do Tocantins e FINAM/SUDAM) sobre o projeto analisado.
    """
    mun_profile = get_municipality_profile(inputs.municipio) or {
        "nome": inputs.municipio,
        "regiao": "Central",
        "tipologia_pndr": "Média Renda",
        "vocacao_principal": "Agropecuária e Serviços",
        "prioritario_fno": True,
        "incentivos_estaduais": [],
    }

    tipologia = mun_profile.get("tipologia_pndr", "Média Renda")
    is_baixa_renda = "Baixa" in tipologia
    is_alta_renda = "Alta" in tipologia

    # 1. Parâmetros Oficiais de Financiamento FNO (PNDR III + Plano de Aplicação)
    #    Limite de participação: Quadro 3 do Plano, por porte e tipologia (fno2026.participacao).
    #    Fator de Localização 0,9 (prioritários: baixa renda em qualquer
    #    dinamismo, ou média renda e baixo/médio dinamismo) ou 1,1 (demais),
    #    multiplicando os encargos da operação.
    enq = (evaluated_result or {}).get("enquadramento_e_financiadores") or {}
    limite = fno2026.participacao(tipologia, enq.get("porte_fno_codigo"), inputs.setor) or fno2026.participacao("Média Renda")
    teto_fixos_pct = limite["pct"]
    prioritario_fno = bool(mun_profile.get("prioritario_fno", True))
    if is_alta_renda:
        carencia_recomendada_meses = 24
    else:  # baixa ou média renda — mesmo teto oficial de participação
        carencia_recomendada_meses = 48 if is_baixa_renda else 36
    if prioritario_fno:
        fator_localizacao = 0.9
        prioridade_bancaria = "MÁXIMA (Município Prioritário FNO — Fator de Localização 0,9)"
    else:
        fator_localizacao = 1.1
        prioridade_bancaria = "PADRÃO (Fator de Localização 1,1 — fora da reserva FNO)"

    # 2. Bônus de Adimplência FNO (Redução de 15% na taxa contratual)
    taxa_nominal_pct = inputs.taxa_juros_anual_pos_carencia * 100.0
    taxa_com_bonus_pct = taxa_nominal_pct * 0.85
    desconto_taxa_pct = taxa_nominal_pct - taxa_com_bonus_pct

    # 3. Incentivos Fiscais Estaduais do Tocantins (7 leis SICS-TO) + Federal FINAM/SUDAM
    incentivos_to = evaluate_to_icms_incentives(inputs)
    finam_sudam = evaluate_finam_sudam_incentive(inputs)

    # 4. Cálculo do Score de Impacto Regional Tocantins 2045 (0 a 100)
    # 4.1 Sub-score PNDR
    score_pndr = 100.0 if is_baixa_renda else (75.0 if not is_alta_renda else 50.0)

    # 4.2 Sub-score Verticalização Agropecuária / Industrial
    if inputs.setor == "INDUSTRIA":
        score_verticalizacao = 100.0
    elif inputs.setor == "AGROPECUARIA":
        score_verticalizacao = 85.0
    elif inputs.setor == "INOVACAO_CTI":
        score_verticalizacao = 95.0
    else:
        score_verticalizacao = 60.0

    # 4.3 Sub-score Sustentabilidade / Inovação
    score_sustentabilidade = 100.0 if (inputs.possui_inovacao_pdi or "SUSTENTABILIDADE" in inputs.vetor_tocantins_2045_code) else 75.0

    # 4.4 Sub-score Eficiência de Geração de Emprego
    folha_total = inputs.folha_direta_anual_rs + inputs.folha_indireta_anual_rs
    capex_total = inputs.maquinas_equipamentos_total_rs + inputs.obras_civis_total_rs
    custo_por_emprego_estimado = (capex_total / max(1.0, (folha_total / 25000.0))) if folha_total > 0 else 50000.0
    # Meta histórica PROGER-TO: US$ 1.000 / ~R$ 5.500 por emprego.
    if custo_por_emprego_estimado <= 30000.0:
        score_emprego = 100.0
    elif custo_por_emprego_estimado <= 60000.0:
        score_emprego = 85.0
    else:
        score_emprego = 70.0

    # Ponderação do Score Final
    score_final = (
        0.30 * score_pndr +
        0.30 * score_emprego +
        0.20 * score_verticalizacao +
        0.20 * score_sustentabilidade
    )
    score_final = round(score_final, 1)

    if score_final >= 80.0:
        classificacao_prioridade = "ALTA PRIORIDADE (Fomento Estratégico Tocantins 2045)"
        selo_status = "PROJETO_ESTRATEGICO_QUALIFICADO"
    elif score_final >= 65.0:
        classificacao_prioridade = "MÉDIA PRIORIDADE (Apto para FNO Convencional)"
        selo_status = "PROJETO_ELEGIVEL"
    else:
        classificacao_prioridade = "REGULAR (Exige Reforço em Mão de Obra ou Sustentabilidade)"
        selo_status = "PROJETO_REGULAR"

    # 5. Emissão do Parecer Socioeconômico Formal
    uf = str(getattr(inputs, "uf", "TO") or "TO").strip().upper()
    if incentivos_to["elegivel"]:
        trecho_incentivo = (
            f"Recomenda-se pleitear enquadramento estadual em {incentivos_to['programa_principal']} "
            f"({incentivos_to['lei_principal']}) junto à SICS-TO / SEFAZ-TO, observada a transição gradual "
            "do ICMS para o IBS entre 2029 e 2032 (EC nº 132/2023 e LC nº 214/2025), bem como o bônus de "
            "adimplência do Banco da Amazônia."
        )
    else:
        trecho_incentivo = (
            "Não foi identificado enquadramento automático nas 7 leis estaduais específicas de ICMS do Tocantins "
            "para o setor/CNAE/UF informados; recomenda-se aproveitar o bônus de adimplência do Banco da Amazônia."
        )

    if finam_sudam["elegivel"]:
        trecho_finam = (
            " Por estar na Amazônia Legal sob Lucro Real, o projeto também é elegível ao incentivo federal "
            "FINAM/SUDAM (Lei nº 9.532/1997: destinação de 18% do IR e redução de 75% do IRPJ)."
        )
    else:
        trecho_finam = ""

    # O cálculo aceita qualquer giro: sem dizer, o texto citava um teto que a conta não seguia.
    giro = fno2026.giro_do_resultado(evaluated_result or {}, inputs)
    trecho_giro = f"{giro['texto']} " if giro else (
        f"O giro associado vai até 1/3 do financiamento total nas linhas empresariais ({fno2026.FONTE_GIRO}). ")

    parecer_texto = (
        f"O empreendimento em {inputs.municipio}/{uf} enquadra-se na tipologia '{tipologia}' da PNDR "
        f"(Decreto nº 11.962/2024 / PNDR III), e o FNO pode financiar {limite['texto']} ({limite['fonte']}). "
        f"{trecho_giro}"
        f"O Fator de Localização aplicável aos encargos é {fator_localizacao:.1f} "
        f"({'município prioritário' if prioritario_fno else 'município não prioritário'}). "
        f"O alinhamento ao vetor '{inputs.vetor_tocantins_2045_code}' e a geração de empregos na cadeia de "
        f"'{inputs.produto_principal}' resultaram em Score Regional de {score_final}/100 ({classificacao_prioridade}). "
        f"{trecho_incentivo}{trecho_finam}"
    )

    return {
        "municipio": inputs.municipio,
        "microrregiao": mun_profile.get("regiao", "Central"),
        "tipologia_pndr": tipologia,
        "vocacao_predominante": mun_profile.get("vocacao_principal", "Agropecuária"),
        "diretrizes_fno_basa": {
            "prioridade_legal_art159": prioridade_bancaria,
            "prioritario_fno": prioritario_fno,
            "fator_localizacao": fator_localizacao,
            "teto_financiamento_fixos_pct": teto_fixos_pct,
            "teto_financiamento_texto": limite["texto"],
            "teto_financiamento_fonte": limite["fonte"],
            "teto_giro_associado_pct": round(fno2026.teto_giro() * 100.0, 2),
            "teto_giro_associado_base": "financiamento total, nas linhas empresariais",
            "teto_giro_associado_fonte": fno2026.FONTE_GIRO,
            "carencia_recomendada_meses": carencia_recomendada_meses,
            "taxa_nominal_anual_pct": round(taxa_nominal_pct, 2),
            "taxa_com_bonus_adimplencia_pct": round(taxa_com_bonus_pct, 2),
            "desconto_bonus_pct": round(desconto_taxa_pct, 2),
        },
        "incentivos_estaduais_to": incentivos_to,
        "incentivo_federal_finam_sudam": finam_sudam,
        "alerta_transicao_ibs_2029_2032": dict(ALERTA_TRANSICAO_IBS_2029_2032),
        "score_tocantins_2045": {
            "score_total": score_final,
            "classificacao": classificacao_prioridade,
            "selo": selo_status,
            "subscores": {
                "vulnerabilidade_pndr": score_pndr,
                "geracao_emprego": score_emprego,
                "verticalizacao_producao": score_verticalizacao,
                "sustentabilidade_inovacao": score_sustentabilidade,
            },
        },
        "parecer_socioeconomico_formal": parecer_texto,
    }
