"""RLS verificado num Postgres de verdade, não lendo o texto do ``.sql`` (#112).

Precisa de ``RLS_TEST_DSN`` apontando para um servidor DESCARTÁVEL (superusuário):
o teste cria e apaga um banco próprio. No GitLab CI o serviço ``postgres`` provê
o DSN. Sem a variável, os testes são pulados.
"""

from __future__ import annotations

import os
import uuid
from pathlib import Path

import pytest

DSN = os.environ.get("RLS_TEST_DSN", "").strip()
pytestmark = pytest.mark.skipif(not DSN, reason="RLS_TEST_DSN ausente — sem Postgres descartável")

MIGRATIONS = Path(__file__).resolve().parents[1] / "supabase" / "migrations"
G = "viabilidade_graph"

# O mínimo que o Supabase fornece e as migrations usam.
STUB_SUPABASE = """
DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='anon') THEN CREATE ROLE anon NOLOGIN; END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN CREATE ROLE authenticated NOLOGIN; END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='service_role') THEN CREATE ROLE service_role NOLOGIN BYPASSRLS; END IF;
END $$;
CREATE SCHEMA auth;
CREATE FUNCTION auth.uid() RETURNS uuid LANGUAGE sql STABLE AS
  $$ SELECT nullif(current_setting('request.jwt.claim.sub', true), '')::uuid $$;
CREATE SCHEMA storage;
CREATE TABLE storage.buckets (id text PRIMARY KEY, name text, public boolean,
  file_size_limit bigint, allowed_mime_types text[]);
CREATE TABLE storage.objects (id uuid PRIMARY KEY DEFAULT gen_random_uuid(), bucket_id text, name text);
ALTER TABLE storage.objects ENABLE ROW LEVEL SECURITY;
GRANT USAGE ON SCHEMA auth, storage TO anon, authenticated, service_role;
GRANT ALL ON storage.objects TO anon, authenticated, service_role;
"""

# Observado no banco em 2026-12-25: só estas estão refletidas lá, e a policy
# que abre `operadores` para anon continua ativa.
PRODUCAO = ["001", "002", "009", "003_harden", "004", "005", "006", "008", "010"]
ANON_LE_OPERADORES = f"""
GRANT SELECT ON {G}.operadores TO anon;
CREATE POLICY operadores_read_anon ON {G}.operadores FOR SELECT TO anon USING (true);
"""
RESTANTES = ["011", "012", "013", "014", "015", "016", "017", "018"]

PAPEIS = {p: str(uuid.uuid4()) for p in ("leitor", "operador", "supervisor", "admin")}
INTRUSO = str(uuid.uuid4())
INATIVO = str(uuid.uuid4())


def _aplica(conn, prefixos):
    for prefixo in prefixos:
        (arquivo,) = MIGRATIONS.glob(f"{prefixo}_*.sql")
        conn.execute(arquivo.read_text(encoding="utf-8"))


def _semeia(conn):
    for papel, uid in PAPEIS.items():
        conn.execute(f"INSERT INTO {G}.operadores (user_id, nome, papel) VALUES (%s, %s, %s)", (uid, papel, papel))
    conn.execute(f"INSERT INTO {G}.operadores (user_id, nome, papel, ativo) VALUES (%s, 'x', 'admin', false)", (INATIVO,))
    pid = conn.execute(
        f"INSERT INTO {G}.projects (razao_social, municipio, setor) VALUES ('Sintética', 'Palmas', 'x') RETURNING id"
    ).fetchone()[0]
    proc = conn.execute(f"INSERT INTO {G}.processos (project_id) VALUES (%s) RETURNING id", (pid,)).fetchone()[0]
    conn.execute(f"INSERT INTO {G}.processo_movimentacoes (processo_id) VALUES (%s)", (proc,))
    conn.execute(
        f"INSERT INTO {G}.processo_anexos (processo_id, nome_arquivo, storage_path) VALUES (%s, 'a.pdf', 'a')", (proc,))
    conn.execute("INSERT INTO storage.objects (bucket_id, name) VALUES ('processos-anexos', 'a')")
    return pid, proc


