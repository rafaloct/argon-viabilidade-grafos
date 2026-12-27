"""Regressão BL-05: membership RLS do operador criador no POST /intake e migration 023."""
import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src import api, auth, db, processos

REPO_ROOT = Path(__file__).resolve().parents[1]
MIG_023 = REPO_ROOT / "supabase/migrations/023_operador_membership_intake.sql"
ROLLBACK_023 = REPO_ROOT / "supabase/migrations/rollback/023_reverter.sql"


class _FakeServiceClient:
    def __init__(self, operadores=None):
        self.operadores = operadores or [
            {"id": "op-bia-1", "user_id": "uid-bia", "nome": "Bia", "email": "bia@to.gov.br", "ativo": True}
        ]
        self.memberships = []
        self.projects = []
        self.proposals = []
        self.proposal_documents = []

    def select(self, table, params=None):
        params = params or {}
        if table == "operadores":
            return list(self.operadores)
        if table == "project_operadores":
            pid = (params.get("project_id") or "").removeprefix("eq.")
            oid = (params.get("operador_id") or "").removeprefix("eq.")
            return [
                m for m in self.memberships
                if (not pid or m["project_id"] == pid)
                and (not oid or m["operador_id"] == oid)
            ]
        return []

    def insert(self, table, payload):
        items = payload if isinstance(payload, list) else [payload]
        if table == "project_operadores":
            self.memberships.extend(items)
            return items
        if table == "projects":
            out = []
            for item in items:
                row = dict(item, id="proj-intake-001")
                self.projects.append(row)
                out.append(row)
            return out
        if table == "proposals":
            out = []
            for item in items:
                row = dict(item, id="prop-intake-001")
                self.proposals.append(row)
                out.append(row)
            return out
        if table == "proposal_documents":
            self.proposal_documents.extend(items)
            return items
        return items


def test_bl05_grant_membership_fail_closed_sem_service_role(monkeypatch):
    monkeypatch.setattr(db, "get_service_role_client", lambda: None)
    ok = processos.grant_project_membership_for_operator(
        "proj-1", {"id": "op-bia-1", "nome": "Bia"}
    )
    assert ok is False


def test_bl05_grant_membership_idempotente_com_papel_apoiador(monkeypatch):
    svc = _FakeServiceClient()
    monkeypatch.setattr(db, "get_service_role_client", lambda: svc)

    ok1 = processos.grant_project_membership_for_operator(
        "proj-1", {"nome": "Bia"}, granted_by="Bia"
    )
    ok2 = processos.grant_project_membership_for_operator(
        "proj-1", {"nome": "Bia"}, granted_by="Bia"
    )
    assert ok1 is True and ok2 is True
    assert len(svc.memberships) == 1
    assert svc.memberships[0]["operador_id"] == "op-bia-1"
    assert svc.memberships[0]["papel_no_projeto"] == "apoiador"


def test_bl05_intake_com_inputs_registra_membership_do_operador_criador(monkeypatch):
    svc = _FakeServiceClient()
    monkeypatch.setattr(db, "get_client", lambda: svc)
    monkeypatch.setattr(db, "get_service_role_client", lambda: svc)

    ctx = auth.AuthCtx(
        user={"id": "uid-bia", "email": "bia@to.gov.br"},
        operador={"id": "op-bia-1", "papel": "operador", "nome": "Bia", "email": "bia@to.gov.br"},
        token="tok-bia",
        client=svc,
    )
    api.app.dependency_overrides[auth.require_role("operador")] = lambda: ctx
    try:
        client = TestClient(api.app)
        resp = client.post(
            "/intake",
            json={
                "titulo": "Agroindústria Teste BL-05",
                "razao_social": "Cooperativa Teste BL-05",
                "cnpj_ou_cpf": "11.222.333/0001-81",
                "municipio": "Palmas",
                "uf": "TO",
                "setor": "INDUSTRIA",
                "inputs": {
                    "razao_social": "Cooperativa Teste BL-05",
                    "municipio": "Palmas",
                    "produto_principal": "Charque (kg)",
                },
            },
        )
        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert data["project_id"] == "proj-intake-001"
        assert data["membership_registrada"] is True
        assert len(svc.memberships) == 1
        assert svc.memberships[0]["project_id"] == "proj-intake-001"
        assert svc.memberships[0]["operador_id"] == "op-bia-1"
    finally:
        api.app.dependency_overrides.pop(auth.require_role("operador"), None)


