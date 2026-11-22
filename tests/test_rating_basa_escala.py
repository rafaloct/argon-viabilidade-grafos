"""FIX-MET-12 (AUD-MET-12 / AUD-MET-05) — Rating BASA: escala completa.

Cobre a escala numérica oficial ``PIOR_RISCO 1..9`` (1=AA … 9=H), o status
``sem_risco_calculado`` e o bloqueio de contratação quando o titular está sem
risco calculado / rating ausente / inválido (MOTOR §6.1 #09/#25).
"""

import dataclasses
import json

import pytest

from src.credit_review import PARECER_RESSALVAS, PARECER_TRAVAR, build_credit_review
from src.endividamento_scr import (
    RATING_RISCO_BASA_NUMERICO,
    RATING_RISCO_BASA_ORDEM,
    avaliar_endividamento_scr,
    avaliar_restritivos_protocolo,
)
from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs

CNPJ_TESTE = "12.345.678/0001-90"

_RESTRITIVOS_BASE = {
    "data_consulta": "2026-11-21",
    "data_protocolo": "2026-11-21",
    "serasa_ok": True,
    "cadin_ok": True,
    "ciob_ok": True,
}


def _rest(**kw):
    return avaliar_restritivos_protocolo({**_RESTRITIVOS_BASE, **kw})


def _evaluate(**kw):
    inp = MinimumViableProjectInputs(
        razao_social="Charque Teste", municipio="Palmas",
        produto_principal="Charque (kg)", cnpj_ou_cpf=CNPJ_TESTE, **kw,
    )
    return inp, FinancialViabilityDAG(inp).evaluate()


# ---------------------------------------------------------------------------
# Escala numérica PIOR_RISCO 1..9 ↔ AA..H
# ---------------------------------------------------------------------------

def test_escala_numerica_derivada_da_ordem():
    assert RATING_RISCO_BASA_NUMERICO == {
        i + 1: letra for i, letra in enumerate(RATING_RISCO_BASA_ORDEM)
    }


@pytest.mark.parametrize(
    "num,letra",
    [(1, "AA"), (2, "A"), (3, "B"), (4, "C"), (5, "D"), (6, "E"), (7, "F"), (8, "G"), (9, "H")],
)
def test_rating_numerico_1_a_9_mapeia_para_letra(num, letra):
    o = _rest(rating_risco_basa=num)
    assert o["rating_status"] == "ok"
    assert o["rating_pendente"] is False
    assert o["rating_risco_basa"] == letra
    assert o["trava_rating_bloqueado"] is (num >= 5)
    assert o["bloqueado_protocolo"] is (num >= 5)


@pytest.mark.parametrize(
    "num,redutor",
    [(1, 1.00), (2, 0.95), (3, 0.90), (4, 0.85)],
)
def test_rating_numerico_elegivel_aplica_redutor_oficial(num, redutor):
    o = _rest(rating_risco_basa=num)
    assert o["rating_redutor_fator"] == redutor
    assert o["trava_rating_bloqueado"] is False
    assert o["bloqueado_protocolo"] is False


@pytest.mark.parametrize("num", [5, 6, 7, 8, 9])
def test_rating_numerico_5_a_9_bloqueia_como_d_a_h(num):
    o = _rest(rating_risco_basa=num)
    assert o["trava_rating_bloqueado"] is True
    assert o["bloqueado_protocolo"] is True
    assert any("MAIOR QUE C" in m for m in o["motivos_bloqueio"])


# ---------------------------------------------------------------------------
# Formas equivalentes aceitas
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "raw,letra",
    [("7", "F"), (" f ", "F"), ("f", "F"), (7.0, "F"), ("aa", "AA"), (" 1 ", "AA")],
)
def test_formas_equivalentes_aceitas(raw, letra):
    o = _rest(rating_risco_basa=raw)
    assert o["rating_status"] == "ok", f"{raw!r} → {o['rating_status']}"
    assert o["rating_risco_basa"] == letra


def test_rating_lido_da_chave_rating_quando_principal_ausente():
    o = _rest(rating_risco_basa=None, rating="B")
    assert o["rating_risco_basa"] == "B"
    assert o["rating_status"] == "ok"


def test_zero_e_invalido_nao_ausente_e_nao_cai_no_fallback():
    o = _rest(rating_risco_basa=0, rating="AA")
    assert o["rating_status"] == "invalido"
    assert o["rating_risco_basa"] is None


