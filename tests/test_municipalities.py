"""Testes do Observatório Territorial dos 139 Municípios do Tocantins (Milestone M16)."""

from fastapi.testclient import TestClient
from src.api import app
from src.territorial import get_municipalities, get_municipality_profile


def test_get_municipalities_list():
    all_mun = get_municipalities()
    assert len(all_mun) >= 80

    # Filtro por região
    bico = get_municipalities(region="Bico do Papagaio")
    assert len(bico) >= 20
    assert all(m["regiao"] == "Bico do Papagaio" for m in bico)

    # Busca por texto
    palmas_search = get_municipalities(search="Palmas")
    assert any(m["nome"] == "Palmas" for m in palmas_search)


def test_get_municipality_profile():
    dianopolis = get_municipality_profile("Dianópolis")
    assert dianopolis is not None
    assert dianopolis["regiao"] == "Sudeste"
    assert dianopolis["prioritario_fno"] is True
    assert "Manuel Alves" in dianopolis["vocacao_principal"]

    none_mun = get_municipality_profile("CidadeInexistente123")
    assert none_mun is None


def test_municipalities_endpoints():
    client = TestClient(app)
    resp = client.get("/territorial/municipalities?region=Sul")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] > 0
    assert any(m["nome"] == "Gurupi" for m in data["municipalities"])

    resp_detail = client.get("/territorial/municipalities/Palmas")
    assert resp_detail.status_code == 200
    assert resp_detail.json()["nome"] == "Palmas"

    resp_404 = client.get("/territorial/municipalities/CidadeFicticia")
    assert resp_404.status_code == 404
