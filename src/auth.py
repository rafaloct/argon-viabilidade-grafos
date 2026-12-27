"""Autenticação e papéis da equipe de apoio (Supabase Auth).

Sessão: JWT emitido pelo Supabase Auth (e-mail/senha). O backend valida o
token em ``/auth/v1/user`` e busca o papel do operador na tabela
``operadores`` com **service_role** (a tabela não é legível por ``anon`` —
AUD-CONF-05); sem a chave privilegiada, o JWT do próprio operador
(``authenticated``) é o fallback: a policy ``operadores_le_propria_linha``
(migration 019) deixa cada operador ler só a própria linha.
Os dados de processos são acessados com o **JWT do próprio operador**
(RLS authenticated) — não mais com a chave anon.

Papéis (hierarquia crescente): leitor < operador < supervisor < admin.
"""

from __future__ import annotations

import functools
import os
from dataclasses import dataclass
from typing import Optional

import httpx
from fastapi import Depends, Header, HTTPException

from src import db

ROLE_LEVEL = {"leitor": 1, "operador": 2, "supervisor": 3, "admin": 4}

_TIMEOUT = 10.0


def _base_url() -> str:
    return os.environ.get(
        "SUPABASE_URL", "https://lgtphbbpgqnzduhtyate.supabase.co"
    ).rstrip("/")


def anon_key() -> str:
    return (
        os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "").strip()
        or os.environ.get("SUPABASE_KEY", "").strip()
    )


def verify_jwt(token: str) -> Optional[dict]:
    """Valida o JWT do operador no Supabase Auth. None = inválido/expirado."""
    resp = httpx.get(
        f"{_base_url()}/auth/v1/user",
        headers={"apikey": anon_key(), "Authorization": f"Bearer {token}"},
        timeout=_TIMEOUT,
    )
    if resp.status_code != 200:
        return None
    data = resp.json()
    return data if data.get("id") else None


@dataclass
class AuthCtx:
    """Contexto de autenticação: operador + client PostgREST com seu JWT."""
    user: dict
    operador: dict
    token: str
    client: object

    @property
    def nome(self) -> str:
        return self.operador.get("nome") or self.user.get("email", "")

    @property
    def papel(self) -> str:
        return self.operador.get("papel", "leitor")


@functools.lru_cache(maxsize=None)
def require_role(min_role: str):
    """Dependência FastAPI: exige sessão válida e papel >= ``min_role``."""
    async def dep(authorization: Optional[str] = Header(None)) -> AuthCtx:
        base = db.get_client()
        if base is None:
            raise HTTPException(status_code=503,
                                detail="Persistência indisponível (SUPABASE_KEY).")
        if not authorization or not authorization.lower().startswith("bearer "):
            raise HTTPException(
                status_code=401,
                detail="Autenticação requerida — envie o Bearer token do Supabase Auth.",
            )
        token = authorization.split(None, 1)[1].strip()
        try:
            user = verify_jwt(token)
        except httpx.HTTPError as exc:
            raise HTTPException(status_code=502,
                                detail=f"Falha ao validar sessão: {exc}")
        if user is None:
            raise HTTPException(status_code=401,
                                detail="Sessão inválida ou expirada — faça login novamente.")
        client = base.with_token(token)
        # AUD-CONF-05: 'operadores' não é mais legível por anon — a consulta
        # de papel usa service_role quando configurada; sem a chave, o JWT do
        # próprio operador (authenticated) basta: ele lê a própria linha.
        lookup = db.get_service_role_client() or client
        try:
            ops = lookup.select("operadores", {
                "user_id": f"eq.{user['id']}", "ativo": "eq.true"})
        except httpx.HTTPError as exc:
            raise HTTPException(status_code=502,
                                detail=f"Falha ao consultar papel: {exc}")
        if not ops:
            raise HTTPException(
                status_code=403,
                detail="Usuário autenticado sem papel na equipe de apoio "
                       "(cadastre em 'operadores').",
            )
        op = ops[0]
        if ROLE_LEVEL.get(op.get("papel", ""), 0) < ROLE_LEVEL[min_role]:
            raise HTTPException(
                status_code=403,
                detail=f"Papel '{op.get('papel')}' insuficiente — "
                       f"a ação requer '{min_role}' ou superior.",
            )
        return AuthCtx(user=user, operador=op, token=token, client=client)
    return dep


def conferir_posse(project_id: str, ctx: AuthCtx) -> AuthCtx:
    """Devolve ``ctx`` se a pessoa acessa o projeto; ver ``require_project``."""
    if ROLE_LEVEL.get(ctx.papel, 0) >= ROLE_LEVEL["supervisor"]:
        return ctx
    try:
        permitido = ctx.client.rpc("acesso_projeto", {"p_project_id": project_id}) is True
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code >= 500:
            raise HTTPException(status_code=502, detail="Falha ao conferir acesso ao projeto.")
        permitido = False  # id malformado ou função ausente
    except httpx.HTTPError:
        raise HTTPException(status_code=502, detail="Falha ao conferir acesso ao projeto.")
    if not permitido:
        raise HTTPException(status_code=404, detail="Projeto não encontrado.")
    return ctx


@functools.lru_cache(maxsize=None)
def require_project(min_role: str):
    """``require_role`` + posse do projeto da rota (``{project_id}``).

    As rotas de dossiê leem com ``service_role``, que ignora RLS; por isso a
    posse é conferida aqui, pela mesma função SQL das policies
    (``acesso_projeto``, migration 021). Gestão (supervisor+) acessa tudo.
    Projeto alheio responde 404, igual a projeto inexistente. Qualquer recusa
    ou erro da consulta nega o acesso.
    """
    def dep(project_id: str, ctx: AuthCtx = Depends(require_role(min_role))) -> AuthCtx:
        return conferir_posse(project_id, ctx)
    return dep
