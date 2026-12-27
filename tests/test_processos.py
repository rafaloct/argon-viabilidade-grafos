"""Testes do módulo de gestão de processos de atendimento (sem rede)."""

import io
import zipfile

import pytest

from src import processos


class FakeClient:
    """Emula o SupabaseRest com tabelas em memória."""

    def __init__(self):
        self.tables = {"projects": [], "processos": [],
                       "processo_movimentacoes": [], "processo_anexos": []}
        self._seq = 0

    def _eq(self, val):
        assert str(val).startswith("eq.")
        return str(val)[3:]

    def select(self, table, params=None):
        rows = self.tables.get(table, [])
        params = params or {}
        out = [r for r in rows
               if all(str(r.get(k)) == self._eq(v) for k, v in params.items()
                      if str(v).startswith("eq."))]
        out = [r for r in out
               if all(r.get(k) is None for k, v in params.items()
                      if str(v) == "is.null")]
        or_clause = params.get("or")
        if or_clause:
            or_clause = or_clause.strip("()")
            conds = [c.strip() for c in or_clause.split(",")]
            def match(r):
                for c in conds:
                    col, op, val = c.split(".", 2)
                    if op == "eq" and str(r.get(col)) == val:
                        return True
                    if op == "is" and val == "null" and r.get(col) is None:
                        return True
                return False
            out = [r for r in out if match(r)]
        order = params.get("order")
        if order and "." in order:
            col, direction = order.split(".")
            out = sorted(out, key=lambda r: r.get(col) or "",
                         reverse=(direction == "desc"))
        return out

    def insert(self, table, row):
        self._seq += 1
        row = dict(row, id=f"{table[:4]}-{self._seq:03d}",
                   created_at=f"2026-01-01T00:{self._seq:02d}:00Z")
        self.tables.setdefault(table, []).append(row)
        return [row]

    def update(self, table, params=None, patch=None):
        for r in self.tables.get(table, []):
            if all(str(r.get(k)) == self._eq(v) for k, v in (params or {}).items()):
                r.update(patch or {})
        return self.select(table, params)

    def delete(self, table, params=None):
        self.tables[table] = [r for r in self.tables.get(table, [])
                              if not all(str(r.get(k)) == self._eq(v)
                                         for k, v in (params or {}).items())]
        return []


@pytest.fixture
def client():
    c = FakeClient()
    c.insert("projects", {"id": "proj-1", "mvps_inputs": {}, "calculated_kpis": {}})
    c.tables["projects"][0]["id"] = "proj-1"
    return c


def test_criar_processo_projeto_inexistente(client):
    with pytest.raises(ValueError, match="não encontrado"):
        processos.criar_processo(client, "proj-999")


def test_criar_processo_ok_registra_movimentacao(client):
    proc = processos.criar_processo(client, "proj-1", linha_fomento="FNO/BASA",
                                    responsavel="Ana")
    assert proc["status"] == "recebido"
    assert proc["numero"].startswith("DTO-")
    movs = client.select("processo_movimentacoes")
    assert len(movs) == 1
    assert movs[0]["tipo"] == "criacao"
    assert movs[0]["para_status"] == "recebido"


def test_transicao_valida_grava_historico(client):
    proc = processos.criar_processo(client, "proj-1")
    upd = processos.mudar_status(client, proc["id"], "em_analise", autor="Ana")
    assert upd["status"] == "em_analise"
    upd2 = processos.mudar_status(client, proc["id"], "aguardando_documentos")
    assert upd2["status"] == "aguardando_documentos"
    movs = client.select("processo_movimentacoes",
                         {"processo_id": f"eq.{proc['id']}"})
    assert len(movs) == 3  # criacao + 2 transicoes
    tipos = [m["tipo"] for m in movs]
    assert tipos.count("status") == 2


def test_transicao_invalida_rejeitada(client):
    proc = processos.criar_processo(client, "proj-1")
    with pytest.raises(ValueError, match="não permitida"):
        processos.mudar_status(client, proc["id"], "despachado")
    with pytest.raises(ValueError, match="inválido"):
        processos.mudar_status(client, proc["id"], "foo")


