"""FILA-FINOPS-01 — Estado FinOps compartilhado do budget gate LLM.

Substitui a persistência em disco local (``_spend_state_path``) por estado
compartilhado transacional por ``tenant_id``/``feature``/``provider``:

- ``FileSpendBackend``: JSON + ``fcntl.flock`` (compartilhado entre workers do
  mesmo host — aceite "2 processos concorrentes" sem depender de rede).
- ``PostgrestSpendBackend``: RPCs ``finops_*`` (SECURITY DEFINER) no Supabase —
  compartilhado entre réplicas Dokploy (staging/prod).
- ``PgDsnSpendBackend``: DSN Postgres direto via psycopg (deploys fora do
  Supabase; mesmo contrato SQL da migration 017).

Fail-closed (AUD-MET-19): erro de leitura ou valor ``NaN``/não-finito no
estado compartilhado => ``_budget_ok()`` ``False`` => Bedrock/Textract/S3
bloqueados antes de qualquer chamada paga.
"""

from __future__ import annotations

import json
import math
import os
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx
import pytest

from src import aws_bedrock, db, finops_store
from src.finops_store import (
    FileSpendBackend,
    PostgrestSpendBackend,
    SpendBackendError,
)


REPO_ROOT = Path(__file__).resolve().parents[1]
MIGRATION_017 = REPO_ROOT / "supabase" / "migrations" / "017_finops_llm_spend.sql"


@pytest.fixture(autouse=True)
def _isolate_finops(monkeypatch, tmp_path):
    """Isola estado FinOps: backend em arquivo temporário, caches e breakers."""
    for var in (
        "FINOPS_SPEND_BACKEND",
        "FINOPS_PG_DSN",
        "FINOPS_SPEND_READ_TTL_S",
        "FINOPS_BREAKER_FAIL_THRESHOLD",
        "FINOPS_BREAKER_COOLDOWN_S",
        "SUPABASE_URL",
        "SUPABASE_KEY",
        "SUPABASE_SERVICE_ROLE_KEY",
        "APP_TENANT_ID",
    ):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("AWS_SPEND_STATE_PATH", str(tmp_path / "spend" / "aws_spend_state.json"))
    monkeypatch.setenv("FINOPS_SPEND_READ_TTL_S", "0")

    gov_snapshot = dict(aws_bedrock.BEDROCK_GOVERNANCE_STATE)
    aws_bedrock.BEDROCK_GOVERNANCE_STATE.update(
        {
            "estimated_spend_usd": 0.0,
            "budget_limit_usd": 200.0,
            "last_error": None,
            "fallback_blocked": None,
            "spend_backend_error": None,
        }
    )
    aws_bedrock._reset_finops_runtime()
    try:
        yield
    finally:
        aws_bedrock.BEDROCK_GOVERNANCE_STATE.clear()
        aws_bedrock.BEDROCK_GOVERNANCE_STATE.update(gov_snapshot)
        aws_bedrock._reset_finops_runtime()


def _enable_sigv4(monkeypatch, region: str = "sa-east-1"):
    monkeypatch.setenv("AWS_BEDROCK_ENABLED", "true")
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "AKIAIOSFODNN7EXAMPLE")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY")
    monkeypatch.setenv("AWS_BEDROCK_REGION", region)


class _FailingBackend:
    """Backend cujo estado compartilhado falha em toda leitura/escrita."""

    name = "failing"

    def read_total_usd(self) -> float:
        raise SpendBackendError("banco indisponível (simulado)")

    def add_spend_usd(self, delta_usd, tenant_id, feature, provider) -> float:
        raise SpendBackendError("banco indisponível (simulado)")

    def breaker_state(self, provider):
        raise SpendBackendError("banco indisponível (simulado)")

    def breaker_record(self, provider, ok, threshold, cooldown_s):
        raise SpendBackendError("banco indisponível (simulado)")

    def log_invocation(self, record) -> None:
        raise SpendBackendError("banco indisponível (simulado)")


class _NaNBackend(_FailingBackend):
    name = "nan"

    def read_total_usd(self) -> float:
        return float("nan")


