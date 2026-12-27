"""Regressão BL-07: contenção fail-closed (HTTP 410) da API v1 FCO em memória e fim do protocolo fictício."""
from fastapi.testclient import TestClient

from src import api, api_fco


def test_bl07_api_v1_desabilitada_por_padrao_retorna_410_documentado(auth_ok, monkeypatch):
    monkeypatch.delenv("FCO_API_V1_ENABLED", raising=False)
    client = TestClient(api.app)

    r_create = client.post("/api/v1/projects", json={"company_name": "Teste 410"})
    assert r_create.status_code == 410
    detail = r_create.json()["detail"]
    assert detail["erro"] == "FCO_API_V1_CONTIDA_EM_MEMORIA"
    assert "POST /projects/evaluate" in detail["rotas_canonicas_persistidas"]
    assert detail["flag_sandbox"] == "FCO_API_V1_ENABLED=1"

    r_get = client.get("/api/v1/projects/00000000-0000-0000-0000-000000000001")
    assert r_get.status_code == 410

    r_sub = client.post("/api/v1/projects/00000000-0000-0000-0000-000000000001/submit", json={})
    assert r_sub.status_code == 410


def test_bl07_sem_auth_continua_retornando_401_antes_do_410(monkeypatch):
    monkeypatch.delenv("FCO_API_V1_ENABLED", raising=False)
    monkeypatch.setenv("SUPABASE_KEY", "dummy-key-for-auth-check")
    client = TestClient(api.app)
    r = client.post("/api/v1/projects", json={"company_name": "Sem Auth"})
    assert r.status_code == 401


def test_bl07_sandbox_submit_exige_existencia_e_status_validated_sem_protocolo_ficticio(
    auth_ok, monkeypatch
):
    monkeypatch.setenv("FCO_API_V1_ENABLED", "1")
    api_fco._PROJECTS_STORE.clear()
    api_fco._SUBMISSIONS_STORE.clear()
    client = TestClient(api.app)

    # 1. Projeto inexistente -> 404 (não cria baseline fantasma)
    r_404 = client.post("/api/v1/projects/nao-existe-123/submit", json={})
    assert r_404.status_code == 404

    # 2. Projeto em DRAFT sem passar por /calculate -> 409 Conflict
    pid = client.post("/api/v1/projects", json={"company_name": "Sandbox Teste"}).json()["project_id"]
    r_409 = client.post(f"/api/v1/projects/{pid}/submit", json={})
    assert r_409.status_code == 409

    # 3. Após /calculate sem travas -> 200, mas sem protocolo bancário fictício nem links 404
    assert client.post(f"/api/v1/projects/{pid}/calculate").status_code == 200
    r_ok = client.post(f"/api/v1/projects/{pid}/submit", json={"version_tag": "v1.0"})
    assert r_ok.status_code == 200
    body = r_ok.json()
    assert body["protocolo_bancario"] is None
    assert "PROTO-FCO-" not in str(body)
    assert body["persistido_em_banco"] is False
    assert body["modo_volatil_sandbox"] is True
    assert body["status_final"] == "CARTA_CONSULTA_READY"
    assert "/documents" not in str(body["documentos_disponiveis"])
    assert "/export/xlsx" not in str(body["documentos_disponiveis"])
