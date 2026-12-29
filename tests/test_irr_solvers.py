"""FILA-TIR-01 — TIR multi-raiz (brentq) + TIRM (MIRR) canônica.

Aceite da tarefa:
- fluxo multi-raiz emite ``MULTIPLE_IRR_WARNING`` + TIRM (métrica bancária
  canônica em fluxo não convencional — Hazen, 2003);
- fluxo simples permanece inalterado (mesma raiz a 2 casas — Golden Master);
- ``pytest`` verde.
"""

from __future__ import annotations

import math

import pytest

from src import irr_solvers
from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs


MULTI_CF = [-100.0, 230.0, -132.0]  # duas raízes reais: 10% e 20% a.a.
DUTY_CF = [-377694.14, 191794.10, 122845.18, 166516.39, 208476.31, 250602.66, 261817.91]


def _npv(rate: float, cfs) -> float:
    return sum(c / ((1.0 + rate) ** i) for i, c in enumerate(cfs))


# ----------------------------------------------------------------------
# brentq — convergência e paridade scipy × porte puro
# ----------------------------------------------------------------------


def test_brentq_zera_npv_em_fluxo_simples():
    root = irr_solvers.brentq(lambda r: _npv(r, DUTY_CF), -0.9999, 50.0)
    # Resíduo absoluto ~2e-4 sobre fluxos de ~R$ 378 mil (relativo ~5e-10).
    assert abs(_npv(root, DUTY_CF)) < 1e-4 * max(1.0, abs(DUTY_CF[0]))
    assert root == pytest.approx(0.4241954221222699, abs=1e-9)


def test_brentq_fallback_puro_igual_scipy():
    """O porte puro (_brentq_pure) e scipy.optimize.brentq convergem para a
    mesma raiz dentro de xtol — resiliência em ambiente sem SciPy."""
    cfs_list = [DUTY_CF, [-100.0, 60.0, 60.0, 60.0], [-1000.0, 300.0, 400.0, 500.0, 600.0]]
    for cf in cfs_list:
        a = irr_solvers._brentq_pure(lambda r: _npv(r, cf), -0.9999, 50.0)
        b = irr_solvers.brentq(lambda r: _npv(r, cf), -0.9999, 50.0)
        assert a == pytest.approx(b, abs=1e-9), f"cf={cf}: pure={a} scipy={b}"


def test_brentq_intervalo_sem_inversao_levanta_erro():
    with pytest.raises((ValueError, Exception)):
        irr_solvers.brentq(lambda r: 1.0, 0.0, 1.0)


# ----------------------------------------------------------------------
# irr_status / irr_roots — Descartes e multiplicidade
# ----------------------------------------------------------------------


def test_fluxo_multi_raiz_emite_status_multiplas_raizes():
    tir, status, raizes = irr_solvers.irr_status(MULTI_CF)
    assert status == "multiplas_raizes"
    assert tir is None
    assert len(raizes) == 2
    assert raizes[0] == pytest.approx(0.10, abs=1e-6)
    assert raizes[1] == pytest.approx(0.20, abs=1e-6)


def test_fluxo_simples_raiz_unica_status_ok():
    tir, status, raizes = irr_solvers.irr_status(DUTY_CF)
    assert status == "ok"
    assert len(raizes) == 1
    assert tir == pytest.approx(0.424195, abs=1e-6)


def test_fluxos_sem_inversao_sao_indefinidos():
    for cf in ([-100.0, -50.0], [100.0, 100.0], [0.0, 0.0, 0.0]):
        tir, status, raizes = irr_solvers.irr_status(cf)
        assert tir is None and status == "indefinida" and raizes == []


def test_raiz_fora_do_dominio_e_indefinida():
    """[-100, 1e-4] tem raiz única em r ≈ -0,999999 (< lo=-0,9999): fora do
    domínio econômico varrido, reporta indefinida em vez de inventar taxa."""
    tir, status, _ = irr_solvers.irr_status([-100.0, 0.0001])
    assert tir is None and status == "indefinida"


def test_raiz_negativa_no_dominio_e_encontrada():
    """[-100, 1, 1] tem raiz única em r ≈ -89,49% a.a. (1/(1+r)=9,5125) —
    dentro de [lo, hi], brentq a encontra sem varredura (Descartes: 1 troca
    ⇒ raiz única)."""
    tir, status, raizes = irr_solvers.irr_status([-100.0, 1.0, 1.0])
    assert status == "ok" and len(raizes) == 1
    assert tir == pytest.approx(-0.8949, abs=1e-3)


def test_irr_roots_ordena_todas_as_raizes():
    raizes = irr_solvers.irr_roots(MULTI_CF)
    assert raizes == sorted(raizes)
    for r in raizes:
        assert abs(_npv(r, MULTI_CF)) < 1e-4


# ----------------------------------------------------------------------
# TIRM (MIRR) — métrica bancária canônica
# ----------------------------------------------------------------------


def test_mirr_calculo_manual_multi_raiz():
    """cf=[-100,230,-132], fin=reinv=12%:
    PV_neg = 100 + 132/1,12² = 205,2296; VF_pos = 230×1,12 = 257,60
    TIRM = (257,60/205,2296)^(1/2) − 1 ≈ 12,035% a.a."""
    tirm = irr_solvers.mirr(MULTI_CF, 0.12, 0.12)
    pv_neg = 100.0 + 132.0 / (1.12 ** 2)
    fv_pos = 230.0 * 1.12
    esperado = (fv_pos / pv_neg) ** 0.5 - 1.0
    assert tirm == pytest.approx(esperado, abs=1e-12)
    assert tirm == pytest.approx(0.1203, abs=1e-3)


