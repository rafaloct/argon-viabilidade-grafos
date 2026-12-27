"""Desembolsos do BNDES por município. Dados sintéticos; nenhuma ida à rede."""

import pytest

from scripts.fontes import bndes
from src import fontes_oficiais

CAB = '"ano";"mes";"uf";"municipio";"municipio_codigo";"desembolsos_reais"'
UF = ['"ano";"mes";"goias";"tocantins"', '2025;1;"9,0";"2,0"', '2026;9;"9,0";"1,5"']


def mensal(*linhas):
    return [CAB, *linhas]


BOM = ('2025;1;"TOCANTINS";"PALMAS";1721000;"2000000,0"', '2026;9;"TOCANTINS";"PALMAS";1721000;"1000000,5"',
       '2026;9;"TOCANTINS";"DIVERSOS";9999998;"499999,5"', '2026;9;"GOIAS";"PALMAS DE GOIAS";5215702;"9,0"')


def test_soma_por_ano_e_avisa_o_que_ficou_sem_municipio():
    d = fontes_oficiais.conferir(bndes.montar(mensal(*BOM), UF))
    assert [(x["rotulo"], x["valor"]) for x in d["municipios"]["1721000"]] == [
        ("Em 2026, até setembro", 1000000.5), ("Em 2025", 2000000.0), ("De 2021 a 2025", 2000000.0)]
    assert list(d["municipios"]) == ["1721000"]
    assert "R$ 0,5 milhões" in d["limite"] and d["base"] == "Até setembro de 2026"


def test_ano_sem_liberacao_nao_vira_linha_zero():
    d = bndes.montar(mensal(BOM[0], '2026;9;"TOCANTINS";"PIUM";1717503;"1500000,0"'), UF)
    assert [x["rotulo"] for x in d["municipios"]["1721000"]] == ["Em 2025", "De 2021 a 2025"]


@pytest.mark.parametrize("linhas", [
    BOM[:2],                                                        # cortado: não fecha com o total oficial
    (BOM[3],),                                                      # nada do Tocantins
    (*BOM, '2026;9;"TOCANTINS";"X";1799999;"0,0"'),                  # município desconhecido
    (*BOM, '2026;10;"TOCANTINS";"PALMAS";1721000;"0,0"'),            # total oficial mais velho
])
def test_arquivo_ruim_e_erro(linhas):
    with pytest.raises(ValueError):
        bndes.montar(mensal(*linhas), UF)


def test_coluna_que_mudou_e_erro():
    with pytest.raises(ValueError):
        bndes.montar(["ano;mes;valor", "2026;9;1"], UF)
