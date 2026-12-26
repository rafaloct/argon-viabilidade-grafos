"""Solvers canônicos de TIR/TIRM — FILA-TIR-01.

Substitui o Newton-Raphson pelo método de Brent (``brentq``) para TODAS as
raízes reais de ``VPL(r) = 0`` no domínio econômico ``r > -1``:

- Implementação de referência: :func:`scipy.optimize.brentq` (Brent, 1973 —
  bisseção + secante + interpolação quadrática inversa, convergência
  garantida em intervalo com inversão de sinal). Quando SciPy não está
  instalado, :func:`_brentq_pure` (porte fiel do ``zbrent`` de Numerical
  Recipes — o mesmo algoritmo que o C do SciPy implementa) assume com
  resultado equivalente dentro de ``xtol``.
- Regra dos sinais de Descartes sobre o polinômio em ``x = 1/(1+r)``:
  0 trocas ⇒ nenhuma raiz; 1 troca ⇒ raiz única (``brentq`` direto no
  intervalo ``[lo, hi]``); ≥ 2 trocas ⇒ fluxo não convencional com
  multiplicidade possível (Hazen, 2003) — a varredura enumera cada raiz.
- ``status`` ∈ ``{"ok", "indefinida", "multiplas_raizes"}``: em
  ``multiplas_raizes`` a TIR é suprimida e a decisão bancária canônica é a
  TIRM (MIRR) — :func:`mirr` — publicada com ``MULTIPLE_IRR_WARNING``.

Contrato compartilhado: ``src/engine.py`` (motor DAG), o sidecar
``python-analytics-worker`` (cópia vendida — manter em sincronia) e o Java
Core ({@code FcoCalculationEngineService}) refletem a mesma decisão.
"""

from __future__ import annotations

import math
from typing import Callable, List, Optional, Tuple

# Código de alerta emitido em ``indicadores_viabilidade.irr_warnings`` (e na
# mensagem pt-BR de ``alertas_viabilidade``) quando o fluxo admite mais de
# uma taxa interna de retorno — a decisão migra para a TIRM (MIRR).
MULTIPLE_IRR_WARNING = "MULTIPLE_IRR_WARNING"

# Tolerância canônica de convergência (espaço de taxa). 1e-10 é ~1000× mais
# apertada que o passo de convergência do Newton-Raphson histórico (1e-7) e
# mantém o resíduo |VPL| na raiz reportada < 1e-4 para fluxos de até ~R$ 10⁸
# — invariante verificada por tests/test_engine.py::test_irr_rate_zeroes_npv.
DEFAULT_XTOL = 1e-10

try:  # SciPy é dependência declarada (requirements.txt) — implementação canônica.
    from scipy.optimize import brentq as _scipy_brentq
except Exception:  # pragma: no cover - ambiente mínimo sem SciPy
    _scipy_brentq = None

try:  # NumPy acompanha o SciPy; sem ele a varredura segue em Python puro.
    import numpy as _np
except Exception:  # pragma: no cover - ambiente mínimo sem NumPy
    _np = None


def _brentq_pure(
    f: Callable[[float], float],
    a: float,
    b: float,
    xtol: float = DEFAULT_XTOL,
    max_iter: int = 200,
) -> float:
    """Método de Brent puro — porte do ``zbrent`` (Numerical Recipes), o mesmo
    algoritmo implementado pelo ``scipy.optimize.brentq``. Requer ``f(a)·f(b) < 0``
    (intervalo com inversão de sinal); converge com bisseção garantida,
    acelerada por secante e interpolação quadrática inversa.
    """
    fa, fb = f(a), f(b)
    if fa == 0.0:
        return a
    if fb == 0.0:
        return b
    if fa * fb > 0.0:
        raise ValueError("brentq exige f(a)·f(b) < 0 (intervalo sem inversão de sinal)")
    c, fc = a, fa
    d = e = b - a
    for _ in range(max_iter):
        if fb * fc > 0.0:
            c, fc = a, fa
            d = e = b - a
        if abs(fc) < abs(fb):
            a, b, c = b, c, b
            fa, fb, fc = fb, fc, fb
        tol1 = 2.0 * math.ulp(1.0) * abs(b) + 0.5 * xtol
        xm = 0.5 * (c - b)
        if abs(xm) <= tol1 or fb == 0.0:
            return b
        if abs(e) >= tol1 and abs(fa) > abs(fb):
            s = fb / fa
            if a == c:
                p = 2.0 * xm * s
                q = 1.0 - s
            else:
                q = fa / fc
                r = fb / fc
                p = s * (2.0 * xm * q * (q - r) - (b - a) * (r - 1.0))
                q = (q - 1.0) * (r - 1.0) * (s - 1.0)
            if p > 0.0:
                q = -q
            p = abs(p)
            if 2.0 * p < min(3.0 * xm * q - abs(tol1 * q), abs(e * q)):
                e, d = d, p / q
            else:
                d = xm
                e = d
        else:
            d = xm
            e = d
        a, fa = b, fb
        b += d if abs(d) > tol1 else (tol1 if xm > 0 else -tol1)
        fb = f(b)
    return b


