"""Testes da persistência (persist/persist_graph/DELETE) com Supabase fake."""

import dataclasses

import pytest
from fastapi.testclient import TestClient

from src.api import app
from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs

pytestmark = pytest.mark.usefixtures("auth_ok")  # FIX-CONF-02: rotas de dossiê exigem sessão

PROJECT_ID = "11111111-2222-3333-4444-555555555555"


class FakeSupabase:
    def __init__(self, fail_on_table=None):
        self.calls = []
        self.fail_on_table = fail_on_table

    def _maybe_fail(self, table):
        if self.fail_on_table == table:
            raise RuntimeError(f"insert boom em {table}")

    def insert(self, table, rows):
        self.calls.append(("insert", table, rows))
        self._maybe_fail(table)
        return [{"id": PROJECT_ID}]

    def delete(self, table, params=None):
        self.calls.append(("delete", table, params))
        return [{"id": PROJECT_ID}]

    def select(self, table, params=None):
        self.calls.append(("select", table, params))
        return [{"id": PROJECT_ID}] if table == "projects" else []


@pytest.fixture()
def client():
    return TestClient(app)


def _expected_payload():
    dag = FinancialViabilityDAG(MinimumViableProjectInputs())
    result = dag.evaluate()
    return dag.build_graph_payload(result)


def _tables(calls):
    return [c[1] for c in calls]


def test_persist_graph_full_flow(client, monkeypatch):
    fake = FakeSupabase()
    monkeypatch.setattr("src.db.get_client", lambda: fake)
    res = client.post("/projects/evaluate?persist_graph=true", json={"inputs": {"regime_tributario": "legado"}})
    assert res.status_code == 200
    body = res.json()
    assert body["project_id"] == PROJECT_ID

    expected = _expected_payload()
    assert body["graph"] == {"nodes": len(expected["nodes"]), "edges": len(expected["edges"])}

    assert _tables(fake.calls) == ["projects", "graph_nodes", "graph_edges"]

    project_row = fake.calls[0][2]
    assert project_row["vetor_tocantins_2045_code"] == "TO2045_DIVERSIFICACAO_SOFISTICACAO"
    assert isinstance(project_row["missing_human_nodes"], list)
    assert project_row["mvps_inputs"]["cnpj_ou_cpf"] == ""
    assert project_row["calculated_kpis"]["indicadores_viabilidade"]["vpl_liquido_12aa_rs"] is not None

    node_rows = fake.calls[1][2]
    edge_rows = fake.calls[2][2]
    assert len(node_rows) == len(expected["nodes"])
    assert len(edge_rows) == len(expected["edges"])
    assert {r["node_key"] for r in node_rows} == {n["node_key"] for n in expected["nodes"]}
    assert all(r["project_id"] == PROJECT_ID for r in node_rows)
    assert all(r["project_id"] == PROJECT_ID for r in edge_rows)
    assert {r["node_type"] for r in node_rows} >= {"INPUT_ROOT", "INTERMEDIATE", "TERMINAL_KPI", "LEGAL_RULE"}


def test_persist_graph_implies_persist(client, monkeypatch):
    fake = FakeSupabase()
    monkeypatch.setattr("src.db.get_client", lambda: fake)
    res = client.post("/projects/evaluate?persist_graph=true", json={"inputs": {"uf": "GO", "regime_tributario": "legado"}})
    assert res.status_code == 200
    assert "projects" in _tables(fake.calls)


def test_persist_alone_does_not_write_graph(client, monkeypatch):
    fake = FakeSupabase()
    monkeypatch.setattr("src.db.get_client", lambda: fake)
    res = client.post("/projects/evaluate?persist=true", json={"inputs": {"regime_tributario": "legado"}})
    assert res.status_code == 200
    assert _tables(fake.calls) == ["projects"]
    assert "graph" not in res.json()


def test_persist_graph_without_client_503(client, monkeypatch):
    monkeypatch.delenv("SUPABASE_KEY", raising=False)
    monkeypatch.setattr("src.db.get_client", lambda: None)
    res = client.post("/projects/evaluate?persist_graph=true", json={"inputs": {"regime_tributario": "legado"}})
    assert res.status_code == 503


def test_persist_graph_failure_triggers_compensating_delete(client, monkeypatch):
    fake = FakeSupabase(fail_on_table="graph_edges")
    monkeypatch.setattr("src.db.get_client", lambda: fake)
    res = client.post("/projects/evaluate?persist_graph=true", json={"inputs": {"regime_tributario": "legado"}})
    assert res.status_code == 502

    deletes = [c for c in fake.calls if c[0] == "delete"]
    assert deletes == [("delete", "projects", {"id": f"eq.{PROJECT_ID}"})]


def test_delete_project_ok(client, monkeypatch):
    fake = FakeSupabase()
    monkeypatch.setattr("src.db.get_client", lambda: fake)
    res = client.delete(f"/projects/{PROJECT_ID}")
    assert res.status_code == 200
    assert res.json() == {"deleted": True, "project_id": PROJECT_ID}
    assert ("delete", "projects", {"id": f"eq.{PROJECT_ID}"}) in fake.calls


def test_delete_project_not_found(client, monkeypatch):
    class Empty(FakeSupabase):
        def select(self, table, params=None):
            return []

    fake = Empty()
    monkeypatch.setattr("src.db.get_client", lambda: fake)
    res = client.delete(f"/projects/{PROJECT_ID}")
    assert res.status_code == 404


def test_delete_project_without_client_503(client, monkeypatch):
    monkeypatch.setattr("src.db.get_client", lambda: None)
    res = client.delete(f"/projects/{PROJECT_ID}")
    assert res.status_code == 503
