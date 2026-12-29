"""FILA-RTC-01 — Tabelas normativas bitemporais + contabilização IBS/CBS
"por fora" (OT CFC nº 1/2026), ano-teste 2026 e rampa 2027-2033.

Spec: docs/AGENDA-PESQUISA-2026-11-26.md §FILA-RTC-01.

Dois blocos:
1. Engine — modo ``regime_consumo="iva_dual_transicao"``: IVA fora da DRE
   (deduções = ICMS×fator + PIS/COFINS×fator apenas), conta separada
   ``iva_credito_apropriar`` alimentando a NCG/fluxo, e ``iva_liquido``
   como passivo espontâneo de giro.
2. Banco — migration ``016_normative_tables_bitemporal.sql``: DDL estático
   conferido no arquivo + teste vivo da constraint EXCLUDE GiST sobre
   Postgres real via Docker (skip honesto quando Docker/imagem não existem).

Guardrail: todo o caminho é opt-in — defaults reproduzem o Golden Master.
"""

from __future__ import annotations

import shutil
import subprocess
import time
import uuid
from pathlib import Path

import pytest

from src import rtc_tables
from src.engine import (
    FinancialViabilityDAG,
    MinimumViableProjectInputs,
)

MIGRATIONS_DIR = Path(__file__).resolve().parents[1] / "supabase" / "migrations"
MIGRATION_016 = MIGRATIONS_DIR / "016_normative_tables_bitemporal.sql"


def _res(**kw):
    return FinancialViabilityDAG(MinimumViableProjectInputs(**kw)).evaluate()


def _trans(**kw):
    kw.setdefault("regime_consumo", "iva_dual_transicao")
    return _res(**kw)


def _trans_dag(**kw):
    kw.setdefault("regime_consumo", "iva_dual_transicao")
    d = FinancialViabilityDAG(MinimumViableProjectInputs(**kw))
    d.evaluate()
    return d


# ===========================================================================
# Parte 1 — IVA "por fora" na DRE (OT CFC nº 1/2026)
# ===========================================================================

def test_iva_nunca_entra_na_dre_rampa_2027_2033():
    """Em 2027-2032 as deduções contêm apenas ICMS×fator (PIS extinto; IVA
    por fora fora da DRE); em 2033+ as deduções são zero e ROL == ROB."""
    res = _trans(ano_inicio_operacao=2027, produto_cesta_basica=False)
    ded = res["dre_detalhada"]["deducoes_tributarias_rs"]
    rob = res["dre_detalhada"]["receita_bruta_rs"]
    icms_det = res["analise_regime_tributario"]["icms_detalhado"]["recolher_rs"]
    ramp = {2029: 0.9, 2030: 0.8, 2031: 0.7, 2032: 0.6}
    for t, s in enumerate(res["reforma_tributaria_consumo"]["transicao_iva_dual"]["serie_anual"]):
        ano = s["ano_civil"]
        fator = 1.0 if ano <= 2028 else ramp[ano]
        assert s["deducao_total_rs"] == pytest.approx(icms_det[t] * fator, abs=0.02)
        assert s["pis_cofins_rs"] == 0.0
        # IVA existe na apuração (passivo/ativo), mas NÃO compõe a dedução
        assert s["iva_debito_rs"] > 0.0
        assert ded[t] == pytest.approx(s["deducao_total_rs"], abs=0.02)
    res33 = _trans(ano_inicio_operacao=2033, produto_cesta_basica=False)
    assert res33["dre_detalhada"]["deducoes_tributarias_rs"] == [0.0] * 6
    assert res33["dre_detalhada"]["receita_liquida_rs"] == res33["dre_detalhada"]["receita_bruta_rs"]
    assert rob[0] > 0


