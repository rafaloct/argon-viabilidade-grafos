"""AUD-CONF-1 — evidência reproduzível da auditoria de confidencialidade e
segurança do Desenvolve TO.

Mesma convenção de ``test_aud_met_1_*.py``:

* ``test_*_controle`` → controles POSITIVOS: comportamento correto que deve
  continuar valendo.
* ``test_AUD_CONF_NN_*`` marcados ``xfail(strict=True, raises=AssertionError)``
  → o teste afirma o comportamento CORRETO; hoje ele falha (= defeito
  reproduzido). Ao corrigir o defeito o teste vira XPASS, a suíte quebra por
  ``strict`` e o marcador deve ser removido — o achado fica provadamente
  fechado.

Natureza: auditoria somente leitura. Nenhum código de produção é alterado
por este arquivo. Tudo offline — Supabase/Google/Mercado Pago/Bedrock são
substituídos por mocks ou lidos como arquivos-fonte (migrations .sql,
static_index.html); nenhuma chamada de rede é feita e nenhum valor de
segredo real é lido ou impresso (apenas checada a *presença* de variáveis
de ambiente, nunca o conteúdo).

Evidência crua: ``python -m pytest tests/audit --runxfail -q -k AUD_CONF``
"""

from __future__ import annotations

import base64
import json
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src import auth, db, gdocs_export, mercadopago_checkout, rag_context
from src.api import app

REPO_ROOT = Path(__file__).resolve().parents[2]
MIGRATIONS_DIR = REPO_ROOT / "supabase" / "migrations"
STATIC_INDEX = REPO_ROOT / "src" / "static_index.html"

xfail_aud = lambda ident: pytest.mark.xfail(  # noqa: E731
    strict=True, raises=AssertionError, reason=ident
)


@pytest.fixture(autouse=True)
def _no_supabase_key(monkeypatch):
    monkeypatch.delenv("SUPABASE_KEY", raising=False)
    monkeypatch.delenv("SUPABASE_SERVICE_ROLE_KEY", raising=False)
    monkeypatch.delenv("SUPABASE_ANON_KEY", raising=False)


@pytest.fixture()
def client():
    return TestClient(app)


def _jwt(role: str, **extra) -> str:
    def b64(d):
        return base64.urlsafe_b64encode(json.dumps(d).encode()).rstrip(b"=").decode()
    payload = {"role": role, "ref": "x", "exp": 9999999999, **extra}
    return f"{b64({'alg': 'HS256'})}.{b64(payload)}.sig"


class _FakeProjectClient:
    """Cliente PostgREST falso com um projeto persistido (CNPJ/CPF reais e
    razão social), para demonstrar o que um endpoint devolve."""

    def __init__(self, row=None):
        self.row = row or {
            "id": "00000000-0000-0000-0000-00000000dead",
            "razao_social": "Duty Indústria e Comércio de Charque Ltda.",
            "mvps_inputs": {"cnpj_ou_cpf": "11222333000181", "razao_social": "Duty Ltda."},
            "calculated_kpis": {},
        }

    def select(self, table, params=None):
        return [self.row]


def _sql(nome: str) -> str:
    path = MIGRATIONS_DIR / nome
    assert path.exists(), f"migration ausente: {nome}"
    return path.read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# Controles positivos
# ---------------------------------------------------------------------------


def test_processos_exige_bearer_token_controle(client, monkeypatch):
    """A fila de atendimento (/processos) é o único grupo de rotas com
    ``Depends(auth.require_role(...))`` — sem Authorization, 401 (mesmo com
    o Supabase configurado e alcançável)."""
    monkeypatch.setattr(db, "get_client", lambda: _FakeProjectClient())
    res = client.get("/processos")
    assert res.status_code == 401


def test_config_public_nao_vaza_service_role_jwt_controle(client, monkeypatch):
    monkeypatch.setenv("SUPABASE_KEY", _jwt("service_role"))
    body = client.get("/config/public").json()
    assert body["supabase_anon_key"] == ""


def test_mercadopago_webhook_rejeita_assinatura_invalida_controle(client, monkeypatch):
    monkeypatch.setenv("MERCADOPAGO_WEBHOOK_SECRET", "segredo-teste")
    res = client.post(
        "/pagamentos/mercadopago/webhook?type=payment&data.id=123",
        json={},
        headers={"x-signature": "ts=1,v1=deadbeef", "x-request-id": "r1"},
    )
    assert res.status_code == 401