# ---------------------------------------------------------------------------
# Inválidos
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("raw", [0, 10, 7.5, True, "Z", "D-"])
def test_rating_invalido_alerta_mas_nao_bloqueia_fora_da_contratacao(raw):
    o = _rest(rating_risco_basa=raw)
    assert o["rating_status"] == "invalido"
    assert o["rating_pendente"] is True
    assert o["rating_risco_basa"] is None
    assert o["alertas"]
    assert o["pendencias_rating"]
    assert o["bloqueado_protocolo"] is False
    assert o["trava_rating_ausente_contratacao"] is False


# ---------------------------------------------------------------------------
# Ausente / sem risco calculado
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("raw", [None, "", "   "])
def test_rating_ausente_fora_da_contratacao_gera_pendencia_sem_bloqueio(raw):
    o = _rest(rating_risco_basa=raw)
    assert o["rating_status"] == "ausente"
    assert o["rating_pendente"] is True
    assert o["pendencias_rating"]
    assert o["alertas"]
    assert o["bloqueado_protocolo"] is False


@pytest.mark.parametrize(
    "raw",
    ["sem risco calculado", "SEM RISCO", "s/r", "SRC", "nc", "n/c",
     "não calculado", "sem rating", "sem classificação"],
)
def test_sem_risco_calculado_reconhecido(raw):
    o = _rest(rating_risco_basa=raw)
    assert o["rating_status"] == "sem_risco_calculado", f"{raw!r} → {o['rating_status']}"
    assert o["rating_pendente"] is True
    assert o["rating_risco_basa"] is None


@pytest.mark.parametrize(
    "raw,status",
    [(None, "ausente"), ("", "ausente"), ("Z", "invalido"), ("sem risco calculado", "sem_risco_calculado")],
)
def test_rating_pendente_bloqueia_na_contratacao(raw, status):
    o = avaliar_restritivos_protocolo(
        {**_RESTRITIVOS_BASE, "rating_risco_basa": raw},
        fase_processo="contratacao",
    )
    assert o["rating_status"] == status
    assert o["trava_rating_ausente_contratacao"] is True
    assert o["bloqueado_protocolo"] is True
    assert o["motivos_bloqueio"]
    assert any("#09" in m or "#25" in m or "sem risco calculado" in m.lower() for m in o["motivos_bloqueio"])


def test_rating_ausente_bloqueia_contratacao_mesmo_sem_restritivos_informados():
    o = avaliar_restritivos_protocolo({}, fase_processo="contratacao")
    assert o["informado"] is False
    assert o["rating_status"] == "ausente"
    assert o["bloqueado_protocolo"] is True
    assert o["motivos_bloqueio"]


def test_restritivos_vazio_sem_fase_nao_gera_pendencia_nem_alerta_rating():
    o = avaliar_restritivos_protocolo({})
    assert o["informado"] is False
    assert o["pendencias_rating"] == []
    assert o["bloqueado_protocolo"] is False
    assert not any("ating" in a for a in o["alertas"])


def test_fase_processo_repassada_por_avaliar_endividamento_scr():
    o = avaliar_endividamento_scr(
        restritivos={**_RESTRITIVOS_BASE},
        fase_processo="contratacao",
    )
    assert o["restritivos"]["trava_rating_ausente_contratacao"] is True
    assert o["restritivos"]["bloqueado_protocolo"] is True


# ---------------------------------------------------------------------------
# End-to-end: credit_review
# ---------------------------------------------------------------------------

def test_credit_review_rating_ausente_trava_na_contratacao():
    inp, kpis = _evaluate(restritivos=dict(_RESTRITIVOS_BASE))
    payload = dataclasses.asdict(inp)
    rv = build_credit_review(kpis, {**payload, "fase_processo": "contratacao"})
    assert rv["parecer"] == PARECER_TRAVAR
    texto = json.dumps(rv["bloqueadores"], ensure_ascii=False)
    assert "rating" in texto.lower() or "risco" in texto.lower()


def test_credit_review_rating_ausente_antes_da_contratacao_e_verificacao():
    inp, kpis = _evaluate(restritivos=dict(_RESTRITIVOS_BASE))
    payload = dataclasses.asdict(inp)
    rv = build_credit_review(kpis, payload)
    assert rv["parecer"] == PARECER_RESSALVAS
    assert not any("rating" in b["item"].lower() for b in rv["bloqueadores"])
    assert any("rating" in v["item"].lower() for v in rv["verificacoes_prioritarias"])
