"""Unidades de conservação federais. Nomes sintéticos; nenhuma ida à rede."""

import pytest

from scripts.fontes import icmbio
from src import fontes_oficiais


def resposta(*itens, total=None):
    padrao = {"cd_cnuc": "1", "nome_uc": "PARQUE NACIONAL DA SERRA", "uf": "BAHIA, TOCANTINS", "pl_manejo": "Sim",
              "municipio": "PALMAS (TO), FORMOSA DO RIO PRETO (BA), PIUM (TO)", "grupo": "Proteção Integral"}
    fs = [{"properties": {**padrao, **i}} for i in itens]
    return {"features": fs, "numberMatched": len(fs) if total is None else total}


def test_so_municipios_do_tocantins():
    d = fontes_oficiais.conferir(icmbio.montar(resposta({}, {"uf": "BAHIA", "municipio": "CORRENTE (PI)"})))
    assert set(d["municipios"]) == {"1721000", "1717503"}
    assert d["municipios"]["1721000"][0]["valor"] == "Parque Nacional da Serra (proteção integral, com plano de manejo)"


def test_espirito_santo_nao_e_tocantins():
    r = resposta({}, {"uf": "ESPÍRITO SANTO", "municipio": "VITÓRIA (ES)"})
    assert len(icmbio.montar(r)["municipios"]) == 2


def test_sem_plano_fala_so_da_base():
    d = icmbio.montar(resposta({"pl_manejo": "Não"}))
    assert "sem plano de manejo na base" in d["municipios"]["1721000"][0]["valor"]


@pytest.mark.parametrize("ruim", [
    resposta(), resposta({}, total=2), resposta({"municipio": "CIDADE INVENTADA (TO)"}),
    resposta({"municipio": None}), resposta({"uf": "BAHIA"}), resposta({"pl_manejo": None}),
])
def test_resposta_ruim_e_erro(ruim):
    with pytest.raises(ValueError):
        icmbio.montar(ruim)


def test_nao_le_embargo_nem_auto():
    assert icmbio.PEDIDO["typeNames"] == "ICMBio:limiteucsfederais_a"
