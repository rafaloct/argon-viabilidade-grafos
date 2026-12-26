"""FIX-CONF-02 (AUD-CONF-02) — rotas de dossiê ``/projects/{id}/*``,
``/api/v1/projects/*`` e ``/proposals*`` exigem sessão da equipe de apoio.

Cada rota é testada em três cenários, offline (Supabase/Auth mockados):

* sem ``Authorization``           → 401
* token inválido/expirado         → 401
* usuário autenticado sem papel   → 403
* papel insuficiente p/ a ação    → 403 (rotas de escrita exigem operador+)
* papel suficiente                → passa da camada de auth (não 401/403)
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from src import auth, db
from src.api import app

PID = "00000000-0000-0000-0000-00000000dead"

# (método, caminho, papel mínimo exigido)
ROTAS = [
    ("GET", f"/projects/{PID}/documents?kind=carta_consulta&format=html", "leitor"),
    ("GET", f"/projects/{PID}/documentacao", "leitor"),
    ("POST", f"/projects/{PID}/documentacao", "operador"),
    ("GET", f"/projects/{PID}/export/xlsx", "leitor"),
    ("GET", f"/projects/{PID}/export/e-fno", "leitor"),
    ("GET", f"/projects/{PID}/export/pacote", "leitor"),
    ("POST", f"/projects/{PID}/export/google-doc", "operador"),
    ("GET", f"/projects/{PID}/credit-review", "leitor"),
    ("GET", f"/projects/{PID}/socioambiental-pre-check", "leitor"),
    ("GET", f"/projects/{PID}/agency-dispatch", "leitor"),
    ("DELETE", f"/projects/{PID}", "supervisor"),
    ("POST", "/api/v1/projects", "operador"),
    ("GET", f"/api/v1/projects/{PID}", "leitor"),
    ("PUT", f"/api/v1/projects/{PID}/participants", "operador"),
    ("PUT", f"/api/v1/projects/{PID}/capex-items", "operador"),
    ("PUT", f"/api/v1/projects/{PID}/bom-and-ramp", "operador"),
    ("PUT", f"/api/v1/projects/{PID}/labor-and-taxes", "operador"),
    ("PUT", f"/api/v1/projects/{PID}/working-capital", "operador"),
    ("POST", f"/api/v1/projects/{PID}/calculate", "operador"),
    ("POST", f"/api/v1/projects/{PID}/submit", "operador"),
    ("GET", "/proposals", "leitor"),
    ("GET", f"/proposals/{PID}", "leitor"),
    ("GET", f"/proposals/{PID}/checklist", "leitor"),
]
IDS = [f"{m} {p.split('?')[0]}" for m, p, _ in ROTAS]


class _FakeBase:
    """Cliente PostgREST falso: ``with_token`` devolve um cliente cujo
    ``select('operadores')`` responde com o papel configurado."""

    def __init__(self, papel=None):
        self.papel = papel

    def with_token(self, token):
        return self

    def select(self, table, params=None):
        if table == "operadores":
            return [{"nome": "X", "papel": self.papel}] if self.papel else []
        return []

    def rpc(self, fn, payload=None):
        return True  # dono do projeto; a recusa tem testes próprios abaixo


@pytest.fixture()
def client():
    return TestClient(app)


def _call(client, metodo, caminho, headers=None):
    return client.request(metodo, caminho, headers=headers or {}, json={} if metodo != "GET" and metodo != "DELETE" else None)


@pytest.mark.parametrize("metodo,caminho,_papel", ROTAS, ids=IDS)
def test_sem_authorization_retorna_401(client, monkeypatch, metodo, caminho, _papel):
    monkeypatch.setattr(db, "get_client", lambda: _FakeBase())
    assert _call(client, metodo, caminho).status_code == 401


@pytest.mark.parametrize("metodo,caminho,_papel", ROTAS, ids=IDS)
def test_token_invalido_retorna_401(client, monkeypatch, metodo, caminho, _papel):
    monkeypatch.setattr(db, "get_client", lambda: _FakeBase())
    monkeypatch.setattr(auth, "verify_jwt", lambda token: None)
    res = _call(client, metodo, caminho, {"Authorization": "Bearer expirado"})
    assert res.status_code == 401


@pytest.mark.parametrize("metodo,caminho,_papel", ROTAS, ids=IDS)
def test_usuario_sem_papel_na_equipe_retorna_403(client, monkeypatch, metodo, caminho, _papel):
    monkeypatch.setattr(db, "get_client", lambda: _FakeBase(papel=None))
    monkeypatch.setattr(auth, "verify_jwt", lambda token: {"id": "u1", "email": "a@b"})
    res = _call(client, metodo, caminho, {"Authorization": "Bearer ok"})
    assert res.status_code == 403


@pytest.mark.parametrize(
    "metodo,caminho,papel_min",
    [r for r in ROTAS if r[2] != "leitor"],
    ids=[i for i, r in zip(IDS, ROTAS) if r[2] != "leitor"],
)
def test_papel_insuficiente_retorna_403(client, monkeypatch, metodo, caminho, papel_min):
    # papel imediatamente abaixo do exigido
    abaixo = {"operador": "leitor", "supervisor": "operador"}[papel_min]
    monkeypatch.setattr(db, "get_client", lambda: _FakeBase(papel=abaixo))
    monkeypatch.setattr(auth, "verify_jwt", lambda token: {"id": "u1", "email": "a@b"})
    res = _call(client, metodo, caminho, {"Authorization": "Bearer ok"})
    assert res.status_code == 403


@pytest.mark.parametrize("metodo,caminho,papel_min", ROTAS, ids=IDS)
def test_papel_suficiente_passa_da_camada_de_auth(client, monkeypatch, metodo, caminho, papel_min):
    monkeypatch.setattr(db, "get_client", lambda: _FakeBase(papel=papel_min))
    monkeypatch.setattr(auth, "verify_jwt", lambda token: {"id": "u1", "email": "a@b"})
    res = _call(client, metodo, caminho, {"Authorization": "Bearer ok"})
    # o handler pode responder 404/422/etc. (projeto inexistente no fake) —
    # o que importa é que não foi barrado por autenticação/autorização.
    assert res.status_code not in (401, 403)


def test_require_role_e_memoizado_por_papel():
    """A fixture ``auth_ok`` depende de ``require_role(x) is require_role(x)``."""
    assert auth.require_role("leitor") is auth.require_role("leitor")
    assert auth.require_role("leitor") is not auth.require_role("operador")


# ---------------------------------------------------------------------------
# Inventário: rota nova que leia dado persistido nasce fechada (#111)
# ---------------------------------------------------------------------------

# Leem/gravam registro persistido sem sessão de operador, por desenho:
ABERTAS_POR_DESENHO = {
    # credencial de máquina (n8n) em X-Collect-Token — ver teste abaixo
    ("GET", "/whatsapp/collect/sessions/{session_id}"),
    # só status/payment_id da taxa, consultado por quem está pagando
    ("GET", "/pagamentos/taxa-elaboracao/{project_id}"),
}


def _rotas(routes):
    for r in routes:
        if hasattr(r, "dependant"):
            yield r
        elif hasattr(r, "original_router"):  # include_router nas versões novas do FastAPI
            yield from _rotas(r.original_router.routes)


def _exige_papel(dependant) -> bool:
    guardas = {auth.require_role(papel) for papel in auth.ROLE_LEVEL}
    return any(d.call in guardas or _exige_papel(d) for d in dependant.dependencies)


def test_toda_rota_com_registro_persistido_exige_papel():
    """Dossiê/export é endereçado por ``{project_id}``, ``{processo_id}`` ou
    ``{proposal_id}`` (e pelas listagens). As variantes ``POST /projects/export/*``
    sem id ficam de fora: calculam só sobre o corpo enviado por quem chama."""
    vistas, abertas = set(), set()
    for r in _rotas(app.routes):
        # /intake grava proposta com CNPJ/CPF (migration 020 em produção):
        # escrita persistida também nasce fechada, não só leitura por id.
        persistida = "_id}" in r.path or r.path in {"/proposals", "/processos", "/intake"}
        if not persistida:
            continue
        for metodo in r.methods - {"HEAD", "OPTIONS"}:
            vistas.add((metodo, r.path))
            if not _exige_papel(r.dependant):
                abertas.add((metodo, r.path))
    # o inventário precisa enxergar os dois routers (api e api_fco)
    assert ("GET", "/projects/{project_id}/export/xlsx") in vistas
    assert ("GET", "/api/v1/projects/{project_id}") in vistas
    nao_classificadas = abertas - ABERTAS_POR_DESENHO - {("GET", "/sheet-sections/{section_id}")}
    assert not nao_classificadas, f"rotas sem autenticação: {sorted(nao_classificadas)}"


def test_sessao_whatsapp_exige_token_de_maquina(client, monkeypatch):
    monkeypatch.setenv("COLLECT_RESPONSE_TOKEN", "segredo")
    assert client.get(f"/whatsapp/collect/sessions/{PID}").status_code == 403


class _ClientPosse(_FakeBase):
    """Operador comum; ``rpc`` devolve ou lança o que o cenário pedir."""

    resposta: object = None

    def rpc(self, fn, payload=None):
        assert fn == "acesso_projeto"
        if isinstance(self.resposta, Exception):
            raise self.resposta
        return self.resposta


# Leem o dossiê com service_role: a posse precisa ser conferida na API (#112).
DOSSIE = [(m, c) for m, c, _ in ROTAS if c.startswith("/projects/") and m != "DELETE"]


def _erro_http(status):
    import httpx

    resp = httpx.Response(status, request=httpx.Request("POST", "http://x"))
    return httpx.HTTPStatusError("x", request=resp.request, response=resp)


@pytest.mark.parametrize("resposta,status", [(False, 404), (None, 404), (_erro_http(404), 404), (_erro_http(500), 502)],
                         ids=["alheio", "nulo", "funcao-ausente", "banco-fora"])
@pytest.mark.parametrize("metodo,caminho", DOSSIE, ids=[f"{m} {c.split('?')[0]}" for m, c in DOSSIE])
def test_dossie_de_projeto_alheio_nega(client, monkeypatch, metodo, caminho, resposta, status):
    fake = _ClientPosse(papel="operador")
    fake.resposta = resposta
    monkeypatch.setattr(db, "get_client", lambda: fake)
    monkeypatch.setattr(db, "get_service_role_client", lambda *a, **k: None)
    monkeypatch.setattr(auth, "verify_jwt", lambda token: {"id": "u1", "email": "a@b"})
    assert _call(client, metodo, caminho, {"Authorization": "Bearer ok"}).status_code == status


def test_toda_rota_de_dossie_confere_posse():
    """Rota nova em ``/projects/{project_id}`` nasce com posse ou só para gestão."""
    posse = {auth.require_project(p) for p in auth.ROLE_LEVEL}
    gestao = {auth.require_role(p) for p in ("supervisor", "admin")}

    def tem(dependant):
        return any(d.call in posse | gestao or tem(d) for d in dependant.dependencies)

    rotas = [r for r in _rotas(app.routes) if r.path.startswith("/projects/{project_id}")]
    assert len(rotas) >= 12
    assert [r.path for r in rotas if not tem(r.dependant)] == []
