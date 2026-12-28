"""Migrations 024 e 025 num Postgres de verdade: nada se perde ao atualizar um projeto.

Usa o mesmo banco descartável de ``test_rls_postgres_real`` (``RLS_TEST_DSN``).
"""
import json
import uuid

import pytest
from fastapi.testclient import TestClient

from src import api, auth, db
from test_rls_postgres_real import DSN, G, MIGRATIONS, _banco

pytestmark = pytest.mark.skipif(not DSN, reason="RLS_TEST_DSN ausente — sem Postgres descartável")
FN = f"SELECT {G}.atualizar_projeto(" + ", ".join(["%s"] * 9) + ")"
TABELAS = ("projects", "graph_nodes", "graph_edges", "processos", "processo_movimentacoes")


@pytest.fixture(scope="module")
def banco():
    # Reaplicar não pode falhar nem mudar nada.
    for conn, _ in _banco(["019", "020", "021", "022", "024", "024", "025", "025"]):
        conn.execute(f"GRANT USAGE ON SCHEMA {G} TO service_role")
        conn.execute(f"GRANT ALL ON {', '.join(G + '.' + t for t in TABELAS)}, {G}.strategic_vectors TO service_role")
        yield conn


class _Rest:
    """O que o PostgREST faz, como ``service_role``."""
    def __init__(self, conn):
        self.conn = conn

    def _roda(self, sql, params=()):
        with self.conn.transaction():
            self.conn.execute("SET LOCAL ROLE service_role")
            return self.conn.execute(sql, params).fetchall()

    def select(self, tabela, params=None):
        if tabela == "projects_versoes" and params["select"] == "projeto,grafo":
            return [{"projeto": p, "grafo": g} for p, g in self._roda(
                f"SELECT projeto, grafo FROM {G}.projects_versoes WHERE project_id = %s AND versao = %s",
                (params["project_id"][3:], params["versao"][3:]))]
        if tabela == "projects_versoes":
            return [r[0] for r in self._roda(
                f"""SELECT jsonb_build_object('versao', versao, 'substituida_em', substituida_em,
                    'substituida_por_nome', substituida_por_nome, 'inputs', projeto->'mvps_inputs',
                    'indicadores', projeto->'calculated_kpis'->'indicadores_viabilidade')
                    FROM {G}.projects_versoes WHERE project_id = %s ORDER BY versao DESC""", (params["project_id"][3:],))]
        assert tabela == "projects"
        return [r[0] for r in self._roda(f"SELECT to_jsonb(p) FROM {G}.projects p WHERE id = %s", (params["id"][3:],))]

    def insert(self, tabela, linhas):
        saida = []
        for linha in linhas if isinstance(linhas, list) else [linhas]:
            cols = ", ".join(linha)
            saida += self._roda(
                f"INSERT INTO {G}.{tabela} AS t ({cols}) SELECT {cols} FROM jsonb_populate_record(NULL::{G}.{tabela}, %s) "
                "RETURNING to_jsonb(t)", (json.dumps(linha),))
        return [r[0] for r in saida]

    def rpc(self, fn, p):
        assert fn == "atualizar_projeto"
        ordem = ("p_project_id", "p_inputs_vistos", "p_novo", "p_nos", "p_arestas", "p_autor_id",
                 "p_autor_nome", "p_descricao", "p_metadados")
        return self._roda(FN, [json.dumps(p[k]) if isinstance(p[k], (dict, list)) else p[k] for k in ordem])[0][0]


def _foto(conn, pid):
    """Tudo que o projeto tem no banco, exceto o histórico."""
    um = lambda sql: conn.execute(sql, (pid,)).fetchall()  # noqa: E731
    return {
        "projeto": um(f"SELECT to_jsonb(p) FROM {G}.projects p WHERE id = %s"),
        "nos": um(f"SELECT to_jsonb(n) FROM {G}.graph_nodes n WHERE project_id = %s ORDER BY node_key"),
        "arestas": um(f"SELECT to_jsonb(a) FROM {G}.graph_edges a WHERE project_id = %s "
                      "ORDER BY source_node_key, target_node_key"),
        "mov": um(f"SELECT to_jsonb(m) FROM {G}.processo_movimentacoes m JOIN {G}.processos p ON p.id = m.processo_id "
                  "WHERE p.project_id = %s ORDER BY m.id"),
    }