def test_fluxo_completo_ate_despacho(client):
    proc = processos.criar_processo(client, "proj-1")
    pid = proc["id"]
    processos.mudar_status(client, pid, "em_analise")
    processos.mudar_status(client, pid, "em_montagem")
    processos.mudar_status(client, pid, "pronto_despacho")
    # despacho antes de pronto_despacho falharia; agora deve passar
    desp = processos.despachar(client, pid, "BASA — Ag. Araguaína", "portal",
                               protocolo="FNO-2026-12345", autor="Ana")
    assert desp["status"] == "despachado"
    assert desp["despacho_protocolo"] == "FNO-2026-12345"
    movs = client.select("processo_movimentacoes", {"processo_id": f"eq.{pid}"})
    tipos = [m["tipo"] for m in movs]
    assert "despacho" in tipos


def test_despacho_prematuro_bloqueado(client):
    proc = processos.criar_processo(client, "proj-1")
    with pytest.raises(ValueError, match="pronto_despacho"):
        processos.despachar(client, proc["id"], "BASA", "portal")


def test_registrar_nota(client):
    proc = processos.criar_processo(client, "proj-1")
    processos.registrar_nota(client, proc["id"], "Cliente levará CND na sexta.", autor="Ana")
    movs = client.select("processo_movimentacoes", {"processo_id": f"eq.{proc['id']}"})
    assert movs[-1]["tipo"] == "nota"
    assert "CND" in movs[-1]["descricao"]


def test_upload_anexo_e_zip(client, monkeypatch):
    proc = processos.criar_processo(client, "proj-1")

    class FakeResp:
        def raise_for_status(self):
            pass

        content = b"pdf-fake"

    captured = {}

    def fake_post(url, headers=None, content=None, timeout=None):
        captured["url"] = url
        captured["content"] = content
        return FakeResp()

    def fake_get(url, timeout=None, headers=None):
        r = FakeResp()
        r.content = b"conteudo-do-anexo"
        return r

    monkeypatch.setattr(processos.httpx, "post", fake_post)
    monkeypatch.setattr(processos.httpx, "get", fake_get)

    anexo = processos.upload_anexo(client, proc["id"], "cnd_federal.pdf",
                                   b"pdf-fake", "application/pdf",
                                   doc_id="cnd_federal", uploaded_by="Ana")
    assert anexo["nome_arquivo"] == "cnd_federal.pdf"
    assert proc["id"] in anexo["storage_path"]
    assert captured["url"].startswith(
        "https://lgtphbbpgqnzduhtyate.supabase.co/storage/v1/object/processos-anexos/")
    # movimentacao de anexo registrada
    movs = client.select("processo_movimentacoes", {"processo_id": f"eq.{proc['id']}"})
    assert movs[-1]["tipo"] == "anexo"
    # download devolve o conteúdo do storage
    blob = processos.download_anexo(anexo)
    assert blob == b"conteudo-do-anexo"
    # zip contém manifesto + anexo + gerados
    z = processos.gerar_zip_despacho(client, proc["id"],
                                   {"projeto_definitivo.pdf": b"%PDF-fake"})
    names = zipfile.ZipFile(io.BytesIO(z)).namelist()
    assert "MANIFESTO.txt" in names
    assert "anexos/cnd_federal/cnd_federal.pdf" in names
    assert "gerados/projeto_definitivo.pdf" in names


def test_detalhar_processo(client):
    proc = processos.criar_processo(client, "proj-1")
    det = processos.detalhar_processo(client, proc["id"])
    assert det["projeto"]["id"] == "proj-1"
    assert det["proximos_status"] == ["em_analise", "arquivado"]
    assert processos.detalhar_processo(client, "inexistente") is None


