"""Integração governada com o ecossistema AWS (Amazon Bedrock Frontier Router,
Guardrails, Textract, S3) e gestão financeira FinOps do orçamento de créditos
do Projeto AWS ($200 USD).

Segue as diretrizes do Agent Toolkit for AWS (New AWS Experience — Project):
- Região selecionada padrão do projeto: ``sa-east-1`` (São Paulo), com suporte a
  catálogo Agent Toolkit em ``us-east-1``.
- Perfil CLI padrão: ``desenvolveto-aws`` (configurado via ``aws login`` /
  ``AWS_MCP_PROXY_PROFILES``).
- Roteamento Inteligente por Complexidade de Tarefa (``TaskTier``) baseado em
  benchmark empírico real na conta 634781127625 em ``sa-east-1``:
  * ``reasoning`` (219ms): ``mistral.mistral-large-3-675b-instruct`` (675B) ->
    ``deepseek.v3.2`` (671B MoE) -> ``global.anthropic.claude-sonnet-4-6``
  * ``extraction`` (236ms): ``deepseek.v3.2`` (671B MoE) ->
    ``mistral.mistral-large-3-675b-instruct`` (675B) -> ``qwen.qwen3-next-80b-a3b``
  * ``vision`` (331ms): ``qwen.qwen3-vl-235b-a22b`` (235B VL) ->
    ``mistral.mistral-large-3-675b-instruct`` (675B VL) -> ``global.anthropic.claude-sonnet-4-6``
  * ``deep_audit`` (957ms): ``global.anthropic.claude-sonnet-4-6`` (com Prompt Caching) ->
    ``mistral.mistral-large-3-675b-instruct`` -> ``deepseek.v3.2``
- Pool HTTP Keep-Alive persistente (``_HTTP_CLIENT``) eliminando handshakes TLS
  repetitivos entre chamadas ao Bedrock Runtime e ao S3 em ``sa-east-1``.
"""

from __future__ import annotations

import base64
import configparser
import datetime as dt
import hashlib
import hmac
import json
import logging
import math
import os
import shutil
import threading
import time
import urllib.parse
import uuid
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional, Tuple

import httpx

from src import finops_store

log = logging.getLogger(__name__)

DEFAULT_AWS_PROFILE = "desenvolveto-aws"
DEFAULT_AWS_REGION = "sa-east-1"
DEFAULT_BEDROCK_MODEL = "mistral.mistral-large-3-675b-instruct"
DEFAULT_BEDROCK_FALLBACKS = (
    "deepseek.v3.2",
    "qwen.qwen3-vl-235b-a22b",
    "global.anthropic.claude-sonnet-4-6",
    "qwen.qwen3-next-80b-a3b",
)

TaskTier = Literal["reasoning", "extraction", "vision", "deep_audit", "speech"]

# Cadeias especializadas por complexidade e modalidade, aferidas em sa-east-1
TASK_MODEL_CHAINS: Dict[str, Tuple[str, ...]] = {
    "reasoning": (
        "mistral.mistral-large-3-675b-instruct",  # 675B Frontier, ~219ms em sa-east-1
        "deepseek.v3.2",                          # 671B MoE, ~236ms em sa-east-1
        "global.anthropic.claude-sonnet-4-6",     # Claude Sonnet 4.6, ~957ms
    ),
    "extraction": (
        "deepseek.v3.2",                          # 671B MoE JSON estrito, ~236ms
        "mistral.mistral-large-3-675b-instruct",  # 675B Frontier, ~219ms
        "qwen.qwen3-next-80b-a3b",                # 80B MoE ultra-rápido, ~205ms
    ),
    "vision": (
        "qwen.qwen3-vl-235b-a22b",                # 235B Vision-Language, ~331ms
        "mistral.mistral-large-3-675b-instruct",  # 675B Multimodal, ~219ms
        "global.anthropic.claude-sonnet-4-6",     # Claude Sonnet 4.6 Multimodal, ~957ms
    ),
    "deep_audit": (
        "global.anthropic.claude-sonnet-4-6",     # Claude Sonnet 4.6 + Prompt Caching
        "mistral.mistral-large-3-675b-instruct",  # 675B Frontier
        "deepseek.v3.2",                          # 671B MoE
    ),
    "speech": (
        "mistral.voxtral-small-24b-2507",
        "mistral.voxtral-mini-3b-2507",
    ),
}

# ---------------------------------------------------------------------------
# FinOps — trava de orçamento do projeto AWS (US$ 200 de créditos)
# ---------------------------------------------------------------------------
# Fail-closed: ``AWS_PROJECT_BUDGET_USD`` ausente/inválido (``nan``/``inf``/
# texto) nunca desliga a trava nem derruba o fluxo — cai para US$ 200 com log.
DEFAULT_BUDGET_USD = 200.0
BUDGET_GATE_PCT = 0.98  # trava dura de segurança em 98% do orçamento
_TEXTRACT_PAGE_COST_USD = 0.0015        # DetectDocumentText ~US$ 1,50 / 1.000 páginas
_S3_PUT_REQUEST_COST_USD = 0.000005     # PUT ~US$ 0,005 / 1.000 requisições
_S3_GB_MONTH_COST_USD = 0.023           # Standard ~US$ 0,023 / GB-mês (1 mês contado a montante)
_CE_CACHE_TTL_S = 21_600.0              # Cost Explorer cobra ~US$ 0,01/consulta: cache de 6h


def _spend_state_path() -> Path:
    """Caminho do arquivo JSON do backend FinOps local — mantido para
    compatibilidade de config; o estado compartilhado vive em
    ``finops_store`` (Postgres via PostgREST/DSN ou arquivo+flock)."""
    return finops_store.spend_state_path()


def _tenant_id() -> str:
    return (os.environ.get("APP_TENANT_ID") or "").strip() or finops_store.DEFAULT_TENANT_ID


_SPEND_BACKEND: Any = None
_SPEND_READ_CACHE: Dict[str, Any] = {"epoch": 0.0, "total": None}
_BREAKER_MEM: Dict[str, Dict[str, Any]] = {}
_BREAKER_LOCK = threading.Lock()


def _spend_backend() -> Any:
    """Backend FinOps compartilhado resolvido pelo ambiente (cacheado)."""
    global _SPEND_BACKEND
    if _SPEND_BACKEND is None:
        _SPEND_BACKEND = finops_store.resolve_spend_backend()
    return _SPEND_BACKEND


def _reset_finops_runtime() -> None:
    """Reseta backend/caches/breakers FinOps (isolamento de testes e rotação
    de env sem reinício do processo)."""
    global _SPEND_BACKEND
    _SPEND_BACKEND = None
    finops_store.reset_spend_backend()
    _SPEND_READ_CACHE.update({"epoch": 0.0, "total": None})
    with _BREAKER_LOCK:
        _BREAKER_MEM.clear()


def _spend_read_ttl_s() -> float:
    try:
        return max(0.0, float(os.environ.get("FINOPS_SPEND_READ_TTL_S") or 1.0))
    except (TypeError, ValueError):
        return 1.0


