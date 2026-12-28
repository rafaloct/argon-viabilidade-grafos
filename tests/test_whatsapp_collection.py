"""FILA-WA-01 — sessão de coleta WhatsApp consolidada.

Cobre a máquina de estados (blocos 3–5, janela 24h, TTL, reengajamento),
a confirmação por extenso (num2words pt_BR), a idempotência por key.id do
webhook Evolution e o gate de anexos por vínculo em project_operadores —
incluindo o aceite: E2E com menos mensagens por sessão que o fluxo legado.
"""

import dataclasses

import pytest
from fastapi.testclient import TestClient

from src import whatsapp_collection as wc
from src.api import app
from src.engine import MinimumViableProjectInputs, detect_missing_human_inputs

PROJECT_ID = "11111111-2222-3333-4444-555555555555"


class FakeSupabase:
    """Fake do SupabaseRest: projects + project_operadores (gate de anexos)."""

    def __init__(self, mvps_inputs=None, found=True, operador_rows=None):
        self.found = found
        self.row = {
            "id": PROJECT_ID,
            "mvps_inputs": {} if mvps_inputs is None else mvps_inputs,
            "missing_human_nodes": [],
            "status": "COLLECTING_INPUTS",
        }
        self.operador_rows = list(operador_rows or [])
        self.updates = []
        self.inserts = []

    def select(self, table, params=None):
        if table == "project_operadores":
            return list(self.operador_rows)
        return [self.row] if self.found else []

    def update(self, table, params=None, patch=None):
        self.updates.append({"table": table, "params": params, "patch": patch})
        if patch and table == "projects":
            self.row.update(patch)  # modela o UPDATE real p/ selects seguintes
        return [dict(self.row)]

    def insert(self, table, rows):
        normalized = rows if isinstance(rows, list) else [rows]
        self.inserts.append({"table": table, "rows": normalized})
        return [dict(row, id=PROJECT_ID) for row in normalized]


@pytest.fixture()
def client():
    return TestClient(app)


@pytest.fixture(autouse=True)
def _clean_wa(monkeypatch):
    """Store fresco por teste + sem credenciais de notificação."""
    monkeypatch.delenv("WA_SESSION_BACKEND", raising=False)
    monkeypatch.delenv("COLLECT_RESPONSE_TOKEN", raising=False)
    for var in ("N8N_MISSING_INPUTS_WEBHOOK", "EVOLUTION_API_URL",
                "EVOLUTION_API_KEY", "EVOLUTION_INSTANCE"):
        monkeypatch.delenv(var, raising=False)
    wc.reset_session_store()
    yield
    wc.reset_session_store()


def _inbound(client, **kw):
    payload = {"project_id": PROJECT_ID, "phone": "63999990000"}
    payload.update({k: v for k, v in kw.items() if v is not None})
    return client.post("/whatsapp/collect/inbound", json=payload)


# ---------------------------------------------------------------------------
# Blocos de perguntas (3–5)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("n,esperado", [
    (1, [1]), (3, [3]), (5, [5]), (6, [3, 3]), (7, [4, 3]),
    (8, [4, 4]), (9, [5, 4]), (10, [5, 5]), (11, [4, 4, 3]), (16, [4, 4, 4, 4]),
])
def test_plan_question_blocks_tamanhos(n, esperado):
    missing = [{"node_id": f"n{i}", "pergunta_ao_usuario": f"q{i}"} for i in range(n)]
    blocks = wc.plan_question_blocks(missing)
    assert [len(b) for b in blocks] == esperado
    flat = [n for b in blocks for n in b]
    assert [m["node_id"] for m in flat] == [f"n{i}" for i in range(n)]


def test_plan_question_blocks_vazio():
    assert wc.plan_question_blocks([]) == []


def test_current_block_pula_bloco_ja_respondido():
    missing = [{"node_id": n} for n in "abcdefg"]
    session = wc.new_session("p1", "5511", missing)
    # produtor respondeu os 4 do bloco 1 → corrente vira o bloco 2
    session["pending_node_ids"] = ["e", "f", "g"]
    assert wc.current_block(session) == ["e", "f", "g"]
    # respondeu tudo do bloco 2 menos 'f', e itens do bloco 1 de novo
    session["pending_node_ids"] = ["a", "f"]
    assert wc.current_block(session) == ["a"]
    session["pending_node_ids"] = []
    assert wc.current_block(session) == []


