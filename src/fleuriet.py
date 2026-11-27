"""Dinâmica financeira de Fleuriet — série mensal NCG / CDG / Saldo de Tesouraria.

Camada **derivada** do motor (FILA-FLEUR-01 — spec
``docs/AGENDA-PESQUISA-2026-11-26.md``): consome as séries anuais já
calculadas pelo DAG e o ``cronograma_mensal_divida`` (72 meses reais) para
projetar, mês a mês, o tripé da dinâmica financeira de Michel Fleuriet
(*A Dinâmica Financeira das Empresas Brasileiras*):

- ``ACC`` — Ativo Circulante Cíclico (operacional): caixa mínimo +
  financiamento de vendas + estoques (MP, MS, PA) + crédito de IVA a
  apropriar. É o nó anual ``necessidades_giro`` do motor;
- ``PCC`` — Passivo Circulante Cíclico (operacional, não oneroso):
  crédito de fornecedores + impostos a recolher. O desconto de
  duplicatas e o giro associado FNO/FCO ficam **fora** — são fontes
  onerosas de curto prazo (PCF), não crédito espontâneo;
- ``NCG = ACC − PCC`` — Necessidade de Capital de Giro;
- ``CDG`` — Capital de Giro (fontes permanentes − usos permanentes).
  Em ``t=0``: financiamento + aporte próprio − (investimento fixo +
  custo do projeto + tarifas) — pela invariante Usos ≡ Fontes equivale
  a ``NCG₁ − desconto de duplicatas₁``. Evolui mensalmente pelo
  resultado retido (lucro líquido + depreciação, rateado em 12 quotas)
  menos a amortização do principal do cronograma mensal da dívida
  (convenção: amortizar reduz o passivo não circulante remunerado);
- ``ST = CDG − NCG`` — Saldo de Tesouraria.

**Efeito tesoura:** mês ``m ≥ 2`` com ``ST < 0`` e ``ΔNCG > ΔCDG`` — a
necessidade cresce mais rápido que a cobertura permanente e o projeto
passa a depender de fontes onerosas de curto prazo. O mês 1 registra a
formação do giro (Uso em ``t=0`` coberto pela invariante Usos ≡ Fontes)
e não participa da detecção — emite-se apenas o sinal informativo de
``ST`` inicial.

``ΔNCG`` alimenta o CFADS: a variação anual da NCG reconcilia com o nó
``var_cap_giro`` que o fluxo de caixa deduz de ``cfads`` (a diferença é a
variação das fontes onerosas de giro — desconto de duplicatas e recurso
de giro FCO — que não é necessidade operacional).

Granularidade honesta: dentro de cada ano os saldos médios ACC/PCC são
constantes (o motor é anual — a série mensal é uma *desagregação*
documentada, não um motor mensal; a migração para motor nativo em meses
é o FILA-MENSAL-01). A variação de NCG ocorre nas transições de ano e a
CDG varre todos os meses via cronograma real da dívida.
"""

from __future__ import annotations

from typing import Any, Dict, List

from src.money import q as mq

MESES_POR_ANO = 12
FLEURIET_VERSAO = "fleuriet_ncg_st_mensal_v1"
EFEITO_TESOURA_CODIGO = "EFEITO_TESOURA"


def _serie_mensal(
    *,
    acc_anual: List[float],
    pcc_anual: List[float],
    cdg_inicial: float,
    resultado_retido_anual: List[float],
    amortizacao_mensal: List[float],
) -> List[Dict[str, Any]]:
    """Constrói a série mensal NCG/CDG/ST (m = 1..12×n_anos).

    ``amortizacao_mensal`` é completada com zeros quando o cronograma da
    dívida é mais curto que o horizonte mensal (dívida liquidada).
    """
    n_anos = len(acc_anual)
    n_meses = MESES_POR_ANO * n_anos
    serie: List[Dict[str, Any]] = []
    cdg = cdg_inicial
    ncg_prev: float = 0.0
    cdg_prev = cdg_inicial
    for mes in range(1, n_meses + 1):
        y = (mes - 1) // MESES_POR_ANO
        acc = acc_anual[y]
        pcc = pcc_anual[y]
        ncg = acc - pcc
        amort = amortizacao_mensal[mes - 1] if mes - 1 < len(amortizacao_mensal) else 0.0
        cdg_prev = cdg
        cdg = cdg + resultado_retido_anual[y] / MESES_POR_ANO - amort
        st = cdg - ncg
        delta_ncg = ncg - ncg_prev if mes > 1 else ncg
        delta_cdg = cdg - cdg_prev
        efeito = mes > 1 and st < 0.0 and delta_ncg > delta_cdg
        serie.append({
            "mes": mes,
            "ano": y + 1,
            "acc_rs": mq(acc, 2),
            "pcc_rs": mq(pcc, 2),
            "ncg_rs": mq(ncg, 2),
            "cdg_rs": mq(cdg, 2),
            "saldo_tesouraria_rs": mq(st, 2),
            "delta_ncg_rs": mq(delta_ncg, 2),
            "delta_cdg_rs": mq(delta_cdg, 2),
            "efeito_tesoura": efeito,
        })
        ncg_prev = ncg
    return serie