def _shared_spend_usd(force: bool = False) -> float:
    """Total global de gasto no estado compartilhado. Qualquer falha de
    leitura ou valor inválido/NaN => ``SpendBackendError`` (fail-closed)."""
    now = time.time()
    cached = _SPEND_READ_CACHE.get("total")
    epoch = float(_SPEND_READ_CACHE.get("epoch") or 0.0)
    if not force and cached is not None and now - epoch < _spend_read_ttl_s():
        return float(cached)
    raw = _spend_backend().read_total_usd()
    try:
        val = float(raw)
    except (TypeError, ValueError) as exc:
        raise finops_store.SpendBackendError(f"total de gasto não numérico: {raw!r}") from exc
    if not math.isfinite(val) or val < 0.0:
        raise finops_store.SpendBackendError(f"total de gasto inválido: {raw!r}")
    _SPEND_READ_CACHE.update({"epoch": now, "total": val})
    return val


def _load_persisted_spend() -> float:
    """Lê o gasto persistido no estado compartilhado para exibição;
    falha => 0.0. O gate de orçamento usa ``_shared_spend_usd`` (estrito)."""
    try:
        return _shared_spend_usd(force=True)
    except Exception:
        return 0.0


def _parse_budget_env() -> Tuple[float, str]:
    """Orçamento configurado + origem (``env`` | ``default`` |
    ``fallback_invalid_env``). Inválido/não finito => fallback US$ 200 + log."""
    raw = (os.environ.get("AWS_PROJECT_BUDGET_USD") or "").strip()
    if not raw:
        return DEFAULT_BUDGET_USD, "default"
    try:
        val = float(raw)
    except (TypeError, ValueError):
        val = float("nan")
    if not math.isfinite(val):
        log.warning(
            "aws_bedrock: AWS_PROJECT_BUDGET_USD=%r inválido — fallback fail-closed US$ %.2f",
            raw, DEFAULT_BUDGET_USD,
        )
        return DEFAULT_BUDGET_USD, "fallback_invalid_env"
    return val, "env"


def _budget_limit_usd() -> float:
    return _parse_budget_env()[0]


# Pool Keep-Alive persistente para conexões TLS com *.sa-east-1.amazonaws.com
_HTTP_CLIENT = httpx.Client(
    timeout=httpx.Timeout(18.0, connect=5.0),
    limits=httpx.Limits(max_keepalive_connections=16, max_connections=32, keepalive_expiry=60.0),
)

# Telemetria acumulada em memória para governança e controle do orçamento de US$ 200
BEDROCK_GOVERNANCE_STATE: Dict[str, Any] = {
    "total_invocations": 0,
    "successful_invocations": 0,
    "guardrail_interventions": 0,
    "input_tokens_total": 0,
    "output_tokens_total": 0,
    "cache_read_input_tokens_total": 0,
    "cache_write_input_tokens_total": 0,
    "estimated_spend_usd": 0.0,
    "budget_limit_usd": _budget_limit_usd(),
    "last_model": None,
    "last_task_tier": None,
    "last_latency_ms": None,
    "last_region": None,
    "last_error": None,
    "fallback_blocked": None,
    "spend_backend_error": None,
    "invocation_log_tail": [],
    "ce_checked_epoch": 0.0,
    "ce_mtd_usd": None,
    "ce_last_error": None,
}


def _record_spend(
    delta_usd: float,
    *,
    tenant_id: Optional[str] = None,
    feature: Optional[str] = None,
    provider: Optional[str] = None,
) -> None:
    """Soma ``delta_usd`` ao contador compartilhado (incremento atômico por
    ``tenant_id``/``feature``/``provider``) tomando ``max(memória, shared)``
    como base — nunca subconta entre réplicas/workers. Falha de backend =>
    ``spend_backend_error`` + delta preservado na memória (a próxima leitura
    do gate continua fail-closed enquanto o backend estiver fora)."""
    if not math.isfinite(delta_usd) or delta_usd < 0.0:
        delta_usd = 0.0
    mem = float(BEDROCK_GOVERNANCE_STATE.get("estimated_spend_usd") or 0.0) + delta_usd
    BEDROCK_GOVERNANCE_STATE["estimated_spend_usd"] = round(mem, 6)
    try:
        shared = float(_spend_backend().add_spend_usd(
            delta_usd,
            tenant_id or _tenant_id(),
            feature or "core",
            provider or "bedrock",
        ))
        if not math.isfinite(shared) or shared < 0.0:
            raise finops_store.SpendBackendError(f"total compartilhado inválido: {shared!r}")
        _SPEND_READ_CACHE.update({"epoch": time.time(), "total": shared})
        if shared > float(BEDROCK_GOVERNANCE_STATE.get("estimated_spend_usd") or 0.0):
            BEDROCK_GOVERNANCE_STATE["estimated_spend_usd"] = round(shared, 6)
        BEDROCK_GOVERNANCE_STATE["spend_backend_error"] = None
    except Exception as exc:
        BEDROCK_GOVERNANCE_STATE["spend_backend_error"] = f"{type(exc).__name__}: {exc}"
        log.warning("aws_bedrock: escrita do estado FinOps compartilhado falhou (%s)", exc)


def _reconcile_shared_spend() -> Optional[float]:
    """Força leitura do estado compartilhado e mescla na memória.
    Devolve o total compartilhado ou ``None`` em falha (registrada em
    ``spend_backend_error`` — o gate segue fail-closed)."""
    try:
        shared = _shared_spend_usd(force=True)
    except Exception as exc:
        BEDROCK_GOVERNANCE_STATE["spend_backend_error"] = f"{type(exc).__name__}: {exc}"
        return None
    if shared > float(BEDROCK_GOVERNANCE_STATE.get("estimated_spend_usd") or 0.0):
        BEDROCK_GOVERNANCE_STATE["estimated_spend_usd"] = shared
    return shared


def reconcile_spend_with_disk() -> float:
    """Mescla o gasto compartilhado no estado em memória (restart/multi-worker)."""
    _reconcile_shared_spend()
    return float(BEDROCK_GOVERNANCE_STATE.get("estimated_spend_usd") or 0.0)


def _current_spend_usd() -> float:
    """Gasto efetivo para a trava: o maior entre memória e estado
    compartilhado. Erro de leitura => ``SpendBackendError`` (fail-closed)."""
    return max(
        float(BEDROCK_GOVERNANCE_STATE.get("estimated_spend_usd") or 0.0),
        _shared_spend_usd(),
    )


def _budget_ok(force: bool = False) -> bool:
    """Trava FinOps compartilhada **fail-closed**: ``False`` quando o gasto
    efetivo atinge 98% do orçamento OU quando o estado compartilhado está
    ilegível/não-finito (AUD-MET-19) — consultada antes de Bedrock, Textract
    e S3 e na entrada do circuito de fallback."""
    try:
        effective = _current_spend_usd() if not force else max(
            float(BEDROCK_GOVERNANCE_STATE.get("estimated_spend_usd") or 0.0),
            _shared_spend_usd(force=True),
        )
    except Exception as exc:
        BEDROCK_GOVERNANCE_STATE["spend_backend_error"] = f"{type(exc).__name__}: {exc}"
        log.warning(
            "aws_bedrock: leitura do estado FinOps compartilhado falhou — "
            "trava fail-closed (%s)", exc,
        )
        return False
    if not math.isfinite(effective):
        BEDROCK_GOVERNANCE_STATE["spend_backend_error"] = "spend não finito"
        return False
    BEDROCK_GOVERNANCE_STATE["spend_backend_error"] = None
    return effective < _budget_limit_usd() * BUDGET_GATE_PCT


