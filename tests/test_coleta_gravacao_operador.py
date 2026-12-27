"""``POST /projects/missing-inputs``: perguntar é aberto, gravar em projeto exige operador."""
import httpx
import pytest
from fastapi.testclient import TestClient

from src import api, auth, db

ROTA = "/projects/missing-inputs"
PROJETO = "11111111-2222-3333-4444-555555555555"
SESSAO = {"Authorization": "Bearer t"}


class _Banco:
    def __init__(self, papel="operador", dono=True):
        self.papel, self.dono, self.gravacoes = papel, dono, []

    def with_token(self, _token):
        return self

    def select(self, tabela, params=None):
        if tabela == "operadores":
            return [{"id": "op", "papel": self.papel, "nome": "Teste"}]
        return [{"id": PROJETO, "mvps_inputs": {}}] if tabela == "projects" else []

    def rpc(self, nome, _params=None):
        if nome == "acesso_projeto":
            return self.dono
        raise httpx.ConnectError("sem rpc no teste")

    def insert(self, tabela, linhas):
        self.gravacoes.append(tabela)
        return [{"id": "novo"}]

    def update(self, tabela, *_a, **_k):
        self.gravacoes.append(tabela)
        return [{}]


@pytest.fixture
def banco(monkeypatch):
    def liga(**kw):
        b = _Banco(**kw)
        monkeypatch.setattr(db, "get_client", lambda: b)
        monkeypatch.setattr(db, "get_service_role_client", lambda: b)
        monkeypatch.setattr(auth, "verify_jwt", lambda t: {"id": "u"} if t == "t" else None)
        for v in ("N8N_MISSING_INPUTS_WEBHOOK", "EVOLUTION_API_URL"):
            monkeypatch.delenv(v, raising=False)
        return b
    return liga


@pytest.mark.parametrize("corpo", [
    {"persist": True}, {"persist": 1}, {"persist": "sim"},
    {"project_id": PROJETO}, {"project_id": PROJETO, "persist": True},
])
@pytest.mark.parametrize("cab", [{}, {"Authorization": "Bearer vencida"}])
def test_gravar_sem_sessao_valida_da_401_e_nada_e_gravado(banco, corpo, cab):
    b = banco()
    r = TestClient(api.app).post(ROTA, json={**corpo, "phone": "63999990000"}, headers=cab)
    assert r.status_code == 401
    assert b.gravacoes == []


@pytest.mark.parametrize("kw, corpo, codigo", [
    ({"papel": "leitor"}, {"persist": True}, 403),
    ({"dono": False}, {"project_id": PROJETO}, 404),
])
def test_papel_insuficiente_ou_projeto_alheio_nao_grava(banco, kw, corpo, codigo):
    b = banco(**kw)
    r = TestClient(api.app).post(ROTA, json={**corpo, "phone": "63999990000"}, headers=SESSAO)
    assert r.status_code == codigo
    assert b.gravacoes == []


@pytest.mark.parametrize("corpo, projeto", [
    ({"persist": True}, "novo"), ({"project_id": PROJETO}, PROJETO),
])
def test_operador_com_acesso_grava(banco, corpo, projeto):
    b = banco()
    r = TestClient(api.app).post(ROTA, json={**corpo, "phone": "63999990000"}, headers=SESSAO)
    assert r.status_code == 200
    assert r.json()["project_id"] == projeto
    assert "projects" in b.gravacoes


def test_trilha_publica_so_pergunta_e_segue_aberta(banco):
    b = banco()
    r = TestClient(api.app).post(ROTA, json={"nome": "Produtor", "phone": "63999990000"})
    assert r.status_code == 200
    assert r.json()["project_id"] is None and r.json()["missing"]
    assert b.gravacoes == []
