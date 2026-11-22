"""FIX-CONF-02 (AUD-CONF-02) — rotas de dossiê ``/projects/{id}/*`` e
``/api/v1/projects/*`` exigem sessão da equipe de apoio.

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