def _breaker_threshold() -> int:
    try:
        return max(1, int(float(os.environ.get("FINOPS_BREAKER_FAIL_THRESHOLD") or 5)))
    except (TypeError, ValueError):
        return 5


def _breaker_cooldown_s() -> float:
    try:
        return max(0.0, float(os.environ.get("FINOPS_BREAKER_COOLDOWN_S") or 60.0))
    except (TypeError, ValueError):
        return 60.0


def provider_circuit_status(provider: str) -> Dict[str, Any]:
    """Estado do circuit breaker de um provedor fundindo memória local e
    estado compartilhado (o pior dos dois vence — direção conservadora)."""
    shared: Optional[Dict[str, Any]] = None
    try:
        shared = _spend_backend().breaker_state(provider)
    except Exception as exc:
        log.debug("aws_bedrock: breaker compartilhado ilegível p/ %s (%s)", provider, exc)
    with _BREAKER_LOCK:
        mem = dict(_BREAKER_MEM.get(provider) or {})
    failures = max(
        int(mem.get("failures") or 0),
        int((shared or {}).get("consecutive_failures") or 0),
    )
    opens = [
        v for v in (
            mem.get("open_until_epoch"),
            (shared or {}).get("open_until_epoch"),
        )
        if v
    ]
    open_until = max(opens) if opens else None
    return {
        "provider": provider,
        "consecutive_failures": failures,
        "open_until_epoch": open_until,
        "open": bool(open_until and open_until > time.time()),
    }


def provider_circuit_open(provider: str) -> bool:
    return bool(provider_circuit_status(provider).get("open"))


def record_provider_outcome(provider: str, ok: bool) -> None:
    """Registra sucesso/falha de um provedor no circuit breaker — memória
    local (sempre) + backend compartilhado (best-effort). Após
    ``FINOPS_BREAKER_FAIL_THRESHOLD`` falhas consecutivas o circuito abre por
    ``FINOPS_BREAKER_COOLDOWN_S`` segundos."""
    threshold = _breaker_threshold()
    cooldown = _breaker_cooldown_s()
    with _BREAKER_LOCK:
        mem = _BREAKER_MEM.setdefault(provider, {"failures": 0, "open_until_epoch": None})
        if ok:
            mem["failures"] = 0
            mem["open_until_epoch"] = None
        else:
            mem["failures"] = int(mem.get("failures") or 0) + 1
            open_until = mem.get("open_until_epoch")
            if mem["failures"] >= threshold and (
                not open_until or open_until < time.time()
            ):
                mem["open_until_epoch"] = time.time() + cooldown
    try:
        shared = _spend_backend().breaker_record(provider, ok, threshold, cooldown)
        with _BREAKER_LOCK:
            mem = _BREAKER_MEM[provider]
            mem["failures"] = max(
                int(mem.get("failures") or 0),
                int(shared.get("consecutive_failures") or 0),
            )
            shared_until = shared.get("open_until_epoch")
            if shared_until and (
                not mem.get("open_until_epoch") or shared_until > mem["open_until_epoch"]
            ):
                mem["open_until_epoch"] = shared_until
    except Exception as exc:
        log.debug("aws_bedrock: breaker compartilhado indisponível p/ %s (%s)", provider, exc)


def _log_invocation(record: Dict[str, Any]) -> None:
    """Append best-effort no ledger compartilhado de invocações (metadados
    Bedrock por requisição) + cauda em memória para o governance-status.
    Falha do ledger nunca derruba a chamada LLM."""
    try:
        _spend_backend().log_invocation(record)
    except Exception as exc:
        log.debug("aws_bedrock: ledger de invocações FinOps indisponível (%s)", exc)
    tail = BEDROCK_GOVERNANCE_STATE.setdefault("invocation_log_tail", [])
    tail.append({k: record.get(k) for k in (
        "request_id", "provider", "model_id", "tenant_id", "feature",
        "task_tier", "status", "cost_usd", "latency_ms",
    )})
    del tail[:-10]


def _ce_reconcile_enabled() -> bool:
    return (os.environ.get("AWS_CE_RECONCILE_USD") or "").strip().lower() in ("1", "true", "yes", "on")


def _cost_explorer_mtd_usd() -> Optional[float]:
    """Reconciliação com o faturamento real do mês corrente via AWS Cost
    Explorer (``GetCostAndUsage``/UNBLENDED_COST da conta inteira — o orçamento
    de US$ 200 cobre a conta, não só o Bedrock). Opt-in
    (``AWS_CE_RECONCILE_USD=1``): cada consulta custa ~US$ 0,01 e exige
    credenciais SigV4 com ``ce:GetCostAndUsage``; cache de 6h."""
    creds = _resolve_aws_credentials()
    if not creds or creds.get("mode") != "sigv4":
        return None
    now = time.time()
    cached = BEDROCK_GOVERNANCE_STATE.get("ce_mtd_usd")
    if cached is not None and now - float(BEDROCK_GOVERNANCE_STATE.get("ce_checked_epoch") or 0.0) < _CE_CACHE_TTL_S:
        return float(cached)

    today = dt.datetime.now(dt.timezone.utc).date()
    payload = {
        "TimePeriod": {
            "Start": today.replace(day=1).isoformat(),
            "End": (today + dt.timedelta(days=1)).isoformat(),
        },
        "Granularity": "MONTHLY",
        "Metrics": ["UnblendedCost"],
    }
    url = "https://ce.us-east-1.amazonaws.com/"
    body_bytes = json.dumps(payload).encode("utf-8")
    base_headers = {
        "Content-Type": "application/x-amz-json-1.0",
        "X-Amz-Target": "AWSInsightsIndexService.GetCostAndUsage",
    }
    req_headers = _sign_sigv4_headers(
        "POST", url, base_headers, body_bytes,
        region="us-east-1", service="ce",
        access_key=creds["access_key"], secret_key=creds["secret_key"],
        session_token=creds.get("session_token", ""),
    )
    try:
        resp = _HTTP_CLIENT.post(url, headers=req_headers, content=body_bytes, timeout=12.0)
        resp.raise_for_status()
        total = 0.0
        for row in resp.json().get("ResultsByTime") or []:
            amount = ((row.get("Total") or {}).get("UnblendedCost") or {}).get("Amount")
            total += float(amount or 0.0)
        BEDROCK_GOVERNANCE_STATE["ce_checked_epoch"] = now
        BEDROCK_GOVERNANCE_STATE["ce_mtd_usd"] = total
        BEDROCK_GOVERNANCE_STATE["ce_last_error"] = None
        return total
    except Exception as exc:
        BEDROCK_GOVERNANCE_STATE["ce_checked_epoch"] = now
        BEDROCK_GOVERNANCE_STATE["ce_last_error"] = f"{type(exc).__name__}: {exc}"
        log.warning("aws_bedrock: reconciliação Cost Explorer falhou (%s)", exc)
        return None


def _guardrail_id() -> str:
    return (os.environ.get("AWS_BEDROCK_GUARDRAIL_ID") or "").strip()


def _is_production_env() -> bool:
    for var in ("PARITY_ENVIRONMENT", "APP_ENV", "ENVIRONMENT"):
        name = (os.environ.get(var) or "").strip().lower()
        if name:
            return name in ("production", "prod")
    return False


