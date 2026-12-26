"""Amostragem Quase-Monte Carlo (QMC) — FILA-QMC-01.

Primitivos compartilhados pela simulação de risco (``monte_carlo_simulation``)
e pela análise de sensibilidade global (índices de Sobol sobre design de
Saltelli) do motor ``src/engine.py``.

Decisões de projeto
-------------------
- **Sobol embaralhado**: o amostrador canônico é
  ``scipy.stats.qmc.Sobol(d, scramble=True, seed=seed)`` com ``random_base2(m)``
  — exige ``N = 2**m`` pontos (balance property da sequência (t,s)-digital).
  O scramble (Owen) preserva a baixa discrepância e devolve aleatoriedade
  reproduzível via ``seed``.
- **Fallback sem scipy**: a sequência de Halton (van der Corput sobre os
  primeiros primos) segue sendo uma sequência quase-aleatória de baixa
  discrepância — degradação honesta quando SciPy não está instalado,
  reportada no bloco ``metodo`` como ``halton_fallback``.
- **Variáveis antitéticas**: para cada ponto ``u`` o espelho ``1 − u`` também
  é avaliado, dobrando a amostra com redução de variância clássica em
  estimadores de simulação (Hammersley & Handscomb, 1964).
- **Inversa triangular**: a perturbação triangular de mercado é aplicada pela
  CDF inversa — cada dimensão uniforme ``u ∈ [0,1)`` vira um choque
  ``Triangular(a, c, b)`` exato (o mesmo modelo probabilístico do Monte Carlo
  pseudo-aleatório que substituiu).

Tudo em Python puro (listas de floats) — sem dependência de numpy — para que
o módulo funcione em qualquer ambiente que execute ``src.engine``.
"""

from __future__ import annotations

import math
import random
from typing import List, Optional, Sequence, Tuple

try:  # SciPy é dependência declarada (requirements.txt) — ausência cai no Halton.
    import scipy as _scipy
    from scipy.stats import qmc as _scipy_qmc
except Exception:  # pragma: no cover - ambiente sem scipy
    _scipy = None
    _scipy_qmc = None

SEED_PADRAO = 42


def validar_seed(seed: Optional[int] = None, padrao: int = SEED_PADRAO) -> int:
    """Normaliza/valida a seed (F11): ``None`` → padrão (42); inteiro
    ``>= 0`` obrigatório — negativo, bool ou não-inteiro levanta
    ``ValueError`` (a API também barra com ``ge=0`` → 422)."""
    if seed is None:
        return int(padrao)
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError(f"seed deve ser inteiro >= 0 (recebido: {seed!r})")
    if seed < 0:
        raise ValueError(f"seed deve ser >= 0 (recebido: {seed})")
    return seed


def scipy_version() -> Optional[str]:
    """Versão do SciPy instalado (``None`` sem scipy) — bloco ``metodo``."""
    return getattr(_scipy, "__version__", None) if _scipy is not None else None


def quantil_interpolado(valores_ordenados: Sequence[float], p: float) -> float:
    """Quantil com interpolação linear (tipo 7, padrão do numpy) sobre
    valores já ordenados: posição ``p·(n−1)`` interpolada entre vizinhos
    — sem o viés de piso do índice inteiro (F11)."""
    n = len(valores_ordenados)
    if n == 0:
        raise ValueError("quantil de amostra vazia")
    if n == 1:
        return float(valores_ordenados[0])
    pos = min(1.0, max(0.0, float(p))) * (n - 1)
    lo = int(pos)
    hi = min(lo + 1, n - 1)
    frac = pos - lo
    return float(valores_ordenados[lo]) * (1.0 - frac) + float(valores_ordenados[hi]) * frac


_PRIMOS = (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47, 53)


def scipy_disponivel() -> bool:
    """True quando ``scipy.stats.qmc`` está importável (caminho canônico)."""
    return _scipy_qmc is not None


def proxima_potencia_2(n: int) -> int:
    """Menor potência de 2 ``>= max(1, n)`` — contrato ``N = 2**m`` da sequência Sobol."""
    try:
        n = int(n)
    except (TypeError, ValueError):
        return 1
    if n <= 1:
        return 1
    return 1 << (n - 1).bit_length()