def _banco(prefixos, extra=""):
    psycopg = pytest.importorskip("psycopg")
    from psycopg import conninfo, sql

    nome = f"rls_{uuid.uuid4().hex[:12]}"
    admin = psycopg.connect(DSN, autocommit=True)
    admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(nome)))
    conn = psycopg.connect(conninfo.make_conninfo(DSN, dbname=nome), autocommit=True)
    try:
        conn.execute(STUB_SUPABASE)
        _aplica(conn, PRODUCAO)
        conn.execute(ANON_LE_OPERADORES)
        _aplica(conn, prefixos)
        ids = _semeia(conn)
        yield conn, ids
    finally:
        conn.close()
        admin.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(nome)))
        admin.close()


@pytest.fixture(scope="module", params=[["019"], RESTANTES + ["019"], ["019", "019"]],
                ids=["producao+019", "todas+019", "019-reaplicada"])
def corrigido(request):
    yield from _banco(request.param)


@pytest.fixture(scope="module", params=[[], RESTANTES], ids=["producao", "todas-ate-018"])
def vulneravel(request):
    yield from _banco(request.param)


def _como(conn, role, uid, comando, params=()):
    """Executa como o PostgREST executaria e desfaz. Devolve linhas afetadas
    ou ``None`` quando o banco nega."""
    import psycopg

    try:
        with conn.transaction(force_rollback=True):
            conn.execute(f"SET LOCAL ROLE {role}")
            conn.execute("SELECT set_config('request.jwt.claim.sub', %s, true)", (uid or "",))
            return conn.execute(comando, params).rowcount
    except psycopg.errors.InsufficientPrivilege:
        return None


VIRA_ADMIN = f"INSERT INTO {G}.operadores (user_id, nome, papel) VALUES (%s, 'intruso', 'admin')"
SENSIVEIS = [f"{G}.operadores", f"{G}.processos", f"{G}.processo_movimentacoes",
             f"{G}.processo_anexos", "storage.objects"]


def test_controle_antes_da_019_conta_nova_vira_admin(vulneravel):
    """Prova que o teste enxerga o furo: sem a 019, a autopromoção funciona."""
    conn, _ = vulneravel
    assert _como(conn, "authenticated", INTRUSO, VIRA_ADMIN, (INTRUSO,)) == 1
    assert _como(conn, "authenticated", INTRUSO, f"SELECT 1 FROM {G}.processos") == 1


def test_conta_sem_vinculo_nao_vira_operador(corrigido):
    conn, _ = corrigido
    assert _como(conn, "authenticated", INTRUSO, VIRA_ADMIN, (INTRUSO,)) is None


@pytest.mark.parametrize("papel", list(PAPEIS))
def test_operador_nao_muda_o_proprio_papel(corrigido, papel):
    conn, _ = corrigido
    assert _como(conn, "authenticated", PAPEIS[papel], f"UPDATE {G}.operadores SET papel = 'admin'") is None


@pytest.mark.parametrize("tabela", SENSIVEIS)
@pytest.mark.parametrize("role,uid", [("anon", None), ("authenticated", INTRUSO), ("authenticated", INATIVO)],
                         ids=["anon", "sem-vinculo", "inativo"])
def test_quem_nao_e_da_equipe_nao_le(corrigido, tabela, role, uid):
    conn, _ = corrigido
    linhas = _como(conn, role, uid, f"SELECT 1 FROM {tabela}")
    if uid == INATIVO and tabela.endswith("operadores"):
        assert linhas == 1  # só a própria linha
    else:
        assert not linhas


def test_operador_le_so_a_propria_linha(corrigido):
    conn, _ = corrigido
    assert _como(conn, "authenticated", PAPEIS["admin"], f"SELECT 1 FROM {G}.operadores") == 1