@pytest.fixture
def app(banco, monkeypatch):
    rest = _Rest(banco)
    monkeypatch.setenv("ATUALIZAR_PROJETO_ENABLED", "1")
    monkeypatch.setattr(db, "get_client", lambda: rest)
    monkeypatch.setattr(db, "get_service_role_client", lambda *a, **k: rest)
    monkeypatch.setattr(api.processos, "registrar_posse_do_criador", lambda *a: True)
    ctx = auth.AuthCtx(user={}, operador={"id": str(uuid.uuid4()), "nome": "Ana"}, token="t", client=rest)
    monkeypatch.setitem(api.app.dependency_overrides, auth.require_project("operador"), lambda: ctx)
    monkeypatch.setitem(api.app.dependency_overrides, auth.require_project("leitor"), lambda: ctx)
    monkeypatch.setitem(api.app.dependency_overrides, api._operador_se_salva, lambda: ctx)
    return TestClient(api.app)


@pytest.fixture
def salvo(app):
    r = app.post("/projects/evaluate?persist=true&persist_graph=true", json={
        "inputs": {"municipio": "Palmas", "regime_tributario": "legado"}})
    assert r.status_code == 200, r.text
    return r.json()


def _atualiza(app, salvo, inputs, base=None):
    return app.put(f"/projects/{salvo['project_id']}", json={
        "inputs": {"regime_tributario": "legado", **inputs}, "base": base or salvo["atualizacao"]["base"], "confirmar": True})


def _versoes(conn, pid):
    return conn.execute(f"SELECT versao, projeto, grafo, substituida_por_nome FROM {G}.projects_versoes "
                        "WHERE project_id = %s ORDER BY versao", (pid,)).fetchall()


def test_versao_anterior_fica_inteira_e_o_projeto_muda(banco, app, salvo):
    pid = salvo["project_id"]
    banco.execute(f"INSERT INTO {G}.processos (project_id, status) VALUES (%s, 'em_montagem')", (pid,))
    banco.execute(f"""UPDATE {G}.projects SET documentacao_status = '{{"rg": {{"status": "pronto"}}}}' WHERE id = %s""", (pid,))
    antes = _foto(banco, pid)
    r = _atualiza(app, salvo, {"municipio": "Gurupi"})
    assert r.status_code == 200, r.text
    ((versao, projeto, grafo, autor),) = _versoes(banco, pid)
    assert (versao, autor) == (1, "Ana") and projeto == antes["projeto"][0][0]
    assert sorted(grafo["nos"], key=lambda n: n["node_key"]) == sorted((n[0] for n in antes["nos"]), key=lambda n: n["node_key"])
    assert len(grafo["arestas"]) == len(antes["arestas"]) > 0
    depois = _foto(banco, pid)
    atual = depois["projeto"][0][0]
    assert atual["municipio"] == "Gurupi" and atual["mvps_inputs"]["municipio"] == "Gurupi"
    for mantido in ("id", "created_at", "documentacao_status"):
        assert atual[mantido] == projeto[mantido]
    # As mesmas linhas do grafo, sem apagar nem duplicar.
    assert [n[0]["id"] for n in depois["nos"]] == [n[0]["id"] for n in antes["nos"]]
    (mov,) = [m[0] for m in depois["mov"]]
    assert mov["autor"] == "Ana" and mov["metadata"] == {"campos": ["municipio"], "versao_guardada": 1}


def test_atualizacoes_seguidas_guardam_todas_as_versoes(banco, app, salvo):
    atual = salvo
    for cidade in ("Gurupi", "Araguaína", "Palmas"):
        r = _atualiza(app, atual, {"municipio": cidade})
        assert r.status_code == 200, r.text
        atual = r.json()
    assert [(v[0], v[1]["municipio"]) for v in _versoes(banco, salvo["project_id"])] == [
        (1, "Palmas"), (2, "Gurupi"), (3, "Araguaína")]


def test_lista_de_versoes_diz_o_que_mudou_em_cada_troca(app, salvo):
    url = f"/projects/{salvo['project_id']}/versoes"
    assert app.get(url).json()["versoes"] == []
    atual = salvo
    for dados in ({"municipio": "Gurupi"}, {"municipio": "Gurupi", "preco_venda_principal_kg": 2.5}):
        atual = _atualiza(app, atual, dados).json()
    v2, v1 = app.get(url).json()["versoes"]
    assert (v2["versao"], v1["versao"], v1["substituida_por"]) == (2, 1, "Ana")
    assert v1["mudancas"] == [{"campo": "municipio", "antes": "Palmas", "depois": "Gurupi", "detalhado": True}]
    assert [(m["campo"], m["depois"]) for m in v2["mudancas"]] == [("preço de venda", 2.5)]
    assert v1["vpl_rs"] == salvo["indicadores_viabilidade"]["vpl_liquido_12aa_rs"]


