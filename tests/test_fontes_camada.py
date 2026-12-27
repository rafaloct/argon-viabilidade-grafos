"""Camada do mapa por fonte oficial: valor por município, faixas e fonte desligada."""

import pytest
from fastapi.testclient import TestClient

from src import fontes_oficiais as fo
from src.api import app

cliente = TestClient(app)
ROTA = "/territorial/fontes-oficiais/camadas/"


def test_desligada_nao_existe(monkeypatch):
    monkeypatch.delenv("FONTES_OFICIAIS", raising=False)
    assert cliente.get(ROTA + "ibama").status_code == 404


def test_queimadas_usa_o_ano_corrente(monkeypatch):
    monkeypatch.setenv("FONTES_OFICIAIS", "queimadas")
    d = cliente.get(ROTA + "queimadas").json()
    linhas = fo._ler(fo.PASTA / "queimadas.json")["municipios"]
    assert d["medida"] == linhas["1717503"][-1]["rotulo"]
    assert d["valores"]["1717503"] == linhas["1717503"][-1]["valor"]
    assert d["total"] == sum(d["valores"].values()) and d["nome"] == "INPE Queimadas" and d["base"]


@pytest.mark.parametrize("ident", ["ibama", "deter", "queimadas", "rfb", "incra"])
def test_faixas_cobrem_todos_sem_buraco(monkeypatch, ident):
    monkeypatch.setenv("FONTES_OFICIAIS", "todas")
    d = cliente.get(ROTA + ident).json()
    f = d["faixas"]
    assert 1 <= len(f) <= 4
    assert f[0]["de"] == min(d["valores"].values()) and f[-1]["ate"] == max(d["valores"].values())
    assert all(b["de"] == a["ate"] + 1 for a, b in zip(f, f[1:]))
    assert all(sum(x["de"] <= v <= x["ate"] for x in f) == 1 for v in d["valores"].values())


@pytest.mark.parametrize("ident", ["icmbio", "funai", "nao-existe", "1717503"])
def test_fonte_so_com_nomes_ou_desconhecida_nao_vira_camada(monkeypatch, ident):
    monkeypatch.setenv("FONTES_OFICIAIS", "todas")
    assert cliente.get(ROTA + ident).status_code == 404


def test_municipio_sem_registro_fica_fora_e_nao_vira_zero(monkeypatch):
    monkeypatch.setenv("FONTES_OFICIAIS", "incra")
    d = cliente.get(ROTA + "incra").json()
    assert len(d["valores"]) == 92 and 0 not in d["valores"].values()
    assert d["pode_haver_mais_nova"] is True


def test_valores_repetidos_nao_criam_faixa_vazia():
    assert fo._faixas([1, 1, 1, 1, 5]) == [{"de": 1, "ate": 1}, {"de": 2, "ate": 5}]
    assert fo._faixas([3]) == [{"de": 3, "ate": 3}]
