"""Testes do módulo de Políticas de Desenvolvimento Regional (PNDR / FNO / PROSPERAR / Tocantins 2045)."""

from fastapi.testclient import TestClient
from src.api import app
from src.engine import MinimumViableProjectInputs
from src.regional_policies import evaluate_regional_policy_benefits


def test_evaluate_regional_policy_baixa_renda():
    # Dianópolis é Baixa Renda na PNDR
    inputs = MinimumViableProjectInputs(municipio="Dianópolis", setor="INDUSTRIA")
    res = evaluate_regional_policy_benefits(inputs)

    assert res["municipio"] == "Dianópolis"
    assert "Baixa" in res["tipologia_pndr"]
    fno = res["diretrizes_fno_basa"]
    assert fno["teto_financiamento_fixos_pct"] == 100.0
    assert fno["teto_giro_associado_pct"] == 35.0
    assert fno["carencia_recomendada_meses"] == 48
    assert fno["taxa_com_bonus_adimplencia_pct"] < fno["taxa_nominal_anual_pct"]

    # Score Regional
    score = res["score_tocantins_2045"]
    assert score["score_total"] >= 75.0
    assert "parecer_socioeconomico_formal" in res
    assert "Dianópolis" in res["parecer_socioeconomico_formal"]


def test_evaluate_regional_policy_alta_renda_polo():
    # Palmas é polo de Alta Renda na PNDR
    inputs = MinimumViableProjectInputs(municipio="Palmas", setor="COMERCIO")
    res = evaluate_regional_policy_benefits(inputs)

    assert res["municipio"] == "Palmas"
    assert "Alta" in res["tipologia_pndr"]
    fno = res["diretrizes_fno_basa"]
    assert fno["teto_financiamento_fixos_pct"] == 80.0
    assert fno["teto_giro_associado_pct"] == 25.0


def test_regional_policy_endpoint():
    client = TestClient(app)
    resp = client.post("/projects/regional-policy", json={"inputs": {"municipio": "Araguatins"}})
    assert resp.status_code == 200
    data = resp.json()
    assert data["municipio"] == "Araguatins"
    assert "Bico do Papagaio" in data["microrregiao"]
    assert data["diretrizes_fno_basa"]["teto_financiamento_fixos_pct"] == 100.0
    assert "score_tocantins_2045" in data
