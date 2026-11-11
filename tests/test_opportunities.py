"""Testes do módulo de Oportunidades Municipais, Orçamentárias e Regulatórias."""

from fastapi.testclient import TestClient
import pytest

from src import opportunities
from src.api import app

client = TestClient(app)


def test_list_opportunities_all():
    items = opportunities.list_opportunities()
    assert len(items) >= 10
    assert any(o["id"] == "OPP-SEN-001" for o in items)
    assert any(o["id"] == "OPP-BASA-008" for o in items)
    assert any(o["id"] == "OPP-DOE-006" for o in items)


def test_list_opportunities_filters():
    # Filtro por categoria
    emendas = opportunities.list_opportunities(categoria="Emenda Parlamentar")
    assert len(emendas) >= 3
    assert all("Emenda Parlamentar" in o["categoria"] for o in emendas)

    # Filtro por regiao
    sul = opportunities.list_opportunities(regiao="Sul")
    assert len(sul) > 0
    assert any("Sul" in o["regioes"] for o in sul)

    # Filtro por busca
    finep = opportunities.list_opportunities(search="FINEP")
    assert len(finep) >= 1
    assert "FINEP" in finep[0]["fonte"] or "FINEP" in finep[0]["descricao"] or "FINEP" in finep[0]["orgao_concessor"]


def test_get_opportunities_for_municipality():
    palmas_opps = opportunities.get_opportunities_for_municipality("Palmas")
    assert len(palmas_opps) >= 4
    # Deve conter os incentivos estaduais (DOE) e FNO 2026
    titulos = [o["titulo"] for o in palmas_opps]
    assert any("PROSPERAR" in t for t in titulos)
    assert any("Linha FNO Agroindústria" in t for t in titulos)

    dianopolis_opps = opportunities.get_opportunities_for_municipality("Dianópolis")
    assert len(dianopolis_opps) >= 4
    titulos_dia = [o["titulo"] for o in dianopolis_opps]
    assert any("Agroindústria e Fruticultura no Sudeste" in t for t in titulos_dia)


def test_api_territorial_opportunities():
    response = client.get("/territorial/opportunities")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] >= 10
    assert "opportunities" in data

    # Teste com filtro
    resp_filtered = client.get("/territorial/opportunities?categoria=Incentivo")
    assert resp_filtered.status_code == 200
    assert resp_filtered.json()["total"] >= 2


def test_api_territorial_municipality_opportunities():
    response = client.get("/territorial/municipalities/Dianópolis/opportunities")
    assert response.status_code == 200
    data = response.json()
    assert data["municipio"]["nome"] == "Dianópolis"
    assert data["total_oportunidades"] >= 4
    assert len(data["oportunidades"]) == data["total_oportunidades"]

    # Inexistente
    resp_404 = client.get("/territorial/municipalities/MunicipioInexistente123/opportunities")
    assert resp_404.status_code == 404