def _bedrock_flag_enabled() -> bool:
    return (os.environ.get("AWS_BEDROCK_ENABLED") or "").strip().lower() in ("1", "true", "yes", "on")


def guardrail_required_but_missing() -> bool:
    """Produção com Bedrock habilitado e sem ``AWS_BEDROCK_GUARDRAIL_ID``."""
    return _is_production_env() and _bedrock_flag_enabled() and not _guardrail_id()


def assert_guardrail_policy() -> None:
    """Fail-fast de inicialização: produção não pode subir com Bedrock sem Guardrail."""
    if guardrail_required_but_missing():
        raise RuntimeError(
            "AWS_BEDROCK_ENABLED em produção exige AWS_BEDROCK_GUARDRAIL_ID (Guardrail LGPD)"
        )


def bedrock_live_block() -> Optional[str]:
    """Motivo pelo qual provedores alternativos (OpenRouter/STT) não podem
    contornar a governança Bedrock agora: ``guardrail`` ou ``budget``."""
    if guardrail_required_but_missing():
        return "guardrail"
    if bedrock_configured() and not _budget_ok():
        return "budget"
    return None


def bedrock_fallback_blocked() -> Optional[str]:
    """Motivo do bloqueio de fallback após a última chamada Bedrock (intervenção
    do Guardrail, trava de orçamento) ou bloqueio vivo de política."""
    return BEDROCK_GOVERNANCE_STATE.get("fallback_blocked") or bedrock_live_block()


def _aws_profile() -> str:
    env_prof = (os.environ.get("AWS_PROFILE") or "").strip()
    if env_prof:
        return env_prof
    proxy_profs = (os.environ.get("AWS_MCP_PROXY_PROFILES") or "").split()
    if proxy_profs:
        return proxy_profs[0].strip()
    return DEFAULT_AWS_PROFILE


def _aws_region() -> str:
    return (
        os.environ.get("AWS_BEDROCK_REGION")
        or os.environ.get("AWS_REGION")
        or os.environ.get("AWS_DEFAULT_REGION")
        or DEFAULT_AWS_REGION
    ).strip()


def _resolve_aws_credentials(profile: Optional[str] = None) -> Optional[Dict[str, str]]:
    """Resolve credenciais AWS de variáveis de ambiente, ~/.aws/credentials ou
    do cache oficial do ``aws login`` (~/.aws/login/cache/*.json)."""
    bearer = (os.environ.get("AWS_BEARER_TOKEN_BEDROCK") or "").strip()
    if bearer:
        return {"mode": "bearer", "token": bearer}

    ak = (os.environ.get("AWS_ACCESS_KEY_ID") or "").strip()
    sk = (os.environ.get("AWS_SECRET_ACCESS_KEY") or "").strip()
    st = (os.environ.get("AWS_SESSION_TOKEN") or "").strip()
    if ak and sk:
        return {"mode": "sigv4", "access_key": ak, "secret_key": sk, "session_token": st}

    prof = profile or _aws_profile()
    cred_file = Path.home() / ".aws" / "credentials"
    if cred_file.exists():
        cp = configparser.ConfigParser()
        try:
            cp.read(cred_file, encoding="utf-8")
            for section in (prof, "default"):
                if cp.has_section(section):
                    ak_s = cp.get(section, "aws_access_key_id", fallback="").strip()
                    sk_s = cp.get(section, "aws_secret_access_key", fallback="").strip()
                    st_s = cp.get(section, "aws_session_token", fallback="").strip()
                    if ak_s and sk_s:
                        return {
                            "mode": "sigv4",
                            "access_key": ak_s,
                            "secret_key": sk_s,
                            "session_token": st_s,
                        }
        except Exception as exc:
            log.debug("aws_bedrock: falha ao ler ~/.aws/credentials (%s)", exc)

    login_cache_dir = Path.home() / ".aws" / "login" / "cache"
    if login_cache_dir.is_dir():
        for jf in sorted(login_cache_dir.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True):
            try:
                raw = json.loads(jf.read_text(encoding="utf-8"))
                tok = raw.get("accessToken") or {}
                ak_l = str(tok.get("accessKeyId") or "").strip()
                sk_l = str(tok.get("secretAccessKey") or "").strip()
                st_l = str(tok.get("sessionToken") or "").strip()
                if ak_l and sk_l:
                    return {
                        "mode": "sigv4",
                        "access_key": ak_l,
                        "secret_key": sk_l,
                        "session_token": st_l,
                        "source": "aws_login_cache",
                        "account_id": str(tok.get("accountId") or ""),
                    }
            except Exception as exc:
                log.debug("aws_bedrock: falha ao ler cache aws login %s (%s)", jf, exc)

    sso_cache_dir = Path.home() / ".aws" / "sso" / "cache"
    if sso_cache_dir.is_dir() and any(sso_cache_dir.glob("*.json")):
        return {"mode": "aws_login_session", "cache_dir": str(sso_cache_dir)}

    return None


def bedrock_configured() -> bool:
    """True quando o Amazon Bedrock está habilitado (`AWS_BEDROCK_ENABLED=true`
    ou `AWS_BEARER_TOKEN_BEDROCK` definido) e possui credenciais ativas."""
    flag = (os.environ.get("AWS_BEDROCK_ENABLED") or "").strip().lower()
    has_bearer = bool((os.environ.get("AWS_BEARER_TOKEN_BEDROCK") or "").strip())
    if flag not in ("1", "true", "yes", "on") and not has_bearer:
        return False
    creds = _resolve_aws_credentials()
    if creds is None or creds.get("mode") not in ("bearer", "sigv4"):
        return False
    return True


def bedrock_models(task_tier: str = "reasoning") -> List[Tuple[str, str]]:
    """Lista ordenada de (region, model_id) especializada por ``task_tier``."""
    if not bedrock_configured():
        return []
    region = _aws_region()
    tier_chain = list(TASK_MODEL_CHAINS.get(task_tier, TASK_MODEL_CHAINS["reasoning"]))
    env_override = (os.environ.get("AWS_BEDROCK_MODEL_ID") or "").strip()
    extra = [
        m.strip()
        for m in (os.environ.get("AWS_BEDROCK_FALLBACK_MODELS") or "").split(",")
        if m.strip()
    ]
    # Se o usuário fixou AWS_BEDROCK_MODEL_ID explícito diferente do antigo default
    # compacto (nemotron-nano-12b-v2 / nova-lite), respeita como primeiro da fila;
    # caso contrário, prioriza a cadeia Frontier do task_tier!
    ordered: List[str] = []
    if env_override and env_override not in ("nvidia.nemotron-nano-12b-v2", "amazon.nova-lite-v1:0"):
        ordered.append(env_override)
    ordered.extend(tier_chain)
    ordered.extend(extra or list(DEFAULT_BEDROCK_FALLBACKS))

    seen = set()
    out: List[Tuple[str, str]] = []
    for model in ordered:
        if model and model not in seen:
            seen.add(model)
            out.append((region, model))
    return out


