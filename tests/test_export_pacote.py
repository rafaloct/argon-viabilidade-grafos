"""Testes do pacote completo de export (ZIP) — pipeline projeto → vault."""

import io
import json
import zipfile

import pytest

from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs
from src.export_pacote import build_pacote_zip


def _duty_inputs() -> MinimumViableProjectInputs:
    return MinimumViableProjectInputs(
        razao_social="Duty Indústria de Charque Ltda",
        municipio="Palmas",
        obras_civis_total_rs=134221.86,
        maquinas_equipamentos_total_rs=78623.50,
        moveis_utensilios_total_rs=8064.00,
        capacidade_instalada_anual_kg=2000000.0,
        preco_venda_principal_kg=2.20,
        preco_materia_prima_kg=1.00,
    )


def test_build_pacote_zip_contents():
    inp = _duty_inputs()
    result = FinancialViabilityDAG(inp).evaluate()
    blob = build_pacote_zip(result, inp, meta={"project_id": "abc-123"})

    z = zipfile.ZipFile(io.BytesIO(blob))
    names = set(z.namelist())

    assert "workbook_bancario.xlsx" in names
    assert "deck_executivo.pptx" in names
    assert "projeto_definitivo.pdf" in names
    assert "carta_consulta.html" in names
    assert "efno_payload.json" in names
    assert "MANIFESTO.md" in names

    # artefatos são binários válidos
    assert z.read("workbook_bancario.xlsx")[:2] == b"PK"
    assert z.read("deck_executivo.pptx")[:2] == b"PK"
    assert z.read("projeto_definitivo.pdf")[:4] == b"%PDF"

    # payload e-FNO é JSON válido com identificação do proponente
    efno = json.loads(z.read("efno_payload.json"))
    assert efno["identificacao_proponente"]["razao_social"] == (
        "Duty Indústria de Charque Ltda")

    manifesto = z.read("MANIFESTO.md").decode("utf-8")
    assert "Duty Indústria de Charque Ltda" in manifesto
    assert "abc-123" in manifesto


def test_build_pacote_zip_manifesto_sem_meta():
    inp = _duty_inputs()
    result = FinancialViabilityDAG(inp).evaluate()
    blob = build_pacote_zip(result, inp)
    manifesto = zipfile.ZipFile(io.BytesIO(blob)).read(
        "MANIFESTO.md").decode("utf-8")
    assert "Pacote de Export" in manifesto
    assert "workbook_bancario.xlsx" in manifesto