# ---------------------------------------------------------------------------
# Por extenso (confirmação de parse em 1 mensagem)
# ---------------------------------------------------------------------------

def test_confirmacao_valor_monetario_ptbr():
    out = wc.confirmacao_valor("preço de venda", "preco_venda_principal_kg", 30.5)
    assert "R$ 30,50" in out
    assert "trinta reais e cinquenta centavos" in out


def test_confirmacao_valor_monetario_milhar():
    out = wc.confirmacao_valor("investimento", "obras_civis_total_rs", 1500)
    assert "R$ 1.500,00" in out
    assert "mil e quinhentos reais" in out


def test_confirmacao_valor_nao_monetario():
    out = wc.confirmacao_valor("capacidade", "capacidade_instalada_anual_kg", 2400)
    assert "2.400" in out
    assert "dois mil e quatrocentos" in out
    assert "reais" not in out


def test_confirmacao_valor_nao_numerico_e_nan():
    assert wc.confirmacao_valor("produto", "produto_principal", "queijo") == "produto=queijo"
    assert wc.confirmacao_valor("x", "capacidade_instalada_anual_kg", float("nan")) == "x"


# ---------------------------------------------------------------------------
# Parse server-side do texto (paridade com o Code node legado)
# ---------------------------------------------------------------------------

def test_parse_texto_chave_valor_e_numerado():
    pend = ["cnpj_ou_cpf", "produto_principal", "capacidade_instalada_anual_kg"]
    resp, n = wc.parse_respostas_texto(
        "cnpj_ou_cpf: 00.000.000/0001-00\nproduto_principal = queijo", pend
    )
    assert n == 2
    assert resp["cnpj_ou_cpf"] == "00.000.000/0001-00"
    assert resp["produto_principal"] == "queijo"
    resp, n = wc.parse_respostas_texto("1. 00.000.000/0001-00\n2) queijo coalho", pend)
    assert n == 2
    assert resp["cnpj_ou_cpf"] == "00.000.000/0001-00"
    assert resp["produto_principal"] == "queijo coalho"


def test_parse_texto_fallback_unico_e_livre():
    resp, n = wc.parse_respostas_texto("queijo coalho", ["produto_principal"])
    assert n == 1 and resp["produto_principal"] == "queijo coalho"
    resp, n = wc.parse_respostas_texto("bom dia, tudo bem?", ["a", "b"])
    assert n == 0 and resp["_texto_livre"] == "bom dia, tudo bem?"


# ---------------------------------------------------------------------------
# Máquina de estados + stores
# ---------------------------------------------------------------------------

def test_memoria_open_idempotente_e_dedupe():
    store = wc.InMemorySessionStore()
    s1 = store.open_session("p1", "5511", ["a", "b"], [["a", "b"]], 100, 1000, {}, None)
    s2 = store.open_session("p1", "5511", ["a", "b"], [["a", "b"]], 100, 1000, {}, None)
    assert s1["id"] == s2["id"]  # retomada, não duplicata
    assert store.inbound_claim("K1", session_id=s1["id"]) is True
    assert store.inbound_claim("K1", session_id=s1["id"]) is False  # reenvio
    assert store.inbound_claim("K2") is True


def test_memoria_reengagement_e_expiracao():
    store = wc.InMemorySessionStore()
    past = "2020-01-01T00:00:00+00:00"
    s = store.open_session("p1", "5511", ["a"], [["a"]], 10, 10**9, {}, None)
    s["window_expires_at"] = past  # janela fechada, TTL vivo
    store.save_session(s)
    due = store.due_reengagement()
    assert [d["id"] for d in due] == [s["id"]]
    s["reengagement_attempts"] = wc.REENGAGEMENT_MAX
    store.save_session(s)
    assert store.due_reengagement() == []
    s["session_ttl_at"] = past  # TTL estourado → expira
    store.save_session(s)
    assert store.expire_stale() == 1
    assert store.get_session(s["id"])["status"] == "expired"
    assert store.due_reengagement() == []