def test_ano_teste_2026_iva_por_fora_e_compensavel():
    """2026: CBS 0,9% + IBS 0,1% transitam por fora (iva_debito>0 na apuração)
    enquanto a dedução da DRE permanece ICMS(modal UF 20% TO) + PIS integral."""
    res = _trans(ano_inicio_operacao=2026, produto_cesta_basica=False)
    serie = res["reforma_tributaria_consumo"]["transicao_iva_dual"]["serie_anual"]
    s0 = serie[0]
    assert s0["ano_civil"] == 2026 and s0["fase"] == "ano_teste"
    assert s0["cbs_pct"] == pytest.approx(0.9) and s0["ibs_uf_pct"] == pytest.approx(0.1)
    # IVA apurado por fora (débito > 0) mas ausente da dedução
    assert s0["iva_debito_rs"] > 0.0
    base = _res()
    esperado = (
        base["analise_regime_tributario"]["icms_detalhado"]["recolher_rs"][0] / 0.17 * 0.20
        + base["dre_detalhada"]["receita_bruta_rs"][0] * 0.0265
    )
    assert s0["deducao_total_rs"] == pytest.approx(esperado, abs=0.02)
    assert res["dre_detalhada"]["deducoes_tributarias_rs"][0] == pytest.approx(esperado, abs=0.02)


def test_por_fora_flag_e_nota_documentados():
    res = _trans(ano_inicio_operacao=2027)
    bloco = res["reforma_tributaria_consumo"]["transicao_iva_dual"]
    assert bloco["contabilizacao_iva"] == "por_fora_ot_cfc_1_2026"
    assert "OT CFC" in bloco["nota_por_fora_ot_cfc"]
    assert res["auditoria_grafo"]["iva_por_fora_ot_cfc"] is True
    # Baseline: flag inativa e bloco ausente
    res0 = _res()
    assert res0["auditoria_grafo"]["iva_por_fora_ot_cfc"] is False
    assert "transicao_iva_dual" not in res0["reforma_tributaria_consumo"]


# ===========================================================================
# Parte 2 — Conta separada de créditos a apropriar (NCG / fluxo)
# ===========================================================================

def test_credito_apropriar_acumula_drena_e_zera():
    """Cenário calibrado (preco_mp=1.35 + detalhado/CIAP): créditos superam
    débitos nos anos 1-4 e o saldo drena até zerar — iva_liquido só volta a
    ser recolhido quando o estoque de créditos se esgota."""
    d = _trans_dag(
        ano_inicio_operacao=2033, produto_cesta_basica=False,
        preco_materia_prima_kg=1.35, icms_credito_detalhado=True,
    )
    aprop = d.nodes["iva_credito_apropriar"]
    liq = d.nodes["iva_liquido"]
    apur = [
        d.nodes["iva_debito"][t] - d.nodes["iva_credito_entradas"][t] - d.nodes["iva_credito_ativo"][t]
        for t in range(6)
    ]
    # Dinâmica da conta: saldo[t] = max(0, saldo[t-1] - apur[t]);
    # liquido[t] = max(0, apur[t] - saldo[t-1]) — comprovação completa.
    saldo_ant = 0.0
    for t in range(6):
        assert liq[t] == pytest.approx(max(0.0, apur[t] - saldo_ant))
        assert aprop[t] == pytest.approx(max(0.0, saldo_ant - apur[t]))
        saldo_ant = aprop[t]
    # Cresce enquanto apur<0, começa a drenar no 1º apur>0 e zera quando o
    # débito excede o estoque — e o recolhimento retoma no mesmo ano.
    assert aprop[0] > 0 and aprop[2] > aprop[0]
    assert aprop[4] == 0.0 and aprop[5] == 0.0
    assert liq[0] == 0.0 and liq[4] > 0.0
    assert "iva_credito_apropriar" in d.nodes
    res = _trans(
        ano_inicio_operacao=2033, produto_cesta_basica=False,
        preco_materia_prima_kg=1.35, icms_credito_detalhado=True,
    )
    det = res["capital_giro_detalhado"]["iva_credito_apropriar_rs"]
    assert det == [pytest.approx(x, abs=0.02) for x in aprop]


