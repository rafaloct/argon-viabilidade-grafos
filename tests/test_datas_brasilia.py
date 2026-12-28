"""Depois das 21h de Brasília o servidor (UTC) já está no dia seguinte: a data do documento não."""
import re
from datetime import date, datetime, timezone
from pathlib import Path

import pytest

from src import datas, documents
from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs


@pytest.fixture
def as_23h_de_27(monkeypatch):
    class _Relogio(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 12, 28, 2, 30, tzinfo=timezone.utc).astimezone(tz)
    monkeypatch.setattr(datas, "datetime", _Relogio)


def test_hoje_e_o_dia_de_brasilia(as_23h_de_27):
    assert datas.hoje() == date(2026, 12, 27)
    assert datas.agora().hour == 23


def test_documentos_saem_com_a_data_de_brasilia(as_23h_de_27):
    inp = MinimumViableProjectInputs()
    result = FinancialViabilityDAG(inp).evaluate(include_stress=False)
    result["capa_documento"]["data_documento"] = ""
    for html in (documents.render_carta_consulta(result, inp), documents.render_projeto_definitivo(result, inp)):
        assert "27/12/2026" in html and "28/12/2026" not in html


def test_virada_do_ano_no_reveillon(monkeypatch):
    class _Relogio(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2027, 1, 1, 1, 0, tzinfo=timezone.utc).astimezone(tz)
    monkeypatch.setattr(datas, "datetime", _Relogio)
    assert datas.hoje() == date(2026, 12, 31)


def test_ninguem_volta_a_usar_a_data_do_servidor():
    src = Path(__file__).resolve().parents[1] / "src"
    usos = [f"{p.name}: {linha.strip()}" for p in src.rglob("*.py") if p.name not in {"datas.py", "strangler_report.py"}
            for linha in p.read_text(encoding="utf-8").splitlines()
            if re.search(r"\bdate\.today\(\)|datetime\.now\(\)", linha)]
    assert usos == []
