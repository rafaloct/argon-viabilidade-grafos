"""Migration é SQL puro: sobra de ferramenta de edição quebra a aplicação.

A 010 foi versionada com ``</content></invoke>…`` no fim e falhava em qualquer
banco com ``syntax error at or near "</"``.
"""

from pathlib import Path

import pytest

MIGRATIONS = sorted((Path(__file__).resolve().parents[1] / "supabase" / "migrations").glob("*.sql"))
RESTOS = ("</content>", "</invoke>", "<|", "<<<<<<<", ">>>>>>>")


@pytest.mark.parametrize("arquivo", MIGRATIONS, ids=lambda p: p.name)
def test_migration_sem_texto_estranho(arquivo):
    sql = arquivo.read_text(encoding="utf-8")
    achados = [r for r in RESTOS if r in sql]
    assert not achados, f"{arquivo.name} contém texto que não é SQL: {achados}"
