"""Testes unitários dedicados para ``src/aws_bedrock.py``:
- Roteador TaskTier (reasoning, extraction, vision, deep_audit, speech)
- Fallback entre modelos na cadeia e exaustão de candidatos
- Guardrail on/off (guardrailConfig no payload e contagem de guardrail_intervened)
- Gate de orçamento FinOps (trava de segurança e diagnóstico de alertas 50/80/95%)
- Credenciais (bearer vs sigv4), Prompt Caching, multimodalidade, Textract e S3.
"""

from __future__ import annotations

import json
from typing import Any, Dict, List

import httpx
import pytest

from src import aws_bedrock


@pytest.fixture(autouse=True)
def _isolate_bedrock_state_and_env(monkeypatch, tmp_path):
    """Preserva BEDROCK_GOVERNANCE_STATE e isola variáveis AWS/HOME entre testes."""
    snapshot = dict(aws_bedrock.BEDROCK_GOVERNANCE_STATE)
    # Limpa possíveis variáveis de ambiente AWS herdadas do codespace
    for var in (
        "AWS_BEDROCK_ENABLED",
        "AWS_BEARER_TOKEN_BEDROCK",
        "AWS_ACCESS_KEY_ID",
        "AWS_SECRET_ACCESS_KEY",
        "AWS_SESSION_TOKEN",
        "AWS_BEDROCK_MODEL_ID",
        "AWS_BEDROCK_FALLBACK_MODELS",
        "AWS_BEDROCK_GUARDRAIL_ID",
        "AWS_BEDROCK_GUARDRAIL_VERSION",
        "AWS_BEDROCK_REGION",
        "AWS_REGION",
        "AWS_DEFAULT_REGION",
        "AWS_PROJECT_BUDGET_USD",
        "AWS_TEXTRACT_ENABLED",
        "AWS_S3_DOSSIE_BUCKET",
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
    monkeypatch.setattr(aws_bedrock.Path, "home", classmethod(lambda cls: tmp_path))
    aws_bedrock._reset_finops_runtime()
    aws_bedrock.BEDROCK_GOVERNANCE_STATE.update(
        {
            "total_invocations": 0,
            "successful_invocations": 0,
            "guardrail_interventions": 0,
            "input_tokens_total": 0,
            "output_tokens_total": 0,
            "cache_read_input_tokens_total": 0,
            "cache_write_input_tokens_total": 0,
            "estimated_spend_usd": 0.0,
            "budget_limit_usd": 200.0,
            "last_model": None,
            "last_task_tier": None,
            "last_latency_ms": None,
            "last_region": None,
            "last_error": None,
            "fallback_blocked": None,
            "spend_backend_error": None,
        }
    )
    try:
        yield
    finally:
        aws_bedrock.BEDROCK_GOVERNANCE_STATE.clear()
        aws_bedrock.BEDROCK_GOVERNANCE_STATE.update(snapshot)
        aws_bedrock._reset_finops_runtime()


def _enable_sigv4(monkeypatch, region: str = "sa-east-1"):
    monkeypatch.setenv("AWS_BEDROCK_ENABLED", "true")
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "AKIAIOSFODNN7EXAMPLE")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY")
    monkeypatch.setenv("AWS_BEDROCK_REGION", region)


def _make_converse_response(
    url: str,
    text: str = "Resposta Bedrock OK",
    stop_reason: str = "end_turn",
    in_tok: int = 120,
    out_tok: int = 40,
    cache_read: int = 0,
    cache_write: int = 0,
) -> httpx.Response:
    req = httpx.Request("POST", url)
    return httpx.Response(
        200,
        request=req,
        json={
            "output": {"message": {"role": "assistant", "content": [{"text": text}]}},
            "stopReason": stop_reason,
            "usage": {
                "inputTokens": in_tok,
                "outputTokens": out_tok,
                "cacheReadInputTokens": cache_read,
                "cacheWriteInputTokens": cache_write,
            },
            "metrics": {"latencyMs": 142},
        },
    )


