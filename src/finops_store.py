"""Estado FinOps compartilhado do budget gate LLM (FILA-FINOPS-01).

O contador de gasto estimado do projeto AWS (US$ 200) não pode viver em
memória nem em arquivo local descartável: réplicas Dokploy (staging/prod) e
workers uvicorn precisam enxergar o MESMO total, por ``tenant_id``,
``feature`` e ``provider``, com contagem exata sob concorrência.

Backends (mesmo contrato):

- ``FileSpendBackend``: JSON + ``fcntl.flock`` — compartilhado entre
  processos do mesmo host (dev local, worker único, fallback offline).
- ``PostgrestSpendBackend``: RPCs ``viabilidade_graph.finops_*``
  (``SECURITY DEFINER``, migration 017) via ``SupabaseRest`` — compartilhado
  entre réplicas/containers.
- ``PgDsnSpendBackend``: DSN Postgres direto via psycopg
  (``FINOPS_PG_DSN``) — mesmo contrato SQL fora do Supabase.

Fail-closed (AUD-MET-19): qualquer erro de leitura/escrita ou valor
``NaN``/não-finito devolvido pelo backend vira ``SpendBackendError`` — o
caller (``aws_bedrock._budget_ok``) trata como orçamento inseguro e bloqueia.
"""

from __future__ import annotations

import datetime as dt
import fcntl
import json
import logging
import math
import os
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, Optional

log = logging.getLogger(__name__)

DEFAULT_TENANT_ID = "default"


class SpendBackendError(RuntimeError):
    """Falha do estado FinOps compartilhado — o gate trata como bloqueio."""


def spend_state_path() -> Path:
    """Arquivo JSON do backend local (``AWS_SPEND_STATE_PATH`` ou
    ``~/.desenvolveto/aws_spend_state.json``)."""
    override = (os.environ.get("AWS_SPEND_STATE_PATH") or "").strip()
    if override:
        return Path(override)
    return Path.home() / ".desenvolveto" / "aws_spend_state.json"


def _now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat()


def _iso_to_epoch(value: Any) -> Optional[float]:
    if value in (None, ""):
        return None
    if isinstance(value, (int, float)):
        return float(value) if math.isfinite(float(value)) else None
    try:
        return dt.datetime.fromisoformat(str(value).replace("Z", "+00:00")).timestamp()
    except (ValueError, TypeError):
        return None


def _coerce_spend(value: Any) -> float:
    """Converte total devolvido por um backend; não-finito/negativo =>
    ``SpendBackendError`` (fail-closed, AUD-MET-19)."""
    try:
        total = float(value)
    except (TypeError, ValueError) as exc:
        raise SpendBackendError(f"total de gasto não numérico: {value!r}") from exc
    if not math.isfinite(total) or total < 0.0:
        raise SpendBackendError(f"total de gasto inválido: {value!r}")
    return total


def _breaker_status(provider: str, failures: int, open_until_epoch: Optional[float]) -> Dict[str, Any]:
    return {
        "provider": provider,
        "consecutive_failures": int(failures or 0),
        "open_until_epoch": open_until_epoch,
        "open": bool(open_until_epoch and open_until_epoch > time.time()),
    }


def _parse_breaker_jsonb(provider: str, payload: Any) -> Dict[str, Any]:
    if not isinstance(payload, dict):
        raise SpendBackendError(f"breaker_state inválido: {payload!r}")
    return _breaker_status(
        str(payload.get("provider") or provider),
        int(payload.get("consecutive_failures") or 0),
        _iso_to_epoch(payload.get("open_until") or payload.get("open_until_epoch")),
    )


# ---------------------------------------------------------------------------
# Backend 1 — arquivo local com flock (compartilhado entre processos do host)
# ---------------------------------------------------------------------------