def test_mercadopago_webhook_assinatura_valida_e_aceita_controle():
    import hmac
    import hashlib
    import os
    os.environ["MERCADOPAGO_WEBHOOK_SECRET"] = "segredo-teste"
    try:
        manifest = "id:123;request-id:r1;ts:999;"
        v1 = hmac.new(b"segredo-teste", manifest.encode(), hashlib.sha256).hexdigest()
        assert mercadopago_checkout.verify_webhook_signature(f"ts=999,v1={v1}", "r1", "123")
        assert not mercadopago_checkout.verify_webhook_signature(f"ts=999,v1=00", "r1", "123")
    finally:
        del os.environ["MERCADOPAGO_WEBHOOK_SECRET"]


def test_rag_context_exclui_pii_e_financeiro_controle():
    """rag_context.build_project_context deliberadamente não inclui
    cnpj/cpf, razão social nem valores monetários no texto enviado ao RAG."""
    project = {
        "id": "p1", "municipio": "Palmas", "uf": "TO", "setor": "Agroindústria",
        "porte_enquadrado": "MEI", "fundo_competente": "FNO",
        "cnpj_cpf": "11222333000181", "razao_social": "Duty Ltda.",
        "status": "DRAFT", "missing_human_nodes": [],
    }
    ctx = rag_context.build_project_context(project)
    flat = json.dumps(ctx, ensure_ascii=False)
    assert "11222333000181" not in flat and "Duty Ltda." not in flat


def test_migration_010_endurece_rls_tabelas_core_controle():
    sql = _sql("010_harden_rls_core_tables_anon.sql")
    assert "ENABLE ROW LEVEL SECURITY" in sql
    assert "REVOKE INSERT, UPDATE, DELETE" in sql


def test_mercadopago_public_key_e_a_unica_chave_mp_exposta_controle(client):
    body = client.get("/config/public").json()
    assert "mercadopago_access_token" not in json.dumps(body)
    assert set(body.keys()) >= {
        "supabase_url", "supabase_anon_key", "auth_required",
        "mercadopago_public_key", "mercadopago_checkout_enabled",
    }


_MIG14 = "014_project_operadores_posse_rls.sql"
_TABELAS_PII = [
    "project_debts_scr",
    "project_restrictives",
    "project_capital_structure",
    "project_participants",
    "project_economic_group",
]


def test_migration_014_posse_explicita_por_projeto_controle():
    """FIX-CONF-03: a migration 014 modela posse explícita
    (``project_operadores`` projeto↔operador) e rebaixa as 5 policies de
    leitura `authenticated` para ``is_project_member(project_id)`` — fim da
    leitura cross-tenant."""
    sql = _sql(_MIG14)
    for token in (
        "viabilidade_graph.project_operadores",
        "REFERENCES viabilidade_graph.operadores(id)",
        "REFERENCES viabilidade_graph.projects(id)",
        "is_project_member",
        "SECURITY DEFINER",
        "auth.uid()",
        "ENABLE ROW LEVEL SECURITY",
    ):
        assert token in sql, f"token ausente em {_MIG14}: {token}"
    for tabela in _TABELAS_PII:
        m = re.search(
            rf'CREATE POLICY "authenticated_read_{tabela}"\s+ON viabilidade_graph\.{tabela}\s+'
            rf"FOR SELECT\s+TO authenticated\s+USING \(viabilidade_graph\.is_project_member\(project_id\)\)",
            sql,
        )
        assert m, f"policy por posse ausente para {tabela} em {_MIG14}"


def test_migration_014_anon_sem_acesso_a_pii_e_membership_controle():
    """anon não recebe nenhum GRANT sobre as tabelas de PII/financeiro nem
    sobre a tabela de posse — e a migration revoga explicitamente os grants
    herdados dos default privileges da migration 002."""
    sql = _sql(_MIG14)
    for tabela in [*_TABELAS_PII, "project_operadores"]:
        assert not re.search(
            rf"GRANT [^\n]*{tabela}[^\n]*TO anon", sql
        ), f"GRANT para anon em {tabela}"
    assert re.search(r"REVOKE [^\n]*\n[^;]*FROM anon", sql)


def test_migration_014_membership_nao_autoatribuivel_controle():
    """A posse não é autoatribuível: `authenticated` não pode escrever em
    project_operadores (escrita exclusiva de service_role)."""
    sql = _sql(_MIG14)
    assert re.search(
        r"REVOKE INSERT, UPDATE, DELETE\s+ON viabilidade_graph\.project_operadores\s+FROM authenticated",
        sql,
    )
    assert "service_role_full_access_project_operadores" in sql


def test_sync_project_membership_sem_service_role_e_noop_controle(monkeypatch):
    """Sem SUPABASE_SERVICE_ROLE_KEY o reconcile é no-op silencioso — o RLS
    permanece fail-closed (sem membership ninguém lê via authenticated)."""
    from src import processos

    monkeypatch.setattr(db, "get_service_role_client", lambda schema="viabilidade_graph": None)
    assert processos.sync_project_membership("proj-1") is None


