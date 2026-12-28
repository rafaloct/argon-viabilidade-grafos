"""Totais em negrito e cabeçalho repetido quando a tabela muda de página."""
import io
import re

import pytest

from src import documents
from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs


@pytest.mark.parametrize("rotulo", [
    "Lucro Bruto", "Lucro Líquido do exercício", "Receita Operacional Líquida (ROL)", "Autogeração de caixa (A1+A2+A3)",
    "Recebimentos totais", "Pagamentos totais", "Saldo acumulado", "Capital de giro próprio", "Custo total emb.",
    "ICMS a recolher", "Fontes totais"])
def test_total_em_destaque(rotulo):
    assert documents._e_total(rotulo)


@pytest.mark.parametrize("rotulo", [
    "A1. Lucro líquido", "A6. (+) Aporte de capital próprio", "B4. (-) Variação positiva do capital de giro",
    "(-) Impostos a recolher", "(-) Recurso de giro FNO/FCO", "Lucro Real", "Lucro Presumido", "Estoque de matéria-prima",
    "[contratação] NFs/DANFEs das máquinas (investimento total)", "- [cadastro] Saldo devedor"])
def test_parcela_sem_destaque(rotulo):
    assert not documents._e_total(rotulo)


def _paginas(pdf):
    pypdf = pytest.importorskip("pypdf")
    return [[t.strip() for t in p.extract_text().splitlines()] for p in pypdf.PdfReader(io.BytesIO(pdf)).pages]


def test_cabecalho_se_repete_na_pagina_seguinte(monkeypatch):
    linhas = ["== TABELA LONGA ==", "Ano | 1 | 2 | 3 | 4 | 5 | 6"] + [f"Conta {i} | " + " | ".join("1,00" for _ in range(6)) for i in range(90)]
    monkeypatch.setattr(documents, "_pdf_lines", lambda *a: linhas)
    inp = MinimumViableProjectInputs()
    result = FinancialViabilityDAG(inp).evaluate(include_stress=False)
    com_tabela = [p for p in _paginas(documents.render_pdf(result, inp)) if any(t.startswith("Conta ") for t in p)]
    assert len(com_tabela) >= 2 and all(sum(t.startswith("Ano") for t in p) == 1 for p in com_tabela)
    contas = [int(re.match(r"Conta (\d+)", t).group(1)) for p in com_tabela for t in p if t.startswith("Conta ")]
    assert contas == list(range(90))  # nenhuma linha some nem se repete
