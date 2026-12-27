"""Assentamentos do INCRA por município. Dados sintéticos; nenhuma ida à rede."""

import pytest

from scripts.fontes import incra
from src import fontes_oficiais


def item(codigo="TO1", **extra):
    return {"attributes": {"cd_sipra": codigo, "municipio": "PALMAS", "area_hecta": "100.5",
                           "data_de_cr": "06/08/2013", **extra}}


def valores(d, ibge="1721000"):
    return [(x["rotulo"], x["valor"]) for x in d["municipios"][ibge]]


def test_repetido_conta_uma_vez():
    d = fontes_oficiais.conferir(incra.montar({"features": [item(), item(), item("TO2")]}))
    assert valores(d) == [("Assentamentos na base", 2), ("Área somada", 201.0)]
    assert d["base_antiga"] and "06/08/2013" in d["limite"]


def test_area_que_falta_nao_vira_zero():
    d = incra.montar({"features": [item(), item("TO2", area_hecta=None)]})
    assert valores(d)[1] == ("Área informada em 1 deles", 100.5)
    so_vazia = incra.montar({"features": [item(area_hecta=" ")]})
    assert valores(so_vazia) == [("Assentamentos na base", 1)]


def test_grafia_antiga_do_municipio():
    d = incra.montar({"features": [item(municipio="COUTO DE MAGALHAES")]})
    assert list(d["municipios"]) == ["1706001"]


@pytest.mark.parametrize("ruim", [
    {"features": []}, {"features": [item()], "exceededTransferLimit": True},
    {"features": [item(municipio="CIDADE INVENTADA")]}, {"features": [item(), item(area_hecta="7")]},
])
def test_resposta_ruim_e_erro(ruim):
    with pytest.raises(ValueError):
        incra.montar(ruim)


def test_nao_pede_familias():
    assert "famili" not in str(incra.PEDIDO)