class _FakeMembershipClient:
    """Emula o client service_role: processos com responsável + operadores."""

    def __init__(self):
        self.deleted, self.inserted = [], []

    def select(self, table, params=None):
        if table == "processos":
            return [{"responsavel": "Ana"}, {"responsavel": None}]
        if table == "operadores":
            return [
                {"id": "op-1", "nome": "Ana", "email": "ana@equipe"},
                {"id": "op-2", "nome": "Bruno", "email": "bruno@equipe"},
            ]
        return []

    def delete(self, table, params=None):
        self.deleted.append((table, params))
        return []

    def insert(self, table, rows):
        self.inserted.append((table, rows))
        return rows if isinstance(rows, list) else [rows]


def test_sync_project_membership_reconcilia_responsaveis_controle(monkeypatch):
    """O reconcile apaga memberships 'responsavel' do projeto e recria só
    para operadores ativos que são responsáveis atuais (nome OU e-mail)."""
    from src import processos

    fake = _FakeMembershipClient()
    monkeypatch.setattr(db, "get_service_role_client",
                        lambda schema="viabilidade_graph": fake)
    processos.sync_project_membership("proj-9")

    assert fake.deleted == [(
        "project_operadores",
        {"project_id": "eq.proj-9", "papel_no_projeto": "eq.responsavel"},
    )]
    assert fake.inserted == [(
        "project_operadores",
        [{"project_id": "proj-9", "operador_id": "op-1",
          "papel_no_projeto": "responsavel"}],
    )]


# ---------------------------------------------------------------------------
# Achados
# ---------------------------------------------------------------------------


def test_AUD_CONF_01_config_public_nao_vaza_secret_key_formato_novo(client, monkeypatch):
    """``_public_anon_key`` só sabe reconhecer JWT clássico do Supabase Auth
    (3 partes separadas por ponto com claim 'role'). As novas chaves do
    Supabase (``sb_publishable_...`` / ``sb_secret_...``, documentadas no
    próprio AGENTS.md como o formato usado em produção) não têm ponto: o
    parse falha, cai no 'except: pass' e a chave é devolvida *como está* —
    inclusive se for a ``sb_secret_...`` (service_role) colocada por engano
    em SUPABASE_KEY. Isso expõe a chave privilegiada a qualquer visitante
    via GET /config/public."""
    monkeypatch.setenv("SUPABASE_KEY", "sb_secret_abcdefghijklmnopqrstuvwxyz0123456789")
    body = client.get("/config/public").json()
    assert body["supabase_anon_key"] == "", (
        f"chave não-JWT (potencial service_role sb_secret_*) exposta ao cliente: "
        f"{body['supabase_anon_key'][:14]}..."
    )


@pytest.mark.parametrize("path", [
    "/projects/{id}/documents?kind=carta_consulta&format=html",
    "/projects/{id}/documentacao",
    "/projects/{id}/export/xlsx",
    "/projects/{id}/export/e-fno",
    "/projects/{id}/credit-review",
    "/projects/{id}/socioambiental-pre-check",
])
def test_AUD_CONF_02_endpoints_de_dossie_exigem_sessao_autenticada(client, monkeypatch, path):
    """Os endpoints que servem o dossiê completo do projeto (CNPJ/CPF, razão
    social, KPIs financeiros, Carta Consulta/Projeto Definitivo em PDF/XLSX)
    não têm ``Depends(auth.require_role(...))`` — apenas o UUID do projeto na
    URL. Qualquer pessoa com o link (ou que enumere/adivinhe o UUID, ou a
    quem o link tenha vazado via log/e-mail/print) baixa o dossiê completo
    sem autenticação, ao contrário de /processos/* (controle ✔)."""
    monkeypatch.setattr(db, "get_client", lambda: _FakeProjectClient())
    url = path.format(id="00000000-0000-0000-0000-00000000dead")
    res = client.get(url)
    assert res.status_code in (401, 403), (
        f"GET {url} sem Authorization respondeu {res.status_code} "
        "(esperado 401/403 — dossiê com CNPJ/CPF/financeiro exposto)"
    )