def _sign_sigv4_headers(
    method: str,
    url: str,
    headers: Dict[str, str],
    body: bytes,
    region: str,
    service: str,
    access_key: str,
    secret_key: str,
    session_token: str = "",
) -> Dict[str, str]:
    """Assina uma requisição HTTP com AWS Signature Version 4 usando stdlib."""
    now = dt.datetime.now(dt.timezone.utc)
    amz_date = now.strftime("%Y%m%dT%H%M%SZ")
    datestamp = now.strftime("%Y%m%d")

    parsed = urllib.parse.urlsplit(url)
    host = parsed.netloc
    raw_path = parsed.path or "/"
    canonical_uri = urllib.parse.quote(raw_path, safe="/-_.~")
    canonical_querystring = parsed.query

    payload_hash = hashlib.sha256(body).hexdigest()
    hdrs = {k.lower(): v.strip() for k, v in headers.items()}
    hdrs["host"] = host
    hdrs["x-amz-date"] = amz_date
    hdrs["x-amz-content-sha256"] = payload_hash
    if session_token:
        hdrs["x-amz-security-token"] = session_token

    sorted_keys = sorted(hdrs.keys())
    canonical_headers = "".join(f"{k}:{hdrs[k]}\n" for k in sorted_keys)
    signed_headers = ";".join(sorted_keys)

    canonical_request = "\n".join([
        method.upper(),
        canonical_uri,
        canonical_querystring,
        canonical_headers,
        signed_headers,
        payload_hash,
    ])

    algorithm = "AWS4-HMAC-SHA256"
    credential_scope = f"{datestamp}/{region}/{service}/aws4_request"
    string_to_sign = "\n".join([
        algorithm,
        amz_date,
        credential_scope,
        hashlib.sha256(canonical_request.encode("utf-8")).hexdigest(),
    ])

    def _hmac(key: bytes, msg: str) -> bytes:
        return hmac.new(key, msg.encode("utf-8"), hashlib.sha256).digest()

    k_date = _hmac(("AWS4" + secret_key).encode("utf-8"), datestamp)
    k_region = _hmac(k_date, region)
    k_service = _hmac(k_region, service)
    k_signing = _hmac(k_service, "aws4_request")
    signature = hmac.new(k_signing, string_to_sign.encode("utf-8"), hashlib.sha256).hexdigest()

    auth_header = (
        f"{algorithm} Credential={access_key}/{credential_scope}, "
        f"SignedHeaders={signed_headers}, Signature={signature}"
    )

    out = dict(headers)
    out["Host"] = host
    out["X-Amz-Date"] = amz_date
    out["X-Amz-Content-Sha256"] = payload_hash
    if session_token:
        out["X-Amz-Security-Token"] = session_token
    out["Authorization"] = auth_header
    return out


def _estimate_cost_usd(
    input_tokens: int,
    output_tokens: int,
    model_id: str,
    cache_read_tokens: int = 0,
    cache_write_tokens: int = 0,
) -> float:
    """Estimativa conservadora de custo por chamada no Amazon Bedrock (US$).

    - Modelo não mapeado é precificado pela **maior tarifa conhecida** (Claude
      Sonnet) — nunca pela mais barata (fail-safe da trava de orçamento).
    - Tokens de cache são cobrados separadamente: *cache read* a 10% da tarifa
      de entrada (90% de desconto) e *cache write* a 125% (premium de escrita do
      prompt caching). Se o ``usage.inputTokens`` do Converse já incluir esses
      tokens, a estimativa **superestima** — direção segura para a trava."""
    m = (model_id or "").lower()
    if "sonnet" in m:
        in_rate, out_rate = 0.0030, 0.0150
    elif "mistral-large" in m:
        in_rate, out_rate = 0.0020, 0.0060
    elif "deepseek" in m or "qwen" in m:
        in_rate, out_rate = 0.0008, 0.0024
    else:
        in_rate, out_rate = 0.0030, 0.0150
    billable_in = (
        max(0.0, float(input_tokens))
        + (float(cache_read_tokens) * 0.10)
        + (float(cache_write_tokens) * 1.25)
    )
    return round((billable_in / 1000.0) * in_rate + (output_tokens / 1000.0) * out_rate, 6)


