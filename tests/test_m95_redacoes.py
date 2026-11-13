"""Testes do Milestone M95 — redações: disclaimers e fim de over-promises.

Garante que nenhuma superfície da plataforma seja lida como concessão de
crédito: label de solvência do motor, veredito da Trilha, workbook XLSX e
manifesto do dossiê ZIP.
"""

import io
import zipfile
from pathlib import Path

import openpyxl

from src import export_xlsx
from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs
from src.export_pacote import build_pacote_zip

_STATIC_HTML = (
    Path(__file__).resolve().parent.parent / "src" / "static_index.html"
).read_text(encoding="utf-8")

_DISCLAIMER_CORE = "não constitui aprovação de crédito"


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


def test_parecer_solvencia_nao_diz_aprovado():
    """O parecer do motor não pode ser lido como aprovação de crédito —
    ele é só um sinal de solvência para a análise do agente."""
    result = FinancialViabilityDAG(_duty_inputs()).evaluate()
    parecer = result["solvencia_bancaria"]["parecer_solvencia_comite"]
    assert "aprovado" not in parecer.lower()
    assert "sinal positivo" in parecer.lower()


def test_manifesto_tem_disclaimer_nao_aprovacao():
    blob = build_pacote_zip(
        FinancialViabilityDAG(_duty_inputs()).evaluate(), _duty_inputs())
    manifesto = zipfile.ZipFile(io.BytesIO(blob)).read(
        "MANIFESTO.md").decode("utf-8")
    assert _DISCLAIMER_CORE in manifesto
    assert "agente financeiro" in manifesto


def test_xlsx_capa_tem_nota_legal():
    wb = export_xlsx.generate_viability_xlsx(
        FinancialViabilityDAG(_duty_inputs()).evaluate(), _duty_inputs())
    book = openpyxl.load_workbook(wb)
    textos = "\n".join(
        str(c.value) for row in book["Capa"].iter_rows()
        for c in row if c.value)
    assert _DISCLAIMER_CORE in textos


def test_trilha_exibe_disclaimer_global_no_resultado():
    """O step 4 (resultado + documentos) carrega o disclaimer de que a
    simulação não é aprovação de crédito."""
    assert "trilha-disclaimer" in _STATIC_HTML
    assert "não é aprovação de crédito nem garantia de contratação" in (
        _STATIC_HTML)


def test_trilha_sem_over_promises():
    """Copy nunca promete aprovação nem solvência garantida."""
    assert "aprovação com risco mínimo" not in _STATIC_HTML
    assert "garanta a solvência do empréstimo" not in _STATIC_HTML
    assert "nenhuma diretoria de banco estatal libera" not in _STATIC_HTML
