"""Testes do conector IBGE Localidades e do merge dos 139 municípios (Milestone M16).

Cobre:
- fetch_municipios_ibge: falha de rede/HTTP/payload -> None (nunca quebra);
- fallback: sem IBGE, base embutida intacta e cobertura correta;
- merge: município novo do IBGE entra com dados_parciais, sem inventar
  tipologia/vocação; municípios ricos preservados e enriquecidos com codigo_ibge;
- cache ~24h e deduplicação por nome normalizado;
- endpoints /territorial/* continuam respondendo.
"""

import httpx
import pytest
from fastapi.testclient import TestClient

from src import territorial
from src.api import app


@pytest.fixture(autouse=True)
def _limpa_cache_municipios():
    territorial.reset_municipios_cache()
    yield
    territorial.reset_municipios_cache()


# ---------------------------------------------------------------------------
# fetch_municipios_ibge — robustez total a falhas
# ---------------------------------------------------------------------------

def test_fetch_ibge_sem_rede_retorna_none(monkeypatch):
    def _boom(*args, **kwargs):
        raise httpx.ConnectError("sem rede")

    monkeypatch.setattr(territorial.httpx, "get", _boom)
    assert territorial.fetch_municipios_ibge(timeout=0.01, retries=1) is None


def test_fetch_ibge_http_error_retorna_none(monkeypatch):
    class _Resp:
        def raise_for_status(self):
            raise httpx.HTTPStatusError(
                "500", request=httpx.Request("GET", "https://x"), response=httpx.Response(500)
            )

    monkeypatch.setattr(territorial.httpx, "get", lambda *a, **k: _Resp())
    assert territorial.fetch_municipios_ibge() is None


def test_fetch_ibge_payload_invalido_retorna_none(monkeypatch):
    class _Resp:
        def raise_for_status(self):
            pass

        def json(self):
            return {"nao": "uma lista"}

    monkeypatch.setattr(territorial.httpx, "get", lambda *a, **k: _Resp())
    assert territorial.fetch_municipios_ibge() is None


def test_fetch_ibge_lista_valida(monkeypatch):
    payload = [{"id": 1721000, "nome": "Palmas"}, {"id": 1700001, "nome": "Cidade X"}]

    class _Resp:
        def raise_for_status(self):
            pass

        def json(self):
            return payload

    monkeypatch.setattr(territorial.httpx, "get", lambda *a, **k: _Resp())
    items = territorial.fetch_municipios_ibge()
    assert items == payload


# ---------------------------------------------------------------------------
# Fallback — base embutida intacta quando o fetch falha
# ---------------------------------------------------------------------------

def test_fallback_snapshot_quando_fetch_falha(monkeypatch):
    # sem rede: a camada do snapshot IBGE cobre os 139 nomes oficiais
    monkeypatch.setattr(territorial, "fetch_municipios_ibge", lambda **k: None)

    base = territorial.get_municipalities()
    assert len(base) == 139
    assert {m["nome"] for m in territorial.MUNICIPALITIES_DATA} <= {
        m["nome"] for m in base
    }

    cov = territorial.get_municipalities_coverage()
    assert cov["mapeados_ricos"] == len(territorial.MUNICIPALITIES_DATA)
    assert cov["total_ibge"] == 139
    assert cov["fonte"] == "snapshot_ibge+base_enriquecida"


def test_falha_fetch_mantem_cache_anterior(monkeypatch):
    fake = [{"id": 1721000, "nome": "Palmas"}, {"id": 1700001, "nome": "Município Novo"}]
    monkeypatch.setattr(territorial, "fetch_municipios_ibge", lambda **k: fake)
    primeira = territorial.get_municipalities()
    assert any(m["nome"] == "Município Novo" for m in primeira)

    # expira o cache e simula queda de rede: base mesclada anterior é preservada
    territorial._municipios_cache["expires_at"] = 0.0
    monkeypatch.setattr(territorial, "fetch_municipios_ibge", lambda **k: None)
    segunda = territorial.get_municipalities()
    assert segunda == primeira


# ---------------------------------------------------------------------------
# Merge — município novo honesto, ricos preservados, dedup por nome
# ---------------------------------------------------------------------------

