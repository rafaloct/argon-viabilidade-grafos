"""Proposta 023 num Postgres com PostGIS de verdade, em banco criado e apagado pelo teste.

Precisa de ``RLS_TEST_DSN`` (servidor descartável). Sem a variável, só rodam os testes sem banco.
"""

import json
import os
import uuid
from datetime import date, datetime, timezone
from pathlib import Path

import pytest

from src.proveniencia import Coleta, Registro, gravar, impressao, registrar_falha

RAIZ = Path(__file__).resolve().parents[1]
PROPOSTA = RAIZ / "supabase/propostas"
DSN = os.environ.get("RLS_TEST_DSN", "").strip()
com_banco = pytest.mark.skipif(not DSN, reason="RLS_TEST_DSN ausente — sem Postgres descartável")
AGORA = datetime(2026, 12, 27, 12, tzinfo=timezone.utc)
MALHA = (RAIZ / "src/static/geo/to_municipios.geojson").read_bytes()
URL = "https://servicodados.ibge.gov.br/api/v3/malhas/estados/17"


def quadrado(lon=-48.0, lat=-10.0):
    return {"type": "Polygon", "coordinates": [[[lon, lat], [lon + 1, lat], [lon + 1, lat + 1], [lon, lat + 1], [lon, lat]]]}


def coleta(arquivo=b"a", **extra):
    return Coleta("camada_sintetica", "https://exemplo.gov.br/camada", AGORA, arquivo, **extra)


def test_impressao_ignora_a_ordem_e_percebe_mudanca():
    a = Registro("1", {"x": 1, "y": "é"}, quadrado(), 1721000)
    assert impressao(a) == impressao(Registro("1", {"y": "é", "x": 1}, quadrado(), 1721000))
    assert impressao(a) != impressao(Registro("1", {"x": 1, "y": "e"}, quadrado(), 1721000))
    assert impressao(a) != impressao(Registro("1", {"x": 1, "y": "é"}, quadrado(-48.1), 1721000))


def test_hora_sem_fuso_e_recusada():
    with pytest.raises(ValueError, match="fuso"):
        Coleta("x", "https://x", datetime(2026, 1, 1), b"")


def test_proposta_fica_fora_das_migrations_e_nada_no_sistema_a_usa():
    assert not list((RAIZ / "supabase/migrations").glob("*fontes_publicas*"))
    usa = [p.name for p in (RAIZ / "src").glob("*.py")
           if p.name != "proveniencia.py" and ("proveniencia" in p.read_text("utf-8") and "fontes_publicas" in p.read_text("utf-8"))]
    assert usa == []


@pytest.fixture
def banco():
    import psycopg

    nome = f"geo_{uuid.uuid4().hex[:10]}"
    with psycopg.connect(DSN, autocommit=True) as adm:
        if not adm.execute("SELECT 1 FROM pg_available_extensions WHERE name = 'postgis'").fetchone():
            assert not os.environ.get("CI"), "o CI precisa da imagem com PostGIS"
            pytest.skip("servidor sem PostGIS")
        adm.execute(f"CREATE DATABASE {nome}")
    try:
        with psycopg.connect(DSN, dbname=nome, autocommit=True) as conn:
            for papel in ("anon", "authenticated", "service_role"):
                conn.execute(f"DO $$ BEGIN CREATE ROLE {papel} NOLOGIN; EXCEPTION WHEN duplicate_object THEN NULL; END $$")
            conn.execute("ALTER ROLE service_role BYPASSRLS")
            conn.execute((PROPOSTA / "023_fontes_publicas_geo.sql").read_text("utf-8"))
            yield conn
    finally:
        with psycopg.connect(DSN, autocommit=True) as adm:
            adm.execute(f"DROP DATABASE {nome} WITH (FORCE)")


def cadastrar(conn, ident="camada_sintetica", campos=("nome",), **troca):
    linha = {"nome": "Camada", "orgao": "Órgão", "pagina": "https://exemplo.gov.br", "licenca": "CC BY 4.0",
             "url": "https://creativecommons.org/licenses/by/4.0/", "uso": "permitido", **troca}
    conn.execute(
        "INSERT INTO fontes_publicas.fonte (id, nome, orgao, pagina_oficial, licenca, licenca_url, licenca_lida_em,"
        " uso_comercial, credito, frequencia, campos_permitidos) VALUES (%s, %s, %s, %s, %s, %s, '2026-12-27', %s, 'Órgão',"
        " 'mensal', %s)", (ident, linha["nome"], linha["orgao"], linha["pagina"], linha["licenca"], linha["url"], linha["uso"], list(campos)))


@com_banco
def test_historico_repeticao_e_origem_em_cada_registro(banco):
    cadastrar(banco)
    r = [Registro(str(i), {"nome": f"n{i}"}, quadrado(-48 + i / 10), 1721000) for i in range(10)]
    assert gravar(banco, coleta(b"1", data_base=date(2026, 12, 1)), r)["novos"] == 10
    segunda = gravar(banco, coleta(b"1", data_base=date(2026, 12, 1)), r)
    assert (segunda["iguais"], segunda["novos"], segunda["mudaram"]) == (10, 0, 0)
    terceira = gravar(banco, coleta(b"2"), [Registro("0", {"nome": "outro"}, quadrado(-48), 1721000), *r[1:9]])
    assert (terceira["mudaram"], terceira["encerrados"], terceira["iguais"]) == (1, 1, 8)
    assert banco.execute("SELECT count(*) FROM fontes_publicas.feicao").fetchone()[0] == 11  # nada foi apagado
    linhas = banco.execute("SELECT chave_na_fonte, licenca, url_coleta, data_base, coletada_em, sha256_arquivo,"
                           " sha256_registro FROM fontes_publicas.vigente ORDER BY 1").fetchall()
    assert len(linhas) == 9 and all(len(x[5]) == len(x[6]) == 64 and x[1] and x[2] and x[4] for x in linhas)
    assert linhas[0][3] is None  # a fonte não informou a data-base, e ninguém inventou