class FileSpendBackend:
    """JSON atômico sob ``fcntl.flock`` — contagem exata entre processos do
    mesmo host (workers uvicorn, subprocessos). Leitura de arquivo corrompido
    ou ``NaN`` => ``SpendBackendError`` (fail-closed)."""

    name = "file"

    def __init__(self, path: Any = None) -> None:
        self._path = Path(path) if path is not None else spend_state_path()
        self._lock_path = self._path.with_name(self._path.name + ".lock")
        self._invocations_path = self._path.with_name(self._path.name + ".invocations.jsonl")

    @property
    def path(self) -> Path:
        return self._path

    @contextmanager
    def _locked(self):
        self._lock_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self._lock_path, "a+b") as lock_f:
            fcntl.flock(lock_f.fileno(), fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(lock_f.fileno(), fcntl.LOCK_UN)

    def _read_payload(self) -> Dict[str, Any]:
        if not self._path.exists():
            return {"estimated_spend_usd": 0.0, "accounts": {}, "breakers": {}}
        try:
            raw = json.loads(self._path.read_text(encoding="utf-8"))
        except Exception as exc:
            raise SpendBackendError(f"estado FinOps ilegível em {self._path}: {exc}") from exc
        if not isinstance(raw, dict):
            raise SpendBackendError(f"estado FinOps não-objeto em {self._path}")
        _coerce_spend(raw.get("estimated_spend_usd") or 0.0)
        return raw

    def _write_payload(self, payload: Dict[str, Any]) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self._path.with_name(self._path.name + ".tmp")
        tmp.write_text(json.dumps(payload), encoding="utf-8")
        os.replace(tmp, self._path)

    def read_total_usd(self) -> float:
        return float(self._read_payload().get("estimated_spend_usd") or 0.0)

    def add_spend_usd(self, delta_usd: float, tenant_id: str, feature: str, provider: str) -> float:
        delta = _coerce_spend(delta_usd)
        with self._locked():
            payload = self._read_payload()
            total = float(payload.get("estimated_spend_usd") or 0.0) + delta
            key = f"{tenant_id}|{feature}|{provider}"
            acc = payload.setdefault("accounts", {}).setdefault(
                key, {"spend_usd": 0.0, "invocations": 0}
            )
            acc["spend_usd"] = round(float(acc.get("spend_usd") or 0.0) + delta, 6)
            acc["invocations"] = int(acc.get("invocations") or 0) + 1
            payload["estimated_spend_usd"] = round(total, 6)
            payload["updated_at"] = _now_iso()
            self._write_payload(payload)
            return total

    def breaker_state(self, provider: str) -> Dict[str, Any]:
        payload = self._read_payload()
        b = (payload.get("breakers") or {}).get(provider) or {}
        return _breaker_status(provider, b.get("consecutive_failures"), _iso_to_epoch(b.get("open_until")))

    def breaker_record(self, provider: str, ok: bool, threshold: int, cooldown_s: float) -> Dict[str, Any]:
        with self._locked():
            payload = self._read_payload()
            b = payload.setdefault("breakers", {}).setdefault(
                provider, {"consecutive_failures": 0, "open_until": None}
            )
            if ok:
                b["consecutive_failures"] = 0
                b["open_until"] = None
            else:
                b["consecutive_failures"] = int(b.get("consecutive_failures") or 0) + 1
                open_until_epoch = _iso_to_epoch(b.get("open_until"))
                if b["consecutive_failures"] >= max(1, int(threshold)) and (
                    not open_until_epoch or open_until_epoch < time.time()
                ):
                    b["open_until"] = _now_iso_plus(cooldown_s)
            payload["updated_at"] = _now_iso()
            self._write_payload(payload)
            return _breaker_status(provider, b["consecutive_failures"], _iso_to_epoch(b.get("open_until")))

    def log_invocation(self, record: Dict[str, Any]) -> None:
        self._invocations_path.parent.mkdir(parents=True, exist_ok=True)
        with self._locked():
            with open(self._invocations_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")


def _now_iso_plus(seconds: float) -> str:
    return (dt.datetime.now(dt.timezone.utc) + dt.timedelta(seconds=float(seconds))).isoformat()


# ---------------------------------------------------------------------------
# Backend 2 — Supabase PostgREST (RPCs SECURITY DEFINER da migration 017)
# ---------------------------------------------------------------------------


class PostgrestSpendBackend:
    """RPCs ``viabilidade_graph.finops_*`` via PostgREST — compartilhado
    entre réplicas Dokploy. Funções são ``SECURITY DEFINER``: o caller
    (anon/authenticated/service_role) só precisa de ``EXECUTE``."""

    name = "postgrest"

    def __init__(self, client: Any) -> None:
        if client is None:
            raise SpendBackendError("cliente Supabase ausente para backend postgrest")
        self._client = client

    def _rpc(self, fn: str, payload: Dict[str, Any]) -> Any:
        try:
            return self._client.rpc(fn, payload)
        except SpendBackendError:
            raise
        except Exception as exc:
            raise SpendBackendError(f"rpc {fn} falhou: {type(exc).__name__}: {exc}") from exc

    def read_total_usd(self) -> float:
        return _coerce_spend(self._rpc("finops_spend_total", {}))

    def add_spend_usd(self, delta_usd: float, tenant_id: str, feature: str, provider: str) -> float:
        delta = _coerce_spend(delta_usd)
        return _coerce_spend(self._rpc("finops_spend_add", {
            "p_tenant_id": tenant_id,
            "p_feature": feature,
            "p_provider": provider,
            "p_delta": delta,
        }))

    def breaker_state(self, provider: str) -> Dict[str, Any]:
        return _parse_breaker_jsonb(
            provider, self._rpc("finops_breaker_state", {"p_provider": provider})
        )

    def breaker_record(self, provider: str, ok: bool, threshold: int, cooldown_s: float) -> Dict[str, Any]:
        return _parse_breaker_jsonb(
            provider,
            self._rpc("finops_breaker_event", {
                "p_provider": provider,
                "p_ok": bool(ok),
                "p_threshold": int(threshold),
                "p_cooldown_s": float(cooldown_s),
            }),
        )

    def log_invocation(self, record: Dict[str, Any]) -> None:
        self._rpc("finops_log_invocation", {"p_row": dict(record)})


# ---------------------------------------------------------------------------
# Backend 3 — DSN Postgres direto (psycopg; mesmo contrato SQL da migration)
# ---------------------------------------------------------------------------


class PgDsnSpendBackend:
    """Postgres direto via ``FINOPS_PG_DSN`` (deploys fora do Supabase)."""

    name = "pgdsn"

    def __init__(self, dsn: str) -> None:
        if not (dsn or "").strip():
            raise SpendBackendError("FINOPS_PG_DSN vazio para backend pgdsn")
        self._dsn = dsn.strip()
        self._conn = None
        self._lock = threading.Lock()

    def _query_scalar(self, sql: str, params: tuple = ()) -> Any:
        with self._lock:
            try:
                import psycopg
            except ImportError as exc:
                raise SpendBackendError("psycopg ausente para backend pgdsn") from exc
            try:
                if self._conn is None or self._conn.closed:
                    self._conn = psycopg.connect(self._dsn, autocommit=True)
                row = self._conn.execute(sql, params).fetchone()
                return row[0] if row else None
            except Exception as exc:
                try:
                    if self._conn is not None:
                        self._conn.close()
                finally:
                    self._conn = None
                raise SpendBackendError(f"pgdsn query falhou: {type(exc).__name__}: {exc}") from exc

    def read_total_usd(self) -> float:
        return _coerce_spend(
            self._query_scalar("SELECT viabilidade_graph.finops_spend_total()")
        )

    def add_spend_usd(self, delta_usd: float, tenant_id: str, feature: str, provider: str) -> float:
        delta = _coerce_spend(delta_usd)
        return _coerce_spend(self._query_scalar(
            "SELECT viabilidade_graph.finops_spend_add(%s, %s, %s, %s::numeric)",
            (tenant_id, feature, provider, delta),
        ))

    def breaker_state(self, provider: str) -> Dict[str, Any]:
        return _parse_breaker_jsonb(
            provider,
            self._query_scalar(
                "SELECT viabilidade_graph.finops_breaker_state(%s)", (provider,)
            ),
        )

    def breaker_record(self, provider: str, ok: bool, threshold: int, cooldown_s: float) -> Dict[str, Any]:
        return _parse_breaker_jsonb(
            provider,
            self._query_scalar(
                "SELECT viabilidade_graph.finops_breaker_event(%s, %s, %s::integer, %s::numeric)",
                (provider, bool(ok), int(threshold), float(cooldown_s)),
            ),
        )

    def log_invocation(self, record: Dict[str, Any]) -> None:
        self._query_scalar(
            "SELECT viabilidade_graph.finops_log_invocation(%s::jsonb)",
            (json.dumps(record, default=str),),
        )


# ---------------------------------------------------------------------------
# Backend 4 — falha permanente (modo explícito sem prerequisito): fail-closed
# ---------------------------------------------------------------------------


class BrokenSpendBackend:
    """Backend que falha em toda operação — usado quando o modo exigido por
    ``FINOPS_SPEND_BACKEND`` não tem pré-requisito (ex.: ``postgrest`` sem
    Supabase configurada). Toda leitura => ``SpendBackendError`` => gate fecha."""

    def __init__(self, reason: str) -> None:
        self.name = "broken"
        self._reason = reason

    def _fail(self) -> None:
        raise SpendBackendError(self._reason)

    def read_total_usd(self) -> float:
        self._fail()

    def add_spend_usd(self, delta_usd: float, tenant_id: str, feature: str, provider: str) -> float:
        self._fail()

    def breaker_state(self, provider: str) -> Dict[str, Any]:
        self._fail()

    def breaker_record(self, provider: str, ok: bool, threshold: int, cooldown_s: float) -> Dict[str, Any]:
        self._fail()

    def log_invocation(self, record: Dict[str, Any]) -> None:
        self._fail()


# ---------------------------------------------------------------------------
# Resolução do backend (env-driven, cacheada)
# ---------------------------------------------------------------------------

_RESOLVED: Optional[Any] = None
_RESOLVE_LOCK = threading.Lock()


def reset_spend_backend() -> None:
    """Limpa o backend resolvido (testes e rotação de env)."""
    global _RESOLVED
    with _RESOLVE_LOCK:
        _RESOLVED = None


def resolve_spend_backend() -> Any:
    """Resolve o backend FinOps pelo ambiente.

    ``FINOPS_SPEND_BACKEND`` = ``file`` | ``postgrest`` | ``pgdsn`` | ``auto``
    (default). Modo forçado sem pré-requisito => ``BrokenSpendBackend``
    (fail-closed). ``auto``: ``FINOPS_PG_DSN`` -> pgdsn; Supabase configurada
    -> postgrest; senão arquivo local flock."""
    global _RESOLVED
    with _RESOLVE_LOCK:
        if _RESOLVED is not None:
            return _RESOLVED
        _RESOLVED = _build_backend()
        log.info("finops_store: backend de gasto compartilhado = %s", getattr(_RESOLVED, "name", type(_RESOLVED).__name__))
        return _RESOLVED


def _build_backend() -> Any:
    mode = (os.environ.get("FINOPS_SPEND_BACKEND") or "auto").strip().lower()
    dsn = (os.environ.get("FINOPS_PG_DSN") or "").strip()

    if mode == "file":
        return FileSpendBackend()
    if mode == "pgdsn":
        if not dsn:
            return BrokenSpendBackend("FINOPS_SPEND_BACKEND=pgdsn sem FINOPS_PG_DSN")
        try:
            return PgDsnSpendBackend(dsn)
        except SpendBackendError as exc:
            return BrokenSpendBackend(str(exc))
    if mode == "postgrest":
        client = _supabase_client()
        if client is None:
            return BrokenSpendBackend("FINOPS_SPEND_BACKEND=postgrest sem SUPABASE_* configurada")
        return PostgrestSpendBackend(client)
    if mode != "auto":
        log.warning("finops_store: FINOPS_SPEND_BACKEND=%r desconhecido — usando auto", mode)

    if dsn:
        try:
            return PgDsnSpendBackend(dsn)
        except SpendBackendError as exc:
            return BrokenSpendBackend(str(exc))
    client = _supabase_client()
    if client is not None:
        return PostgrestSpendBackend(client)
    return FileSpendBackend()


def _supabase_client() -> Any:
    try:
        from src import db

        return db.get_client()
    except Exception as exc:  # pragma: no cover - defensivo
        log.debug("finops_store: get_client() falhou (%s)", exc)
        return None