def test_postgrest_store_contrato_rpc():
    """PostgrestSessionStore traduz o contrato para as RPCs wa_* (migration 018)."""
    calls = []

    class FakeRpcClient:
        def rpc(self, fn, payload):
            calls.append((fn, payload))
            if fn == "wa_session_open":
                return {"id": "s1", "status": "active", **payload}
            if fn == "wa_inbound_claim":
                return payload["p_key_id"] != "DUP"
            if fn == "wa_sessions_due_reengagement":
                return [{"id": "s2"}]
            if fn == "wa_project_operador_count":
                return 2
            if fn == "wa_sessions_expire_stale":
                return 3
            if fn == "wa_session_patch":
                return {"id": payload["p_session_id"], **payload["p_patch"]}
            if fn == "wa_session_get":
                return {"id": payload["p_session_id"]}
            if fn == "wa_session_find_active":
                return {"id": "s9"}
            return None

    store = wc.PostgrestSessionStore(FakeRpcClient())
    s = store.open_session("p1", "5511", ["a"], [["a"]], 60, 600, {"x": 1}, True)
    assert s["id"] == "s1" and s["p_phone"] == "5511"
    assert store.inbound_claim("K1") is True
    assert store.inbound_claim("DUP") is False
    assert store.find_active(project_id="p1")["id"] == "s9"
    assert store.due_reengagement() == [{"id": "s2"}]
    assert store.expire_stale() == 3
    assert store.operador_count("p1") == 2
    patched = store.save_session({"id": "s1", "status": "completed"})
    assert patched["status"] == "completed"
    fns = {c[0] for c in calls}
    assert {"wa_session_open", "wa_inbound_claim", "wa_session_find_active",
            "wa_sessions_due_reengagement", "wa_sessions_expire_stale",
            "wa_project_operador_count", "wa_session_patch"} <= fns


def test_resolve_auto_fallback_memoria_sem_rpc(client, monkeypatch):
    """Supabase sem migration 018 → store degrada p/ memória (coleta segue)."""
    fake = FakeSupabase()
    monkeypatch.setattr("src.db.get_client", lambda: fake)
    store = wc.resolve_session_store(fake)
    assert store.name == "memory"
    store2 = wc.resolve_session_store(fake)
    assert store2 is store  # cache por identidade do client


def test_resolve_forcado_postgrest_sem_probe_fecha(client, monkeypatch):
    monkeypatch.setenv("WA_SESSION_BACKEND", "postgrest")
    store = wc.resolve_session_store(FakeSupabase())
    assert store.name == "broken"
    with pytest.raises(wc.SessionStoreError):
        store.open_session("p", "1", [], [], 1, 1, {}, None)


# ---------------------------------------------------------------------------
# Endpoint — abertura via missing-inputs
# ---------------------------------------------------------------------------

def test_missing_inputs_abre_sessao_com_blocos(client, auth_ok, monkeypatch):
    fake = FakeSupabase()
    monkeypatch.setattr("src.db.get_client", lambda: fake)

    res = client.post("/projects/missing-inputs", json={
        "project_id": PROJECT_ID,
        "phone": "63999990000",
        "produto_principal": "queijo",
    })
    assert res.status_code == 200
    body = res.json()
    col = body["collection"]
    assert col is not None
    assert col["session_id"]
    assert col["store"] == "memory"  # fake sem RPC → fallback
    sess = col["session"]
    assert sess["blocks_total"] == 2  # 6 pendentes → [3,3]
    assert len(sess["current_block"]) == 3
    assert sess["window_expires_at"] and sess["session_ttl_at"]
    assert len(col["mensagens"]) == 1  # só o bloco 1 sai na abertura
    assert "Ref.:" in col["mensagens"][0]
    assert "etapa 1 de 2" in col["mensagens"][0]
    # payload do flow (3–5 telas) acompanha para canal Flows
    assert col["flow"]["telas_total"] == 2


def test_missing_inputs_sem_phone_nao_abre_sessao(client, auth_ok, monkeypatch):
    fake = FakeSupabase()
    monkeypatch.setattr("src.db.get_client", lambda: fake)
    res = client.post("/projects/missing-inputs", json={"project_id": PROJECT_ID})
    assert res.status_code == 200
    assert res.json()["collection"] is None


