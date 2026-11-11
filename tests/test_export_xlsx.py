"""Testes do gerador de planilhas Excel auditadas (.xlsx)."""

import io
import openpyxl
from fastapi.testclient import TestClient

from src.api import app
from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs
from src.export_xlsx import generate_viability_xlsx


def test_generate_viability_xlsx_structure():
    inp = MinimumViableProjectInputs(
        razao_social="Duty Indústria de Charque Ltda",
        municipio="Palmas",
        obras_civis_total_rs=134221.86,
        maquinas_equipamentos_total_rs=78623.50,
        moveis_utensilios_total_rs=8064.00,
        capacidade_instalada_anual_kg=2000000.0,
        preco_venda_principal_kg=2.20,
        preco_materia_prima_kg=1.00,
    )
    dag = FinancialViabilityDAG(inp)
    result = dag.evaluate()

    buffer = generate_viability_xlsx(result, inp)
    assert isinstance(buffer, io.BytesIO)
    assert buffer.getbuffer().nbytes > 1000

    # Carrega com openpyxl e valida as 6 abas
    wb = openpyxl.load_workbook(buffer)
    expected_sheets = [
        "1. Resumo Executivo",
        "2. Usos e Fontes",
        "3. DRE 6 Anos",
        "4. Fluxo de Caixa",
        "5. Cronograma da Dívida",
        "6. Solvência Bancária (ICSD)",
    ]
    for sheet_name in expected_sheets:
        assert sheet_name in wb.sheetnames, f"Aba '{sheet_name}' não encontrada na planilha gerada"

    ws_resumo = wb["1. Resumo Executivo"]
    assert "GOVERNO DO ESTADO DO TOCANTINS" in ws_resumo["A1"].value
    assert ws_resumo["B5"].value == "Duty Indústria de Charque Ltda"

    ws_uf = wb["2. Usos e Fontes"]
    assert ws_uf["B11"].value == "Usos - Fontes = R$ 0,00 (PERFEITO)"


def test_api_export_xlsx_endpoint():
    client = TestClient(app)
    payload = {
        "inputs": {
            "razao_social": "Frigorífico Norte Ltda",
            "municipio": "Araguaína",
            "obras_civis_total_rs": 100000.0,
            "maquinas_equipamentos_total_rs": 50000.0,
            "moveis_utensilios_total_rs": 10000.0,
            "capacidade_instalada_anual_kg": 500000.0,
            "preco_venda_principal_kg": 5.0,
            "preco_materia_prima_kg": 2.0,
        }
    }
    response = client.post("/projects/export/xlsx", json=payload)
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    assert "attachment; filename=" in response.headers["content-disposition"]
    assert len(response.content) > 1000
