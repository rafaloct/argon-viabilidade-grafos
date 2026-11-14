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
    yield
    api._NOTIFY_RATE_PHONE.clear()
    api._NOTIFY_RATE_IP.clear()
    api._AI_RATE_IP.clear()