def test_atualizar_processo_registra_diff(client):
    proc = processos.criar_processo(client, "proj-1")
    upd = processos.atualizar_processo(
        client, proc["id"],
        {"responsavel": "Bruno", "orgao_destino": "SUDECO",
         "campo_nao_permitido": "x"},
        autor="Ana")
    assert upd["responsavel"] == "Bruno"
    assert upd["orgao_destino"] == "SUDECO"
    assert "campo_nao_permitido" not in upd
    movs = client.select("processo_movimentacoes", {"processo_id": f"eq.{proc['id']}"})
    assert movs[-1]["tipo"] == "sistema"
    assert "responsavel" in movs[-1]["descricao"]
    with pytest.raises(ValueError, match="editável"):
        processos.atualizar_processo(client, proc["id"], {"status": "x"})


def test_processo_nasce_sem_responsavel(client):
    """Modelo fila: a criação registra quem abriu, mas o processo não tem dono."""
    proc = processos.criar_processo(client, "proj-1", autor="Maria")
    assert proc["responsavel"] is None
    movs = client.select("processo_movimentacoes",
                         {"processo_id": f"eq.{proc['id']}"})
    assert movs[0]["tipo"] == "criacao"
    assert movs[0]["autor"] == "Maria"


def test_status_nao_atribui_responsavel(client):
    """Mudar status não é assumir — posse só via assumir()/devolver_fila()."""
    proc = processos.criar_processo(client, "proj-1")
    upd = processos.mudar_status(client, proc["id"], "em_analise", autor="Ana")
    assert upd["responsavel"] is None


def test_assumir_idempotente_e_conflito(client):
    proc = processos.criar_processo(client, "proj-1")
    upd = processos.assumir(client, proc["id"], "Ana")
    assert upd["responsavel"] == "Ana"
    # idempotente: mesma pessoa assumindo de novo não duplica movimentação
    n_movs = len(client.select("processo_movimentacoes"))
    processos.assumir(client, proc["id"], "Ana")
    assert len(client.select("processo_movimentacoes")) == n_movs
    # terceiro não toma sem devolução — gestão (forcar) pode reatribuir
    with pytest.raises(ValueError, match="já está com"):
        processos.assumir(client, proc["id"], "Bruno")
    upd2 = processos.assumir(client, proc["id"], "Bruno", forcar=True)
    assert upd2["responsavel"] == "Bruno"
    movs = client.select("processo_movimentacoes",
                         {"processo_id": f"eq.{proc['id']}"})
    posses = [m for m in movs if m["tipo"] == "assumir"]
    assert len(posses) == 2
    assert posses[-1]["metadata"]["de_responsavel"] == "Ana"
    assert posses[-1]["metadata"]["para_responsavel"] == "Bruno"


def test_devolver_fila(client):
    proc = processos.criar_processo(client, "proj-1")
    processos.assumir(client, proc["id"], "Ana")
    upd = processos.devolver_fila(client, proc["id"], autor="Ana",
                                motivo="saí de férias")
    assert upd["responsavel"] is None
    movs = client.select("processo_movimentacoes",
                         {"processo_id": f"eq.{proc['id']}"})
    assert movs[-1]["tipo"] == "assumir"
    assert "devolveu" in movs[-1]["descricao"]
    assert "férias" in movs[-1]["descricao"]
    # devolver fila já vazia é idempotente
    upd2 = processos.devolver_fila(client, proc["id"], autor="Sup")
    assert upd2["responsavel"] is None


def test_listar_processos_visoes(client):
    p1 = processos.criar_processo(client, "proj-1")
    p2 = processos.criar_processo(client, "proj-1")
    processos.assumir(client, p1["id"], "Ana")
    # fila = só sem responsável
    fila = processos.listar_processos(client, visao="fila")
    assert [p["id"] for p in fila] == [p2["id"]]
    # minhas = só do operador
    minhas = processos.listar_processos(client, visao="minhas",
                                        operador_nome="Ana")
    assert [p["id"] for p in minhas] == [p1["id"]]
    # todas = tudo
    todas = processos.listar_processos(client, visao="todas")
    assert len(todas) == 2