@pytest.mark.parametrize("papel,nivel", [("leitor", 1), ("operador", 2), ("supervisor", 3), ("admin", 4)])
def test_fluxo_da_api_continua_com_o_papel_da_rota(corrigido, papel, nivel):
    """Mesmos mínimos dos ``require_role`` em /processos."""
    conn, (pid, proc) = corrigido
    uid = PAPEIS[papel]

    def pode(comando, params=()):
        return bool(_como(conn, "authenticated", uid, comando, params))

    assert pode(f"SELECT 1 FROM {G}.processos")
    assert pode(f"INSERT INTO {G}.processos (project_id) VALUES (%s) RETURNING id", (pid,))
    assert pode(f"UPDATE {G}.processos SET responsavel = 'x' RETURNING id")
    assert pode(f"INSERT INTO {G}.processo_movimentacoes (processo_id) VALUES (%s) RETURNING id", (proc,))
    assert pode(f"SELECT 1 FROM {G}.processo_anexos")
    assert pode("SELECT 1 FROM storage.objects")
    novo_anexo = (f"INSERT INTO {G}.processo_anexos (processo_id, nome_arquivo, storage_path) "
                  "VALUES (%s, 'b', 'b') RETURNING id")
    assert pode(novo_anexo, (proc,)) is (nivel >= 2)
    assert pode("INSERT INTO storage.objects (bucket_id, name) VALUES ('processos-anexos', 'b')") is (nivel >= 2)
    assert pode(f"DELETE FROM {G}.processo_anexos") is (nivel >= 3)
    assert pode("DELETE FROM storage.objects") is (nivel >= 3)
    # a linha do tempo é registro permanente
    assert not pode(f"DELETE FROM {G}.processo_movimentacoes")
    assert not pode(f"DELETE FROM {G}.processos")


def test_backend_service_role_continua_pleno(corrigido):
    conn, _ = corrigido
    assert _como(conn, "service_role", None, VIRA_ADMIN, (INTRUSO,)) == 1
    assert _como(conn, "service_role", None, f"SELECT 1 FROM {G}.operadores") == 5


# ---------------------------------------------------------------------------
# Propostas: a API grava e lê no schema de verdade (502 em /proposals)
# ---------------------------------------------------------------------------

class _ClientPostgres:
    """Mesma interface de ``db.SupabaseRest``, falando com o banco do teste."""

    def __init__(self, conn, role="service_role", uid=None):
        self.conn, self.role, self.uid = conn, role, uid

    def _entra(self, cur):
        from psycopg import sql

        cur.execute(sql.SQL("SET LOCAL ROLE {}").format(sql.Identifier(self.role)))
        cur.execute("SELECT set_config('request.jwt.claim.sub', %s, true)", (self.uid or "",))

    def insert(self, table, rows):
        import httpx
        import psycopg
        from psycopg import sql
        from psycopg.rows import dict_row
        from psycopg.types.json import Jsonb

        saida = []
        try:
            with self.conn.transaction(), self.conn.cursor(row_factory=dict_row) as cur:
                self._entra(cur)
                for row in rows if isinstance(rows, list) else [rows]:
                    valores = [Jsonb(v) if isinstance(v, (dict, list)) else v for v in row.values()]
                    saida.append(cur.execute(sql.SQL("INSERT INTO {} ({}) VALUES ({}) RETURNING *").format(
                        sql.Identifier(G, table), sql.SQL(",").join(map(sql.Identifier, row)),
                        sql.SQL(",").join([sql.Placeholder()] * len(row))), valores).fetchone())
        except psycopg.Error as exc:
            raise httpx.HTTPError(str(exc))
        return saida

    def select(self, table, params=None):
        from psycopg import sql
        from psycopg.rows import dict_row

        filtros = {k: v[3:] for k, v in (params or {}).items() if str(v).startswith("eq.")}
        onde = sql.SQL(" AND ").join(
            [sql.SQL("{}::text = {}").format(sql.Identifier(k), sql.Placeholder()) for k in filtros] or [sql.SQL("true")])
        with self.conn.transaction(), self.conn.cursor(row_factory=dict_row) as cur:
            self._entra(cur)
            return cur.execute(sql.SQL("SELECT * FROM {} WHERE {}").format(sql.Identifier(G, table), onde),
                               list(filtros.values())).fetchall()


@pytest.fixture(scope="module", params=[["020"], ["003_proposals", "020"], ["020", "020"]],
                ids=["producao+020", "com-003+020", "020-reaplicada"])
def com_propostas(request):
    yield from _banco(request.param)


def test_intake_grava_e_proposals_le(com_propostas, monkeypatch, auth_ok):
    from fastapi.testclient import TestClient

    from src.api import app

    conn, _ = com_propostas
    monkeypatch.setattr("src.db.get_client", lambda: _ClientPostgres(conn))
    api = TestClient(app)
    criada = api.post("/intake", json={"titulo": "Proposta sintética", "municipio": "Palmas",
                                       "setor": "servicos", "porte": "ME"})
    assert criada.status_code == 200, criada.text
    pid = criada.json()["proposal_id"]
    assert criada.json()["documents_gerados"] > 0
    lista = api.get("/proposals")
    assert lista.status_code == 200 and lista.json()["proposals"][0]["municipio"] == "Palmas"
    detalhe = api.get(f"/proposals/{pid}")
    assert detalhe.status_code == 200 and detalhe.json()["documents"]


