"""Contratos da mineracao do motor oficial BASA (DTO-RE-1 / M168)."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOC = ROOT / "docs" / "design" / "MOTOR-OFICIAL-BASA.md"
VBA_DIR = ROOT / "obsidian-vault" / "fontes-oficiais" / "basa-amazonia" / "reversao" / "vba"

EXPECTED_MODULES = {
    "amazonia_vba.txt": [
        "CAPAG.cls",
        "CET.cls",
        "FORMA_PAGTO.cls",
        "CRÍTICA.cls",
        "ENDIVIDAMENTO.frm",
        "PROPOSTA2.cls",
        "SUMULA.cls",
        "SCR_DETALHADO.cls",
        "M_IntegraçãoRestritiva.bas",
        "M_consultarSaldoOPeracoes.bas",
        "AA_Controper.bas",
        "Frm_GerarProposta.frm",
        "Frm_ValidaGreba.frm",
    ],
    "projrural_vba.txt": [
        "TIR.frm",
        "PLAN_TIR.cls",
        "CRÍTICA.cls",
        "Endividamento.frm",
        "Alcada_OpLim.frm",
        "M_IntegraçãoRestritiva.bas",
        "TransferirDadosAnalise.bas",
    ],
    "pronaf_vba.txt": [
        "M_CalculoGarantia.bas",
    ],
}


def test_dto_re1_doc_exists_and_covers_all_five_domains():
    assert DOC.is_file(), "docs/design/MOTOR-OFICIAL-BASA.md ausente"
    text = DOC.read_text(encoding="utf-8")
    assert len(text) > 10_000, "Documento muito curto para cobrir os 5 dominios"

    for heading in [
        "TIR",
        "VPL",
        "Payback",
        "CET",
        "Amortização",
        "PRICE",
        "SAC",
        "SAM",
        "TFC",
        "TLP",
        "CAPAG",
        "SCR",
        "Regras de Aprovação",
        "Alçadas",
    ]:
        assert heading in text, f"Dominio obrigatorio ausente no documento: {heading}"


def test_dto_re1_all_cited_vba_modules_exist_in_extracted_dumps():
    text = DOC.read_text(encoding="utf-8")
    for dump_name, modules in EXPECTED_MODULES.items():
        dump_path = VBA_DIR / dump_name
        assert dump_path.is_file(), f"Dump VBA ausente: {dump_path}"
        dump_text = dump_path.read_text(encoding="utf-8", errors="replace")
        for mod in modules:
            assert mod in text, f"Modulo VBA {mod} ({dump_name}) nao citado em MOTOR-OFICIAL-BASA.md"
            assert f"VBA MACRO {mod}" in dump_text, (
                f"Modulo {mod} citado nao encontrado em {dump_name}"
            )


def test_dto_re1_official_formulas_and_thresholds_present():
    text = DOC.read_text(encoding="utf-8")

    # CET / TIR GoalSeek & IOF/FLAT
    assert "GoalSeek" in text
    assert "Cet_RefCalc" in text
    assert "0,000082" in text
    assert "0,95%" in text

    # TFC / TLP / Bonus Adimplencia / SAC DU 252 / PRICE / SAM
    assert "FAM" in text
    assert "252" in text
    assert "0,85" in text or "0.85" in text
    assert "PMT" in text
    assert "CorrigeErrosPreenchimento" in text

    # CAPAG & Comprometimento
    assert "70%" in text
    assert "80%" in text
    assert "MULT_INV" in text

    # SCR & Restritivos
    assert "api-restritivos.prd.bancoamazonia.sa" in text
    assert "BD_SCR_CONSOLIDADO" in text
    assert "vlr_Prejuizo + vlr_Vencido" in text
    assert "13 meses" in text

    # Garantias, Risco e Alcadas
    assert "130%" in text
    assert "167%" in text
    assert "PIOR_RISCO" in text
    assert "CCOA" in text and "CCOS" in text and "CODG" in text and "DIREX" in text and "CONSAD" in text
    assert "InadAg" in text
    assert re.search(r"0\.70|0,70", text) and re.search(r"1\.15|1,15", text)
