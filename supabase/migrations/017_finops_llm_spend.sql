-- Migration: 017_finops_llm_spend.sql
-- FILA-FINOPS-01: estado FinOps compartilhado do budget gate LLM
-- (docs/AGENDA-PESQUISA-2026-11-26.md §FILA-FINOPS-01; AUD-MET-19)
--
-- Substitui a persistência em disco local (_spend_state_path) — que se perde
-- em redeploys e diverge entre réplicas Dokploy — por contabilização
-- transacional por (tenant_id, feature, provider), com:
--   * finops_spend_accounts  — contador atômico por chave; total global =
--     SUM(spend_usd) (o orçamento de US$ 200 é da conta AWS inteira);
--   * finops_provider_breakers — circuit breaker compartilhado por provedor;
--   * finops_invocation_logs — metadados Bedrock por requisição (request_id,
--     aws_request_id, modelo, tokens, custo, latência, status).
--
-- As funções são SECURITY DEFINER: o acesso aos dados passa SOMENTE pelo
-- contrato das RPCs (anon/authenticated/service_role recebem EXECUTE; as
-- tabelas ficam sob RLS com policy apenas para service_role — nem anon nem
-- authenticated leem/gravam as tabelas diretamente).
--
-- Reconciliação de drift: a rotina AWS_CE_RECONCILE_USD=1 (Cost Explorer,
-- UNBLENDED_COST da conta) segue como fonte autoritativa para convergir a
-- estimativa local com o faturamento real.

CREATE SCHEMA IF NOT EXISTS viabilidade_graph;

CREATE TABLE IF NOT EXISTS viabilidade_graph.finops_spend_accounts (
    tenant_id   TEXT NOT NULL,
    feature     TEXT NOT NULL,
    provider    TEXT NOT NULL,
    spend_usd   NUMERIC(14,6) NOT NULL DEFAULT 0
                CHECK (spend_usd >= 0 AND spend_usd <> 'NaN'::numeric
                       AND spend_usd NOT IN ('Infinity'::numeric, '-Infinity'::numeric)),
    invocations BIGINT NOT NULL DEFAULT 0,
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, feature, provider)
);