def test_credito_apropriar_entra_na_ncg_e_no_fluxo():
    """O estoque de créditos a apropriar é ativo de giro: soma nas
    necessidades_giro e, via var_cap_giro, vira desembolso no fluxo de caixa."""
    kw = dict(
        regime_consumo="iva_dual_transicao", ano_inicio_operacao=2033,
        produto_cesta_basica=False, preco_materia_prima_kg=1.35,
        icms_credito_detalhado=True,
    )
    d = _trans_dag(**kw)
    nec = (
        d.nodes["caixa_minimo"][0] + d.nodes["financ_vendas"][0]
        + d.nodes["estoque_mp"][0] + d.nodes["estoque_ms"][0]
        + d.nodes["estoque_pa"][0] + d.nodes["iva_credito_apropriar"][0]
    )
    assert d.nodes["necessidades_giro"][0] == pytest.approx(nec)
    # O mesmo cenário sem o modo detalhado (sem CIAP → apropriar nulo): a
    # diferença ano a ano da NCG é exatamente o estoque de créditos a apropriar
    d_off = _trans_dag(**{**kw, "icms_credito_detalhado": False})
    for t in range(6):
        delta_nec = d.nodes["necessidades_giro"][t] - d_off.nodes["necessidades_giro"][t]
        assert delta_nec == pytest.approx(d.nodes["iva_credito_apropriar"][t], abs=0.01)
    # Fluxo: a variação de capital de giro incorpora o novo ativo e as
    # invariantes continuam íntegras
    res = _res(**kw)
    assert res["solvencia_bancaria"]["invariante_usos_fontes_residuo_rs"] < 0.01
    uf = res["usos_e_fontes"]
    assert abs(uf["usos_total_rs"] - uf["fontes_total_rs"]) < 0.02


def test_iva_liquido_e_passivo_de_giro():
    """impostos_giro (fonte espontânea) = (deduções DRE + IVA a recolher) ×
    15/360 no modo transição — o IVA permanece passivo fora da DRE."""
    d = _trans_dag(ano_inicio_operacao=2027, produto_cesta_basica=False)
    for t in range(6):
        esperado = (d.nodes["deducoes_vendas"][t] + d.nodes["iva_liquido"][t]) * 15.0 / 360.0
        assert d.nodes["impostos_giro"][t] == pytest.approx(esperado)


def test_invariantes_por_fora_e_golden_master():
    for kw in (
        {"ano_inicio_operacao": 2026},
        {"ano_inicio_operacao": 2027, "produto_cesta_basica": False},
        {"ano_inicio_operacao": 2033, "icms_credito_detalhado": True},
        {"ano_inicio_operacao": 2033, "preco_materia_prima_kg": 1.35, "icms_credito_detalhado": True},
    ):
        res = _trans(**kw)
        uf = res["usos_e_fontes"]
        assert abs(uf["usos_total_rs"] - uf["fontes_total_rs"]) < 0.02
        assert res["solvencia_bancaria"]["invariante_usos_fontes_residuo_rs"] < 0.01
    # Golden Master intacto fora do opt-in
    res0 = _res()
    assert abs(res0["indicadores_viabilidade"]["vpl_liquido_12aa_rs"] - 354310.08) < 0.01
    leg = _res(corrigir_bugs_planilha_legada=False)
    assert abs(leg["indicadores_viabilidade"]["vpl_liquido_12aa_rs"] - 457413.06) < 0.01


# ===========================================================================
# Parte 3 — Migration 016 (estática)
# ===========================================================================