@pytest.mark.parametrize("tabela", ["proposals", "proposal_documents"])
@pytest.mark.parametrize("role,uid", [("anon", None), ("authenticated", PAPEIS["admin"])], ids=["anon", "jwt"])
def test_propostas_so_pelo_backend(com_propostas, tabela, role, uid):
    conn, _ = com_propostas
    assert _como(conn, role, uid, f"SELECT 1 FROM {G}.{tabela}") is None


# ---------------------------------------------------------------------------
# Pacote de aplicação: verificação e reversão também são provadas
# ---------------------------------------------------------------------------

SUPABASE = MIGRATIONS.parent


def _sql(caminho):
    return (SUPABASE / caminho).read_text(encoding="utf-8")


def _reprovadas(conn, numero):
    return [nome for nome, ok in conn.execute(_sql(f"verificacao/{numero}.sql")).fetchall() if ok is not True]


def _policies(conn):
    return conn.execute(
        "SELECT schemaname, tablename, policyname, roles::text, cmd, qual, with_check FROM pg_policies "
        "WHERE NOT 'anon' = ANY (roles) ORDER BY 1, 2, 3").fetchall()


@pytest.fixture()
def banco_atual():
    yield from _banco([])


def test_019_verifica_e_reverte(banco_atual):
    conn, _ = banco_atual
    antes = _policies(conn)
    assert _reprovadas(conn, "019")
    _aplica(conn, ["019"])
    assert _reprovadas(conn, "019") == []
    conn.execute(_sql("rollback/019_reverter.sql"))
    assert _policies(conn) == antes
    assert _como(conn, "authenticated", PAPEIS["operador"], f"SELECT 1 FROM {G}.processos") == 1


def test_020_verifica_e_reverte_so_vazia(banco_atual):
    import psycopg

    conn, _ = banco_atual
    assert _reprovadas(conn, "020")
    _aplica(conn, ["020"])
    assert _reprovadas(conn, "020") == []
    conn.execute(f"INSERT INTO {G}.proposals (titulo) VALUES ('sintética')")
    with pytest.raises(psycopg.errors.RaiseException):
        conn.execute(_sql("rollback/020_reverter.sql"))
    conn.execute("ROLLBACK")
    assert conn.execute(f"SELECT count(*) FROM {G}.proposals").fetchone()[0] == 1
    conn.execute(f"DELETE FROM {G}.proposals")
    conn.execute(_sql("rollback/020_reverter.sql"))
    assert conn.execute(f"SELECT to_regclass('{G}.proposals')").fetchone()[0] is None


# ---------------------------------------------------------------------------
# 021 (proposta): acesso separado por projeto dentro da equipe
# ---------------------------------------------------------------------------

class _ClientOperador(_ClientPostgres):
    """O que ``ctx.client`` é na API: PostgREST com o JWT do operador."""

    def _executa(self, montar):
        import httpx
        import psycopg
        from psycopg.rows import dict_row

        try:
            with self.conn.transaction(), self.conn.cursor(row_factory=dict_row) as cur:
                self._entra(cur)
                return montar(cur)
        except psycopg.Error as exc:
            resp = httpx.Response(403, request=httpx.Request("POST", "http://banco"))
            raise httpx.HTTPStatusError(str(exc), request=resp.request, response=resp)

    def _onde(self, params):
        from psycopg import sql

        filtros = {k: v[3:] for k, v in (params or {}).items() if str(v).startswith("eq.")}
        return (sql.SQL(" AND ").join([sql.SQL("{}::text = {}").format(sql.Identifier(k), sql.Placeholder())
                                       for k in filtros] or [sql.SQL("true")]), list(filtros.values()))

    def update(self, table, params=None, patch=None):
        from psycopg import sql
        from psycopg.types.json import Jsonb

        onde, valores = self._onde(params)
        novos = [Jsonb(v) if isinstance(v, (dict, list)) else v for v in patch.values()]
        comando = sql.SQL("UPDATE {} SET {} WHERE {} RETURNING *").format(
            sql.Identifier(G, table),
            sql.SQL(",").join(sql.SQL("{} = {}").format(sql.Identifier(k), sql.Placeholder()) for k in patch), onde)
        return self._executa(lambda cur: cur.execute(comando, novos + valores).fetchall())

    def delete(self, table, params=None):
        from psycopg import sql

        onde, valores = self._onde(params)
        comando = sql.SQL("DELETE FROM {} WHERE {} RETURNING *").format(sql.Identifier(G, table), onde)
        return self._executa(lambda cur: cur.execute(comando, valores).fetchall())

    def rpc(self, fn, payload=None):
        from psycopg import sql

        comando = sql.SQL("SELECT {}({}) AS r").format(
            sql.Identifier(G, fn),
            sql.SQL(",").join(sql.SQL("{} => {}").format(sql.Identifier(k), sql.Placeholder()) for k in payload))
        return self._executa(lambda cur: cur.execute(comando, list(payload.values())).fetchone()["r"])