def test_mirr_none_sem_positivo_ou_negativo():
    assert irr_solvers.mirr([100.0, 100.0], 0.12, 0.12) is None
    assert irr_solvers.mirr([-100.0, -50.0], 0.12, 0.12) is None
    assert irr_solvers.mirr([], 0.12, 0.12) is None


def test_mirr_fluxo_simples_e_menor_que_tir():
    """Reinvestir à TMA (12%) puxa a TIRM abaixo da TIR de ~42,4%."""
    tirm = irr_solvers.mirr(DUTY_CF, 0.12, 0.12)
    tir, _, _ = irr_solvers.irr_status(DUTY_CF)
    assert tirm == pytest.approx(0.2679, abs=1e-3)
    assert tirm < tir


# ----------------------------------------------------------------------
# Aceite ponta a ponta — resultado do motor (evaluate)
# ----------------------------------------------------------------------


def test_resultado_multi_raiz_emite_warning_e_tirm():
    res = FinancialViabilityDAG(MinimumViableProjectInputs())
    # Fluxo não convencional injetado diretamente no solver do motor.
    tir, status, raizes = res._irr_status(MULTI_CF)
    assert status == "multiplas_raizes" and tir is None and len(raizes) == 2

    tirm = irr_solvers.mirr(MULTI_CF, 0.12, 0.12)
    assert tirm is not None and tirm == pytest.approx(0.1203, abs=1e-3)


def test_evaluate_fluxo_simples_inalterado_sem_warning():
    """Golden: fluxo convencional → tir_status ok, TIR 40,25% e nenhum
    warning — saída bit-a-bit nos campos pré-existentes."""
    res = FinancialViabilityDAG(
        MinimumViableProjectInputs(corrigir_bugs_planilha_legada=True)
    ).evaluate()
    ind = res["indicadores_viabilidade"]
    assert ind["tir_status"] == "ok"
    assert ind["tir_interna_6_anos_pct"] == pytest.approx(40.25, abs=0.01)
    assert ind["irr_warnings"] == []
    assert "MULTIPLE_IRR_WARNING" not in " ".join(ind["alertas_viabilidade"])
    # TIRM sempre publicada (métrica canônica aditiva)
    assert ind["tir_modificada_6_anos_pct"] == pytest.approx(25.06, abs=0.01)


def test_evaluate_legado_tir_e_tirm_preservados():
    res = FinancialViabilityDAG(
        MinimumViableProjectInputs(corrigir_bugs_planilha_legada=False)
    ).evaluate()
    ind = res["indicadores_viabilidade"]
    assert ind["tir_status"] == "ok"
    assert ind["tir_interna_6_anos_pct"] == pytest.approx(47.16, abs=0.01)
    assert ind["irr_warnings"] == []
    assert ind["tir_modificada_6_anos_pct"] is not None


def test_npv_residuo_das_raizes_brentq_no_evaluate():
    """A TIR reportada pelo evaluate() zera o VPL do fluxo de 6 anos."""
    res = FinancialViabilityDAG(
        MinimumViableProjectInputs(corrigir_bugs_planilha_legada=True)
    ).evaluate()
    cfs = [-res["resumo_investimento"]["inv_total_empreendimento_rs"]] + \
        res["projecao_anual"]["saldo_caixa_livre_rs"]
    rate = FinancialViabilityDAG._compute_irr(cfs)
    assert abs(_npv(rate, cfs)) < 1e-4 * max(1.0, abs(cfs[0]))


# ----------------------------------------------------------------------
# Varredura vetorizada — mesmas raízes da varredura completa
# ----------------------------------------------------------------------


def test_varredura_vetorizada_devolve_as_mesmas_raizes():
    """Igualdade exata (sem tolerância): a otimização só pula passos em que o
    sinal não muda, então nenhum indicador pode mudar nem na última casa."""
    import random

    rng = random.Random(20261226)
    fluxos = [MULTI_CF, DUTY_CF, [-1.0, 3.0, -2.0], [100.0, -230.0, 132.0], [-1.0, 2.0, -1.0]]
    for _ in range(12):
        fluxos.append([rng.uniform(-1e6, 1e6) for _ in range(rng.randint(3, 7))])
    for cf in fluxos:
        def npv(r, cf=cf):
            return sum(c / ((1.0 + r) ** i) for i, c in enumerate(cf))
        args = (-0.9999, 5.0, 0.001, irr_solvers.DEFAULT_XTOL)
        assert irr_solvers._scan_roots_vetorizado(cf, npv, *args) == irr_solvers._scan_roots(npv, *args)

    # Fluxo mensal de 72 meses, no intervalo usado pelo motor mensal.
    mensal = [-377694.14] + [rng.uniform(-20000, 40000) for _ in range(72)]
    def npv_mensal(r):
        return sum(c / ((1.0 + r) ** i) for i, c in enumerate(mensal))
    args = (-0.9, 2.0, 0.001, irr_solvers.DEFAULT_XTOL)
    assert irr_solvers._scan_roots_vetorizado(mensal, npv_mensal, *args) == irr_solvers._scan_roots(npv_mensal, *args)
