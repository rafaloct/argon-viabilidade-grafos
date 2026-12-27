"""Testes da Oficina de Projetos — classificador E1 e endpoints de intake."""

import pytest
from fastapi.testclient import TestClient

from src import proposals
from src.api import app


class FakeSupabase:
    def __init__(self):
        self.calls = []

    def insert(self, table, rows):
        self.calls.append(("insert", table, rows))
        return [{"id": "prop-1"}]

    def select(self, table, params=None):
        self.calls.append(("select", table, params))
        return [{"id": "prop-1", "titulo": "Teste", "classificacao": {}}]

    def update(self, table, params=None, patch=None):
        self.calls.append(("update", table, patch))
        return []

    def delete(self, table, params=None):
        self.calls.append(("delete", table, params))
        return []


@pytest.fixture()
def client():
    return TestClient(app)


# ---------- classificador puro ----------

def test_classify_rural_to_fno():
    c = proposals.classify_proposal({
        "descricao": "investimento em irrigação e armazenamento de grãos",
        "uf": "TO", "municipio": "Palmas", "cnae": "0161000",
        "porte": "EPP", "cnpj_cpf": "12.345.678/0001-90",
    })
    assert c["setor"] == "RURAL"
    assert c["possui_cnpj"] is True
    assert c["linha_checklist"] == "fno_basa"
    nomes = [e["nome"] for e in c["editais_candidatos"]]
    assert any("FNO" in n for n in nomes)
    assert c["checklist"]["linha"] == "fno_basa"


def test_classify_edtech_sem_cnpj_garagem():
    c = proposals.classify_proposal({
        "titulo": "Tutor TDS - plataforma de educação digital",
        "descricao": "edtech com cursos, turmas e certificados",
        "uf": "TO",
    })
    assert c["possui_cnpj"] is False
    nomes = [e["nome"] for e in c["editais_candidatos"]]
    assert any("Garagem" in n for n in nomes)
    assert "cnpj_ou_cpf" in c["campos_faltantes_classificacao"]


def test_classify_amabio_exige_cnpj_e_escopo():
    c = proposals.classify_proposal({
        "descricao": "manejo de açaí e bioeconomia amazônica",
        "uf": "TO", "cnpj_cpf": "12345678000190",
        "receita_bruta_anual": 500000,
    })
    amabio = [e for e in c["editais_candidatos"] if e["nome"].startswith("AMABIO")]
    assert amabio and amabio[0]["score"] >= 85
    assert "constituição formal até 31/12/2025" in str(amabio[0].get("alertas"))


def test_classify_pronampe_me_epp():
    c = proposals.classify_proposal({
        "descricao": "capital de giro para comércio",
        "uf": "TO", "cnae": "4789001", "porte": "ME",
        "cnpj_cpf": "12345678000190",
    })
    nomes = [e["nome"] for e in c["editais_candidatos"]]
    assert any("Pronampe" in n for n in nomes)


def test_classify_campos_faltantes():
    c = proposals.classify_proposal({"titulo": "x"})
    falt = c["campos_faltantes_classificacao"]
    assert "municipio" in falt and "cnae" in falt and "cnpj_ou_cpf" in falt


def test_detect_tipo_keywords():
    assert proposals._detect_tipo("plano de manejo florestal", None) == "plano_manejo"
    assert proposals._detect_tipo("MVP do aplicativo", None) == "mvp"
    assert proposals._detect_tipo("qualquer coisa", "plano_negocios") == "plano_negocios"


# ---------- endpoints ----------

def test_intake_sem_login_401_e_nao_grava(client, monkeypatch):
    """Decisão Rafael 2026-12-25: /intake exige login de operador.

    Sem Authorization, 401 antes de qualquer insert (proposta carrega
    CNPJ/CPF; a tabela proposals passou a existir em produção com a
    migration 020, então a rota aberta gravaria de verdade)."""
    fake = FakeSupabase()
    monkeypatch.setattr("src.db.get_client", lambda: fake)
    resp = client.post("/intake", json={"titulo": "Proposta sem login"})
    assert resp.status_code == 401, resp.text
    assert fake.calls == []


def test_intake_ok(client, monkeypatch, auth_ok):
    fake = FakeSupabase()
    monkeypatch.setattr("src.db.get_client", lambda: fake)
    resp = client.post("/intake", json={
        "titulo": "Projeto de irrigação familiar",
        "descricao": "investimento em pivô central e armazenamento",
        "uf": "TO", "municipio": "Araguaína", "cnae": "0161000",
        "porte": "EPP", "cnpj_cpf": "12345678000190",
    })
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["proposal_id"] == "prop-1"
    assert data["documents_gerados"] > 0
    tables = [c[1] for c in fake.calls if c[0] == "insert"]
    assert "proposals" in tables and "proposal_documents" in tables


def test_intake_sem_client_503(client, monkeypatch, auth_ok):
    monkeypatch.setattr("src.db.get_client", lambda: None)
    resp = client.post("/intake", json={"titulo": "Teste sem banco"})
    assert resp.status_code == 503


def test_get_proposal_checklist(client, monkeypatch, auth_ok):
    fake = FakeSupabase()
    monkeypatch.setattr("src.db.get_client", lambda: fake)
    resp = client.get("/proposals/prop-1/checklist")
    assert resp.status_code == 200
    data = resp.json()
    assert "classificacao" in data and "editais_candidatos" in data


def test_get_proposal_404(client, monkeypatch, auth_ok):
    class Empty(FakeSupabase):
        def select(self, table, params=None):
            return []
    monkeypatch.setattr("src.db.get_client", lambda: Empty())
    resp = client.get("/proposals/none/checklist")
    assert resp.status_code == 404
