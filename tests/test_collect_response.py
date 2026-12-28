"""Testes do endpoint inbound POST /projects/collect-response (respostas WhatsApp via n8n)."""

import dataclasses

import pytest
from fastapi.testclient import TestClient

from src.api import app
from src.engine import MinimumViableProjectInputs

PROJECT_ID = "11111111-2222-3333-4444-555555555555"


class FakeSupabase:
    """Fake do SupabaseRest com suporte a select/update para o fluxo inbound."""

    def __init__(self, mvps_inputs=None, found=True):
        self.found = found
        self.row = {
            "id": PROJECT_ID,
            "mvps_inputs": {} if mvps_inputs is None else mvps_inputs,
            "missing_human_nodes": [],
            "status": "EVALUATED",
        }
        self.updates = []

    def select(self, table, params=None):
        return [self.row] if self.found else []

    def update(self, table, params=None, patch=None):
        self.updates.append({"table": table, "params": params, "patch": patch})
        return [dict(self.row, **(patch or {}))]


@pytest.fixture()
def client():
    return TestClient(app)


def _post(client, respostas, **extra):
    payload = {"project_id": PROJECT_ID, "respostas": respostas}
    payload.update(extra)
    return client.post("/projects/collect-response", json=payload)


def test_collect_partial_response_reduces_missing(client, monkeypatch):
    fake = FakeSupabase(mvps_inputs={})
    monkeypatch.setattr("src.db.get_client", lambda: fake)

    res = _post(
        client,
        {"cnpj_ou_cpf": "00.000.000/0001-00", "produto_principal": "charque"},
        phone="63999990000",
        origem="whatsapp",
    )
    assert res.status_code == 200
    body = res.json()
    assert body["atualizado"] is True

    faltam = [m["node_id"] for m in body["missing_restante"]]
    assert "cnpj_ou_cpf" not in faltam
    assert "produto_principal" not in faltam
    assert len(faltam) == 5

    assert len(fake.updates) == 1
    patch = fake.updates[0]["patch"]
    assert patch["mvps_inputs"]["cnpj_ou_cpf"] == "00.000.000/0001-00"
    assert patch["mvps_inputs"]["produto_principal"] == "charque"
    assert patch["mvps_inputs"]["_respostas_coletadas"]["_meta"]["phone"] == "63999990000"
    assert patch["missing_human_nodes"] == body["missing_restante"]

    msg = body["resposta_whatsapp"]
    assert "Recebido" in msg
    assert "produto=charque" in msg
    assert "Ainda faltam" in msg


def test_collect_unknown_field_goes_to_respostas_coletadas(client, monkeypatch):
    fake = FakeSupabase(mvps_inputs={})
    monkeypatch.setattr("src.db.get_client", lambda: fake)

    res = _post(client, {"nome_da_mae": "Maria"})
    assert res.status_code == 200
    body = res.json()

    patch = fake.updates[0]["patch"]
    assert patch["mvps_inputs"]["_respostas_coletadas"]["nome_da_mae"] == "Maria"
    assert "nome_da_mae" in body["respostas_para_revisao"]
    assert len(body["missing_restante"]) == 7


def test_collect_invalid_type_goes_to_respostas_coletadas(client, monkeypatch):
    fake = FakeSupabase(mvps_inputs={})
    monkeypatch.setattr("src.db.get_client", lambda: fake)

    res = _post(client, {"capacidade_instalada_anual_kg": "umas duas toneladas"})
    assert res.status_code == 200
    body = res.json()

    patch = fake.updates[0]["patch"]
    coletadas = patch["mvps_inputs"]["_respostas_coletadas"]
    assert coletadas["capacidade_instalada_anual_kg"] == "umas duas toneladas"
    assert "capacidade_instalada_anual_kg" in body["respostas_para_revisao"]
    assert "capacidade" in body["resposta_whatsapp"]


