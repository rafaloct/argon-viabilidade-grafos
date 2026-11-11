"""Testes unitários para o módulo sheet_sections e endpoints K-Dense."""

from fastapi.testclient import TestClient
import pytest

from src.api import app
from src.sheet_sections import (
    get_anchor_cells_map,
    get_section_by_cell,
    get_section_by_id,
    list_sheet_sections,
)

client = TestClient(app)


def test_list_sheet_sections():
    sections = list_sheet_sections()
    assert len(sections) == 14
    for idx, s in enumerate(sections, 1):
        assert s.numero == idx
        assert s.id.startswith("sec_")
        assert s.titulo
        assert s.nome_aba_virtual
        assert s.descricao
        assert len(s.celulas_ancora) >= 1
        assert s.explicacao_didatica


def test_get_section_by_id():
    sec_d3 = get_section_by_id("sec_04_moveis_utensilios_d3")
    assert sec_d3 is not None
    assert sec_d3.numero == 4
    assert "D3" in sec_d3.celulas_ancora

    sec_none = get_section_by_id("sec_inexistente")
    assert sec_none is None


def test_get_section_by_cell():
    # Link D3 para Móveis
    sec_d3 = get_section_by_cell("D3")
    assert sec_d3 is not None
    assert sec_d3.id == "sec_04_moveis_utensilios_d3"

    # Link FC14 para Estoque de MP
    sec_fc14 = get_section_by_cell("FC14")
    assert sec_fc14 is not None
    assert sec_fc14.id == "sec_06_custos_mp_fc14"

    # Link GV9 para Amortização / Serviço da dívida
    sec_gv9 = get_section_by_cell("GV9")
    assert sec_gv9 is not None
    assert sec_gv9.id == "sec_05_financiamento_fomento_gv9"

    # Link HU12 para Ponto de Equilíbrio Financeiro
    sec_hu12 = get_section_by_cell("HU12")
    assert sec_hu12 is not None
    assert sec_hu12.id == "sec_11_peo_pef_hu12"

    # Célula não mapeada
    assert get_section_by_cell("ZZ999") is None


def test_get_anchor_cells_map():
    anchors = get_anchor_cells_map()
    assert "D3" in anchors
    assert "FC14" in anchors
    assert "GV9" in anchors
    assert "GX9" in anchors
    assert "HU12" in anchors
    assert "GR3" in anchors

    assert anchors["D3"]["secao_id"] == "sec_04_moveis_utensilios_d3"
    assert "Anomalia 1" in anchors["GV9"]["status"]
    assert "Anomalia 3" in anchors["FC14"]["status"]
    assert "Anomalia 4" in anchors["HU12"]["status"]


def test_api_get_sheet_sections():
    resp = client.get("/sheet-sections")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_secoes"] == 14
    assert len(data["secoes"]) == 14
    assert "celulas_ancora" in data
    assert "D3" in data["celulas_ancora"]
    assert "K-Dense AI" in data["padrao_arquitetural"]


def test_api_get_sheet_section_detail():
    resp = client.get("/sheet-sections/sec_04_moveis_utensilios_d3")
    assert resp.status_code == 200
    data = resp.json()
    assert data["id"] == "sec_04_moveis_utensilios_d3"
    assert data["numero"] == 4
    assert "D3" in data["celulas_ancora"]

    resp_404 = client.get("/sheet-sections/sec_inexistente")
    assert resp_404.status_code == 404