# ---------------------------------------------------------------------------
# 1. TaskTier Router (reasoning / extraction / vision / deep_audit / speech)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "tier,expected_head",
    [
        ("reasoning", ("mistral.mistral-large-3-675b-instruct", "deepseek.v3.2", "global.anthropic.claude-sonnet-4-6")),
        ("extraction", ("deepseek.v3.2", "mistral.mistral-large-3-675b-instruct", "qwen.qwen3-next-80b-a3b")),
        ("vision", ("qwen.qwen3-vl-235b-a22b", "mistral.mistral-large-3-675b-instruct", "global.anthropic.claude-sonnet-4-6")),
        ("deep_audit", ("global.anthropic.claude-sonnet-4-6", "mistral.mistral-large-3-675b-instruct", "deepseek.v3.2")),
        ("speech", ("mistral.voxtral-small-24b-2507", "mistral.voxtral-mini-3b-2507")),
    ],
)
def test_task_tier_router_order_and_dedup(monkeypatch, tier, expected_head):
    _enable_sigv4(monkeypatch, region="sa-east-1")
    chain = aws_bedrock.bedrock_models(task_tier=tier)
    assert chain, f"Cadeia vazia para tier={tier}"
    assert all(reg == "sa-east-1" for reg, _ in chain)
    models = [m for _, m in chain]
    assert tuple(models[: len(expected_head)]) == expected_head
    # Sem duplicatas após concatenar DEFAULT_BEDROCK_FALLBACKS
    assert len(models) == len(set(models))


def test_task_tier_router_unknown_tier_defaults_to_reasoning_and_respects_overrides(monkeypatch):
    _enable_sigv4(monkeypatch)
    unknown = [m for _, m in aws_bedrock.bedrock_models(task_tier="desconhecido")]
    reasoning = [m for _, m in aws_bedrock.bedrock_models(task_tier="reasoning")]
    assert unknown == reasoning

    # Override compacto legado é ignorado em favor da cadeia Frontier
    monkeypatch.setenv("AWS_BEDROCK_MODEL_ID", "amazon.nova-lite-v1:0")
    assert aws_bedrock.bedrock_models("extraction")[0][1] == "deepseek.v3.2"

    # Override explícito Frontier entra em primeiro lugar sem duplicar
    monkeypatch.setenv("AWS_BEDROCK_MODEL_ID", "anthropic.claude-3-7-sonnet-20250219-v1:0")
    monkeypatch.setenv("AWS_BEDROCK_FALLBACK_MODELS", "meta.llama3-70b-instruct-v1:0,deepseek.v3.2")
    overridden = [m for _, m in aws_bedrock.bedrock_models("extraction")]
    assert overridden[0] == "anthropic.claude-3-7-sonnet-20250219-v1:0"
    assert "meta.llama3-70b-instruct-v1:0" in overridden
    assert len(overridden) == len(set(overridden))


def test_bedrock_configured_requires_flag_and_credentials(monkeypatch):
    assert aws_bedrock.bedrock_configured() is False
    assert aws_bedrock.bedrock_models("reasoning") == []

    # Flag ligada mas sem credenciais -> False
    monkeypatch.setenv("AWS_BEDROCK_ENABLED", "true")
    assert aws_bedrock.bedrock_configured() is False

    # Bearer token habilita automaticamente
    monkeypatch.delenv("AWS_BEDROCK_ENABLED")
    monkeypatch.setenv("AWS_BEARER_TOKEN_BEDROCK", "tok-test-123")
    assert aws_bedrock.bedrock_configured() is True
    assert aws_bedrock._resolve_aws_credentials() == {"mode": "bearer", "token": "tok-test-123"}


# ---------------------------------------------------------------------------
# 2. Fallback entre modelos na cadeia + Prompt Caching + Multimodalidade
# ---------------------------------------------------------------------------


