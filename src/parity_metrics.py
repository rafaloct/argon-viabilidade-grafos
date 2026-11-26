"""
Contrato de métricas monetárias para o corpus diferencial (FILA-PARITY-01).

``PARITY_MONETARY_PATHS`` é a lista canônica de caminhos monetários (sempre em
escala de centavos) comparados centavo a centavo entre o motor Python
(:class:`src.engine.FinancialViabilityDAG`) e o core Java
(``FcoCalculationEngineService``). O gerador ``scripts/generate_parity_corpus.py``
emite ``tests/parity/parity_corpus.jsonl`` e ``tests/parity/parity_metrics.json``
a partir desta lista; os lados Python (pytest) e Java (jqwik/JUnit) devem
reproduzir exatamente os mesmos valores formatados com 2 casas.

Gramática de path: ``secao.campo`` para escalares; ``secao.campo[i]`` e
``secao[i].campo`` para listas (índice negativo = a partir do fim).
"""

from __future__ import annotations

import re
from typing import Any, Dict

from src.money import F64_CENTAVO_LIMIT, quantize_dec, to_decimal

# Sentinel emitido quando a magnitude excede a faixa em que um double representa
# centavos exatos (~9e13 em centavos, teto adotado 9e12): a referência float do
# Python já é ruído binário, e a checagem centavo-a-centavo não é significativa.
# O lado Java classifica esses paths como ``beyond_f64_range`` na taxonomia de
# diffs do corpus — fora do gate 0.00, mas registrados e contados.
BEYOND_F64 = "BEYOND_F64"

PARITY_MONETARY_PATHS = (
    "resumo_investimento.inv_fixo_total_rs",
    "resumo_investimento.inv_total_empreendimento_rs",
    "resumo_investimento.financiamento_fomento_rs",
    "resumo_investimento.carta_consulta_total_rs",
    "usos_e_fontes.usos_total_rs",
    "usos_e_fontes.fontes_total_rs",
    "usos_e_fontes.recursos_proprios_rs",
    "usos_e_fontes.financiamento_fomento_rs",
    "usos_e_fontes.recursos_terceiros_giro_rs",
    "usos_fontes_split_realizado.usos_realizado_rs",
    "usos_fontes_split_realizado.usos_a_realizar_rs",
    "usos_fontes_split_realizado.fontes_realizado_rs",
    "usos_fontes_split_realizado.fontes_a_realizar_rs",
    "indicadores_viabilidade.vp_fluxos_descontados_rs",
    "indicadores_viabilidade.vpl_liquido_12aa_rs",
    "dre_detalhada.lucro_liquido_rs[0]",
    "dre_detalhada.lucro_liquido_rs[-1]",
    "dre_detalhada.ebitda_lajida_rs[-1]",
    "fluxo_caixa_detalhado.recebimentos_totais_fc_rs[0]",
    "fluxo_caixa_detalhado.pagamentos_totais_fc_rs[-1]",
    "fluxo_caixa_detalhado.saldo_caixa_acumulado_rs[-1]",
    "capital_giro_detalhado.capital_giro_proprio_rs[-1]",
    "cronograma_divida[0].saldo_devedor_inicial_rs",
    "cronograma_divida[-1].saldo_devedor_final_rs",
    "embalagem_detalhada.custo_total_rs[-1]",
    "projecao_anual.rob_rs[0]",
    "projecao_anual.lucro_liquido_rs[-1]",
    "projecao_anual.necessidade_giro_rs[-1]",
    "solvencia_bancaria.invariante_usos_fontes_residuo_rs",
)

_TOKEN = re.compile(r"([^\.\[\]]+)|\[(-?\d+)\]")


def extract_path(payload: Dict[str, Any], path: str) -> Any:
    """Navega ``a.b``, ``a.b[i]``, ``a[i].b`` (índice negativo suportado)."""
    cur: Any = payload
    for part in path.split("."):
        pos = 0
        for m in _TOKEN.finditer(part):
            key, idx = m.group(1), m.group(2)
            if key is not None:
                cur = cur[key]
            else:
                cur = cur[int(idx)]
            pos = m.end()
        if pos != len(part):
            raise KeyError(f"segmento inválido {part!r} em path {path!r}")
    return cur


def format_money(value: Any) -> str:
    """Formatação canônica 2dp HALF_EVEN; ``-0.00`` normaliza para ``0.00``.

    Valores cuja magnitude excede :data:`F64_CENTAVO_LIMIT` retornam o sentinel
    :data:`BEYOND_F64` (centavos não representáveis em double).
    """
    d = to_decimal(value)
    if d.is_finite() and abs(d) > F64_CENTAVO_LIMIT:
        return BEYOND_F64
    d = quantize_dec(d, 2)
    if d == 0:
        return "0.00"
    return format(d, "f")


def extract_monetary_metrics(payload: Dict[str, Any]) -> Dict[str, str]:
    """Extrai ``{path: valor_2dp}`` de um resultado ``evaluate()`` completo."""
    return {p: format_money(extract_path(payload, p)) for p in PARITY_MONETARY_PATHS}