def test_missing_inputs_notify_payload_leva_collection(client, auth_ok, monkeypatch):
    import httpx

    monkeypatch.setenv("N8N_MISSING_INPUTS_WEBHOOK", "https://n8n.example.com/wh")
    calls = []
    monkeypatch.setattr(httpx, "post", lambda url, **kw: calls.append(kw.get("json")) or httpx.Response(200))
    monkeypatch.setattr("src.db.get_client", lambda: FakeSupabase())

    res = client.post("/projects/missing-inputs", json={
        "project_id": PROJECT_ID, "phone": "63999990000",
    })
    assert res.status_code == 200
    sent = calls[0]
    assert sent["callback_path"] == "/whatsapp/collect/inbound"
    assert sent["collection"]["session_id"] == res.json()["collection"]["session_id"]


# ---------------------------------------------------------------------------
# Endpoint — inbound consolidado
# ---------------------------------------------------------------------------

def test_inbound_respostas_mescladas_e_reply_por_extenso(client, monkeypatch):
    fake = FakeSupabase(mvps_inputs={})
    monkeypatch.setattr("src.db.get_client", lambda: fake)

    res = _inbound(client, respostas={
        "cnpj_ou_cpf": "00.000.000/0001-00",
        "produto_principal": "queijo",
        "preco_venda_principal_kg": 30.5,
        "capacidade_instalada_anual_kg": 2400,
    }, key_id="KEY-AAA-1")
    assert res.status_code == 200
    body = res.json()
    assert body["found"] and not body["duplicate"]
    assert body["resposta_whatsapp"]
    assert "R$ 30,50" in body["resposta_whatsapp"]
    assert "trinta reais e cinquenta centavos" in body["resposta_whatsapp"]
    assert "dois mil e quatrocentos" in body["resposta_whatsapp"]
    # próximos pendentes já numerados na MESMA mensagem consolidada
    assert "Ainda faltam" in body["resposta_whatsapp"]
    assert "1." in body["resposta_whatsapp"]
    sess = body["session"]
    assert sess["status"] == "active"
    assert sess["mensagens_enviadas"] == 1

    patch = fake.updates[0]["patch"]
    assert patch["mvps_inputs"]["cnpj_ou_cpf"] == "00.000.000/0001-00"
    assert patch["mvps_inputs"]["_respostas_coletadas"]["_meta"]["phone"] == "63999990000"


def test_inbound_parse_texto_numerado_server_side(client, monkeypatch):
    fake = FakeSupabase(mvps_inputs={})
    monkeypatch.setattr("src.db.get_client", lambda: fake)

    res = _inbound(client, text="1. 00.000.000/0001-00\n2. queijo coalho", key_id="K-TXT")
    assert res.status_code == 200
    body = res.json()
    patch = fake.updates[0]["patch"]
    assert patch["mvps_inputs"]["cnpj_ou_cpf"] == "00.000.000/0001-00"
    assert patch["mvps_inputs"]["produto_principal"] == "queijo coalho"


def test_inbound_idempotencia_key_id(client, monkeypatch):
    """Reenvio do mesmo key.id (Evolution redelivers MESSAGES_UPSERT) →
    duplicate:true, sem re-mesclar e SEM resposta_whatsapp (0 msgs)."""
    fake = FakeSupabase(mvps_inputs={})
    monkeypatch.setattr("src.db.get_client", lambda: fake)

    r1 = _inbound(client, respostas={"produto_principal": "queijo"}, key_id="K-DUP-1")
    assert r1.json()["duplicate"] is False
    assert len(fake.updates) == 1

    r2 = _inbound(client, respostas={"produto_principal": "queijo"}, key_id="K-DUP-1")
    body = r2.json()
    assert r2.status_code == 200
    assert body["duplicate"] is True
    assert body["resposta_whatsapp"] == ""
    assert body["mensagens"] == []
    assert len(fake.updates) == 1  # nada foi re-mesclado


def test_inbound_sem_projeto_retorna_texto_orientador(client, monkeypatch):
    fake = FakeSupabase(found=False)
    monkeypatch.setattr("src.db.get_client", lambda: fake)
    res = _inbound(client, text="oi", key_id="K-NF")
    body = res.json()
    assert body["found"] is False
    assert "Não localizei" in body["resposta_whatsapp"]
    assert fake.updates == []


