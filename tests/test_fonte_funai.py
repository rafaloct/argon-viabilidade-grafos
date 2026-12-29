"""Terras indígenas por município. Nomes sintéticos; nenhuma ida à rede."""

import io
import zipfile

import pytest

from scripts.fontes import funai
from src import fontes_oficiais


def terra(codigo="1", **extra):
    return {"terrai_codigo": codigo, "terrai_nome": f"Terra {'_AB'[int(codigo)]}", "municipio_nome": "Palmas,Pium",
            "uf_sigla": "TO", "fase_ti": "Regularizada", "data_atualizacao": "13/12/2021", **extra}


def ods(cabecalho, *linhas):
    def celula(v):
        return f"<table:table-cell><text:p>{v}</text:p></table:table-cell>" if v else '<table:table-cell table:number-columns-repeated="1"/>'
    corpo = "".join("<table:table-row>" + "".join(map(celula, r)) + "</table:table-row>" for r in (cabecalho, *linhas))
    xml = ('<office:document-content xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
           'xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0" xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0">'
           f'<table:table>{corpo}<table:table-row table:number-rows-repeated="1000"><table:table-cell '
           'table:number-columns-repeated="16000"/></table:table-row></table:table></office:document-content>')
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("content.xml", xml)
    return b.getvalue()


def test_nome_e_fase_em_cada_municipio():
    d = fontes_oficiais.conferir(funai.montar([terra("2", data_atualizacao="07/04/2026"), terra()]))
    assert set(d["municipios"]) == {"1721000", "1717503"}
    assert d["municipios"]["1721000"][0]["valor"] == "Terra A (regularizada); Terra B (regularizada)"
    assert d["base"] == "Registros atualizados de 12/2021 a 04/2026"
    assert not d["intermediario"] and not d.get("base_antiga")


def test_municipios_separados_por_e():
    d = funai.montar([terra(municipio_nome="Palmas e Pium e São Bento do Tocantins")])
    assert set(d["municipios"]) == {"1721000", "1717503", "1720101"}


def test_reserva_em_andamento_sai_por_extenso():
    d = funai.montar([terra(fase_ti="Encaminhada RI")])
    assert d["municipios"]["1721000"][0]["valor"] == "Terra A (encaminhada como reserva indígena)"


def test_terra_de_outro_estado_nao_entra_e_municipio_vizinho_sai():
    d = funai.montar([terra(uf_sigla="PA,TO", municipio_nome="Palmas,Santa Maria das Barreiras"),
                      terra("2", uf_sigla="PA", municipio_nome="Marabá")])
    assert list(d["municipios"]) == ["1721000"] and "Terra B" not in str(d)


def test_data_vazia_nao_derruba():
    assert funai.montar([terra(), terra("2", data_atualizacao="")])["base"].endswith("12/2021 a 12/2021")


@pytest.mark.parametrize("ruim", [
    [], [terra(uf_sigla="PA")], [terra(municipio_nome="Cidade Inventada")], [terra(municipio_nome="")],
    [terra(fase_ti="")], [terra(uf_sigla="TO,PA", municipio_nome="Marabá")], [terra(data_atualizacao="")],
])
def test_linha_ruim_e_erro(ruim):
    with pytest.raises(ValueError):
        funai.montar(ruim)


def test_planilha_le_so_as_colunas_do_contrato():
    t = {**terra(), "etnia_nome": "Povo Sintético"}
    assert funai.ler_ods(ods(list(t), list(t.values()))) == [terra()]


@pytest.mark.parametrize("corpo", [b"<html>fora do ar</html>", ods(["gid", "terrai_nome"], ["1", "Terra A"])])
def test_resposta_que_nao_e_a_planilha_e_erro(corpo):
    with pytest.raises(ValueError):
        funai.ler_ods(corpo)


def test_arquivo_gravado_tem_as_terras_da_planilha():
    d = fontes_oficiais.conferir(__import__("json").loads((fontes_oficiais.PASTA / "funai.json").read_text(encoding="utf-8")))
    assert "Crim Patehi (encaminhada como reserva indígena)" in d["municipios"]["1711902"][0]["valor"]
