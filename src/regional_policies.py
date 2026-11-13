"""Módulo de Políticas de Desenvolvimento Regional e Incentivos Fiscais (Tocantins 2045 / PNDR / FNO).

Implementa a avaliação algorítmica de enquadramento na PNDR (Decreto Federal nº 9.810/2019),
benefícios operacionais do FNO (Banco da Amazônia), incentivos fiscais estaduais
(PROSPERAR - Lei nº 1.385/2003 e PROINDÚSTRIA - Lei nº 1.201/2000) e cálculo do
Score de Impacto Regional e Alinhamento Estratégico Tocantins 2045.
"""

from __future__ import annotations
from typing import Any, Dict, Optional

from src.engine import MinimumViableProjectInputs
from src.territorial import get_municipality_profile


def evaluate_regional_policy_benefits(
    inputs: MinimumViableProjectInputs,
    evaluated_result: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Avalia os impactos e benefícios das políticas de desenvolvimento regional
    (PNDR, FNO, PROSPERAR e PROINDÚSTRIA) sobre o projeto analisado.
    """
    mun_profile = get_municipality_profile(inputs.municipio) or {
        "nome": inputs.municipio,
        "regiao": "Central",
        "tipologia_pndr": "Média Renda",
        "vocacao_principal": "Agropecuária e Serviços",
        "prioritario_fno": True,
        "incentivos_estaduais": ["PROSPERAR"],
    }

    tipologia = mun_profile.get("tipologia_pndr", "Média Renda")
    is_baixa_renda = "Baixa" in tipologia
    is_alta_renda = "Alta" in tipologia

    # 1. Parâmetros Oficiais de Financiamento FNO (PNDR III + Plano de Aplicação)
    #    Limite de participação: até 100% dos itens financiáveis para municípios
    #    de baixa e média renda (e faixa de fronteira); até 80% para alta renda.
    #    Fator de Localização 0,9 (prioritários: baixa renda em qualquer
    #    dinamismo, ou média renda e baixo/médio dinamismo) ou 1,1 (demais),
    #    multiplicando os encargos da operação.
    prioritario_fno = bool(mun_profile.get("prioritario_fno", True))
    if is_alta_renda:
        teto_fixos_pct = 80.0
        teto_giro_associado_pct = 25.0
        carencia_recomendada_meses = 24
    else:  # baixa ou média renda — mesmo teto oficial de participação
        teto_fixos_pct = 100.0
        teto_giro_associado_pct = 35.0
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

    # 3. Incentivos Fiscais Estaduais do Tocantins (PROSPERAR e PROINDÚSTRIA)
    aliquota_icms_nominal_pct = inputs.aliquota_icms_vendas * 100.0
    # PROSPERAR financia até 75% do ICMS apurado
    aliquota_efetiva_prosperar_pct = aliquota_icms_nominal_pct * 0.25
    # PROINDÚSTRIA concede crédito presumido reduzindo carga líquida para ~2%
    aliquota_efetiva_proindustria_pct = 2.0 if inputs.setor in ("INDUSTRIA", "AGROPECUARIA") else aliquota_efetiva_prosperar_pct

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
    parecer_texto = (
        f"O empreendimento em {inputs.municipio}/TO enquadra-se na tipologia '{tipologia}' da PNDR "
        f"(Decreto nº 9.810/2019 / PNDR III), conferindo elegibilidade a teto de financiamento de até {teto_fixos_pct:.0f}% "
        f"das inversões fixas pelo FNO e capital de giro associado de até {teto_giro_associado_pct:.0f}%. "
        f"O Fator de Localização aplicável aos encargos é {fator_localizacao:.1f} "
        f"({'município prioritário' if prioritario_fno else 'município não prioritário'}). "
        f"O alinhamento ao vetor '{inputs.vetor_tocantins_2045_code}' e a geração de empregos na cadeia de "
        f"'{inputs.produto_principal}' resultaram em Score Regional de {score_final}/100 ({classificacao_prioridade}). "
        f"Recomenda-se a adesão ao programa estadual '{mun_profile.get('incentivos_estaduais', ['PROSPERAR'])[0]}' "
        f"para redução da carga tributária efetiva de ICMS e o bônus de adimplência do Banco da Amazônia."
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
            "teto_giro_associado_pct": teto_giro_associado_pct,
            "carencia_recomendada_meses": carencia_recomendada_meses,
            "taxa_nominal_anual_pct": round(taxa_nominal_pct, 2),
            "taxa_com_bonus_adimplencia_pct": round(taxa_com_bonus_pct, 2),
            "desconto_bonus_pct": round(desconto_taxa_pct, 2),
        },
        "incentivos_estaduais_to": {
            "programas_elegiveis": mun_profile.get("incentivos_estaduais", ["PROSPERAR"]),
            "aliquota_icms_nominal_pct": round(aliquota_icms_nominal_pct, 2),
            "aliquota_efetiva_com_prosperar_pct": round(aliquota_efetiva_prosperar_pct, 2),
            "aliquota_efetiva_com_proindustria_pct": round(aliquota_efetiva_proindustria_pct, 2),
            "beneficio_estimado": "Redução de até 75% no desembolso de ICMS corrente via Fundo PROSPERAR",
        },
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