def brentq(
    f: Callable[[float], float],
    a: float,
    b: float,
    xtol: float = DEFAULT_XTOL,
) -> float:
    """``scipy.optimize.brentq`` quando SciPy está disponível; caso contrário
    :func:`_brentq_pure` (mesmo algoritmo — raízes equivalentes a ``xtol``)."""
    if _scipy_brentq is not None:
        return float(_scipy_brentq(f, a, b, xtol=xtol))
    return _brentq_pure(f, a, b, xtol=xtol)


def count_sign_changes(cfs: List[float]) -> int:
    """Trocas de sinal entre fluxos consecutivos (zeros contam como troca,
    preservando a semântica histórica do motor)."""
    return sum(1 for a, b in zip(cfs, cfs[1:]) if (a < 0) != (b < 0))


def _scan_roots(
    npv: Callable[[float], float],
    lo: float,
    hi: float,
    step: float,
    xtol: float,
) -> List[float]:
    """Varredura fina de sinal em ``[lo, hi]`` refinando cada faixa com brentq
    — necessária apenas para fluxos não convencionais (≥ 2 trocas de sinal),
    que podem admitir múltiplas raízes reais (Hazen, 2003)."""
    found: List[float] = []
    prev_r, prev_v = lo, npv(lo)
    r = lo
    while r < hi:
        r = prev_r + step
        v = npv(r)
        if math.isfinite(v) and math.isfinite(prev_v) and v * prev_v < 0:
            found.append(brentq(npv, prev_r, r, xtol=xtol))
        prev_r, prev_v = r, v
    return found


def _scan_roots_vetorizado(
    cfs: List[float],
    npv: Callable[[float], float],
    lo: float,
    hi: float,
    step: float,
    xtol: float,
) -> List[float]:
    """Mesma grade e mesmas raízes de :func:`_scan_roots`, sem avaliar em
    Python os milhares de passos em que o sinal claramente não muda.

    O NumPy só descarta passos: onde o sinal troca, o valor não é finito ou
    está perto demais de zero para confiar no arredondamento, quem decide é a
    ``npv`` escalar original — por isso o resultado é idêntico ao da varredura
    completa (tests/test_irr_solvers.py compara as duas).
    """
    n = int(math.ceil((hi - lo) / step)) + 2
    # Soma acumulada na mesma ordem do laço (r = anterior + passo).
    grade = _np.add.accumulate(_np.concatenate(([lo], _np.full(n, step))))
    ultimo = int(_np.argmax(grade >= hi))  # o laço avalia até o 1º r ≥ hi
    grade = grade[: ultimo + 1]
    with _np.errstate(all="ignore"):
        x = 1.0 / (1.0 + grade)
        valor = _np.zeros_like(x)
        escala = _np.zeros_like(x)
        for c in reversed(cfs):
            valor = valor * x + c
            escala = escala * x + abs(c)
        incerto = ~_np.isfinite(valor) | ~_np.isfinite(escala) | (
            _np.abs(valor) <= 1e-9 * escala
        )
        troca = (valor[1:] < 0) != (valor[:-1] < 0)
    found: List[float] = []
    for i in _np.nonzero(troca | incerto[1:] | incerto[:-1])[0]:
        a, b = float(grade[i]), float(grade[i + 1])
        va, vb = npv(a), npv(b)
        if math.isfinite(va) and math.isfinite(vb) and va * vb < 0:
            found.append(brentq(npv, a, b, xtol=xtol))
    return found