def _restaura(app, pid, versao, base=None, confirmar=True):
    base = base or app.get(f"/projects/{pid}/versoes").json()["base"]
    return app.post(f"/projects/{pid}/versoes/{versao}/restaurar", json={"base": base, "confirmar": confirmar})


def _sem(linha, *fora):
    return {k: v for k, v in linha.items() if k not in fora}


def test_restaurar_volta_exatamente_e_guarda_a_que_valia(banco, app, salvo):
    pid = salvo["project_id"]
    banco.execute(f"INSERT INTO {G}.processos (project_id, status) VALUES (%s, 'em_montagem')", (pid,))
    original = _foto(banco, pid)
    assert _atualiza(app, salvo, {"municipio": "Gurupi", "preco_venda_principal_kg": 2.5}).status_code == 200
    # A coleta chega depois da atualização e não pode sumir ao restaurar.
    banco.execute(f"""UPDATE {G}.projects SET mvps_inputs = mvps_inputs || '{{"_respostas_coletadas": {{"x": 1}}}}'
                      WHERE id = %s""", (pid,))
    valia = _foto(banco, pid)
    r = _restaura(app, pid, 1)
    assert r.status_code == 200, r.text
    volta = _foto(banco, pid)
    antes, agora = original["projeto"][0][0], volta["projeto"][0][0]
    assert agora["mvps_inputs"].pop("_respostas_coletadas") == {"x": 1}
    assert _sem(agora, "updated_at") == _sem(antes, "updated_at")  # valores idênticos, sem recalcular
    assert volta["nos"] == original["nos"] and volta["arestas"] == original["arestas"]
    versoes = _versoes(banco, pid)
    assert [v[0] for v in versoes] == [1, 2] and versoes[1][1] == valia["projeto"][0][0]
    assert {"versao_restaurada": 1, "versao_guardada": 2} in [m[0]["metadata"] for m in volta["mov"]]
    # E dá para desfazer: a versão que valia volta igual.
    assert _restaura(app, pid, 2, base=r.json()["base"]).status_code == 200
    assert _sem(_foto(banco, pid)["projeto"][0][0], "updated_at") == _sem(valia["projeto"][0][0], "updated_at")
    assert len(_versoes(banco, pid)) == 3


def test_restaurar_recusa_sem_mudar_uma_linha(banco, app, salvo):
    pid = salvo["project_id"]
    atual = _atualiza(app, salvo, {"municipio": "Gurupi"}).json()["atualizacao"]["base"]
    antes = _foto(banco, pid)
    for resposta, codigo in ((_restaura(app, pid, 1, confirmar=False), 422), (_restaura(app, pid, 9), 404),
                             (_restaura(app, pid, 1, base="0" * 64), 409)):
        assert resposta.status_code == codigo
    assert _foto(banco, pid) == antes
    banco.execute(f"INSERT INTO {G}.processos (project_id, status) VALUES (%s, 'despachado')", (pid,))
    r = _restaura(app, pid, 1, base=atual)
    assert r.status_code == 409 and "já foi despachado" in r.json()["detail"]
    assert _foto(banco, pid)["projeto"] == antes["projeto"] and len(_versoes(banco, pid)) == 1


def test_restaurar_repetido_nao_grava_de_novo(banco, app, salvo):
    pid = salvo["project_id"]
    base = _atualiza(app, salvo, {"municipio": "Gurupi"}).json()["atualizacao"]["base"]
    assert _restaura(app, pid, 1, base=base).status_code == 200
    assert _restaura(app, pid, 1, base=base).json()["versao_guardada"] is None
    assert len(_versoes(banco, pid)) == 2


def test_numeros_quebrados_nao_parecem_mudanca_de_outra_pessoa(app, salvo):
    r1 = _atualiza(app, salvo, {"preco_venda_principal_kg": 0.1 + 0.2})
    assert r1.status_code == 200, r1.text
    assert _atualiza(app, r1.json(), {"preco_venda_principal_kg": 1e-7}).status_code == 200