def test_collect_logical_node_dict_merges_components(client, monkeypatch):
    fake = FakeSupabase(mvps_inputs={})
    monkeypatch.setattr("src.db.get_client", lambda: fake)

    res = _post(client, {
        "orcamento_capex": {
            "obras_civis_total_rs": "134221.86",
            "maquinas_equipamentos_total_rs": 78623.50,
            "moveis_utensilios_total_rs": 8064.0,
            "obras_civis_m2": 580,
        }
    })
    assert res.status_code == 200
    body = res.json()

    mvps = fake.updates[0]["patch"]["mvps_inputs"]
    assert mvps["obras_civis_total_rs"] == pytest.approx(134221.86)
    assert mvps["maquinas_equipamentos_total_rs"] == pytest.approx(78623.50)
    assert mvps["obras_civis_m2"] == 580
    assert "_respostas_coletadas" not in mvps

    faltam = [m["node_id"] for m in body["missing_restante"]]
    assert "orcamento_capex" not in faltam


def test_collect_logical_node_unknown_format_goes_raw(client, monkeypatch):
    fake = FakeSupabase(mvps_inputs={})
    monkeypatch.setattr("src.db.get_client", lambda: fake)

    res = _post(client, {"coeficientes_insumos": "uso 1,5kg de carne por kg de charque"})
    assert res.status_code == 200
    body = res.json()

    coletadas = fake.updates[0]["patch"]["mvps_inputs"]["_respostas_coletadas"]
    assert coletadas["coeficientes_insumos"] == "uso 1,5kg de carne por kg de charque"
    assert "coeficientes_insumos" in body["respostas_para_revisao"]


def test_collect_orcamento_capex_list_goes_to_itens_investimento(client, monkeypatch):
    fake = FakeSupabase(mvps_inputs={})
    monkeypatch.setattr("src.db.get_client", lambda: fake)

    itens = [
        {"categoria": "maquinas_equipamentos", "descricao": "Câmara fria",
         "quantidade": 1, "valor_unitario": 50000},
    ]
    res = _post(client, {"orcamento_capex": itens})
    assert res.status_code == 200
    body = res.json()

    mvps = fake.updates[0]["patch"]["mvps_inputs"]
    assert mvps["itens_investimento"] == itens
    faltam = [m["node_id"] for m in body["missing_restante"]]
    assert "orcamento_capex" not in faltam


def test_collect_project_not_found_404(client, monkeypatch):
    fake = FakeSupabase(found=False)
    monkeypatch.setattr("src.db.get_client", lambda: fake)

    res = _post(client, {"cnpj_ou_cpf": "123"})
    assert res.status_code == 404
    assert fake.updates == []


def test_collect_without_db_client_503(client, monkeypatch):
    monkeypatch.setattr("src.db.get_client", lambda: None)
    res = _post(client, {"cnpj_ou_cpf": "123"})
    assert res.status_code == 503


def test_collect_complete_response_whatsapp_sem_faltam(client, monkeypatch):
    # dataclass default só deixa pendente cnpj_ou_cpf
    mvps = dataclasses.asdict(MinimumViableProjectInputs())
    fake = FakeSupabase(mvps_inputs=mvps)
    monkeypatch.setattr("src.db.get_client", lambda: fake)

    res = _post(client, {"cnpj_ou_cpf": "12.345.678/0001-90"}, phone="63999990000")
    assert res.status_code == 200
    body = res.json()

    assert body["missing_restante"] == []
    assert "faltam" not in body["resposta_whatsapp"]
    assert "Recebido" in body["resposta_whatsapp"]
    assert "CNPJ" in body["resposta_whatsapp"]

    patch = fake.updates[0]["patch"]
    assert patch["status"] == "INPUTS_COMPLETE"
    assert patch["missing_human_nodes"] == []


def test_collect_update_failure_is_502(client, monkeypatch):
    class BoomSupabase(FakeSupabase):
        def update(self, table, params=None, patch=None):
            raise RuntimeError("postgrest fora do ar")

    fake = BoomSupabase(mvps_inputs={})
    monkeypatch.setattr("src.db.get_client", lambda: fake)

    res = _post(client, {"cnpj_ou_cpf": "123"})
    assert res.status_code == 502


def test_collect_empty_respostas_no_write(client, monkeypatch):
    fake = FakeSupabase(mvps_inputs={})
    monkeypatch.setattr("src.db.get_client", lambda: fake)

    res = _post(client, {})
    assert res.status_code == 200
    body = res.json()
    assert body["atualizado"] is False
    assert fake.updates == []
    assert len(body["missing_restante"]) == 7
    assert "Ainda faltam" in body["resposta_whatsapp"]