@pytest.mark.parametrize("migration,tabela", [
    ("012_endividamento_scr_restritivos.sql", "project_debts_scr"),
    ("012_endividamento_scr_restritivos.sql", "project_restrictives"),
    ("013_participantes_arvore_societaria.sql", "project_participants"),
    ("013_participantes_arvore_societaria.sql", "project_capital_structure"),
    ("013_participantes_arvore_societaria.sql", "project_economic_group"),
])
def test_AUD_CONF_03_leitura_authenticated_e_isolada_por_projeto(migration, tabela):
    """FIX: as policies 'authenticated_read_<tabela>' não podem mais ser
    ``USING (true)`` — o gate mínimo exige operador ativo (auth.uid()
    presente na cláusula) e a migration 014 eleva o isolamento a posse por
    projeto via is_project_member()."""
    sql = _sql(migration)
    m = re.search(
        rf'CREATE POLICY "authenticated_read_{tabela}"\s+ON viabilidade_graph\.{tabela}\s+FOR SELECT\s+TO authenticated\s+USING \(([^)]*)\)',
        sql,
    )
    assert m, f"policy authenticated_read_{tabela} não encontrada em {migration}"
    clausula = m.group(1).strip()
    assert clausula != "true", (
        f"policy de leitura de {tabela} não restringe por projeto/operador "
        f"(USING ({clausula}) — leitura cross-tenant liberada para qualquer authenticated)"
    )
    assert "auth.uid" in clausula, (
        f"policy de leitura de {tabela} não vincula a sessão a um operador "
        f"(USING ({clausula})) — esperado gate por auth.uid()"
    )


@xfail_aud("AUD-CONF-04")
def test_AUD_CONF_04_export_google_doc_nao_deveria_ser_editavel_por_qualquer_um_por_padrao():
    """``export_html_to_google_doc`` (chamado por 2 rotas em api.py com
    ``Query("anyone_writer")`` como default) publica a Carta Consulta /
    Projeto Definitivo — com CNPJ/CPF e dados financeiros — num link do
    Google Docs que QUALQUER pessoa com a URL pode EDITAR (não apenas ler).
    Um default seguro deveria ser 'restricted' ou, no mínimo,
    'anyone_reader'."""
    import inspect
    sig = inspect.signature(gdocs_export.export_html_to_google_doc)
    default_share = sig.parameters["share"].default
    assert default_share != "anyone_writer", (
        f"default de compartilhamento do export Google Docs é {default_share!r} "
        "(qualquer um com o link edita o dossiê confidencial)"
    )


@xfail_aud("AUD-CONF-05")
def test_AUD_CONF_05_operadores_nao_e_legivel_por_anon():
    """``operadores_read_anon`` (migration 006) concede SELECT a ``anon``
    sem Authorization — nome, e-mail e papel de toda a equipe de apoio
    (gestão/operadores do Desenvolve TO) ficam listáveis via PostgREST com
    a chave anon pública, sem nenhuma sessão."""
    sql = _sql("006_operadores_auth.sql")
    m = re.search(
        r'CREATE POLICY operadores_read_anon ON viabilidade_graph\.operadores\s+'
        r'FOR SELECT TO (\w+)',
        sql,
    )
    assert not (m and m.group(1) == "anon"), (
        "policy 'operadores_read_anon' concede SELECT a anon na tabela "
        "operadores (nome/e-mail/papel da equipe listáveis sem sessão)"
    )


@xfail_aud("AUD-CONF-06")
def test_AUD_CONF_06_spa_possui_helper_de_escape_html():
    """A SPA (``static_index.html``, ~9800 linhas) interpola dados vindos do
    backend (nome de processo, responsável, observações, razão social) em
    template literals atribuídos a ``innerHTML`` em dezenas de pontos, e
    não existe nenhuma função de escape HTML (``escapeHtml``/``esc``/``h``)
    em todo o arquivo. Combinado com o JWT de sessão (access_token +
    refresh_token) guardado em ``localStorage`` (não httpOnly), qualquer
    XSS armazenado via um campo de texto livre do projeto persiste a
    captura do token da sessão do operador."""
    texto = STATIC_INDEX.read_text(encoding="utf-8", errors="ignore")
    tem_helper = bool(re.search(r"function\s+(escapeHtml|escHtml|esc|sanitizeHtml)\s*\(", texto))
    assert tem_helper, "nenhum helper de escape HTML encontrado em static_index.html"


@xfail_aud("AUD-CONF-06")
def test_AUD_CONF_06_token_de_sessao_nao_deveria_ir_para_localstorage():
    """Tokens de longa duração (refresh_token) em ``localStorage`` são
    legíveis por qualquer script que rode no mesmo documento (XSS) e
    persistem entre sessões — o padrão mais seguro é cookie httpOnly
    (fora do alcance de JS) ou, no mínimo, sessionStorage apenas para o
    access_token de curta duração, nunca o refresh_token."""
    texto = STATIC_INDEX.read_text(encoding="utf-8", errors="ignore")
    m = re.search(r"localStorage\.setItem\('dto_auth',\s*JSON\.stringify\(\{([^}]*)\}\)", texto)
    assert m, "padrão de armazenamento de sessão não encontrado (ajustar o teste se renomeado)"
    assert "refresh_token" not in m.group(1), (
        "refresh_token do Supabase Auth gravado em localStorage (acessível a qualquer XSS)"
    )