def test_model_fallback_when_primary_fails(monkeypatch):
    _enable_sigv4(monkeypatch)
    calls: List[str] = []

    def fake_post(url: str, headers: Dict[str, str], content: bytes, timeout: float):
        calls.append(url)
        if "mistral.mistral-large-3-675b-instruct" in url:
            req = httpx.Request("POST", url)
            raise httpx.HTTPStatusError("503 Throttled", request=req, response=httpx.Response(503, request=req))
        return _make_converse_response(url, text="Fallback DeepSeek OK", in_tok=500, out_tok=100)

    monkeypatch.setattr(aws_bedrock._HTTP_CLIENT, "post", fake_post)

    text, engine = aws_bedrock.invoke_bedrock_messages(
        [{"role": "user", "content": "Analise o projeto"}],
        task_tier="reasoning",
    )
    assert text == "Fallback DeepSeek OK"
    assert engine == "bedrock:deepseek.v3.2"
    assert len(calls) == 2
    assert "mistral.mistral-large-3-675b-instruct" in calls[0]
    assert "deepseek.v3.2" in calls[1]

    state = aws_bedrock.BEDROCK_GOVERNANCE_STATE
    assert state["total_invocations"] == 2
    assert state["successful_invocations"] == 1
    assert state["last_model"] == "deepseek.v3.2"
    assert state["last_task_tier"] == "reasoning"
    assert state["last_error"] is None
    assert state["estimated_spend_usd"] > 0


def test_model_fallback_exhausted_returns_none_and_records_error(monkeypatch):
    _enable_sigv4(monkeypatch)
    monkeypatch.setenv("AWS_BEDROCK_FALLBACK_MODELS", "deepseek.v3.2")

    def always_fail(url: str, headers: Dict[str, str], content: bytes, timeout: float):
        raise RuntimeError("Bedrock indisponível")

    monkeypatch.setattr(aws_bedrock._HTTP_CLIENT, "post", always_fail)

    text, engine = aws_bedrock.invoke_bedrock_messages(
        [{"role": "user", "content": "oi"}],
        task_tier="extraction",
    )
    assert text is None
    assert engine == ""
    assert aws_bedrock.BEDROCK_GOVERNANCE_STATE["successful_invocations"] == 0
    assert "RuntimeError: Bedrock indisponível" in (aws_bedrock.BEDROCK_GOVERNANCE_STATE["last_error"] or "")


def test_deep_audit_prompt_cache_and_vision_multimodal_payload(monkeypatch):
    monkeypatch.setenv("AWS_BEARER_TOKEN_BEDROCK", "bearer-xyz")
    captured_payloads: List[Dict[str, Any]] = []
    captured_headers: List[Dict[str, str]] = []

    def fake_post(url: str, headers: Dict[str, str], content: bytes, timeout: float):
        captured_headers.append(headers)
        captured_payloads.append(json.loads(content.decode("utf-8")))
        return _make_converse_response(url, text="Auditoria OK", cache_read=200, cache_write=50)

    monkeypatch.setattr(aws_bedrock._HTTP_CLIENT, "post", fake_post)

    # deep_audit -> primeiro candidato é Claude Sonnet 4.6 -> deve incluir cachePoint
    text, engine = aws_bedrock.invoke_bedrock_messages(
        [
            {"role": "system", "content": "Você é auditor do BASA."},
            {"role": "user", "content": "Audite a CNDT."},
        ],
        task_tier="deep_audit",
        enable_prompt_cache=True,
    )
    assert text == "Auditoria OK"
    assert engine == "bedrock:global.anthropic.claude-sonnet-4-6"
    assert captured_headers[0]["Authorization"] == "Bearer bearer-xyz"
    assert captured_payloads[0]["system"] == [
        {"text": "Você é auditor do BASA."},
        {"cachePoint": {"type": "default"}},
    ]
    assert aws_bedrock.BEDROCK_GOVERNANCE_STATE["cache_read_input_tokens_total"] == 200
    assert aws_bedrock.BEDROCK_GOVERNANCE_STATE["cache_write_input_tokens_total"] == 50

    # vision -> primeiro candidato é qwen.qwen3-vl-235b-a22b com imagem base64
    captured_payloads.clear()
    text_v, engine_v = aws_bedrock.invoke_bedrock_messages(
        [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": "Leia a certidão"},
                    {"type": "image_url", "image_url": {"url": "data:image/png;base64,iVBORw0KGgo="}},
                ],
            }
        ],
        task_tier="vision",
    )
    assert text_v == "Auditoria OK"
    assert engine_v == "bedrock:qwen.qwen3-vl-235b-a22b"
    blocks = captured_payloads[0]["messages"][0]["content"]
    assert blocks[0] == {"text": "Leia a certidão"}
    assert blocks[1] == {"image": {"format": "png", "source": {"bytes": "iVBORw0KGgo="}}}


