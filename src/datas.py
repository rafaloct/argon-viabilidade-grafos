"""Data de hoje em Brasília e no Tocantins.

O servidor roda em UTC: depois das 21h, ``date.today()`` já devolve o dia
seguinte, e documento, validade e prazo saíam com um dia a mais.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

BRASILIA = timezone(timedelta(hours=-3))   # sem horário de verão desde 2019


def agora() -> datetime:
    return datetime.now(BRASILIA)


def hoje() -> date:
    return agora().date()