def test_merge_municipio_novo_com_dados_parciais(monkeypatch):
    fake_ibge = [
        {"id": 1721000, "nome": "Palmas"},
        {"id": 1700001, "nome": "Cidade Nova IBGE"},
    ]
    monkeypatch.setattr(territorial, "fetch_municipios_ibge", lambda **k: fake_ibge)

    base = territorial.get_municipalities()
    assert len(base) == len(territorial.MUNICIPALITIES_DATA) + 1

    novo = next(m for m in base if m["nome"] == "Cidade Nova IBGE")
    assert novo["dados_parciais"] is True
    assert novo["cobertura"] == "ibge_apenas"
    assert novo["codigo_ibge"] == 1700001
    # nunca inventar tipologia/vocação/prioridade
    assert novo["tipologia_pndr"] is None
    assert novo["vocacao_principal"] == "não mapeado"
    assert novo["prioritario_fno"] is None

    # registro rico preservado e enriquecido com codigo_ibge
    palmas = next(m for m in base if m["nome"] == "Palmas")
    assert "Serviços" in palmas["vocacao_principal"]
    assert palmas["tipologia_pndr"] == "Alta Renda"
    assert palmas["codigo_ibge"] == 1721000
    assert palmas["dados_parciais"] is False

    cov = territorial.get_municipalities_coverage()
    assert cov["mapeados_ricos"] == len(territorial.MUNICIPALITIES_DATA)
    assert cov["total_ibge"] == 139
    assert cov["total_base"] == len(territorial.MUNICIPALITIES_DATA) + 1
    assert cov["fonte"] == "ibge+base_enriquecida"


def test_merge_dedup_normaliza_variacao_de_nome(monkeypatch):
    # variação de grafia IBGE (caixa/apóstrofo) não deve duplicar "Pau D'Arco"
    fake_ibge = [{"id": 1715000, "nome": "pau d'arco"}]
    monkeypatch.setattr(territorial, "fetch_municipios_ibge", lambda **k: fake_ibge)

    base = territorial.get_municipalities()
    pau = [m for m in base if territorial._chave_nome(m["nome"]) == territorial._chave_nome("Pau D'Arco")]
    assert len(pau) == 1
    assert pau[0]["dados_parciais"] is False  # continua sendo o registro rico
    assert pau[0]["codigo_ibge"] == 1715000


def test_perfil_resolve_municipio_ibge_apenas(monkeypatch):
    fake_ibge = [{"id": 1700001, "nome": "Município Fantasma"}]
    monkeypatch.setattr(territorial, "fetch_municipios_ibge", lambda **k: fake_ibge)

    profile = territorial.get_municipality_profile("Município Fantasma")
    assert profile is not None
    assert profile["dados_parciais"] is True
    assert profile["cobertura"] == "ibge_apenas"


def test_base_embutida_nao_e_mutada_pelo_merge(monkeypatch):
    fake_ibge = [{"id": 1721000, "nome": "Palmas"}, {"id": 1700001, "nome": "Outra Cidade"}]
    monkeypatch.setattr(territorial, "fetch_municipios_ibge", lambda **k: fake_ibge)
    territorial.get_municipalities()

    assert all("codigo_ibge" not in m for m in territorial.MUNICIPALITIES_DATA)
    assert all("dados_parciais" not in m for m in territorial.MUNICIPALITIES_DATA)


# ---------------------------------------------------------------------------
# Endpoints — cobertura exposta e oportunidades intactas
# ---------------------------------------------------------------------------

def test_endpoint_municipalities_expoe_cobertura(monkeypatch):
    monkeypatch.setattr(territorial, "fetch_municipios_ibge", lambda **k: None)
    client = TestClient(app)
    resp = client.get("/territorial/municipalities")
    assert resp.status_code == 200
    data = resp.json()
    assert data["cobertura"]["total_ibge"] == 139
    assert data["cobertura"]["mapeados_ricos"] == len(territorial.MUNICIPALITIES_DATA)
    assert data["cobertura"]["fonte"] == "snapshot_ibge+base_enriquecida"


def test_endpoint_opportunities_continua_respondendo():
    client = TestClient(app)
    resp = client.get("/territorial/opportunities")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] > 0
    assert "opportunities" in data
