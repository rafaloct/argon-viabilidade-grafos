"""Segunda visita não baixa de novo o que não mudou, e nunca mostra o que mudou como se fosse o de antes."""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src import validade_http
from src.api import app

cliente = TestClient(app)


@pytest.mark.parametrize("rota", ["/equipe", "/territorial/municipalities", "/territorial/municipalities/Palmas", "/territorial/municipalities/Palmas/transparencia",
                                  "/presets/to"])
def test_sem_mudanca_volta_304_sem_corpo(rota):
    r = cliente.get(rota)
    assert r.status_code == 200 and r.headers["cache-control"] == "no-cache" and r.headers["etag"].startswith('W/"')
    de_novo = cliente.get(rota, headers={"If-None-Match": f'"outra", {r.headers["etag"]}'})
    assert de_novo.status_code == 304 and de_novo.content == b"" and de_novo.headers["etag"] == r.headers["etag"]
    assert cliente.get(rota, headers={"If-None-Match": 'W/"outra"'}).content == r.content


def test_conteudo_novo_vem_na_hora():
    a, valor = FastAPI(), {"n": 1}
    a.middleware("http")(validade_http.etiquetar)
    a.get("/territorial/capag")(lambda: valor)
    c = TestClient(a)
    etiqueta = c.get("/territorial/capag").headers["etag"]
    valor["n"] = 2
    r = c.get("/territorial/capag", headers={"If-None-Match": etiqueta})
    assert r.status_code == 200 and r.json() == {"n": 2}


@pytest.mark.parametrize("rota", ["/health", "/territorial/fontes/saude", "/territorial/opportunities/status", "/projects",
                                  "/territorial/municipalities/Inexistente"])
def test_estado_login_e_erro_ficam_de_fora(rota):
    assert "etag" not in cliente.get(rota).headers


def test_pedido_com_login_nao_e_etiquetado():
    assert "etag" not in cliente.get("/presets/to", headers={"Authorization": "Bearer x"}).headers


@pytest.mark.parametrize("rota", ["/static/geo/to_municipios.geojson", "/static/geo/to_centroides.json", "/static/vendor/maplibre/maplibre-gl.js"])
def test_endereco_sem_versao_nao_vale_um_ano(rota):
    assert cliente.get(rota).headers["cache-control"] == "public, max-age=86400, stale-while-revalidate=604800"