class _MemoryBackend:
    """Backend fake compartilhado em memória (mesmo contrato dos reais)."""

    name = "memory"
    shared: Dict[str, Any] = None

    def __init__(self):
        self.store: Dict[str, Any] = {"total": 0.0, "accounts": {}, "breakers": {}, "logs": []}

    def read_total_usd(self) -> float:
        return float(self.store["total"])

    def add_spend_usd(self, delta_usd, tenant_id, feature, provider) -> float:
        key = f"{tenant_id}|{feature}|{provider}"
        acc = self.store["accounts"].setdefault(key, {"spend_usd": 0.0, "invocations": 0})
        acc["spend_usd"] += delta_usd
        acc["invocations"] += 1
        self.store["total"] += delta_usd
        return self.store["total"]

    def breaker_state(self, provider):
        return self.store["breakers"].get(provider, {"consecutive_failures": 0, "open_until_epoch": None, "open": False})

    def breaker_record(self, provider, ok, threshold, cooldown_s):
        b = self.store["breakers"].setdefault(provider, {"consecutive_failures": 0, "open_until_epoch": None, "open": False})
        if ok:
            b["consecutive_failures"] = 0
            b["open_until_epoch"] = None
        else:
            b["consecutive_failures"] += 1
            if b["consecutive_failures"] >= max(1, threshold):
                b["open_until_epoch"] = time.time() + cooldown_s
        b["open"] = bool(b["open_until_epoch"] and b["open_until_epoch"] > time.time())
        return dict(b)

    def log_invocation(self, record) -> None:
        self.store["logs"].append(dict(record))


# ---------------------------------------------------------------------------
# 1. FileSpendBackend — estado compartilhado via arquivo + flock
# ---------------------------------------------------------------------------


def test_file_backend_add_read_and_cross_instance_sharing(tmp_path):
    """Duas instâncias do backend no mesmo arquivo compartilham o total —
    o gasto gravado por um processo é lido pelo outro (multi-worker uvicorn)."""
    path = tmp_path / "aws_spend_state.json"
    b1 = FileSpendBackend(path)
    b2 = FileSpendBackend(path)
    assert b1.read_total_usd() == 0.0

    total = b1.add_spend_usd(0.125, "tenantA", "bot_reply", "bedrock")
    assert total == pytest.approx(0.125)
    assert b2.read_total_usd() == pytest.approx(0.125)

    b2.add_spend_usd(0.875, "tenantA", "bot_reply", "bedrock")
    assert b1.read_total_usd() == pytest.approx(1.0)


def test_file_backend_fail_closed_on_corrupt_and_nan(tmp_path):
    """Arquivo corrompido ou contendo NaN => SpendBackendError (nunca 0.0
    silencioso que reabriria a trava — AUD-MET-19)."""
    path = tmp_path / "aws_spend_state.json"
    backend = FileSpendBackend(path)

    path.write_text("{nao-e-json", encoding="utf-8")
    with pytest.raises(SpendBackendError):
        backend.read_total_usd()

    path.write_text(json.dumps({"estimated_spend_usd": float("nan")}), encoding="utf-8")
    with pytest.raises(SpendBackendError):
        backend.read_total_usd()

    path.write_text(json.dumps({"estimated_spend_usd": "abc"}), encoding="utf-8")
    with pytest.raises(SpendBackendError):
        backend.read_total_usd()

    path.write_text(json.dumps({"estimated_spend_usd": -5.0}), encoding="utf-8")
    with pytest.raises(SpendBackendError):
        backend.read_total_usd()


def test_file_backend_accounts_and_breakers_persisted(tmp_path):
    path = tmp_path / "aws_spend_state.json"
    b1, b2 = FileSpendBackend(path), FileSpendBackend(path)
    b1.add_spend_usd(0.01, "t1", "extract", "bedrock")
    b1.add_spend_usd(0.02, "t1", "extract", "openrouter")
    b2.add_spend_usd(0.03, "t2", "bot_reply", "bedrock")
    assert b1.read_total_usd() == pytest.approx(0.06)

    st = b1.breaker_record("bedrock", ok=False, threshold=3, cooldown_s=30)
    assert st["consecutive_failures"] == 1
    for _ in range(2):
        st = b2.breaker_record("bedrock", ok=False, threshold=3, cooldown_s=30)
    assert st["open"] is True
    # Estado do breaker é compartilhado: a outra instância enxerga o circuito aberto
    assert b2.breaker_state("bedrock")["open"] is True
    assert b1.breaker_state("bedrock")["open"] is True

    ok = b2.breaker_record("bedrock", ok=True, threshold=3, cooldown_s=30)
    assert ok["open"] is False and ok["consecutive_failures"] == 0
    assert b1.breaker_state("bedrock")["open"] is False


