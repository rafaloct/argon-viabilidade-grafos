"""Score de Prontidão de Protocolo — 5 Cs do Crédito + Altman Z'' (FILA-CREDIT-01).

Camada consultiva e 100% determinística sobre o resultado de
``FinancialViabilityDAG.evaluate`` (design aditivo: nunca altera o Golden
Master). Consolida, num único índice 0–100, os indicadores de crédito já
computados pela plataforma (Check_up BASA, SCR/restritivos, garantias
estruturadas e solvência), organizados pelos **5 Cs do Crédito**
(Caráter, Capacidade, Capital, Colateral e Condições — 20 pontos cada), e
acrescenta o **Altman Z'' para empresas privadas** (Altman, 2000) calculado
sobre proxies pro-forma do projeto:

    Z'' = 6,56·X1 + 3,26·X2 + 6,72·X3 + 1,05·X4

    X1 = Capital de Giro Líquido / Ativo Total
    X2 = Lucros Acumulados / Ativo Total
    X3 = EBIT / Ativo Total
    X4 = Patrimônio Líquido (contábil) / Passivo Total

Zonas oficiais: Z'' > 2,60 (segura) · 1,10 < Z'' ≤ 2,60 (cinzenta) · Z'' ≤ 1,10
(distress/insolvência provável). Como o dossiê avalia uma empresa em
implantação (sem balanço histórico), os componentes usam o **ano de
estabilização** da projeção: Ativo Total ≈ investimento total (Usos), CGL =
ACC − PCC do capital de giro detalhado, Lucros Acumulados = soma do lucro
líquido projetado (retenção integral), EBIT = EBITDA − depreciação fiscal,
PL ≈ recursos próprios + lucros acumulados, Passivo ≈ financiamento de
fomento + saldo devedor SCR. Limitação documentada: é um indicador
*projetado*, não um rating contábil — o valor serve à comparação ordinal
entre cenários, não à emissão de rating.

Saída: ``score_0_100`` + ``classificacao`` (A/B/C/D) + ``faixa_prontidao`` +
``justificativa`` por indicador (cada C lista seus indicadores com pontos,
critério e justificativa pt-BR) + ``dados_faltantes`` (fail-visible: dados
não informados pontuam pouco e são listados, nunca fabricados).

Todos os limiares são parametrizáveis via ``params`` (ver
``PARAMS_SCORE_5CS_PADRAO``) — quando não sobrescritos, DSCR/comprometimento
usam os equivalentes oficiais já resolvidos pelo Check_up BASA conforme a
modalidade (FNO 70%/1,43× · PRONAF 80%/1,25×).
"""

from __future__ import annotations

import dataclasses
import math
from typing import Any, Dict, List, Optional

from src.endividamento_scr import avaliar_endividamento_scr

VERSAO_SCORE_5CS = "1.0"

# ---------------------------------------------------------------------------
# Thresholds parametrizados (documentados). ``None`` = resolve do checkup.
# ---------------------------------------------------------------------------
PARAMS_SCORE_5CS_PADRAO: Dict[str, Any] = {
    # CAPACIDADE — cobertura do serviço da dívida
    "dscr_minimo_piso": None,          # None → checkup.dscr_minimo_basa_equivalente (1,43 FNO / 1,25 PRONAF)
    "dscr_minimo_absoluto": 1.0,       # DSCR < 1,0 = fluxo não cobre a dívida
    "comprometimento_teto_pct": None,  # None → checkup.teto_comprometimento_pct (70% FNO / 80% PRONAF)
    # CAPITAL — estrutura financeira e colchão de absorção
    "contrapartida_minima_pct": 15.0,  # contrapartida própria usualmente exigida pelo gestor
    "contrapartida_parcial_pct": 5.0,  # piso para pontuação parcial
    "capital_social_piso_pct": 30.0,   # Check_up trava #4 (capital social/endividamento)
    # COLATERAL — pisos por linha resolvidos pelo motor de garantias (GAP-03)
    "garantia_piso_pct": None,         # None → piso do motor de garantias (130% FNO etc.)
    # CONDIÇÕES — faixas oficiais Check_up BASA
    "tir_faixa_min_pct": 15.0,
    "tir_faixa_max_pct": 35.0,
    "pn_faixa_min_pct": 5.0,
    "pn_faixa_max_pct": 40.0,
    "redito_receita_piso_pct": 10.0,
    # ALTMAN Z'' (Altman 2000, empresas privadas)
    "altman_z2_limite_segura": 2.60,
    "altman_z2_limite_cinzenta": 1.10,
    "altman_x4_teto_sem_passivo": 20.0,  # empresa sem dívida financeira → X4 não limitado
    # FAIXAS DO SCORE (classificação ordinal da prontidão)
    "faixa_a_min": 80.0,   # A — PRONTA_PARA_PROTOCOLO
    "faixa_b_min": 60.0,   # B — APTA_COM_RESSALVAS
    "faixa_c_min": 40.0,   # C — ATENCAO_GAPS_RELEVANTES (< C → D — NAO_PRONTA)
}

_FAIXAS_ROTULO = {
    "A": "PRONTA_PARA_PROTOCOLO",
    "B": "APTA_COM_RESSALVAS",
    "C": "ATENCAO_GAPS_RELEVANTES",
    "D": "NAO_PRONTA",
}

# Mapa rating BASA → pontos de Caráter (escala AA..H; D..H = bloqueio oficial).
_PONTOS_RATING_BASA = {"AA": 6.0, "A": 5.0, "B": 4.0, "C": 3.0, "D": 0.0, "E": 0.0, "F": 0.0, "G": 0.0, "H": 0.0}