def invoke_bedrock_messages(
    messages: List[Dict[str, Any]],
    temperature: float = 0.0,
    max_tokens: int = 1024,
    task_tier: str = "reasoning",
    enable_prompt_cache: bool = False,
    tenant_id: Optional[str] = None,
    feature: Optional[str] = None,
) -> Tuple[Optional[str], str]:
    """Invoca o Amazon Bedrock Converse API roteando para a cadeia de modelos
    Frontier ideal para o ``task_tier`` (`reasoning`, `extraction`, `vision`,
    `deep_audit`) usando pool HTTP Keep-Alive e Guardrails de governança.

    Cada chamada recebe um ``request_id`` próprio e grava metadados por
    tentativa no ledger compartilhado (modelo, tokens, custo, latência,
    ``aws_request_id``). ``tenant_id``/``feature`` alimentam a contabilização
    FinOps por chave; ``feature`` default = ``task_tier``.

    Retorna ``(texto_resposta, engine_tag)`` onde ``engine_tag`` tem o formato
    ``bedrock:<model_id>`` (ou ``(None, "")`` se não configurado ou se falhar).
    """
    BEDROCK_GOVERNANCE_STATE["fallback_blocked"] = None
    req_tenant = tenant_id or _tenant_id()
    req_feature = feature or task_tier
    request_id = uuid.uuid4().hex
    candidates = bedrock_models(task_tier=task_tier)
    if not candidates:
        return None, ""

    creds = _resolve_aws_credentials()
    if not creds or creds.get("mode") not in ("bearer", "sigv4"):
        return None, ""

    if guardrail_required_but_missing():
        BEDROCK_GOVERNANCE_STATE["last_error"] = "Guardrail Bedrock ausente em produção (AWS_BEDROCK_GUARDRAIL_ID)"
        BEDROCK_GOVERNANCE_STATE["fallback_blocked"] = "guardrail"
        return None, ""

    if not _budget_ok():
        BEDROCK_GOVERNANCE_STATE["last_error"] = (
            BEDROCK_GOVERNANCE_STATE.get("spend_backend_error")
            or "Orçamento de créditos AWS atingiu trava de segurança (98%)"
        )
        BEDROCK_GOVERNANCE_STATE["fallback_blocked"] = "budget"
        return None, ""

    if provider_circuit_open("bedrock"):
        BEDROCK_GOVERNANCE_STATE["last_error"] = "Circuit breaker aberto para provedor bedrock"
        BEDROCK_GOVERNANCE_STATE["fallback_blocked"] = "circuit_open"
        return None, ""

    system_prompts: List[Dict[str, Any]] = []
    converse_messages: List[Dict[str, Any]] = []
    for msg in messages:
        role = msg.get("role", "user")
        content = msg.get("content", "")
        if role == "system":
            if isinstance(content, str) and content.strip():
                system_prompts.append({"text": content.strip()})
        else:
            if isinstance(content, str):
                converse_messages.append({
                    "role": "assistant" if role == "assistant" else "user",
                    "content": [{"text": content}],
                })
            elif isinstance(content, list):
                blocks: List[Dict[str, Any]] = []
                for part in content:
                    if not isinstance(part, dict):
                        continue
                    if part.get("type") == "text":
                        blocks.append({"text": str(part.get("text") or "")})
                    elif part.get("type") == "image_url":
                        url_data = str((part.get("image_url") or {}).get("url") or "")
                        if ";base64," in url_data:
                            header, b64_str = url_data.split(";base64,", 1)
                            mime = header.replace("data:", "").strip().lower()
                            fmt = "png" if "png" in mime else ("webp" if "webp" in mime else "jpeg")
                            blocks.append({
                                "image": {
                                    "format": fmt,
                                    "source": {"bytes": b64_str.strip()},
                                }
                            })
                if blocks:
                    converse_messages.append({
                        "role": "assistant" if role == "assistant" else "user",
                        "content": blocks,
                    })

    if not converse_messages:
        return None, ""

    guardrail_id = _guardrail_id()
    guardrail_ver = (os.environ.get("AWS_BEDROCK_GUARDRAIL_VERSION") or "DRAFT").strip()

    for region, model_id in candidates:
        if not _budget_ok():
            BEDROCK_GOVERNANCE_STATE["last_error"] = (
                BEDROCK_GOVERNANCE_STATE.get("spend_backend_error")
                or "Orçamento de créditos AWS atingiu trava de segurança (98%)"
            )
            BEDROCK_GOVERNANCE_STATE["fallback_blocked"] = "budget"
            return None, ""
        if provider_circuit_open("bedrock"):
            BEDROCK_GOVERNANCE_STATE["last_error"] = "Circuit breaker aberto para provedor bedrock"
            BEDROCK_GOVERNANCE_STATE["fallback_blocked"] = "circuit_open"
            return None, ""
        t0 = time.perf_counter()
        BEDROCK_GOVERNANCE_STATE["total_invocations"] += 1
        BEDROCK_GOVERNANCE_STATE["last_model"] = model_id
        BEDROCK_GOVERNANCE_STATE["last_task_tier"] = task_tier
        BEDROCK_GOVERNANCE_STATE["last_region"] = region

        encoded_model = urllib.parse.quote(model_id, safe="-_.")
        url = f"https://bedrock-runtime.{region}.amazonaws.com/model/{encoded_model}/converse"
        sys_blocks = list(system_prompts)
        if enable_prompt_cache and sys_blocks and "claude" in model_id.lower():
            sys_blocks = sys_blocks + [{"cachePoint": {"type": "default"}}]

        payload: Dict[str, Any] = {
            "messages": converse_messages,
            "inferenceConfig": {
                "temperature": temperature,
                "maxTokens": max_tokens,
            },
        }
        if sys_blocks:
            payload["system"] = sys_blocks
        if guardrail_id:
            payload["guardrailConfig"] = {
                "guardrailIdentifier": guardrail_id,
                "guardrailVersion": guardrail_ver,
                "trace": "enabled",
            }

        body_bytes = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        base_headers = {"Content-Type": "application/json", "Accept": "application/json"}

        if creds["mode"] == "bearer":
            req_headers = {**base_headers, "Authorization": f"Bearer {creds['token']}"}
        else:
            req_headers = _sign_sigv4_headers(
                "POST",
                url,
                base_headers,
                body_bytes,
                region=region,
                service="bedrock",
                access_key=creds["access_key"],
                secret_key=creds["secret_key"],
                session_token=creds.get("session_token", ""),
            )

        req_timeout = 18.0 if "claude" in model_id.lower() else 12.0
        try:
            resp = _HTTP_CLIENT.post(url, headers=req_headers, content=body_bytes, timeout=req_timeout)
            resp.raise_for_status()
            record_provider_outcome("bedrock", ok=True)
            data = resp.json()
            elapsed_ms = int((time.perf_counter() - t0) * 1000)
            latency_ms = (data.get("metrics") or {}).get("latencyMs") or elapsed_ms
            BEDROCK_GOVERNANCE_STATE["last_latency_ms"] = latency_ms
            intervened = data.get("stopReason") == "guardrail_intervened"
            if intervened:
                BEDROCK_GOVERNANCE_STATE["guardrail_interventions"] += 1
            usage = data.get("usage") or {}
            in_tok = int(usage.get("inputTokens") or 0)
            out_tok = int(usage.get("outputTokens") or 0)
            c_read = int(usage.get("cacheReadInputTokens") or 0)
            c_write = int(usage.get("cacheWriteInputTokens") or 0)
            BEDROCK_GOVERNANCE_STATE["input_tokens_total"] += in_tok
            BEDROCK_GOVERNANCE_STATE["output_tokens_total"] += out_tok
            BEDROCK_GOVERNANCE_STATE["cache_read_input_tokens_total"] += c_read
            BEDROCK_GOVERNANCE_STATE["cache_write_input_tokens_total"] += c_write
            cost_usd = _estimate_cost_usd(
                in_tok, out_tok, model_id,
                cache_read_tokens=c_read, cache_write_tokens=c_write,
            )
            _record_spend(
                cost_usd,
                tenant_id=req_tenant, feature=req_feature, provider="bedrock",
            )
            _log_invocation({
                "request_id": request_id,
                "aws_request_id": resp.headers.get("x-amzn-requestid")
                    or resp.headers.get("x-amzn-request-id"),
                "tenant_id": req_tenant,
                "feature": req_feature,
                "provider": "bedrock",
                "model_id": model_id,
                "task_tier": task_tier,
                "region": region,
                "input_tokens": in_tok,
                "output_tokens": out_tok,
                "cache_read_tokens": c_read,
                "cache_write_tokens": c_write,
                "latency_ms": latency_ms,
                "cost_usd": cost_usd,
                "status": "guardrail_intervened" if intervened else "ok",
                "error": None,
            })
            if intervened:
                BEDROCK_GOVERNANCE_STATE["last_error"] = "Guardrail Bedrock interveio: resposta bloqueada descartada"
                BEDROCK_GOVERNANCE_STATE["fallback_blocked"] = "guardrail"
                return None, ""
            BEDROCK_GOVERNANCE_STATE["successful_invocations"] += 1
            BEDROCK_GOVERNANCE_STATE["last_error"] = None

            msg_out = (data.get("output") or {}).get("message") or {}
            parts = msg_out.get("content") or []
            text_out = "\n".join(
                p.get("text", "") for p in parts if isinstance(p, dict) and p.get("text")
            ).strip()
            if text_out:
                return text_out, f"bedrock:{model_id}"
        except Exception as exc:
            err_msg = f"{type(exc).__name__}: {exc}"
            record_provider_outcome("bedrock", ok=False)
            BEDROCK_GOVERNANCE_STATE["last_error"] = err_msg
            _log_invocation({
                "request_id": request_id,
                "aws_request_id": None,
                "tenant_id": req_tenant,
                "feature": req_feature,
                "provider": "bedrock",
                "model_id": model_id,
                "task_tier": task_tier,
                "region": region,
                "input_tokens": None,
                "output_tokens": None,
                "cache_read_tokens": None,
                "cache_write_tokens": None,
                "latency_ms": int((time.perf_counter() - t0) * 1000),
                "cost_usd": 0.0,
                "status": "error",
                "error": err_msg[:500],
            })
            log.warning("aws_bedrock: falha no modelo %s [tier=%s] (%s)", model_id, task_tier, err_msg)
            continue

    return None, ""


