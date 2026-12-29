"""Testes da API FastAPI (TestClient, sem rede)."""

import pytest
from fastapi.testclient import TestClient

from src import __version__
from src.api import app
from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs


@pytest.fixture(autouse=True)
def _no_supabase_key(monkeypatch):
    monkeypatch.delenv("SUPABASE_KEY", raising=False)


@pytest.fixture()
def client():
    return TestClient(app)


def test_index(client):
    res = client.get("/")
    assert res.status_code == 200
    assert "— Argon Viabilidade</span></h1>" in res.text


def test_health(client):
    res = client.get("/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["version"] == __version__
    assert body["db_configured"] is False


def test_vectors_fallback(client):
    res = client.get("/vectors/tocantins-2045")
    assert res.status_code == 200
    body = res.json()
    assert body["source"] == "fallback"
    assert len(body["vectors"]) == 3


def test_evaluate_defaults_match_engine(client):
    res = client.post("/projects/evaluate", json={})
    assert res.status_code == 200
    expected = FinancialViabilityDAG(MinimumViableProjectInputs()).evaluate()
    body = res.json()
    # UX-4: campo aditivo — o estado do DAG (nós-raiz pendentes) viaja na
    # resposta do evaluate para o coach contextual e canais de coleta.
    missing = body.pop("missing_human_nodes")
    # Também aditivo: descreve premissas e método, sem mexer em valor.
    assert set(body.pop("transparencia")) == {"premissas", "metodo"}
    # Só informa o limite do FNO.
    assert body.pop("giro_fno")["acima_do_teto"] is False
    # Sem regime no pedido, o cálculo diz que ninguém escolheu.
    assert body.pop("regime_tributario")["escolhido"] is False
    assert body == expected
    assert {m["node_id"] for m in missing} == {
        "cnpj_ou_cpf", "produto_principal", "capacidade_instalada_anual_kg",
        "preco_venda_principal_kg", "coeficientes_insumos", "orcamento_capex",
        "quadro_pessoal",
    }


def test_evaluate_go_fco(client):
    res = client.post("/projects/evaluate", json={"inputs": {"uf": "GO"}})
    assert res.status_code == 200
    assert res.json()["enquadramento_e_financiadores"]["fundo_constitucional_competente"] == "FCO"


def test_evaluate_unknown_key_422(client):
    res = client.post("/projects/evaluate", json={"inputs": {"campo_inexistente": 1}})
    assert res.status_code == 422


def test_evaluate_wrong_type_422(client):
    res = client.post("/projects/evaluate", json={"inputs": {"capacidade_instalada_anual_kg": "abc"}})
    assert res.status_code == 422


def test_evaluate_curva_len_3_422(client):
    res = client.post(
        "/projects/evaluate",
        json={"inputs": {"curva_ocupacao_capacidade": [0.5, 0.6, 0.7]}},
    )
    assert res.status_code == 422


def test_evaluate_persist_without_key_503(client):
    res = client.post("/projects/evaluate?persist=true", json={})
    assert res.status_code == 503


def test_evaluate_persist_with_fake_client(client, auth_ok, monkeypatch):
    recorded = {}

    class _FakeClient:
        def insert(self, table, rows):
            recorded["table"] = table
            recorded["rows"] = rows
            return [{"id": "00000000-0000-0000-0000-000000000001"}]

    monkeypatch.setattr("src.db.get_client", lambda: _FakeClient())
    res = client.post("/projects/evaluate?persist=true", json={"inputs": {"uf": "GO", "regime_tributario": "legado"}})
    assert res.status_code == 200
    assert res.json()["project_id"] == "00000000-0000-0000-0000-000000000001"
    assert recorded["table"] == "projects"
    row = recorded["rows"][0] if isinstance(recorded["rows"], list) else recorded["rows"]
    assert row["uf"] == "GO"
    assert row["fundo_competente"] == "FCO"
    assert row["status"] == "EVALUATED"


def test_missing_inputs_endpoint(client):
    res = client.post("/projects/missing-inputs", json={})
    assert res.status_code == 200
    body = res.json()
    assert len(body["missing"]) == 7
    assert body["complete"] is False

    full = {
        "cnpj_ou_cpf": "x",
        "produto_principal": "x",
        "capacidade_instalada_anual_kg": 1,
        "preco_venda_principal_kg": 1,
        "coeficientes_insumos": {},
        "orcamento_capex": "x",
        "quadro_pessoal": "x",
    }
    body = client.post("/projects/missing-inputs", json=full).json()
    assert [m["node_id"] for m in body["missing"]] == ["coeficientes_insumos"]
    assert body["complete"] is False


def _jwt(role):
    import base64, json
    def b64(d):
        return base64.urlsafe_b64encode(json.dumps(d).encode()).rstrip(b"=").decode()
    return f"{b64({'alg':'HS256'})}.{b64({'role':role,'ref':'x','exp':9999999999})}.sig"


def test_config_public_expoem_anon(client, monkeypatch):
    monkeypatch.setenv("SUPABASE_KEY", _jwt("anon"))
    body = client.get("/config/public").json()
    assert body["supabase_anon_key"].split(".")[1]


def test_config_public_nao_vaza_service_role(client, monkeypatch):
    """Se a env apontar uma chave não-anon (service_role por engano),
    o endpoint não a expõe — retorna vazio."""
    monkeypatch.setenv("SUPABASE_KEY", _jwt("service_role"))
    monkeypatch.delenv("SUPABASE_ANON_KEY", raising=False)
    body = client.get("/config/public").json()
    assert body["supabase_anon_key"] == ""


def test_config_public_anon_key_dedicada(client, monkeypatch):
    """SUPABASE_ANON_KEY tem precedência sobre SUPABASE_KEY."""
    monkeypatch.setenv("SUPABASE_KEY", _jwt("service_role"))
    monkeypatch.setenv("SUPABASE_ANON_KEY", _jwt("anon"))
    body = client.get("/config/public").json()
    assert body["supabase_anon_key"].split(".")[1]


@pytest.mark.parametrize("valor", [
    "sb_secret_abcdefghijklmnopqrstuvwxyz0123456789",
    "chave-opaca-desconhecida",
    "a.b",
    "a.b.c.d",
])
def test_config_public_nega_por_padrao_formato_nao_reconhecido(client, monkeypatch, valor):
    """AUD-CONF-01: fail-closed — só JWT role=anon ou sb_publishable_* é exposto."""
    monkeypatch.setenv("SUPABASE_KEY", valor)
    monkeypatch.delenv("SUPABASE_ANON_KEY", raising=False)
    assert client.get("/config/public").json()["supabase_anon_key"] == ""


def test_config_public_expoe_sb_publishable(client, monkeypatch):
    chave = "sb_publishable_abcdefghijklmnopqrstuvwxyz0123456789"
    monkeypatch.setenv("SUPABASE_ANON_KEY", chave)
    assert client.get("/config/public").json()["supabase_anon_key"] == chave
