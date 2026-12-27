"""Rota única da ficha: mesmas respostas das rotas próprias, e uma fonte não derruba a outra."""

import threading
import time

import pytest
from fastapi.testclient import TestClient

from src import ficha_unica
from src.api import app

cliente = TestClient(app)
ROTA = "/territorial/municipalities/Palmas"
CREDITO = {"municipio": "Palmas", "disponivel": True, "total_credito_rural_rs": 10.0}


@pytest.fixture(autouse=True)
def sem_rede(monkeypatch):
    monkeypatch.setattr(ficha_unica.fomento_sources, "get_credito_rural_municipio", lambda *a, **k: dict(CREDITO))
    monkeypatch.delenv("CONAB_REFERENCIAS_ATIVA", raising=False)


def test_junta_o_mesmo_que_as_rotas_proprias():
    d = cliente.get(f"{ROTA}/ficha").json()
    assert d["municipio"] == cliente.get(ROTA).json()
    assert d["secoes"]["conab"] == {"estado": "desligada", "dados": cliente.get(f"{ROTA}/conab").json()}
    assert d["secoes"]["credito_rural"] == {"estado": "ok", "dados": cliente.get(f"{ROTA}/credito-rural").json()}


def test_municipio_desconhecido():
    assert cliente.get("/territorial/municipalities/Atlantida/ficha").status_code == 404


def test_fonte_com_erro_nao_derruba_e_nao_mostra_o_erro(monkeypatch, caplog):
    def cai(*a, **k):
        raise RuntimeError("http://interno:8080 recusou")
    monkeypatch.setattr(ficha_unica.fomento_sources, "get_credito_rural_municipio", cai)
    r = cliente.get(f"{ROTA}/ficha")
    assert r.status_code == 200 and "interno" not in r.text and "interno" not in caplog.text
    assert r.json()["secoes"]["credito_rural"] == {
        "estado": "indisponivel", "motivo": "falha ao ler a fonte", "dados": None}
    assert r.json()["secoes"]["conab"]["estado"] == "desligada"


def test_fonte_lenta_nao_segura_as_outras(monkeypatch):
    solta = threading.Event()
    monkeypatch.setitem(ficha_unica.SECOES, "credito_rural", (lambda p: solta.wait(5) and {}, lambda d: "ok"))
    inicio = time.monotonic()
    d = ficha_unica.montar({"nome": "Palmas", "codigo_ibge": "1721000"}, prazo_s=0.2)
    solta.set()
    assert time.monotonic() - inicio < 2
    assert d["secoes"]["credito_rural"]["motivo"] == "a fonte demorou a responder"
    assert d["secoes"]["conab"]["estado"] == "desligada"


@pytest.mark.parametrize("dados,estado", [
    ({"ativa": False}, "desligada"), ({"ativa": True, "situacao": "pronta"}, "ok"),
    ({"ativa": True, "situacao": "indisponivel"}, "indisponivel")])
def test_estado_da_conab(dados, estado):
    assert ficha_unica.SECOES["conab"][1](dados) == estado