def _resumo_anual(
    serie: List[Dict[str, Any]],
    cdg_inicial: float,
) -> List[Dict[str, Any]]:
    """Fecha cada ano: NCG/CDG/ST no mês 12y, deltas interanuais e pior ST."""
    resumo: List[Dict[str, Any]] = []
    ncg_prev = 0.0
    cdg_prev_fim = cdg_inicial
    for y in range(len(serie) // MESES_POR_ANO):
        bloco = serie[y * MESES_POR_ANO:(y + 1) * MESES_POR_ANO]
        fim = bloco[-1]
        meses_neg = [x["mes"] for x in bloco if x["saldo_tesouraria_rs"] < 0.0]
        resumo.append({
            "ano": y + 1,
            "ncg_fim_ano_rs": fim["ncg_rs"],
            "cdg_fim_ano_rs": fim["cdg_rs"],
            "saldo_tesouraria_fim_ano_rs": fim["saldo_tesouraria_rs"],
            "saldo_tesouraria_min_ano_rs": mq(
                min(x["saldo_tesouraria_rs"] for x in bloco), 2
            ),
            "delta_ncg_rs": mq(fim["ncg_rs"] - ncg_prev, 2),
            "delta_cdg_rs": mq(fim["cdg_rs"] - cdg_prev_fim, 2),
            "meses_st_negativo": meses_neg,
            "efeito_tesoura_no_ano": any(x["efeito_tesoura"] for x in bloco),
        })
        ncg_prev = fim["ncg_rs"]
        cdg_prev_fim = fim["cdg_rs"]
    return resumo


def build_fleuriet_mensal(
    *,
    acc_anual: List[float],
    pcc_anual: List[float],
    cdg_inicial: float,
    resultado_retido_anual: List[float],
    amortizacao_mensal: List[float],
    var_cap_giro_anual: List[float],
) -> Dict[str, Any]:
    """Bloco completo Fleuriet mensal para o resultado do motor.

    Retorna dicionário JSON-serializável com a série de 12×n_anos meses,
    o resumo anual, os meses de saldo de tesouraria negativo, o bloco de
    efeito tesoura (detectado/meses/alerta pt-BR) e a reconciliação
    ``ΔNCG → CFADS``.
    """
    serie = _serie_mensal(
        acc_anual=acc_anual,
        pcc_anual=pcc_anual,
        cdg_inicial=cdg_inicial,
        resultado_retido_anual=resultado_retido_anual,
        amortizacao_mensal=amortizacao_mensal,
    )
    resumo = _resumo_anual(serie, cdg_inicial)

    meses_tesoura = [x["mes"] for x in serie if x["efeito_tesoura"]]
    meses_st_neg = [x["mes"] for x in serie if x["saldo_tesouraria_rs"] < 0.0]
    alertas: List[str] = []
    if meses_tesoura:
        span = ", ".join(f"m{m}" for m in meses_tesoura)
        alertas.append(
            "Efeito tesoura (Fleuriet): saldo de tesouraria negativo com a "
            "necessidade de capital de giro crescendo acima da cobertura "
            f"permanente (ST < 0 e ΔNCG > ΔCDG) nos meses {span}. O projeto "
            "passa a financiar giro operacional com fontes onerosas de curto "
            "prazo — revisar prazos de recebimento, estoques e fontes "
            "espontâneas antes do protocolo."
        )
    delta_ncg_anual = [x["delta_ncg_rs"] for x in resumo]

    return {
        "versao": FLEURIET_VERSAO,
        "convencao": (
            "ACC = necessidades de giro cíclicas (caixa mínimo, financiamento "
            "de vendas, estoques MP/MS/PA, IVA a apropriar); PCC = fontes "
            "operacionais não onerosas (fornecedores, impostos a recolher); "
            "NCG = ACC − PCC; CDG₀ = fontes permanentes − usos permanentes "
            "(≡ NCG₁ − desconto de duplicatas₁ pela invariante Usos == Fontes) "
            "e evolui por (lucro líquido + depreciação)/12 − amortização "
            "mensal do principal; ST = CDG − NCG. Saldos ACC/PCC são médias "
            "anuais mantidas nos 12 meses do ano (desagregação honesta do "
            "motor anual — não um motor mensal)."
        ),
        "meses": len(serie),
        "cdg_inicial_rs": mq(cdg_inicial, 2),
        "serie_mensal": serie,
        "resumo_anual": resumo,
        "meses_saldo_tesouraria_negativo": meses_st_neg,
        "saldo_tesouraria_minimo_rs": mq(
            min(x["saldo_tesouraria_rs"] for x in serie), 2
        ),
        "saldo_tesouraria_final_rs": serie[-1]["saldo_tesouraria_rs"],
        "efeito_tesoura": {
            "codigo": EFEITO_TESOURA_CODIGO,
            "detectado": bool(meses_tesoura),
            "meses": meses_tesoura,
        },
        "delta_ncg_anual_rs": delta_ncg_anual,
        "reconciliacao_cfads": {
            "var_cap_giro_anual_rs": [mq(x, 2) for x in var_cap_giro_anual],
            "observacao": (
                "ΔNCG alimenta o CFADS: var_cap_giro (ΔNCG líquida das "
                "variações das fontes onerosas — desconto de duplicatas e "
                "recurso de giro FCO) é a série que o fluxo de caixa deduz "
                "de cfads (max(0, var_cap_giro))."
            ),
        },
        "alertas": alertas,
    }
