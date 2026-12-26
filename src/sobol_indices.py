"""Estimadores de índices de Sobol sobre o design de Saltelli — FILA-QMC-01.

Substitui a análise OAT (*one-at-a-time*) por índices de sensibilidade
globais baseados em variância:

- ``S1_i`` — índice de primeira ordem: fração da variância da saída
  atribuída ao efeito principal do parâmetro ``i`` (Saltelli, 2002;
  estimador ``E[f_B · (f_{AB_i} − f_A)] / Var(f)``).
- ``ST_i`` — índice de ordem total: fração da variância atribuída ao
  parâmetro ``i`` **incluindo todas as interações** (Jansen, 1999;
  estimador ``E[(f_A − f_{AB_i})²] / (2·Var(f))``).

Os estimadores são os mesmos de ``SALib.analyze.sobol`` (implementação
nativa, sem dependência extra de pandas/matplotlib — ``scipy.stats.qmc``
já é dependência do projeto). Intervalos de confiança a 95% por bootstrap
sobre as ``N`` linhas-base do design, como no SALib.

Referências: Saltelli et al. (2010), *Variance based sensitivity analysis
of model output*; Jansen (1999), *Analysis of variance designs for model
output*.
"""

from __future__ import annotations

import math
import random
from typing import List, Optional, Sequence, Tuple

from src.qmc import quantil_interpolado, validar_seed


def _var(amostras: Sequence[float]) -> float:
    """Variância amostral (denominador n−1), como ``numpy.var(ddof=1)``."""
    n = len(amostras)
    if n < 2:
        return 0.0
    media = sum(amostras) / n
    return sum((x - media) ** 2 for x in amostras) / (n - 1)


def _linhas_validas(*series: Sequence[Optional[float]]) -> List[int]:
    """Índices das linhas em que **todas** as séries têm valor finito."""
    n = len(series[0])
    ok = []
    for i in range(n):
        if all(s[i] is not None and math.isfinite(float(s[i])) for s in series):
            ok.append(i)
    return ok


def s1_primeira_ordem(
    f_a: Sequence[Optional[float]],
    f_b: Sequence[Optional[float]],
    f_ab: Sequence[Optional[float]],
    idx: Optional[Sequence[int]] = None,
) -> Optional[float]:
    """Índice de primeira ordem de um parâmetro (estimador Saltelli 2002).

    ``f_a``/``f_b`` são as saídas nas matrizes base ``A``/``B`` e ``f_ab`` na
    matriz ``A_B^(i)``. ``idx`` restringe às linhas do resample bootstrap.
    """
    rows = list(idx) if idx is not None else _linhas_validas(f_a, f_b, f_ab)
    if len(rows) < 2:
        return None
    y = [float(f_a[i]) for i in rows] + [float(f_b[i]) for i in rows]
    var = _var(y)
    if var <= 0:
        return None
    num = sum(
        float(f_b[i]) * (float(f_ab[i]) - float(f_a[i])) for i in rows
    ) / len(rows)
    return num / var


def st_ordem_total(
    f_a: Sequence[Optional[float]],
    f_b: Sequence[Optional[float]],
    f_ab: Sequence[Optional[float]],
    idx: Optional[Sequence[int]] = None,
) -> Optional[float]:
    """Índice de ordem total de um parâmetro (estimador Jansen 1999)."""
    rows = list(idx) if idx is not None else _linhas_validas(f_a, f_b, f_ab)
    if len(rows) < 2:
        return None
    y = [float(f_a[i]) for i in rows] + [float(f_b[i]) for i in rows]
    var = _var(y)
    if var <= 0:
        return None
    num = sum(
        (float(f_a[i]) - float(f_ab[i])) ** 2 for i in rows
    ) / (2 * len(rows))
    return num / var


def _resample_indices(f_a, f_b, f_ab, rng: random.Random) -> List[int]:
    """Um resample bootstrap: linhas válidas sorteadas com reposição."""
    validas = _linhas_validas(f_a, f_b, f_ab)
    if not validas:
        return []
    return [validas[rng.randrange(len(validas))] for _ in validas]


def ic95_bootstrap(
    estimador,
    f_a: Sequence[Optional[float]],
    f_b: Sequence[Optional[float]],
    f_ab: Sequence[Optional[float]],
    resamples: int = 100,
    seed: int = 42,
) -> Optional[Tuple[float, float]]:
    """IC 95% (percentis 2,5/97,5) por bootstrap sobre as linhas do design."""
    rng = random.Random(validar_seed(seed))
    vals: List[float] = []
    for _ in range(max(10, resamples)):
        idx = _resample_indices(f_a, f_b, f_ab, rng)
        if not idx:
            continue
        v = estimador(f_a, f_b, f_ab, idx=idx)
        if v is not None and math.isfinite(v):
            vals.append(v)
    if len(vals) < 5:
        return None
    vals.sort()
    return (quantil_interpolado(vals, 0.025), quantil_interpolado(vals, 0.975))


def medias_condicionais(
    xs: Sequence[float],
    ys: Sequence[Optional[float]],
    edges: Sequence[float],
) -> List[Optional[float]]:
    """Média condicional ``E[Y | X ∈ faixa]`` por faixa de ``X`` normalizado.

    ``edges`` são os pontos de corte em ``[0,1]`` (as bordas externas são
    implícitas: a primeira faixa vai de ``-inf`` a ``edges[0]`` e a última de
    ``edges[-1]`` a ``+inf``). Devolve ``None`` em faixas vazias — a curva do
    Tornado usa essas médias como amplitude condicional honesta no lugar do
    OAT ponto a ponto.
    """
    out: List[Optional[float]] = []
    e = sorted(edges)
    for k in range(len(e) + 1):
        lo = e[k - 1] if k > 0 else -math.inf
        hi = e[k] if k < len(e) else math.inf
        vals = [
            float(y) for x, y in zip(xs, ys)
            if y is not None and math.isfinite(float(y)) and lo <= x < hi
        ]
        out.append(sum(vals) / len(vals) if vals else None)
    return out


def bordas_para_variacoes(variacoes: Sequence[float]) -> Tuple[List[float], List[float]]:
    """Converte a grade de variações (ex.: ``[-0.2,-0.1,0,0.1,0.2]``) em
    posições normalizadas ``u ∈ [0,1]`` e pontos de corte a meio-caminho.

    A posição de cada variação é ``(v − v_min)/(v_max − v_min)``; cada faixa
    condicional é centrada na sua posição — reproduz a leitura "OAT em
    degraus" sobre a nuvem QMC completa.
    """
    vs = sorted({float(v) for v in variacoes})
    if not vs:
        return [], []
    v_min, v_max = vs[0], vs[-1]
    span = v_max - v_min
    posicoes = [0.5] if span <= 0 else [(v - v_min) / span for v in vs]
    bordas = [(posicoes[k] + posicoes[k + 1]) / 2.0 for k in range(len(posicoes) - 1)]
    return posicoes, bordas