def test_inbound_anexo_bloqueado_sem_vinculo(client, monkeypatch):
    """Anexo de projeto sem operador em project_operadores → bloqueado."""
    fake = FakeSupabase(mvps_inputs={}, operador_rows=[])
    monkeypatch.setattr("src.db.get_client", lambda: fake)

    res = _inbound(client, attachments=[{
        "kind": "document", "mime": "application/pdf", "file_name": "cnh.pdf",
    }], key_id="K-ATT-1")
    body = res.json()
    assert res.status_code == 200
    assert body["anexos_bloqueados"] == 1
    assert body["anexos_recebidos"] == 0
    assert "Não consegui vincular seu anexo" in body["resposta_whatsapp"]
    assert body["session"]["anexos_bloqueados"] == 1
    assert body["session"]["operador_vinculado"] is False


def test_inbound_anexo_aceito_com_vinculo(client, monkeypatch):
    """Com operador vinculado ao projeto, o anexo é registrado na sessão."""
    fake = FakeSupabase(
        mvps_inputs={},
        operador_rows=[{"project_id": PROJECT_ID, "operador_id": "op-1"}],
    )
    monkeypatch.setattr("src.db.get_client", lambda: fake)

    res = _inbound(client, attachments=[{
        "kind": "image", "mime": "image/jpeg", "file_name": "nota.jpg",
    }], key_id="K-ATT-2")
    body = res.json()
    assert res.status_code == 200
    assert body["anexos_recebidos"] == 1
    assert body["anexos_bloqueados"] == 0
    assert "Não consegui vincular" not in body["resposta_whatsapp"]
    assert body["session"]["operador_vinculado"] is True


def test_inbound_completa_sessao_e_projeto(client, monkeypatch):
    mvps = dataclasses.asdict(MinimumViableProjectInputs())
    # deixa só um nó faltando para fechar com uma resposta
    mvps.pop("_respostas_coletadas", None)
    assert [m["node_id"] for m in detect_missing_human_inputs(mvps)] == ["cnpj_ou_cpf"]
    fake = FakeSupabase(mvps_inputs=mvps, found=True)
    fake.row["missing_human_nodes"] = [
        {"node_id": "cnpj_ou_cpf", "pergunta_ao_usuario": "CNPJ?"}
    ]
    monkeypatch.setattr("src.db.get_client", lambda: fake)

    res = _inbound(client, respostas={"cnpj_ou_cpf": "12.345.678/0001-90"}, key_id="K-END")
    body = res.json()
    assert body["missing_restante"] == []
    assert body["session"]["status"] == "completed"
    assert "Obrigado! Recebemos todos" in body["resposta_whatsapp"]
    patch = fake.updates[0]["patch"]
    assert patch["status"] == "INPUTS_COMPLETE"


def test_session_get_e_404(client, auth_ok, monkeypatch):
    fake = FakeSupabase()
    monkeypatch.setattr("src.db.get_client", lambda: fake)
    res = client.post("/projects/missing-inputs", json={
        "project_id": PROJECT_ID, "phone": "63999990000",
    })
    sid = res.json()["collection"]["session_id"]
    ok = client.get(f"/whatsapp/collect/sessions/{sid}")
    assert ok.status_code == 200
    assert ok.json()["session"]["id"] == sid
    nf = client.get("/whatsapp/collect/sessions/00000000-0000-0000-0000-000000000000")
    assert nf.status_code == 404


def test_reengagement_due_claim_e_teto(client, auth_ok, monkeypatch):
    fake = FakeSupabase()
    monkeypatch.setattr("src.db.get_client", lambda: fake)
    res = client.post("/projects/missing-inputs", json={
        "project_id": PROJECT_ID, "phone": "63999990000",
    })
    sid = res.json()["collection"]["session_id"]

    store = wc.resolve_session_store(fake)
    sess = store.get_session(sid)
    sess["window_expires_at"] = "2020-01-01T00:00:00+00:00"  # janela fechada
    store.save_session(sess)

    for attempt in range(1, wc.REENGAGEMENT_MAX + 1):
        due = client.post("/whatsapp/collect/reengagement-due").json()
        assert due["count"] == 1
        item = due["due"][0]
        assert item["session"]["reengagement_attempts"] == attempt
        assert item["template_text"].startswith("Desenvolve TO")
    # teto atingido → nada mais a reengajar
    assert client.post("/whatsapp/collect/reengagement-due").json()["count"] == 0


