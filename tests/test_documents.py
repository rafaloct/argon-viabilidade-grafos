"""Testes dos documentos (Carta Consulta / Projeto Definitivo) em HTML e PDF."""

import dataclasses

import pytest
from fastapi.testclient import TestClient

from src import documents
from src.api import app
from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs

PROJECT_ID = "99999999-8888-7777-6666-555555555555"


@pytest.fixture()
def client():
    return TestClient(app)


def _result_and_inputs():
    inp = MinimumViableProjectInputs()
    result = FinancialViabilityDAG(inp).evaluate()
    return result, inp


class FakeDocsClient:
    def __init__(self, row):
        self._row = row

    def select(self, table, params=None):
        return [self._row] if self._row else []


def _row():
    result, inp = _result_and_inputs()
    return {
        "id": PROJECT_ID,
        "calculated_kpis": result,
        "mvps_inputs": dataclasses.asdict(inp),
    }


def test_render_carta_consulta_html():
    result, inp = _result_and_inputs()
    html = documents.render_carta_consulta(result, inp)
    assert "Carta Consulta" in html
    assert "Usos e Fontes" in html
    assert "VPL" in html
    assert "Enquadramento" in html
    assert inp.razao_social in html
    assert "<html" in html


def test_render_projeto_definitivo_html():
    result, inp = _result_and_inputs()
    html = documents.render_projeto_definitivo(result, inp)
    assert "Projeto Definitivo" in html
    assert "Projeção Anual" in html
    assert "Auditoria" in html
    assert "Usos e Fontes" in html


def test_render_projeto_definitivo_formato_oficial():
    """Capa formal, sumário numerado, seções numeradas com page-break (legado)."""
    result, inp = _result_and_inputs()
    html = documents.render_projeto_definitivo(result, inp)
    # Capa própria com programa, razão social, município/UF, instituição e local/data
    assert 'class="capa"' in html
    assert "Fundo Constitucional de Financiamento do Norte" in html  # programa FNO
    assert inp.razao_social in html
    assert "Palmas/TO" in html
    assert (
        "Projeto apresentado ao Banco da Amazônia" in html
        or "Instituição Financeira" in html
    )
    # Sumário numerado após a capa
    assert "Sumário" in html
    assert 'class="toc"' in html
    assert html.index('class="capa"') < html.index('class="sumario"') < html.index('class="doc-section"')
    # Numeração de seções estilo legado (1., 2., ...) e page-break por seção
    assert '<h2><span class="sec-num">1.</span> Identificação do Empreendimento</h2>' in html
    assert '<h2><span class="sec-num">17.</span> Auditoria do Grafo</h2>' in html
    assert "page-break-before" in html or "break-before" in html
    assert "@media print" in html
    # Rodapé/cabeçalho de página: @page com contador + rodapé fixo de impressão
    assert "@page" in html
    assert "counter(page)" in html
    assert "Página" in html
    assert 'class="page-footer"' in html


def test_render_carta_consulta_sem_estrutura_formal():
    """Carta Consulta permanece resumo executivo, sem capa/sumário/page-breaks."""
    result, inp = _result_and_inputs()
    html = documents.render_carta_consulta(result, inp)
    assert 'class="capa"' not in html
    assert 'class="sumario"' not in html
    assert "doc-section" not in html
    assert "page-break-before" not in html


def test_render_pdf_definitivo_capa_e_sumario():
    """PDF definitivo abre com capa (programa/razão social/local) e sumário."""
    pypdf = pytest.importorskip("pypdf")
    import io

    result, inp = _result_and_inputs()
    pdf_bytes = documents.render_pdf(result, inp, definitivo=True)
    reader = pypdf.PdfReader(io.BytesIO(pdf_bytes))
    assert len(reader.pages) >= 3
    capa = reader.pages[0].extract_text()
    assert "FNO" in capa
    assert "Duty" in capa
    assert "Palmas" in capa
    assert "Projeto apresentado" in capa
    sumario = reader.pages[1].extract_text()
    assert "SUMARIO" in sumario
    assert "IDENTIFICACAO" in sumario


def test_render_pdf_bytes():
    result, inp = _result_and_inputs()
    pdf = documents.render_pdf(result, inp)
    assert pdf[:5] == b"%PDF-"
    pdf_def = documents.render_pdf(result, inp, definitivo=True)
    assert pdf_def[:5] == b"%PDF-"
    assert len(pdf_def) > len(pdf)


def test_documents_endpoint_html(client, monkeypatch):
    monkeypatch.setattr("src.db.get_client", lambda: FakeDocsClient(_row()))
    res = client.get(f"/projects/{PROJECT_ID}/documents?kind=carta_consulta&format=html")
    assert res.status_code == 200
    assert res.headers["content-type"].startswith("text/html")
    assert "Carta Consulta" in res.text
    assert "Usos e Fontes" in res.text


def test_documents_endpoint_definitivo(client, monkeypatch):
    monkeypatch.setattr("src.db.get_client", lambda: FakeDocsClient(_row()))
    res = client.get(f"/projects/{PROJECT_ID}/documents?kind=definitivo&format=html")
    assert res.status_code == 200
    assert "Projeto Definitivo" in res.text
    assert "Auditoria" in res.text


def test_documents_endpoint_pdf(client, monkeypatch):
    monkeypatch.setattr("src.db.get_client", lambda: FakeDocsClient(_row()))
    res = client.get(f"/projects/{PROJECT_ID}/documents?kind=carta_consulta&format=pdf")
    assert res.status_code == 200
    assert res.headers["content-type"] == "application/pdf"
    assert res.content[:5] == b"%PDF-"


def test_documents_endpoint_not_found(client, monkeypatch):
    monkeypatch.setattr("src.db.get_client", lambda: FakeDocsClient(None))
    res = client.get(f"/projects/{PROJECT_ID}/documents")
    assert res.status_code == 404


def test_documents_endpoint_invalid_params(client, monkeypatch):
    monkeypatch.setattr("src.db.get_client", lambda: FakeDocsClient(_row()))
    assert client.get(f"/projects/{PROJECT_ID}/documents?kind=x").status_code == 422
    assert client.get(f"/projects/{PROJECT_ID}/documents?format=docx").status_code == 422


def test_documents_endpoint_without_client_503(client, monkeypatch):
    monkeypatch.setattr("src.db.get_client", lambda: None)
    res = client.get(f"/projects/{PROJECT_ID}/documents")
    assert res.status_code == 503


def test_render_projeto_definitivo_valores_reais_ncg_fc_peo():
    """Regressão: seções NCG, Fluxo de Caixa e PEO/PEF devem renderizar valores
    reais do motor (auditoria M44 encontrou chaves mortas → células vazias)."""
    result, inp = _result_and_inputs()
    html = documents.render_projeto_definitivo(result, inp)
    # NCG — capital de giro próprio ano 1
    giro_proprio = result["capital_giro_detalhado"]["capital_giro_proprio_rs"][0]
    assert giro_proprio > 0
    assert f"{giro_proprio:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".") in html \
        or f"{giro_proprio:,.2f}" in html
    # Fluxo de caixa — saldo líquido ano 1
    saldo = result["fluxo_caixa_detalhado"]["saldo_caixa_liquido_anual_rs"][0]
    assert saldo != 0
    assert "Saldo" in html
    # PEO/PEF — valores em R$ do primeiro ano
    peo = result["projecao_anual"]["peo_rs"][0]
    pef = result["projecao_anual"]["pef_rs"][0]
    assert peo > 0 and pef > 0
    assert "PEO" in html and "PEF" in html