def test_resolve_backend_modes(monkeypatch, tmp_path):
    finops_store.reset_spend_backend()
    assert isinstance(finops_store.resolve_spend_backend(), FileSpendBackend)

    monkeypatch.setenv("FINOPS_SPEND_BACKEND", "file")
    finops_store.reset_spend_backend()
    assert isinstance(finops_store.resolve_spend_backend(), FileSpendBackend)

    # postgrest forçado sem Supabase configurada => backend quebrado (fail-closed)
    monkeypatch.setenv("FINOPS_SPEND_BACKEND", "postgrest")
    finops_store.reset_spend_backend()
    broken = finops_store.resolve_spend_backend()
    with pytest.raises(SpendBackendError):
        broken.read_total_usd()


def test_spend_state_path_env_override(monkeypatch, tmp_path):
    custom = tmp_path / "vol" / "state.json"
    monkeypatch.setenv("AWS_SPEND_STATE_PATH", str(custom))
    assert finops_store.spend_state_path() == custom


# ---------------------------------------------------------------------------
# 2. Gate fail-closed no aws_bedrock (AUD-MET-19 evoluído p/ estado compartilhado)
# ---------------------------------------------------------------------------


def test_budget_gate_fail_closed_on_backend_read_error(monkeypatch):
    _enable_sigv4(monkeypatch)
    monkeypatch.setattr(aws_bedrock, "_SPEND_BACKEND", _FailingBackend())
    assert aws_bedrock._budget_ok() is False
    assert aws_bedrock.BEDROCK_GOVERNANCE_STATE["spend_backend_error"]

    called: List[int] = []
    monkeypatch.setattr(aws_bedrock._HTTP_CLIENT, "post", lambda *a, **k: called.append(1))
    text, engine = aws_bedrock.invoke_bedrock_messages(
        [{"role": "user", "content": "oi"}], task_tier="extraction"
    )
    assert (text, engine) == (None, "")
    assert not called, "HTTP do Bedrock executado com o estado FinOps ilegível"
    assert aws_bedrock.BEDROCK_GOVERNANCE_STATE["fallback_blocked"] == "budget"
    assert aws_bedrock.bedrock_live_block() == "budget"


def test_budget_gate_fail_closed_on_nan_spend(monkeypatch):
    _enable_sigv4(monkeypatch)
    monkeypatch.setattr(aws_bedrock, "_SPEND_BACKEND", _NaNBackend())
    assert aws_bedrock._budget_ok() is False
    text, engine = aws_bedrock.invoke_bedrock_messages(
        [{"role": "user", "content": "oi"}], task_tier="extraction"
    )
    assert (text, engine) == (None, "")


def test_budget_gate_fail_closed_on_textract_and_s3(monkeypatch):
    _enable_sigv4(monkeypatch)
    monkeypatch.setenv("AWS_TEXTRACT_ENABLED", "true")
    monkeypatch.setenv("AWS_S3_DOSSIE_BUCKET", "bucket-test")
    monkeypatch.setattr(aws_bedrock, "_SPEND_BACKEND", _FailingBackend())
    assert aws_bedrock.textract_detect_text(b"%PDF fake") is None
    assert aws_bedrock.s3_put_dossie_object("d/p.zip", b"PK") is None


def test_record_spend_marks_backend_error_and_keeps_memory_floor(monkeypatch):
    """Falha de escrita registra erro (fail-closed na próxima leitura) e o
    delta fica contabilizado na memória — nunca subconta o gasto."""
    monkeypatch.setattr(aws_bedrock, "_SPEND_BACKEND", _FailingBackend())
    aws_bedrock._record_spend(1.5, tenant_id="t", feature="f", provider="bedrock")
    assert aws_bedrock.BEDROCK_GOVERNANCE_STATE["estimated_spend_usd"] == pytest.approx(1.5)
    assert aws_bedrock.BEDROCK_GOVERNANCE_STATE["spend_backend_error"]