def eh_potencia_2(n: int) -> bool:
    return isinstance(n, int) and n > 0 and (n & (n - 1)) == 0


def triangular_ppf(u: float, left: float, mode: float, right: float) -> float:
    """CDF inversa da distribuição Triangular(left, mode, right).

    ``u = 0`` → ``left``; ``u = 1`` → ``right``; ``u = F(mode)`` → ``mode``.
    """
    if right <= left:
        return left
    c = (mode - left) / (right - left)
    c = min(1.0, max(0.0, c))
    if u < c:
        return left + math.sqrt(u * (right - left) * (mode - left))
    return right - math.sqrt((1.0 - u) * (right - left) * (right - mode))


def _van_der_corput(i: int, base: int) -> float:
    f, r = 1.0, 0.0
    while i > 0:
        f /= base
        r += f * (i % base)
        i //= base
    return r


def _halton(n: int, d: int, offset: int = 0) -> List[List[float]]:
    """Sequência de Halton (fallback quase-aleatório sem scipy)."""
    return [
        [_van_der_corput(i + 1 + offset, _PRIMOS[j % len(_PRIMOS)]) for j in range(d)]
        for i in range(n)
    ]


def sobol_base2(d: int, m: int, seed: Optional[int] = None) -> List[List[float]]:
    """``2**m`` pontos do Sobol (t,s)-digital em ``[0,1)^d``.

    Com scipy: ``qmc.Sobol(scramble=True, seed=seed)`` — Owen scramble
    reproduzível. Sem scipy: Halton com deslocamento determinístico por
    ``seed`` (mantém o contrato de baixa discrepância; reportar como
    ``halton_fallback`` no bloco de metadados).
    """
    seed = validar_seed(seed)
    n = 1 << max(0, int(m))
    if _scipy_qmc is not None:
        am = _scipy_qmc.Sobol(d=d, scramble=True, seed=seed)
        return [[float(x) for x in row] for row in am.random_base2(m)]
    off = seed * d
    return _halton(n, d, offset=off)


def bloco_antitetico(rows: Sequence[Sequence[float]]) -> List[List[float]]:
    """Bloco antitético ``1 − u`` para cada linha (redução de variância)."""
    return [[1.0 - x for x in row] for row in rows]


def saltelli_design(d: int, m: int, seed: Optional[int] = None) -> Tuple[List[List[float]], List[List[float]]]:
    """Design de Saltelli para índices de Sobol.

    Amostra ``N = 2**m`` pontos do Sobol em ``[0,1)^(2d)`` e devolve as
    matrizes ``(A, B)`` — ``A`` com as ``d`` primeiras colunas e ``B`` com as
    ``d`` últimas. A avaliação adicional ``A_B^(i)`` (coluna ``i`` de ``B``
    injetada em ``A``) é montada pelo chamador, totalizando ``N·(d+2)``
    avaliações do modelo (A, B e um ``A_B^(i)`` por parâmetro; sem os
    ``B_A^(i)`` de segunda ordem do SALib).
    """
    u = sobol_base2(2 * d, m, seed=seed)
    a = [row[:d] for row in u]
    b = [row[d:] for row in u]
    return a, b


def sobrescrever_coluna(base: Sequence[float], col: int, valor: float) -> List[float]:
    """Cópia da linha ``base`` com a coluna ``col`` substituída por ``valor``."""
    row = list(base)
    row[col] = valor
    return row


def ab_i(a_row: Sequence[float], b_row: Sequence[float], col: int) -> List[float]:
    """Matriz ``A_B^(i)`` de Saltelli: linha de ``A`` com a coluna ``col`` de ``B``."""
    return sobrescrever_coluna(a_row, col, b_row[col])


def amostrador_nome() -> str:
    """Nome do backend efetivo (para o bloco ``metodo`` das respostas)."""
    return "sobol_scramble_scipy" if _scipy_qmc is not None else "halton_fallback"


def amostras_pseudo_aleatorias(n: int, d: int, seed: Optional[int]) -> List[List[float]]:
    """Fallback pseudo-aleatório (``random.Random``) — último recurso, nunca
    usado quando ``scipy_disponivel()`` ou Halton servem. Mantido por
    completude do contrato de degradação."""
    rng = random.Random(validar_seed(seed))
    return [[rng.random() for _ in range(d)] for _ in range(n)]
