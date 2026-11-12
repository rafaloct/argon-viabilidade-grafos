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
