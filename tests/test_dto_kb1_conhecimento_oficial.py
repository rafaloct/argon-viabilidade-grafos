"""Contratos da base de conhecimento consolidada das fontes oficiais (DTO-KB-1 / M167)."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONHECIMENTO_DIR = ROOT / "obsidian-vault" / "Desenvolve TO" / "conhecimento"
MOC_FONTES = ROOT / "obsidian-vault" / "fontes-oficiais" / "MOC-FONTES-OFICIAIS.md"
MOC_CONHECIMENTO = CONHECIMENTO_DIR / "MOC-CONHECIMENTO-OFICIAL.md"

EXPECTED_NOTES = [
    "01-linhas-fomento-basa-elegibilidade.md",
    "02-sistemas-projetista-amazonia-rural-e-pronaf.md",
    "03-basa-ambiental-socioambiental-fisa-asg-geodesia.md",
    "04-diretrizes-engenharia-construcao-civil-maquinas-e-avaliacao.md",
    "05-planilha-projeto-economico-e-roteiros-basa.md",
    "06-declaracoes-termos-comprovacao-e-dossie-spdoc.md",
    "07-incentivos-fiscais-distritos-industriais-to-sics.md",
]


def test_dto_kb1_all_notes_and_mocs_exist():
    assert MOC_CONHECIMENTO.is_file(), "MOC-CONHECIMENTO-OFICIAL.md ausente"
    assert MOC_FONTES.is_file(), "MOC-FONTES-OFICIAIS.md ausente"
    for name in EXPECTED_NOTES:
        p = CONHECIMENTO_DIR / name
        assert p.is_file(), f"Nota tematica ausente: {name}"
        text = p.read_text(encoding="utf-8")
        assert len(text) > 1500, f"Nota curta demais: {name}"
        assert "Armadilhas" in text, f"Secao de armadilhas ausente em {name}"


def test_dto_kb1_all_cited_fontes_exist_in_repo():
    for name in EXPECTED_NOTES:
        text = (CONHECIMENTO_DIR / name).read_text(encoding="utf-8")
        m = re.match(r"^---\n(.*?)\n---", text, re.S)
        assert m, f"Frontmatter YAML ausente em {name}"
        fm = m.group(1)
        cited = re.findall(r"^\s*-\s*(obsidian-vault/fontes-oficiais/[^\s#]+)", fm, re.M)
        assert cited, f"Nenhuma fonte primaria citada no frontmatter de {name}"
        for rel in cited:
            target = ROOT / rel
            assert target.is_file(), f"Fonte citada inexistente em {name}: {rel}"


def test_dto_kb1_mocs_reference_every_thematic_note():
    moc_c = MOC_CONHECIMENTO.read_text(encoding="utf-8")
    moc_f = MOC_FONTES.read_text(encoding="utf-8")
    assert "[[MOC-CONHECIMENTO-OFICIAL]]" in moc_f
    for name in EXPECTED_NOTES:
        stem = name.removesuffix(".md")
        assert f"[[{stem}]]" in moc_c, f"{stem} nao linkado em MOC-CONHECIMENTO-OFICIAL.md"
        assert f"[[{stem}]]" in moc_f, f"{stem} nao linkado em MOC-FONTES-OFICIAIS.md"


def test_dto_kb1_key_official_thresholds_documented():
    n4 = (CONHECIMENTO_DIR / "04-diretrizes-engenharia-construcao-civil-maquinas-e-avaliacao.md").read_text(encoding="utf-8")
    n5 = (CONHECIMENTO_DIR / "05-planilha-projeto-economico-e-roteiros-basa.md").read_text(encoding="utf-8")
    n3 = (CONHECIMENTO_DIR / "03-basa-ambiental-socioambiental-fisa-asg-geodesia.md").read_text(encoding="utf-8")
    n7 = (CONHECIMENTO_DIR / "07-incentivos-fiscais-distritos-industriais-to-sics.md").read_text(encoding="utf-8")

    # Cartilha Engenharia 2025 + COFIV + ROV
    assert "1.500.000,00" in n4
    assert "SEINF/TO" in n4
    assert "500.000,00" in n4
    assert "2.622/2013" in n4

    # Planilha Projeto Economico Check_up + Carta Consulta
    assert "70%" in n5
    assert "1,30" in n5
    assert "15%" in n5 and "35%" in n5
    assert "6 meses" in n5

    # BASA Ambiental + Geodesia
    assert "0,5 hectare" in n3 or "0,5 ha" in n3
    assert "90 dias" in n3
    assert "SIRGAS2000" in n3

    # TO SICS Incentivos Fiscais
    assert "9.532/1997" in n7
    assert "1.385/2003" in n7
    assert "1.355/2002" in n7
    assert "2.679/2012" in n7
