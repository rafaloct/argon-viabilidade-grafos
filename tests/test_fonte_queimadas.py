"""Focos de queimada por município. Dados sintéticos; nenhuma ida à rede."""

import io
import json
import zipfile
from collections import Counter

import pytest

from scripts.fontes import queimadas as Q
from src import fontes_oficiais

MES = "id,lat,lon,data_hora_gmt,satelite,municipio,estado,municipio_id\n"
ANO = "foco_id,lat,lon,data_pas,estado,municipio\n"


def mes(*linhas):
    return (MES + "".join(f"x,-10.1,-48.3,{d},{s},{m},{e},1\n" for d, s, m, e in linhas)).splitlines(True)


def test_conta_so_o_satelite_de_referencia_e_o_estado():
    c = Q.contar(mes(("2026-11-01 16:00:00", "AQUA_M-T", "PALMAS", "TOCANTINS"), ("2026-11-02 16:00:00", "AQUA_M-T", "PALMAS", "TOCANTINS"),
                     ("2026-11-02 16:00:00", "GOES-19", "PALMAS", "TOCANTINS"), ("2026-11-02 16:00:00", "AQUA_M-T", "BALSAS", "MARANHÃO")), "2026-11")
    assert c == {"1721000": 2}


def test_arquivo_do_ano_nao_tem_coluna_de_satelite():
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("tmp/focos.csv", ANO + "x,-7,-48,2025-09-01 16:52:00,TOCANTINS,ARAGUAÍNA\n")
    assert Q.contar(Q._linhas_zip(b.getvalue()), "2025") == {"1702109": 1}


@pytest.mark.parametrize("linhas,motivo", [
    (mes(), "vazio"), (mes(("2026-10-31 23:00:00", "AQUA_M-T", "PALMAS", "TOCANTINS")), "data fora"),
    (mes(("2026-11-01 16:00:00", "AQUA_M-T", "BALSAS", "MARANHÃO")), "nenhum foco"),
    (mes(("2026-11-01 16:00:00", "AQUA_M-T", "NÃO EXISTE", "TOCANTINS")), "desconhecido")])
def test_arquivo_ruim_e_erro(linhas, motivo):
    with pytest.raises(ValueError, match=motivo):
        Q.contar(linhas, "2026-11")


def test_contrato_periodo_e_nada_de_coordenada():
    d = fontes_oficiais.conferir(Q.montar(2025, Counter({"1721000": 9}), 11, Counter({"1721000": 4, "1702109": 1})))
    assert [(x["rotulo"], x["valor"]) for x in d["municipios"]["1721000"]] == [
        ("Focos em 2025", 9), ("Focos de janeiro a novembro de 2026", 4)]
    assert [x["valor"] for x in d["municipios"]["1702109"]] == [0, 1]
    assert d["base"] == "Janeiro de 2025 a novembro de 2026"
    assert not {"lat", "lon", "id", "frp"} & {k for v in d["municipios"].values() for x in v for k in x}


def test_ano_seguinte_com_um_mes():
    d = Q.montar(2025, Counter({"1721000": 1}), 1, Counter({"1721000": 1}))
    assert d["municipios"]["1721000"][1]["rotulo"] == "Focos de janeiro de 2026" and d["base"].endswith("a janeiro de 2026")


def test_arquivo_gravado_esta_no_contrato():
    d = json.loads((fontes_oficiais.PASTA / "queimadas.json").read_text("utf-8"))
    assert len(fontes_oficiais.conferir(d)["municipios"]) == 139
    assert all(len(v) == 2 and all(x["valor"] >= 0 for x in v) for v in d["municipios"].values())
