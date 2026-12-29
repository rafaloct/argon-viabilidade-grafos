"""Motor determinístico Check_up BASA — 12 Travas Oficiais de Crédito (GAP-02).

Implementa a folha oficial ``Check_up`` de
``Planilha_projeto_economico_versao_projetista_agosto_20180.xls``, a trava de
comprometimento da disponibilidade bruta (``Cap_Pag!V27 = 0,70`` e
``FCR.xlsm::CRÍTICA!AB13``, equivalente a DSCR/ICSD mínimo de ``1,43×``) e as
regras de comprometimento/custo do **PRONAF Consolidado V1.1** (p. 26:
``Serviço da Dívida / Fluxo Bruto ≤ 80%`` ≡ DSCR ``1,25×`` e
``Custo / Receita ≤ 60%``, sem reinversão de lucro).

Design aditivo/consultivo: nunca altera os cálculos do Golden Master do
``FinancialViabilityDAG``; consome o dicionário de saída do motor + inputs MVPS
e devolve um pacote 100% determinístico para ``evaluate``, ``credit_review``,
documentos HTML/PDF e planilha XLSX.
"""

from __future__ import annotations

import dataclasses
import math
from typing import Any, Dict, List, Optional

from src import fno2026 as _fno2026
from src import legal as _legal
from src import rules_fno as _rules_fno
from src.legal import (
    DSCR_MINIMO_EQUIVALENTE_FNO,
    DSCR_MINIMO_EQUIVALENTE_PRONAF,
    PISO_COBERTURA_GARANTIA_FNO_PCT,
    TETO_COMPROMETIMENTO_DISPONIBILIDADE_FNO_PCT,
    TETO_COMPROMETIMENTO_DISPONIBILIDADE_PRONAF_PCT,
)

# FILA-GARANT-01 / FILA-RULES-01: teto de comprometimento da disponibilidade
# bruta (70% FNO / 80% PRONAF) e DSCR mínimo equivalente (1,43× / 1,25×) são
# resolvidos no ruleset versionado ``fno.garantia_pisos_comprometimento_basa``
# — indisponível/expirado → baseline legal; adulterado → fail-closed.
_RULE_GARANTIA_PISOS = "fno.garantia_pisos_comprometimento_basa"

# Limiares normativos oficiais (BASA / Planilha Projeto Econômico / PRONAF V1.1)
TETO_GIRO_FINAME_PCT = 30.0
PISO_CAPITAL_SOCIAL_ENDIV_PCT = 30.0
PISO_REDITO_RECEITA_PCT = 10.0
TIR_FAIXA_MIN_PCT = 15.0
TIR_FAIXA_MAX_PCT = 35.0
PN_FAIXA_MIN_PCT = 5.0
PN_FAIXA_MAX_PCT = 40.0
RECEITA_HIST_MIN = 1.0
RECEITA_HIST_MAX = 1.2
LAIR_HIST_MIN = 0.8
LAIR_HIST_MAX = 1.2
PISO_GARANTIA_INICIAL_PCT = PISO_COBERTURA_GARANTIA_FNO_PCT
PISO_GARANTIA_FINAL_PCT = PISO_COBERTURA_GARANTIA_FNO_PCT
TETO_COMPROMETIMENTO_FNO_PCT = TETO_COMPROMETIMENTO_DISPONIBILIDADE_FNO_PCT
DSCR_MINIMO_BASA_FNO = DSCR_MINIMO_EQUIVALENTE_FNO  # 1.43
TETO_COMPROMETIMENTO_PRONAF_PCT = TETO_COMPROMETIMENTO_DISPONIBILIDADE_PRONAF_PCT
DSCR_MINIMO_BASA_PRONAF = DSCR_MINIMO_EQUIVALENTE_PRONAF  # 1.25
TETO_CUSTO_RECEITA_PRONAF_PCT = 60.0

FONTE_NORMATIVA_CHECKUP = (
    "Planilha Oficial BASA (Planilha_projeto_economico_2018.xls::Check_up, "
    "Cap_Pag!V27=0,70), FCR/ProjRural (CRÍTICA!AB13) e Manual PRONAF Consolidado V1.1 (p. 26)"
)


def _num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _as_dict(v: Any) -> Dict[str, Any]:
    return v if isinstance(v, dict) else {}


def _as_list(v: Any) -> List[Any]:
    return list(v) if isinstance(v, (list, tuple)) else []


def _inputs_dict(inp: Any) -> Dict[str, Any]:
    if inp is None:
        return {}
    if dataclasses.is_dataclass(inp):
        try:
            return dataclasses.asdict(inp)
        except Exception:
            return {}
    try:
        return dict(inp)
    except (TypeError, ValueError):
        return {}


def _brl(valor: Any) -> str:
    if not _num(valor):
        return "—"
    return f"R$ {float(valor):,.2f}".replace(",", "\x00").replace(".", ",").replace("\x00", ".")


def _pct(valor: Any, casas: int = 2) -> str:
    if not _num(valor):
        return "—"
    return f"{float(valor):.{casas}f}%".replace(".", ",")


def _ratio(valor: Any, casas: int = 2) -> str:
    if not _num(valor):
        return "—"
    return f"{float(valor):.{casas}f}×".replace(".", ",")


def _resolver_modalidade(inputs_dict: Dict[str, Any]) -> str:
    prog = str(inputs_dict.get("programa_fomento") or "FNO").strip().upper()
    if "PRONAF" in prog:
        return "PRONAF"
    if "FINAME" in prog:
        return "FINAME"
    return "FNO_EMPRESARIAL"


def _extrair_capex_por_categoria(
    result: Dict[str, Any],
    inputs_dict: Dict[str, Any],
) -> Dict[str, float]:
    """Extrai valores de CAPEX por categoria, suportando orçamento discriminado."""
    det = _as_dict(result.get("detalhamento_capex"))
    pre = _as_dict(det.get("categorias_pre_operacionais_rs"))
    itens = _as_list(det.get("itens") or inputs_dict.get("itens_investimento"))

    cats = {
        "terreno": float(inputs_dict.get("terreno_realizado_rs") or 0.0),
        "obras_civis": float(inputs_dict.get("obras_civis_total_rs") or 0.0),
        "maquinas_equipamentos": float(inputs_dict.get("maquinas_equipamentos_total_rs") or 0.0),
        "moveis_utensilios": float(inputs_dict.get("moveis_utensilios_total_rs") or 0.0),
        "veiculo": float(pre.get("veiculo", inputs_dict.get("veiculo_total_rs") or 0.0) or 0.0),
        "instalacoes": float(pre.get("instalacoes", inputs_dict.get("instalacoes_total_rs") or 0.0) or 0.0),
    }

    if itens:
        somas: Dict[str, float] = {}
        for it in itens:
            if not isinstance(it, dict):
                continue
            cat = str(it.get("categoria") or "").strip().lower()
            qtd = float(it.get("quantidade") or 0.0)
            vunit = float(it.get("valor_unitario") or 0.0)
            somas[cat] = somas.get(cat, 0.0) + qtd * vunit
        for k in list(cats.keys()):
            if k in somas:
                cats[k] = somas[k]
    return cats