def test_bl05_migration_023_e_rollback_versionados_e_restritos_service_role():
    sql = MIG_023.read_text(encoding="utf-8")
    rb = ROLLBACK_023.read_text(encoding="utf-8")
    assert "CREATE OR REPLACE FUNCTION viabilidade_graph.registrar_posse_projeto_criador" in sql
    assert "SECURITY DEFINER" in sql
    assert "REVOKE ALL ON FUNCTION viabilidade_graph.registrar_posse_projeto_criador" in sql
    assert "GRANT EXECUTE ON FUNCTION viabilidade_graph.registrar_posse_projeto_criador" in sql
    assert "TO service_role" in sql
    assert "DROP FUNCTION IF EXISTS viabilidade_graph.registrar_posse_projeto_criador" in rb


@pytest.mark.skipif(not os.environ.get("RLS_TEST_DSN"), reason="RLS_TEST_DSN não configurado")
def test_bl05_migration_023_em_postgres_real():
    """No CI (PostGIS ativo), valida aplicação, restrição a service_role e rollback da 023."""
    import importlib.util
    import uuid

    rls_path = Path(__file__).resolve().parent / "test_rls_postgres_real.py"
    spec = importlib.util.spec_from_file_location("_rls_postgres_real_bl05", rls_path)
    assert spec and spec.loader
    rls_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rls_mod)

    for conn, _ in rls_mod._banco(["019", "020", "021", "022"]):
        conn.execute(MIG_023.read_text(encoding="utf-8"))
        op_uid = str(uuid.uuid4())
        op_id = conn.execute(
            "INSERT INTO viabilidade_graph.operadores (user_id, nome, email, papel, ativo) "
            "VALUES (%s, 'Operadora Intake', 'intake@to.gov.br', 'operador', true) RETURNING id",
            (op_uid,),
        ).fetchone()[0]
        pid = conn.execute(
            "INSERT INTO viabilidade_graph.projects (razao_social, municipio, setor) "
            "VALUES ('Projeto Intake', 'Palmas', 'INDUSTRIA') RETURNING id"
        ).fetchone()[0]

        # authenticated (operador) NÃO pode invocar a função diretamente (sem autoconcessão)
        negado = rls_mod._como(
            conn,
            "authenticated",
            op_uid,
            "SELECT viabilidade_graph.registrar_posse_projeto_criador(%s, %s, 'self')",
            (pid, op_id),
        )
        assert negado is None

        # service_role pode registrar a posse do criador (idempotente)
        with conn.transaction():
            conn.execute("SET LOCAL ROLE service_role")
            res = conn.execute(
                "SELECT viabilidade_graph.registrar_posse_projeto_criador(%s, %s, 'intake')",
                (pid, op_id),
            ).fetchone()[0]
            assert res is True
            res_dup = conn.execute(
                "SELECT viabilidade_graph.registrar_posse_projeto_criador(%s, %s, 'intake')",
                (pid, op_id),
            ).fetchone()[0]
            assert res_dup is True

        count = conn.execute(
            "SELECT count(*) FROM viabilidade_graph.project_operadores "
            "WHERE project_id = %s AND operador_id = %s",
            (pid, op_id),
        ).fetchone()[0]
        assert count == 1

        # Operador criador agora enxerga o projeto sob RLS da 021
        assert (
            rls_mod._como(
                conn,
                "authenticated",
                op_uid,
                "SELECT 1 FROM viabilidade_graph.projects WHERE id = %s",
                (pid,),
            )
            == 1
        )

        # Rollback limpa a função
        conn.execute(ROLLBACK_023.read_text(encoding="utf-8"))
        break