# ---------------------------------------------------------------------------
# 3. Guardrail ON / OFF e registro de intervenção
# ---------------------------------------------------------------------------


def test_guardrail_off_omits_guardrail_config(monkeypatch):
    _enable_sigv4(monkeypatch)
    monkeypatch.delenv("AWS_BEDROCK_GUARDRAIL_ID", raising=False)
    seen_payloads: List[Dict[str, Any]] = []

    def fake_post(url: str, headers: Dict[str, str], content: bytes, timeout: float):
        seen_payloads.append(json.loads(content.decode("utf-8")))
        return _make_converse_response(url, text="Sem guardrail")

    monkeypatch.setattr(aws_bedrock._HTTP_CLIENT, "post", fake_post)

    text, _ = aws_bedrock.invoke_bedrock_messages(
        [{"role": "user", "content": "Teste sem guardrail"}],
        task_tier="extraction",
    )
    assert text == "Sem guardrail"
    assert "guardrailConfig" not in seen_payloads[0]
    assert aws_bedrock.BEDROCK_GOVERNANCE_STATE["guardrail_interventions"] == 0


def test_guardrail_on_sends_config_and_counts_intervention(monkeypatch):
    _enable_sigv4(monkeypatch)
    monkeypatch.setenv("AWS_BEDROCK_GUARDRAIL_ID", "leizat77ge1c")
    monkeypatch.setenv("AWS_BEDROCK_GUARDRAIL_VERSION", "2")
    seen_payloads: List[Dict[str, Any]] = []

    def fake_post(url: str, headers: Dict[str, str], content: bytes, timeout: float):
        seen_payloads.append(json.loads(content.decode("utf-8")))
        return _make_converse_response(
            url,
            text="Conteúdo anonimizado conforme LGPD.",
            stop_reason="guardrail_intervened",
        )

    monkeypatch.setattr(aws_bedrock._HTTP_CLIENT, "post", fake_post)

    text, engine = aws_bedrock.invoke_bedrock_messages(
        [{"role": "user", "content": "CPF 123.456.789-00"}],
        task_tier="reasoning",
    )
    assert text is None and engine == ""
    assert aws_bedrock.BEDROCK_GOVERNANCE_STATE["last_error"]
    assert aws_bedrock.BEDROCK_GOVERNANCE_STATE["fallback_blocked"] == "guardrail"
    assert len(seen_payloads) == 1
    assert seen_payloads[0]["guardrailConfig"] == {
        "guardrailIdentifier": "leizat77ge1c",
        "guardrailVersion": "2",
        "trace": "enabled",
    }
    assert aws_bedrock.BEDROCK_GOVERNANCE_STATE["guardrail_interventions"] == 1


def test_governance_status_reflects_real_guardrail_env(monkeypatch):
    monkeypatch.delenv("AWS_BEDROCK_GUARDRAIL_ID", raising=False)
    gov = aws_bedrock.build_aws_governance_status()["bedrock_governance"]
    assert gov["guardrail_applied"] is False and gov["guardrail_id"] is None
    monkeypatch.setenv("AWS_BEDROCK_GUARDRAIL_ID", "gr-real")
    gov = aws_bedrock.build_aws_governance_status()["bedrock_governance"]
    assert gov["guardrail_applied"] is True and gov["guardrail_id"] == "gr-real"