def test_record_spend_exact_shared_count_with_metadata(monkeypatch):
    backend = _MemoryBackend()
    monkeypatch.setattr(aws_bedrock, "_SPEND_BACKEND", backend)
    aws_bedrock._record_spend(0.25, tenant_id="tenant-x", feature="bot_reply", provider="bedrock")
    aws_bedrock._record_spend(0.75, tenant_id="tenant-x", feature="bot_reply", provider="bedrock")
    assert backend.read_total_usd() == pytest.approx(1.0)
    assert backend.store["accounts"]["tenant-x|bot_reply|bedrock"]["invocations"] == 2
    assert aws_bedrock.BEDROCK_GOVERNANCE_STATE["estimated_spend_usd"] == pytest.approx(1.0)


# ---------------------------------------------------------------------------
# 3. Circuit breaker por provedor
# ---------------------------------------------------------------------------


def test_circuit_breaker_opens_after_threshold_and_short_circuits_invoke(monkeypatch):
    _enable_sigv4(monkeypatch)
    monkeypatch.setenv("FINOPS_BREAKER_FAIL_THRESHOLD", "3")
    monkeypatch.setenv("FINOPS_BREAKER_COOLDOWN_S", "600")
    backend = _MemoryBackend()
    monkeypatch.setattr(aws_bedrock, "_SPEND_BACKEND", backend)

    def boom(url, headers=None, content=None, timeout=None):
        raise RuntimeError("bedrock 503")

    monkeypatch.setattr(aws_bedrock._HTTP_CLIENT, "post", boom)
    assert aws_bedrock.invoke_bedrock_messages([{"role": "user", "content": "x"}]) == (None, "")
    st = aws_bedrock.provider_circuit_status("bedrock")
    assert st["consecutive_failures"] == 3
    assert st["open"] is True

    # Circuito aberto: nem tenta HTTP (fail-fast p/ poupar timeouts da cadeia)
    called: List[int] = []
    monkeypatch.setattr(aws_bedrock._HTTP_CLIENT, "post", lambda *a, **k: called.append(1))
    assert aws_bedrock.invoke_bedrock_messages([{"role": "user", "content": "x"}]) == (None, "")
    assert not called
    assert aws_bedrock.BEDROCK_GOVERNANCE_STATE["fallback_blocked"] == "circuit_open"


def test_circuit_breaker_closes_on_success(monkeypatch):
    _enable_sigv4(monkeypatch)
    monkeypatch.setenv("FINOPS_BREAKER_FAIL_THRESHOLD", "3")
    backend = _MemoryBackend()
    monkeypatch.setattr(aws_bedrock, "_SPEND_BACKEND", backend)
    aws_bedrock.record_provider_outcome("bedrock", ok=False)
    aws_bedrock.record_provider_outcome("bedrock", ok=False)
    assert aws_bedrock.provider_circuit_status("bedrock")["consecutive_failures"] == 2
    aws_bedrock.record_provider_outcome("bedrock", ok=True)
    assert aws_bedrock.provider_circuit_status("bedrock")["consecutive_failures"] == 0
    assert aws_bedrock.provider_circuit_open("bedrock") is False


def test_circuit_breaker_is_per_provider(monkeypatch):
    monkeypatch.setenv("FINOPS_BREAKER_FAIL_THRESHOLD", "2")
    backend = _MemoryBackend()
    monkeypatch.setattr(aws_bedrock, "_SPEND_BACKEND", backend)
    aws_bedrock.record_provider_outcome("bedrock", ok=False)
    aws_bedrock.record_provider_outcome("bedrock", ok=False)
    assert aws_bedrock.provider_circuit_open("bedrock") is True
    assert aws_bedrock.provider_circuit_open("textract") is False


# ---------------------------------------------------------------------------
# 4. Metadados Bedrock por requisição no log de invocação
# ---------------------------------------------------------------------------


