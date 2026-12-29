"""PUT /projects/{id}: troca os números e guarda a versão anterior."""
import copy
import json

import httpx
import pytest
from fastapi.testclient import TestClient

from src import api, auth, db

PID = "11111111-2222-3333-4444-555555555555"
cliente = TestClient(api.app)


class _Banco:
    def __init__(self, projeto, resposta=None):
        self.projeto, self.resposta, self.chamadas = projeto, resposta, []

    def select(self, tabela, params=None):
        return [copy.deepcopy(self.projeto)] if self.projeto else []

    def rpc(self, fn, payload=None):
        self.chamadas.append((fn, json.loads(json.dumps(payload))))
        return self.resposta or {"ok": True, "versao_guardada": 1, "mvps_inputs": payload["p_novo"]["mvps_inputs"]}


@pytest.fixture
def ligado(monkeypatch):
    monkeypatch.delenv("ATUALIZAR_PROJETO_ENABLED", raising=False)  # o padrão é ligado
    ctx = auth.AuthCtx(user={}, operador={"id": "op-1", "nome": "Ana", "papel": "operador"}, token="t", client=None)
    monkeypatch.setitem(api.app.dependency_overrides, auth.require_project("operador"), lambda: ctx)

    def usa(banco):
        monkeypatch.setattr(db, "get_service_role_client", lambda *a, **k: banco)
        return banco
    return usa


def _salvo(**extra):
    inp = api._parse_inputs({})
    return {"id": PID, "mvps_inputs": {**json.loads(json.dumps(api.dataclasses.asdict(inp))), **extra}}


def _put(banco, inputs=None, **corpo):
    return cliente.put(f"/projects/{PID}", json={
        "inputs": {"regime_tributario": "legado", **(inputs or {})}, "base": api._digital(banco.projeto["mvps_inputs"]), "confirmar": True, **corpo})


def test_exige_login():
    assert cliente.put(f"/projects/{PID}", json={"inputs": {}, "base": "0" * 64, "confirmar": True}).status_code in (401, 503)


def test_desligado_nao_toca_no_banco(ligado, monkeypatch):
    monkeypatch.setenv("ATUALIZAR_PROJETO_ENABLED", "0")
    banco = ligado(_Banco(_salvo()))
    assert _put(banco).status_code == 503 and banco.chamadas == []


def test_sem_confirmacao_nao_grava(ligado):
    banco = ligado(_Banco(_salvo()))
    assert _put(banco, confirmar=False).status_code == 422
    corpo = {"inputs": {}, "base": api._digital(banco.projeto["mvps_inputs"])}
    assert cliente.put(f"/projects/{PID}", json=corpo).status_code == 422
    assert banco.chamadas == []


def test_atualiza_mantem_coleta_e_mesmo_calculo(ligado):
    coleta = {"_respostas_coletadas": {"x": 1}, "socioambiental": {"car": "ok"}}
    banco = ligado(_Banco(_salvo(**coleta)))
    r = _put(banco, {"municipio": "Gurupi"})
    assert r.status_code == 200, r.text
    ((fn, p),) = banco.chamadas
    assert fn == "atualizar_projeto" and p["p_inputs_vistos"] == banco.projeto["mvps_inputs"]
    assert {k: p["p_novo"]["mvps_inputs"][k] for k in coleta} == coleta
    assert p["p_novo"]["municipio"] == "Gurupi" and p["p_metadados"] == {"campos": ["municipio"]}
    assert "municipio" in p["p_descricao"] and p["p_autor_nome"] == "Ana"
    d = r.json()
    assert d["project_id"] == PID and d["atualizacao"]["base"] == api._digital(p["p_novo"]["mvps_inputs"])
    so_calculo = cliente.post("/projects/evaluate", json={"inputs": {"municipio": "Gurupi", "regime_tributario": "legado"}}).json()
    assert {k: d[k] for k in so_calculo} == so_calculo


def test_base_velha_nao_sobrescreve(ligado):
    banco = ligado(_Banco(_salvo()))
    r = _put(banco, {"municipio": "Gurupi"}, base="0" * 64)
    assert r.status_code == 409 and "Nada foi sobrescrito" in r.json()["detail"] and banco.chamadas == []


def test_pedido_repetido_nao_grava_de_novo(ligado):
    banco = ligado(_Banco(_salvo()))
    r = _put(banco, {}, base="0" * 64)  # o banco já tem exatamente estes dados
    assert r.status_code == 200 and banco.chamadas == []


@pytest.mark.parametrize("motivo, codigo, trecho", [
    ("processo_despachado", 409, "já foi despachado"), ("taxa_cobrada", 409, "taxa"),
    ("mudou", 409, "Nada foi sobrescrito"), ("nao_encontrado", 404, "não encontrado")])
def test_recusas_do_banco_viram_aviso_claro(ligado, motivo, codigo, trecho):
    banco = ligado(_Banco(_salvo(), {"ok": False, "motivo": motivo}))
    r = _put(banco, {"municipio": "Gurupi"})
    assert r.status_code == codigo and trecho in r.json()["detail"]


def test_salvar_so_devolve_a_base_quando_ligado(monkeypatch):
    class _Insere:
        def insert(self, tabela, linhas):
            return [{**linhas, "id": PID}] if tabela == "projects" else []
    ctx = auth.AuthCtx(user={}, operador={"id": "op-1"}, token="t", client=None)
    monkeypatch.setitem(api.app.dependency_overrides, api._operador_se_salva, lambda: ctx)
    monkeypatch.setattr(db, "get_client", lambda: _Insere())
    monkeypatch.setattr(api.processos, "registrar_posse_do_criador", lambda *a: True)
    url = "/projects/evaluate?persist=true&persist_graph=true"
    monkeypatch.setenv("ATUALIZAR_PROJETO_ENABLED", "0")
    assert "atualizacao" not in cliente.post(url, json={"inputs": {"regime_tributario": "legado"}}).json()
    monkeypatch.delenv("ATUALIZAR_PROJETO_ENABLED")
    assert len(cliente.post(url, json={"inputs": {"regime_tributario": "legado"}}).json()["atualizacao"]["base"]) == 64


