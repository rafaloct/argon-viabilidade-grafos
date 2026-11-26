"""Cliente REST (PostgREST) do Supabase, schema `viabilidade_graph`."""

from __future__ import annotations
import os
from typing import Optional

import httpx

DEFAULT_SUPABASE_URL = "https://lgtphbbpgqnzduhtyate.supabase.co"
DEFAULT_SCHEMA = "viabilidade_graph"
TIMEOUT_SECONDS = 10.0


class SupabaseRest:
    """Cliente minimo para a API PostgREST do Supabase."""

    def __init__(self, url: str, key: str, schema: str = DEFAULT_SCHEMA,
                 client: Optional[httpx.Client] = None) -> None:
        self.url = url.rstrip("/")
        self.schema = schema
        self.client = client or httpx.Client(timeout=TIMEOUT_SECONDS)
        self._owns_client = client is None
        self._headers = {
            "apikey": key,
            "Authorization": f"Bearer {key}",
            "Accept-Profile": schema,
            "Content-Profile": schema,
        }

    def with_token(self, jwt: str) -> "SupabaseRest":
        """Cópia do client que usa o JWT do usuário autenticado
        (Supabase Auth) — RLS passa a enxergar ``auth.uid()``/``auth.role()``
        em vez da chave anon. O ``apikey`` continua o mesmo."""
        clone = SupabaseRest.__new__(SupabaseRest)
        clone.url = self.url
        clone.schema = self.schema
        clone.client = self.client
        clone._owns_client = False
        clone._headers = {**self._headers, "Authorization": f"Bearer {jwt}"}
        return clone

    def select(self, table: str, params: Optional[dict] = None) -> list[dict]:
        resp = self.client.get(
            f"{self.url}/rest/v1/{table}",
            headers=self._headers,
            params=params or {},
        )
        resp.raise_for_status()
        return resp.json()

    def insert(self, table: str, rows: list[dict] | dict) -> list[dict]:
        if isinstance(rows, dict):
            rows = [rows]
        resp = self.client.post(
            f"{self.url}/rest/v1/{table}",
            headers={**self._headers, "Prefer": "return=representation"},
            json=rows,
        )
        resp.raise_for_status()
        return resp.json()

    def update(self, table: str, params: Optional[dict] = None,
               patch: Optional[dict] = None) -> list[dict]:
        resp = self.client.patch(
            f"{self.url}/rest/v1/{table}",
            headers={**self._headers, "Prefer": "return=representation"},
            params=params or {},
            json=patch or {},
        )
        resp.raise_for_status()
        return resp.json()

    def delete(self, table: str, params: Optional[dict] = None) -> list[dict]:
        resp = self.client.delete(
            f"{self.url}/rest/v1/{table}",
            headers={**self._headers, "Prefer": "return=representation"},
            params=params or {},
        )
        resp.raise_for_status()
        return resp.json()

    def rpc(self, fn: str, payload: Optional[dict] = None) -> object:
        """Chama uma função Postgres exposta em ``/rest/v1/rpc/<fn>`` no
        schema configurado (ex.: ``viabilidade_graph.finops_spend_add``).
        Funções escalares devolvem o valor JSON cru; ``void`` devolve ``None``."""
        resp = self.client.post(
            f"{self.url}/rest/v1/rpc/{fn}",
            headers=self._headers,
            json=payload or {},
        )
        resp.raise_for_status()
        if not resp.content:
            return None
        return resp.json()

    def close(self) -> None:
        if self._owns_client:
            self.client.close()


def get_client() -> Optional[SupabaseRest]:
    key = (
        os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "").strip()
        or os.environ.get("SUPABASE_KEY", "").strip()
    )
    if not key:
        return None
    url = os.environ.get("SUPABASE_URL", DEFAULT_SUPABASE_URL).strip() or DEFAULT_SUPABASE_URL
    return SupabaseRest(url=url, key=key)


def get_service_role_client(schema: str = DEFAULT_SCHEMA) -> Optional[SupabaseRest]:
    """Retorna cliente PostgREST autenticado estritamente com ``SUPABASE_SERVICE_ROLE_KEY``.

    Não faz fallback para ``SUPABASE_KEY`` (anon), garantindo que tabelas com RLS
    restrita a ``service_role`` (ex.: ``fco_core.parity_audit_logs``) só gravem
    quando a credencial privilegiada estiver configurada no ambiente.
    """
    key = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "").strip()
    if not key:
        return None
    url = os.environ.get("SUPABASE_URL", DEFAULT_SUPABASE_URL).strip() or DEFAULT_SUPABASE_URL
    return SupabaseRest(url=url, key=key, schema=schema)