def textract_detect_text(content_bytes: bytes) -> Optional[str]:
    """Extrai texto de imagem ou documento escaneado via Amazon Textract
    (`Textract.DetectDocumentText`) na região selecionada (`sa-east-1`)."""
    flag = (os.environ.get("AWS_TEXTRACT_ENABLED") or "").strip().lower()
    if flag not in ("1", "true", "yes", "on") or not content_bytes:
        return None
    creds = _resolve_aws_credentials()
    if not creds or creds.get("mode") != "sigv4":
        return None

    if not _budget_ok():
        BEDROCK_GOVERNANCE_STATE["last_error"] = (
            BEDROCK_GOVERNANCE_STATE.get("spend_backend_error")
            or "Orçamento de créditos AWS atingiu trava de segurança (98%)"
        )
        BEDROCK_GOVERNANCE_STATE["fallback_blocked"] = "budget"
        log.warning("aws_bedrock: Textract bloqueado pela trava de orçamento FinOps (98%)")
        return None

    if provider_circuit_open("textract"):
        BEDROCK_GOVERNANCE_STATE["last_error"] = "Circuit breaker aberto para provedor textract"
        log.warning("aws_bedrock: Textract bloqueado pelo circuit breaker do provedor")
        return None

    region = _aws_region()
    url = f"https://textract.{region}.amazonaws.com/"
    payload = {
        "Document": {
            "Bytes": base64.b64encode(content_bytes).decode("ascii"),
        }
    }
    body_bytes = json.dumps(payload).encode("utf-8")
    base_headers = {
        "Content-Type": "application/x-amz-json-1.1",
        "X-Amz-Target": "Textract.DetectDocumentText",
    }
    req_headers = _sign_sigv4_headers(
        "POST",
        url,
        base_headers,
        body_bytes,
        region=region,
        service="textract",
        access_key=creds["access_key"],
        secret_key=creds["secret_key"],
        session_token=creds.get("session_token", ""),
    )
    try:
        resp = _HTTP_CLIENT.post(url, headers=req_headers, content=body_bytes, timeout=20.0)
        resp.raise_for_status()
        record_provider_outcome("textract", ok=True)
        blocks = resp.json().get("Blocks") or []
        lines = [
            str(b.get("Text") or "").strip()
            for b in blocks
            if isinstance(b, dict) and b.get("BlockType") == "LINE" and b.get("Text")
        ]
        _record_spend(
            _TEXTRACT_PAGE_COST_USD,
            tenant_id=_tenant_id(), feature="textract_ocr", provider="textract",
        )
        _log_invocation({
            "request_id": uuid.uuid4().hex,
            "aws_request_id": resp.headers.get("x-amzn-requestid")
                or resp.headers.get("x-amzn-request-id"),
            "tenant_id": _tenant_id(),
            "feature": "textract_ocr",
            "provider": "textract",
            "model_id": "textract.detect-document-text",
            "task_tier": "vision",
            "region": region,
            "input_tokens": len(content_bytes),
            "output_tokens": len(lines),
            "cache_read_tokens": 0,
            "cache_write_tokens": 0,
            "latency_ms": None,
            "cost_usd": _TEXTRACT_PAGE_COST_USD,
            "status": "ok",
            "error": None,
        })
        texto = "\n".join(lines).strip()
        return texto or None
    except Exception as exc:
        record_provider_outcome("textract", ok=False)
        log.warning("aws_bedrock: Textract falhou (%s)", exc)
        return None


def s3_put_dossie_object(
    key: str,
    content_bytes: bytes,
    content_type: str = "application/octet-stream",
) -> Optional[str]:
    """Arquiva um anexo obrigatório ou pacote ZIP de despacho no Cofre Amazon S3
    (`AWS_S3_DOSSIE_BUCKET`) em `sa-east-1` com criptografia `AES256`."""
    bucket = (os.environ.get("AWS_S3_DOSSIE_BUCKET") or "").strip()
    if not bucket or not key or not content_bytes:
        return None
    creds = _resolve_aws_credentials()
    if not creds or creds.get("mode") != "sigv4":
        return None

    if not _budget_ok():
        BEDROCK_GOVERNANCE_STATE["last_error"] = (
            BEDROCK_GOVERNANCE_STATE.get("spend_backend_error")
            or "Orçamento de créditos AWS atingiu trava de segurança (98%)"
        )
        BEDROCK_GOVERNANCE_STATE["fallback_blocked"] = "budget"
        log.warning("aws_bedrock: arquivamento S3 bloqueado pela trava de orçamento FinOps (98%)")
        return None

    if provider_circuit_open("s3"):
        BEDROCK_GOVERNANCE_STATE["last_error"] = "Circuit breaker aberto para provedor s3"
        log.warning("aws_bedrock: arquivamento S3 bloqueado pelo circuit breaker do provedor")
        return None

    region = _aws_region()
    clean_key = key.lstrip("/")
    quoted_key = urllib.parse.quote(clean_key, safe="/-_.~")
    url = f"https://{bucket}.s3.{region}.amazonaws.com/{quoted_key}"
    base_headers = {
        "Content-Type": content_type or "application/octet-stream",
        "x-amz-server-side-encryption": "AES256",
    }
    req_headers = _sign_sigv4_headers(
        "PUT",
        url,
        base_headers,
        content_bytes,
        region=region,
        service="s3",
        access_key=creds["access_key"],
        secret_key=creds["secret_key"],
        session_token=creds.get("session_token", ""),
    )
    try:
        resp = _HTTP_CLIENT.put(url, headers=req_headers, content=content_bytes, timeout=25.0)
        resp.raise_for_status()
        record_provider_outcome("s3", ok=True)
        cost_usd = _S3_PUT_REQUEST_COST_USD + (len(content_bytes) / 1e9) * _S3_GB_MONTH_COST_USD
        _record_spend(
            cost_usd,
            tenant_id=_tenant_id(), feature="s3_archive", provider="s3",
        )
        _log_invocation({
            "request_id": uuid.uuid4().hex,
            "aws_request_id": resp.headers.get("x-amzn-requestid")
                or resp.headers.get("x-amzn-request-id"),
            "tenant_id": _tenant_id(),
            "feature": "s3_archive",
            "provider": "s3",
            "model_id": "s3.put-object",
            "task_tier": None,
            "region": region,
            "input_tokens": len(content_bytes),
            "output_tokens": None,
            "cache_read_tokens": 0,
            "cache_write_tokens": 0,
            "latency_ms": None,
            "cost_usd": cost_usd,
            "status": "ok",
            "error": None,
        })
        return f"s3://{bucket}/{clean_key}"
    except Exception as exc:
        record_provider_outcome("s3", ok=False)
        log.warning("aws_bedrock: falha ao arquivar no S3 %s (%s)", bucket, exc)
        return None


