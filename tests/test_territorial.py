"""Testes dos vetores estratégicos: fallback embutido vs Supabase."""

import httpx

from src import territorial


class _FakeClient:
    def __init__(self, rows=None, exc=None):
        self._rows = rows if rows is not None else []
        self._exc = exc

    def select(self, table, params=None):
        if self._exc is not None:
            raise self._exc
        return self._rows


def test_no_client_returns_fallback(monkeypatch):
    monkeypatch.delenv("SUPABASE_KEY", raising=False)
    res = territorial.get_strategic_vectors()
    assert res["source"] == "fallback"
    assert res["vectors"] == territorial.FALLBACK_VECTORS
    assert len(res["vectors"]) == 3
    codes = {v["code"] for v in res["vectors"]}
    assert codes == {"PET_1993_2010", "EMPIRICO_FNO_2026", "TOCANTINS_2045"}


def test_client_rows_pass_through():
    rows = [{"code": "X", "anything": 1}]
    res = territorial.get_strategic_vectors(client=_FakeClient(rows=rows))
    assert res["source"] == "supabase"
    assert res["vectors"] == rows


def test_http_error_falls_back_with_warning():
    exc = httpx.HTTPError("boom")
    res = territorial.get_strategic_vectors(client=_FakeClient(exc=exc))
    assert res["source"] == "fallback"
    assert res["vectors"] == territorial.FALLBACK_VECTORS
    assert "warning" in res


def test_empty_rows_fall_back_with_warning():
    res = territorial.get_strategic_vectors(client=_FakeClient(rows=[]))
    assert res["source"] == "fallback"
    assert "warning" in res