ANA, BIA = str(uuid.uuid4()), str(uuid.uuid4())


def _equipe(conn, monkeypatch):
    """Duas operadoras, um projeto e um processo assumido por cada uma."""
    from src import processos

    monkeypatch.setattr("src.db.get_service_role_client", lambda *a, **k: _ClientOperador(conn))
    donos = {}
    for uid, nome in ((ANA, "Ana"), (BIA, "Bia")):
        conn.execute(f"INSERT INTO {G}.operadores (user_id, nome, papel) VALUES (%s, %s, 'operador') "
                     "ON CONFLICT DO NOTHING", (uid, nome))
        pid = conn.execute(f"INSERT INTO {G}.projects (razao_social, municipio, setor) "
                           "VALUES (%s, 'Palmas', 'x') RETURNING id", (nome,)).fetchone()[0]
        proc = conn.execute(f"INSERT INTO {G}.processos (project_id) VALUES (%s) RETURNING id", (pid,)).fetchone()[0]
        conn.execute(f"INSERT INTO {G}.processo_anexos (processo_id, nome_arquivo, storage_path) "
                     "VALUES (%s, 'a.pdf', %s)", (proc, f"{proc}/a.pdf"))
        conn.execute("INSERT INTO storage.objects (bucket_id, name) VALUES ('processos-anexos', %s)",
                     (f"{proc}/a.pdf",))
        processos.assumir(_ClientOperador(conn, "authenticated", uid), str(proc), nome)
        donos[nome] = (str(pid), str(proc))
    return donos


@pytest.fixture(params=[["019", "021"], RESTANTES + ["019", "021"], ["019", "021", "021"]],
                ids=["producao+021", "todas+021", "021-reaplicada"])
def separado(request, monkeypatch):
    for conn, ids in _banco(request.param):
        yield conn, ids, _equipe(conn, monkeypatch)


@pytest.fixture()
def so_019():
    yield from _banco(["019"])


def test_controle_so_com_019_a_equipe_le_tudo_e_nao_abre_processo(so_019, monkeypatch):
    """Estado de hoje: Bia lê o processo de Ana, e nem o admin abre processo,
    porque ``projects`` volta vazio para o JWT."""
    from src import processos

    conn, (pid, _) = so_019
    donos = _equipe(conn, monkeypatch)
    bia = _ClientOperador(conn, "authenticated", BIA)
    assert bia.select("processo_anexos", {"processo_id": f"eq.{donos['Ana'][1]}"})
    admin = _ClientOperador(conn, "authenticated", PAPEIS["admin"])
    with pytest.raises(ValueError, match="Projeto não encontrado"):
        processos.criar_processo(admin, str(pid))
    assert processos.detalhar_processo(admin, donos["Ana"][1])["projeto"] is None


def test_operadora_ve_o_proprio_e_nao_o_alheio(separado):
    from src import processos

    conn, _, donos = separado
    bia = _ClientOperador(conn, "authenticated", BIA)
    meu = processos.detalhar_processo(bia, donos["Bia"][1])
    assert meu["projeto"] and meu["anexos"] and meu["movimentacoes"]
    assert processos.detalhar_processo(bia, donos["Ana"][1]) is None
    for tabela in ("processo_anexos", "processo_movimentacoes"):
        assert not bia.select(tabela, {"processo_id": f"eq.{donos['Ana'][1]}"})
    assert not bia.select("projects", {"id": f"eq.{donos['Ana'][0]}"})
    arquivos = "SELECT 1 FROM storage.objects WHERE name = %s"
    assert _como(conn, "authenticated", BIA, arquivos, (f"{donos['Ana'][1]}/a.pdf",)) == 0
    assert _como(conn, "authenticated", BIA, arquivos, (f"{donos['Bia'][1]}/a.pdf",)) == 1