def _converse_response(url: str, text: str = "OK", req_id: str = "req-abc") -> httpx.Response:
    req = httpx.Request("POST", url)
    return httpx.Response(
        200,
        request=req,
        headers={"x-amzn-requestid": req_id},
        json={
            "output": {"message": {"role": "assistant", "content": [{"text": text}]}},
            "stopReason": "end_turn",
            "usage": {"inputTokens": 100, "outputTokens": 20,
                      "cacheReadInputTokens": 0, "cacheWriteInputTokens": 0},
            "metrics": {"latencyMs": 57},
        },
    )


def test_invocation_log_records_bedrock_metadata(monkeypatch):
    _enable_sigv4(monkeypatch)
    backend = _MemoryBackend()
    monkeypatch.setattr(aws_bedrock, "_SPEND_BACKEND", backend)
    monkeypatch.setattr(
        aws_bedrock._HTTP_CLIENT, "post",
        lambda url, headers=None, content=None, timeout=None: _converse_response(url),
    )
    text, engine = aws_bedrock.invoke_bedrock_messages(
        [{"role": "user", "content": "oi"}],
        task_tier="extraction",
        tenant_id="municipio-palmas",
        feature="bot_reply",
    )
    assert text == "OK"
    assert len(backend.store["logs"]) == 1
    rec = backend.store["logs"][0]
    assert rec["provider"] == "bedrock"
    assert rec["model_id"] == "deepseek.v3.2"
    assert rec["tenant_id"] == "municipio-palmas"
    assert rec["feature"] == "bot_reply"
    assert rec["task_tier"] == "extraction"
    assert rec["request_id"]
    assert rec["aws_request_id"] == "req-abc"
    assert rec["status"] == "ok"
    assert rec["input_tokens"] == 100 and rec["output_tokens"] == 20
    assert rec["cost_usd"] > 0
    assert rec["region"] == "sa-east-1"


def test_invocation_log_failure_does_not_break_invoke(monkeypatch):
    """Log de invocação é best-effort: indisponibilidade do ledger não pode
    derrubar a chamada LLM (o gate de orçamento já protege o gasto)."""
    _enable_sigv4(monkeypatch)
    monkeypatch.setattr(aws_bedrock, "_SPEND_BACKEND", _FailingBackend())

    # backend falha tudo => gate fail-closed bloqueia antes do HTTP; para
    # observar só a robustez do log usamos backend que falha SÓ no log.
    backend = _MemoryBackend()
    backend.log_invocation = lambda record: (_ for _ in ()).throw(RuntimeError("log down"))
    monkeypatch.setattr(aws_bedrock, "_SPEND_BACKEND", backend)
    monkeypatch.setattr(
        aws_bedrock._HTTP_CLIENT, "post",
        lambda url, headers=None, content=None, timeout=None: _converse_response(url),
    )
    text, engine = aws_bedrock.invoke_bedrock_messages(
        [{"role": "user", "content": "oi"}], task_tier="extraction"
    )
    assert text == "OK" and engine.startswith("bedrock:")


def test_governance_status_reports_backend_and_breakers(monkeypatch):
    backend = _MemoryBackend()
    monkeypatch.setattr(aws_bedrock, "_SPEND_BACKEND", backend)
    backend.add_spend_usd(3.25, "t", "f", "bedrock")
    finops = aws_bedrock.build_aws_governance_status()["finops_budget_200usd"]
    assert finops["spend_backend"] == "memory"
    assert finops["shared_spend_usd"] == pytest.approx(3.25)
    assert finops["spend_backend_error"] is None
    assert "circuit_breakers" in finops

    monkeypatch.setattr(aws_bedrock, "_SPEND_BACKEND", _FailingBackend())
    finops = aws_bedrock.build_aws_governance_status()["finops_budget_200usd"]
    assert finops["spend_backend_error"]
    assert finops["budget_gate_engaged"] is True


# ---------------------------------------------------------------------------
# 5. PostgrestSpendBackend — contrato RPC (sem rede real, MockTransport)
# ---------------------------------------------------------------------------


def _postgrest_client(handler):
    transport = httpx.MockTransport(handler)
    http_client = httpx.Client(transport=transport)
    return db.SupabaseRest(url="https://supabase.test", key="anon-key", client=http_client)


