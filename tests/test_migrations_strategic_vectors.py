"""Testes de integridade das migrations Supabase para strategic_vectors e RLS."""

from pathlib import Path
import re


MIGRATIONS_DIR = Path(__file__).resolve().parents[1] / "supabase" / "migrations"


def test_migration_009_has_ddl_seed_and_rls():
    mig_009 = MIGRATIONS_DIR / "009_strategic_vectors_seed_and_rls.sql"
    assert mig_009.exists(), "Migration 009_strategic_vectors_seed_and_rls.sql ausente"
    sql = mig_009.read_text(encoding="utf-8")

    assert "CREATE TABLE IF NOT EXISTS viabilidade_graph.strategic_vectors" in sql
    assert "ADD COLUMN IF NOT EXISTS vetor_tocantins_2045_code" in sql
    assert "ENABLE ROW LEVEL SECURITY" in sql
    assert 'CREATE POLICY "allow_public_read_strategic_vectors"' in sql
    assert 'CREATE POLICY "service_role_full_access_strategic_vectors"' in sql
    assert "WHERE NOT EXISTS" in sql

    expected_6 = [
        "TO1993_INFRA_INTERMODAL",
        "TO1993_ZPE_ARAGUAINA",
        "TO1993_AGRO_IRRIGACAO_SEQUEIRO",
        "TO1993_PROGER_SOCIAL",
        "TO1993_ZEE_INSTITUCIONAL",
        "TO2045_DIVERSIFICACAO_SOFISTICACAO",
    ]
    for code in expected_6:
        assert f"'{code}'" in sql, f"Vetor {code} ausente no seed da migration 009"


def test_all_codebase_vectors_covered_by_migrations():
    mig_007 = (MIGRATIONS_DIR / "007_seed_vetores_2045.sql").read_text(encoding="utf-8")
    mig_009 = (MIGRATIONS_DIR / "009_strategic_vectors_seed_and_rls.sql").read_text(encoding="utf-8")
    combined_sql = mig_007 + "\n" + mig_009

    root = Path(__file__).resolve().parents[1]
    referenced_codes = set()
    for rel_path in ("src/engine.py", "src/presets_to.py"):
        text = (root / rel_path).read_text(encoding="utf-8")
        referenced_codes.update(re.findall(r"TO(?:1993|2045)_[A-Z0-9_]+", text))

    assert referenced_codes, "Nenhum vetor TO1993_*/TO2045_* encontrado no código"
    for code in sorted(referenced_codes):
        assert f"'{code}'" in combined_sql, f"Vetor {code} usado no app não está versionado nas migrations"


def test_rls_hardening_migration_exists():
    mig_003 = MIGRATIONS_DIR / "003_harden_rls_service_role.sql"
    assert mig_003.exists()
    sql = mig_003.read_text(encoding="utf-8")
    for table in ("projects", "graph_nodes", "graph_edges", "strategic_vectors"):
        assert f"viabilidade_graph.{table}" in sql