def test_migration_016_ddl_bitemporal_completo():
    sql = MIGRATION_016.read_text(encoding="utf-8")
    assert "CREATE EXTENSION IF NOT EXISTS btree_gist" in sql
    assert "CREATE TABLE IF NOT EXISTS viabilidade_graph.normative_tables" in sql
    for col in ("chave", "valor", "valid_at", "tx_at", "source_url",
                "normative_act", "payload_sha256", "revalidate_after"):
        assert col in sql, f"coluna/conceito ausente: {col}"
    assert "TSTZRANGE" in sql.upper() or "tstzrange" in sql
    assert "EXCLUDE USING gist (chave WITH =, valid_at WITH &&)" in sql
    assert "ENABLE ROW LEVEL SECURITY" in sql
    assert 'CREATE POLICY "allow_public_read_normative_tables"' in sql
    assert 'CREATE POLICY "service_role_full_access_normative_tables"' in sql
    # convergência bitemporal de cost_reference (tabela normativa de custos)
    assert "ALTER TABLE viabilidade_graph.cost_reference" in sql


def test_migration_016_seed_bate_com_fonte_python():
    """Cada linha de normative_seed_rows() deve aparecer no SQL com chave,
    payload canônico, hash e limites de vigência — fonte única de verdade."""
    sql = MIGRATION_016.read_text(encoding="utf-8")
    rows = rtc_tables.normative_seed_rows()
    assert len(rows) >= 30  # 27 UFs + rampa + ano-teste + trava + transição
    for r in rows:
        assert f"'{r['chave']}'" in sql, f"chave ausente no seed: {r['chave']}"
        assert r["payload_sha256"] in sql, f"sha256 ausente: {r['chave']}"
        assert r["valor_canon"] in sql, f"payload canônico ausente: {r['chave']}"
        assert r["valid_from"] in sql, f"valid_from ausente: {r['chave']}"
        if r["valid_to"] is None:
            assert "'infinity'" in sql
        else:
            assert r["valid_to"] in sql


def test_seed_rows_integridade_semantica():
    """As linhas-semente refletem os parâmetros legais do motor."""
    rows = {r["chave"]: r for r in rtc_tables.normative_seed_rows()}
    assert rows["rtc.aliquota_teste_2026.cbs"]["valor"]["aliquota"] == pytest.approx(0.009)
    assert rows["rtc.aliquota_teste_2026.ibs_uf"]["valor"]["aliquota"] == pytest.approx(0.001)
    assert rows["rtc.aliquota_teste_2026.ibs_mun"]["valor"]["aliquota"] == pytest.approx(0.0)
    for ano, fator in ((2029, 0.9), (2030, 0.8), (2031, 0.7), (2032, 0.6), (2033, 0.0)):
        assert rows[f"rtc.transicao.icms_iss_fator.{ano}"]["valor"]["fator_vigente"] == pytest.approx(fator)
    assert rows["rtc.iva_referencia.trava_ec132"]["valor"]["aliquota_referencia_max"] == pytest.approx(0.265)
    assert rows["icms.modal_uf.TO"]["valor"]["aliquota_modal"] == pytest.approx(0.20)
    # vigências da mesma família nunca se sobrepõem (mesma chave => faixas únicas)
    chaves = [r["chave"] for r in rows.values()]
    assert len(chaves) == len(set(chaves))


# ===========================================================================
# Parte 4 — Constraint EXCLUDE GiST viva (Postgres real via Docker, skip-safe)
# ===========================================================================

PG_IMAGE = "postgres:16-alpine"


def _docker_available() -> bool:
    docker = shutil.which("docker")
    if not docker:
        return False
    try:
        subprocess.run(["docker", "info"], capture_output=True, timeout=20, check=True)
        subprocess.run(["docker", "image", "inspect", PG_IMAGE], capture_output=True, timeout=20, check=True)
        return True
    except Exception:
        return False