def test_production_without_guardrail_fails_fast_and_refuses_invoke(monkeypatch):
    _enable_sigv4(monkeypatch)
    monkeypatch.delenv("AWS_BEDROCK_GUARDRAIL_ID", raising=False)
    monkeypatch.setenv("APP_ENV", "production")
    with pytest.raises(RuntimeError):
        aws_bedrock.assert_guardrail_policy()
    called = []
    monkeypatch.setattr(aws_bedrock._HTTP_CLIENT, "post", lambda *a, **k: called.append(1))
    assert aws_bedrock.invoke_bedrock_messages([{"role": "user", "content": "oi"}]) == (None, "")
    assert not called
    assert aws_bedrock.bedrock_live_block() == "guardrail"
    monkeypatch.setenv("AWS_BEDROCK_GUARDRAIL_ID", "gr-real")
    aws_bedrock.assert_guardrail_policy()
    monkeypatch.setenv("APP_ENV", "staging")
    monkeypatch.delenv("AWS_BEDROCK_GUARDRAIL_ID")
    aws_bedrock.assert_guardrail_policy()


def test_openrouter_fallback_does_not_bypass_guardrail_or_budget(monkeypatch):
    from src import ai_flows, audio_transcribe
    import httpx
    _enable_sigv4(monkeypatch)
    monkeypatch.setenv("OPENROUTER_API_KEY", "k")
    monkeypatch.setenv("AI_EXTRACT_MODEL", "openai/gpt-4o-mini")
    monkeypatch.setenv("AI_STT_MODEL", "openai/gpt-4o-audio-preview")
    sent = []
    monkeypatch.setattr(httpx, "post", lambda *a, **k: sent.append(1))
    monkeypatch.setattr(aws_bedrock, "invoke_bedrock_messages", lambda *a, **k: (None, ""))
    monkeypatch.setitem(aws_bedrock.BEDROCK_GOVERNANCE_STATE, "fallback_blocked", "guardrail")
    assert ai_flows.extract_with_llm("vendo queijo em Palmas") is None
    assert "bloqueado" in ai_flows.LLM_STATUS["error"] and not sent
    monkeypatch.setitem(aws_bedrock.BEDROCK_GOVERNANCE_STATE, "fallback_blocked", None)
    monkeypatch.setitem(aws_bedrock.BEDROCK_GOVERNANCE_STATE, "estimated_spend_usd", 199.0)
    assert audio_transcribe.transcribe_audio(b"abc", "audio/wav") is None
    assert not sent


# ---------------------------------------------------------------------------
# 4. Gate de orçamento FinOps (80% alerta / 98% trava dura)
# ---------------------------------------------------------------------------


def test_budget_gate_blocks_at_limit_and_allows_below(monkeypatch):
    _enable_sigv4(monkeypatch)
    monkeypatch.setenv("AWS_PROJECT_BUDGET_USD", "100.0")

    http_called = {"count": 0}

    def fake_post(url: str, headers: Dict[str, str], content: bytes, timeout: float):
        http_called["count"] += 1
        return _make_converse_response(url, text="Dentro do orçamento")

    monkeypatch.setattr(aws_bedrock._HTTP_CLIENT, "post", fake_post)

    # Em 80% de consumo (US$ 80 de US$ 100): ainda permite execução, mas status FinOps reflete 80% consumido
    aws_bedrock.BEDROCK_GOVERNANCE_STATE["estimated_spend_usd"] = 80.0
    status_80 = aws_bedrock.build_aws_governance_status()["finops_budget_200usd"]
    assert status_80["budget_total_usd"] == 100.0
    assert status_80["remaining_usd"] == 20.0
    assert 80 in status_80["alerts_configured_pct"]

    text_ok, engine_ok = aws_bedrock.invoke_bedrock_messages(
        [{"role": "user", "content": "Resumo"}],
        task_tier="extraction",
    )
    assert text_ok == "Dentro do orçamento"
    assert engine_ok == "bedrock:deepseek.v3.2"
    assert http_called["count"] == 1

    # Ao atingir a trava dura de segurança (98% do orçamento): bloqueia antes de chamar HTTP
    aws_bedrock.BEDROCK_GOVERNANCE_STATE["estimated_spend_usd"] = 98.0
    text_blk, engine_blk = aws_bedrock.invoke_bedrock_messages(
        [{"role": "user", "content": "Bloqueado"}],
        task_tier="extraction",
    )
    assert text_blk is None
    assert engine_blk == ""
    assert http_called["count"] == 1
    assert "98%" in (aws_bedrock.BEDROCK_GOVERNANCE_STATE["last_error"] or "")