@com_banco
def test_arquivo_cortado_nao_encerra_a_camada(banco):
    cadastrar(banco)
    r = [Registro(str(i), {"nome": "n"}, quadrado()) for i in range(10)]
    gravar(banco, coleta(), r)
    with pytest.raises(ValueError, match="sumiram 7 de 10"):
        gravar(banco, coleta(b"2"), r[:3])
    assert banco.execute("SELECT count(*) FROM fontes_publicas.vigente").fetchone()[0] == 10
    assert banco.execute("SELECT count(*) FROM fontes_publicas.coleta").fetchone()[0] == 1


@com_banco
@pytest.mark.parametrize("registro,motivo", [
    (Registro("1", {"cpf": "0"}), "campo não permitido"),
    (Registro("1", {"nome": "n"}, {"type": "Point", "coordinates": [-10.2, -48.3]}), "geometria_no_brasil"),
    (Registro("1", {"nome": "n"}, {"type": "Point", "coordinates": [790000, 8870000]}), "geometria_no_brasil"),
    (Registro("1", {"nome": "n"}, {"type": "Polygon", "coordinates": [[[-48, -10], [-47, -9], [-47, -10], [-48, -9], [-48, -10]]]}), "geometria_valida"),
])
def test_recusa_registro_ruim_sem_deixar_rastro(banco, registro, motivo):
    cadastrar(banco)
    with pytest.raises(Exception, match=motivo):
        gravar(banco, coleta(), [Registro("0", {"nome": "bom"}, quadrado()), registro])
    assert banco.execute("SELECT count(*) FROM fontes_publicas.coleta").fetchone()[0] == 0


@com_banco
def test_banco_barra_dado_de_pessoa_licenca_vazia_e_chave_no_endereco(banco):
    import psycopg

    cadastrar(banco, campos=("autuado",))
    with pytest.raises(psycopg.errors.CheckViolation, match="sem_dado_de_pessoa"):
        gravar(banco, coleta(), [Registro("1", {"autuado": "x"})])
    with pytest.raises(psycopg.errors.CheckViolation, match="licenca_tem_endereco"):
        cadastrar(banco, "sem_licenca", url=None)
    with pytest.raises(psycopg.errors.CheckViolation):
        registrar_falha(banco, "camada_sintetica", "https://x.gov.br/?token=abc", AGORA, OSError())
    cid = registrar_falha(banco, "camada_sintetica", "https://x.gov.br/", AGORA, OSError("https://x?token=abc"))
    assert banco.execute("SELECT motivo FROM fontes_publicas.coleta WHERE id = %s", (cid,)).fetchone() == ("OSError",)


@com_banco
def test_malha_do_tocantins_entra_com_a_area_oficial(banco):
    cadastrar(banco, "ibge_malha", ("nome",))
    g = json.loads(MALHA)
    regs = [Registro(f["properties"]["codarea"], {"nome": f["properties"]["nome"]}, f["geometry"],
                     int(f["properties"]["codarea"])) for f in g["features"]]
    gravar(banco, Coleta("ibge_malha", URL, AGORA, MALHA), regs)
    n, km2, fora = banco.execute(
        "SELECT count(*), sum(extensions.ST_Area(geom::extensions.geography)) / 1e6,"
        " count(*) FILTER (WHERE NOT extensions.ST_CoveredBy(geom, extensions.ST_MakeEnvelope(-50.75, -13.47, -45.69, -5.16, 4674)))"
        " FROM fontes_publicas.vigente").fetchone()
    assert (n, fora) == (139, 0)
    assert km2 == pytest.approx(277423.627, rel=0.002)  # área que o IBGE informa para o estado


@com_banco
def test_so_o_servidor_acessa_e_nem_ele_apaga(banco):
    import psycopg

    cadastrar(banco)
    for papel in ("anon", "authenticated"):
        with pytest.raises(psycopg.errors.InsufficientPrivilege), banco.transaction():
            banco.execute(f"SET LOCAL ROLE {papel}")
            banco.execute("SELECT * FROM fontes_publicas.vigente")
    with banco.transaction():
        banco.execute("SET LOCAL ROLE service_role")
        gravar(banco, coleta(), [Registro("1", {"nome": "n"}, quadrado())])
        assert banco.execute("SELECT count(*) FROM fontes_publicas.vigente").fetchone()[0] == 1
    with pytest.raises(psycopg.errors.InsufficientPrivilege), banco.transaction():
        banco.execute("SET LOCAL ROLE service_role")
        banco.execute("DELETE FROM fontes_publicas.feicao")
    assert all(ok for _, ok in banco.execute((PROPOSTA / "023_verificar.sql").read_text("utf-8")).fetchall())


@com_banco
def test_reverter_recusa_com_dado_e_limpa_quando_vazio(banco):
    volta = (PROPOSTA / "023_reverter.sql").read_text("utf-8")
    cadastrar(banco)
    with pytest.raises(Exception, match="tem dados"):
        banco.execute(volta)
    banco.execute("ROLLBACK")
    banco.execute("DELETE FROM fontes_publicas.fonte")
    banco.execute(volta)
    assert banco.execute("SELECT to_regnamespace('fontes_publicas')").fetchone()[0] is None
    assert banco.execute("SELECT 1 FROM pg_extension WHERE extname = 'postgis'").fetchone()
