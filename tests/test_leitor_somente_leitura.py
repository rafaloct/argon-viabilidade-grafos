"""Leitor sintetico: somente leitura dos proprios processos/documentos.

Sem rede: Supabase/Auth falsos. Cobre a API; a RLS equivalente e provada em
Postgres real por tests/test_rls_postgres_real.py (migration 022).
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from src import auth, db
from src.api import app

MEU = "11111111-1111-1111-1111-111111111111"
FILA = "22222222-2222-2222-2222-222222222222"
ALHEIO = "33333333-3333-3333-3333-333333333333"
PROJETO = "44444444-4444-4444-4444-444444444444"


class _ClienteLeitor:
    """JWT do leitor: papel, membership e processos visiveis pelo fake."""

    def __init__(self):
        self.consultas = []
        self.processos = [
            {"id": MEU, "project_id": PROJETO, "numero": "DTO-MEU",
             "status": "recebido", "responsavel": "Leitor Sintetico"},
            {"id": FILA, "project_id": PROJETO, "numero": "DTO-FILA",
             "status": "recebido", "responsavel": None},
            {"id": ALHEIO, "project_id": PROJETO, "numero": "DTO-ALHEIO",
             "status": "recebido", "responsavel": "Outra Pessoa"},
        ]

    def with_token(self, token):
        return self

    def select(self, table, params=None):
        params = params or {}
        self.consultas.append((table, dict(params)))
        if table == "operadores":
            return [{"id": "op-leitor", "nome": "Leitor Sintetico",
                     "email": "leitor@sintetico.invalid", "papel": "leitor"}]
        if table == "project_operadores":
            return [{"project_id": PROJETO}]
        if table == "processos":
            rows = self.processos
            if "id" in params:
                rows = [r for r in rows if f"eq.{r['id']}" == params["id"]]
            if params.get("responsavel") == "eq.Leitor Sintetico":
                rows = [r for r in rows if r["responsavel"] == "Leitor Sintetico"]
            return [dict(r) for r in rows]
        if table == "projects":
            return [{"id": PROJETO, "mvps_inputs": {}, "calculated_kpis": {},
                     "documentacao_status": {}}]
        return []


@pytest.fixture()
def leitor(monkeypatch):
    fake = _ClienteLeitor()
    monkeypatch.setattr(db, "get_client", lambda: fake)
    monkeypatch.setattr(db, "get_service_role_client", lambda *a, **k: None)
    monkeypatch.setattr(
        auth, "verify_jwt",
        lambda token: {"id": "u-leitor", "email": "leitor@sintetico.invalid"},
    )
    return fake


@pytest.fixture()
def client():
    return TestClient(app, headers={"Authorization": "Bearer sintetico"})


@pytest.mark.parametrize("metodo,caminho,corpo", [
    ("POST", "/processos", {"project_id": PROJETO}),
    ("POST", f"/processos/{FILA}/assumir", {}),
    ("POST", f"/processos/{MEU}/devolver", {}),
    ("POST", f"/processos/{MEU}/notas", {"texto": "x"}),
    ("PATCH", f"/processos/{MEU}", {"observacoes": "x"}),
    ("POST", "/intake", {"titulo": "x"}),
])
def test_leitor_nao_cria_assume_devolve_nem_edita(client, leitor, metodo, caminho, corpo):
    assert client.request(metodo, caminho, json=corpo).status_code == 403


def test_leitor_lista_somente_minhas_mesmo_pedindo_fila(client, leitor):
    resp = client.get("/processos?visao=minhas_fila")
    assert resp.status_code == 200, resp.text
    assert resp.json()["visao"] == "minhas"
    assert [p["id"] for p in resp.json()["processos"]] == [MEU]
    consulta = [p for t, p in leitor.consultas if t == "processos"][-1]
    assert consulta["responsavel"] == "eq.Leitor Sintetico"
    assert "or" not in consulta


@pytest.mark.parametrize("processo_id,esperado", [(MEU, 200), (FILA, 404), (ALHEIO, 404)])
def test_leitor_abre_somente_processo_proprio(client, leitor, processo_id, esperado):
    assert client.get(f"/processos/{processo_id}").status_code == esperado


def test_leitor_proposals_somente_do_projeto_proprio(client, leitor, monkeypatch):
    class _Servico:
        def with_token(self, token):
            return leitor

        def select(self, table, params=None):
            if table == "proposals":
                rows = [
                    {"id": "prop-minha", "project_id": PROJETO, "titulo": "Minha"},
                    {"id": "prop-alheia", "project_id": ALHEIO, "titulo": "Alheia"},
                    {"id": "prop-fila", "project_id": None, "titulo": "Fila"},
                ]
                if params and "id" in params:
                    return [r for r in rows if f"eq.{r['id']}" == params["id"]]
                if params and "project_id" in params:
                    assert params["project_id"] == f"in.({PROJETO})"
                    return [rows[0]]
                return rows
            return [{"id": "doc-1", "proposal_id": "prop-minha"}]

    monkeypatch.setattr(db, "get_client", lambda: _Servico())
    lista = client.get("/proposals")
    assert lista.status_code == 200, lista.text
    assert [p["id"] for p in lista.json()["proposals"]] == ["prop-minha"]
    assert client.get("/proposals/prop-minha").status_code == 200
    assert client.get("/proposals/prop-alheia").status_code == 404
    assert client.get("/proposals/prop-fila/checklist").status_code == 404
