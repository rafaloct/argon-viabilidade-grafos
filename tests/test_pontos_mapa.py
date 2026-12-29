"""Pontos das fontes no mapa: proteção no dado, chave desligada e contas que fecham."""

import copy
import json

import pytest
from fastapi.testclient import TestClient

from scripts import pontos_mapa as gerar
from src import fontes_oficiais, pontos_mapa
from src.api import app

cliente = TestClient(app)
ROTA = "/territorial/pontos/1721000"
CAMADAS = {i: json.loads((pontos_mapa.PASTA / f"{i}.json").read_text(encoding="utf-8")) for i in pontos_mapa.ORDEM}


def _meio(ibge: str) -> tuple[float, float]:
    return gerar.meio(gerar.malha()[ibge])


def test_desligado_por_padrao(monkeypatch):
    monkeypatch.delenv("FONTES_PONTOS", raising=False)
    assert cliente.get(ROTA).json()["camadas"] == []


def test_liga_so_as_citadas_na_ordem_da_ficha(monkeypatch):
    monkeypatch.setenv("FONTES_PONTOS", "estacoes, deter")
    assert [c["id"] for c in cliente.get(ROTA).json()["camadas"]] == ["deter", "estacoes"]


def test_municipio_de_fora_e_404():
    assert cliente.get("/territorial/pontos/3550308").status_code == 404


@pytest.mark.parametrize("ident", pontos_mapa.ORDEM)
def test_arquivo_gravado_cumpre_o_contrato(ident):
    assert pontos_mapa.conferir(CAMADAS[ident])["id"] == ident


@pytest.mark.parametrize("ident", sorted(pontos_mapa.SENSIVEIS))
def test_sensivel_nunca_tem_nome_nem_lugar_exato(ident):
    d = CAMADAS[ident]
    itens = [i for m in d["municipios"].values() for i in m["itens"]]
    assert itens and all(set(i) == {"lon", "lat", "n"} and i["n"] >= 3 for i in itens)


@pytest.mark.parametrize("troca", [
    {"forma": "ponto"}, {"minimo": 1},
    {"municipios": {"1721000": {"total": 5, "itens": [{"lon": -48.31, "lat": -10.25, "n": 5}]}}},
    {"municipios": {"1721000": {"total": 5, "itens": [{"lon": -48.35, "lat": -10.25, "n": 2}]}}},
    {"municipios": {"1721000": {"total": 5, "itens": [{"lon": -48.35, "lat": -10.25, "n": 5, "nome": "X"}]}}},
    {"municipios": {"1721000": {"total": 1, "itens": [{"lon": -48.35, "lat": -10.25, "n": 5}]}}},
    {"municipios": {"3550308": {"total": 0, "itens": []}}},
])
def test_contrato_recusa_o_que_exporia_alguem(troca):
    d = {**copy.deepcopy(CAMADAS["embargos-ibama"]), **troca}
    with pytest.raises(ValueError):
        pontos_mapa.conferir(d)


def test_total_e_o_mesmo_da_ficha():
    """O mapa e a linha da fonte não podem dizer números diferentes do mesmo período."""
    for ident, ficha, linha in (("deter", "deter", 0), ("estacoes", "hidroweb", 0), ("queimadas", "queimadas", -1)):
        d = json.loads((fontes_oficiais.PASTA / f"{ficha}.json").read_text(encoding="utf-8"))["municipios"]
        assert {i: ls[linha]["valor"] for i, ls in d.items() if ls[linha]["valor"]} == \
               {i: m["total"] for i, m in CAMADAS[ident]["municipios"].items()}, ident


def test_quadro_guarda_o_centro_e_nao_o_ponto():
    x, y = gerar.quadro((-48.3179, -10.2849))
    assert (x, y) == (-48.35, -10.25)


def test_poucos_ou_fora_do_municipio_so_no_total():
    p, longe = _meio("1721000"), (-50.0, -6.0)
    m = gerar.em_quadros([("1721000", p)] * 3 + [("1721000", longe)] * 4 + [("1721000", None)], 3)["1721000"]
    assert m["total"] == 8 and [i["n"] for i in m["itens"]] == [3]
    assert gerar.em_quadros([("1721000", p)] * 2, 3)["1721000"] == {"total": 2, "itens": []}


def test_ponto_que_nao_cai_no_municipio_nao_e_desenhado():
    m = gerar.em_pontos([("1721000", _meio("1721000"), "Obra A", "Pontes"), ("1721000", (-50.0, -6.0), "Obra B", "Pontes")])
    assert m["1721000"]["total"] == 2 and [i["nome"] for i in m["1721000"]["itens"]] == ["Obra A"]


def test_so_ponto_vira_ponto():
    assert gerar.ponto_wkt("POINT (-48.3 -10.2)") == (-48.3, -10.2)
    assert gerar.ponto_wkt("LINESTRING (-48 -10, -49 -11)") is None and gerar.ponto_wkt(None) is None


def test_municipio_cortado_no_cadastro_da_ana():
    tabela = gerar.comum.municipios()
    assert gerar._cortado("PONTE ALTA DO TOCAN", tabela) == tabela["ponte alta do tocantins"]
    with pytest.raises(ValueError):
        gerar._cortado("PONTE", tabela)
