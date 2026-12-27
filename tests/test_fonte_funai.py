"""Terras indígenas por município. Nomes sintéticos; nenhuma ida à rede."""

import pytest

from scripts.fontes import funai
from src import fontes_oficiais


def terra(codigo=1, **extra):
    return {"attributes": {"terrai_cod": codigo, "terrai_nom": f"Terra {'_AB'[codigo]}", "municipio_": "Palmas,Pium",
                           "uf_sigla": "TO", "fase_ti": "Regularizada", "data_atual": "13/12/2021", **extra}}


def test_nome_e_fase_em_cada_municipio():
    d = fontes_oficiais.conferir(funai.montar({"features": [terra(2, data_atual="07/04/2022"), terra(1)]}))
    assert set(d["municipios"]) == {"1721000", "1717503"}
    assert d["municipios"]["1721000"][0]["valor"] == "Terra A (regularizada); Terra B (regularizada)"
    assert d["base"] == "Registros de 12/2021 a 04/2022" and d["intermediario"]


def test_municipio_do_estado_vizinho_sai():
    d = funai.montar({"features": [terra(uf_sigla="TO,PA", municipio_="Palmas,Santa Maria das Barreiras")]})
    assert list(d["municipios"]) == ["1721000"]


def test_data_vazia_nao_derruba():
    d = funai.montar({"features": [terra(1), terra(2, data_atual=" ")]})
    assert d["base"] == "Registros de 12/2021 a 12/2021"


@pytest.mark.parametrize("ruim", [
    {"features": []}, {"features": [terra()], "exceededTransferLimit": True},
    {"features": [terra(municipio_="Cidade Inventada")]}, {"features": [terra(municipio_="")]},
    {"features": [terra(fase_ti=None)]}, {"features": [terra(uf_sigla="TO,PA", municipio_="Marabá")]},
])
def test_resposta_ruim_e_erro(ruim):
    with pytest.raises(ValueError):
        funai.montar(ruim)


def test_nao_pede_povo_nem_aldeia():
    for campo in ("etnia", "aldeia", "popula"):
        assert campo not in str(funai.PEDIDO).lower()