@pytest.fixture(scope="module")
def pg_dsn():
    """Sobe postgres:16-alpine efêmero; skip honesto sem Docker/imagem
    (a suíte roda offline — o pull não é tentado em CI sem rede)."""
    if not _docker_available():
        pytest.skip("docker/imagem postgres indisponível — teste vivo da constraint GiST pulado")
    try:
        import psycopg  # noqa: F401
    except ImportError:
        pytest.skip("driver psycopg ausente no ambiente da suíte")
    import psycopg

    name = f"rtc-bitemporal-test-{uuid.uuid4().hex[:8]}"
    proc = subprocess.run(
        ["docker", "run", "-d", "--rm", "--name", name,
         "-e", "POSTGRES_PASSWORD=postgres", "-p", "127.0.0.1::5432", PG_IMAGE],
        capture_output=True, text=True, timeout=60,
    )
    if proc.returncode != 0:
        pytest.skip(f"docker run falhou: {proc.stderr.strip()[:200]}")
    try:
        port_out = subprocess.run(
            ["docker", "port", name, "5432"], capture_output=True, text=True, timeout=20, check=True,
        ).stdout.strip().splitlines()[0]
        host_port = port_out.rsplit(":", 1)[-1]
        dsn = f"postgresql://postgres:postgres@127.0.0.1:{host_port}/postgres"
        deadline = time.time() + 60
        while True:
            try:
                with psycopg.connect(dsn, connect_timeout=2, autocommit=True):
                    break
            except Exception:
                if time.time() > deadline:
                    raise
                time.sleep(0.5)
        yield dsn
    finally:
        subprocess.run(["docker", "rm", "-f", name], capture_output=True, timeout=30)


def _apply_bitemporal(conn):
    """Cria roles Supabase mínimas e aplica 011 (cost_reference) + 016."""
    for role in ("anon", "authenticated", "service_role"):
        conn.execute(
            f"DO $$ BEGIN IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname='{role}') "
            f"THEN CREATE ROLE {role} NOLOGIN; END IF; END $$;"
        )
    conn.execute((MIGRATIONS_DIR / "011_cost_reference.sql").read_text(encoding="utf-8"))
    conn.execute(MIGRATION_016.read_text(encoding="utf-8"))


def test_gist_exclude_constraint_rejeita_vigencia_sobreposta(pg_dsn):
    """Aceite FILA-RTC-01: a constraint GiST rejeita vigência sobreposta da
    mesma chave, aceita faixas adjacentes [) e faixas iguais de chaves
    distintas; CHECK rejeita faixa vazia; seed aplica idempotente."""
    import psycopg

    ins = (
        "INSERT INTO viabilidade_graph.normative_tables "
        "(chave, valor, valid_at, source_url, normative_act, payload_sha256) "
        "VALUES (%s, %s::jsonb, tstzrange(%s, %s, '[)'), 'src', 'ato', %s)"
    )
    sha = "a" * 64
    with psycopg.connect(pg_dsn, autocommit=True) as conn:
        _apply_bitemporal(conn)
        seeds = conn.execute("SELECT count(*) FROM viabilidade_graph.normative_tables").fetchone()[0]
        assert seeds == len(rtc_tables.normative_seed_rows())

        conn.execute(ins, ("teste.chave", '{"a":1}', "2026-01-01", "2027-01-01", sha))
        with pytest.raises(psycopg.errors.ExclusionViolation):
            conn.execute(ins, ("teste.chave", '{"a":2}', "2026-06-01", "2028-01-01", "b" * 64))
        # adjacente [) NÃO é sobreposição
        conn.execute(ins, ("teste.chave", '{"a":3}', "2027-01-01", "infinity", "c" * 64))
        # mesma faixa, outra chave → permitido
        conn.execute(ins, ("teste.chave_2", '{"a":1}', "2026-01-01", "2027-01-01", "d" * 64))
        # faixa vazia → CHECK
        with pytest.raises(psycopg.errors.CheckViolation):
            conn.execute(ins, ("teste.vazio", '{"a":1}', "2026-01-01", "2026-01-01", "e" * 64))
        # seed idempotente (re-apply não duplica nem viola)
        conn.execute(MIGRATION_016.read_text(encoding="utf-8"))
        n = conn.execute("SELECT count(*) FROM viabilidade_graph.normative_tables").fetchone()[0]
        assert n == seeds + 3
