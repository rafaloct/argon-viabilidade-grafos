"""Proposta 026 num Postgres de verdade: a fila não duplica, o resumo troca inteiro e ninguém de fora lê."""

import json
import re
from pathlib import Path

import pytest

from test_rls_postgres_real import DSN

RAIZ = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(not DSN, reason="RLS_TEST_DSN ausente — sem Postgres descartável")
SHA = "a" * 64


@pytest.fixture
def banco():
    psycopg = pytest.importorskip("psycopg")
    with psycopg.connect(DSN, autocommit=True) as raiz:
        raiz.execute("DROP DATABASE IF EXISTS prova_captacao WITH (FORCE)")
        raiz.execute("CREATE DATABASE prova_captacao")
        for papel in ("anon", "authenticated", "service_role"):
            raiz.execute(f"DO $$ BEGIN CREATE ROLE {papel} NOLOGIN; EXCEPTION WHEN duplicate_object THEN NULL; END $$")
        raiz.execute("ALTER ROLE service_role BYPASSRLS")  # o papel vale para o servidor inteiro: igual ao dos outros testes
    try:
        with psycopg.connect(re.sub(r"dbname=\S+", "dbname=prova_captacao", DSN), autocommit=True) as c:
            c.execute((RAIZ / "tests/sql_pgmq_minimo.sql").read_text(encoding="utf-8"))
            c.execute("CREATE SCHEMA viabilidade_graph; GRANT USAGE ON SCHEMA viabilidade_graph TO service_role, anon, authenticated")
            c.execute(re.sub(r"CREATE EXTENSION[^;]+;", "", (RAIZ / "supabase/propostas/026_captacao.sql").read_text(encoding="utf-8")))
            yield c
    finally:
        with psycopg.connect(DSN, autocommit=True) as raiz:
            raiz.execute("DROP DATABASE IF EXISTS prova_captacao WITH (FORCE)")


def um(c, sql, *p):
    return c.execute(sql, p).fetchone()[0]


def ligar(c, fonte="ibama"):
    c.execute("UPDATE captacao.fonte SET ativa = true WHERE id = %s", (fonte,))
    return um(c, "SELECT captacao.enfileirar()")


def concluir(c, msg, municipios, situacao="completa", sha=SHA):
    return um(c, "SELECT viabilidade_graph.captacao_concluir(%s, 'ibama', %s, %s, 10, '{}', %s, 'Base', %s)",
              msg, situacao, sha, len(municipios), json.dumps(municipios))


def test_aplicar_nao_dispara_nada(banco):
    assert um(banco, "SELECT captacao.enfileirar()") == 0
    assert um(banco, "SELECT count(*) FROM captacao.fonte WHERE ativa") == 0


def test_enfileirar_duas_vezes_nao_duplica_e_leitura_boa_segura_ate_vencer(banco):
    assert (ligar(banco), um(banco, "SELECT captacao.enfileirar()")) == (1, 0)
    msg, fonte, tentativa = banco.execute("SELECT * FROM viabilidade_graph.captacao_pegar()").fetchone()
    assert (fonte, tentativa) == ("ibama", 1)
    assert banco.execute("SELECT * FROM viabilidade_graph.captacao_pegar()").fetchone() is None  # já está com alguém
    concluir(banco, msg, {"1721000": [{"rotulo": "R", "valor": 1, "unidade": "n"}]})
    assert um(banco, "SELECT captacao.enfileirar()") == 0
    banco.execute("UPDATE captacao.leitura SET terminada_em = now() - interval '2 days'")
    assert um(banco, "SELECT captacao.enfileirar()") == 1


def test_resumo_troca_inteiro_e_leitura_igual_nao_mexe(banco):
    linha = [{"rotulo": "R", "valor": 1, "unidade": "n"}]
    concluir(banco, 1, {"1721000": linha, "1717503": linha})
    concluir(banco, 2, {"1721000": linha})
    assert banco.execute("SELECT codigo_ibge, fontes, resumo->'ibama'->>'sha256' FROM captacao.mv_municipio_resumo").fetchall() == [(1721000, 1, SHA)]
    concluir(banco, 3, {}, situacao="igual")
    assert um(banco, "SELECT count(*) FROM captacao.mv_municipio_resumo") == 1
    assert um(banco, "SELECT viabilidade_graph.captacao_ultimo_sha('ibama')") == SHA


def test_falha_tenta_de_novo_e_desiste_na_quinta(banco):
    ligar(banco)
    for n in range(1, 6):
        banco.execute("UPDATE pgmq.q_captacao SET vt = now()")
        msg, fonte, tentativa = banco.execute("SELECT * FROM viabilidade_graph.captacao_pegar()").fetchone()
        assert tentativa == n
        banco.execute("SELECT viabilidade_graph.captacao_falhar(%s, %s, %s, 'fora do ar')", (msg, fonte, tentativa))
    s = um(banco, "SELECT viabilidade_graph.captacao_situacao()")
    assert (s["na_fila"], s["desistiu"]) == (0, 1)
    assert [x["motivo"] for x in s["fontes"]["ibama"]["leituras"]] == ["fora do ar"] * 5


def test_so_o_servidor_le(banco):
    for papel in ("anon", "authenticated"):
        for alvo in ("captacao.mv_municipio_resumo", "captacao.leitura"):
            assert not um(banco, "SELECT has_schema_privilege(%s, 'captacao', 'usage')", papel), alvo
        assert not um(banco, "SELECT has_function_privilege(%s, 'viabilidade_graph.captacao_situacao()', 'execute')", papel)
    assert um(banco, "SELECT has_function_privilege('service_role', 'viabilidade_graph.captacao_pegar()', 'execute')")


def test_indice_unico_permite_atualizar_sem_travar(banco):
    assert um(banco, "SELECT indisunique FROM pg_index WHERE indexrelid = 'captacao.mv_municipio_resumo_uk'::regclass")
    banco.execute("REFRESH MATERIALIZED VIEW CONCURRENTLY captacao.mv_municipio_resumo")


def test_reverter_recusa_com_leitura_e_limpa_sem(banco):
    sql = (RAIZ / "supabase/propostas/026_reverter.sql").read_text(encoding="utf-8")
    concluir(banco, 1, {})
    with pytest.raises(Exception, match="exporte antes"):
        banco.execute(sql)
    banco.execute("ROLLBACK")
    banco.execute("DELETE FROM captacao.leitura")
    banco.execute(sql)
    assert um(banco, "SELECT to_regnamespace('captacao') IS NULL")
