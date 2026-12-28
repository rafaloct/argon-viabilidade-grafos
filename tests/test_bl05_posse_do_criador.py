"""BL-05: quem cria o projeto pelo ``/intake`` passa a ter acesso a ele, e só essa pessoa."""
import httpx
import pytest
from fastapi.testclient import TestClient

from src import api, auth, db, processos

CORPO = {
    "titulo": "Agroindústria Teste", "razao_social": "Cooperativa Teste",
    "municipio": "Palmas", "uf": "TO", "setor": "INDUSTRIA",
    "inputs": {"razao_social": "Cooperativa Teste", "municipio": "Palmas",
               "produto_principal": "Charque (kg)"},
}


class _Banco:
    def __init__(self, erro=None):
        self.erro, self.posses, self.tabelas = erro, [], []

    def select(self, tabela, params=None):
        raise AssertionError(f"não deve procurar pessoa em {tabela}")

    def insert(self, tabela, linhas):
        if tabela == "project_operadores":
            if self.erro:
                raise self.erro
            self.posses.append(linhas)
        self.tabelas.append(tabela)
        return [{"id": f"{tabela}-1"}]


def _http(codigo, corpo):
    req = httpx.Request("POST", "https://banco.teste/rest/v1/project_operadores")
    return httpx.HTTPStatusError("x", request=req, response=httpx.Response(codigo, text=corpo, request=req))


@pytest.fixture
def intake(monkeypatch):
    chave = auth.require_role("operador")

    def chama(banco, operador, servico=True, corpo=CORPO):
        monkeypatch.setattr(db, "get_client", lambda: banco)
        monkeypatch.setattr(db, "get_service_role_client", lambda: banco if servico else None)
        ctx = auth.AuthCtx(user={"id": "u"}, operador=operador, token="t", client=banco)
        api.app.dependency_overrides[chave] = lambda: ctx
        return TestClient(api.app).post("/intake", json=corpo)

    yield chama
    api.app.dependency_overrides.pop(chave, None)


def test_quem_cria_recebe_acesso_pelo_id_da_sessao(intake):
    banco = _Banco()
    r = intake(banco, {"id": "op-2", "papel": "operador", "nome": "Maria Silva"})
    assert r.status_code == 200, r.text
    assert r.json()["acesso_ao_projeto"] is True
    assert banco.posses == [{"project_id": "projects-1", "operador_id": "op-2",
                             "papel_no_projeto": "apoiador", "granted_by": "Maria Silva"}]


@pytest.mark.parametrize("operador, servico, erro", [
    ({"papel": "operador", "nome": "Maria Silva", "email": "m@x"}, True, None),
    ({"id": "op-2", "papel": "operador"}, False, None),
    ({"id": "op-2", "papel": "operador"}, True, httpx.ConnectError("fora")),
    ({"id": "op-2", "papel": "operador"}, True, _http(500, "{}")),
    ({"id": "op-2", "papel": "operador"}, True, _http(409, '{"code":"23503"}')),
], ids=["sem-id", "sem-service-role", "rede", "erro-500", "chave-inexistente"])
def test_sem_acesso_a_proposta_continua_gravada_e_o_motivo_vai_para_o_log(
        intake, caplog, operador, servico, erro):
    banco = _Banco(erro)
    r = intake(banco, operador, servico)
    assert r.status_code == 200, r.text
    assert r.json()["acesso_ao_projeto"] is False
    assert r.json()["project_id"] == "projects-1" and r.json()["proposal_id"] == "proposals-1"
    assert banco.posses == []
    assert "posse do criador não registrada" in caplog.text
    assert "Maria" not in caplog.text and "m@x" not in caplog.text


def test_quem_ja_tinha_acesso_conta_como_sucesso(monkeypatch):
    banco = _Banco(_http(409, '{"code":"23505"}'))
    monkeypatch.setattr(db, "get_service_role_client", lambda: banco)
    assert processos.registrar_posse_do_criador("p", {"id": "op-2"}) is True


def test_proposta_sem_projeto_nao_mexe_em_acesso(intake):
    banco = _Banco()
    r = intake(banco, {"id": "op-2", "papel": "operador"}, corpo={"titulo": "Só proposta"})
    assert r.json()["acesso_ao_projeto"] is None
    assert banco.posses == []