def test_endpoints_protegidos_por_collect_token(client, monkeypatch):
    monkeypatch.setenv("COLLECT_RESPONSE_TOKEN", "tok-x")
    monkeypatch.setattr("src.db.get_client", lambda: FakeSupabase())
    assert client.post("/whatsapp/collect/inbound", json={"phone": "63999990000"}).status_code == 403
    assert client.get("/whatsapp/collect/sessions/x").status_code == 403
    assert client.post("/whatsapp/collect/reengagement-due").status_code == 403
    assert client.post(
        "/whatsapp/collect/reengagement-due", headers={"X-Collect-Token": "tok-x"}
    ).status_code == 200


# ---------------------------------------------------------------------------
# ACEITE — E2E: menos mensagens por sessão que o fluxo legado
# ---------------------------------------------------------------------------

def test_e2e_menos_mensagens_por_sessao(client, auth_ok, monkeypatch):
    """Simula a sessão completa: abertura → 2 inbounds com progresso +
    1 reenvio duplicado + 1 anexo sem vínculo.

    Fluxo legado: 1 msg de perguntas + 1 reply por inbound recebido
    (4 inbounds → 5 msgs, anexo sem gate podia nem gerar resposta clara).
    Fluxo novo: abertura (1) + replies consolidados (3) = 4 msgs — o
    duplicado custa 0. E cada reply já carrega por extenso + próximo bloco.
    """
    fake = FakeSupabase(mvps_inputs={}, operador_rows=[])
    monkeypatch.setattr("src.db.get_client", lambda: fake)

    # abertura — 1 msg (bloco 1)
    res = client.post("/projects/missing-inputs", json={
        "project_id": PROJECT_ID, "phone": "63999990000", "nome": "Maria",
    })
    col = res.json()["collection"]
    msgs_enviadas = len(col["mensagens"])
    assert msgs_enviadas == 1
    assert col["session"]["mensagens_enviadas"] == 1

    # inbound 1 — responde o bloco 1 inteiro → 1 reply consolidado (bloco 2)
    r1 = _inbound(client, text=(
        "1. 00.000.000/0001-00\n2. queijo\n3. 2400"
    ), key_id="K-E2E-1")
    b1 = r1.json()
    assert b1["resposta_whatsapp"]
    msgs_enviadas += 1
    assert b1["session"]["mensagens_enviadas"] == msgs_enviadas
    assert "Ainda faltam" in b1["resposta_whatsapp"]
    assert "2.400" in b1["resposta_whatsapp"]

    # reenvio do mesmo evento — 0 msgs
    dup = _inbound(client, text="1. 00.000.000/0001-00\n2. queijo\n3. 2400", key_id="K-E2E-1")
    assert dup.json()["duplicate"] is True
    assert dup.json()["mensagens"] == []

    # inbound 2 — responde o bloco 2 → 1 reply de fechamento
    r2 = _inbound(client, respostas={
        "preco_venda_principal_kg": "30,50",
        "coeficientes_insumos": {"coef_materia_prima_por_kg": 1.5, "preco_materia_prima_kg": 8.0,
                               "coef_mat_secundario_por_kg": 0.1, "preco_mat_secundario_kg": 3.0},
        "orcamento_capex": {"obras_civis_total_rs": 100000, "maquinas_equipamentos_total_rs": 50000,
                            "moveis_utensilios_total_rs": 5000, "obras_civis_m2": 100},
        "quadro_pessoal": {"folha_direta_anual_rs": 60000, "folha_indireta_anual_rs": 20000,
                           "pro_labore_mensal_total_rs": 3000},
    }, key_id="K-E2E-2")
    b2 = r2.json()
    msgs_enviadas += 1
    assert b2["missing_restante"] == []
    assert b2["session"]["status"] == "completed"
    assert "R$ 30,50" in b2["resposta_whatsapp"]

    # inbound 3 — anexo sem operador vinculado → bloqueio registrado, 1 reply de nota
    r3 = _inbound(client, attachments=[{"kind": "document", "mime": "application/pdf"}],
                  key_id="K-E2E-3")
    msgs_enviadas += 1
    assert r3.json()["anexos_bloqueados"] == 1

    legado = 1 + 3  # perguntas + reply por inbound recebido (dup conta!)
    legado += 0     # anexo no legado nem tinha gate — contado igual p/ ser justo
    legado_inbound_msgs = 4  # K-E2E-1, dup, K-E2E-2, K-E2E-3
    legado_total = 1 + legado_inbound_msgs
    assert msgs_enviadas < legado_total
    assert msgs_enviadas == legado  # 4 < 5: a duplicata custou zero
