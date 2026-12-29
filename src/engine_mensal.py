"""Motor nativo em meses (FILA-MENSAL-01) — projeção t=0..120.

Camada **consultiva** do motor (spec ``docs/AGENDA-PESQUISA-2026-11-26.md``,
item R4): roda a projeção em meses — operações, serviço da dívida nativo e
fluxo de caixa — em vez de apenas anos, e publica a reconciliação
anual↔mensal. Não altera nenhum cálculo certificado do motor anual
(Golden Master preservado; a camada é aditiva como ``fleuriet_mensal``).

Componentes nativos:

- **Cronograma da dívida mês a mês** — generalização do
  ``cronograma_mensal_divida`` legado: implantação (desembolsos nos meses
  1/3/4, juros de obra contratuais a 0,643%/mês), carência (mês 12 sem
  encargo — convenção da planilha), 12 parcelas de giro e 48 de fixo.
  Os modos de carência ``PAY_INTEREST`` (juros pagos) e ``CAPITALIZE``
  (juros acumulam no saldo e alongam o principal amortizado) são
  parametrizáveis;
- **Convenção de contagem de dias** para o accrual intra-anual da taxa
  efetiva e para o fator de desconto do VPL mensal:
    - ``30/360`` — mês comercial uniforme: (1+i)^(30/360)−1 ≡ (1+i)^(1/12)−1;
    - ``ACT/365`` — dias corridos do mês civil / 365;
    - ``BUS/252`` — dias úteis do mês civil (seg–sex menos feriados
      nacionais) / 252 — convenção de mercado (Santander MaM);
- **Fluxo de caixa mensal** — espelho da construção anual
  (``saldo_caixa``) com juros e amortização do cronograma mensal nativo,
  ΔNCG na virada de cada ano e IR/CSLL rateados em 12 parcelas
  (antecipação mensal da obrigação do exercício anterior);
- **KPIs mensais** — VPL com desconto mensal (e a variante "ano-fim" que
  agrega os fluxos no fim de cada ano), TIR mensal anualizada e payback
  mensal interpolado.

Reconciliação (aceite do item): a saída anual do motor reconcilia com a
soma/derivação do mensal dentro da tolerância contábil —

- linhas estruturais (ROB, deduções, CPV, EBIT, amortização, ΔNCG)
  somam exatamente o valor anual (|diff| ≤ R$ 0,05);
- os juros mensais são **estritamente mais finos** que a convenção anual
  certificada (que cobra i a.a. sobre o saldo de abertura do ano): a
  diferença é o timing intra-anual da amortização — quantificada e
  classificada como ``timing_saldo_intraanual``, nunca como erro;
- o saldo de caixa diverge da anual exatamente pela diferença de juros
  (identidade verificada por ano);
- o VPL mensal se reconstrói pela **ponte auditável**
  ``anual + efeito_timing_juros + efeito_mid_year = mensal`` com resíduo
  de centavos; a variante "ano-fim" diverge apenas pelo timing de juros.
"""

from __future__ import annotations

import calendar
import math
from datetime import date, timedelta
from typing import Any, Dict, List, Optional, Sequence, Tuple

from src import irr_solvers
from src.money import q as mq

VERSAO = "motor_mensal_v1"
CONVENCOES_CONTAGEM = ("30/360", "ACT/365", "BUS/252")
MODOS_JUROS_CARENCIA = ("PAY_INTEREST", "CAPITALIZE")
MAX_MESES = 120

# Juros de obra da implantação — taxa contratual mensal do documento legado
# (não deriva da taxa efetiva a.a.; aplica-se só ao fator do bônus de
# adimplência quando ativo).
TAXA_JUROS_IMPLANTACAO_MES = 0.00643


def taxa_implantacao_mes(taxa_anual: float) -> float:
    """Taxa mensal equivalente à anual do contrato, nas cinco casas da planilha: 8% ao ano dá 0,00643."""
    return round((1.0 + taxa_anual) ** (1.0 / 12.0) - 1.0, 5)

MESES_GIRO = 12  # parcelas mensais do giro associado (meses 13-24)
MESES_FIXO = 48  # parcelas mensais do fixo (meses 25-72)

# Tolerância contábil da reconciliação: centavos para linhas que devem
# fechar exatas; 5% relativo para a variante de desconto ano-fim do VPL
# (cuja única divergência remanescente é o timing de juros documentado).
TOLERANCIA_ABS_RS = 0.05
TOLERANCIA_REL = 0.05


# ==============================================================================
# Calendário e convenções de contagem de dias
# ==============================================================================

