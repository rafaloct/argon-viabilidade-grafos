"""Testes unitários e de integração para a API v1 FCO / FNO (Engenharia de Dados e CRUD)."""

from fastapi.testclient import TestClient
import pytest

from src.api import app

pytestmark = pytest.mark.usefixtures("auth_ok")  # FIX-CONF-02: rotas de dossiê exigem sessão


@pytest.fixture(autouse=True)
def _enable_fco_v1_sandbox(monkeypatch):
    monkeypatch.setenv("FCO_API_V1_ENABLED", "1")


client = TestClient(app)


def test_api_v1_create_and_get_project():
    payload = {
        "company_name": "Frigorífico Duty Charque Ltda.",
        "cnpj_cpf": "00000000000191",
        "program_code": "FCO",
        "city": "Palmas",
        "state": "TO",
        "clone_template": "duty_charque",
    }
    resp = client.post("/api/v1/projects", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert "project_id" in data
    pid = data["project_id"]
    assert data["status"] == "DRAFT"
    assert data["persistido_em_banco"] is False

    # GET project
    resp_get = client.get(f"/api/v1/projects/{pid}")
    assert resp_get.status_code == 200
    pdata = resp_get.json()
    assert pdata["project"]["company_name"] == "Frigorífico Duty Charque Ltda."
    assert len(pdata["fixed_asset_items"]) >= 8
    assert len(pdata["products_and_bom"]) == 2
    assert len(pdata["capacity_ramp"]) == 6


def test_api_v1_update_capex_and_calculate():
    # Cria projeto
    create_resp = client.post("/api/v1/projects", json={"company_name": "Empresa Teste"})
    pid = create_resp.json()["project_id"]

    # Atualiza CAPEX com 2 itens
    capex_payload = {
        "items": [
            {
                "project_id": pid,
                "category": "MAQ_EQUIP",
                "description": "Máquina Industrial Alpha",
                "qty": 2.0,
                "unit": "UN",
                "unit_price": 50000.0,
            },
            {
                "project_id": pid,
                "category": "OBRAS_CIVIS",
                "description": "Galpão Industrial",
                "qty": 1.0,
                "unit": "UN",
                "unit_price": 100000.0,
            },
        ]
    }
    put_resp = client.put(f"/api/v1/projects/{pid}/capex-items", json=capex_payload)
    assert put_resp.status_code == 200
    assert put_resp.json()["total_items"] == 2

    # Executa calculate DAG
    calc_resp = client.post(f"/api/v1/projects/{pid}/calculate")
    assert calc_resp.status_code == 200
    calc_data = calc_resp.json()
    assert calc_data["status_validacao"] == "VALIDATED"
    assert "resultado_dag" in calc_data
    assert calc_data["resultado_dag"]["indicadores_viabilidade"]["vpl_liquido_12aa_rs"] > 0


def test_api_v1_submit_workflow_and_immutable_snapshot():
    # Cria projeto baseline e valida antes de congelar snapshot (máquina de estados BL-07)
    create_resp = client.post("/api/v1/projects", json={"company_name": "Duty Charque Protocolo"})
    pid = create_resp.json()["project_id"]

    calc_resp = client.post(f"/api/v1/projects/{pid}/calculate")
    assert calc_resp.status_code == 200
    assert calc_resp.json()["status_validacao"] == "VALIDATED"

    # Submete em modo sandbox (sem protocolo bancário fictício nem links 404)
    submit_payload = {
        "version_tag": "v1.0-final",
        "bank_name": "Banco da Amazônia - Agência Palmas Centro",
    }
    sub_resp = client.post(f"/api/v1/projects/{pid}/submit", json=submit_payload)
    assert sub_resp.status_code == 200
    sub_data = sub_resp.json()
    assert sub_data["status_final"] == "CARTA_CONSULTA_READY"
    assert sub_data["snapshot_congelado"] is True
    assert sub_data["protocolo_bancario"] is None
    assert sub_data["persistido_em_banco"] is False
    assert sub_data["protocolo_sandbox_ref"].startswith("SANDBOX-FCO-")
    assert "export_efno_digital" in sub_data["documentos_disponiveis"]
    assert "carta_consulta_pdf" not in sub_data["documentos_disponiveis"]
