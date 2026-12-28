"""Nenhum número da planilha pode aparecer como ``###``."""
import pytest
from openpyxl import load_workbook

from src import export_xlsx
from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs


def _na_tela(valor, formato):
    """O texto que o Excel mostra, escrito à parte do código que calcula a largura."""
    if "R$" in formato:
        return f"{'-' if valor < 0 else ''}R$ {abs(valor):,.2f}"
    if "%" in formato:
        return f"{valor * 100:.2f}%"
    return f"{valor:,.2f}" if "0.00" in formato else f"{valor:.6g}"


@pytest.mark.parametrize("preco", [2.2, 900.0], ids=["padrao", "bilhoes"])
def test_todo_numero_cabe_na_coluna(preco):
    inp = MinimumViableProjectInputs(preco_venda_principal_kg=preco)
    arquivo = export_xlsx.generate_viability_xlsx(FinancialViabilityDAG(inp).evaluate(), inp)
    apertados, conferidos = [], 0
    for ws in load_workbook(arquivo, data_only=True):  # com os valores das fórmulas
        largura = {i: d.width for d in ws.column_dimensions.values() for i in range(d.min or 0, (d.max or 0) + 1)}
        for celula in (c for linha in ws.iter_rows() for c in linha):
            if isinstance(celula.value, (int, float)) and not isinstance(celula.value, bool):
                conferidos += 1
                if len(_na_tela(celula.value, celula.number_format)) * (celula.font.sz or 11) / 11 + 1 > largura.get(celula.column, 8.43):
                    apertados.append((ws.title, celula.coordinate, celula.value))
    assert conferidos > 500 and apertados == []