def test_operadora_nao_altera_o_alheio(separado):
    conn, _, donos = separado
    pid, proc = donos["Ana"]
    toma = f"UPDATE {G}.processos SET responsavel = 'Bia' WHERE id = %s"
    assert _como(conn, "authenticated", BIA, toma, (proc,)) == 0
    nota = f"INSERT INTO {G}.processo_movimentacoes (processo_id) VALUES (%s)"
    assert _como(conn, "authenticated", BIA, nota, (proc,)) is None
    arquivo = "INSERT INTO storage.objects (bucket_id, name) VALUES ('processos-anexos', %s)"
    assert _como(conn, "authenticated", BIA, arquivo, (f"{proc}/x",)) is None
    posse = (f"INSERT INTO {G}.project_operadores (project_id, operador_id) "
             f"SELECT %s, id FROM {G}.operadores WHERE nome = 'Bia'")
    assert _como(conn, "authenticated", BIA, posse, (pid,)) is None
    # nem repassa o próprio processo direto a outra pessoa, sem a gestão
    repassa = f"UPDATE {G}.processos SET responsavel = 'Ana' WHERE id = %s"
    assert _como(conn, "authenticated", BIA, repassa, (donos["Bia"][1],)) is None


def test_fila_aparece_mas_documento_so_depois_de_assumir(separado):
    from src import processos

    conn, (_, na_fila), _ = separado
    bia = _ClientOperador(conn, "authenticated", BIA)
    antes = processos.detalhar_processo(bia, str(na_fila))
    assert antes and antes["anexos"] == [] and antes["projeto"] is None
    processos.assumir(bia, str(na_fila), "Bia")
    depois = processos.detalhar_processo(bia, str(na_fila))
    assert depois["anexos"] and depois["projeto"]
    processos.devolver_fila(bia, str(na_fila), autor="Bia")
    assert processos.detalhar_processo(bia, str(na_fila))["projeto"] is None


@pytest.mark.parametrize("papel", ["supervisor", "admin"])
def test_gestao_ve_tudo_e_abre_processo(separado, papel):
    from src import processos

    conn, (pid, _), donos = separado
    chefe = _ClientOperador(conn, "authenticated", PAPEIS[papel])
    assert processos.criar_processo(chefe, str(pid), autor=papel)["status"] == "recebido"
    for _, proc in donos.values():
        assert processos.detalhar_processo(chefe, proc)["projeto"]
    assert processos.assumir(chefe, donos["Ana"][1], "Bia", forcar=True)["responsavel"] == "Bia"
    assert processos.detalhar_processo(_ClientOperador(conn, "authenticated", ANA), donos["Ana"][1]) is None


def test_checklist_e_o_unico_campo_do_projeto_gravavel(separado):
    conn, _, donos = separado
    pid = donos["Bia"][0]
    assert _como(conn, "authenticated", BIA,
                 f"UPDATE {G}.projects SET documentacao_status = '{{}}' WHERE id = %s", (pid,)) == 1
    assert _como(conn, "authenticated", BIA,
                 f"UPDATE {G}.projects SET razao_social = 'x' WHERE id = %s", (pid,)) is None


def test_nome_repetido_entre_ativos_e_recusado(separado):
    import psycopg

    conn, _, _ = separado
    with pytest.raises(psycopg.errors.UniqueViolation):
        conn.execute(f"INSERT INTO {G}.operadores (user_id, nome) VALUES (%s, ' ana ')", (str(uuid.uuid4()),))


@pytest.mark.parametrize("uid,papel,dono,esperado", [
    (BIA, "operador", "Bia", True), (BIA, "operador", "Ana", False),
    (INTRUSO, "operador", "Ana", False), (PAPEIS["admin"], "admin", "Ana", True)],
    ids=["propria", "alheia", "sem-vinculo", "gestao"])
def test_rota_de_dossie_confere_a_posse(separado, uid, papel, dono, esperado):
    from fastapi import HTTPException

    from src import auth

    conn, _, donos = separado
    ctx = auth.AuthCtx(user={"id": uid}, operador={"papel": papel}, token="t",
                       client=_ClientOperador(conn, "authenticated", uid))
    confere = auth.require_project("leitor")
    if esperado:
        assert confere(donos[dono][0], ctx) is ctx
    else:
        with pytest.raises(HTTPException) as erro:
            confere(donos[dono][0], ctx)
        assert erro.value.status_code == 404


