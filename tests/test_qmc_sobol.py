"""FILA-QMC-01 — primitivos QMC e estimadores de índices de Sobol.

A função de Ishigami (``sin(x1) + a·sin²(x2) + b·x3⁴·sin(x1)`` sobre
``[-π, π]³``, a=7, b=0.1) é o benchmark canônico da literatura de
sensibilidade global: seus índices analíticos são conhecidos —
``S1 ≈ (0.3139, 0.4424, 0.0)`` e ``ST ≈ (0.5574, 0.4424, 0.2437)``.
O teste valida o pipeline completo (design de Saltelli + estimadores)
contra esses valores de referência.
"""

import math

import pytest

from src import qmc, sobol_indices as sob


def test_proxima_potencia_2():
    assert qmc.proxima_potencia_2(1) == 1
    assert qmc.proxima_potencia_2(50) == 64
    assert qmc.proxima_potencia_2(64) == 64
    assert qmc.proxima_potencia_2(2047) == 2048
    assert qmc.proxima_potencia_2(2048) == 2048
    assert qmc.proxima_potencia_2(2049) == 4096
    assert qmc.eh_potencia_2(2048) and not qmc.eh_potencia_2(2050)


def test_triangular_ppf_pontos_extremos_e_moda():
    a, c, b = 0.90, 1.0, 1.10
    assert qmc.triangular_ppf(0.0, a, c, b) == pytest.approx(a, abs=1e-12)
    assert qmc.triangular_ppf(1.0, a, c, b) == pytest.approx(b, abs=1e-12)
    assert qmc.triangular_ppf(0.5, a, c, b) == pytest.approx(c, abs=1e-12)
    # monotonia e média da triangular simétrica = moda
    us = [i / 100 for i in range(101)]
    vals = [qmc.triangular_ppf(u, a, c, b) for u in us]
    assert vals == sorted(vals)
    assert sum(vals) / len(vals) == pytest.approx(1.0, abs=0.01)
    # assimétrica: left=0, mode=0.2, right=1 — F(0.2)=0.2
    assert qmc.triangular_ppf(0.2, 0.0, 0.2, 1.0) == pytest.approx(0.2, abs=1e-9)


def test_sobol_base2_forma_limites_e_reproducibilidade():
    if not qmc.scipy_disponivel():
        pytest.skip("scipy ausente — fallback Halton também é testado")
    rows = qmc.sobol_base2(9, 6, seed=7)
    assert len(rows) == 64
    assert all(len(r) == 9 for r in rows)
    assert all(0.0 <= x < 1.0 for r in rows for x in r)
    rows2 = qmc.sobol_base2(9, 6, seed=7)
    assert rows == rows2  # seed fixa → scramble reproduzível
    rows3 = qmc.sobol_base2(9, 6, seed=8)
    assert rows != rows3


def test_halton_fallback_deterministico():
    rows = qmc._halton(16, 3)
    assert len(rows) == 16 and all(len(r) == 3 for r in rows)
    assert all(0.0 <= x < 1.0 for r in rows for x in r)
    assert rows == qmc._halton(16, 3)


def test_bloco_antitetico_soma_um():
    base = qmc.sobol_base2(4, 4, seed=3)
    anti = qmc.bloco_antitetico(base)
    assert len(anti) == len(base)
    for rb, ra in zip(base, anti):
        for xb, xa in zip(rb, ra):
            assert xb + xa == pytest.approx(1.0, abs=1e-12)


def test_saltelli_design_forma_e_independencia():
    a, b = qmc.saltelli_design(5, 5, seed=11)
    assert len(a) == 32 and len(b) == 32
    assert all(len(r) == 5 for r in a)
    assert all(len(r) == 5 for r in b)
    # A e B são as metades de um Sobol 2d → colunas independentes entre si
    assert a[0] != b[0]
    # ab_i injeta só a coluna i de B em A
    row = qmc.ab_i(a[0], b[0], 2)
    assert row[2] == b[0][2] and row[:2] == a[0][:2] and row[3:] == a[0][3:]