@pytest.mark.parametrize("raw", ["nan", "NaN", "inf", "-inf", "abc", "200usd", "1,5"])
def test_budget_env_invalid_falls_back_to_200_fail_closed(monkeypatch, raw):
    """``AWS_PROJECT_BUDGET_USD`` inválido (NaN/inf/texto) nunca pode desligar a
    trava nem derrubar o fluxo: fallback para US$ 200 com log (fail-closed)."""
    monkeypatch.setenv("AWS_PROJECT_BUDGET_USD", raw)
    assert aws_bedrock._budget_limit_usd() == 200.0
    _enable_sigv4(monkeypatch)
    # Gasto acima de 98% do fallback => bloqueado (nunca "segue" com orçamento inválido)
    aws_bedrock.BEDROCK_GOVERNANCE_STATE["estimated_spend_usd"] = 500.0
    assert aws_bedrock._budget_ok() is False
    assert aws_bedrock.bedrock_live_block() == "budget"
    # Gasto baixo => segue normalmente como se o orçamento fosse US$ 200
    aws_bedrock.BEDROCK_GOVERNANCE_STATE["estimated_spend_usd"] = 0.0
    assert aws_bedrock._budget_ok() is True
    status = aws_bedrock.build_aws_governance_status()["finops_budget_200usd"]
    assert status["budget_total_usd"] == 200.0
    assert status["budget_source"] == "fallback_invalid_env"


def test_spend_persists_to_disk_and_survives_restart(monkeypatch, tmp_path):
    """O contador FinOps é persistido em arquivo: um processo novo (reinício ou
    outro worker uvicorn) retoma o gasto acumulado em vez de zerar."""
    state_file = tmp_path / "aws_spend_state.json"
    monkeypatch.setenv("AWS_SPEND_STATE_PATH", str(state_file))
    aws_bedrock._record_spend(1.2345)
    assert aws_bedrock.BEDROCK_GOVERNANCE_STATE["estimated_spend_usd"] == pytest.approx(1.2345)
    assert state_file.exists()

    # Simula reinício: memória zera, disco é reconciliado
    monkeypatch.setitem(aws_bedrock.BEDROCK_GOVERNANCE_STATE, "estimated_spend_usd", 0.0)
    assert aws_bedrock.reconcile_spend_with_disk() == pytest.approx(1.2345)
    assert aws_bedrock.BEDROCK_GOVERNANCE_STATE["estimated_spend_usd"] == pytest.approx(1.2345)


def test_estimate_cost_covers_cache_write_and_unknown_model_is_conservative():
    est = aws_bedrock._estimate_cost_usd
    base = est(1000, 100, "deepseek.v3.2")
    with_cache = est(1000, 100, "deepseek.v3.2", cache_read_tokens=100, cache_write_tokens=100)
    assert with_cache > base, "cache write (1,25x) e cache read (0,10x) ignorados no custo"
    # Modelo desconhecido é cobrado pela MAIOR tarifa conhecida (nunca a mais barata)
    assert est(1000, 1000, "anthropic.claude-opus-9") >= est(1000, 1000, "global.anthropic.claude-sonnet-4-6")


def test_s3_put_respects_budget_gate_and_records_spend(monkeypatch):
    _enable_sigv4(monkeypatch)
    monkeypatch.setenv("AWS_S3_DOSSIE_BUCKET", "desenvolveto-dossies-vault-test")
    monkeypatch.setenv("AWS_PROJECT_BUDGET_USD", "200")
    aws_bedrock.BEDROCK_GOVERNANCE_STATE["estimated_spend_usd"] = 199.99
    calls: List[int] = []
    monkeypatch.setattr(aws_bedrock._HTTP_CLIENT, "put", lambda *a, **k: calls.append(1))
    assert aws_bedrock.s3_put_dossie_object("dossies/p1/doc.zip", b"PK\x03\x04") is None
    assert not calls, "S3 PUT executado com orçamento >= 98% consumido (trava fora do Bedrock)"
    assert aws_bedrock.BEDROCK_GOVERNANCE_STATE["fallback_blocked"] == "budget"

    # Abaixo da trava: PUT segue e o custo estimado entra no contador FinOps
    aws_bedrock.BEDROCK_GOVERNANCE_STATE["estimated_spend_usd"] = 0.0
    req = httpx.Request("PUT", "https://x")
    monkeypatch.setattr(
        aws_bedrock._HTTP_CLIENT, "put",
        lambda *a, **k: httpx.Response(200, request=req),
    )
    assert aws_bedrock.s3_put_dossie_object("d/p1.zip", b"PK\x03\x04") is not None
    assert aws_bedrock.BEDROCK_GOVERNANCE_STATE["estimated_spend_usd"] > 0