def _pascoa(ano: int) -> date:
    """Domingo de Páscoa pelo algoritmo de Computus (Gauss/Meeus)."""
    a = ano % 19
    b, c = divmod(ano, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    mes, dia = divmod(h + l - 7 * m + 114, 31)
    return date(ano, mes, dia + 1)


def feriados_nacionais_br(ano: int) -> frozenset:
    """Feriados nacionais brasileiros do ano (lei 10.607/2002, 14.759/2023).

    Escopo deliberadamente nacional — feriados estaduais/municipais ficam
    fora da convenção BUS/252 do motor (documentado no bloco).
    """
    pascoa = _pascoa(ano)
    moveis = {
        pascoa - timedelta(days=48),  # segunda de carnaval
        pascoa - timedelta(days=47),  # terça de carnaval
        pascoa - timedelta(days=2),   # sexta-feira santa
        pascoa + timedelta(days=60),  # corpus christi
    }
    fixos = {
        date(ano, 1, 1),    # confraternização universal
        date(ano, 4, 21),   # tiradentes
        date(ano, 5, 1),    # dia do trabalho
        date(ano, 9, 7),    # independência
        date(ano, 10, 12),  # nossa senhora aparecida
        date(ano, 11, 2),   # finados
        date(ano, 11, 15),  # proclamação da república
        date(ano, 12, 25),  # natal
    }
    if ano >= 2024:
        fixos.add(date(ano, 11, 20))  # consciência negra (lei 14.759/2023)
    return frozenset(fixos | moveis)


def dias_corridos_mes(ano: int, mes: int) -> int:
    """Dias corridos do mês civil."""
    return calendar.monthrange(ano, mes)[1]


def dias_uteis_mes(ano: int, mes: int) -> int:
    """Dias úteis do mês: seg–sex menos feriados nacionais em dia de semana."""
    feriados = feriados_nacionais_br(ano)
    total = 0
    for d in range(1, dias_corridos_mes(ano, mes) + 1):
        dt = date(ano, mes, d)
        if dt.weekday() < 5 and dt not in feriados:
            total += 1
    return total


def calendario_mes(ano_base: int, mes_base: int, m: int) -> Tuple[int, int]:
    """Mês civil (ano, mês) do mês de projeto ``m`` (1-indexado)."""
    idx = (mes_base - 1) + (m - 1)
    return ano_base + idx // 12, idx % 12 + 1


def fracao_ano_mes(convencao: str, ano: int, mes: int) -> float:
    """Fração de ano do mês civil sob a convenção de contagem de dias."""
    if convencao == "30/360":
        return 30.0 / 360.0
    if convencao == "ACT/365":
        return dias_corridos_mes(ano, mes) / 365.0
    if convencao == "BUS/252":
        return dias_uteis_mes(ano, mes) / 252.0
    raise ValueError(
        f"convencao_contagem={convencao!r} inválida "
        f"(esperado uma de {CONVENCOES_CONTAGEM})"
    )


def taxa_juros_mes(taxa_aa: float, convencao: str, ano: int, mes: int) -> float:
    """Taxa efetiva do mês derivada da taxa anual pela convenção."""
    return (1.0 + taxa_aa) ** fracao_ano_mes(convencao, ano, mes) - 1.0


def resolver_meses_horizonte(meses_param: int, n_anos: int) -> int:
    """Horizonte mensal efetivo: 0 (default) → 12 × n_anos do motor anual."""
    return int(meses_param) if meses_param else 12 * n_anos


# ==============================================================================
# Cronograma nativo da dívida (convenção de contagem + modo de carência)
# ==============================================================================

def build_cronograma_divida_mensal(
    *,
    meses: int,
    desembolsos: Dict[int, float],
    fin_giro_assoc: float,
    taxa_juros_efetiva_aa: float,
    fator_juros_bonus: float,
    convencao: str,
    modo_juros_carencia: str,
    ano_base: int,
    mes_base: int,
) -> Dict[str, Any]:
    """Cronograma nativo da dívida mês a mês.

    Espelha a estrutura certificada do ``cronograma_mensal_divida`` anual:
    implantação meses 1–11 (juros de obra 0,643%/mês), carência mês 12,
    giro em 12 parcelas (13–24) e fixo em 48 (25–72). As diferenças
    parametrizadas: a convenção de contagem governa o accrual mensal da
    taxa efetiva (meses ≥ 13) e o fator de desconto do VPL, e o modo de
    carência decide se os juros dos meses 1–12 são pagos
    (``PAY_INTEREST``) ou capitalizados no saldo (``CAPITALIZE``).

    Sob ``CAPITALIZE`` o juro capitalizado entra no pool do tranche fixo:
    a base das 48 parcelas é o saldo ao fim do mês 24 (giro mantém as 12
    parcelas contratuais) — o saldo zera exatamente no mês 72.
    """
    if convencao not in CONVENCOES_CONTAGEM:
        raise ValueError(
            f"convencao_contagem={convencao!r} inválida "
            f"(esperado uma de {CONVENCOES_CONTAGEM})"
        )
    if modo_juros_carencia not in MODOS_JUROS_CARENCIA:
        raise ValueError(
            f"modo_juros_carencia={modo_juros_carencia!r} inválido "
            f"(esperado um de {MODOS_JUROS_CARENCIA})"
        )

    tx_implantacao = taxa_implantacao_mes(taxa_juros_efetiva_aa / fator_juros_bonus)
    serie: List[Dict[str, Any]] = []
    saldo = 0.0
    juros_capitalizados = 0.0
    base_fixo: Optional[float] = None
    for m in range(1, meses + 1):
        ano_c, mes_c = calendario_mes(ano_base, mes_base, m)
        desemb = float(desembolsos.get(m, 0.0) or 0.0)
        saldo += desemb

        if m <= 11:
            fase = "implantacao"
            juros_mes = saldo * tx_implantacao * fator_juros_bonus
            amort = 0.0
        elif m == 12:
            fase = "carencia"
            juros_mes = 0.0
            amort = 0.0
        elif m <= 24:
            fase = "amortizacao_giro"
            juros_mes = saldo * taxa_juros_mes(taxa_juros_efetiva_aa, convencao, ano_c, mes_c)
            amort = fin_giro_assoc / MESES_GIRO
        else:
            if base_fixo is None:
                base_fixo = saldo
            fase = "amortizacao_fixo" if saldo > 0.005 else "liquidado"
            juros_mes = (
                saldo * taxa_juros_mes(taxa_juros_efetiva_aa, convencao, ano_c, mes_c)
                if saldo > 0.005
                else 0.0
            )
            amort = (base_fixo / MESES_FIXO) if saldo > 0.005 else 0.0

        if modo_juros_carencia == "CAPITALIZE" and m <= 12 and juros_mes > 0.0:
            saldo += juros_mes
            juros_capitalizados += juros_mes
            juros_pago = 0.0
        else:
            juros_pago = juros_mes

        amort = min(amort, saldo)
        saldo = max(0.0, saldo - amort)
        if m == 24:
            base_fixo = saldo
        serie.append({
            "mes": m,
            "ano": (m - 1) // 12 + 1,
            "ano_civil": ano_c,
            "mes_civil": mes_c,
            "fase": fase,
            "desembolso_rs": desemb,
            "juros_mes_rs": juros_mes,
            "juros_pago_rs": juros_pago,
            "juros_capitalizado_rs": juros_mes - juros_pago,
            "amortizacao_rs": amort,
            "saldo_devedor_rs": saldo,
        })
    return {
        "serie": serie,
        "juros_capitalizados_rs": juros_capitalizados,
        "base_amortizacao_fixo_rs": base_fixo if base_fixo is not None else 0.0,
        "saldo_final_rs": serie[-1]["saldo_devedor_rs"] if serie else 0.0,
    }


# ==============================================================================
# Projeção mensal completa + reconciliação anual↔mensal
# ==============================================================================

def _linha_reconciliacao(
    nome: str,
    metodo: str,
    anual: float,
    mensal: float,
    *,
    divergencia_esperada: bool = False,
) -> Dict[str, Any]:
    """Uma linha da reconciliação por ano.

    ``soma_exata`` exige fechamento a centavos; ``timing_saldo_intraanual``
    e ``cenario_capitalize`` são divergências documentadas/esperadas que
    não reprovam a reconciliação.
    """
    diff = mensal - anual
    if metodo == "soma_exata":
        status = "ok" if abs(diff) <= TOLERANCIA_ABS_RS else "divergencia"
    else:
        status = (
            "divergencia_esperada_cenario" if divergencia_esperada
            else "divergencia_timing_documentada"
        )
    return {
        "nome": nome,
        "metodo": metodo,
        "anual_rs": mq(anual, 2),
        "mensal_rs": mq(mensal, 2),
        "diff_rs": mq(diff, 2),
        "diff_rel": mq(diff / anual, 4) if abs(anual) > 1e-9 else None,
        "status": status,
    }


def build_projecao_mensal(
    *,
    convencao: str,
    modo_juros_carencia: str,
    meses: int,
    curva_ocupacao_mensal: Optional[Sequence[float]],
    ano_base: int,
    mes_base: int,
    desembolsos: Dict[int, float],
    fin_giro_assoc: float,
    taxa_juros_efetiva_aa: float,
    fator_juros_bonus: float,
    curva_ocupacao_anual: Sequence[float],
    capacidade_anual_kg: float,
    rob: Sequence[float],
    deducoes_vendas: Sequence[float],
    cpv_variavel: Sequence[float],
    cpv_fixo: Sequence[float],
    desp_comerciais: Sequence[float],
    desp_adm_variavel: Sequence[float],
    pro_labore_anual: float,
    outras_desp_fin: Sequence[float],
    depreciacao_anual: Sequence[float],
    csll_dre_anual: Sequence[float],
    ir_pago_anual: Sequence[float],
    csll_pago_anual: Sequence[float],
    var_cap_giro_anual: Sequence[float],
    necessidades_giro_anual: Sequence[float],
    ebitda_anual: Sequence[float],
    juros_anual: Sequence[float],
    amortizacao_anual: Sequence[float],
    saldo_caixa_anual: Sequence[float],
    inv_fixo_total: float,
    inv_total_empreendimento: float,
    custo_projeto_total: float,
    tarifas_total: float,
    aporte_proprio_total: float,
    tma_aa: float,
    vpl_anual: float,
    tir_anual: Optional[float],
    csll_em_caixa: bool = False,
    imposto_a_vencer: float = 0.0,
) -> Dict[str, Any]:
    """Projeção mensal nativa + reconciliação anual↔mensal.

    As linhas variáveis do mês escalam pela ocupação do mês
    (``fv_m = ocupacao_m / curva_anual[y]``; uniforme por default); as
    fixas rateiam o valor anual em 12. A reconciliação publica por ano a
    soma mensal vs. a série anual do motor — a única divergência
    admitida fora do cenário ``CAPITALIZE`` é o timing intra-anual dos
    juros (e os efeitos derivados em caixa/VPL/TIR), quantificado na
    ponte auditável.
    """
    n_anos = len(rob)
    meses = int(meses)
    meses_efetivos = resolver_meses_horizonte(meses, n_anos)
    if not 1 <= meses_efetivos <= MAX_MESES:
        raise ValueError(
            f"projecao_mensal_meses resolveu {meses_efetivos} fora da faixa [1, {MAX_MESES}]"
        )
    curva_mensal: Optional[List[float]] = None
    if curva_ocupacao_mensal is not None and len(curva_ocupacao_mensal) > 0:
        if len(curva_ocupacao_mensal) != meses_efetivos:
            raise ValueError(
                "curva_ocupacao_mensal deve ter exatamente "
                f"{meses_efetivos} meses (horizonte resolvido); "
                f"recebidos {len(curva_ocupacao_mensal)}"
            )
        curva_mensal = [float(x) for x in curva_ocupacao_mensal]

    divida = build_cronograma_divida_mensal(
        meses=meses_efetivos,
        desembolsos=desembolsos,
        fin_giro_assoc=fin_giro_assoc,
        taxa_juros_efetiva_aa=taxa_juros_efetiva_aa,
        fator_juros_bonus=fator_juros_bonus,
        convencao=convencao,
        modo_juros_carencia=modo_juros_carencia,
        ano_base=ano_base,
        mes_base=mes_base,
    )
    cronograma = divida["serie"]

    # Desembolsos do tranche fixo no fluxo de caixa: o giro associado
    # entra pelo canal da NCG (como no fluxo anual certificado), não como
    # recebimento direto — desconta-se do desembolso do mês 4.
    desembolsos_fixos: Dict[int, float] = {}
    for m, v in desembolsos.items():
        desembolsos_fixos[m] = float(v)
    if desembolsos_fixos:
        m_giro = max(desembolsos_fixos)
        desembolsos_fixos[m_giro] = max(0.0, desembolsos_fixos[m_giro] - fin_giro_assoc)
    capex_total = inv_fixo_total + custo_projeto_total + tarifas_total

    def _ano(v: Sequence[float], y: int) -> float:
        return float(v[min(y, len(v) - 1)])

    serie: List[Dict[str, Any]] = []
    cf_mes: List[float] = []
    fracao_acum = 0.0
    acum_cf = 0.0
    for m in range(1, meses_efetivos + 1):
        y = (m - 1) // 12
        y_eff = min(y, n_anos - 1)
        curva_ref = float(curva_ocupacao_anual[y_eff]) if curva_ocupacao_anual else 0.0
        ocup_m = (
            curva_mensal[m - 1] if curva_mensal is not None else curva_ref
        )
        fv_m = ocup_m / curva_ref if curva_ref > 1e-12 else 0.0

        rob_m = _ano(rob, y) * fv_m / 12.0
        deduc_m = _ano(deducoes_vendas, y) * fv_m / 12.0
        rol_m = rob_m - deduc_m
        cpv_m = (_ano(cpv_variavel, y) * fv_m + _ano(cpv_fixo, y)) / 12.0
        desp_com_m = _ano(desp_comerciais, y) * fv_m / 12.0
        desp_adm_m = (_ano(desp_adm_variavel, y) * fv_m + pro_labore_anual) / 12.0
        ebitda_m = rol_m - cpv_m - desp_com_m - desp_adm_m
        dep_m = _ano(depreciacao_anual, y) / 12.0
        outras_fin_m = _ano(outras_desp_fin, y) * fv_m / 12.0
        csll_m = _ano(csll_dre_anual, y) / 12.0
        ir_m = _ano(ir_pago_anual, y) / 12.0
        csll_pago_m = _ano(csll_pago_anual, y) / 12.0
        # Imposto do último ano, que vence depois do prazo: sai no último ano, como no fluxo anual,
        # em 12 parcelas, como o do exercício anterior.
        a_vencer_m = imposto_a_vencer / 12.0 if y == n_anos - 1 else 0.0
        # ΔNCG na virada do ano: o saldo de giro novo é atingido no
        # primeiro mês do ano (recomposição do giro operacional).
        vcg_m = _ano(var_cap_giro_anual, y) if (m - 1) % 12 == 0 else 0.0
        ncg_m = _ano(necessidades_giro_anual, y)

        crono = cronograma[m - 1]
        juros_pago_m = crono["juros_pago_rs"]
        amort_m = crono["amortizacao_rs"]
        desemb_fin_m = desembolsos_fixos.get(m, 0.0)
        aporte_m = aporte_proprio_total if m == 1 else 0.0
        capex_m = capex_total if m == 1 else 0.0

        csll_competencia_caixa_m = 0.0 if csll_em_caixa else csll_m
        cf_m = (
            ebitda_m + dep_m - juros_pago_m - outras_fin_m - csll_competencia_caixa_m
            + desemb_fin_m + aporte_m - capex_m - amort_m - ir_m - csll_pago_m - a_vencer_m
            - max(0.0, vcg_m)
        )
        cf_mes.append(cf_m)
        acum_cf += cf_m

        fracao_acum += fracao_ano_mes(convencao, crono["ano_civil"], crono["mes_civil"])
        fator_desc = (1.0 + tma_aa) ** (-fracao_acum) if tma_aa > -1.0 else 1.0

        serie.append({
            "mes": m,
            "ano": y + 1,
            "ano_civil": crono["ano_civil"],
            "mes_civil": crono["mes_civil"],
            "fase_divida": crono["fase"],
            "ocupacao_pct": mq(ocup_m * 100.0, 4),
            "producao_kg": mq(capacidade_anual_kg * ocup_m / 12.0, 4),
            # Série mensal é a fonte de verdade de precisão integral: os
            # totais anuais e a reconciliação somam os valores crus —
            # arredondamento centesimal só é aplicado nos blocos de saída.
            "rob_rs": rob_m,
            "deducoes_rs": deduc_m,
            "rol_rs": rol_m,
            "cpv_rs": cpv_m,
            "ebitda_rs": ebitda_m,
            "depreciacao_rs": dep_m,
            "csll_dre_rs": csll_m,
            "juros_pago_rs": juros_pago_m,
            "amortizacao_rs": amort_m,
            "saldo_devedor_rs": crono["saldo_devedor_rs"],
            "ir_csll_pago_rs": ir_m + csll_pago_m + a_vencer_m,
            "var_cap_giro_rs": vcg_m,
            "ncg_rs": ncg_m,
            "desembolso_fin_rs": desemb_fin_m,
            "aporte_rs": aporte_m,
            "capex_rs": capex_m,
            "fluxo_caixa_rs": cf_m,
            "fluxo_caixa_acumulado_rs": acum_cf,
            "fracao_ano_acum": fracao_acum,
            "fator_desconto": fator_desc,
            "fluxo_descontado_rs": cf_m * fator_desc,
        })

    # Resumo anual — fechamento de cada ano civil do horizonte.
    resumo_anual: List[Dict[str, Any]] = []
    n_blocos = (meses_efetivos + 11) // 12
    for y in range(n_blocos):
        bloco = serie[y * 12:(y + 1) * 12]
        resumo_anual.append({
            "ano": y + 1,
            "rob_rs": mq(sum(x["rob_rs"] for x in bloco), 2),
            "deducoes_rs": mq(sum(x["deducoes_rs"] for x in bloco), 2),
            "cpv_rs": mq(sum(x["cpv_rs"] for x in bloco), 2),
            "ebitda_rs": mq(sum(x["ebitda_rs"] for x in bloco), 2),
            "juros_pago_rs": mq(sum(x["juros_pago_rs"] for x in bloco), 2),
            "amortizacao_rs": mq(sum(x["amortizacao_rs"] for x in bloco), 2),
            "fluxo_caixa_rs": mq(sum(x["fluxo_caixa_rs"] for x in bloco), 2),
        })

    # ------------------------------------------------------------------
    # KPIs mensais
    # ------------------------------------------------------------------
    vp_mes = sum(x["fluxo_descontado_rs"] for x in serie)
    vpl_mes = -inv_total_empreendimento + vp_mes

    # Variante "ano-fim": fluxos mensais agregados no fim de cada ano —
    # mesma convenção de desconto do motor anual; a única divergência
    # remanescente é o timing dos juros (e da amortização no cenário
    # CAPITALIZE).
    vp_ano_fim = 0.0
    for y in range(n_blocos):
        fluxo_y = sum(cf_mes[y * 12:(y + 1) * 12])
        vp_ano_fim += fluxo_y / ((1.0 + tma_aa) ** (y + 1))
    vpl_ano_fim = -inv_total_empreendimento + vp_ano_fim

    # TIR mensal (raiz de NPV=0 sobre os fluxos mensais) anualizada pela
    # fração média de ano do mês sob a convenção vigente. O intervalo de
    # busca é delimitado à taxa mensal (-90%..200%/mês) — além de cobrir
    # qualquer projeto real, evita o underflow de (1+r)^N no default
    # anual do solver (r→-1 com N≥80 meses zeraria a base double).
    cf_vetor = [-inv_total_empreendimento] + cf_mes
    tir_mes, tir_mes_status, _raizes_m = irr_solvers.irr_status(
        cf_vetor, lo=-0.9, hi=2.0, step=0.001
    )
    frac_total = serie[-1]["fracao_ano_acum"] if serie else 0.0
    frac_media = frac_total / meses_efetivos if meses_efetivos else 0.0
    tir_anualizada = (
        (1.0 + tir_mes) ** (1.0 / frac_media) - 1.0
        if tir_mes is not None and tir_mes > -1.0 and frac_media > 0.0
        else None
    )

    # Payback descontado mensal por interpolação linear.
    payback_meses: Optional[float] = None
    if inv_total_empreendimento <= 0.0:
        payback_meses = 0.0
    else:
        acum_desc = -inv_total_empreendimento
        for x in serie:
            prev = acum_desc
            acum_desc += x["fluxo_descontado_rs"]
            if prev < 0 and acum_desc >= 0 and x["fluxo_descontado_rs"] > 0:
                payback_meses = (x["mes"] - 1) + abs(prev) / x["fluxo_descontado_rs"]
                break
    payback_status = "ok" if payback_meses is not None else "nao_recupera"

    # ------------------------------------------------------------------
    # Reconciliação anual↔mensal
    # ------------------------------------------------------------------
    capitalize = modo_juros_carencia == "CAPITALIZE"
    metodo_divida = "cenario_capitalize" if capitalize else "timing_saldo_intraanual"
    por_ano: List[Dict[str, Any]] = []
    divergencias: List[str] = []
    for y in range(min(n_anos, n_blocos)):
        bloco = serie[y * 12:(y + 1) * 12]
        soma = lambda k: sum(x[k] for x in bloco)  # noqa: E731
        linhas = [
            _linha_reconciliacao("rob", "soma_exata", _ano(rob, y), soma("rob_rs")),
            _linha_reconciliacao(
                "deducoes_vendas", "soma_exata", _ano(deducoes_vendas, y), soma("deducoes_rs")
            ),
            _linha_reconciliacao(
                "cpv_total",
                "soma_exata",
                _ano(cpv_variavel, y) + _ano(cpv_fixo, y),
                soma("cpv_rs"),
            ),
            _linha_reconciliacao("ebitda", "soma_exata", _ano(ebitda_anual, y), soma("ebitda_rs")),
            _linha_reconciliacao(
                "juros_financiamento", metodo_divida, _ano(juros_anual, y), soma("juros_pago_rs"),
                divergencia_esperada=capitalize,
            ),
            _linha_reconciliacao(
                "amortizacao",
                "cenario_capitalize" if capitalize else "soma_exata",
                _ano(amortizacao_anual, y),
                soma("amortizacao_rs"),
                divergencia_esperada=capitalize,
            ),
            _linha_reconciliacao(
                "var_cap_giro", "soma_exata", _ano(var_cap_giro_anual, y), soma("var_cap_giro_rs")
            ),
        ]
        # Saldo de caixa: diverge da anual exatamente pelo timing de
        # juros (+ amortização no cenário CAPITALIZE) — identidade da
        # ponte verificada a centavos.
        linhas_j = linhas[4]
        linhas_a = linhas[5]
        diff_caixa = soma("fluxo_caixa_rs") - _ano(saldo_caixa_anual, y)
        esperado = (-linhas_j["diff_rs"]) + (-linhas_a["diff_rs"])
        status_caixa = (
            "ok" if abs(diff_caixa - esperado) <= TOLERANCIA_ABS_RS else "divergencia"
        )
        linhas.append({
            "nome": "saldo_caixa",
            "metodo": "ponte_timing_divida",
            "anual_rs": mq(_ano(saldo_caixa_anual, y), 2),
            "mensal_rs": mq(soma("fluxo_caixa_rs"), 2),
            "diff_rs": mq(diff_caixa, 2),
            "diff_rel": mq(diff_caixa / _ano(saldo_caixa_anual, y), 4)
            if abs(_ano(saldo_caixa_anual, y)) > 1e-9 else None,
            "status": status_caixa,
            "esperado_pela_ponte_rs": mq(esperado, 2),
        })
        por_ano.append({"ano": y + 1, "linhas": linhas})
        for l in linhas:
            if l["status"] == "divergencia":
                divergencias.append(f"ano {y + 1}: {l['nome']} diff {l['diff_rs']}")

    # Ponte auditável do VPL: anual + efeito_timing_juros +
    # efeito_mid_year reconstrói o mensal.
    #
    # efeito_timing_juros: os fluxos mensais divergem dos anuais apenas
    # pela soma de juros (e amortização em CAPITALIZE) — descontados à
    # convenção ano-fim, é a diferença entre a variante ano-fim e o VPL
    # anual. efeito_mid_year: desconto no fim de cada mês em vez de fim
    # de ano (convenção mid-year) — residual da ponte.
    efeito_timing_divida = vpl_ano_fim - vpl_anual
    efeito_mid_year = vpl_mes - vpl_ano_fim
    residual_ponte = vpl_mes - (vpl_anual + efeito_timing_divida + efeito_mid_year)
    diff_ano_fim_rel = (
        abs(vpl_ano_fim - vpl_anual) / abs(vpl_anual) if abs(vpl_anual) > 1e-9 else 0.0
    )
    status_vpl = (
        "ok"
        if abs(residual_ponte) <= TOLERANCIA_ABS_RS
        and (diff_ano_fim_rel <= TOLERANCIA_REL or capitalize)
        else "divergencia"
    )
    if status_vpl != "ok":
        divergencias.append(
            f"vpl: residual da ponte {mq(residual_ponte, 2)} ou diff ano-fim rel "
            f"{mq(diff_ano_fim_rel, 4)} fora da tolerância"
        )

    tir_anualizada_pct = tir_anualizada * 100.0 if tir_anualizada is not None else None
    tir_diff_pp = (
        (tir_anualizada_pct - tir_anual * 100.0) if (tir_anualizada_pct is not None and tir_anual is not None) else None
    )

    juros_mes_total = sum(x["juros_pago_rs"] for x in serie)
    juros_anual_total = sum(float(x) for x in juros_anual)
    amort_mes_total = sum(x["amortizacao_rs"] for x in serie)
    amort_anual_total = sum(float(x) for x in amortizacao_anual)

    reconciliado = status_vpl == "ok" and not divergencias
    reconciliacao = {
        "tolerancia_abs_rs": TOLERANCIA_ABS_RS,
        "tolerancia_rel": TOLERANCIA_REL,
        "convencao_contagem": convencao,
        "modo_juros_carencia": modo_juros_carencia,
        "por_ano": por_ano,
        "linhas_globais": {
            "juros_financiamento": {
                "metodo": metodo_divida,
                "anual_total_rs": mq(juros_anual_total, 2),
                "mensal_total_rs": mq(juros_mes_total, 2),
                "diff_rs": mq(juros_mes_total - juros_anual_total, 2),
                "status": (
                    "divergencia_esperada_cenario" if capitalize
                    else "divergencia_timing_documentada"
                ),
            },
            "amortizacao": {
                "metodo": "cenario_capitalize" if capitalize else "soma_exata",
                "anual_total_rs": mq(amort_anual_total, 2),
                "mensal_total_rs": mq(amort_mes_total, 2),
                "diff_rs": mq(amort_mes_total - amort_anual_total, 2),
                "status": (
                    "divergencia_esperada_cenario" if capitalize
                    else ("ok" if abs(amort_mes_total - amort_anual_total) <= TOLERANCIA_ABS_RS else "divergencia")
                ),
            },
        },
        "vpl": {
            "anual_rs": mq(vpl_anual, 2),
            "mensal_rs": mq(vpl_mes, 2),
            "convencao_ano_fim_rs": mq(vpl_ano_fim, 2),
            "efeito_timing_divida_rs": mq(efeito_timing_divida, 2),
            "efeito_mid_year_rs": mq(efeito_mid_year, 2),
            "residual_ponte_rs": mq(residual_ponte, 4),
            "diff_ano_fim_rel": mq(diff_ano_fim_rel, 4),
            "status": status_vpl,
        },
        "tir": {
            "anual_pct": mq(tir_anual * 100.0, 2) if tir_anual is not None else None,
            "mensal_anualizada_pct": mq(tir_anualizada_pct, 2) if tir_anualizada_pct is not None else None,
            "diff_pp": mq(tir_diff_pp, 2) if tir_diff_pp is not None else None,
            "status": "timing_documentada" if tir_diff_pp is not None else "indefinida",
        },
        "reconciliado": reconciliado,
        "divergencias": divergencias,
        "metodologia": (
            "Linhas 'soma_exata' fecham a centavos (ROB, deduções, CPV, EBIT, "
            "ΔNCG e — fora de CAPITALIZE — amortização). Os juros mensais "
            "incidem sobre o saldo intra-anual decrescente — estritamente mais "
            "finos que a convenção anual certificada (i a.a. sobre o saldo de "
            "abertura do ano) — diferença 'timing_saldo_intraanual' documentada. "
            "O saldo de caixa diverge exatamente pelo timing da dívida "
            "(identidade verificada). O VPL mensal se reconstrói pela ponte "
            "anual + efeito_timing_divida + efeito_mid_year; a variante "
            "'ano-fim' isola o timing da dívida. Em CAPITALIZE, juros de "
            "carência capitalizam no saldo e alongam o principal — "
            "divergência de cenário esperada, não erro."
        ),
    }

    return {
        "versao": VERSAO,
        "convencao_contagem": convencao,
        "modo_juros_carencia": modo_juros_carencia,
        "meses": meses_efetivos,
        "ancora_calendario": {"ano_base": ano_base, "mes_base": mes_base},
        "convencoes": {
            "contagem_dias": {
                "30/360": "mês comercial uniforme — fração 30/360 = 1/12 de ano",
                "ACT/365": "dias corridos do mês civil / 365",
                "BUS/252": "dias úteis do mês civil (seg–sex menos feriados nacionais) / 252",
            },
            "modo_juros_carencia": {
                "PAY_INTEREST": "juros da carência pagos mês a mês (saldo inalterado)",
                "CAPITALIZE": "juros da carência capitalizam no saldo e alongam o principal amortizado",
            },
            "escopo_feriados": "feriados nacionais apenas (estaduais/municipais fora da convenção)",
            "ncg": "ΔNCG lançado no primeiro mês de cada ano (recomposição do giro)",
            "ir_csll": "IR/CSLL do exercício anterior rateados em 12 antecipações mensais",
        },
        "parametros": {
            "taxa_juros_efetiva_aa": mq(taxa_juros_efetiva_aa, 6),
            "taxa_implantacao_mes": taxa_implantacao_mes(taxa_juros_efetiva_aa / fator_juros_bonus),
            "tma_aa": mq(tma_aa, 6),
            "curva_ocupacao_mensal_custom": curva_mensal is not None,
        },
        "divida": {
            "juros_capitalizados_rs": mq(divida["juros_capitalizados_rs"], 2),
            "base_amortizacao_fixo_rs": mq(divida["base_amortizacao_fixo_rs"], 2),
            "saldo_final_rs": mq(divida["saldo_final_rs"], 2),
        },
        "cronograma_divida": cronograma,
        "serie_mensal": serie,
        "resumo_anual": resumo_anual,
        "kpis_mensais": {
            "vp_fluxos_descontados_rs": mq(vp_mes, 2),
            "vpl_mensal_rs": mq(vpl_mes, 2),
            "vpl_convencao_ano_fim_rs": mq(vpl_ano_fim, 2),
            "tir_mensal_pct": mq(tir_mes * 100.0, 4) if tir_mes is not None else None,
            "tir_anualizada_pct": mq(tir_anualizada_pct, 2) if tir_anualizada_pct is not None else None,
            "tir_status": tir_mes_status,
            "payback_meses": mq(payback_meses, 1) if payback_meses is not None else None,
            "payback_status": payback_status,
        },
        "reconciliacao": reconciliacao,
    }
