"""Fixtures globais da suíte.

Reseta o estado em memória do rate limit de notificação WhatsApp entre
testes — os limitadores são dicts module-level em ``src.api`` e, sem reset,
chamadas acumuladas com o mesmo telefone/IP fariam testes legítimos falhar.

Também corta a rede externa: sem isso, gerar um documento num teste consultava
o TransfereGov e o IBGE de verdade, e a suíte dependia de sites do governo.
"""

import os

import httpx
import pytest

import src.api as api


_LOCAIS = {"localhost", "127.0.0.1", "::1", "testserver"}


@pytest.fixture(autouse=True, scope="session")
def _sem_rede_externa():
    """Pedido HTTP para fora falha na hora, como site fora do ar.

    O código já trata essa falha (usa a cópia versionada). Teste que precisa de
    resposta simula a fonte. ``TESTES_COM_REDE=1`` libera, para uso local.
    """
    if os.environ.get("TESTES_COM_REDE") == "1":
        yield
        return
    originais = httpx.HTTPTransport.handle_request, httpx.AsyncHTTPTransport.handle_async_request

    def _confere(request):
        if request.url.host not in _LOCAIS:
            raise httpx.ConnectError(f"rede externa bloqueada nos testes: {request.url.host}", request=request)

    def _sincrono(self, request):
        _confere(request)
        return originais[0](self, request)

    async def _assincrono(self, request):
        _confere(request)
        return await originais[1](self, request)

    httpx.HTTPTransport.handle_request = _sincrono
    httpx.AsyncHTTPTransport.handle_async_request = _assincrono
    yield
    httpx.HTTPTransport.handle_request, httpx.AsyncHTTPTransport.handle_async_request = originais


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