def test_registrar_andamento(client):
    proc = processos.criar_processo(client, "proj-1")
    processos.registrar_andamento(
        client, proc["id"], "Gestor BASA pediu complementação do orçamento",
        autor="Ana", metadata={"fonte": "e-FNO", "protocolo": "FNO-2026-1"})
    movs = client.select("processo_movimentacoes",
                         {"processo_id": f"eq.{proc['id']}"})
    assert movs[-1]["tipo"] == "andamento"
    assert "complementação" in movs[-1]["descricao"]
    assert movs[-1]["metadata"]["fonte"] == "e-FNO"


def test_upload_anexo_marca_doc_pronto(client, monkeypatch):
    """Elo verificar → anexar: anexo com doc_id marca o checklist do projeto."""
    proc = processos.criar_processo(client, "proj-1")

    class FakeResp:
        def raise_for_status(self):
            pass

    monkeypatch.setattr(processos.httpx, "post", lambda *a, **k: FakeResp())
    processos.upload_anexo(client, proc["id"], "cnd.pdf", b"x",
                           doc_id="fno_basa:cnd-federal")
    proj = client.select("projects", {"id": "eq.proj-1"})[0]
    st = proj["documentacao_status"]["fno_basa:cnd-federal"]
    assert st["status"] == "pronto"
    assert st["origem"] == "anexo_processo"


def test_remover_anexo_reverte_doc_status(client, monkeypatch):
    proc = processos.criar_processo(client, "proj-1")

    class FakeResp:
        def raise_for_status(self):
            pass

    monkeypatch.setattr(processos.httpx, "post", lambda *a, **k: FakeResp())
    monkeypatch.setattr(processos.httpx, "delete", lambda *a, **k: FakeResp())
    anexo = processos.upload_anexo(client, proc["id"], "cnd.pdf", b"x",
                                   doc_id="fno_basa:cnd-federal")
    processos.remover_anexo(client, proc["id"], anexo["id"], "vencido", "Sup")
    proj = client.select("projects", {"id": "eq.proj-1"})[0]
    st = proj["documentacao_status"]["fno_basa:cnd-federal"]
    assert st["status"] == "pendente"


def test_remover_anexo_preserva_rastro(client, monkeypatch):
    proc = processos.criar_processo(client, "proj-1")

    class FakeResp:
        def raise_for_status(self):
            pass
        content = b"x"

    monkeypatch.setattr(processos.httpx, "post", lambda *a, **k: FakeResp())
    monkeypatch.setattr(processos.httpx, "get", lambda *a, **k: FakeResp())
    deletado = {}
    monkeypatch.setattr(processos.httpx, "delete",
                        lambda url, **k: deletado.setdefault("url", url) or FakeResp())
    anexo = processos.upload_anexo(client, proc["id"], "rg.pdf", b"x", doc_id="rg")
    processos.remover_anexo(client, proc["id"], anexo["id"], "documento vencido", "Sup")
    assert "url" in deletado and anexo["storage_path"] in deletado["url"]
    assert client.select("processo_anexos", {"processo_id": f"eq.{proc['id']}"}) == []
    movs = client.select("processo_movimentacoes", {"processo_id": f"eq.{proc['id']}"})
    assert "removido" in movs[-1]["descricao"]
    assert "documento vencido" in movs[-1]["descricao"]
    with pytest.raises(ValueError, match="não encontrado"):
        processos.remover_anexo(client, proc["id"], "inexistente", "m")


