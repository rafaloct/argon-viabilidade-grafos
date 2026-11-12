"""Testes do conector Selic/BCB (src/connectors_bcb.py).

Sem rede real: todo acesso HTTP e simulado via monkeypatch em httpx.get.
"""

import time

import httpx
import pytest

from src import connectors_bcb


class _FakeResponse:
    """Resposta httpx minima para os testes."""

    def __init__(self, payload=None, json_exc: Exception | None = None, status: int = 200):
        self._payload = payload
        self._json_exc = json_exc
        self.status_code = status

    def raise_for_status(self):
        if self.status_code >= 400:
            raise httpx.HTTPStatusError("erro", request=None, response=None)

    def json(self):
        if self._json_exc is not None:
            raise self._json_exc
        return self._payload


@pytest.fixture(autouse=True)
def _limpa_cache():
    connectors_bcb._selic_cache["valor"] = None
    connectors_bcb._selic_cache["timestamp"] = 0.0
    yield
    connectors_bcb._selic_cache["valor"] = None
    connectors_bcb._selic_cache["timestamp"] = 0.0


def _patch_get(monkeypatch, payload=None, json_exc=None, status=200, exc=None):
    calls = {"n": 0}

    def fake_get(url, timeout=None, **kwargs):
        calls["n"] += 1
        if exc is not None:
            raise exc
        return _FakeResponse(payload=payload, json_exc=json_exc, status=status)

    monkeypatch.setattr(connectors_bcb.httpx, "get", fake_get)
    return calls


# ---------------------------------------------------------------------------
# fetch_selic_meta
# ---------------------------------------------------------------------------


def test_fetch_selic_meta_retorna_float(monkeypatch):
    _patch_get(monkeypatch, payload=[{"data": "11/11/2026", "valor": "10.50"}])
    assert connectors_bcb.fetch_selic_meta() == 10.50


def test_fetch_selic_meta_rede_falhando_retorna_none(monkeypatch):
    _patch_get(monkeypatch, exc=httpx.ConnectError("sem rede"))
    assert connectors_bcb.fetch_selic_meta(retries=0) is None


def test_fetch_selic_meta_timeout_retorna_none(monkeypatch):
    _patch_get(monkeypatch, exc=httpx.ReadTimeout("timeout"))
    assert connectors_bcb.fetch_selic_meta(retries=0) is None


def test_fetch_selic_meta_json_malformado_retorna_none(monkeypatch):
    _patch_get(monkeypatch, json_exc=ValueError("Expecting value"))
    assert connectors_bcb.fetch_selic_meta(retries=0) is None


def test_fetch_selic_meta_payload_nao_lista_retorna_none(monkeypatch):
    _patch_get(monkeypatch, payload={"valor": "10.50"})
    assert connectors_bcb.fetch_selic_meta(retries=0) is None


def test_fetch_selic_meta_lista_vazia_retorna_none(monkeypatch):
    _patch_get(monkeypatch, payload=[])
    assert connectors_bcb.fetch_selic_meta(retries=0) is None


def test_fetch_selic_meta_valor_nao_numerico_retorna_none(monkeypatch):
    _patch_get(monkeypatch, payload=[{"data": "11/11/2026", "valor": "abc"}])
    assert connectors_bcb.fetch_selic_meta(retries=0) is None


def test_fetch_selic_meta_http_erro_retorna_none(monkeypatch):
    _patch_get(monkeypatch, status=500)
    assert connectors_bcb.fetch_selic_meta(retries=0) is None


def test_fetch_selic_meta_nunca_levanta_excecao_inesperada(monkeypatch):
    _patch_get(monkeypatch, exc=RuntimeError("falha inesperada"))
    assert connectors_bcb.fetch_selic_meta(retries=1) is None


# ---------------------------------------------------------------------------
# selic_cached
# ---------------------------------------------------------------------------


def test_selic_cached_popula_cache_e_reusa_dentro_do_ttl(monkeypatch):
    calls = _patch_get(monkeypatch, payload=[{"data": "11/11/2026", "valor": "10.50"}])
    assert connectors_bcb.selic_cached() == 10.50
    assert connectors_bcb.selic_cached() == 10.50
    assert calls["n"] == 1  # segunda chamada saiu do cache


def test_selic_cached_stale_em_falha_subsequente(monkeypatch):
    _patch_get(monkeypatch, payload=[{"data": "11/11/2026", "valor": "10.50"}])
    assert connectors_bcb.selic_cached() == 10.50

    # Expira o TTL e derruba a rede: deve devolver o valor stale
    connectors_bcb._selic_cache["timestamp"] = time.monotonic() - 90000
    _patch_get(monkeypatch, exc=httpx.ConnectError("sem rede"))
    assert connectors_bcb.selic_cached() == 10.50


def test_selic_cached_sem_cache_e_sem_rede_retorna_none(monkeypatch):
    _patch_get(monkeypatch, exc=httpx.ConnectError("sem rede"))
    assert connectors_bcb.selic_cached() is None


def test_selic_cached_refaz_fetch_apos_ttl(monkeypatch):
    calls = _patch_get(monkeypatch, payload=[{"data": "11/11/2026", "valor": "10.50"}])
    connectors_bcb.selic_cached()
    connectors_bcb._selic_cache["timestamp"] = time.monotonic() - 90000
    connectors_bcb.selic_cached()
    assert calls["n"] == 2


# ---------------------------------------------------------------------------
# tma_selic_premio
# ---------------------------------------------------------------------------


def test_tma_selic_premio_com_selic(monkeypatch):
    monkeypatch.setattr(connectors_bcb, "selic_cached", lambda **_: 10.50)
    # 10,50% a.a. + 2 p.p. = 12,5% a.a. (decimal)
    assert connectors_bcb.tma_selic_premio(0.02) == pytest.approx(0.125)


def test_tma_selic_premio_sem_selic_usa_fallback(monkeypatch):
    monkeypatch.setattr(connectors_bcb, "selic_cached", lambda **_: None)
    assert connectors_bcb.tma_selic_premio(0.02) == pytest.approx(0.12)


def test_tma_selic_premio_fallback_customizado(monkeypatch):
    monkeypatch.setattr(connectors_bcb, "selic_cached", lambda **_: None)
    assert connectors_bcb.tma_selic_premio(0.02, fallback=0.15) == pytest.approx(0.15)


def test_tma_selic_premio_pura_sem_side_effect(monkeypatch):
    monkeypatch.setattr(connectors_bcb, "selic_cached", lambda **_: 15.0)
    assert connectors_bcb.tma_selic_premio(0.0) == pytest.approx(0.15)