def test_versoes_exige_login():
    assert cliente.get(f"/projects/{PID}/versoes").status_code in (401, 503)


def test_restaurar_exige_login():
    r = cliente.post(f"/projects/{PID}/versoes/1/restaurar", json={"base": "0" * 64, "confirmar": True})
    assert r.status_code in (401, 503)


@pytest.mark.parametrize("papel, pode", [("leitor", False), ("operador", True)])
def test_so_operador_ve_o_botao_de_restaurar(monkeypatch, papel, pode):
    class _Lista(_Banco):
        def select(self, tabela, params=None):
            return [self.projeto] if tabela == "projects" else []
    ctx = auth.AuthCtx(user={}, operador={"papel": papel}, token="t", client=None)
    monkeypatch.setitem(api.app.dependency_overrides, auth.require_project("leitor"), lambda: ctx)
    monkeypatch.setattr(db, "get_service_role_client", lambda *a, **k: _Lista(_salvo()))
    assert cliente.get(f"/projects/{PID}/versoes").json()["pode_restaurar"] is pode


def test_lista_e_bloco_so_dizem_que_mudaram():
    antes, depois = {"uf": "TO", "itens_investimento": [1]}, {"uf": "TO", "itens_investimento": [2]}
    assert api._mudancas(antes, depois) == [
        {"campo": "itens investimento", "antes": None, "depois": None, "detalhado": False}]


def test_projeto_com_historico_nao_e_apagado(monkeypatch):
    class _Recusa(_Banco):
        def delete(self, tabela, params=None):
            pedido = httpx.Request("DELETE", "http://x")
            raise httpx.HTTPStatusError("409", request=pedido, response=httpx.Response(
                409, request=pedido, text='{"code":"23503","message":"... on table \\"projects_versoes\\""}'))
    monkeypatch.setitem(api.app.dependency_overrides, auth.require_role("supervisor"), lambda: None)
    monkeypatch.setattr(db, "get_client", lambda: _Recusa(_salvo()))
    r = cliente.delete(f"/projects/{PID}")
    assert r.status_code == 409 and "versões anteriores" in r.json()["detail"]


def test_reabrir_e_listar_exigem_login():
    assert cliente.get(f"/projects/{PID}/formulario").status_code in (401, 503)
    assert cliente.get("/projects").status_code in (401, 503)


@pytest.mark.parametrize("papel, pode", [("leitor", False), ("operador", True)])
def test_reabrir_devolve_o_guardado_sem_recalcular_nem_gravar(monkeypatch, papel, pode):
    guardado = {"indicadores_viabilidade": {"vpl_liquido_12aa_rs": 123.45}, "regime_tributario": {"escolhido": True}}
    projeto = {**_salvo(_respostas_coletadas={"x": 1}, socioambiental={"possui_car": True}, campo_que_nao_existe_mais=1),
               "razao_social": "SINTETICO", "updated_at": "2026-12-20T10:00:00Z", "calculated_kpis": guardado}
    banco = _Banco(projeto)
    ctx = auth.AuthCtx(user={}, operador={"papel": papel}, token="t", client=None)
    monkeypatch.setitem(api.app.dependency_overrides, auth.require_project("leitor"), lambda: ctx)
    monkeypatch.setattr(db, "get_service_role_client", lambda *a, **k: banco)
    monkeypatch.setattr(api, "_avaliar", lambda *a, **k: pytest.fail("reabrir não recalcula"))
    r = cliente.get(f"/projects/{PID}/formulario").json()
    assert r["resultado"] == guardado and r["regime_escolhido"] is True and r["pode_atualizar"] is pode
    assert r["base"] == api._digital(projeto["mvps_inputs"]) and banco.chamadas == []
    # Vai o que o cálculo aceita de volta; a coleta fica só no banco.
    assert not {"_respostas_coletadas", "campo_que_nao_existe_mais"} & set(r["inputs"])
    api._parse_inputs(r["inputs"])
    projeto["calculated_kpis"] = {}
    vazio = cliente.get(f"/projects/{PID}/formulario").json()
    assert vazio["resultado"] is None and vazio["regime_escolhido"] is False


def test_lista_usa_a_sessao_da_pessoa_e_limpa_a_busca(monkeypatch):
    """Quem decide o que aparece é a policy do banco, com a sessão dela, nunca a chave de serviço."""
    pedidos = []

    class _Sessao:
        def select(self, tabela, params=None):
            pedidos.append((tabela, params))
            return [{"id": PID, "razao_social": "SINTETICO", "municipio": "Palmas", "updated_at": "x", "vpl": 1.5}]
    ctx = auth.AuthCtx(user={}, operador={"papel": "leitor"}, token="t", client=_Sessao())
    monkeypatch.setitem(api.app.dependency_overrides, auth.require_role("leitor"), lambda: ctx)
    monkeypatch.setattr(db, "get_service_role_client", lambda *a, **k: pytest.fail("não usa a chave de serviço"))
    r = cliente.get("/projects", params={"busca": "Queijo*,id.eq.1)&Cia"}).json()
    assert r["projetos"] == [{"project_id": PID, "razao_social": "SINTETICO", "municipio": "Palmas", "atualizado_em": "x", "vpl_rs": 1.5}]
    assert pedidos[0][0] == "projects" and pedidos[0][1]["razao_social"] == "ilike.*Queijo  id.eq.1 &Cia*"
