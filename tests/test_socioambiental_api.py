"""Testes dos endpoints /projects/socioambiental-pre-check (POST direto +
GET persistido).

POST recebe o payload do projeto no mesmo shape do evaluate
(``{"inputs": {...}}``) com o bloco opcional ``socioambiental`` de
autodeclaração dentro de ``inputs``; devolve o packet JSON ou o pré-check
em markdown (``?formato=md``). GET lê ``mvps_inputs`` da linha persistida
— Supabase fake no padrão de tests/test_credit_review_api.py
(monkeypatch em ``src.db.get_client``). O pré-check é determinístico e
nunca chama o motor financeiro; payload malformado degrada para o packet
honesto (pendente/nao_verificado) com HTTP 200 — nunca 500.
"""

import dataclasses

import pytest
from fastapi.testclient import TestClient

from src.api import app
from src.engine import MinimumViableProjectInputs
from src.socioambiental import DISCLAIMER_PRE_CHECK

pytestmark = pytest.mark.usefixtures("auth_ok")  # FIX-CONF-02: rotas de dossiê exigem sessão

PROJECT_ID = "11111111-2222-3333-4444-555555555555"
CNPJ_TESTE = "12.345.678/0001-90"

# Mesmos inputs-base do test_credit_review_api.py — identidade mínima do
# caso charque (produto agroindustrial → exige_provavel por keyword).
CHARQUE_INPUTS = {
    "razao_social": "Charque Teste",
    "municipio": "Palmas",
    "produto_principal": "Charque (kg)",
    "cnpj_ou_cpf": CNPJ_TESTE,
}

STATUS_VALIDOS = {"ok", "pendente", "atencao", "nao_verificado", "nao_se_aplica"}


@pytest.fixture()
def client():
    return TestClient(app)


class _FakeClient:
    """Supabase fake no padrão de tests/test_credit_review_api.py."""

    def __init__(self, row=None):
        self.row = row

    def select(self, table, params=None):
        if table == "projects" and self.row is not None:
            return [self.row]
        return []


def _row_persistido(mvps_extra=None):
    mvps = dataclasses.asdict(MinimumViableProjectInputs(**CHARQUE_INPUTS))
    if mvps_extra:
        mvps.update(mvps_extra)
    return {
        "id": PROJECT_ID,
        "mvps_inputs": mvps,
        "calculated_kpis": {},
    }


def _por_codigo(body):
    return {c["codigo"]: c for c in body["criterios"]}


