"""O Decreto 9.810/2019 foi revogado pelo art. 21 do Decreto 11.962/2024: nenhum texto do sistema pode citá-lo."""

import re
from pathlib import Path

from src import documents
from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs

SRC = Path(__file__).resolve().parents[1] / "src"


def test_codigo_nao_cita_decreto_revogado():
    citam = [p.name for p in SRC.rglob("*") if p.suffix in {".py", ".html"} and re.search(r"9\.810/(20)?19", p.read_text(encoding="utf-8"))]
    assert citam == []


def test_documento_cita_o_decreto_em_vigor():
    inp = MinimumViableProjectInputs()
    html = documents.render_projeto_definitivo(FinancialViabilityDAG(inp).evaluate(), inp)
    assert "Decreto nº 11.962/2024" in html