FONTE_METODOLOGICA_5CS = (
    "5 Cs do Crédito (Caráter, Capacidade, Capital, Colateral, Condições) sobre "
    "indicadores do Check_up BASA/SCR/motor; Altman Z'' (Altman, 2000 — "
    "empresas privadas) sobre proxies pro-forma do ano de estabilização."
)

DISCLAIMER_SCORE_5CS = (
    "Score consultivo de prontidão para protocolo gerado deterministicamente "
    "pela plataforma — não constitui rating de crédito, aprovação nem "
    "compromisso de concessão. Dados não informados reduzem a pontuação e "
    "constam em 'dados_faltantes'."
)


# ---------------------------------------------------------------------------
# Helpers (mesma convenção de checkup_basa.py / credit_review.py)
# ---------------------------------------------------------------------------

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


def _num2(valor: Any, casas: int = 2) -> str:
    if not _num(valor):
        return "—"
    return f"{float(valor):.{casas}f}".replace(".", ",")


def _serie_ultimo(serie: Any) -> Optional[float]:
    """Último valor finito de uma série (ano de estabilização)."""
    vals = [float(v) for v in _as_list(serie) if _num(v)]
    return vals[-1] if vals else None


def _indicador(
    codigo: str,
    indicador: str,
    valor: Any,
    valor_formatado: str,
    pontos: float,
    pontos_max: float,
    justificativa: str,
    fonte: str = "",
) -> Dict[str, Any]:
    return {
        "codigo": codigo,
        "indicador": indicador,
        "valor": round(float(valor), 4) if _num(valor) else None,
        "valor_formatado": valor_formatado,
        "pontos": round(float(pontos), 2),
        "pontos_max": pontos_max,
        "justificativa": justificativa,
        "fonte": fonte,
    }


# ---------------------------------------------------------------------------
# Altman Z'' (empresas privadas) — proxies pro-forma
# ---------------------------------------------------------------------------

