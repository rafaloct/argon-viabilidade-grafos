"""``POST /projects/evaluate``: calcular é aberto, salvar exige operador."""
import pytest
from fastapi.testclient import TestClient

from src import api, auth, db

SALVAR = ["?persist=true", "?persist_graph=true", "?persist=true&persist_graph=true"]


class _Banco:
    def __init__(self, papel="operador"):
        self.papel, self.gravacoes = papel, []

    def with_token(self, _token):
        return self

    def select(self, tabela, params=None):
        return [{"id": "op-1", "papel": self.papel, "nome": "Teste"}] if tabela == "operadores" else []

    def insert(self, tabela, linhas):
        self.gravacoes.append((tabela, linhas))
        return [{"id": "proj-1"}]


@pytest.fixture
def banco(monkeypatch):
    def liga(papel="operador"):
        b = _Banco(papel)
        monkeypatch.setattr(db, "get_client", lambda: b)
        monkeypatch.setattr(db, "get_service_role_client", lambda: b)
        monkeypatch.setattr(auth, "verify_jwt", lambda t: {"id": "u"} if t == "t" else None)
        return b
    return liga


def _posta(params="", **cab):
    return TestClient(api.app).post(f"/projects/evaluate{params}", json={"inputs": {"regime_tributario": "legado"}}, headers=cab)


@pytest.mark.parametrize("params", SALVAR)
@pytest.mark.parametrize("cab", [{}, {"Authorization": "Bearer vencida"}], ids=["sem-login", "vencida"])
def test_salvar_sem_sessao_valida_da_401_e_nada_e_gravado(banco, params, cab):
    b = banco()
    assert _posta(params, **cab).status_code == 401
    assert b.gravacoes == []


def test_leitor_nao_salva(banco):
    b = banco("leitor")
    assert _posta("?persist=true", Authorization="Bearer t").status_code == 403
    assert b.gravacoes == []


def test_operador_salva_e_recebe_acesso(banco):
    b = banco()
    r = _posta("?persist=true&persist_graph=true", Authorization="Bearer t")
    assert r.status_code == 200, r.text
    assert r.json()["project_id"] == "proj-1" and r.json()["acesso_ao_projeto"] is True
    assert [t for t, _ in b.gravacoes] == ["projects", "graph_nodes", "graph_edges", "project_operadores"]
    assert b.gravacoes[-1][1]["operador_id"] == "op-1"


def test_falha_ao_dar_acesso_nao_perde_o_projeto(banco, monkeypatch):
    b = banco()
    monkeypatch.setattr(db, "get_service_role_client", lambda: None)
    monkeypatch.setattr(auth.db, "get_service_role_client", lambda: None)
    r = _posta("?persist=true", Authorization="Bearer t")
    assert r.status_code == 200
    assert r.json()["project_id"] == "proj-1" and r.json()["acesso_ao_projeto"] is False


def test_calcular_continua_aberto_e_nao_grava(banco):
    b = banco()
    r = _posta()
    assert r.status_code == 200
    assert "project_id" not in r.json() and "acesso_ao_projeto" not in r.json()
    assert b.gravacoes == []