CREATE TABLE IF NOT EXISTS viabilidade_graph.finops_provider_breakers (
    provider             TEXT PRIMARY KEY,
    consecutive_failures INTEGER NOT NULL DEFAULT 0,
    open_until           TIMESTAMPTZ,
    updated_at           TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS viabilidade_graph.finops_invocation_logs (
    id                 BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ts                 TIMESTAMPTZ NOT NULL DEFAULT now(),
    request_id         TEXT,
    aws_request_id     TEXT,
    tenant_id          TEXT NOT NULL DEFAULT 'default',
    feature            TEXT NOT NULL DEFAULT '',
    provider           TEXT NOT NULL,
    model_id           TEXT,
    task_tier          TEXT,
    region             TEXT,
    input_tokens       INTEGER,
    output_tokens      INTEGER,
    cache_read_tokens  INTEGER,
    cache_write_tokens INTEGER,
    latency_ms         NUMERIC,
    cost_usd           NUMERIC(14,6),
    status             TEXT NOT NULL,
    error              TEXT
);

CREATE INDEX IF NOT EXISTS idx_finops_invocation_logs_ts
    ON viabilidade_graph.finops_invocation_logs (ts DESC);
CREATE INDEX IF NOT EXISTS idx_finops_invocation_logs_tenant
    ON viabilidade_graph.finops_invocation_logs (tenant_id, feature, provider);

-- ============================================================================
-- RPCs (SECURITY DEFINER — bypassam RLS como dono; search_path fixado)
-- ============================================================================

-- Incremento atômico do gasto por chave; devolve o TOTAL GLOBAL (soma de
-- todas as chaves) — o gate compara esse total com o teto do orçamento.
-- Delta inválido (NULL/NaN/infinito/negativo) => EXCEPTION => caller fecha.
CREATE OR REPLACE FUNCTION viabilidade_graph.finops_spend_add(
    p_tenant_id TEXT,
    p_feature   TEXT,
    p_provider  TEXT,
    p_delta     NUMERIC
) RETURNS NUMERIC
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = viabilidade_graph, pg_temp
AS $$
DECLARE
    v_total NUMERIC;
BEGIN
    IF p_delta IS NULL OR p_delta <> p_delta
       OR p_delta IN ('Infinity'::numeric, '-Infinity'::numeric)
       OR p_delta < 0 THEN
        RAISE EXCEPTION 'finops_spend_add: delta invalido (%)', p_delta;
    END IF;

    INSERT INTO finops_spend_accounts (tenant_id, feature, provider, spend_usd, invocations)
    VALUES (
        coalesce(nullif(btrim(p_tenant_id), ''), 'default'),
        coalesce(p_feature, ''),
        coalesce(p_provider, ''),
        p_delta,
        1
    )
    ON CONFLICT (tenant_id, feature, provider) DO UPDATE
      SET spend_usd   = finops_spend_accounts.spend_usd + EXCLUDED.spend_usd,
          invocations = finops_spend_accounts.invocations + 1,
          updated_at  = now();

    SELECT coalesce(sum(spend_usd), 0) INTO v_total FROM finops_spend_accounts;
    RETURN v_total;
END;
$$;

-- Total global compartilhado (leitura do gate).
CREATE OR REPLACE FUNCTION viabilidade_graph.finops_spend_total()
RETURNS NUMERIC
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = viabilidade_graph, pg_temp
AS $$
    SELECT coalesce(sum(spend_usd), 0)::numeric FROM finops_spend_accounts;
$$;

-- Evento de sucesso/falha de um provedor: reseta em sucesso; acumula falhas
-- consecutivas e abre o circuito por p_cooldown_s segundos ao atingir o
-- threshold. Devolve o estado atualizado em jsonb.
CREATE OR REPLACE FUNCTION viabilidade_graph.finops_breaker_event(
    p_provider   TEXT,
    p_ok         BOOLEAN,
    p_threshold  INTEGER DEFAULT 5,
    p_cooldown_s NUMERIC DEFAULT 60
) RETURNS JSONB
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = viabilidade_graph, pg_temp
AS $$
DECLARE
    r finops_provider_breakers%ROWTYPE;
BEGIN
    INSERT INTO finops_provider_breakers (provider, consecutive_failures, open_until)
    VALUES (p_provider, CASE WHEN p_ok THEN 0 ELSE 1 END, NULL)
    ON CONFLICT (provider) DO UPDATE SET
        consecutive_failures = CASE
            WHEN p_ok THEN 0
            ELSE finops_provider_breakers.consecutive_failures + 1
        END,
        open_until = CASE
            WHEN p_ok THEN NULL
            WHEN finops_provider_breakers.consecutive_failures + 1 >= greatest(p_threshold, 1)
                 AND (finops_provider_breakers.open_until IS NULL
                      OR finops_provider_breakers.open_until < now())
                 THEN now() + make_interval(secs => greatest(p_cooldown_s, 0))
            ELSE finops_provider_breakers.open_until
        END,
        updated_at = now()
    RETURNING * INTO r;

    RETURN jsonb_build_object(
        'provider', r.provider,
        'consecutive_failures', r.consecutive_failures,
        'open_until', r.open_until,
        'open', r.open_until IS NOT NULL AND r.open_until > now()
    );
END;
$$;

-- Estado corrente do circuito de um provedor.
CREATE OR REPLACE FUNCTION viabilidade_graph.finops_breaker_state(p_provider TEXT)
RETURNS JSONB
LANGUAGE plpgsql
STABLE
SECURITY DEFINER
SET search_path = viabilidade_graph, pg_temp
AS $$
DECLARE
    r finops_provider_breakers%ROWTYPE;
BEGIN
    SELECT * INTO r FROM finops_provider_breakers WHERE provider = p_provider;
    IF NOT FOUND THEN
        RETURN jsonb_build_object(
            'provider', p_provider,
            'consecutive_failures', 0,
            'open_until', NULL,
            'open', false
        );
    END IF;
    RETURN jsonb_build_object(
        'provider', r.provider,
        'consecutive_failures', r.consecutive_failures,
        'open_until', r.open_until,
        'open', r.open_until IS NOT NULL AND r.open_until > now()
    );
END;
$$;

-- Metadados por invocação do Bedrock (equivalente app-side ao "model
-- invocation logging" do provedor): request_id do app, aws_request_id do
-- header x-amzn, tokens de cache, custo estimado e status.
CREATE OR REPLACE FUNCTION viabilidade_graph.finops_log_invocation(p_row JSONB)
RETURNS BIGINT
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = viabilidade_graph, pg_temp
AS $$
DECLARE
    v_id BIGINT;
BEGIN
    INSERT INTO finops_invocation_logs (
        request_id, aws_request_id, tenant_id, feature, provider, model_id,
        task_tier, region, input_tokens, output_tokens, cache_read_tokens,
        cache_write_tokens, latency_ms, cost_usd, status, error
    ) VALUES (
        left(p_row ->> 'request_id', 80),
        left(p_row ->> 'aws_request_id', 80),
        coalesce(nullif(btrim(p_row ->> 'tenant_id'), ''), 'default'),
        coalesce(left(p_row ->> 'feature', 120), ''),
        left(p_row ->> 'provider', 60),
        left(p_row ->> 'model_id', 160),
        left(p_row ->> 'task_tier', 40),
        left(p_row ->> 'region', 40),
        nullif(p_row ->> 'input_tokens', '')::integer,
        nullif(p_row ->> 'output_tokens', '')::integer,
        nullif(p_row ->> 'cache_read_tokens', '')::integer,
        nullif(p_row ->> 'cache_write_tokens', '')::integer,
        nullif(p_row ->> 'latency_ms', '')::numeric,
        nullif(p_row ->> 'cost_usd', '')::numeric,
        coalesce(left(p_row ->> 'status', 40), 'ok'),
        left(p_row ->> 'error', 800)
    )
    RETURNING id INTO v_id;
    RETURN v_id;
END;
$$;

-- ============================================================================
-- Privilégios — RPCs executáveis por todos os perfis da API (o deploy atual
-- usa chave anon; endurecer depois p/ service_role junto da rotação de
-- segredos na fila #manual). As TABELAS ficam restritas a service_role.
-- ============================================================================

GRANT USAGE ON SCHEMA viabilidade_graph TO anon, authenticated, service_role;

GRANT EXECUTE ON FUNCTION viabilidade_graph.finops_spend_add(TEXT, TEXT, TEXT, NUMERIC)
    TO anon, authenticated, service_role;
GRANT EXECUTE ON FUNCTION viabilidade_graph.finops_spend_total()
    TO anon, authenticated, service_role;
GRANT EXECUTE ON FUNCTION viabilidade_graph.finops_breaker_event(TEXT, BOOLEAN, INTEGER, NUMERIC)
    TO anon, authenticated, service_role;
GRANT EXECUTE ON FUNCTION viabilidade_graph.finops_breaker_state(TEXT)
    TO anon, authenticated, service_role;
GRANT EXECUTE ON FUNCTION viabilidade_graph.finops_log_invocation(JSONB)
    TO anon, authenticated, service_role;

GRANT ALL PRIVILEGES ON viabilidade_graph.finops_spend_accounts TO service_role;
GRANT ALL PRIVILEGES ON viabilidade_graph.finops_provider_breakers TO service_role;
GRANT ALL PRIVILEGES ON viabilidade_graph.finops_invocation_logs TO service_role;

ALTER TABLE viabilidade_graph.finops_spend_accounts ENABLE ROW LEVEL SECURITY;
ALTER TABLE viabilidade_graph.finops_provider_breakers ENABLE ROW LEVEL SECURITY;
ALTER TABLE viabilidade_graph.finops_invocation_logs ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "service_role_full_access_finops_spend_accounts"
    ON viabilidade_graph.finops_spend_accounts;
CREATE POLICY "service_role_full_access_finops_spend_accounts"
    ON viabilidade_graph.finops_spend_accounts
    FOR ALL TO service_role USING (true) WITH CHECK (true);

DROP POLICY IF EXISTS "service_role_full_access_finops_provider_breakers"
    ON viabilidade_graph.finops_provider_breakers;
CREATE POLICY "service_role_full_access_finops_provider_breakers"
    ON viabilidade_graph.finops_provider_breakers
    FOR ALL TO service_role USING (true) WITH CHECK (true);

DROP POLICY IF EXISTS "service_role_full_access_finops_invocation_logs"
    ON viabilidade_graph.finops_invocation_logs;
CREATE POLICY "service_role_full_access_finops_invocation_logs"
    ON viabilidade_graph.finops_invocation_logs
    FOR ALL TO service_role USING (true) WITH CHECK (true);