@pytest.mark.parametrize("preparo", [
    f"INSERT INTO {G}.processos (project_id, status) VALUES (%s, 'despachado')",
    f"INSERT INTO {G}.processos (project_id, status, despachado_em) VALUES (%s, 'em_montagem', now())",
    f"INSERT INTO {G}.processos (project_id, status, despachado_em) VALUES (%s, 'concluido', now())",
    # Devolvido uma vez e despachado de novo: a devolução antiga não vale.
    f"""WITH p AS (INSERT INTO {G}.processos (project_id, status, despachado_em) VALUES (%s, 'em_montagem', now()) RETURNING id)
        INSERT INTO {G}.processo_movimentacoes (processo_id, tipo, para_status, created_at)
        SELECT id, 'status', 'devolvido', now() - interval '1 day' FROM p""",
    f"""UPDATE {G}.projects SET calculated_kpis = calculated_kpis || '{{"pagamento_taxa_elaboracao": {{}}}}' WHERE id = %s""",
    f"UPDATE {G}.projects SET status = 'TAXA_ELABORACAO_PAGA' WHERE id = %s",
    f"""UPDATE {G}.projects SET mvps_inputs = mvps_inputs || '{{"municipio": "Dianópolis"}}' WHERE id = %s""",
], ids=["despachado", "ja-despachado-sem-devolucao", "concluido", "devolucao-antiga", "taxa-criada", "taxa-paga", "mudou"])
def test_recusa_nao_muda_uma_linha(banco, app, salvo, preparo):
    pid = salvo["project_id"]
    banco.execute(preparo, (pid,))
    antes = _foto(banco, pid)
    assert _atualiza(app, salvo, {"municipio": "Gurupi"}).status_code == 409
    assert _foto(banco, pid) == antes and _versoes(banco, pid) == []


def _despacha_e_devolve(banco, pid):
    """Pelas mesmas funções da API: despacho e devolução com o registro que elas deixam."""
    processos = api.processos
    (proc_id,), = banco.execute(f"INSERT INTO {G}.processos (project_id, status) VALUES (%s, 'pronto_despacho') RETURNING id", (pid,)).fetchall()
    rest = _RestProcessos(banco)
    processos.despachar(rest, str(proc_id), "Banco", "e-mail", autor="Ana")
    return rest, str(proc_id), lambda status: processos.mudar_status(rest, str(proc_id), status, autor="Ana")


class _RestProcessos(_Rest):
    def select(self, tabela, params=None):
        assert tabela == "processos"
        return [r[0] for r in self._roda(f"SELECT to_jsonb(p) FROM {G}.processos p WHERE id = %s", (params["id"][3:],))]

    def update(self, tabela, filtro, patch):
        cols = ", ".join(f"{c} = %s" for c in patch)
        return [r[0] for r in self._roda(f"UPDATE {G}.{tabela} t SET {cols} WHERE id = %s RETURNING to_jsonb(t)",
                                         (*patch.values(), filtro["id"][3:]))]


@pytest.mark.parametrize("etapas", [["devolvido"], ["devolvido", "em_montagem"],
                                    ["devolvido", "aguardando_documentos", "em_montagem", "pronto_despacho"]])
def test_devolvido_aceita_correcao_e_guarda_a_versao_despachada(banco, app, salvo, etapas):
    pid = salvo["project_id"]
    _, proc_id, muda = _despacha_e_devolve(banco, pid)
    assert _atualiza(app, salvo, {"municipio": "Gurupi"}).status_code == 409  # com o gestor
    despachada = _foto(banco, pid)["projeto"][0][0]
    for etapa in etapas:
        muda(etapa)
    r = _atualiza(app, salvo, {"municipio": "Gurupi"})
    assert r.status_code == 200, r.text
    ((versao, projeto, _, _),) = _versoes(banco, pid)
    assert versao == 1 and projeto == despachada
    # O processo não muda: despacho anterior e etapa continuam registrados.
    (status, despachado_em), = banco.execute(f"SELECT status, despachado_em FROM {G}.processos WHERE id = %s", (proc_id,)).fetchall()
    assert status == etapas[-1] and despachado_em is not None
    assert _restaura(app, pid, 1, base=r.json()["atualizacao"]["base"]).status_code == 200


def test_despachado_de_novo_volta_a_recusar(banco, app, salvo):
    pid = salvo["project_id"]
    rest, proc_id, muda = _despacha_e_devolve(banco, pid)
    for etapa in ("devolvido", "em_montagem", "pronto_despacho"):
        muda(etapa)
    atual = _atualiza(app, salvo, {"municipio": "Gurupi"}).json()
    api.processos.despachar(rest, proc_id, "Banco", "e-mail", autor="Ana")
    antes = _foto(banco, pid)
    r = _atualiza(app, atual, {"municipio": "Palmas"})
    assert r.status_code == 409 and "já foi despachado" in r.json()["detail"]
    assert _foto(banco, pid) == antes and len(_versoes(banco, pid)) == 1


