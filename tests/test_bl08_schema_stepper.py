"""Testes de regressão do contrato único Schema-Driven Form & Stepper (BL-08)."""

from __future__ import annotations

import dataclasses

from fastapi.testclient import TestClient

from src.api import app
from src.engine import MinimumViableProjectInputs
from src.schema_inputs import ETAPAS_FORMULARIO, PASSOS_TRILHA, SCHEMA_VERSION

client = TestClient(app)


def test_schema_project_inputs_retorna_contrato_completo_e_sem_drift():
    resp = client.get("/schema/project-inputs")
    assert resp.status_code == 200
    body = resp.json()

    assert body["schema_version"] == SCHEMA_VERSION
    assert body["fonte_unica"] == "MinimumViableProjectInputs"

    # Todos os campos do dataclass devem constar no contrato (zero drift)
    dataclass_fields = {f.name for f in dataclasses.fields(MinimumViableProjectInputs)}
    schema_fields = {c["nome"]: c for c in body["campos"]}
    assert set(schema_fields.keys()) == dataclass_fields
    assert body["total_campos"] == len(dataclass_fields)
    guiados = [c for c in body["campos"] if c["modo"] == "guiado"]
    tecnicos = [c for c in body["campos"] if c["modo"] == "tecnico"]
    assert len(guiados) + len(tecnicos) == len(dataclass_fields)
    assert len(guiados) >= 15


def test_schema_passos_trilha_inclui_passo_intermediario_analises():
    resp = client.get("/schema/project-inputs")
    assert resp.status_code == 200
    passos = resp.json()["passos_trilha"]

    assert passos == PASSOS_TRILHA
    assert [p["id"] for p in passos] == [
        "dados_projeto",
        "analises",
        "memorial_hash",
    ]
    assert [p["indice"] for p in passos] == [0, 1, 2]
    assert passos[1]["rotulo"] == "Análises"
    assert passos[1]["ativo_quando"] == "apos_calcular_antes_revisao_memorial"


def test_schema_etapas_visibilidade_e_linguagem_simples():
    resp = client.get("/schema/project-inputs")
    assert resp.status_code == 200
    body = resp.json()

    etapa_ids = {e["id"] for e in ETAPAS_FORMULARIO}
    assert {e["id"] for e in body["etapas_formulario"]} == etapa_ids

    campos = {c["nome"]: c for c in body["campos"]}
    for nome, c in campos.items():
        assert c["etapa_id"] in etapa_ids, nome
        assert c["modo"] in {"guiado", "tecnico"}, nome
        assert c["rotulo"], nome

    # Dependências condicionais declaradas para progressive disclosure
    assert campos["custo_equity_anual"]["visivel_quando"] == {
        "campo": "metodo_tma",
        "igual": "wacc",
    }
    assert campos["premio_risco_selic"]["visivel_quando"] == {
        "campo": "metodo_tma",
        "igual": "selic",
    }
    assert campos["pct_vendas_interestaduais"]["visivel_quando"] == {
        "campo": "aplicar_icms_st",
        "igual": True,
    }

    # Termos de linguagem simples acoplados ao glossário oficial (plain_language)
    assert "linguagem_simples" in campos["tma_desconto_anual"]
    assert campos["tma_desconto_anual"]["linguagem_simples"]["rotulo"]
    assert campos["tma_desconto_anual"]["linguagem_simples"]["tooltip"]
    assert "linguagem_simples" in campos["metodo_tma"]
    assert campos["metodo_tma"]["linguagem_simples"]["rotulo"]


def test_schema_nao_sugere_razao_social_de_outra_empresa():
    resp = client.get("/schema/project-inputs")
    campos = {c["nome"]: c for c in resp.json()["campos"]}
    assert campos["razao_social"]["default"] == ""
    empresa = MinimumViableProjectInputs().razao_social
    assert empresa and empresa not in resp.text
