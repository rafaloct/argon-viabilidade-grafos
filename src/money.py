"""
Helpers canônicos de arredondamento monetário (FILA-PARITY-01).

Contrato de paridade decimal Python <-> Java (backend-java/):
- Java:  ``BigDecimal`` com ``MathContext.DECIMAL128`` nas operações e
  ``setScale(2, RoundingMode.HALF_EVEN)`` nas fronteiras contábeis.
- Python: ``Decimal`` com ``Context(prec=28, ROUND_HALF_EVEN)`` — quantize
  somente nas fronteiras contábeis (saídas do motor, nós do DAG publicados).

Regra inegociável: **nunca** ``Decimal(float)`` — a representação binária de
float injeta dígitos espúrios (ex.: ``Decimal(2.675)`` →
``2.67499999999999982...``). A conversão canônica é por string
(``Decimal(str(x))``), semanticamente idêntica a ``BigDecimal.valueOf(double)``
do lado Java, que usa a mesma repr mais curta (canônica) do double.

O builtin ``round(x, n)`` do Python já é half-even, porém opera sobre a
**representação binária** do float: ``round(2.675, 2) == 2.67`` porque o double
mais próximo de 2.675 é 2.67499999999999982... ``q(2.675, 2)`` normaliza pela
repr decimal e retorna ``2.68`` — exatamente o que ``2.675.setScale(2,
HALF_EVEN)`` produz em Java.
"""

from __future__ import annotations

import math
from decimal import Context, Decimal, ROUND_HALF_EVEN
from typing import Union

DecimalLike = Union[int, float, str, Decimal]

# Espelho de MathContext.DECIMAL128 + RoundingMode.HALF_EVEN (prec=34 no Java;
# 28 é o piso especificado na agenda FILA-PARITY-01 e suficiente para moeda).
MONEY_CTX = Context(prec=28, rounding=ROUND_HALF_EVEN)

CENT = Decimal("0.01")


def to_decimal(value: DecimalLike) -> Decimal:
    """Conversão canônica para ``Decimal`` — proibido ``Decimal(float)``.

    ``float``/``int``/``str`` passam por ``str()`` (repr decimal mais curta do
    double — mesma semântica de ``BigDecimal.valueOf``); ``Decimal`` retorna
    como está. ``bool`` é tratado como ``int``.
    """
    if isinstance(value, Decimal):
        return value
    if isinstance(value, bool):
        return Decimal(int(value))
    return Decimal(str(value))


# Acima desta magnitude, um double não representa centavos exatos
# (2**53/100 ≈ 9e13); a comparação centavo-a-centavo perde sentido físico.
F64_CENTAVO_LIMIT = Decimal("9e12")

# Janela do "snap de empate": soma/subtração em float acumula ~1e-15 relativo de
# ruído binário; um valor a <max(|d|·1e-15, 1e-10) de um empate .xx5 é o empate
# decimal intencional, não um valor sub-tie legítimo.
_TIE_EPS_ABS = Decimal("1e-10")
_TIE_EPS_REL = Decimal("1e-15")

# Teto de elegibilidade do snap: acima de ~1e9, o ULP do double (~2e-7) se
# confunde com distâncias sub-tie legítimas — distinguir "ruído de acumulação"
# de "valor realmente abaixo do empate" deixa de ser confiável, e um flip
# errado seria pior que a divergência honesta.
_TIE_SNAP_LIMIT = Decimal("1e9")


def q(value: DecimalLike, ndigits: int = 2) -> float:
    """Quantiza em ``ndigits`` com ROUND_HALF_EVEN e devolve ``float``.

    Drop-in para ``round(x, n)`` nas fronteiras contábeis do motor. NaN/±inf
    propagam sem exceção (comportamento idêntico ao builtin ``round``).
    ``BigDecimal.setScale`` nunca falha por precisão: quando o valor excede os
    28 dígitos do contexto canônico, a precisão é dimensionada pelo expoente
    ajustado (parte inteira + ``ndigits`` casas).
    """
    if isinstance(value, (int, float)) and not math.isfinite(value):
        return float(value)
    d = quantize_dec(to_decimal(value), ndigits)
    return float(d)


def quantize_dec(d: Decimal, ndigits: int = 2) -> Decimal:
    """``d.quantize(1e-ndigits, HALF_EVEN)`` com precisão dimensionada.

    Idêntico a ``BigDecimal.setScale(ndigits, HALF_EVEN)``: nunca falha por
    falta de dígitos — quando o valor excede a precisão 28 do contrato, o
    contexto é alargado para ``parte inteira + ndigits`` casas. Antes de
    quantizar aplica o *snap de empate* (:func:`snap_to_tie`), que recupera o
    empate decimal intencional quando a repr vem de um float corrompido por
    ruído de acumulação binária — a mesma resposta que o Java produz ao operar
    as cadeias em ``BigDecimal`` exato.
    """
    if not d.is_finite():
        return d
    d = snap_to_tie(d, ndigits)
    need = (d.adjusted() + 1 + ndigits + 2) if d != 0 else (abs(ndigits) + 4)
    ctx = MONEY_CTX if need <= MONEY_CTX.prec else Context(prec=need, rounding=ROUND_HALF_EVEN)
    return d.quantize(_exp(ndigits), context=ctx)


def snap_to_tie(d: Decimal, ndigits: int = 2) -> Decimal:
    """Rebate ruído de float quando a repr está colada a um empate de arredondamento.

    Exemplo real (FILA-PARITY-01, preset ``mel_abelhas``): a soma exata de giro é
    28602.775, mas a cadeia float produz ``28602.774999999994`` (erro ~6e-12) —
    que quantizaria para ``28602.77`` enquanto o ``BigDecimal`` exato do Java dá
    ``28602.78`` (empate → par). A janela ``max(|d|·1e-15, 1e-10)`` cobre o erro
    típico de acumulação sem engolir valores sub-tie legítimos; acima de
    ``_TIE_SNAP_LIMIT`` (~1e9) o ULP do double se confunde com distâncias
    sub-tie reais e o snap é desligado para não produzir flips errados.
    """
    if not d.is_finite() or abs(d) > _TIE_SNAP_LIMIT:
        return d
    tie_unit = Decimal(5).scaleb(-(int(ndigits) + 1))  # 0.005 para ndigits=2
    if tie_unit == 0:
        return d
    nearest = (d / tie_unit).to_integral_value(rounding=ROUND_HALF_EVEN) * tie_unit
    gap = abs(d - nearest)
    if gap == 0:
        return nearest
    tol = max(abs(d) * _TIE_EPS_REL, _TIE_EPS_ABS)
    return nearest if gap <= tol else d


def q_dec(value: DecimalLike, ndigits: int = 2) -> Decimal:
    """Igual a :func:`q`, mas retorna ``Decimal`` (composição intermediária)."""
    return to_decimal(q(value, ndigits))


def _exp(ndigits: int) -> Decimal:
    return Decimal(1).scaleb(-int(ndigits))