def test_collect_echoes_project_id_and_merged_inputs(client, monkeypatch):
    """O callback devolve o project_id e o snapshot de inputs já mesclado."""
    mvps = dataclasses.asdict(MinimumViableProjectInputs())
    fake = FakeSupabase(mvps_inputs=mvps)
    monkeypatch.setattr("src.db.get_client", lambda: fake)

    res = _post(client, {"cnpj_ou_cpf": "12.345.678/0001-90"}, phone="63999990000")
    assert res.status_code == 200
    body = res.json()

    assert body["project_id"] == PROJECT_ID
    assert body["inputs"]["cnpj_ou_cpf"] == "12.345.678/0001-90"
    assert body["inputs"]["_respostas_coletadas"]["_meta"]["phone"] == "63999990000"
    assert body["missing_restante"] == []


# ---------------------------------------------------------------------------
# ROUND TRIP: /projects/missing-inputs (outbound) → n8n → /collect-response
# ---------------------------------------------------------------------------

NOTIFY_ENVS = (
    "N8N_MISSING_INPUTS_WEBHOOK",
    "EVOLUTION_API_URL",
    "EVOLUTION_API_KEY",
    "EVOLUTION_INSTANCE",
)


@pytest.fixture(autouse=True)
def _clean_notify_env(monkeypatch):
    for var in NOTIFY_ENVS:
        monkeypatch.delenv(var, raising=False)


class FakeSupabaseRW(FakeSupabase):
    """Fake com insert para o caminho persist=true do missing-inputs."""

    def __init__(self, mvps_inputs=None, found=True, new_id=None):
        super().__init__(mvps_inputs=mvps_inputs, found=found)
        self.new_id = new_id or "99999999-8888-7777-6666-555555555555"
        self.inserts = []

    def insert(self, table, rows):
        normalized = rows if isinstance(rows, list) else [rows]
        self.inserts.append({"table": table, "rows": normalized})
        return [dict(row, id=self.new_id) for row in normalized]


def test_missing_inputs_echoes_project_id_and_inputs_snapshot(client, auth_ok, monkeypatch):
    """project_id informado (projeto já persistido) volta no payload outbound."""
    fake = FakeSupabaseRW(mvps_inputs={"produto_principal": "charque"})
    monkeypatch.setattr("src.db.get_client", lambda: fake)

    res = client.post("/projects/missing-inputs", json={
        "project_id": PROJECT_ID,
        "phone": "63999990000",
        "produto_principal": "charque",
        "capacidade_instalada_anual_kg": 1000,
    })
    assert res.status_code == 200
    body = res.json()

    assert body["project_id"] == PROJECT_ID
    # snapshot preserva os inputs originais e remove chaves de controle
    assert body["inputs"]["produto_principal"] == "charque"
    assert "phone" not in body["inputs"]
    assert "project_id" not in body["inputs"]
    assert fake.inserts == []

    # contexto de coleta gravado no projeto para roteamento inbound por telefone
    assert len(fake.updates) == 1
    patch = fake.updates[0]["patch"]
    meta = patch["mvps_inputs"]["_respostas_coletadas"]["_meta"]
    assert meta["phone"] == "63999990000"
    assert patch["missing_human_nodes"] == body["missing"]


def test_missing_inputs_persist_creates_stub_project(client, auth_ok, monkeypatch):
    """persist=true insere um projeto-stub e o id gerado entra no payload."""
    fake = FakeSupabaseRW()
    monkeypatch.setattr("src.db.get_client", lambda: fake)

    res = client.post("/projects/missing-inputs", json={
        "persist": True,
        "phone": "63999990000",
        "nome": "Maria",
        "inputs": {"municipio": "Palmas", "uf": "TO"},
    })
    assert res.status_code == 200
    body = res.json()

    assert body["project_id"] == fake.new_id
    assert len(fake.inserts) == 1
    row = fake.inserts[0]["rows"][0]
    assert fake.inserts[0]["table"] == "projects"
    assert row["status"] == "COLLECTING_INPUTS"
    assert row["razao_social"] == "Maria"
    assert row["municipio"] == "Palmas"
    assert row["missing_human_nodes"] == body["missing"]
    # telefone gravado no meta → lookup inbound do n8n por JSONB path
    meta = row["mvps_inputs"]["_respostas_coletadas"]["_meta"]
    assert meta["phone"] == "63999990000"