def test_postgrest_backend_rpc_contract_and_exact_total():
    """RPC finops_spend_add faz upsert atômico e devolve o total global;
    finops_spend_total lê a soma compartilhada."""
    state = {"accounts": {}, "breakers": {}, "logs": []}
    calls: List[Dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["Accept-Profile"] == "viabilidade_graph"
        body = json.loads(request.content.decode())
        calls.append({"path": request.url.path, "body": body})
        if request.url.path.endswith("/rpc/finops_spend_add"):
            key = f"{body['p_tenant_id']}|{body['p_feature']}|{body['p_provider']}"
            acc = state["accounts"].setdefault(key, 0.0)
            acc += body["p_delta"]
            state["accounts"][key] = acc
            total = sum(state["accounts"].values())
            return httpx.Response(200, json=total)
        if request.url.path.endswith("/rpc/finops_spend_total"):
            return httpx.Response(200, json=sum(state["accounts"].values()) or 0)
        return httpx.Response(404, json={"message": "not found"})

    backend = PostgrestSpendBackend(_postgrest_client(handler))
    assert backend.read_total_usd() == 0.0
    t1 = backend.add_spend_usd(0.4, "t1", "bot", "bedrock")
    assert t1 == pytest.approx(0.4)
    t2 = backend.add_spend_usd(0.6, "t1", "bot", "openrouter")
    assert t2 == pytest.approx(1.0)
    assert backend.read_total_usd() == pytest.approx(1.0)
    assert calls[1]["body"]["p_feature"] == "bot"


def test_postgrest_backend_error_maps_to_spend_backend_error():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, json={"message": "boom"})

    backend = PostgrestSpendBackend(_postgrest_client(handler))
    with pytest.raises(SpendBackendError):
        backend.read_total_usd()
    with pytest.raises(SpendBackendError):
        backend.add_spend_usd(1.0, "t", "f", "p")


def test_postgrest_backend_nan_and_non_finite_rejected():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=float("nan"))

    backend = PostgrestSpendBackend(_postgrest_client(handler))
    with pytest.raises(SpendBackendError):
        backend.read_total_usd()

    with pytest.raises(SpendBackendError):
        backend.add_spend_usd(float("nan"), "t", "f", "p")


def test_postgrest_breaker_and_invocation_log_rpc():
    state = {"breakers": {}, "logs": []}

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode()) if request.content else {}
        if request.url.path.endswith("/rpc/finops_breaker_event"):
            b = state["breakers"].setdefault(body["p_provider"], {"f": 0, "until": None})
            if body["p_ok"]:
                b["f"] = 0
                b["until"] = None
            else:
                b["f"] += 1
                if b["f"] >= body["p_threshold"]:
                    b["until"] = time.time() + body["p_cooldown_s"]
            return httpx.Response(200, json={
                "provider": body["p_provider"],
                "consecutive_failures": b["f"],
                "open_until_epoch": b["until"],
                "open": bool(b["until"] and b["until"] > time.time()),
            })
        if request.url.path.endswith("/rpc/finops_breaker_state"):
            b = state["breakers"].get(body["p_provider"], {"f": 0, "until": None})
            return httpx.Response(200, json={
                "provider": body["p_provider"],
                "consecutive_failures": b["f"],
                "open_until_epoch": b["until"],
                "open": bool(b["until"] and b["until"] > time.time()),
            })
        if request.url.path.endswith("/rpc/finops_log_invocation"):
            state["logs"].append(body["p_row"])
            return httpx.Response(200, json=len(state["logs"]))
        return httpx.Response(404, json={"message": "nf"})

    backend = PostgrestSpendBackend(_postgrest_client(handler))
    st = backend.breaker_record("bedrock", ok=False, threshold=2, cooldown_s=60)
    assert st["consecutive_failures"] == 1 and st["open"] is False
    st = backend.breaker_record("bedrock", ok=False, threshold=2, cooldown_s=60)
    assert st["open"] is True
    assert backend.breaker_state("bedrock")["open"] is True
    backend.log_invocation({"request_id": "r1", "provider": "bedrock", "cost_usd": 0.01})
    assert state["logs"][0]["request_id"] == "r1"