def test_post_pre_check_json(client):
    res = client.post(
        "/projects/socioambiental-pre-check",
        json={
            "inputs": {
                **CHARQUE_INPUTS,
                "cnae_principal": "10.11-2",
                "socioambiental": {
                    "tipo_imovel": "rural",
                    "possui_car": True,
                    "car_numero": "TO-1234567",
                    "embargos_conhecidos": False,
                },
            }
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["disclaimer"] == DISCLAIMER_PRE_CHECK
    assert body["derivado_de"]["tipo_imovel"] == "rural"
    assert body["derivado_de"]["atividade_licenciamento"] == "exige_provavel"
    codigos = _por_codigo(body)
    assert codigos["CAR"]["status"] == "ok"
    assert "TO-1234567" in codigos["CAR"]["detalhe"]
    assert codigos["EMBARGOS"]["status"] == "ok"
    for c in body["criterios"]:
        assert c["status"] in STATUS_VALIDOS
        assert c["classe"] in ("restritivo", "condicional", "informativo")
        assert c["onde_verificar"]
        assert c["fonte_legal"]


def test_post_pre_check_markdown(client):
    res = client.post(
        "/projects/socioambiental-pre-check?formato=md",
        json={"inputs": CHARQUE_INPUTS},
    )
    assert res.status_code == 200
    assert res.headers["content-type"].startswith("text/markdown")
    assert "PRÉ-CHECK SOCIOAMBIENTAL" in res.text
    assert "não substitui a análise oficial" in res.text


def test_post_pre_check_sem_bloco_socioambiental(client):
    """Sem autodeclaração nada vira ``ok`` — degrada honesto."""
    res = client.post(
        "/projects/socioambiental-pre-check",
        json={"inputs": CHARQUE_INPUTS},
    )
    assert res.status_code == 200
    body = res.json()
    assert all(c["status"] != "ok" for c in body["criterios"])
    assert body["resumo"]["restritivos_abertos"] > 0
    codigos = _por_codigo(body)
    assert codigos["EMBARGOS"]["status"] == "nao_verificado"
    assert codigos["CAR"]["status"] == "pendente"  # tipo_imovel não declarado


def test_post_pre_check_payload_malformado(client):
    """Conteúdo malformado dentro de inputs → packet honesto, HTTP 200."""
    res = client.post(
        "/projects/socioambiental-pre-check",
        json={
            "inputs": {
                "socioambiental": "lixo-total",
                "cnae_principal": 99999,
                "produto_principal": None,
            }
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["disclaimer"] == DISCLAIMER_PRE_CHECK
    assert all(c["status"] != "ok" for c in body["criterios"])


def test_post_pre_check_inputs_nao_dict(client):
    """inputs que não é dict → packet honesto, HTTP 200 (nunca 500)."""
    res = client.post(
        "/projects/socioambiental-pre-check",
        json={"inputs": "payload-corrompido"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["disclaimer"] == DISCLAIMER_PRE_CHECK
    assert all(c["status"] != "ok" for c in body["criterios"])


def test_post_pre_check_body_vazio(client):
    """Body ausente → packet honesto com tudo pendente/nao_verificado."""
    res = client.post("/projects/socioambiental-pre-check")
    assert res.status_code == 200
    body = res.json()
    assert body["derivado_de"]["tipo_imovel"] == "nao_declarado"
    assert all(c["status"] != "ok" for c in body["criterios"])


def test_get_pre_check_persisted(client, monkeypatch):
    monkeypatch.setattr(
        "src.db.get_client",
        lambda: _FakeClient(
            _row_persistido(
                mvps_extra={
                    "socioambiental": {
                        "tipo_imovel": "urbano",
                        "embargos_conhecidos": False,
                    }
                }
            )
        ),
    )
    res = client.get(f"/projects/{PROJECT_ID}/socioambiental-pre-check")
    assert res.status_code == 200
    body = res.json()
    assert body["disclaimer"] == DISCLAIMER_PRE_CHECK
    assert body["derivado_de"]["tipo_imovel"] == "urbano"
    codigos = _por_codigo(body)
    # gating urbano: critérios de imóvel rural viram nao_se_aplica
    assert codigos["CAR"]["status"] == "nao_se_aplica"
    assert codigos["APP_RL"]["status"] == "nao_se_aplica"
    assert codigos["SOBREPOSICAO_TERRITORIAL"]["status"] == "nao_se_aplica"
    assert codigos["EMBARGOS"]["status"] == "ok"


def test_get_pre_check_persisted_sem_bloco(client, monkeypatch):
    """Projeto persistido sem bloco socioambiental → degrada honesto."""
    monkeypatch.setattr(
        "src.db.get_client", lambda: _FakeClient(_row_persistido())
    )
    res = client.get(f"/projects/{PROJECT_ID}/socioambiental-pre-check")
    assert res.status_code == 200
    body = res.json()
    assert all(c["status"] != "ok" for c in body["criterios"])


def test_get_pre_check_markdown(client, monkeypatch):
    monkeypatch.setattr(
        "src.db.get_client", lambda: _FakeClient(_row_persistido())
    )
    res = client.get(
        f"/projects/{PROJECT_ID}/socioambiental-pre-check?formato=md"
    )
    assert res.status_code == 200
    assert res.headers["content-type"].startswith("text/markdown")
    assert "PRÉ-CHECK SOCIOAMBIENTAL" in res.text
    assert "não substitui a análise oficial" in res.text


def test_get_pre_check_not_found(client, monkeypatch):
    monkeypatch.setattr("src.db.get_client", lambda: _FakeClient())
    res = client.get(f"/projects/{PROJECT_ID}/socioambiental-pre-check")
    assert res.status_code == 404


def test_get_pre_check_without_client_503(client, monkeypatch):
    monkeypatch.setattr("src.db.get_client", lambda: None)
    res = client.get(f"/projects/{PROJECT_ID}/socioambiental-pre-check")
    assert res.status_code == 503


class _FakeClientCaptura(_FakeClient):
    """Fake que captura a linha inserida no persist do evaluate."""

    def __init__(self):
        super().__init__()
        self.inseridos = []

    def insert(self, table, rows):
        self.inseridos.append((table, rows))
        return [{"id": PROJECT_ID}]


def test_parse_inputs_aceita_bloco_socioambiental():
    """Regressão do IMPORTANT da review T2: sem passthrough, qualquer
    endpoint com ``_parse_inputs`` rejeitava o bloco com 422."""
    from src.api import _parse_inputs

    inp = _parse_inputs({"socioambiental": {"tipo_imovel": "rural"},
                         "razao_social": "X"})
    assert inp.razao_social == "X"


def test_parse_inputs_ainda_rejeita_desconhecidos():
    """O passthrough é só para as chaves documentadas — campo desconhecido
    continua 422."""
    from src.api import _parse_inputs
    from fastapi import HTTPException

    with pytest.raises(HTTPException) as exc:
        _parse_inputs({"chave_inventada": 1})
    assert exc.value.status_code == 422


def test_evaluate_persist_reanexa_socioambiental(client, monkeypatch):
    """evaluate?persist=true deve gravar o bloco em mvps_inputs para que
    GET /projects/{id}/socioambiental-pre-check o encontre depois."""
    fake = _FakeClientCaptura()
    monkeypatch.setattr("src.db.get_client", lambda: fake)
    bloco = {"tipo_imovel": "rural", "possui_car": True}
    res = client.post(
        "/projects/evaluate?persist=true",
        json={"inputs": {"socioambiental": bloco, "regime_tributario": "legado"}},
    )
    assert res.status_code == 200
    linhas = [r for t, r in fake.inseridos if t == "projects"]
    assert linhas and linhas[0]["mvps_inputs"]["socioambiental"] == bloco


def test_evaluate_sem_bloco_nao_reanexa(client, monkeypatch):
    fake = _FakeClientCaptura()
    monkeypatch.setattr("src.db.get_client", lambda: fake)
    res = client.post("/projects/evaluate?persist=true", json={"inputs": {"regime_tributario": "legado"}})
    assert res.status_code == 200
    linhas = [r for t, r in fake.inseridos if t == "projects"]
    assert "socioambiental" not in linhas[0]["mvps_inputs"]


def test_export_pacote_reflete_autodeclaracao(client, monkeypatch):
    """Regressão: o endpoint do dossiê deve reanexar o bloco passthrough
    ao inp validado — sem isso o pré-check do ZIP degradava a pendente
    mesmo com autodeclaração persistida."""
    import io
    import zipfile

    row = _row_persistido({"socioambiental": {
        "tipo_imovel": "rural", "possui_car": True,
        "car_numero": "TO-1234567-ABCDEF"}})
    row["calculated_kpis"] = {"enquadramento_e_financiadores": {
        "enquadramento_societario_tributario": "ME",
        "fundo_constitucional_competente": "FNO"}}
    fake = _FakeClient(row=row)
    monkeypatch.setattr("src.db.get_client", lambda: fake)
    res = client.get(f"/projects/{PROJECT_ID}/export/pacote")
    assert res.status_code == 200
    nomes = zipfile.ZipFile(io.BytesIO(res.content)).namelist()
    membro = "04_LICENCIAMENTO/Pre_Check_Socioambiental.md"
    assert membro in nomes
    conteudo = zipfile.ZipFile(io.BytesIO(res.content)).read(membro).decode("utf-8")
    assert "TO-1234567-ABCDEF" in conteudo