def _extrair_lair_serie(dre: Dict[str, Any]) -> List[float]:
    """Calcula a série anual de LAIR (Lucro Antes de IRPJ e CSLL) a partir da DRE."""
    ll = _as_list(dre.get("lucro_liquido_rs"))
    ir = _as_list(dre.get("irpj_rs"))
    csll = _as_list(dre.get("csll_rs"))
    n = len(ll)
    serie: List[float] = []
    for t in range(n):
        v_ll = float(ll[t]) if _num(ll[t]) else 0.0
        v_ir = float(ir[t]) if t < len(ir) and _num(ir[t]) else 0.0
        v_cs = float(csll[t]) if t < len(csll) and _num(csll[t]) else 0.0
        serie.append(round(v_ll + v_ir + v_cs, 2))
    return serie


def _make_trava(
    numero: int,
    codigo: str,
    indicador: str,
    valor: Any,
    valor_formatado: str,
    criterio_oficial: str,
    veredito: str,
    status: str,
    observacao: str,
) -> Dict[str, Any]:
    return {
        "numero": numero,
        "codigo": codigo,
        "indicador": indicador,
        "valor": valor,
        "valor_formatado": valor_formatado,
        "criterio_oficial": criterio_oficial,
        "veredito": veredito,
        "status": status,
        "observacao": observacao,
    }


