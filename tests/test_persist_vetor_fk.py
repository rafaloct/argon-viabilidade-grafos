"""Resiliência do insert de projeto a vetor 2045 ainda não semeado (FK 23503)."""

import httpx

from src.api import _insert_project_row, _supabase_persist_error


def _fk_error() -> httpx.HTTPStatusError:
    req = httpx.Request("POST", "https://supabase.test/rest/v1/projects")
    resp = httpx.Response(
        409,
        json={
            "code": "23503",
            "message": 'insert or update on table "projects" violates foreign key '
                       'constraint "projects_vetor_tocantins_2045_code_fkey"',
        },
        request=req,
    )
    return httpx.HTTPStatusError("409", request=req, response=resp)


class _FkThenOk:
    def __init__(self):
        self.calls = []

    def insert(self, table, rows):
        self.calls.append(rows)
        if len(self.calls) == 1:
            raise _fk_error()
        return [{"id": "proj-ok"}]


def test_insert_project_row_retenta_sem_vetor_em_fk():
    fake = _FkThenOk()
    row = {"razao_social": "X", "vetor_tocantins_2045_code": "TO2045_NOVO"}
    rows, dropped = _insert_project_row(fake, row)

    assert rows == [{"id": "proj-ok"}]
    assert dropped == "TO2045_NOVO"
    # retry gravou a linha sem o campo FK, mas mvps_inputs intacto
    retry_row = fake.calls[1]
    assert retry_row["vetor_tocantins_2045_code"] is None
    assert retry_row["razao_social"] == "X"


def test_supabase_persist_error_mapeia_4xx_para_422():
    err = _supabase_persist_error(_fk_error())
    assert err.status_code == 422
    assert "foreign key" in err.detail or "rejeitados" in err.detail


def test_supabase_persist_error_mantem_502_em_5xx():
    req = httpx.Request("POST", "https://supabase.test/rest/v1/projects")
    resp = httpx.Response(503, text="upstream down", request=req)
    exc = httpx.HTTPStatusError("503", request=req, response=resp)
    err = _supabase_persist_error(exc)
    assert err.status_code == 502