def test_prontidao_cruza_checklist_e_anexos(client, monkeypatch):
    """Detalhe expõe prontidao: bloqueantes pendentes × anexos vinculados."""
    from src import api as api_mod
    from src import checklist_documental

    client.update("projects", {"id": "eq.proj-1"},
                  {"mvps_inputs": {"programa_fomento": "FNO"}})
    proc = processos.criar_processo(client, "proj-1")

    det = processos.detalhar_processo(client, proc["id"])
    pr = api_mod._processo_prontidao(det)
    assert pr["resumo"]["bloqueantes_total"] > 0
    assert pr["pode_despachar"] is False
    assert pr["docs_com_anexo"] == 0
    alvo = pr["bloqueantes_sem_anexo"][0]

    class FakeResp:
        def raise_for_status(self):
            pass

    monkeypatch.setattr(processos.httpx, "post", lambda *a, **k: FakeResp())
    processos.upload_anexo(client, proc["id"], "cnd.pdf", b"x", doc_id=alvo)
    det = processos.detalhar_processo(client, proc["id"])
    pr = api_mod._processo_prontidao(det)
    assert pr["docs_com_anexo"] == 1
    assert alvo not in pr["bloqueantes_sem_anexo"]

    proj = client.select("projects", {"id": "eq.proj-1"})[0]
    aplicado = checklist_documental.aplicar_checklist(proj["mvps_inputs"], {})
    status_map = dict(proj.get("documentacao_status") or {})
    for bloco in aplicado["checklist"]:
        for doc in bloco["documentos"]:
            if doc.get("bloqueia_protocolo"):
                status_map[doc["doc_id"]] = {"status": "pronto"}
    client.update("projects", {"id": "eq.proj-1"},
                  {"documentacao_status": status_map})
    det = processos.detalhar_processo(client, proc["id"])
    pr = api_mod._processo_prontidao(det)
    assert pr["pode_despachar"] is True
    assert pr["bloqueantes_sem_anexo"] == []


def _fake_llm_resp(payload: dict):
    import json as _json

    class R:
        def raise_for_status(self):
            pass

        def json(self):
            return {"choices": [{"message": {"content": _json.dumps(payload)}}]}

    return R()


def test_analisar_anexo_autovincula_checklist(client, monkeypatch):
    """Fatia A: IA lê o anexo, sugere doc_id do checklist e auto-vincula."""
    from src import anexo_analise

    client.update("projects", {"id": "eq.proj-1"},
                  {"mvps_inputs": {"programa_fomento": "FNO"}})
    proc = processos.criar_processo(client, "proj-1")
    docs = anexo_analise._docs_do_projeto(
        client.select("projects", {"id": "eq.proj-1"})[0])
    alvo = docs[0]["doc_id"]

    class FakePost:
        def raise_for_status(self):
            pass
        content = b"{}"

    monkeypatch.setattr(processos.httpx, "post", lambda *a, **k: FakePost())
    anexo = processos.upload_anexo(client, proc["id"], "cnd.pdf", b"x")
    monkeypatch.setattr(
        processos, "download_anexo",
        lambda a, token=None: b"CERTIDAO NEGATIVA DE DEBITOS FEDERAIS")
    llm_payload = {
        "doc_id_sugerido": alvo,
        "tipo_documento": "Certidão Negativa de Débitos",
        "confianca": 0.92,
        "campos": {"cnpj": "12345678000190", "data_emissao": "2026-10-01",
                   "data_validade": "2027-04-01", "emitente": "Receita Federal"},
        "inconsistencias": [],
    }
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.setenv("AI_EXTRACT_MODEL", "modelo-pago")   # documento não vai a modelo gratuito
    monkeypatch.setattr(anexo_analise.httpx, "post",
                        lambda *a, **k: _fake_llm_resp(llm_payload))
    analise = anexo_analise.analisar_anexo(client, proc["id"], anexo["id"],
                                           autor="Ana")
    assert analise["doc_id_sugerido"] == alvo
    assert analise["confianca"] == 0.92
    assert analise["vinculo_automatico"] == alvo
    row = client.select("processo_anexos", {"id": f"eq.{anexo['id']}"})[0]
    assert row["doc_id"] == alvo
    assert row["analise"]["engine"].startswith("openrouter:")
    proj = client.select("projects", {"id": "eq.proj-1"})[0]
    st = proj["documentacao_status"][alvo]
    assert st["status"] == "pronto"
    assert st["origem"] == "anexo_processo_ia"
    movs = client.select("processo_movimentacoes",
                         {"processo_id": f"eq.{proc['id']}"})
    assert "Análise IA" in movs[-1]["descricao"]