def build_aws_governance_status() -> Dict[str, Any]:
    """Retorna o diagnóstico completo do Agent Toolkit for AWS, status do
    Roteador Multi-Modelo Frontier no Amazon Bedrock (com Guardrails) e o plano
    FinOps para os US$ 200 de créditos da conta/projeto AWS."""
    profile = _aws_profile()
    region = _aws_region()
    creds = _resolve_aws_credentials(profile)
    aws_bin = shutil.which("aws") or str(Path.home() / ".local" / "bin" / "aws")
    uv_bin = shutil.which("uv") or str(Path.home() / ".local" / "bin" / "uv")

    guardrail_id = _guardrail_id()
    budget_total, budget_source = _parse_budget_env()
    shared_spend = _reconcile_shared_spend()
    ce_mtd = _cost_explorer_mtd_usd() if _ce_reconcile_enabled() else None
    if ce_mtd is not None and ce_mtd > float(BEDROCK_GOVERNANCE_STATE.get("estimated_spend_usd") or 0.0):
        BEDROCK_GOVERNANCE_STATE["estimated_spend_usd"] = round(ce_mtd, 6)
    spent = float(BEDROCK_GOVERNANCE_STATE.get("estimated_spend_usd") or 0.0)
    BEDROCK_GOVERNANCE_STATE["budget_limit_usd"] = budget_total

    try:
        spend_backend_name = getattr(_spend_backend(), "name", "unknown")
    except Exception:
        spend_backend_name = "unavailable"
    breaker_providers = {"bedrock", "textract", "s3"}
    with _BREAKER_LOCK:
        breaker_providers |= set(_BREAKER_MEM.keys())

    return {
        "agent_toolkit": {
            "configured": True,
            "experience": "new_aws_experience_project",
            "profile_name": profile,
            "selected_region": region,
            "catalog_region": "us-east-1",
            "aws_cli_installed": Path(aws_bin).exists(),
            "uv_installed": Path(uv_bin).exists(),
            "mcp_server": "aws-mcp (mcp-proxy-for-aws@latest)",
            "mcp_proxy_profiles_env": profile,
            "credentials_status": creds["mode"] if creds else "aguardando_aws_login",
            "login_command": f"aws login --region {region} --profile {profile} --remote",
            "verify_command": f"aws sts get-caller-identity --profile {profile}",
        },
        "bedrock_governance": {
            "enabled": bedrock_configured(),
            "selected_region": region,
            "primary_model": DEFAULT_BEDROCK_MODEL,
            "fallback_models": list(DEFAULT_BEDROCK_FALLBACKS),
            "task_routing_matrix": {k: list(v) for k, v in TASK_MODEL_CHAINS.items()},
            "keepalive_pool_active": True,
            "guardrail_id": guardrail_id or None,
            "guardrail_version": (os.environ.get("AWS_BEDROCK_GUARDRAIL_VERSION") or "DRAFT").strip() if guardrail_id else None,
            "guardrail_applied": bool(guardrail_id),
            "guardrail_required_missing": guardrail_required_but_missing(),
            "textract_enabled": (os.environ.get("AWS_TEXTRACT_ENABLED") or "").lower() in ("1", "true", "yes", "on"),
            "s3_dossie_bucket": os.environ.get("AWS_S3_DOSSIE_BUCKET") or "desenvolveto-dossies-vault-634781127625-sa-east-1-prod",
            "iron_law_enforced": True,
            "numeric_source_of_truth": "FinancialViabilityDAG (Python + Java 21 BigDecimal Core)",
            "telemetry": dict(BEDROCK_GOVERNANCE_STATE),
        },
        "finops_budget_200usd": {
            "budget_total_usd": budget_total,
            "budget_source": budget_source,
            "estimated_spend_usd": spent,
            "shared_spend_usd": shared_spend,
            "spend_persisted_usd": shared_spend,
            "spend_backend": spend_backend_name,
            "spend_backend_error": BEDROCK_GOVERNANCE_STATE.get("spend_backend_error"),
            "spend_state_file": str(_spend_state_path()) if spend_backend_name == "file" else None,
            "circuit_breakers": {
                p: provider_circuit_status(p) for p in sorted(breaker_providers)
            },
            "invocation_log_tail": list(BEDROCK_GOVERNANCE_STATE.get("invocation_log_tail") or []),
            "budget_gate_threshold_pct": int(BUDGET_GATE_PCT * 100),
            "budget_gate_engaged": not _budget_ok(),
            "cost_explorer_reconcile": "enabled" if _ce_reconcile_enabled() else "disabled",
            "cost_explorer_mtd_usd": BEDROCK_GOVERNANCE_STATE.get("ce_mtd_usd"),
            "cost_explorer_last_error": BEDROCK_GOVERNANCE_STATE.get("ce_last_error"),
            "remaining_usd": round(max(0.0, budget_total - spent), 4),
            "alerts_configured_pct": [50, 80, 95],
            "allocations": [
                {
                    "servico": "Amazon Bedrock Frontier Router + Guardrails",
                    "regiao": region,
                    "orcamento_usd": 45.0,
                    "capacidade_estimada": "Mistral Large 3 (675B, 219ms), DeepSeek V3.2 (671B, 236ms), Qwen3-VL (235B, 331ms) e Claude Sonnet 4.6 (957ms c/ Prompt Caching)",
                    "papel_no_ciclo": "Roteamento inteligente por complexidade de tarefa com proteção de PII (LGPD) e zero vazamento numérico",
                },
                {
                    "servico": "Amazon Textract + Voxtral Speech",
                    "regiao": region,
                    "orcamento_usd": 25.0,
                    "capacidade_estimada": "~10.000 páginas de certidões/orçamentos CAPEX + ~5.000 relatos de voz de produtores rurais",
                    "papel_no_ciclo": "Leitura automática de CNDT, CRF-FGTS, CAR, notas fiscais e transcrição pt-BR no campo",
                },
                {
                    "servico": "Amazon S3 (Object Lock) + Amazon CloudFront",
                    "regiao": f"{region} + Global Edge",
                    "orcamento_usd": 15.0,
                    "capacidade_estimada": "50 GB de Dossiês Eletrônicos SPDOC/e-FNO imutáveis + réplica do Vault Obsidian LiveSync",
                    "papel_no_ciclo": "Acúmulo seguro de arquivos obrigatórios e pacotes ZIP prontos para despacho nas agências",
                },
                {
                    "servico": "AWS App Runner / ECS Fargate + EventBridge Scheduler",
                    "regiao": region,
                    "orcamento_usd": 75.0,
                    "capacidade_estimada": "Espelhamento/failover serverless dos 3 serviços Dokploy (desenvolveto-prod, desenvolveto-core-java, obsidian-livesync)",
                    "papel_no_ciclo": "Alta disponibilidade do motor BigDecimal (contrato 22/22) e refresh diário Transferegov/DOE-TO",
                },
                {
                    "servico": "Amazon RDS PostgreSQL Free Tier + AWS Budgets & CloudWatch",
                    "regiao": region,
                    "orcamento_usd": 40.0,
                    "capacidade_estimada": "Schemas viabilidade_graph e fco_core + trilha de auditoria parity_audit_logs + alarmes FinOps",
                    "papel_no_ciclo": "Persistência relacional ACID dos 139 municípios, processos de atendimento e despachos",
                },
            ],
        },
        "dokploy_production_roster": [
            {
                "service": "desenvolveto-prod",
                "stack": "Python 3.12 FastAPI + BFF + Copiloto IA + Despacho de Agências",
                "branch": "main",
                "status": "ACTIVE",
            },
            {
                "service": "desenvolveto-core-java",
                "stack": "Java 21 Core (Spring Boot 3.3) — motor BigDecimal, contrato 22/22, Postgres fco_core + Flyway (M72 cutover Strangler Fig)",
                "branch": "main",
                "status": "ACTIVE_PRIMARY",
            },
            {
                "service": "obsidian-livesync",
                "stack": "CouchDB / LiveSync — sincronização contínua do Vault de Conhecimento e Dossiês",
                "status": "ACTIVE",
            },
        ],
    }