def test_taxa_cobrada_continua_recusando_mesmo_devolvido(banco, app, salvo):
    pid = salvo["project_id"]
    _despacha_e_devolve(banco, pid)[2]("devolvido")
    banco.execute(f"UPDATE {G}.projects SET status = 'TAXA_ELABORACAO_PAGA' WHERE id = %s", (pid,))
    r = _atualiza(app, salvo, {"municipio": "Gurupi"})
    assert r.status_code == 409 and "taxa" in r.json()["detail"] and _versoes(banco, pid) == []


def test_reverter_a_025_volta_a_recusar_e_mantem_o_historico(banco, app, salvo):
    pid = salvo["project_id"]
    _despacha_e_devolve(banco, pid)[2]("devolvido")
    atual = _atualiza(app, salvo, {"municipio": "Gurupi"}).json()
    raiz = MIGRATIONS.parent
    try:
        banco.execute((raiz / "rollback" / "025_reverter.sql").read_text(encoding="utf-8"))
        assert _atualiza(app, atual, {"municipio": "Palmas"}).status_code == 409
        assert len(_versoes(banco, pid)) == 1
    finally:
        banco.execute((MIGRATIONS / "025_atualizar_devolvido.sql").read_text(encoding="utf-8"))
    assert _atualiza(app, atual, {"municipio": "Palmas"}).status_code == 200


def test_mudanca_entre_a_leitura_e_a_gravacao_e_recusada(banco, app, salvo, monkeypatch):
    pid, rpc = salvo["project_id"], _Rest.rpc

    def atrasado(self, fn, p):
        banco.execute(f"""UPDATE {G}.projects SET mvps_inputs = mvps_inputs || '{{"uf": "PA"}}' WHERE id = %s""", (pid,))
        return rpc(self, fn, p)
    monkeypatch.setattr(_Rest, "rpc", atrasado)
    assert _atualiza(app, salvo, {"municipio": "Gurupi"}).status_code == 409
    assert _foto(banco, pid)["projeto"][0][0]["mvps_inputs"]["uf"] == "PA" and _versoes(banco, pid) == []


def test_falha_no_meio_desfaz_tudo(banco, salvo):
    import psycopg
    pid = salvo["project_id"]
    antes = _foto(banco, pid)
    linha = antes["projeto"][0][0]
    no_invalido = json.dumps([{"node_key": "x", "node_type": "TIPO_INVALIDO", "node_value": 1}])
    with pytest.raises(psycopg.errors.CheckViolation):
        _Rest(banco)._roda(FN, (pid, json.dumps(linha["mvps_inputs"]), json.dumps({**linha, "municipio": "Gurupi"}),
                               no_invalido, "[]", None, "Ana", "x", "{}"))
    assert _foto(banco, pid) == antes and _versoes(banco, pid) == []


def test_historico_nao_se_altera_nem_apaga(banco, app, salvo):
    import psycopg
    pid = salvo["project_id"]
    assert _atualiza(app, salvo, {"municipio": "Gurupi"}).status_code == 200
    for papel, comandos in {
        "service_role": ("UPDATE {} SET versao = 9", "DELETE FROM {}", "TRUNCATE {}"),
        "authenticated": ("SELECT * FROM {}", "INSERT INTO {} DEFAULT VALUES"), "anon": ("SELECT * FROM {}",),
    }.items():
        for comando in comandos:
            with pytest.raises(psycopg.errors.InsufficientPrivilege), banco.transaction():
                banco.execute(f"SET LOCAL ROLE {papel}")
                banco.execute(comando.format(f"{G}.projects_versoes"))
    with pytest.raises(psycopg.errors.ForeignKeyViolation, match="projects_versoes"):
        banco.execute(f"DELETE FROM {G}.projects WHERE id = %s", (pid,))
    assert len(_versoes(banco, pid)) == 1


@pytest.mark.parametrize("papel", ["anon", "authenticated"])
def test_so_o_servidor_chama_a_funcao(banco, papel):
    import psycopg
    with pytest.raises(psycopg.errors.InsufficientPrivilege), banco.transaction():
        banco.execute(f"GRANT USAGE ON SCHEMA {G} TO {papel}")
        banco.execute(f"SET LOCAL ROLE {papel}")
        banco.execute(FN, (str(uuid.uuid4()), "{}", "{}", "[]", "[]", None, "", "", "{}"))


def test_aplicar_a_migration_nao_muda_dados(banco, salvo):
    antes = _foto(banco, salvo["project_id"])
    banco.execute(next(MIGRATIONS.glob("024_*.sql")).read_text(encoding="utf-8"))
    assert _foto(banco, salvo["project_id"]) == antes
