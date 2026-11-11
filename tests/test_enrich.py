"""Testes do enriquecimento por CNPJ (BrasilAPI) — sem rede real."""

import httpx
import pytest
from fastapi.testclient import TestClient

from src import enrich
from src.api import app

FAKE_CNPJ_PAYLOAD = {
    "cnpj": "12345678000190",
    "razao_social": "Fazenda Boa Vista LTDA",
    "municipio": "Araguaína",
    "uf": "to",
    "cnae_fiscal": 4711302,
    "cnae_fiscal_descricao": "Comércio varejista de mercadorias em geral",
}

CNPJ = "12.345.678/0001-90"
CNPJ_DIGITS = "12345678000190"


def _mock_client(payload=None, status=200):
    def handler(request):
        return httpx.Response(status, json=payload if payload is not None else FAKE_CNPJ_PAYLOAD)

    return httpx.Client(transport=httpx.MockTransport(handler))


@pytest.fixture()
def client():
    return TestClient(app)


def test_cnae_to_setor_ranges():
    assert enrich.cnae_to_setor("0101301") == "AGROPECUARIA"
    assert enrich.cnae_to_setor(1091101) == "INDUSTRIA"
    assert enrich.cnae_to_setor(3101200) == "INDUSTRIA"
    assert enrich.cnae_to_setor(4711302) == "COMERCIO"
    assert enrich.cnae_to_setor(6201501) == "SERVICOS"
    assert enrich.cnae_to_setor(8411600) == "SERVICOS"
    assert enrich.cnae_to_setor(None) == "SERVICOS"
    assert enrich.cnae_to_setor("abc") == "SERVICOS"


def test_enrich_from_cnpj_resolves_fields():
    res = enrich.enrich_from_cnpj(CNPJ, client=_mock_client())
    assert res["fonte"] == "brasilapi"
    assert res["resolved"]["cnpj_ou_cpf"] == CNPJ_DIGITS
    assert res["resolved"]["razao_social"] == "Fazenda Boa Vista LTDA"
    assert res["resolved"]["municipio"] == "Araguaína"
    assert res["resolved"]["uf"] == "TO"
    assert res["resolved"]["setor"] == "COMERCIO"
    assert res["cnae"]["codigo"] == 4711302
    assert res["cnae"]["setor_derivado"] == "COMERCIO"
    assert "produto_principal" in res["unresolved"]
    assert "coeficientes_insumos" in res["unresolved"]
    assert "cnpj_ou_cpf" not in res["unresolved"]


def test_enrich_from_cnpj_agro_setor():
    payload = dict(FAKE_CNPJ_PAYLOAD, cnae_fiscal="0151301")
    res = enrich.enrich_from_cnpj(CNPJ_DIGITS, client=_mock_client(payload=payload))
    assert res["resolved"]["setor"] == "AGROPECUARIA"


def test_enrich_from_cnpj_http_error_raises():
    with pytest.raises(httpx.HTTPError):
        enrich.enrich_from_cnpj(CNPJ_DIGITS, client=_mock_client(status=404))


def test_enrich_from_cnpj_invalid():
    with pytest.raises(ValueError):
        enrich.enrich_from_cnpj("123", client=_mock_client())


def test_enrich_endpoint_success(client, monkeypatch):
    monkeypatch.setattr(
        "src.enrich.enrich_from_cnpj",
        lambda digits: {
            "resolved": {"razao_social": "X", "uf": "TO", "setor": "INDUSTRIA"},
            "unresolved": ["produto_principal"],
            "fonte": "brasilapi",
            "cnae": {"codigo": 1},
        },
    )
    res = client.post("/projects/enrich", json={"cnpj_ou_cpf": CNPJ})
    assert res.status_code == 200
    body = res.json()
    assert body["fonte"] == "brasilapi"
    assert body["resolved"]["uf"] == "TO"


def test_enrich_endpoint_setor_override(client, monkeypatch):
    monkeypatch.setattr(
        "src.enrich.enrich_from_cnpj",
        lambda digits: {"resolved": {"setor": "SERVICOS"}, "unresolved": [], "fonte": "brasilapi", "cnae": {}},
    )
    res = client.post(
        "/projects/enrich",
        json={"cnpj_ou_cpf": CNPJ_DIGITS, "setor_override": "agropecuaria"},
    )
    assert res.status_code == 200
    assert res.json()["resolved"]["setor"] == "AGROPECUARIA"


def test_enrich_endpoint_cpf_422(client):
    res = client.post("/projects/enrich", json={"cnpj_ou_cpf": "123.456.789-01"})
    assert res.status_code == 422
    assert "CPF" in res.json()["detail"]


def test_enrich_endpoint_bad_cnpj_422(client):
    res = client.post("/projects/enrich", json={"cnpj_ou_cpf": "12345"})
    assert res.status_code == 422


def test_enrich_endpoint_brasilapi_failure_502(client, monkeypatch):
    def boom(digits):
        raise httpx.HTTPError("brasilapi fora do ar")

    monkeypatch.setattr("src.enrich.enrich_from_cnpj", boom)
    res = client.post("/projects/enrich", json={"cnpj_ou_cpf": CNPJ_DIGITS})
    assert res.status_code == 502
