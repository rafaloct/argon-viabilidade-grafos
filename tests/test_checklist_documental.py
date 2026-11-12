"""Testes do Checklist Documental de Protocolo por linha de crédito/fomento."""

import dataclasses

import openpyxl
import pytest
from fastapi.testclient import TestClient

from src import documents
from src.api import app
from src.checklist_documental import (
    CHECKLIST_DOCUMENTAL,
    FASES_QUE_BLOQUEIAM_PROTOCOLO,
    aplicar_checklist,
    resolver_linhas_do_projeto,
)
from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs
from src.export_xlsx import generate_viability_xlsx

LINHAS_ESPERADAS = ("fno_basa", "fco", "fne", "bndes", "pronampe", "finep_inovacred")
FASES_VALIDAS = {"cadastro", "projeto", "garantia", "licenciamento", "contratacao"}


@pytest.fixture()
def client():
    return TestClient(app)


def _result_and_inputs():
    inp = MinimumViableProjectInputs()
    return FinancialViabilityDAG(inp).evaluate(), inp


def test_estrutura_seis_linhas_minimo_documentos():
    """≥5 linhas de crédito cobertas, cada uma com ≥8 documentos válidos."""
    assert set(LINHAS_ESPERADAS) == set(CHECKLIST_DOCUMENTAL)
    for chave in LINHAS_ESPERADAS:
        bloco = CHECKLIST_DOCUMENTAL[chave]
        assert bloco["linha"] == chave
        assert bloco["nome"] and bloco["gestor"]
        docs = bloco["documentos"]
        assert len(docs) >= 8, f"{chave} tem apenas {len(docs)} documentos"
        for d in docs:
            assert set(d) == {"doc", "obrigatorio", "fase", "detalhe", "base_legal", "orgao_emissor"}
            assert isinstance(d["obrigatorio"], bool)
            assert d["fase"] in FASES_VALIDAS
            assert d["doc"] and d["detalhe"] and d["base_legal"] and d["orgao_emissor"]


def test_aplicar_checklist_golden_fno_bndes_pronampe():
    """Golden inputs (TO, EPP) resolvem FNO + BNDES + Pronampe com bloqueios."""
    result, inp = _result_and_inputs()
    chk = aplicar_checklist(
        dataclasses.asdict(inp), result["enquadramento_e_financiadores"]
    )
    assert chk["linhas_resolvidas"] == ["fno_basa", "bndes", "pronampe"]
    assert len(chk["checklist"]) == 3
    assert chk["total_documentos"] >= 3 * 8
    assert chk["total_bloqueantes_protocolo"] > 0
    for bloco in chk["checklist"]:
        for d in bloco["documentos"]:
            esperado = d["obrigatorio"] and d["fase"] in FASES_QUE_BLOQUEIAM_PROTOCOLO
            assert d["bloqueia_protocolo"] == esperado


def test_resolver_linhas_por_programa_fomento():
    """programa_fomento no input resolve a linha mesmo sem enquadramento."""
    assert resolver_linhas_do_projeto({"programa_fomento": "FCO"}, None) == ["fco"]
    assert resolver_linhas_do_projeto({"programa_fomento": "FNE"}, None) == ["fne"]
    assert resolver_linhas_do_projeto(
        {"linhas_credito": ["BNDES Finame", "FINEP Inovacred"]}, None
    ) == ["bndes", "finep_inovacred"]
    assert resolver_linhas_do_projeto({}, []) == []


def test_endpoint_checklist_todas_e_por_linha(client):
    res = client.get("/documentos/checklist")
    assert res.status_code == 200
    body = res.json()
    assert set(body["linhas_disponiveis"]) == set(LINHAS_ESPERADAS)
    assert len(body["checklist"]) == 6
    res_fno = client.get("/documentos/checklist?linha=fno_basa")
    assert res_fno.status_code == 200
    fno = res_fno.json()
    assert fno["linha"] == "fno_basa"
    assert "Banco da Amazônia" in fno["gestor"]
    assert fno["total_documentos"] >= 8
    assert any(d["bloqueia_protocolo"] for d in fno["documentos"])
    assert client.get("/documentos/checklist?linha=inexistente").status_code == 422


def test_definitivo_html_contem_documentacao_obrigatoria():
    """Projeto Definitivo renderiza a seção com docs reais e menção a CND."""
    result, inp = _result_and_inputs()
    html = documents.render_projeto_definitivo(result, inp)
    assert "Documentação Obrigatória para Protocolo" in html
    # Pelo menos 2 documentos reais do checklist FNO/BASA
    assert "Certidão Negativa de Débitos Federais" in html
    assert "Cadastro Ambiental Rural" in html
    assert "CND" in html
    assert "Banco da Amazônia" in html


def test_pdf_lines_espelha_checklist_definitivo():
    result, inp = _result_and_inputs()
    corpo = "\n".join(documents._pdf_lines(result, inp, definitivo=True))
    assert "DOCUMENTACAO OBRIGATORIA PARA PROTOCOLO" in corpo
    assert "BLOQUEIA PROTOCOLO" in corpo
    corpo_carta = "\n".join(documents._pdf_lines(result, inp, definitivo=False))
    assert "DOCUMENTACAO OBRIGATORIA" not in corpo_carta


def test_xlsx_aba_docs_protocolo():
    result, inp = _result_and_inputs()
    buffer = generate_viability_xlsx(result, inp)
    wb = openpyxl.load_workbook(buffer)
    assert "Docs Protocolo" in wb.sheetnames
    ws = wb["Docs Protocolo"]
    assert "PROTOCOLO" in str(ws["A1"].value)
    assert ws["A3"].value == "Linha / Programa"
    # Linhas de dados a partir da linha 4: total = docs das linhas resolvidas
    n_rows = 0
    row = 4
    while ws.cell(row=row, column=1).value:
        n_rows += 1
        row += 1
    assert n_rows >= 8
    fases = {ws.cell(row=r, column=2).value for r in range(4, 4 + n_rows)}
    assert "Cadastro" in fases
