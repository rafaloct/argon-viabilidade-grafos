"""Testes do módulo de Políticas de Desenvolvimento Regional (PNDR / FNO / PROSPERAR / Tocantins 2045)."""

from fastapi.testclient import TestClient
from src.api import app
from src.engine import MinimumViableProjectInputs
from src.regional_policies import evaluate_regional_policy_benefits


def test_evaluate_regional_policy_baixa_renda():
    # Araguatins é "Baixa Renda e Médio Dinamismo" na PNDR III → prioritário FNO (fator 0,9)
    inputs = MinimumViableProjectInputs(municipio="Araguatins", setor="INDUSTRIA")
    res = evaluate_regional_policy_benefits(inputs)

    assert res["municipio"] == "Araguatins"
    assert "Baixa" in res["tipologia_pndr"]
    fno = res["diretrizes_fno_basa"]
    assert fno["teto_financiamento_fixos_pct"] == 100.0
    assert fno["teto_giro_associado_pct"] == 35.0
    assert fno["carencia_recomendada_meses"] == 48
    assert fno["prioritario_fno"] is True
    assert fno["fator_localizacao"] == 0.9
    assert "MÁXIMA" in fno["prioridade_legal_art159"]
    assert fno["taxa_com_bonus_adimplencia_pct"] < fno["taxa_nominal_anual_pct"]

    # Score Regional
    score = res["score_tocantins_2045"]
    assert score["score_total"] >= 75.0
    assert "parecer_socioeconomico_formal" in res
    assert "Araguatins" in res["parecer_socioeconomico_formal"]
    assert "0,9" in res["parecer_socioeconomico_formal"] or "0.9" in res["parecer_socioeconomico_formal"]


def test_evaluate_regional_policy_media_alto_dinamismo_nao_prioritario():
    # Gurupi é "Média Renda e Alto Dinamismo" na PNDR III: teto de participação
    # segue 100% (baixa+média renda), MAS não é prioritário — fator 1,1.
    inputs = MinimumViableProjectInputs(municipio="Gurupi", setor="INDUSTRIA")
    res = evaluate_regional_policy_benefits(inputs)

    assert "Média" in res["tipologia_pndr"]
    fno = res["diretrizes_fno_basa"]
    assert fno["teto_financiamento_fixos_pct"] == 100.0
    assert fno["prioritario_fno"] is False
    assert fno["fator_localizacao"] == 1.1
    assert "PADRÃO" in fno["prioridade_legal_art159"]
    assert "não prioritário" in res["parecer_socioeconomico_formal"]


def test_evaluate_regional_policy_alta_renda_polo():
    # Palmas é o único município "Alta Renda" da PNDR III no TO
    inputs = MinimumViableProjectInputs(municipio="Palmas", setor="COMERCIO")
    res = evaluate_regional_policy_benefits(inputs)

    assert res["municipio"] == "Palmas"
    assert "Alta" in res["tipologia_pndr"]
    fno = res["diretrizes_fno_basa"]
    assert fno["teto_financiamento_fixos_pct"] == 80.0
    assert fno["teto_giro_associado_pct"] == 25.0
    assert fno["prioritario_fno"] is False
    assert fno["fator_localizacao"] == 1.1


def test_regional_policy_endpoint():
    client = TestClient(app)
    resp = client.post("/projects/regional-policy", json={"inputs": {"municipio": "Araguatins"}})
    assert resp.status_code == 200
    data = resp.json()
    assert data["municipio"] == "Araguatins"
    assert "Bico do Papagaio" in data["microrregiao"]
    assert data["diretrizes_fno_basa"]["teto_financiamento_fixos_pct"] == 100.0
    assert "score_tocantins_2045" in data