def calcular_altman_z2_projeto(
    result: Optional[Dict[str, Any]],
    inp: Any = None,
    params: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Calcula o Altman Z'' projetado do empreendimento (empresa privada).

    Retorna dict com ``z`` (None se indisponível), ``zona``
    (segura|cinzenta|distress|indisponivel), componentes X1–X4, bases em R$
    e justificativa. Nunca propaga NaN/inf — componentes inválidos marcam o
    bloco como indisponível.
    """
    p = {**PARAMS_SCORE_5CS_PADRAO, **(params or {})}
    res = _as_dict(result)
    usos = _as_dict(res.get("usos_e_fontes"))
    dre = _as_dict(res.get("dre_detalhada"))
    cap = _as_dict(res.get("capital_giro_detalhado"))
    scr_res = _as_dict(_as_dict(res.get("endividamento_scr")).get("resumo"))

    faltantes: List[str] = []

    ativo = usos.get("usos_total_rs")
    if not _num(ativo) or float(ativo) <= 0.0:
        return {
            "z": None,
            "zona": "indisponivel",
            "x1_cgl_ativo": None, "x2_lucros_acum_ativo": None,
            "x3_ebit_ativo": None, "x4_pl_passivo": None,
            "componentes_rs": {},
            "formula": "Z'' = 6,56×X1 + 3,26×X2 + 6,72×X3 + 1,05×X4 (Altman 2000, empresa privada)",
            "justificativa": "Ativo total (Usos) ausente ou zero — proxies pro-forma indisponíveis.",
            "dados_faltantes": ["usos_e_fontes.usos_total_rs"],
        }
    ativo_f = float(ativo)

    # X1 — CGL/Ativo: ACC − PCC no ano de estabilização (convenção Fleuriet do
    # motor: caixa mínimo + financiamento de vendas + estoques + IVA a
    # apropriar − crédito de fornecedores − impostos a recolher).
    acc = sum(filter(None, [
        _serie_ultimo(cap.get("caixa_minimo_rs")),
        _serie_ultimo(cap.get("financiamento_vendas_rs")),
        _serie_ultimo(cap.get("estoque_materia_prima_rs")),
        _serie_ultimo(cap.get("estoque_material_secundario_rs")),
        _serie_ultimo(cap.get("estoque_produto_acabado_rs")),
        _serie_ultimo(cap.get("iva_credito_apropriar_rs")) or 0.0,
    ]))
    pcc = sum(filter(None, [
        _serie_ultimo(cap.get("credito_fornecedores_rs")),
        _serie_ultimo(cap.get("impostos_a_recolher_rs")),
    ]))
    if not cap:
        faltantes.append("capital_giro_detalhado")
    cgl = acc - pcc
    x1 = cgl / ativo_f

    # X2 — Lucros Acumulados/Ativo: soma do lucro líquido projetado (proxy de
    # retenção integral — empresa em implantação sem histórico).
    ll_serie = [float(v) for v in _as_list(dre.get("lucro_liquido_rs")) if _num(v)]
    lucros_acum = sum(ll_serie)
    if not ll_serie:
        faltantes.append("dre_detalhada.lucro_liquido_rs")
    x2 = lucros_acum / ativo_f

    # X3 — EBIT/Ativo: BL-04 — no motor, `ebitda_lajida_rs` já é líquido de
    # depreciação (= EBIT/LAJIR, pois CPV inclui depreciação). Só subtraímos
    # `dep` se `ebitda_lajida_rs` coincidir explicitamente com `ebitda_lajida_real_rs`
    # (EBITDA verdadeiro), evitando dupla subtração da depreciação.
    ebitda = _serie_ultimo(dre.get("ebitda_lajida_rs"))
    ebit_explicito = _serie_ultimo(dre.get("ebit_lajir_rs"))
    ebitda_real = _serie_ultimo(dre.get("ebitda_lajida_real_rs"))
    dep = _serie_ultimo(dre.get("depreciacao_fiscal_rs")) or 0.0
    ebit: Optional[float] = None
    if ebitda is not None:
        if ebitda_real is not None and dep > 0.01 and abs(ebitda - ebitda_real) < 0.05:
            ebit = ebitda - dep
        else:
            ebit = ebitda
    elif ebit_explicito is not None:
        ebit = ebit_explicito
    elif ebitda_real is not None:
        ebit = ebitda_real - dep
    else:
        faltantes.append("dre_detalhada.ebitda_lajida_rs")
    x3 = (ebit / ativo_f) if ebit is not None else None

    # X4 — PL contábil/Passivo: PL ≈ recursos próprios + lucros acumulados;
    # passivo ≈ financiamento de fomento + saldo devedor SCR.
    proprios = usos.get("recursos_proprios_rs")
    pl = (float(proprios) if _num(proprios) else 0.0) + lucros_acum
    fin = usos.get("financiamento_fomento_rs")
    saldo_scr = scr_res.get("saldo_devedor_total_rs")
    passivo = (float(fin) if _num(fin) else 0.0) + (float(saldo_scr) if _num(saldo_scr) else 0.0)
    x4: Optional[float]
    if passivo > 0.01:
        x4 = pl / passivo
    else:
        # Empresa sem dívida financeira → X4 ilimitado; teto parametrizado
        # documenta a zona segura sem divergir para ∞.
        x4 = float(p["altman_x4_teto_sem_passivo"])

    if x3 is None:
        return {
            "z": None,
            "zona": "indisponivel",
            "x1_cgl_ativo": round(x1, 4), "x2_lucros_acum_ativo": round(x2, 4),
            "x3_ebit_ativo": None, "x4_pl_passivo": round(x4, 4),
            "componentes_rs": {
                "ativo_total_rs": round(ativo_f, 2), "cgl_rs": round(cgl, 2),
                "lucros_acumulados_rs": round(lucros_acum, 2), "ebit_rs": None,
                "patrimonio_liquido_rs": round(pl, 2), "passivo_total_rs": round(passivo, 2),
            },
            "formula": "Z'' = 6,56×X1 + 3,26×X2 + 6,72×X3 + 1,05×X4 (Altman 2000, empresa privada)",
            "justificativa": "EBIT do ano de estabilização indisponível (DRE ausente).",
            "dados_faltantes": faltantes,
        }

    z = 6.56 * x1 + 3.26 * x2 + 6.72 * x3 + 1.05 * x4
    lim_seg = float(p["altman_z2_limite_segura"])
    lim_cin = float(p["altman_z2_limite_cinzenta"])
    if z > lim_seg:
        zona = "segura"
    elif z > lim_cin:
        zona = "cinzenta"
    else:
        zona = "distress"

    zona_txt = {
        "segura": f"zona segura (Z'' > {_num2(lim_seg)}) — baixa probabilidade de insolvência",
        "cinzenta": f"zona cinzenta ({_num2(lim_cin)} < Z'' ≤ {_num2(lim_seg)}) — atenção",
        "distress": f"zona de distress (Z'' ≤ {_num2(lim_cin)}) — insolvência provável",
    }[zona]
    just = (
        f"Z'' projetado de {_num2(z)} → {zona_txt}. Componentes: CGL {_brl(cgl)} "
        f"(X1={_num2(x1, 3)}), lucros acumulados {_brl(lucros_acum)} (X2={_num2(x2, 3)}), "
        f"EBIT {_brl(ebit)} (X3={_num2(x3, 3)}), PL {_brl(pl)}/passivo {_brl(passivo)} "
        f"(X4={_num2(x4, 3)}). Proxies pro-forma do ano de estabilização."
    )

    return {
        "z": round(z, 4),
        "zona": zona,
        "x1_cgl_ativo": round(x1, 4),
        "x2_lucros_acum_ativo": round(x2, 4),
        "x3_ebit_ativo": round(x3, 4),
        "x4_pl_passivo": round(x4, 4),
        "componentes_rs": {
            "ativo_total_rs": round(ativo_f, 2),
            "cgl_rs": round(cgl, 2),
            "lucros_acumulados_rs": round(lucros_acum, 2),
            "ebit_rs": round(ebit, 2) if ebit is not None else None,
            "patrimonio_liquido_rs": round(pl, 2),
            "passivo_total_rs": round(passivo, 2),
        },
        "formula": "Z'' = 6,56×X1 + 3,26×X2 + 6,72×X3 + 1,05×X4 (Altman 2000, empresa privada)",
        "justificativa": just,
        "dados_faltantes": faltantes,
    }


# ---------------------------------------------------------------------------
# Score principal — 5 Cs × 20 pontos
# ---------------------------------------------------------------------------

def build_score_prontidao_5cs(
    result: Optional[Dict[str, Any]],
    inp: Any = None,
    checkup: Optional[Dict[str, Any]] = None,
    endiv_scr: Optional[Dict[str, Any]] = None,
    params: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Score de prontidão de protocolo 0–100 (5 Cs + Altman Z'').

    Parâmetros:
        result: dict de ``FinancialViabilityDAG.evaluate()`` (tolera None).
        inp: ``MinimumViableProjectInputs`` ou dict equivalente.
        checkup: saída de ``build_checkup_basa`` (recomputa se ausente).
        endiv_scr: saída de ``avaliar_endividamento_scr`` (recomputa se ausente).
        params: overrides de ``PARAMS_SCORE_5CS_PADRAO``.
    """
    p = {**PARAMS_SCORE_5CS_PADRAO, **(params or {})}
    res = _as_dict(result)
    inputs_dict = _inputs_dict(inp)

    ck = _as_dict(checkup)
    if not ck:
        from src.checkup_basa import build_checkup_basa
        ck = build_checkup_basa(res, inp)
    travas = _as_dict(ck.get("travas_por_codigo"))

    scr = _as_dict(endiv_scr)
    if not scr:
        scr = (
            res.get("endividamento_scr")
            if isinstance(res.get("endividamento_scr"), dict)
            else avaliar_endividamento_scr(
                inputs_dict.get("dividas_existentes_scr"),
                inputs_dict.get("restritivos"),
                scr_data_base=inputs_dict.get("scr_data_base"),
                data_protocolo_ref=inputs_dict.get("data_documento") or None,
            )
        )

    solv = _as_dict(res.get("solvencia_bancaria"))
    politica = _as_dict(solv.get("politica"))
    indic = _as_dict(res.get("indicadores_viabilidade"))
    usos = _as_dict(res.get("usos_e_fontes"))
    enq = _as_dict(res.get("enquadramento_e_financiadores"))
    aud = _as_dict(res.get("auditoria_grafo"))

    dados_faltantes: List[str] = []

    dscr_piso = (
        float(p["dscr_minimo_piso"]) if _num(p["dscr_minimo_piso"])
        else float(ck.get("dscr_minimo_basa_equivalente") or 1.43)
    )
    teto_comp = (
        float(p["comprometimento_teto_pct"]) if _num(p["comprometimento_teto_pct"])
        else float(ck.get("teto_comprometimento_pct") or 70.0)
    )

    fin = usos.get("financiamento_fomento_rs")
    # Três estados distintos: dívida a servir (fin > 0), projeto avaliado
    # integralmente próprio (fin == 0) e demanda não aferível (fin ausente —
    # resultado do motor incompleto). Só o segundo pontua como "sem dívida".
    fin_informado = _num(fin)
    tem_divida = fin_informado and float(fin) > 0.01
    sem_divida = fin_informado and float(fin) <= 0.01

    # ------------------------------------------------------------------
    # C1 — CARÁTER (20): comportamento creditício observável (SCR/restritivos)
    # ------------------------------------------------------------------
    scr_resumo = _as_dict(scr.get("resumo"))
    scr_rest = _as_dict(scr.get("restritivos"))
    scr_informado = bool(scr.get("ativo")) or bool(scr_rest.get("informado"))
    soma_vp = scr_resumo.get("soma_vencido_prejuizo_rs")

    ind_carater: List[Dict[str, Any]] = []
    if not scr_informado:
        dados_faltantes.append("SCR/endividamento prévio não informado")
        ind_carater.append(_indicador(
            "scr_vencido_prejuizo", "SCR — saldo vencido/em prejuízo",
            None, "não informado", 4.0, 8.0,
            "Quadro SCR não informado — pontuação neutra provisória (8 pts exigem consulta limpa).",
            "SCR/Bacen — Quadro de Endividamento BASA",
        ))
        ind_carater.append(_indicador(
            "restritivos_cadastrais", "Restritivos cadastrais (SERASA/CADIN/CIOB)",
            None, "não informado", 3.0, 6.0,
            "Consulta restritiva não informada — pontuação neutra provisória.",
            "Restritivos na data do protocolo",
        ))
        ind_carater.append(_indicador(
            "rating_basa", "Rating de risco BASA (escala AA..H)",
            None, "não informado", 3.0, 6.0,
            "Rating não informado — pontuação neutra provisória (obter na agência antes da contratação).",
            "FCR::PRINCIP!A436:D446",
        ))
    else:
        if _num(soma_vp) and float(soma_vp) <= 0.0:
            ind_carater.append(_indicador(
                "scr_vencido_prejuizo", "SCR — saldo vencido/em prejuízo",
                0.0, _brl(0.0), 8.0, 8.0,
                "Nenhum saldo vencido ou em prejuízo no SCR — histórico de pagamento íntegro.",
                "SCR/Bacen — trava oficial BASA (vencido+prejuízo > 0 bloqueia)",
            ))
        else:
            ind_carater.append(_indicador(
                "scr_vencido_prejuizo", "SCR — saldo vencido/em prejuízo",
                soma_vp, _brl(soma_vp), 0.0, 8.0,
                f"SCR com R$ {_brl(soma_vp)} vencido/em prejuízo — inadimplência ativa bloqueia crédito (trava oficial BASA).",
                "SCR/Bacen — trava oficial BASA (vencido+prejuízo > 0 bloqueia)",
            ))

        if scr_rest.get("bloqueado_por_restritivo_cadastral"):
            restricoes = ", ".join(str(x) for x in _as_list(scr_rest.get("restricoes_ativas"))) or "SERASA/CADIN/CIOB"
            ind_carater.append(_indicador(
                "restritivos_cadastrais", "Restritivos cadastrais (SERASA/CADIN/CIOB)",
                1.0, f"ativo ({restricoes})", 0.0, 6.0,
                f"Restritivo cadastral ativo ({restricoes}) — impede emissão da proposta (trava 19 BASA).",
                "PRINCIP!C647 — INDICADOR_RESTRICAO",
            ))
        else:
            ind_carater.append(_indicador(
                "restritivos_cadastrais", "Restritivos cadastrais (SERASA/CADIN/CIOB)",
                0.0, "limpo", 6.0, 6.0,
                "Sem restritivo cadastral ativo na consulta informada.",
                "SERASA/CADIN/CIOB — data do protocolo",
            ))

        rating = scr_rest.get("rating_risco_basa")
        pts_rating = _PONTOS_RATING_BASA.get(str(rating or "").upper())
        if pts_rating is None:
            dados_faltantes.append("rating de risco BASA não informado")
            ind_carater.append(_indicador(
                "rating_basa", "Rating de risco BASA (escala AA..H)",
                None, str(scr_rest.get("rating_informado_raw") or "não informado"),
                3.0, 6.0,
                "Rating ausente/fora da escala AA..H — pontuação neutra provisória; na contratação é bloqueio (MOTOR §6.1 #09/#25).",
                "FCR::PRINCIP!A436:D446",
            ))
        else:
            just_rt = (
                f"Rating '{rating}' — sem redutor de teto."
                if str(rating).upper() == "AA"
                else f"Rating '{rating}' — redutor de teto para {_num2(scr_rest.get('rating_redutor_pct'), 0)}%."
                if str(rating).upper() in ("A", "B", "C")
                else f"Rating '{rating}' na faixa bloqueada D–H — redutor 0%, inelegível."
            )
            ind_carater.append(_indicador(
                "rating_basa", "Rating de risco BASA (escala AA..H)",
                None, str(rating), pts_rating, 6.0, just_rt,
                "FCR::PRINCIP!A436:D446 — tabela de redutores por risco",
            ))

    # ------------------------------------------------------------------
    # C2 — CAPACIDADE (20): fluxo de caixa servindo a dívida
    # ------------------------------------------------------------------
    ind_capacidade: List[Dict[str, Any]] = []
    dscr_min = politica.get("dscr_minimo_observado")
    if not _num(dscr_min):
        dscr_min = ck.get("dscr_minimo_observado")

    if not fin_informado:
        dados_faltantes.append("demanda de financiamento (usos_e_fontes.financiamento_fomento_rs)")
        ind_capacidade.append(_indicador(
            "dscr_minimo", "DSCR/ICSD mínimo observado",
            None, "—", 0.0, 12.0,
            "Demanda de financiamento ausente no resultado do motor — capacidade não aferível.",
            "solvencia_bancaria.politica",
        ))
        ind_capacidade.append(_indicador(
            "comprometimento", "Comprometimento da disponibilidade bruta",
            None, "—", 0.0, 8.0,
            "Demanda de financiamento ausente — comprometimento não aferível.",
            "Check_up trava #12",
        ))
    elif sem_divida:
        ind_capacidade.append(_indicador(
            "dscr_minimo", "DSCR/ICSD mínimo observado",
            None, "sem dívida", 12.0, 12.0,
            "Projeto integralmente próprio — não há serviço de dívida a cobrir.",
            "solvencia_bancaria.politica",
        ))
        ind_capacidade.append(_indicador(
            "comprometimento", "Comprometimento da disponibilidade bruta",
            0.0, _pct(0.0), 8.0, 8.0,
            "Sem serviço de dívida — comprometimento do lucro operacional nulo.",
            "Check_up trava #12 (CRÍTICA!AB13 / Cap_Pag!V27)",
        ))
    else:
        if _num(dscr_min):
            if float(dscr_min) >= dscr_piso:
                pts_dscr, just_d = 12.0, (
                    f"DSCR mínimo {_ratio(dscr_min)} ≥ piso {_ratio(dscr_piso)} — "
                    "caixa cobre o serviço da dívida em todos os exercícios."
                )
            elif float(dscr_min) >= float(p["dscr_minimo_absoluto"]):
                pts_dscr, just_d = 6.0, (
                    f"DSCR mínimo {_ratio(dscr_min)} entre 1,00 e {_ratio(dscr_piso)} — "
                    "cobre a dívida, mas abaixo do equivalente oficial do teto de comprometimento."
                )
            else:
                pts_dscr, just_d = 0.0, (
                    f"DSCR mínimo {_ratio(dscr_min)} < 1,00 — o fluxo não cobre o serviço da dívida."
                )
            ind_capacidade.append(_indicador(
                "dscr_minimo", "DSCR/ICSD mínimo observado",
                dscr_min, _ratio(dscr_min), pts_dscr, 12.0, just_d,
                f"piso {_ratio(dscr_piso)} (modalidade {ck.get('modalidade', 'FNO_EMPRESARIAL')})",
            ))
        else:
            dados_faltantes.append("série ICSD/DSCR do motor")
            ind_capacidade.append(_indicador(
                "dscr_minimo", "DSCR/ICSD mínimo observado",
                None, "—", 0.0, 12.0,
                "Série ICSD/DSCR ausente no resultado do motor — capacidade não aferível.",
                "solvencia_bancaria.politica",
            ))

        comp_max = ck.get("comprometimento_maximo_pct")
        if _num(comp_max):
            pts_c = 8.0 if float(comp_max) <= teto_comp else 0.0
            ind_capacidade.append(_indicador(
                "comprometimento", "Comprometimento da disponibilidade bruta",
                comp_max, _pct(comp_max), pts_c, 8.0,
                (
                    f"Comprometimento máximo {_pct(comp_max)} ≤ teto {_pct(teto_comp, 0)}."
                    if pts_c else
                    f"Comprometimento máximo {_pct(comp_max)} excede o teto oficial de {_pct(teto_comp, 0)} — trava de aprovação BASA."
                ),
                "Check_up trava #12 (CRÍTICA!AB13 / Cap_Pag!V27)",
            ))
        else:
            dados_faltantes.append("comprometimento da disponibilidade bruta (Check_up #12)")
            ind_capacidade.append(_indicador(
                "comprometimento", "Comprometimento da disponibilidade bruta",
                None, "—", 0.0, 8.0,
                "Comprometimento não aferido (cronograma/CFADS ausentes).",
                "Check_up trava #12",
            ))

    # ------------------------------------------------------------------
    # C3 — CAPITAL (20): colchão financeiro (contrapartida, capital social,
    # solidez patrimonial projetada via Altman Z'')
    # ------------------------------------------------------------------
    ind_capital: List[Dict[str, Any]] = []
    proprios = usos.get("recursos_proprios_rs")
    usos_total = usos.get("usos_total_rs")
    if _num(proprios) and _num(usos_total) and float(usos_total) > 0.0:
        prop_pct = float(proprios) / float(usos_total) * 100.0
        if prop_pct >= float(p["contrapartida_minima_pct"]):
            pts_cp = 6.0
        elif prop_pct >= float(p["contrapartida_parcial_pct"]):
            pts_cp = 3.0
        elif prop_pct > 0.0:
            pts_cp = 1.0
        else:
            pts_cp = 0.0
        ind_capital.append(_indicador(
            "contrapartida", "Contrapartida própria sobre os usos",
            prop_pct, _pct(prop_pct), pts_cp, 6.0,
            (
                f"Recursos próprios de {_pct(prop_pct)} dos usos ≥ mínimo de {_num2(p['contrapartida_minima_pct'], 0)}%."
                if pts_cp == 6.0 else
                f"Recursos próprios de {_pct(prop_pct)} dos usos abaixo do mínimo de {_num2(p['contrapartida_minima_pct'], 0)}% — gestores exigem contrapartida."
            ),
            "usos_e_fontes",
        ))
    else:
        dados_faltantes.append("recursos próprios / usos totais")
        ind_capital.append(_indicador(
            "contrapartida", "Contrapartida própria sobre os usos",
            None, "—", 0.0, 6.0,
            "Recursos próprios ou usos totais ausentes — contrapartida não aferível.",
            "usos_e_fontes",
        ))

    trava_cs = _as_dict(travas.get("capital_social_endividamento"))
    cs_val = trava_cs.get("valor")
    cs_status = trava_cs.get("status")
    if not fin_informado:
        dados_faltantes.append("capital_social_integralizado_rs")
        ind_capital.append(_indicador(
            "capital_social", "Capital social integralizado / endividamento",
            None, "—", 0.0, 6.0,
            "Demanda de financiamento ausente — trava #4 não aferível.",
            "Check_up trava #4 (≥ 30%)",
        ))
    elif sem_divida:
        ind_capital.append(_indicador(
            "capital_social", "Capital social integralizado / endividamento",
            None, "sem dívida", 6.0, 6.0,
            "Sem endividamento de fomento — trava de capital social não se aplica.",
            "Check_up trava #4 (≥ 30%)",
        ))
    elif cs_status == "PREJUDICADO" or not _num(cs_val):
        dados_faltantes.append("capital_social_integralizado_rs")
        ind_capital.append(_indicador(
            "capital_social", "Capital social integralizado / endividamento",
            None, "não informado", 0.0, 6.0,
            f"Capital social não informado — trava #4 exige ≥ {_num2(p['capital_social_piso_pct'], 0)}% do endividamento (Contrato Social/balanço).",
            "Check_up trava #4 (≥ 30%)",
        ))
    else:
        pts_cs = 6.0 if cs_status == "OK" else 0.0
        ind_capital.append(_indicador(
            "capital_social", "Capital social integralizado / endividamento",
            cs_val, _pct(cs_val), pts_cs, 6.0,
            (
                f"Capital social cobre {_pct(cs_val)} do endividamento ≥ piso {_num2(p['capital_social_piso_pct'], 0)}%."
                if pts_cs else
                f"Capital social cobre {_pct(cs_val)} do endividamento < piso {_num2(p['capital_social_piso_pct'], 0)}% — integralizar aumento de capital."
            ),
            "Check_up trava #4 (≥ 30%)",
        ))

    altman = calcular_altman_z2_projeto(res, inp, params=p)
    zona = altman.get("zona")
    dados_faltantes.extend(altman.get("dados_faltantes") or [])
    pts_alt = {"segura": 8.0, "cinzenta": 4.0, "distress": 0.0, "indisponivel": 0.0}.get(str(zona), 0.0)
    ind_capital.append(_indicador(
        "altman_z2", "Altman Z'' projetado (empresa privada)",
        altman.get("z"), _num2(altman.get("z")), pts_alt, 8.0,
        str(altman.get("justificativa") or "Altman Z'' indisponível."),
        "Altman (2000) Z'' — proxies pro-forma",
    ))

    # ------------------------------------------------------------------
    # C4 — COLATERAL (20): cobertura real das garantias vs piso da linha
    # ------------------------------------------------------------------
    ind_colateral: List[Dict[str, Any]] = []
    gar_est: Dict[str, Any] = {}
    try:
        from src import despacho_agencia as _despacho_gar
        gar_est = _as_dict(_despacho_gar.avaliar_cobertura_garantias_bancarias(inputs_dict, res))
    except Exception:
        gar_est = {}
    cob_ini = _as_dict(gar_est.get("cobertura_inicial"))
    cob_fin = _as_dict(gar_est.get("cobertura_final"))

    def _pts_garantia(cob: Dict[str, Any], trava_cod: str, nome: str) -> Dict[str, Any]:
        idx = cob.get("indice_pct")
        piso = (
            float(p["garantia_piso_pct"]) if _num(p["garantia_piso_pct"])
            else cob.get("piso_pct")
        )
        trava = _as_dict(travas.get(trava_cod))
        if not _num(idx) and _num(trava.get("valor")):
            idx = trava.get("valor")
        if not fin_informado:
            dados_faltantes.append(f"cobertura de garantias ({trava_cod})")
            return _indicador(
                trava_cod, nome, None, "—", 0.0, 10.0,
                "Demanda de financiamento ausente — cobertura não aferível.",
                "Motor de garantias GAP-03 / Check_up #10–11",
            )
        if sem_divida:
            return _indicador(
                trava_cod, nome, None, "sem dívida", 10.0, 10.0,
                "Sem financiamento — cobertura de garantias não se aplica.",
                "Motor de garantias GAP-03 / Check_up #10–11",
            )
        if not _num(idx) or not _num(piso) or float(piso) <= 0.0:
            dados_faltantes.append(f"cobertura de garantias ({trava_cod})")
            return _indicador(
                trava_cod, nome, None, "não informado", 0.0, 10.0,
                "Cobertura de garantias não aferida — informar bens ofertados no dossiê.",
                "Motor de garantias GAP-03 / Check_up #10–11",
            )
        idx_f, piso_f = float(idx), float(piso)
        pts = round(min(10.0, (idx_f / piso_f) * 10.0), 2)
        return _indicador(
            trava_cod, nome, idx_f, _pct(idx_f), pts, 10.0,
            (
                f"Cobertura de {_pct(idx_f)} ≥ piso da linha de {_pct(piso_f, 0)}."
                if idx_f >= piso_f else
                f"Cobertura de {_pct(idx_f)} abaixo do piso da linha de {_pct(piso_f, 0)} — pontuação proporcional; ofertar garantia adicional."
            ),
            "Motor de garantias GAP-03 / Check_up #10–11",
        )

    ind_colateral.append(_pts_garantia(cob_ini, "garantia_inicial_financiamento", "Garantia inicial / financiamento"))
    ind_colateral.append(_pts_garantia(cob_fin, "garantia_final_financiamento", "Garantias totais / financiamento"))

    # ------------------------------------------------------------------
    # C5 — CONDIÇÕES (20): linha elegível e conjuntura do projeto
    # ------------------------------------------------------------------
    ind_condicoes: List[Dict[str, Any]] = []
    linhas_elegiveis = _as_list(enq.get("linhas_elegiveis"))
    ind_condicoes.append(_indicador(
        "linha_elegivel", "Linha de crédito elegível resolvida",
        float(len(linhas_elegiveis)), str(len(linhas_elegiveis)),
        5.0 if linhas_elegiveis else 0.0, 5.0,
        (
            f"{len(linhas_elegiveis)} linha(s) elegível(is) resolvida(s) para porte/setor/jurisdição."
            if linhas_elegiveis else
            "Nenhuma linha elegível (FNO/BNDES/Pronampe/FINEP) — sem objeto de protocolo."
        ),
        "enquadramento_e_financiadores",
    ))

    tir = indic.get("tir_interna_6_anos_pct")
    tma = aud.get("tma_efetiva_aa")
    tir_min, tir_max = float(p["tir_faixa_min_pct"]), float(p["tir_faixa_max_pct"])
    if _num(tir):
        tir_f = float(tir)
        if tir_min <= tir_f <= tir_max:
            pts_tir, just_tir = 5.0, f"TIR {_pct(tir_f, 1)} a.a. dentro da faixa de referência BASA [{_num2(tir_min, 0)}%, {_num2(tir_max, 0)}%]."
        elif _num(tma) and tir_f > float(tma) * 100.0:
            pts_tir, just_tir = 2.5, f"TIR {_pct(tir_f, 1)} a.a. fora da faixa [{_num2(tir_min, 0)}%, {_num2(tir_max, 0)}%], mas acima da TMA {_pct(float(tma) * 100.0, 1)} — documentar memória de cálculo."
        else:
            pts_tir, just_tir = 0.0, f"TIR {_pct(tir_f, 1)} a.a. fora da faixa [{_num2(tir_min, 0)}%, {_num2(tir_max, 0)}%] e/ou abaixo da TMA — atratividade econômica questionável."
        ind_condicoes.append(_indicador(
            "tir_faixa", "TIR na faixa de referência BASA",
            tir_f, f"{_pct(tir_f, 1)} a.a.", pts_tir, 5.0, just_tir,
            f"Check_up trava #6 [{_num2(tir_min, 0)}%, {_num2(tir_max, 0)}%]",
        ))
    else:
        dados_faltantes.append("TIR do projeto")
        st = indic.get("tir_status")
        ind_condicoes.append(_indicador(
            "tir_faixa", "TIR na faixa de referência BASA",
            None, f"— ({st or 'ausente'})", 0.0, 5.0,
            (
                "TIR indefinida/ambígua — usar VPL e ICSD como métricas de decisão."
                if st in ("indefinida", "multiplas_raizes") else
                "TIR ausente no resultado do motor."
            ),
            f"Check_up trava #6 [{_num2(tir_min, 0)}%, {_num2(tir_max, 0)}%]",
        ))

    trava_red = _as_dict(travas.get("redito_receita"))
    red_val = trava_red.get("valor")
    if _num(red_val):
        pts_red = 5.0 if float(red_val) >= float(p["redito_receita_piso_pct"]) else 0.0
        ind_condicoes.append(_indicador(
            "redito_receita", "Relação Rédito / Receita (LAIR/ROB)",
            red_val, _pct(red_val), pts_red, 5.0,
            (
                f"LAIR/ROB de {_pct(red_val)} ≥ piso de {_num2(p['redito_receita_piso_pct'], 0)}% na estabilização."
                if pts_red else
                f"LAIR/ROB de {_pct(red_val)} < piso de {_num2(p['redito_receita_piso_pct'], 0)}% — margem operacional apertada."
            ),
            "Check_up trava #5 (≥ 10%)",
        ))
    else:
        dados_faltantes.append("relação Rédito/Receita (DRE)")
        ind_condicoes.append(_indicador(
            "redito_receita", "Relação Rédito / Receita (LAIR/ROB)",
            None, "—", 0.0, 5.0,
            "DRE ausente ou receita nula — relação Rédito/Receita não aferível.",
            "Check_up trava #5 (≥ 10%)",
        ))

    trava_pn = _as_dict(travas.get("ponto_nivelamento"))
    pn_val = trava_pn.get("valor")
    pn_min, pn_max = float(p["pn_faixa_min_pct"]), float(p["pn_faixa_max_pct"])
    if _num(pn_val):
        pn_f = float(pn_val)
        pts_pn = 5.0 if pn_min <= pn_f <= pn_max else 0.0
        ind_condicoes.append(_indicador(
            "ponto_nivelamento", "Ponto de Nivelamento (PN)",
            pn_f, _pct(pn_f), pts_pn, 5.0,
            (
                f"PN de {_pct(pn_f)} dentro da faixa [{_num2(pn_min, 0)}%, {_num2(pn_max, 0)}%] — estrutura de custos equilibrada."
                if pts_pn else
                f"PN de {_pct(pn_f)} fora da faixa [{_num2(pn_min, 0)}%, {_num2(pn_max, 0)}%] — vulnerabilidade a quedas de receita ou custos subestimados."
            ),
            f"Check_up trava #7 [{_num2(pn_min, 0)}%, {_num2(pn_max, 0)}%]",
        ))
    else:
        dados_faltantes.append("Ponto de Nivelamento (PEO/ROB)")
        ind_condicoes.append(_indicador(
            "ponto_nivelamento", "Ponto de Nivelamento (PN)",
            None, "—", 0.0, 5.0,
            "PEO ou ROB ausentes — PN não aferível.",
            f"Check_up trava #7 [{_num2(pn_min, 0)}%, {_num2(pn_max, 0)}%]",
        ))

    # ------------------------------------------------------------------
    # Consolidação
    # ------------------------------------------------------------------
    def _bloco_c(nome: str, indicadores: List[Dict[str, Any]]) -> Dict[str, Any]:
        return {
            "pontos": round(sum(float(i["pontos"]) for i in indicadores), 2),
            "pontos_max": 20.0,
            "indicadores": indicadores,
            "nome": nome,
        }

    cs = {
        "carater": _bloco_c("Caráter", ind_carater),
        "capacidade": _bloco_c("Capacidade", ind_capacidade),
        "capital": _bloco_c("Capital", ind_capital),
        "colateral": _bloco_c("Colateral", ind_colateral),
        "condicoes": _bloco_c("Condições", ind_condicoes),
    }
    score = round(min(100.0, max(0.0, sum(c["pontos"] for c in cs.values()))), 1)

    if score >= float(p["faixa_a_min"]):
        classe = "A"
    elif score >= float(p["faixa_b_min"]):
        classe = "B"
    elif score >= float(p["faixa_c_min"]):
        classe = "C"
    else:
        classe = "D"

    return {
        "versao": VERSAO_SCORE_5CS,
        "score_0_100": score,
        "classificacao": classe,
        "faixa_prontidao": _FAIXAS_ROTULO[classe],
        "cs": cs,
        "altman_z2": altman,
        "dados_faltantes": sorted(set(dados_faltantes)),
        "parametros": {
            k: v for k, v in {
                "dscr_minimo_piso": dscr_piso,
                "comprometimento_teto_pct": teto_comp,
                "contrapartida_minima_pct": p["contrapartida_minima_pct"],
                "contrapartida_parcial_pct": p["contrapartida_parcial_pct"],
                "capital_social_piso_pct": p["capital_social_piso_pct"],
                "garantia_piso_pct": p["garantia_piso_pct"],
                "tir_faixa_min_pct": p["tir_faixa_min_pct"],
                "tir_faixa_max_pct": p["tir_faixa_max_pct"],
                "pn_faixa_min_pct": p["pn_faixa_min_pct"],
                "pn_faixa_max_pct": p["pn_faixa_max_pct"],
                "redito_receita_piso_pct": p["redito_receita_piso_pct"],
                "altman_z2_limite_segura": p["altman_z2_limite_segura"],
                "altman_z2_limite_cinzenta": p["altman_z2_limite_cinzenta"],
                "altman_x4_teto_sem_passivo": p["altman_x4_teto_sem_passivo"],
                "faixa_a_min": p["faixa_a_min"],
                "faixa_b_min": p["faixa_b_min"],
                "faixa_c_min": p["faixa_c_min"],
            }.items()
        },
        "fonte_metodologica": FONTE_METODOLOGICA_5CS,
        "disclaimer": DISCLAIMER_SCORE_5CS,
    }
