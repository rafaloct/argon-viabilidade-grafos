"""Embargos do IBAMA por município. Dados sintéticos; nenhuma ida à rede."""

import pytest

from scripts.fontes import ibama
from src import fontes_oficiais

DATA = {"features": [{"attributes": {"alterado": 1798119534000}}]}


def resposta(**extra):
    a = {"cod_municipio": 1721000, "total": 3, "com_area": 2, "area": 10.5, **extra}
    return {"features": [{"attributes": a}]}


def test_total_area_e_data():
    d = fontes_oficiais.conferir(ibama.montar(resposta(), DATA))
    assert [(x["rotulo"], x["valor"]) for x in d["municipios"]["1721000"]] == [
        ("Embargos no cadastro", 3), ("Área informada em 2 deles", 10.5)]
    assert d["base"] == "Base alterada até 24/12/2026"


def test_area_ausente_nao_vira_zero():
    d = ibama.montar(resposta(com_area=0, area=None), DATA)
    assert [x["rotulo"] for x in d["municipios"]["1721000"]] == ["Embargos no cadastro"]


@pytest.mark.parametrize("ruim", [{"features": []}, {**resposta(), "exceededTransferLimit": True},
                                  resposta(cod_municipio=3550308)])
def test_resposta_ruim_e_erro(ruim):
    with pytest.raises(ValueError):
        ibama.montar(ruim, DATA)


def test_nao_pede_dado_de_pessoa():
    pedido = str({**ibama.PEDIDO_MUNICIPIOS, **ibama.PEDIDO_DATA}).lower()
    assert "outfields" not in pedido
    for campo in ("nome", "cpf", "processo", "latitude", "longitude", "imovel"):
        assert campo not in pedido
