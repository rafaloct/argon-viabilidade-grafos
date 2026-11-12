"""Testes do guard anti-contaminação de template (REQUIRES_CONFIRMATION)."""

import dataclasses

import pytest
from fastapi.testclient import TestClient

from src.api import app
from src.engine import (
    MinimumViableProjectInputs,
    detect_template_default_inheritance,
)


@pytest.fixture(autouse=True)
def _no_supabase_key(monkeypatch):
    monkeypatch.delenv("SUPABASE_KEY", raising=False)


@pytest.fixture()
def client():
    return TestClient(app)


def test_caso_base_charque_nao_sinaliza():
    assert detect_template_default_inheritance({})["campos_suspeitos"] == []
    full = dataclasses.asdict(MinimumViableProjectInputs())
    out = detect_template_default_inheritance(full)
    assert out["campos_suspeitos"] == []
    assert out["contaminado"] is False


def test_produto_diferente_com_campos_ausentes_herdados():
    out = detect_template_default_inheritance({
        "produto_principal": "Queijo Coalho (kg)",
        "capacidade_instalada_anual_kg": 120_000.0,
        "preco_venda_principal_kg": 28.5,
    })
    assert out["contaminado"] is True
    campos = {c["campo"]: c["origem"] for c in out["campos_suspeitos"]}
    # Informados com valores próprios → não suspeitos
    assert "capacidade_instalada_anual_kg" not in campos
    assert "preco_venda_principal_kg" not in campos
    # Ausentes → herdaram o default de charque silenciosamente
    assert campos["coef_materia_prima_por_kg"] == "AUSENTE_HERDADO"
    assert campos["subproduto_nome"] == "AUSENTE_HERDADO"
    assert campos["obras_civis_total_rs"] == "AUSENTE_HERDADO"
    assert all(c["status"] == "REQUIRES_CONFIRMATION" for c in out["campos_suspeitos"])
    assert out["recomendacao"]


def test_produto_diferente_com_valor_identico_ao_modelo():
    out = detect_template_default_inheritance({
        "produto_principal": "Tambaqui Eviscerado (kg)",
        "subproduto_nome": "Ossos (kg)",  # idêntico ao charque → suspeito
        "coef_materia_prima_por_kg": 1.54,
        "preco_materia_prima_kg": 7.90,  # valor próprio → ok
    })
    campos = {c["campo"]: c["origem"] for c in out["campos_suspeitos"]}
    assert campos["subproduto_nome"] == "IDENTICO_AO_MODELO"
    assert campos["coef_materia_prima_por_kg"] == "IDENTICO_AO_MODELO"
    assert "preco_materia_prima_kg" not in campos


def test_produto_ausente_com_negocio_sinaliza_produto():
    """Caso Gurupi: negócio informado mas produto herdou 'Charque (kg)'."""
    out = detect_template_default_inheritance({
        "razao_social": "Gurupi Pescados Sustentáveis",
        "capacidade_instalada_anual_kg": 60_000.0,
        "preco_venda_principal_kg": 22.0,
    })
    campos = {c["campo"] for c in out["campos_suspeitos"]}
    assert "produto_principal" in campos
    assert out["contaminado"] is True


def test_produto_ausente_so_identificacao_nao_sinaliza():
    out = detect_template_default_inheritance({"municipio": "Palmas", "uf": "TO"})
    assert out["campos_suspeitos"] == []


def test_guard_e_fail_visible_nao_bloqueia(client):
    """evaluate retorna 200 com o aviso embutido quando há contaminação."""
    res = client.post("/projects/evaluate", json={
        "inputs": {"produto_principal": "Queijo Coalho (kg)", "uf": "TO"}
    })
    assert res.status_code == 200
    body = res.json()
    assert "avisos_contaminacao_template" in body
    assert body["avisos_contaminacao_template"]["contaminado"] is True


def test_missing_inputs_expoe_template_defaults(client):
    res = client.post("/projects/missing-inputs", json={
        "produto_principal": "Polpa de Mangaba (kg)",
    })
    assert res.status_code == 200
    td = res.json()["template_defaults"]
    assert td["contaminado"] is True
    assert any(c["campo"] == "coef_materia_prima_por_kg" for c in td["campos_suspeitos"])