def test_interpretar_retorno_gestor_classifica(monkeypatch):
    """Fatia C: LLM classifica retorno do gestor e mapeia docs do checklist."""
    from src import ai_flows

    docs = [{"doc_id": "fno_basa:cnd", "nome": "CND Federal"},
            {"doc_id": "fno_basa:orcamento", "nome": "Orçamento"}]
    payload = {
        "tipo": "exigencia",
        "resumo": "Gestor exigiu CND válida e complementação do orçamento",
        "protocolo": "FNO-2026-777",
        "prazo_dias": 15,
        "itens_exigidos": ["CND federal vencida", "complementar orçamento"],
        "doc_ids_relacionados": ["fno_basa:cnd", "doc_invalido"],
        "status_sugerido": "devolvido",
    }
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    import httpx
    monkeypatch.setattr(httpx, "post",
                        lambda *a, **k: _fake_llm_resp(payload))
    it = ai_flows.interpretar_retorno_gestor(
        "Informamos que a proposta retornou com exigências: a CND federal "
        "apresentada está vencida e o orçamento precisa de complementação. "
        "Prazo de 15 dias. Protocolo FNO-2026-777.", docs)
    assert it["tipo"] == "exigencia"
    assert it["protocolo"] == "FNO-2026-777"
    assert it["prazo_dias"] == 15
    # doc inválido (fora do checklist) é filtrado
    assert it["doc_ids_relacionados"] == ["fno_basa:cnd"]
    assert it["engine"].startswith("openrouter:")


def test_interpretar_retorno_sem_llm_retorna_none(monkeypatch):
    from src import ai_flows

    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    assert ai_flows.interpretar_retorno_gestor("gestor aprovou", []) is None


def test_reabrir_doc_exigencia_volta_pendente(client):
    """Exigência do gestor reabre doc pronto do checklist → pendente."""
    client.update("projects", {"id": "eq.proj-1"}, {
        "documentacao_status": {"fno_basa:cnd": {"status": "pronto",
                                                 "origem": "anexo_processo"}},
    })
    ok = processos.reabrir_doc_exigencia(
        client, "proj-1", "fno_basa:cnd", "CND vencida exigida pelo gestor",
        autor="Sup", processo_id="proc-x")
    assert ok is True
    proj = client.select("projects", {"id": "eq.proj-1"})[0]
    st = proj["documentacao_status"]["fno_basa:cnd"]
    assert st["status"] == "pendente"
    assert st["origem"] == "exigencia_gestor"
    movs = client.select("processo_movimentacoes",
                         {"processo_id": "eq.proc-x"})
    assert "reabriu" in movs[-1]["descricao"]
    # idempotente: segunda exigência no mesmo doc não duplica
    assert processos.reabrir_doc_exigencia(
        client, "proj-1", "fno_basa:cnd", "de novo",
        processo_id="proc-x") is False


def test_proxima_acao_deterministica(client):
    """Fatia D: próxima ação do operador por estado do processo/dossiê."""
    from src import api as api_mod

    proc = processos.criar_processo(client, "proj-1")
    ac = api_mod._proxima_acao(proc, [], [])
    assert ac["acao"] == "assumir"

    client.update("processos", {"id": f"eq.{proc['id']}"},
                  {"responsavel": "Ana", "status": "aguardando_documentos"})
    proc["responsavel"] = "Ana"
    proc["status"] = "aguardando_documentos"
    ac = api_mod._proxima_acao(proc, ["fno_basa:cnd"], [])
    assert ac["acao"] == "cobrar_documentos"
    assert "cnd" in ac["texto"]

    ac = api_mod._proxima_acao(proc, [], ["anx-1"])
    assert ac["acao"] == "revisar_anexos"

    proc["status"] = "pronto_despacho"
    ac = api_mod._proxima_acao(proc, [], [])
    assert ac["acao"] == "despachar"

    proc["status"] = "despachado"
    ac = api_mod._proxima_acao(proc, [], [])
    assert ac["acao"] == "acompanhar"