# ---------------------------------------------------------------------------
# 6. ACEITE — 2 processos concorrentes, contagem compartilhada exata
# ---------------------------------------------------------------------------


def _run_workers(args_list: List[List[str]], cwd: Path, env: Optional[dict] = None) -> None:
    procs = [
        subprocess.Popen(
            [sys.executable, "-c", code],
            cwd=str(cwd),
            env={**os.environ, **(env or {})},
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        for code in args_list
    ]
    for p in procs:
        out, err = p.communicate(timeout=120)
        assert p.returncode == 0, f"worker falhou: {err[-800:]}"


def test_two_concurrent_processes_file_backend_exact_shared_count(tmp_path):
    """ACEITE FILA-FINOPS-01: dois processos reais disputando o mesmo backend
    de arquivo produzem contagem compartilhada exata (sem lost update)."""
    path = tmp_path / "aws_spend_state.json"
    n_per_proc, delta = 200, 0.002
    worker = (
        "import sys; sys.path.insert(0, {root!r});"
        "from src.finops_store import FileSpendBackend;"
        "b = FileSpendBackend({path!r});"
        "[b.add_spend_usd({delta!r}, 't', 'f', 'bedrock') for _ in range({n})];"
    ).format(root=str(REPO_ROOT), path=str(path), delta=delta, n=n_per_proc)
    _run_workers([worker, worker], cwd=REPO_ROOT)
    total = FileSpendBackend(path).read_total_usd()
    assert total == pytest.approx(2 * n_per_proc * delta, abs=1e-6)


def test_two_threads_same_process_file_backend_exact(tmp_path):
    """Workers no mesmo processo também convergem (threads uvicorn)."""
    path = tmp_path / "aws_spend_state.json"
    backend = FileSpendBackend(path)
    errors: List[BaseException] = []

    def work():
        try:
            for _ in range(150):
                backend.add_spend_usd(0.001, "t", "f", "bedrock")
        except BaseException as exc:  # noqa: BLE001
            errors.append(exc)

    threads = [threading.Thread(target=work) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not errors
    assert backend.read_total_usd() == pytest.approx(0.3, abs=1e-6)


# ---------------------------------------------------------------------------
# 7. ACEITE — Postgres real (docker-gated): migration 017 + 2 processos via DSN
# ---------------------------------------------------------------------------

PG_IMAGE = "postgres:16-alpine"


def _docker_pg_available() -> bool:
    try:
        subprocess.run(["docker", "info"], capture_output=True, timeout=20, check=True)
        subprocess.run(["docker", "image", "inspect", PG_IMAGE], capture_output=True, timeout=20, check=True)
        return True
    except Exception:
        return False


@pytest.fixture(scope="module")
def pg_dsn_finops():
    """postgres:16-alpine efêmero com a migration 017 aplicada; skip honesto
    sem Docker/imagem/driver (suíte roda offline)."""
    if not _docker_pg_available():
        pytest.skip("docker/imagem postgres indisponível — teste vivo Postgres pulado")
    try:
        import psycopg  # noqa: F401
    except ImportError:
        pytest.skip("driver psycopg ausente")
    import psycopg

    name = f"finops-test-{uuid.uuid4().hex[:8]}"
    proc = subprocess.run(
        ["docker", "run", "-d", "--rm", "--name", name,
         "-e", "POSTGRES_PASSWORD=postgres", "-p", "127.0.0.1::5432", PG_IMAGE],
        capture_output=True, text=True, timeout=60,
    )
    if proc.returncode != 0:
        pytest.skip(f"docker run falhou: {proc.stderr.strip()[:200]}")
    try:
        port_out = subprocess.run(
            ["docker", "port", name, "5432"], capture_output=True, text=True, timeout=20, check=True,
        ).stdout.strip().splitlines()[0]
        host_port = port_out.rsplit(":", 1)[-1]
        dsn = f"postgresql://postgres:postgres@127.0.0.1:{host_port}/postgres"
        deadline = time.time() + 60
        while True:
            try:
                with psycopg.connect(dsn, connect_timeout=2, autocommit=True) as conn:
                    break
            except Exception:
                if time.time() > deadline:
                    raise
                time.sleep(0.5)
        with psycopg.connect(dsn, autocommit=True) as conn:
            for role in ("anon", "authenticated", "service_role"):
                conn.execute(
                    f"DO $$ BEGIN IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname='{role}') "
                    f"THEN CREATE ROLE {role} NOLOGIN; END IF; END $$;"
                )
            conn.execute(MIGRATION_017.read_text(encoding="utf-8"))
        yield dsn
    finally:
        subprocess.run(["docker", "rm", "-f", name], capture_output=True, timeout=30)


def test_pgdsn_backend_two_processes_exact_shared_count(pg_dsn_finops):
    """ACEITE FILA-FINOPS-01 (Postgres): dois processos via DSN produzem
    contagem compartilhada exata por tenant/feature/provider; NaN e falha de
    banco bloqueiam fail-closed."""
    psycopg = pytest.importorskip("psycopg")
    n_per_proc, delta = 120, 0.003
    worker = (
        "import sys; sys.path.insert(0, {root!r});"
        "from src.finops_store import PgDsnSpendBackend;"
        "b = PgDsnSpendBackend({dsn!r});"
        "[b.add_spend_usd({delta!r}, 'tenantA', 'bot', 'bedrock') for _ in range({n})];"
    ).format(root=str(REPO_ROOT), dsn=pg_dsn_finops, delta=delta, n=n_per_proc)
    _run_workers([worker, worker], cwd=REPO_ROOT)

    from src.finops_store import PgDsnSpendBackend

    backend = PgDsnSpendBackend(pg_dsn_finops)
    expected = 2 * n_per_proc * delta
    assert backend.read_total_usd() == pytest.approx(expected, abs=1e-6)

    with psycopg.connect(pg_dsn_finops, autocommit=True) as conn:
        row = conn.execute(
            "SELECT spend_usd, invocations FROM viabilidade_graph.finops_spend_accounts "
            "WHERE tenant_id='tenantA' AND feature='bot' AND provider='bedrock'"
        ).fetchone()
    assert float(row[0]) == pytest.approx(expected, abs=1e-6)
    assert row[1] == 2 * n_per_proc

    # Circuit breaker compartilhado entre processos
    st = backend.breaker_record("bedrock", ok=False, threshold=2, cooldown_s=300)
    st = backend.breaker_record("bedrock", ok=False, threshold=2, cooldown_s=300)
    assert st["open"] is True
    assert PgDsnSpendBackend(pg_dsn_finops).breaker_state("bedrock")["open"] is True

    # Log de invocação com metadados Bedrock
    backend.log_invocation({
        "request_id": "req-1", "aws_request_id": "aws-9", "tenant_id": "tenantA",
        "feature": "bot", "provider": "bedrock", "model_id": "deepseek.v3.2",
        "task_tier": "extraction", "region": "sa-east-1", "input_tokens": 10,
        "output_tokens": 5, "cache_read_tokens": 0, "cache_write_tokens": 0,
        "latency_ms": 42.0, "cost_usd": 0.0001, "status": "ok", "error": None,
    })
    with psycopg.connect(pg_dsn_finops, autocommit=True) as conn:
        logged = conn.execute(
            "SELECT model_id, status, aws_request_id FROM viabilidade_graph.finops_invocation_logs"
        ).fetchone()
    assert logged == ("deepseek.v3.2", "ok", "aws-9")

    # NaN rejeitado fail-closed (cliente e banco)
    with pytest.raises(SpendBackendError):
        backend.add_spend_usd(float("nan"), "t", "f", "p")
    dead = PgDsnSpendBackend("postgresql://postgres:postgres@127.0.0.1:1/dead")
    with pytest.raises(SpendBackendError):
        dead.read_total_usd()


def test_migration_017_exists_and_defines_shared_contract():
    sql = MIGRATION_017.read_text(encoding="utf-8")
    for needle in (
        "finops_spend_accounts",
        "finops_provider_breakers",
        "finops_invocation_logs",
        "finops_spend_add",
        "finops_spend_total",
        "finops_breaker_event",
        "finops_breaker_state",
        "finops_log_invocation",
        "SECURITY DEFINER",
        "tenant_id",
        "provider",
    ):
        assert needle in sql, f"migration 017 sem {needle}"