def test_021_reverte_para_a_019(banco_atual):
    conn, _ = banco_atual
    _aplica(conn, ["019"])
    antes = _policies(conn)
    _aplica(conn, ["021"])
    conn.execute(_sql("rollback/021_reverter.sql"))
    assert [p for p in _policies(conn) if p[1] != "project_operadores"] == antes


def test_operador_nao_abre_processo_sobre_projeto_sem_dono(separado):
    """Projeto salvo sem processo é da gestão (decisão de 2026-12-25)."""
    from src import processos

    conn, _, donos = separado
    solto = conn.execute(f"INSERT INTO {G}.projects (razao_social, municipio, setor) "
                         "VALUES ('Solto', 'Palmas', 'x') RETURNING id").fetchone()[0]
    bia = _ClientOperador(conn, "authenticated", BIA)
    with pytest.raises(ValueError, match="Projeto não encontrado"):
        processos.criar_processo(bia, str(solto))
    assert processos.criar_processo(bia, donos["Bia"][0])["status"] == "recebido"


# ---------------------------------------------------------------------------
# 022: leitor somente leitura dos proprios (sem fila/criar/assumir/devolver)
# ---------------------------------------------------------------------------

@pytest.fixture(params=[["019", "020", "021", "022"],
                        RESTANTES + ["019", "020", "021", "022"],
                        ["019", "020", "021", "022", "022"]],
                ids=["producao+022", "todas+022", "022-reaplicada"])
def leitor_restrito(request):
    for conn, ids in _banco(request.param):
        pid, fila = ids
        proprios = {}
        for papel in ("leitor", "operador"):
            proc = conn.execute(
                f"INSERT INTO {G}.processos (project_id, responsavel) VALUES (%s, %s) RETURNING id",
                (pid, papel)).fetchone()[0]
            conn.execute(
                f"INSERT INTO {G}.processo_anexos (processo_id, nome_arquivo, storage_path) "
                "VALUES (%s, 'a.pdf', %s)", (proc, f"{proc}/a.pdf"))
            conn.execute(
                "INSERT INTO storage.objects (bucket_id, name) VALUES ('processos-anexos', %s)",
                (f"{proc}/a.pdf",))
            proprios[papel] = proc
        yield conn, pid, fila, proprios


def test_022_leitor_ve_somente_proprio_sem_fila(leitor_restrito):
    conn, _, fila, proprios = leitor_restrito
    uid = PAPEIS["leitor"]
    assert _como(conn, "authenticated", uid, f"SELECT 1 FROM {G}.processos") == 1
    assert _como(conn, "authenticated", uid,
                 f"SELECT 1 FROM {G}.processos WHERE id = %s", (proprios["leitor"],)) == 1
    assert _como(conn, "authenticated", uid,
                 f"SELECT 1 FROM {G}.processos WHERE id = %s", (fila,)) == 0
    assert _como(conn, "authenticated", uid,
                 f"SELECT 1 FROM {G}.processos WHERE id = %s", (proprios["operador"],)) == 0
    assert _como(conn, "authenticated", uid, f"SELECT 1 FROM {G}.processo_anexos") == 1
    assert _como(conn, "authenticated", uid,
                 "SELECT 1 FROM storage.objects WHERE bucket_id = 'processos-anexos' "
                 "AND name LIKE %s", (f"{proprios['leitor']}/%",)) == 1
    assert _como(conn, "authenticated", uid,
                 "SELECT 1 FROM storage.objects WHERE bucket_id = 'processos-anexos' "
                 "AND name LIKE %s", (f"{proprios['operador']}/%",)) == 0