def irr_roots(
    cf: List[float],
    lo: float = -0.9999,
    hi: float = 50.0,
    step: float = 0.001,
    xtol: float = DEFAULT_XTOL,
) -> List[float]:
    """Todas as raízes reais de ``VPL(r) = 0`` no domínio econômico ``r > -1``.

    1 troca de sinal ⇒ Descartes garante raiz única: ``brentq`` direto no
    intervalo ``[lo, hi]`` (O(1) avaliações, sem varredura). ≥ 2 trocas ⇒
    varredura fina enumera todas as raízes para detecção de multiplicidade.
    """
    cfs = [float(c) for c in cf]
    if not any(c > 0 for c in cfs) or not any(c < 0 for c in cfs):
        return []

    def npv(r: float) -> float:
        return sum(c / ((1.0 + r) ** i) for i, c in enumerate(cfs))

    trocas = count_sign_changes(cfs)

    if trocas == 1:
        v_lo, v_hi = npv(lo), npv(hi)
        if v_lo == 0.0:
            return [lo]
        if v_hi == 0.0:
            return [hi]
        if math.isfinite(v_lo) and math.isfinite(v_hi):
            if v_lo * v_hi < 0:
                return [brentq(npv, lo, hi, xtol=xtol)]
            return []  # raiz única fora do domínio econômico reportado
    # Avaliação não-finita ou ≥ 2 trocas de sinal: varredura completa.
    if _np is not None and lo < hi and step > 0:
        return _scan_roots_vetorizado(cfs, npv, lo, hi, step, xtol)
    return _scan_roots(npv, lo, hi, step, xtol)


def irr_status(
    cf: List[float],
    xtol: float = DEFAULT_XTOL,
    lo: float = -0.9999,
    hi: float = 50.0,
    step: float = 0.001,
) -> Tuple[Optional[float], str, List[float]]:
    """TIR + rótulo de diagnóstico.

    Retorna ``(tir, status, raizes)`` com ``status`` em
    ``{"ok", "indefinida", "multiplas_raizes"}``: ``tir`` é ``None`` quando a
    taxa não existe (fluxo sem inversão de sinal ou sem raiz real em
    ``r > -1``) ou é ambígua (múltiplas raízes — Hazen, 2003).
    """
    raizes = irr_roots(cf, lo=lo, hi=hi, step=step, xtol=xtol)
    if len(raizes) == 1:
        return raizes[0], "ok", raizes
    if not raizes:
        return None, "indefinida", raizes
    return None, "multiplas_raizes", raizes


def mirr(
    cf: List[float],
    finance_rate: float,
    reinvest_rate: float,
) -> Optional[float]:
    """TIRM (MIRR — Taxa Interna de Retorno Modificada), métrica bancária
    canônica para fluxos não convencionais:

    ``TIRM = (VF(positivos à taxa de reinvestimento) /
             −VP(negativos à taxa de financiamento))^(1/n) − 1``

    Convenção do motor: taxa de financiamento = taxa de reinvestimento =
    TMA efetiva resolvida (mesma do VPL), para ``n = len(cf) − 1`` períodos.
    ``None`` quando o fluxo não tem saída negativa ou entrada positiva.
    """
    cfs = [float(c) for c in cf]
    n = len(cfs) - 1
    if n < 1 or finance_rate <= -1.0 or reinvest_rate <= -1.0:
        return None
    pv_neg = sum(
        c / ((1.0 + finance_rate) ** t) for t, c in enumerate(cfs) if c < 0
    )
    fv_pos = sum(
        c * ((1.0 + reinvest_rate) ** (n - t)) for t, c in enumerate(cfs) if c > 0
    )
    if pv_neg >= 0.0 or fv_pos <= 0.0:
        return None
    base = fv_pos / -pv_neg
    if not math.isfinite(base) or base <= 0.0:
        return None
    return base ** (1.0 / n) - 1.0
