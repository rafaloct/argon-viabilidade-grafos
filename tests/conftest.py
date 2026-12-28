"""Fixtures globais da suíte.

Reseta o estado em memória do rate limit de notificação WhatsApp entre
testes — os limitadores são dicts module-level em ``src.api`` e, sem reset,
chamadas acumuladas com o mesmo telefone/IP fariam testes legítimos falhar.
"""

import pytest

import src.api as api


@pytest.fixture(autouse=True)
def _reset_notify_rate_limits():
    api._NOTIFY_RATE_PHONE.clear()
    api._NOTIFY_RATE_IP.clear()
    api._AI_RATE_IP.clear()
    api._ENRICH_RATE_IP.clear()
    yield
    api._NOTIFY_RATE_PHONE.clear()
    api._NOTIFY_RATE_IP.clear()
    api._AI_RATE_IP.clear()
    api._ENRICH_RATE_IP.clear()


@pytest.fixture()
def auth_ok():
    """Sessão de equipe de apoio simulada (papel admin) para os testes de
    rotas que, após FIX-CONF-02, exigem ``Depends(auth.require_role(...))``.

    ``require_role`` é memoizada por papel, então o mesmo callable é usado nas
    rotas e aqui — o override cobre todas. Testes de *negação* (401/403) NÃO
    devem usar esta fixture.
    """
    from src import auth

    ctx = auth.AuthCtx(
        user={"id": "00000000-0000-0000-0000-000000000001", "email": "t@t"},
        operador={"papel": "admin", "nome": "Teste"},
        token="t",
        client=None,
    )
    for role in auth.ROLE_LEVEL:
        api.app.dependency_overrides[auth.require_role(role)] = lambda ctx=ctx: ctx
    api.app.dependency_overrides[api._operador_se_grava] = lambda: None
    api.app.dependency_overrides[api._operador_se_salva] = lambda: ctx
    yield ctx
    api.app.dependency_overrides.pop(api._operador_se_grava, None)
    api.app.dependency_overrides.pop(api._operador_se_salva, None)
    for role in auth.ROLE_LEVEL:
        api.app.dependency_overrides.pop(auth.require_role(role), None)
