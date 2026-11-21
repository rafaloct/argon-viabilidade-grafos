"""Contratos do Gap Analysis app vs fontes oficiais (DTO-KB-2 / M170)."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOC = ROOT / "docs" / "design" / "GAP-ANALYSIS-FONTES-2026.md"
CONHECIMENTO_DIR = ROOT / "obsidian-vault" / "Desenvolve TO" / "conhecimento"

EXPECTED_NOTES = [
    "01-linhas-fomento-basa-elegibilidade.md",
    "02-sistemas-projetista-amazonia-rural-e-pronaf.md",
    "03-basa-ambiental-socioambiental-fisa-asg-geodesia.md",
    "04-diretrizes-engenharia-construcao-civil-maquinas-e-avaliacao.md",
    "05-planilha-projeto-economico-e-roteiros-basa.md",
    "06-declaracoes-termos-comprovacao-e-dossie-spdoc.md",
    "07-incentivos-fiscais-distritos-industriais-to-sics.md",
]

AUDITED_MODULES = [
    "src/engine.py",
    "src/legal.py",
    "src/regional_policies.py",
    "src/domain_fco.py",
    "src/checklist_documental.py",
    "src/socioambiental.py",
    "src/credit_review.py",
    "src/despacho_agencia.py",
    "src/documents.py",
    "src/ai_flows.py",
    "src/guardrails.py",
    "src/export_xlsx.py",
    "src/export_pacote.py",
    "src/cost_reference.py",
]


def test_dto_kb2_doc_exists_and_covers_all_four_layers_and_priorities():
    assert DOC.is_file(), "docs/design/GAP-ANALYSIS-FONTES-2026.md ausente"
    text = DOC.read_text(encoding="utf-8")
    assert len(text) > 15_000, "Gap analysis curto demais para cobrir todas as camadas e fontes"

    for marker in [
        "Camada 1",
        "Camada 2",
        "Camada 3",
        "Camada 4",
        "Check_up",
        "Golden Master",
        "MOTOR-OFICIAL-BASA.md",
        "MODELO-DADOS-OFICIAL-BASA.md",
        "### P0",
        "### P1",
        "### P2",
        "### P3",
    ]:
        assert marker in text, f"Secao/marcador obrigatorio ausente: {marker}"

    # Divergencias DIV-01..DIV-08 e Gaps GAP-01..GAP-24
    for idx in range(1, 9):
        assert f"DIV-0{idx}" in text, f"Divergencia DIV-0{idx} ausente"
    for idx in range(1, 25):
        assert f"GAP-{idx:02d}" in text, f"Item priorizado GAP-{idx:02d} ausente"


def test_dto_kb2_references_all_seven_conhecimento_notes_and_real_code_modules():
    text = DOC.read_text(encoding="utf-8")
    for note in EXPECTED_NOTES:
        assert (CONHECIMENTO_DIR / note).is_file(), f"Nota fonte ausente: {note}"
        assert note in text, f"Nota {note} nao rastreada no gap analysis"

    for mod in AUDITED_MODULES:
        assert (ROOT / mod).is_file(), f"Modulo auditado inexistente: {mod}"
        assert mod in text, f"Modulo {mod} nao citado no gap analysis"


def test_dto_kb2_documents_key_divergences_symbols_and_official_rules():
    """Garante que divergencias objetivas, simbolos reais e limiares oficiais estao cobertos."""
    text = DOC.read_text(encoding="utf-8")

    # Simbolos reais do app auditados no documento (mantem contrato estavel mesmo apos corrigir os gaps)
    symbol_checks = {
        "src/engine.py": "MinimumViableProjectInputs",
        "src/legal.py": "match_financing_lines",
        "src/regional_policies.py": "evaluate_regional_policy_benefits",
        "src/credit_review.py": "build_credit_review",
        "src/despacho_agencia.py": "avaliar_cobertura_garantias_bancarias",
        "src/documents.py": "render_carta_consulta",
        "src/ai_flows.py": "compose_narrative_tokens",
        "src/guardrails.py": "NORMATIVE_LITERAL_ALLOWLIST",
        "src/export_pacote.py": "build_pacote_zip",
    }
    for rel_path, symbol in symbol_checks.items():
        mod_src = (ROOT / rel_path).read_text(encoding="utf-8")
        assert symbol in mod_src, f"Simbolo {symbol} ausente em {rel_path}"

    # Divergencias e regras-chave oficiais obrigatorias no gap analysis
    for required in [
        "1.385/2003",
        "1.355/2002",
        "1.201/2000",
        "9.532/1997",
        "2.679/2012",
        "1,43",
        "70%",
        "130%",
        "167%",
        "1.500.000,00",
        "500.000,00",
        "2.622/2013",
        "SIRGAS2000",
        "0,5 ha",
        "90 dias",
        "SPDOC",
        "RABAP",
        "FIP_CONTROPER",
        "NORMATIVE_LITERAL_ALLOWLIST",
        "horizonte de 12 anos",
        "LOTE",
    ]:
        assert required in text, f"Regra/divergencia critica ausente no gap analysis: {required}"


def test_dto_kb2_no_secrets_or_credentials_leaked():
    text = DOC.read_text(encoding="utf-8")
    for forbidden in [
        "service_role",
        "BEGIN PRIVATE KEY",
        "sk-or-v1-",
        "Database Password=",
        "client_secret",
    ]:
        assert forbidden not in text, f"Padrao sensivel nao permitido no documento: {forbidden}"
    assert not re.search(r"eyJ[A-Za-z0-9_-]{20,}", text), "Token JWT nao permitido no documento"
