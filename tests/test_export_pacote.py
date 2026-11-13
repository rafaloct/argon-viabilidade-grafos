"""Testes do pacote completo de export (ZIP) — pipeline projeto → vault.

Desde o M90 o pacote segue o layout do dossiê eletrônico do agente
financeiro: pastas por fase de crédito (01_CADASTRO … 05_CONTRATACAO),
artefatos gerados em 02_PROJETO/ e _PENDENTES.txt por fase.
"""

import io
import json
import zipfile

import pytest

from src.credit_review import DISCLAIMER_PARECER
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

    assert "02_PROJETO/Planilha_Viabilidade.xlsx" in names
    assert "02_PROJETO/Deck_Executivo.pptx" in names
    assert "02_PROJETO/Projeto_Definitivo.pdf" in names
    assert "02_PROJETO/Carta_Consulta.html" in names
    assert "02_PROJETO/Payload_eFNO.json" in names
    assert "MANIFESTO.md" in names

    # artefatos são binários válidos
    assert z.read("02_PROJETO/Planilha_Viabilidade.xlsx")[:2] == b"PK"
    assert z.read("02_PROJETO/Deck_Executivo.pptx")[:2] == b"PK"
    assert z.read("02_PROJETO/Projeto_Definitivo.pdf")[:4] == b"%PDF"

    # payload e-FNO é JSON válido com identificação do proponente
    efno = json.loads(z.read("02_PROJETO/Payload_eFNO.json"))
    assert efno["identificacao_proponente"]["razao_social"] == (
        "Duty Indústria de Charque Ltda")

    manifesto = z.read("MANIFESTO.md").decode("utf-8")
    assert "Duty Indústria de Charque Ltda" in manifesto
    assert "abc-123" in manifesto


def test_build_pacote_zip_parecer_pre_protocolo():
    """00_REVISAO_BANCARIA/Parecer_Pre_Protocolo.md abre o dossiê: simulação
    da due diligence do gestor antes dos artefatos gerados em 02_PROJETO/."""
    inp = _duty_inputs()
    result = FinancialViabilityDAG(inp).evaluate()
    blob = build_pacote_zip(result, inp, meta={"project_id": "abc-123"})

    z = zipfile.ZipFile(io.BytesIO(blob))
    names = z.namelist()

    path = "00_REVISAO_BANCARIA/Parecer_Pre_Protocolo.md"
    # o parecer é o primeiro membro do ZIP — leitura inicial do gestor
    assert names.index(path) == 0

    conteudo = z.read(path).decode("utf-8")
    assert conteudo.startswith("# PARECER")
    assert DISCLAIMER_PARECER in conteudo

    manifesto = z.read("MANIFESTO.md").decode("utf-8")
    assert "00_REVISAO_BANCARIA/" in manifesto
    assert "parecer pré-protocolo simulado" in manifesto.lower()


def test_build_pacote_zip_parecer_falha_nao_derruba(monkeypatch):
    """Se a revisão bancária falhar, o pacote ainda é montado e a falha
    consta em 'Artefatos não gerados' do manifesto."""
    def _boom(kpis, inp):
        raise RuntimeError("falha simulada de revisão")

    monkeypatch.setattr(
        "src.credit_review.build_credit_review", _boom)

    inp = _duty_inputs()
    result = FinancialViabilityDAG(inp).evaluate()
    blob = build_pacote_zip(result, inp)

    z = zipfile.ZipFile(io.BytesIO(blob))
    assert "00_REVISAO_BANCARIA/Parecer_Pre_Protocolo.md" not in z.namelist()

    manifesto = z.read("MANIFESTO.md").decode("utf-8")
    assert "Artefatos não gerados" in manifesto
    assert "Parecer_Pre_Protocolo.md" in manifesto


def test_build_pacote_zip_manifesto_sem_meta():
    inp = _duty_inputs()
    result = FinancialViabilityDAG(inp).evaluate()
    blob = build_pacote_zip(result, inp)
    manifesto = zipfile.ZipFile(io.BytesIO(blob)).read(
        "MANIFESTO.md").decode("utf-8")
    assert "Dossiê Eletrônico" in manifesto
    assert "02_PROJETO" in manifesto
