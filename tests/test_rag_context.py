"""UX-5 — contexto de projeto por telefone para o bot RAG (Camada B).

Cobre ``src/rag_context.py`` e o endpoint ``GET /projects/context-by-phone``:
lookup por ``_meta.phone``, ausência de PII no contexto, gate X-Collect-Token
e comportamento 503/422/404-virtual.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from src import rag_context
from src.api import app

client = TestClient(app)


PROJ = {
    "id": "11111111-2222-3333-4444-555555555555",
    "cnpj_cpf": "12.345.678/0001-90",
    "razao_social": "Queijos do Cerrado ME",
    "municipio": "Palmas",
    "uf": "TO",
    "setor": "Agroindústria",
    "porte_enquadrado": "Microempresa (ME)",
    "fundo_competente": "FNO",
    "status": "EVALUATED",
    "missing_human_nodes": [
        {"node_id": "orcamento_capex", "pergunta_ao_usuario": "qual o orçamento?"},
        {"node_id": "quadro_pessoal", "pergunta_ao_usuario": "quantos empregados?"},
    ],
}


class _FakeClient:
    def __init__(self, rows=None, recorder=None):
        self._rows = rows if rows is not None else []
        self.recorder = recorder if recorder is not None else {}

    def select(self, table, params=None):
        self.recorder["table"] = table
        self.recorder["params"] = params
        return list(self._rows)


@pytest.fixture(autouse=True)
def _no_token(monkeypatch):
    monkeypatch.delenv("COLLECT_RESPONSE_TOKEN", raising=False)


# ---------------------------------------------------------------------------
# unidade: normalização e busca
# ---------------------------------------------------------------------------


def test_normalizar_telefone():
    assert rag_context.normalizar_telefone("+55 (63) 9 8450-5563") == "5563984505563"
    assert rag_context.normalizar_telefone("556384505563@s.whatsapp.net") == "556384505563"
    assert rag_context.normalizar_telefone("") == ""


def test_params_busca_phone_jsonb_path():
    params = rag_context.params_busca_por_telefone("+55 63 98450-5563")
    assert params["mvps_inputs->_respostas_coletadas->_meta->>phone"] == "eq.5563984505563"
    assert params["order"] == "created_at.desc"
    assert params["limit"] == "1"
    assert "missing_human_nodes" in params["select"]


def test_params_busca_phone_curto_recusa():
    assert rag_context.params_busca_por_telefone("12345") is None
    assert rag_context.params_busca_por_telefone("") is None


# ---------------------------------------------------------------------------
# unidade: build_project_context (contrato LGPD — sem PII)
# ---------------------------------------------------------------------------


def test_contexto_completo_com_pendencias():
    ctx = rag_context.build_project_context(PROJ)
    assert ctx["project_id"] == PROJ["id"]
    assert "Palmas" in ctx["contexto"]
    assert "TO" in ctx["contexto"]
    assert "FNO" in ctx["contexto"]
    assert "orçamento" in ctx["contexto"].lower()
    assert len(ctx["pendencias"]) == 2
    assert ctx["proximo_passo"].startswith("pedir")


def test_contexto_sem_pii():
    ctx = rag_context.build_project_context(PROJ)
    blob = ctx["contexto"] + ctx["proximo_passo"] + " ".join(ctx["pendencias"])
    assert "12.345.678" not in blob
    assert "Queijos do Cerrado" not in blob
    assert "cnpj" not in ctx["contexto"].lower()


def test_contexto_sem_pendencias_vai_para_revisao():
    proj = {**PROJ, "missing_human_nodes": []}
    ctx = rag_context.build_project_context(proj)
    assert ctx["pendencias"] == []
    assert "revisão" in ctx["proximo_passo"]
    assert "dados completos" in ctx["contexto"]


def test_contexto_projeto_minimo():
    ctx = rag_context.build_project_context({"id": "x"})
    assert "sem localização" in ctx["contexto"]
    assert ctx["project_id"] == "x"


def test_pendencias_formato_node_id_legado():
    proj = {**PROJ, "missing_human_nodes": ["orcamento_capex"]}
    titulos = rag_context.pendencias_do_projeto(proj)
    assert titulos == ["Orçamento de investimentos (CAPEX)"] or "orçamento" in titulos[0].lower()


# ---------------------------------------------------------------------------
# endpoint GET /projects/context-by-phone
# ---------------------------------------------------------------------------


def test_endpoint_503_sem_client(monkeypatch):
    monkeypatch.setattr("src.db.get_client", lambda: None)
    res = client.get("/projects/context-by-phone?phone=556384505563")
    assert res.status_code == 503


def test_endpoint_422_phone_curto(monkeypatch):
    monkeypatch.setattr("src.db.get_client", lambda: _FakeClient())
    res = client.get("/projects/context-by-phone?phone=123")
    assert res.status_code == 422


def test_endpoint_403_com_token_configurado(monkeypatch):
    monkeypatch.setenv("COLLECT_RESPONSE_TOKEN", "tok-secreto")
    monkeypatch.setattr("src.db.get_client", lambda: _FakeClient())
    res = client.get("/projects/context-by-phone?phone=556384505563")
    assert res.status_code == 403
    res2 = client.get(
        "/projects/context-by-phone?phone=556384505563",
        headers={"X-Collect-Token": "tok-secreto"},
    )
    assert res2.status_code == 200


def test_endpoint_found_com_contexto(monkeypatch):
    rec = {}
    monkeypatch.setattr("src.db.get_client", lambda: _FakeClient([PROJ], rec))
    res = client.get("/projects/context-by-phone?phone=%2B55%2063%2098450-5563")
    assert res.status_code == 200
    body = res.json()
    assert body["found"] is True
    assert body["project_id"] == PROJ["id"]
    assert "Palmas" in body["contexto"]
    assert rec["table"] == "projects"
    assert rec["params"]["mvps_inputs->_respostas_coletadas->_meta->>phone"] == "eq.5563984505563"


def test_endpoint_not_found(monkeypatch):
    monkeypatch.setattr("src.db.get_client", lambda: _FakeClient([]))
    res = client.get("/projects/context-by-phone?phone=556300000000")
    assert res.status_code == 200
    assert res.json()["found"] is False


def test_endpoint_por_project_id(monkeypatch):
    rec = {}
    monkeypatch.setattr("src.db.get_client", lambda: _FakeClient([PROJ], rec))
    res = client.get(f"/projects/context-by-phone?project_id={PROJ['id']}")
    assert res.status_code == 200
    assert res.json()["found"] is True
    assert rec["params"]["id"] == f"eq.{PROJ['id']}"


def test_endpoint_erro_supabase_502(monkeypatch):
    class _BoomClient:
        def select(self, table, params=None):
            import httpx

            raise httpx.HTTPError("down")

    monkeypatch.setattr("src.db.get_client", lambda: _BoomClient())
    res = client.get("/projects/context-by-phone?phone=556384505563")
    assert res.status_code == 502
