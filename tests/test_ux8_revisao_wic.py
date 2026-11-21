"""Testes do contrato da tela de revisão estilo WIC + capa "como usar no
banco" — UX-8 (pilar P5 do rework de UX, docs/vault/22 §3).

Dois entregáveis verificados aqui:

1. **Tela de revisão estilo WIC** em ``src/static_index.html``: resumo por
   seção com status (✔ completo / ⚠ N pendências), pendências destacadas por
   etapa com links de volta, progresso "N de 7 dados essenciais" (espelho
   dos 7 nós-raiz de ``detect_missing_human_inputs``) e painel "o que
   acontece depois" com a instituição gestora do fundo.
2. **Capa "como usar este documento no banco"** (``src/guia_banco.py``)
   presente em TODAS as exportações bancárias: Carta Consulta HTML, Projeto
   Definitivo HTML (entre sumário e seções, sem reordenar a numeração
   legada), PDF (carta e definitivo) e aba própria no workbook XLSX.

Se alguém remover o painel de próximos passos, os status por seção ou a
folha de orientação de qualquer formato de exportação, este teste quebra.
"""

from pathlib import Path

import openpyxl
import pytest

from src import documents, guia_banco
from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs
from src.export_xlsx import generate_viability_xlsx

STATIC_INDEX = Path(__file__).resolve().parents[1] / "src" / "static_index.html"


@pytest.fixture(autouse=True)
def _no_supabase_key(monkeypatch):
    monkeypatch.delenv("SUPABASE_KEY", raising=False)


def _result_and_inputs():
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
    return FinancialViabilityDAG(inp).evaluate(), inp


# ---------------------------------------------------------------------------
# Builder determinístico (payload único dos 3 formatos)
# ---------------------------------------------------------------------------


def test_guia_banco_payload_deterministico():
    result, inp = _result_and_inputs()
    g = guia_banco.build_guia_banco(result, inp, "Carta Consulta")
    assert g["titulo"] == "Como usar este documento no banco"
    assert g["instituicao"] == "Banco da Amazônia S.A."  # FNO → BASA
    assert len(g["passos"]) == 4
    assert any("onde levar" in t.lower() for t, _ in g["passos"])
    rotulos = [r for r, _ in g["numeros"]]
    assert "Financiamento solicitado" in rotulos
    assert "Rentabilidade (TIR)" in rotulos
    # FNO do caso-base: financiamento formatado em pt-BR
    nums = dict(g["numeros"])
    assert nums["Financiamento solicitado"].startswith("R$")
    assert "não constitui aprovação" in g["aviso"]


def test_guia_banco_instituicao_por_programa():
    result, inp = _result_and_inputs()
    result_fco = dict(result)
    result_fco["capa_documento"] = {"programa_fomento": "FCO"}
    g = guia_banco.build_guia_banco(result_fco, inp, "documento")
    assert g["instituicao"] == "Banco do Brasil S.A."


# ---------------------------------------------------------------------------
# Exportações: HTML
# ---------------------------------------------------------------------------


def test_carta_consulta_abre_com_guia_banco():
    result, inp = _result_and_inputs()
    html = documents.render_carta_consulta(result, inp)
    assert 'class="guia-banco"' in html
    assert "Como usar este documento no banco" in html
    assert "Banco da Amazônia" in html
    assert "Conheça seus números" in html
    # A folha de orientação vem antes da primeira seção do documento
    assert html.index('class="guia-banco"') < html.index("Identificação do Empreendimento")
    # Carta Consulta continua sem estrutura formal de capa/sumário (contrato M41)
    assert 'class="capa"' not in html
    assert 'class="sumario"' not in html
    assert "doc-section" not in html


def test_projeto_definitivo_guia_entre_sumario_e_secoes():
    result, inp = _result_and_inputs()
    html = documents.render_projeto_definitivo(result, inp)
    assert 'class="guia-banco"' in html
    # Ordem: capa → sumário → guia → seções numeradas
    assert (
        html.index('class="capa"')
        < html.index('class="sumario"')
        < html.index('class="guia-banco"')
        < html.index('class="doc-section"')
    )
    # Numeração legada preservada — o guia NÃO entra como seção numerada
    assert '<h2><span class="sec-num">1.</span> Identificação do Empreendimento</h2>' in html
    assert '<h2><span class="sec-num">26.</span> Auditoria do Grafo</h2>' in html


# ---------------------------------------------------------------------------
# Exportações: PDF
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("definitivo", [False, True])
def test_pdf_abre_com_guia_banco(definitivo):
    pypdf = pytest.importorskip("pypdf")
    import io

    result, inp = _result_and_inputs()
    pdf_bytes = documents.render_pdf(result, inp, definitivo=definitivo)
    reader = pypdf.PdfReader(io.BytesIO(pdf_bytes))
    texto = "".join((reader.pages[i].extract_text() or "") for i in range(min(4, len(reader.pages))))
    assert "COMO USAR ESTE DOCUMENTO NO BANCO" in texto.upper()
    assert "BANCO DA AMAZ" in texto.upper()


# ---------------------------------------------------------------------------
# Exportações: XLSX
# ---------------------------------------------------------------------------


def test_xlsx_aba_como_usar_no_banco():
    result, inp = _result_and_inputs()
    buffer = generate_viability_xlsx(result, inp)
    wb = openpyxl.load_workbook(buffer)
    assert "Como Usar no Banco" in wb.sheetnames
    # A folha de orientação fica logo depois da Capa
    assert wb.sheetnames.index("Como Usar no Banco") == wb.sheetnames.index("Capa") + 1
    ws = wb["Como Usar no Banco"]
    assert "COMO USAR ESTE DOCUMENTO NO BANCO" in ws["A1"].value
    textos = " ".join(
        str(ws.cell(r, c).value or "") for r in range(1, 20) for c in (1, 2)
    )
    assert "Para onde levar" in textos
    assert "Financiamento solicitado" in textos


# ---------------------------------------------------------------------------
# Tela de revisão estilo WIC (contrato estático do HTML da Trilha)
# ---------------------------------------------------------------------------


def test_review_wic_elementos_estaticos():
    html = STATIC_INDEX.read_text(encoding="utf-8")
    # Painel "o que acontece depois" + destino das pendências
    assert 'id="wizNextSteps"' in html
    assert 'id="wizReviewWarn"' in html
    # Status por seção e pendências destacadas (DTO-UI-1: ícone SVG autoral, zero emoji)
    assert "wiz-rev-status" in html
    assert "wiz-rev-pend" in html
    assert "wiz-rev-status ok" in html and "completo</span>" in html
    assert "pendência" in html
    # Espelho dos 7 nós-raiz essenciais do DAG + estimativa de protocolo
    assert "de 7 dados essenciais" in html
    assert "pronto para protocolo" in html
    # A instituição gestora do fundo aparece nos próximos passos
    assert "Banco da Amazônia" in html


def test_review_wic_usa_alertas_do_coach():
    """A revisão re-renderiza com os alertas do coach quando ele responde."""
    html = STATIC_INDEX.read_text(encoding="utf-8")
    assert "_lastCoachResp" in html
    assert "alertas_integridade" in html
    # coachRefresh guarda a resposta e re-renderiza a revisão na etapa 6
    assert "wizStage === 6" in html and "wizRenderReview()" in html