def build_checkup_basa(
    result: Optional[Dict[str, Any]],
    inp: Any = None,
    on_date: Any = None,
    rules_dir: Any = None,
) -> Dict[str, Any]:
    """Executa deterministicamente as 12 travas oficiais da aba ``Check_up`` do BASA.

    Parâmetros:
        result: dict retornado por ``FinancialViabilityDAG.evaluate()`` (tolera ``None``/``{}``).
        inp: ``MinimumViableProjectInputs`` ou dict equivalente (tolera ``None``).
    """
    res = dict(result) if isinstance(result, dict) else {}
    inputs_dict = _inputs_dict(inp)

    modalidade = _resolver_modalidade(inputs_dict)
    is_pronaf = modalidade == "PRONAF"
    is_finame = modalidade == "FINAME"

    teto_giro_pct = TETO_GIRO_FINAME_PCT if is_finame else _fno2026.teto_giro(on_date, rules_dir) * 100.0
    fonte_giro = "Regra do BNDES FINAME." if is_finame else f"Fonte: {_fno2026.FONTE_GIRO}."
    criterio_giro = f"≤ {teto_giro_pct:.0f}% (FINAME)" if is_finame else "≤ 1/3 do financiamento total (FNO 2026)"
    if not is_finame and _legal.UF_TO_CONSTITUTIONAL_FUND.get(str(inputs_dict.get("uf") or "TO").upper(), ("",))[0] == "FCO":
        teto_giro_pct, criterio_giro = _fno2026.TETO_GIRO_FCO * 100.0, "≤ 30% do valor financiado (FCO 2026)"
        fonte_giro = f"Fonte: {_fno2026.FONTE_GIRO_FCO}."
    _comp_key = "pronaf" if is_pronaf else "fno"
    teto_comp_pct = _rules_fno.parametro_num(
        _RULE_GARANTIA_PISOS,
        f"parametros.teto_comprometimento_disponibilidade_pct.{_comp_key}",
        TETO_COMPROMETIMENTO_PRONAF_PCT if is_pronaf else TETO_COMPROMETIMENTO_FNO_PCT,
        on_date=on_date, rules_dir=rules_dir,
    )
    dscr_min_basa = _rules_fno.parametro_num(
        _RULE_GARANTIA_PISOS,
        f"parametros.dscr_minimo_equivalente.{_comp_key}",
        DSCR_MINIMO_BASA_PRONAF if is_pronaf else DSCR_MINIMO_BASA_FNO,
        on_date=on_date, rules_dir=rules_dir,
    )

    enq = _as_dict(res.get("enquadramento_e_financiadores"))
    usos = _as_dict(res.get("usos_e_fontes"))
    indic = _as_dict(res.get("indicadores_viabilidade"))
    solv = _as_dict(res.get("solvencia_bancaria"))
    politica = _as_dict(solv.get("politica"))
    dre = _as_dict(res.get("dre_detalhada"))
    proj = _as_dict(res.get("projecao_anual"))
    cap_giro = _as_dict(res.get("capital_giro_detalhado"))
    crono = _as_list(res.get("cronograma_divida"))

    fin_total_raw = usos.get("financiamento_fomento_rs")
    fin_total = float(fin_total_raw) if _num(fin_total_raw) else 0.0

    icsd_cfads_list = _as_list(solv.get("icsd_cfads_ano_a_ano"))
    icsd_list = _as_list(solv.get("icsd_ano_a_ano"))
    icsd_serie = icsd_cfads_list if any(_num(v) for v in icsd_cfads_list) else icsd_list
    tem_divida = (fin_total > 0.01) or any(_num(v) for v in icsd_serie)

    # ------------------------------------------------------------------
    # Trava 1 — Porte (6 faixas FNO/BNDES, Grupo Econômico e RABAP — GAP-04)
    # ------------------------------------------------------------------
    porte_txt = str(
        enq.get("enquadramento_societario_tributario")
        or enq.get("classificacao_bndes")
        or ""
    ).strip()
    enq_det = _as_dict(enq.get("enquadramento_detalhado"))
    if porte_txt:
        obs_partes: List[str] = []
        crit_det = str(enq_det.get("criterio_determinante") or "")
        rob_enq = enq_det.get("rob_enquadramento_rs")
        if crit_det == "GRUPO_ECONOMICO":
            obs_partes.append(
                f"Grupo Econômico aplicado (>= 10% ou ingerência; ROB enquadramento {_brl(rob_enq)})."
            )
        elif crit_det == "RABAP_REDUTOR_50":
            obs_partes.append(
                f"RABAP rural com redutor regulamentar de 50% ({_brl(rob_enq)})."
            )
        elif crit_det == "CONDOMINIO_MAIOR_RBA":
            obs_partes.append(
                f"Condomínio/parceria rural classificado pela maior RBA ({_brl(rob_enq)})."
            )
        elif crit_det == "COOPERATIVA_CONTAMINACAO_GRANDE":
            obs_partes.append(
                "Cooperativa/associação contaminada por associado de Grande porte no quadro ativo."
            )
        elif crit_det == "COOPERATIVA_REGRA_70":
            obs_partes.append(
                "Cooperativa/associação classificada pela regra dos 70% do quadro social ativo."
            )
        else:
            obs_partes.append(
                "Enquadramento calculado sobre a ROB projetada (conferir Grupo Econômico >= 10% no protocolo)."
            )
        if enq_det.get("vedacao_maquinas_importadas_ativa"):
            obs_partes.append(
                "ROB > R$ 16M: vedação de máquinas importadas (< 60% nacionalização), salvo Ex-tarifário/PPB/II 0%."
            )
        trava_1 = _make_trava(
            1, "porte", "Porte",
            porte_txt, porte_txt,
            "6 faixas FNO/BNDES (Mini/Micro, Pequeno, Pequeno-Médio 4,8M–16M, Médio I/II, Grande) + Grupo >= 10% / RABAP",
            "Classificado", "INFORMATIVO",
            " ".join(obs_partes),
        )
    else:
        trava_1 = _make_trava(
            1, "porte", "Porte",
            None, "—",
            "6 faixas FNO/BNDES (Mini/Micro, Pequeno, Pequeno-Médio 4,8M–16M, Médio I/II, Grande) + Grupo >= 10% / RABAP",
            "Prejudicado", "PREJUDICADO",
            "Enquadramento ausente no resultado do motor.",
        )

    # ------------------------------------------------------------------
    # Trava 2 — Valor do Crédito
    # ------------------------------------------------------------------
    if _num(fin_total_raw):
        trava_2 = _make_trava(
            2, "valor_credito", "Valor do Crédito",
            round(fin_total, 2), _brl(fin_total),
            "Ativo Fixo financiável + Giro Associado + Elaboração (terreno excluído da base financiável)",
            "Informativo" if fin_total > 0 else "Sem financiamento",
            "INFORMATIVO",
            "Valor total de financiamento de fomento pleiteado.",
        )
    else:
        trava_2 = _make_trava(
            2, "valor_credito", "Valor do Crédito",
            None, "—",
            "Ativo Fixo financiável + Giro Associado + Elaboração",
            "Prejudicado", "PREJUDICADO",
            "Usos e Fontes ausente no resultado do motor.",
        )

    # ------------------------------------------------------------------
    # Trava 3 — Capital de Giro / Financiamento (≤ 1/3 FNO / ≤ 30% FINAME)
    # ------------------------------------------------------------------
    giro_serie = _as_list(cap_giro.get("fco_capital_giro_associado_rs"))
    giro_assoc = float(giro_serie[0]) if giro_serie and _num(giro_serie[0]) else None
    if giro_assoc is None and _num(fin_total_raw):
        # Fallback defensivo caso capital_giro_detalhado não esteja presente no dict
        giro_assoc = 0.0

    if not _num(fin_total_raw):
        trava_3 = _make_trava(
            3, "capital_giro_financiamento", "Capital de Giro / Financiamento",
            None, "—",
            criterio_giro,
            "Prejudicado", "PREJUDICADO",
            "Financiamento ausente para aferir proporção de capital de giro.",
        )
    elif fin_total <= 0.01:
        trava_3 = _make_trava(
            3, "capital_giro_financiamento", "Capital de Giro / Financiamento",
            0.0, _pct(0.0),
            criterio_giro,
            "OK", "OK",
            "Sem demanda de financiamento de fomento.",
        )
    else:
        giro_pct = round((float(giro_assoc or 0.0) / fin_total) * 100.0, 2)
        if giro_assoc / fin_total * 100.0 <= teto_giro_pct + 1e-4:
            trava_3 = _make_trava(
                3, "capital_giro_financiamento", "Capital de Giro / Financiamento",
                giro_pct, _pct(giro_pct),
                criterio_giro,
                "OK", "OK",
                f"Giro associado de {_brl(giro_assoc)} dentro do limite. {fonte_giro}",
            )
        else:
            veredito_giro = "Acima Limite FINAME" if is_finame else "Acima Limite FNO"
            trava_3 = _make_trava(
                3, "capital_giro_financiamento", "Capital de Giro / Financiamento",
                giro_pct, _pct(giro_pct),
                criterio_giro,
                veredito_giro, "NAO_CONFORME",
                f"Giro associado de {_brl(giro_assoc)} ({_pct(giro_pct)}) passa "
                f"{_brl(giro_assoc - teto_giro_pct / 100.0 * fin_total)} do limite. {fonte_giro}",
            )

    # ------------------------------------------------------------------
    # Trava 4 — Capital Social / Endividamento (≥ 30%)
    # ------------------------------------------------------------------
    cap_social_raw = inputs_dict.get("capital_social_integralizado_rs")
    if not _num(cap_social_raw):
        cap_soc_dict = _as_dict(inputs_dict.get("capital_social"))
        cap_social_raw = (
            cap_soc_dict.get("integralizado_rs")
            if cap_soc_dict.get("integralizado_rs") is not None
            else cap_soc_dict.get("capital_social_integralizado_rs")
        )
    if fin_total <= 0.01 and _num(fin_total_raw):
        trava_4 = _make_trava(
            4, "capital_social_endividamento", "Capital Social / Endividamento",
            None, "Sem dívida",
            f"≥ {PISO_CAPITAL_SOCIAL_ENDIV_PCT:.0f}%",
            "OK", "OK",
            "Projeto integralmente financiado com recursos próprios (sem endividamento).",
        )
    elif not _num(cap_social_raw) or not _num(fin_total_raw):
        trava_4 = _make_trava(
            4, "capital_social_endividamento", "Capital Social / Endividamento",
            None, "Não informado",
            f"≥ {PISO_CAPITAL_SOCIAL_ENDIV_PCT:.0f}%",
            "Prejudicado", "PREJUDICADO",
            "Informar capital_social_integralizado_rs (Contrato Social/balanço) para validar cobertura ≥ 30% do endividamento.",
        )
    else:
        cap_social = float(cap_social_raw)
        cap_endiv_pct = round((cap_social / fin_total) * 100.0, 2)
        if cap_endiv_pct >= PISO_CAPITAL_SOCIAL_ENDIV_PCT:
            trava_4 = _make_trava(
                4, "capital_social_endividamento", "Capital Social / Endividamento",
                cap_endiv_pct, _pct(cap_endiv_pct),
                f"≥ {PISO_CAPITAL_SOCIAL_ENDIV_PCT:.0f}%",
                "OK", "OK",
                f"Capital social integralizado ({_brl(cap_social)}) atende ao piso mínimo de 30% sobre o endividamento.",
            )
        else:
            trava_4 = _make_trava(
                4, "capital_social_endividamento", "Capital Social / Endividamento",
                cap_endiv_pct, _pct(cap_endiv_pct),
                f"≥ {PISO_CAPITAL_SOCIAL_ENDIV_PCT:.0f}%",
                "Insuficiente", "NAO_CONFORME",
                f"Capital social integralizado ({_brl(cap_social)}) representa {_pct(cap_endiv_pct)} do endividamento — abaixo do mínimo oficial de 30% (integralizar aumento de capital).",
            )

    # ------------------------------------------------------------------
    # Trava 5 — Relação Rédito / Receita (≥ 10% no ano estabilizado)
    # ------------------------------------------------------------------
    rob_serie = _as_list(dre.get("receita_bruta_rs") or proj.get("rob_rs"))
    lair_serie = _extrair_lair_serie(dre)
    redito_rec_pct: Optional[float] = None
    redito_rec_medio_pct: Optional[float] = None
    if rob_serie and lair_serie:
        razoes_lair = [
            (lair_serie[t] / float(rob_serie[t])) * 100.0
            for t in range(min(len(rob_serie), len(lair_serie)))
            if _num(rob_serie[t]) and float(rob_serie[t]) > 0.0
        ]
        if razoes_lair:
            redito_rec_pct = round(razoes_lair[-1], 2)  # ano de estabilização (Bloco 11 / Check_up)
            redito_rec_medio_pct = round(sum(razoes_lair) / len(razoes_lair), 2)
    elif _num(solv.get("margem_liquida_media_pct")):
        redito_rec_pct = round(float(solv["margem_liquida_media_pct"]), 2)
        redito_rec_medio_pct = redito_rec_pct

    if redito_rec_pct is None:
        trava_5 = _make_trava(
            5, "redito_receita", "Relação Rédito / Receita (LAIR / ROB)",
            None, "—",
            f"≥ {PISO_REDITO_RECEITA_PCT:.0f}%",
            "Prejudicado", "PREJUDICADO",
            "DRE ausente ou receita bruta nula para apurar a relação Rédito/Receita.",
        )
    elif redito_rec_pct >= PISO_REDITO_RECEITA_PCT:
        obs_r5 = f"LAIR/ROB de {_pct(redito_rec_pct)} na estabilização"
        if redito_rec_medio_pct is not None:
            obs_r5 += f" (média 6 anos: {_pct(redito_rec_medio_pct)})."
        trava_5 = _make_trava(
            5, "redito_receita", "Relação Rédito / Receita (LAIR / ROB)",
            redito_rec_pct, _pct(redito_rec_pct),
            f"≥ {PISO_REDITO_RECEITA_PCT:.0f}%",
            "OK", "OK", obs_r5,
        )
    else:
        obs_r5 = (
            f"LAIR/ROB de {_pct(redito_rec_pct)} abaixo do mínimo oficial BASA de 10% "
            "(margem operacional apertada — revisar preços, escala ou estrutura de custos)."
        )
        trava_5 = _make_trava(
            5, "redito_receita", "Relação Rédito / Receita (LAIR / ROB)",
            redito_rec_pct, _pct(redito_rec_pct),
            f"≥ {PISO_REDITO_RECEITA_PCT:.0f}%",
            "Insatisfatório", "NAO_CONFORME", obs_r5,
        )

    # ------------------------------------------------------------------
    # Trava 6 — T.I.R. (faixa oficial [15%, 35%] a.a.)
    # ------------------------------------------------------------------
    tir_raw = indic.get("tir_interna_6_anos_pct")
    if not _num(tir_raw):
        # FILA-TIR-01: em fluxo não convencional a TIRM (MIRR à TMA) é a
        # métrica bancária canônica — citada no parecer da trava.
        _tirm_txt = (
            f" TIRM {_pct(indic.get('tir_modificada_6_anos_pct'))} a.a. como métrica canônica."
            if _num(indic.get("tir_modificada_6_anos_pct")) else ""
        )
        _tir_status_obs = {
            "indefinida": "TIR indefinida: fluxo de caixa sem taxa que zere o VPL — não reportar como 0%." + _tirm_txt,
            "multiplas_raizes": "TIR ambígua: múltiplas raízes no fluxo não convencional — decisão pelo VPL." + _tirm_txt,
        }.get(indic.get("tir_status"), "TIR ausente no resultado do motor.")
        trava_6 = _make_trava(
            6, "tir", "T.I.R. (Taxa Interna de Retorno)",
            None, "—",
            f"Entre {TIR_FAIXA_MIN_PCT:.0f}% e {TIR_FAIXA_MAX_PCT:.0f}% a.a.",
            "Prejudicado", "PREJUDICADO",
            _tir_status_obs,
        )
    else:
        tir_val = round(float(tir_raw), 2)
        if TIR_FAIXA_MIN_PCT <= tir_val <= TIR_FAIXA_MAX_PCT:
            trava_6 = _make_trava(
                6, "tir", "T.I.R. (Taxa Interna de Retorno)",
                tir_val, f"{_pct(tir_val)} a.a.",
                f"Entre {TIR_FAIXA_MIN_PCT:.0f}% e {TIR_FAIXA_MAX_PCT:.0f}% a.a.",
                "OK", "OK",
                "TIR dentro da faixa de referência BASA (15% a 35% a.a.).",
            )
        elif tir_val < TIR_FAIXA_MIN_PCT:
            trava_6 = _make_trava(
                6, "tir", "T.I.R. (Taxa Interna de Retorno)",
                tir_val, f"{_pct(tir_val)} a.a.",
                f"Entre {TIR_FAIXA_MIN_PCT:.0f}% e {TIR_FAIXA_MAX_PCT:.0f}% a.a.",
                "ALERTA", "ALERTA",
                f"TIR de {_pct(tir_val)} a.a. abaixo de 15% a.a. — exige revisão de rentabilidade e atratividade econômica.",
            )
        else:
            trava_6 = _make_trava(
                6, "tir", "T.I.R. (Taxa Interna de Retorno)",
                tir_val, f"{_pct(tir_val)} a.a.",
                f"Entre {TIR_FAIXA_MIN_PCT:.0f}% e {TIR_FAIXA_MAX_PCT:.0f}% a.a.",
                "ALERTA", "ALERTA",
                f"TIR de {_pct(tir_val)} a.a. acima de 35% a.a. — aciona conferência crítica no BASA quanto a possível superestimação de receitas ou subestimação de custos/investimentos.",
            )

    # ------------------------------------------------------------------
    # Trava 7 — Ponto de Nivelamento (PN ∈ [5%, 40%])
    # ------------------------------------------------------------------
    peo_serie = _as_list(proj.get("peo_rs"))
    pn_pct: Optional[float] = None
    if peo_serie and rob_serie:
        pares_pn = [
            (float(peo_serie[t]) / float(rob_serie[t])) * 100.0
            for t in range(min(len(peo_serie), len(rob_serie)))
            if _num(peo_serie[t]) and _num(rob_serie[t]) and float(rob_serie[t]) > 0.0
        ]
        if pares_pn:
            pn_pct = round(pares_pn[-1], 2)  # ano estabilizado

    if pn_pct is None:
        trava_7 = _make_trava(
            7, "ponto_nivelamento", "Ponto de Nivelamento (PN)",
            None, "—",
            f"Entre {PN_FAIXA_MIN_PCT:.0f}% e {PN_FAIXA_MAX_PCT:.0f}%",
            "Prejudicado", "PREJUDICADO",
            "PEO ou ROB ausente para apurar o Ponto de Nivelamento.",
        )
    elif PN_FAIXA_MIN_PCT <= pn_pct <= PN_FAIXA_MAX_PCT:
        trava_7 = _make_trava(
            7, "ponto_nivelamento", "Ponto de Nivelamento (PN)",
            pn_pct, _pct(pn_pct),
            f"Entre {PN_FAIXA_MIN_PCT:.0f}% e {PN_FAIXA_MAX_PCT:.0f}%",
            "OK", "OK",
            f"Ponto de equilíbrio operacional ({_pct(pn_pct)}) dentro da faixa de 5% a 40%.",
        )
    else:
        motivo_pn = (
            "muito baixo (< 5% — verificar subestimação de custos fixos)"
            if pn_pct < PN_FAIXA_MIN_PCT
            else "elevado (> 40% — maior vulnerabilidade a quedas de receita)"
        )
        trava_7 = _make_trava(
            7, "ponto_nivelamento", "Ponto de Nivelamento (PN)",
            pn_pct, _pct(pn_pct),
            f"Entre {PN_FAIXA_MIN_PCT:.0f}% e {PN_FAIXA_MAX_PCT:.0f}%",
            "ALERTA", "ALERTA",
            f"Ponto de Nivelamento ({_pct(pn_pct)}) fora da faixa [5%, 40%]: {motivo_pn}.",
        )

    # ------------------------------------------------------------------
    # Trava 8 — Receita Atual / Receita Média 12m (∈ [1,0 ; 1,2])
    # ------------------------------------------------------------------
    fat_12m_raw = inputs_dict.get("faturamento_ultimos_12m_rs")
    rob_ano1 = float(rob_serie[0]) if rob_serie and _num(rob_serie[0]) else None
    if not _num(fat_12m_raw) or float(fat_12m_raw) <= 0.0 or rob_ano1 is None:
        trava_8 = _make_trava(
            8, "receita_atual_media_12m", "Receita Atual / Receita Média 12m",
            None, "Prejudicado",
            f"Entre {RECEITA_HIST_MIN:.1f} e {RECEITA_HIST_MAX:.1f} (0 = Prejudicado)",
            "Prejudicado", "PREJUDICADO",
            "Projeto de implantação ou faturamento histórico dos últimos 12 meses (faturamento_ultimos_12m_rs) não informado.",
        )
    else:
        razao_rec = round(rob_ano1 / float(fat_12m_raw), 2)
        if RECEITA_HIST_MIN <= razao_rec <= RECEITA_HIST_MAX:
            trava_8 = _make_trava(
                8, "receita_atual_media_12m", "Receita Atual / Receita Média 12m",
                razao_rec, _ratio(razao_rec),
                f"Entre {RECEITA_HIST_MIN:.1f} e {RECEITA_HIST_MAX:.1f}",
                "OK", "OK",
                f"Receita projetada Ano 1 ({_brl(rob_ano1)}) aderente ao faturamento histórico 12m ({_brl(fat_12m_raw)}).",
            )
        else:
            trava_8 = _make_trava(
                8, "receita_atual_media_12m", "Receita Atual / Receita Média 12m",
                razao_rec, _ratio(razao_rec),
                f"Entre {RECEITA_HIST_MIN:.1f} e {RECEITA_HIST_MAX:.1f}",
                "Verificar", "ALERTA",
                f"Razão Receita Ano 1 / Faturamento 12m ({_ratio(razao_rec)}) fora da faixa [1,0 ; 1,2] — justificar salto ou retração comercial.",
            )

    # ------------------------------------------------------------------
    # Trava 9 — Rédito Atual / LAIR DRE Anualizada (∈ [0,8 ; 1,2])
    # ------------------------------------------------------------------
    lair_hist_raw = inputs_dict.get("lair_dre_ultimo_exercicio_rs")
    lair_ano1 = lair_serie[0] if lair_serie else None
    if not _num(lair_hist_raw) or float(lair_hist_raw) == 0.0 or lair_ano1 is None:
        trava_9 = _make_trava(
            9, "redito_atual_lair_dre", "Rédito Atual / LAIR DRE Anualizada",
            None, "Prejudicado",
            f"Entre {LAIR_HIST_MIN:.1f} e {LAIR_HIST_MAX:.1f} (0 = Prejudicado)",
            "Prejudicado", "PREJUDICADO",
            "Projeto de implantação ou LAIR histórico da DRE (lair_dre_ultimo_exercicio_rs) não informado.",
        )
    elif float(lair_hist_raw) < 0.0:
        trava_9 = _make_trava(
            9, "redito_atual_lair_dre", "Rédito Atual / LAIR DRE Anualizada",
            round(lair_ano1 / float(lair_hist_raw), 2), _ratio(lair_ano1 / float(lair_hist_raw)),
            f"Entre {LAIR_HIST_MIN:.1f} e {LAIR_HIST_MAX:.1f}",
            "Verificar", "ALERTA",
            f"LAIR histórico negativo ({_brl(lair_hist_raw)}) — justificar reversão de prejuízo no memorial técnico.",
        )
    else:
        razao_lair = round(lair_ano1 / float(lair_hist_raw), 2)
        if LAIR_HIST_MIN <= razao_lair <= LAIR_HIST_MAX:
            trava_9 = _make_trava(
                9, "redito_atual_lair_dre", "Rédito Atual / LAIR DRE Anualizada",
                razao_lair, _ratio(razao_lair),
                f"Entre {LAIR_HIST_MIN:.1f} e {LAIR_HIST_MAX:.1f}",
                "OK", "OK",
                f"LAIR projetado Ano 1 ({_brl(lair_ano1)}) aderente à DRE histórica ({_brl(lair_hist_raw)}).",
            )
        else:
            trava_9 = _make_trava(
                9, "redito_atual_lair_dre", "Rédito Atual / LAIR DRE Anualizada",
                razao_lair, _ratio(razao_lair),
                f"Entre {LAIR_HIST_MIN:.1f} e {LAIR_HIST_MAX:.1f}",
                "Verificar", "ALERTA",
                f"Razão LAIR Ano 1 / LAIR DRE histórica ({_ratio(razao_lair)}) fora da faixa [0,8 ; 1,2] — justificar variação de margem.",
            )

    # ------------------------------------------------------------------
    # Travas 10 e 11 — Garantias Inicial (sem obras a construir) e Final (totais)
    # Integrado ao motor estruturado GAP-03 (dedução 1,3× em ser, pisos por linha
    # e escada ROV / Laudo NBR 14.653 / Validação BASA).
    # ------------------------------------------------------------------
    from src import despacho_agencia as _despacho_gar

    gar_est = _despacho_gar.avaliar_cobertura_garantias_bancarias(
        inputs_dict, res, on_date=on_date, rules_dir=rules_dir
    )
    cob_ini = _as_dict(gar_est.get("cobertura_inicial"))
    cob_fin = _as_dict(gar_est.get("cobertura_final"))
    piso_linha_gar = _as_dict(gar_est.get("piso_por_linha"))
    em_ser_gar = _as_dict(gar_est.get("responsabilidades_em_ser_basa"))
    escada_gar = _as_dict(gar_est.get("avaliacao_imoveis_escada"))

    piso_ini_pct = float(cob_ini.get("piso_pct", PISO_GARANTIA_INICIAL_PCT))
    piso_fin_pct = float(cob_fin.get("piso_pct", PISO_GARANTIA_FINAL_PCT))
    gar_inicial_rs = float(cob_ini.get("valor_liquido_rs") or 0.0)
    gar_final_rs = float(cob_fin.get("valor_liquido_rs") or 0.0)
    onus_em_ser_rs = float(em_ser_gar.get("garantias_comprometidas_130pct_rs") or 0.0)
    nota_onus_10_11 = (
        f" (deduzido 1,3× em ser BASA = {_brl(onus_em_ser_rs)})"
        if onus_em_ser_rs > 0.0
        else ""
    )
    nota_escada_11 = ""
    if escada_gar.get("exige_validacao_tecnica_basa"):
        nota_escada_11 = " Imóvel > R$ 1M exige Laudo ABNT NBR 14.653 + validação técnica BASA."
    elif escada_gar.get("exige_laudo_nbr_14653"):
        nota_escada_11 = " Imóvel > R$ 500k (ou urbano) exige Laudo ABNT NBR 14.653 + ART (ROV bloqueado)."

    if not _num(fin_total_raw):
        trava_10 = _make_trava(
            10, "garantia_inicial_financiamento", "Relação Inicial Garantias / Financiamento",
            None, "—",
            f"≥ {piso_ini_pct:.0f}% (exclui obras civis a construir)",
            "Prejudicado", "PREJUDICADO",
            "Financiamento ausente para aferir relação inicial de garantias.",
        )
        trava_11 = _make_trava(
            11, "garantia_final_financiamento", "Relação Garantias Totais / Financiamento",
            None, "—",
            f"≥ {piso_fin_pct:.0f}% (inclui garantia progressiva)",
            "Prejudicado", "PREJUDICADO",
            "Financiamento ausente para aferir relação final de garantias.",
        )
    elif fin_total <= 0.01:
        trava_10 = _make_trava(
            10, "garantia_inicial_financiamento", "Relação Inicial Garantias / Financiamento",
            None, "Sem dívida",
            f"≥ {piso_ini_pct:.0f}% (exclui obras civis a construir)",
            "OK", "OK",
            "Sem demanda de financiamento.",
        )
        trava_11 = _make_trava(
            11, "garantia_final_financiamento", "Relação Garantias Totais / Financiamento",
            None, "Sem dívida",
            f"≥ {piso_fin_pct:.0f}% (inclui garantia progressiva)",
            "OK", "OK",
            "Sem demanda de financiamento.",
        )
    else:
        gar_ini_pct = float(cob_ini.get("indice_pct") or 0.0)
        gar_fin_pct = float(cob_fin.get("indice_pct") or 0.0)
        regra_piso_txt = piso_linha_gar.get("modalidade_linha") or modalidade

        if cob_ini.get("atende_piso"):
            trava_10 = _make_trava(
                10, "garantia_inicial_financiamento", "Relação Inicial Garantias / Financiamento",
                gar_ini_pct, _pct(gar_ini_pct),
                f"≥ {piso_ini_pct:.0f}% ({regra_piso_txt}; exclui obras civis a construir)",
                "OK", "OK",
                f"Garantia inicial líquida ({_brl(gar_inicial_rs)}{nota_onus_10_11}) atende ao piso de {piso_ini_pct:.0f}% na contratação.",
            )
        else:
            trava_10 = _make_trava(
                10, "garantia_inicial_financiamento", "Relação Inicial Garantias / Financiamento",
                gar_ini_pct, _pct(gar_ini_pct),
                f"≥ {piso_ini_pct:.0f}% ({regra_piso_txt}; exclui obras civis a construir)",
                "Ver Normativo", "NAO_CONFORME",
                f"Garantia inicial líquida ({_brl(gar_inicial_rs)} = {_pct(gar_ini_pct)}{nota_onus_10_11}; obras civis a construir excluídas) inferior ao piso de {piso_ini_pct:.0f}% — complementar com bens preexistentes ou aval FGI/FGO/FAMPE.",
            )

        if cob_fin.get("atende_piso"):
            trava_11 = _make_trava(
                11, "garantia_final_financiamento", "Relação Garantias Totais / Financiamento",
                gar_fin_pct, _pct(gar_fin_pct),
                f"≥ {piso_fin_pct:.0f}% ({regra_piso_txt}; inclui garantia progressiva)",
                "OK", "OK",
                f"Garantias totais líquidas após implantação ({_brl(gar_final_rs)}{nota_onus_10_11}) cobrem ≥ {piso_fin_pct:.0f}% do crédito.{nota_escada_11}",
            )
        else:
            trava_11 = _make_trava(
                11, "garantia_final_financiamento", "Relação Garantias Totais / Financiamento",
                gar_fin_pct, _pct(gar_fin_pct),
                f"≥ {piso_fin_pct:.0f}% ({regra_piso_txt}; inclui garantia progressiva)",
                "Insuficiente", "NAO_CONFORME",
                f"Garantias totais líquidas ({_brl(gar_final_rs)} = {_pct(gar_fin_pct)}{nota_onus_10_11}) inferiores ao piso de {piso_fin_pct:.0f}% — ofertar garantia real adicional ou fundo garantidor.{nota_escada_11}",
            )

    # ------------------------------------------------------------------
    # Trava 12 — Comprometimento Máximo da Disponibilidade Bruta
    # (≤ 70% ≡ DSCR ≥ 1,43× no FNO/FCR; ≤ 80% ≡ DSCR ≥ 1,25× no PRONAF)
    # ------------------------------------------------------------------
    comp_dscr_ano: List[Optional[float]] = []
    comp_cap_pag_ano: List[Optional[float]] = []
    insolvente = False
    dscr_candidatos: List[float] = []

    for v in icsd_serie:
        if _num(v):
            fv = float(v)
            dscr_candidatos.append(fv)
            if fv > 0.0:
                comp_dscr_ano.append(round(100.0 / fv, 2))
            else:
                insolvente = True
                comp_dscr_ano.append(100.0)
        else:
            comp_dscr_ano.append(None)

    dscr_min_pol = politica.get("dscr_minimo_observado")
    if tem_divida and _num(dscr_min_pol):
        fv_pol = float(dscr_min_pol)
        dscr_candidatos.append(fv_pol)
        if fv_pol <= 0.0:
            insolvente = True

    # GAP-05 (opt-in): quando há dedução de dívida prévia SCR no CFADS/CAPAG,
    # considera também a cobertura consolidada (CFADS bruto / (Dívida Nova + SCR))
    # e inclui juros/amortizações prévias na fórmula CAPAG!R17/R28/R30/R32.
    deducao_scr_ativa = bool(solv.get("deducao_scr_ativa"))
    endiv_scr = _as_dict(res.get("endividamento_scr"))
    scr_resumo = _as_dict(endiv_scr.get("resumo"))
    juros_scr_serie = _as_list(scr_resumo.get("juros_anuais_previos_rs")) if deducao_scr_ativa else []
    amort_scr_serie = _as_list(scr_resumo.get("amortizacao_anual_previa_rs")) if deducao_scr_ativa else []
    if deducao_scr_ativa:
        for v_cap in _as_list(solv.get("icsd_capag_consolidado_ano_a_ano")):
            if _num(v_cap):
                fv_cap = float(v_cap)
                dscr_candidatos.append(fv_cap)
                if fv_cap <= 0.0:
                    insolvente = True

    ll_serie = _as_list(dre.get("lucro_liquido_rs"))
    dep_serie = _as_list(dre.get("depreciacao_fiscal_rs"))
    for idx, row_c in enumerate(crono):
        if not isinstance(row_c, dict):
            comp_cap_pag_ano.append(None)
            continue
        amort = float(row_c.get("amortizacao_principal_rs") or 0.0)
        amort_scr = (
            float(amort_scr_serie[idx])
            if idx < len(amort_scr_serie) and _num(amort_scr_serie[idx])
            else 0.0
        )
        juros_scr = (
            float(juros_scr_serie[idx])
            if idx < len(juros_scr_serie) and _num(juros_scr_serie[idx])
            else 0.0
        )
        amort_total = amort + amort_scr
        if amort_total <= 0.01:
            comp_cap_pag_ano.append(0.0 if idx < len(ll_serie) else None)
            continue
        if idx < len(ll_serie) and _num(ll_serie[idx]):
            disp_bruta = float(ll_serie[idx]) + (
                float(dep_serie[idx]) if idx < len(dep_serie) and _num(dep_serie[idx]) else 0.0
            ) - juros_scr
            if disp_bruta > 0.01:
                comp_cap_pag_ano.append(round((amort_total / disp_bruta) * 100.0, 2))
            else:
                insolvente = True
                comp_cap_pag_ano.append(100.0)
        else:
            comp_cap_pag_ano.append(None)

    n_comp = max(len(comp_dscr_ano), len(comp_cap_pag_ano))
    comp_ano_a_ano: List[Optional[float]] = []
    for i in range(n_comp):
        vals_i = [
            x for x in (
                comp_dscr_ano[i] if i < len(comp_dscr_ano) else None,
                comp_cap_pag_ano[i] if i < len(comp_cap_pag_ano) else None,
            )
            if x is not None
        ]
        comp_ano_a_ano.append(round(max(vals_i), 2) if vals_i else None)

    dscr_min_obs = round(min(dscr_candidatos), 2) if dscr_candidatos else None

    comp_vals = [x for x in comp_ano_a_ano if x is not None]
    if dscr_min_obs is not None and dscr_min_obs > 0.0:
        comp_vals.append(round(100.0 / dscr_min_obs, 2))

    # Regra auxiliar PRONAF: Custo / Receita ≤ 60% (Manual PRONAF V1.1, p. 26)
    cpv_serie = _as_list(dre.get("custo_produtos_vendidos_rs"))
    desp_serie = _as_list(dre.get("despesas_operacionais_rs"))
    custo_rec_obs_pct: Optional[float] = None
    if rob_serie and cpv_serie:
        ratios_cr: List[float] = []
        for t in range(min(len(rob_serie), len(cpv_serie))):
            if not _num(rob_serie[t]) or float(rob_serie[t]) <= 0.0:
                continue
            c_tot = float(cpv_serie[t]) if _num(cpv_serie[t]) else 0.0
            if t < len(desp_serie) and _num(desp_serie[t]):
                c_tot += float(desp_serie[t])
            if t < len(dep_serie) and _num(dep_serie[t]):
                c_tot = max(0.0, c_tot - float(dep_serie[t]))
            ratios_cr.append((c_tot / float(rob_serie[t])) * 100.0)
        if ratios_cr:
            custo_rec_obs_pct = round(max(ratios_cr), 2)

    custo_rec_atende = (
        custo_rec_obs_pct <= TETO_CUSTO_RECEITA_PRONAF_PCT
        if custo_rec_obs_pct is not None
        else None
    )

    criterio_12 = (
        f"≤ {teto_comp_pct:.0f}% (DSCR ≥ {dscr_min_basa:.2f}×; PRONAF + Custo/Receita ≤ 60%)"
        if is_pronaf
        else f"≤ {teto_comp_pct:.0f}% (equivalente a DSCR ≥ {dscr_min_basa:.2f}×)"
    )

    comprometimento_max_pct: Optional[float] = None
    if not tem_divida and _num(fin_total_raw):
        comprometimento_max_pct = 0.0
        trava_12 = _make_trava(
            12, "comprometimento_disponibilidade_bruta",
            "Comprometimento Máximo da Disponibilidade Bruta",
            0.0, _pct(0.0), criterio_12,
            "OK", "OK",
            "Sem dívida de fomento a servir.",
        )
    elif not comp_vals and not insolvente:
        trava_12 = _make_trava(
            12, "comprometimento_disponibilidade_bruta",
            "Comprometimento Máximo da Disponibilidade Bruta",
            None, "—", criterio_12,
            "Prejudicado", "PREJUDICADO",
            "Série de ICSD/CFADS e cronograma da dívida ausentes para aferir o comprometimento.",
        )
    else:
        comprometimento_max_pct = round(max(comp_vals), 2) if comp_vals else 100.0
        nota_pronaf = ""
        if is_pronaf and custo_rec_obs_pct is not None:
            nota_pronaf = (
                f" Regra PRONAF Custo/Receita: {_pct(custo_rec_obs_pct)} "
                f"({'atende' if custo_rec_atende else 'excede'} teto de 60%; reinversão de lucro proibida)."
            )
        if not insolvente and comprometimento_max_pct <= teto_comp_pct:
            trava_12 = _make_trava(
                12, "comprometimento_disponibilidade_bruta",
                "Comprometimento Máximo da Disponibilidade Bruta",
                comprometimento_max_pct, _pct(comprometimento_max_pct), criterio_12,
                "OK", "OK",
                f"Comprometimento máximo de {_pct(comprometimento_max_pct)} (DSCR mínimo {_ratio(dscr_min_obs)}) dentro do teto oficial BASA de {teto_comp_pct:.0f}%.{nota_pronaf}",
            )
        else:
            trava_12 = _make_trava(
                12, "comprometimento_disponibilidade_bruta",
                "Comprometimento Máximo da Disponibilidade Bruta",
                comprometimento_max_pct, _pct(comprometimento_max_pct), criterio_12,
                "Insatisfatório", "NAO_CONFORME",
                f"Comprometimento de {_pct(comprometimento_max_pct)} (DSCR mínimo {_ratio(dscr_min_obs)}) excede o teto oficial BASA de {teto_comp_pct:.0f}% (DSCR ≥ {dscr_min_basa:.2f}×) — alongar prazo/carência ou reduzir alavancagem.{nota_pronaf}",
            )

    travas = [
        trava_1, trava_2, trava_3, trava_4, trava_5, trava_6,
        trava_7, trava_8, trava_9, trava_10, trava_11, trava_12,
    ]
    travas_por_codigo = {t["codigo"]: t for t in travas}

    contadores = {
        "ok": sum(1 for t in travas if t["status"] == "OK"),
        "alerta": sum(1 for t in travas if t["status"] == "ALERTA"),
        "nao_conforme": sum(1 for t in travas if t["status"] == "NAO_CONFORME"),
        "prejudicado": sum(1 for t in travas if t["status"] == "PREJUDICADO"),
        "informativo": sum(1 for t in travas if t["status"] == "INFORMATIVO"),
    }

    if contadores["nao_conforme"] > 0:
        status_geral = "REPROVACAO_BASA"
    elif contadores["alerta"] > 0:
        status_geral = "ALERTA"
    else:
        status_geral = "OK"

    return {
        "fonte_normativa": FONTE_NORMATIVA_CHECKUP,
        "modalidade": modalidade,
        "teto_comprometimento_pct": teto_comp_pct,
        "dscr_minimo_basa_equivalente": dscr_min_basa,
        "comprometimento_maximo_pct": comprometimento_max_pct,
        "comprometimento_ano_a_ano_pct": comp_ano_a_ano,
        "comprometimento_cap_pag_ano_a_ano_pct": comp_cap_pag_ano,
        "comprometimento_dscr_ano_a_ano_pct": comp_dscr_ano,
        "dscr_minimo_observado": dscr_min_obs,
        "status_geral": status_geral,
        "total_travas": len(travas),
        "travas": travas,
        "travas_por_codigo": travas_por_codigo,
        "contadores": contadores,
        "pronaf": {
            "ativo": is_pronaf,
            "teto_comprometimento_pct": TETO_COMPROMETIMENTO_PRONAF_PCT,
            "teto_custo_receita_pct": TETO_CUSTO_RECEITA_PRONAF_PCT,
            "custo_receita_observado_pct": custo_rec_obs_pct,
            "custo_receita_atende": custo_rec_atende,
            "reinversao_lucro_permitida": False,
        },
    }