def test_cost_explorer_reconcile_merges_real_account_spend(monkeypatch):
    """Com ``AWS_CE_RECONCILE_USD=1`` o governance-status reconcilia a estimativa
    local com o faturamento real do mês (UNBLENDED_COST da conta inteira)."""
    _enable_sigv4(monkeypatch)
    monkeypatch.setenv("AWS_CE_RECONCILE_USD", "1")

    def fake_post(url: str, headers=None, content=None, timeout=None):
        assert "ce.us-east-1.amazonaws.com" in url
        req = httpx.Request("POST", url)
        return httpx.Response(
            200,
            request=req,
            json={"ResultsByTime": [{"Total": {"UnblendedCost": {"Amount": "42.50", "Unit": "USD"}}}]},
        )

    monkeypatch.setattr(aws_bedrock._HTTP_CLIENT, "post", fake_post)
    finops = aws_bedrock.build_aws_governance_status()["finops_budget_200usd"]
    assert finops["cost_explorer_mtd_usd"] == pytest.approx(42.5)
    assert aws_bedrock.BEDROCK_GOVERNANCE_STATE["estimated_spend_usd"] == pytest.approx(42.5)


# ---------------------------------------------------------------------------
# 5. Textract e Cofre S3
# ---------------------------------------------------------------------------


def test_textract_and_s3_helpers_mocked(monkeypatch):
    _enable_sigv4(monkeypatch)
    monkeypatch.setenv("AWS_TEXTRACT_ENABLED", "true")
    monkeypatch.setenv("AWS_S3_DOSSIE_BUCKET", "desenvolveto-dossies-vault-test")

    def fake_post(url: str, headers: Dict[str, str], content: bytes, timeout: float):
        assert "textract.sa-east-1.amazonaws.com" in url
        assert headers["X-Amz-Target"] == "Textract.DetectDocumentText"
        req = httpx.Request("POST", url)
        return httpx.Response(
            200,
            request=req,
            json={
                "Blocks": [
                    {"BlockType": "PAGE"},
                    {"BlockType": "LINE", "Text": "CERTIDAO NEGATIVA"},
                    {"BlockType": "LINE", "Text": "CNPJ 12.345.678/0001-99"},
                ]
            },
        )

    def fake_put(url: str, headers: Dict[str, str], content: bytes, timeout: float):
        assert url == "https://desenvolveto-dossies-vault-test.s3.sa-east-1.amazonaws.com/dossies/p1/doc.zip"
        assert headers["x-amz-server-side-encryption"] == "AES256"
        return httpx.Response(200, request=httpx.Request("PUT", url))

    monkeypatch.setattr(aws_bedrock._HTTP_CLIENT, "post", fake_post)
    monkeypatch.setattr(aws_bedrock._HTTP_CLIENT, "put", fake_put)

    txt = aws_bedrock.textract_detect_text(b"%PDF-1.4 fake")
    assert txt == "CERTIDAO NEGATIVA\nCNPJ 12.345.678/0001-99"
    assert aws_bedrock.BEDROCK_GOVERNANCE_STATE["estimated_spend_usd"] == 0.0015

    s3_uri = aws_bedrock.s3_put_dossie_object("/dossies/p1/doc.zip", b"PK\x03\x04", content_type="application/zip")
    assert s3_uri == "s3://desenvolveto-dossies-vault-test/dossies/p1/doc.zip"