def test_022_leitor_nao_cria_assume_devolve_nem_escreve(leitor_restrito):
    conn, pid, fila, proprios = leitor_restrito
    uid = PAPEIS["leitor"]
    meu = proprios["leitor"]
    assert not _como(conn, "authenticated", uid,
                     f"INSERT INTO {G}.processos (project_id, responsavel) VALUES (%s, 'leitor')",
                     (pid,))
    assert not _como(conn, "authenticated", uid,
                     f"UPDATE {G}.processos SET responsavel = 'leitor' WHERE id = %s", (fila,))
    assert not _como(conn, "authenticated", uid,
                     f"UPDATE {G}.processos SET responsavel = NULL WHERE id = %s", (meu,))
    assert not _como(conn, "authenticated", uid,
                     f"INSERT INTO {G}.processo_movimentacoes (processo_id) VALUES (%s)", (meu,))
    assert not _como(conn, "authenticated", uid,
                     f"INSERT INTO {G}.processo_anexos (processo_id, nome_arquivo, storage_path) "
                     "VALUES (%s, 'b.pdf', 'b')", (meu,))
    assert not _como(conn, "authenticated", uid,
                     "INSERT INTO storage.objects (bucket_id, name) VALUES ('processos-anexos', %s)",
                     (f"{meu}/b.pdf",))


def test_022_operador_mantem_fila_e_movimentacao(leitor_restrito):
    conn, pid, fila, proprios = leitor_restrito
    uid = PAPEIS["operador"]
    assert _como(conn, "authenticated", uid,
                 f"SELECT 1 FROM {G}.processos WHERE id = %s", (fila,)) == 1
    assert _como(conn, "authenticated", uid,
                 f"INSERT INTO {G}.processos (project_id) VALUES (%s)", (pid,)) == 1
    assert _como(conn, "authenticated", uid,
                 f"UPDATE {G}.processos SET responsavel = 'operador' WHERE id = %s",
                 (fila,)) == 1
    assert _como(conn, "authenticated", uid,
                 f"INSERT INTO {G}.processo_movimentacoes (processo_id) VALUES (%s)",
                 (proprios["operador"],)) == 1


def test_022_verifica_e_reverte_para_021(banco_atual):
    conn, _ = banco_atual
    _aplica(conn, ["019", "020", "021"])
    antes = _policies(conn)
    assert _reprovadas(conn, "022")
    _aplica(conn, ["022"])
    assert _reprovadas(conn, "022") == []
    conn.execute(_sql("rollback/022_reverter.sql"))
    assert _policies(conn) == antes


# ---------------------------------------------------------------------------
# BL-05: quem cria pelo /intake enxerga o projeto; os outros operadores, não
# ---------------------------------------------------------------------------

def test_intake_da_acesso_so_a_quem_criou(leitor_restrito, monkeypatch):
    from fastapi.testclient import TestClient

    from src import auth
    from src.api import app

    conn = leitor_restrito[0] if isinstance(leitor_restrito, tuple) else leitor_restrito
    criadora, homonima = str(uuid.uuid4()), str(uuid.uuid4())
    linhas = {}
    # O índice da 021 impede dois ativos com o mesmo nome; a homônima está inativa
    # e vem antes na tabela, como quem saiu da equipe.
    for uid, ativo in ((homonima, False), (criadora, True)):
        linhas[uid] = conn.execute(
            f"INSERT INTO {G}.operadores (user_id, nome, papel, ativo) VALUES (%s, 'Maria', 'operador', %s) "
            "RETURNING id::text", (uid, ativo)).fetchone()[0]
    servico = _ClientPostgres(conn)
    monkeypatch.setattr("src.db.get_client", lambda: servico)
    monkeypatch.setattr("src.db.get_service_role_client", lambda: servico)
    chave = auth.require_role("operador")
    app.dependency_overrides[chave] = lambda: auth.AuthCtx(
        user={"id": criadora}, operador={"id": linhas[criadora], "nome": "Maria", "papel": "operador"},
        token="t", client=servico)
    try:
        r = TestClient(app).post("/intake", json={
            "titulo": "Sintética", "inputs": {"razao_social": "Sintética", "municipio": "Palmas"}})
    finally:
        app.dependency_overrides.pop(chave, None)
    assert r.status_code == 200, r.text
    assert r.json()["acesso_ao_projeto"] is True
    ve = f"SELECT 1 FROM {G}.projects WHERE id = %s"
    pid = (r.json()["project_id"],)
    assert _como(conn, "authenticated", criadora, ve, pid) == 1
    assert _como(conn, "authenticated", homonima, ve, pid) == 0
    assert _como(conn, "authenticated", PAPEIS["operador"], ve, pid) == 0
    assert conn.execute(f"SELECT operador_id::text, papel_no_projeto FROM {G}.project_operadores "
                        "WHERE project_id = %s", pid).fetchall() == [(linhas[criadora], "apoiador")]