def _ishigami(x1, x2, x3, a=7.0, b=0.1):
    return math.sin(x1) + a * math.sin(x2) ** 2 + b * (x3 ** 4) * math.sin(x1)


def test_sobol_indices_funcao_ishigami():
    """Pipeline Saltelli+Sobol reproduz os índices analíticos de Ishigami."""
    if not qmc.scipy_disponivel():
        pytest.skip("scipy ausente")
    m, d = 12, 3
    a_m, b_m = qmc.saltelli_design(d, m, seed=42)
    n = 1 << m

    def escala(u_row):
        return [-math.pi + 2 * math.pi * u for u in u_row]

    f_a = [_ishigami(*escala(r)) for r in a_m]
    f_b = [_ishigami(*escala(r)) for r in b_m]
    s1_est, st_est = [], []
    for i in range(d):
        f_ab = [
            _ishigami(*escala(qmc.ab_i(a_m[r], b_m[r], i)))
            for r in range(n)
        ]
        s1_est.append(sob.s1_primeira_ordem(f_a, f_b, f_ab))
        st_est.append(sob.st_ordem_total(f_a, f_b, f_ab))

    s1_ref = (0.3139, 0.4424, 0.0)
    st_ref = (0.5574, 0.4424, 0.2437)
    for est, ref in zip(s1_est, s1_ref):
        assert est == pytest.approx(ref, abs=0.05)
    for est, ref in zip(st_est, st_ref):
        assert est == pytest.approx(ref, abs=0.06)


def test_sobol_modelo_aditivo_soma_uniforme():
    """Num modelo puramente aditivo com variâncias iguais, S1_i ≈ ST_i ≈ 1/d."""
    if not qmc.scipy_disponivel():
        pytest.skip("scipy ausente")
    m, d = 10, 4
    a_m, b_m = qmc.saltelli_design(d, m, seed=5)
    n = 1 << m
    f_a = [sum(r) for r in a_m]
    f_b = [sum(r) for r in b_m]
    for i in range(d):
        f_ab = [sum(qmc.ab_i(a_m[r], b_m[r], i)) for r in range(n)]
        s1 = sob.s1_primeira_ordem(f_a, f_b, f_ab)
        st = sob.st_ordem_total(f_a, f_b, f_ab)
        assert s1 == pytest.approx(1.0 / d, abs=0.05)
        assert st == pytest.approx(1.0 / d, abs=0.05)


def test_ic95_bootstrap_cobre_estimativa():
    if not qmc.scipy_disponivel():
        pytest.skip("scipy ausente")
    m, d = 9, 2
    a_m, b_m = qmc.saltelli_design(d, m, seed=9)
    n = 1 << m
    f_a = [sum(r) for r in a_m]
    f_b = [sum(r) for r in b_m]
    f_ab = [sum(qmc.ab_i(a_m[r], b_m[r], 0)) for r in range(n)]
    ic = sob.ic95_bootstrap(sob.s1_primeira_ordem, f_a, f_b, f_ab)
    assert ic is not None
    lo, hi = ic
    pto = sob.s1_primeira_ordem(f_a, f_b, f_ab)
    assert lo <= pto <= hi


def test_medias_condicionais_e_bordas():
    # 4 faixas: bordas nos meios entre as posições da grade
    posicoes, bordas = sob.bordas_para_variacoes([-0.2, -0.1, 0.0, 0.1, 0.2])
    assert len(posicoes) == 5
    xs = [i / 100 for i in range(101)]
    ys = [10 * x for x in xs]
    medias = sob.medias_condicionais(xs, ys, bordas)
    assert len(medias) == 5
    assert medias[0] < medias[-1]
    # faixa vazia → None
    medias_v = sob.medias_condicionais([0.5], [1.0], [0.2, 0.8])
    assert medias_v[0] is None and medias_v[2] is None and medias_v[1] == 1.0


def test_bordas_grade_degenerada():
    posicoes, bordas = sob.bordas_para_variacoes([0.0])
    assert posicoes == [0.5] and bordas == []