def test_missing_inputs_persist_without_db_503(client, monkeypatch):
    monkeypatch.setattr("src.db.get_client", lambda: None)
    res = client.post("/projects/missing-inputs", json={"persist": True})
    assert res.status_code == 503


def test_missing_inputs_webhook_payload_carries_routing(client, auth_ok, monkeypatch):
    """O payload para o n8n inclui project_id + inputs + callback_path."""
    import httpx

    monkeypatch.setenv(
        "N8N_MISSING_INPUTS_WEBHOOK",
        "https://n8n.example.com/webhook/desenvolve-to-missing-inputs",
    )
    calls = []

    def fake_post(url, **kwargs):
        calls.append((url, kwargs))
        return httpx.Response(200, json={"ok": True})

    monkeypatch.setattr(httpx, "post", fake_post)
    monkeypatch.setattr("src.db.get_client", lambda: None)

    res = client.post("/projects/missing-inputs", json={
        "project_id": PROJECT_ID,
        "phone": "63999990000",
        "produto_principal": "charque",
    })
    assert res.status_code == 200
    assert res.json()["notified"] is True
    assert len(calls) == 1
    sent = calls[0][1]["json"]
    assert sent["project_id"] == PROJECT_ID
    assert sent["inputs"]["produto_principal"] == "charque"
    # FILA-WA-01: o callback consolidado passa a ser o inbound com sessão.
    assert sent["callback_path"] == "/whatsapp/collect/inbound"


def test_missing_inputs_evolution_message_carries_metadata(client, auth_ok, monkeypatch):
    """O sendText da Evolution inclui metadata.project_id e Ref. no texto."""
    import httpx

    monkeypatch.setenv("EVOLUTION_API_URL", "https://evo.example.com")
    monkeypatch.setenv("EVOLUTION_API_KEY", "evo-key-123")
    monkeypatch.setenv("EVOLUTION_INSTANCE", "desenvolve-to")
    calls = []

    def fake_post(url, **kwargs):
        calls.append((url, kwargs))
        return httpx.Response(200, json={"ok": True})

    monkeypatch.setattr(httpx, "post", fake_post)
    monkeypatch.setattr("src.db.get_client", lambda: None)

    res = client.post("/projects/missing-inputs", json={
        "project_id": PROJECT_ID,
        "phone": "63999990000",
    })
    assert res.status_code == 200
    sent = calls[0][1]["json"]
    assert sent["metadata"]["project_id"] == PROJECT_ID
    assert sent["metadata"]["callback_path"] == "/whatsapp/collect/inbound"
    assert f"Ref.: {PROJECT_ID}" in sent["text"]


def test_collect_response_token_protegido(client, monkeypatch):
    """Com COLLECT_RESPONSE_TOKEN setado, o callback exige X-Collect-Token
    (403 sem/com token errado; 200 com o correto). Sem a env, comportamento
    aberto permanece — o workflow n8n passa a enviar quando a env existir."""
    monkeypatch.setenv("COLLECT_RESPONSE_TOKEN", "tok-coleta")
    fake = FakeSupabase(mvps_inputs={})
    monkeypatch.setattr("src.db.get_client", lambda: fake)

    res = _post(client, {"capacidade_produtiva_anual": "100"})
    assert res.status_code == 403
    res = client.post(
        "/projects/collect-response",
        json={"project_id": PROJECT_ID, "respostas": {"capacidade_produtiva_anual": "100"}},
        headers={"X-Collect-Token": "errado"},
    )
    assert res.status_code == 403
    res = client.post(
        "/projects/collect-response",
        json={"project_id": PROJECT_ID, "respostas": {"capacidade_produtiva_anual": "100"}},
        headers={"X-Collect-Token": "tok-coleta"},
    )
    assert res.status_code == 200