def test_next_question_intake_continuo():
    """Fatia B: uma pergunta por vez, na ordem de prioridade dos nós-raiz."""
    from src import api as api_mod

    r = api_mod.ai_next_question(api_mod.NextQuestionRequest(inputs={}))
    assert r["done"] is False
    assert r["proximo_no"] == "cnpj_ou_cpf"
    assert r["progresso"] == "0/7"

    r = api_mod.ai_next_question(api_mod.NextQuestionRequest(inputs={
        "cnpj_ou_cpf": "12345678000190",
        "produto_principal": "Queijo coalho",
        "capacidade_instalada_anual_kg": 12000,
        "preco_venda_principal_kg": 32,
        "coeficientes_insumos": {"leite": 1.1},
        "orcamento_capex": [{"item": "tacho", "valor": 5000}],
        "quadro_pessoal": [{"cargo": "produtor", "qtd": 2}],
    }))
    assert r["done"] is True


def test_analisar_anexo_inconsistencia_nao_marca_pronto(client, monkeypatch):
    """Doc vencido → inconsistência; checklist vai a em_andamento, não pronto."""
    from src import anexo_analise

    client.update("projects", {"id": "eq.proj-1"},
                  {"mvps_inputs": {"programa_fomento": "FNO"}})
    proc = processos.criar_processo(client, "proj-1")
    docs = anexo_analise._docs_do_projeto(
        client.select("projects", {"id": "eq.proj-1"})[0])
    alvo = docs[0]["doc_id"]

    class FakePost:
        def raise_for_status(self):
            pass

    monkeypatch.setattr(processos.httpx, "post", lambda *a, **k: FakePost())
    anexo = processos.upload_anexo(client, proc["id"], "cnd.pdf", b"x")
    monkeypatch.setattr(processos, "download_anexo",
                        lambda a, token=None: b"CND vencida")
    llm_payload = {
        "doc_id_sugerido": alvo,
        "tipo_documento": "Certidão Negativa de Débitos",
        "confianca": 0.88,
        "campos": {"data_validade": "2020-01-01"},
        "inconsistencias": [],
    }
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.setenv("AI_EXTRACT_MODEL", "modelo-pago")   # documento não vai a modelo gratuito
    monkeypatch.setattr(anexo_analise.httpx, "post",
                        lambda *a, **k: _fake_llm_resp(llm_payload))
    analise = anexo_analise.analisar_anexo(client, proc["id"], anexo["id"])
    assert any("vencido" in i for i in analise["inconsistencias"])
    assert "vinculo_automatico" not in analise
    proj = client.select("projects", {"id": "eq.proj-1"})[0]
    assert proj["documentacao_status"][alvo]["status"] == "em_andamento"


def test_analisar_anexo_sem_llm_registra_metodo(client, monkeypatch):
    """Sem OPENROUTER_API_KEY a análise não quebra: engine sem_llm + trilha."""
    from src import anexo_analise

    proc = processos.criar_processo(client, "proj-1")

    class FakePost:
        def raise_for_status(self):
            pass

    monkeypatch.setattr(processos.httpx, "post", lambda *a, **k: FakePost())
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    anexo = processos.upload_anexo(client, proc["id"], "nota.txt", b"x",
                                   mime="text/plain")
    monkeypatch.setattr(processos, "download_anexo",
                        lambda a, token=None: b"conteudo qualquer")
    analise = anexo_analise.analisar_anexo(client, proc["id"], anexo["id"])
    assert analise["engine"] == "sem_llm"
    assert analise["metodo_extracao"] == "texto"
    movs = client.select("processo_movimentacoes",
                         {"processo_id": f"eq.{proc['id']}"})
    assert "Análise IA" in movs[-1]["descricao"]
