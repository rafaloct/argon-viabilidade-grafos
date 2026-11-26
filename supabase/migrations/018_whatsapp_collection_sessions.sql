-- Migration: 018_whatsapp_collection_sessions.sql
-- FILA-WA-01: máquina de estados da coleta WhatsApp no Postgres
-- (docs/AGENDA-PESQUISA-2026-11-26.md §FILA-WA-01)
--
-- Motivo: desde 01/10/2026 a Meta cobra por mensagem entregue também em
-- mensagens `service` dentro da janela de 24h. O estado da coleta vivia
-- embutido no n8n + no JSONB `projects.mvps_inputs._respostas_coletadas`,
-- sem janela, sem TTL, sem deduplicar reenvios do webhook Evolution
-- (`key.id`) e sem gate para anexos (documentos/fotos) de projetos ainda
-- sem operador responsável vinculado.
--
-- Objetos:
--   * whatsapp_collection_sessions — uma sessão de coleta por
--     (project_id, phone) enquanto status ∈ active/awaiting_confirmation;
--     `window_expires_at` = fim da janela Meta de 24h (último inbound +24h;
--     na abertura é otimista = agora+24h), `session_ttl_at` = vida máxima,
--     `reengagement_attempts` = tentativas de reengajamento via template;
--   * whatsapp_inbound_events — dedupe atômico pelo `key.id` do webhook;
--   * RPCs SECURITY DEFINER `wa_*` — acesso somente pelo contrato das
--     funções (as tabelas ficam RLS service_role-only, padrão migration 017);
--   * wa_project_operador_count — reconciliação project_id ×
--     project_operadores para o gate de anexos (anon não lê membership;
--     a função devolve só a contagem).
--
-- ATENÇÃO (AUD-CONF-07): `ALTER DEFAULT PRIVILEGES` da migration 002
-- auto-concede DML a `anon`/`authenticated` em tabelas novas — por isso os
-- REVOKEs abaixo são explícitos.

CREATE SCHEMA IF NOT EXISTS viabilidade_graph;

-- ============================================================================
-- 1. Tabelas
-- ============================================================================

CREATE TABLE IF NOT EXISTS viabilidade_graph.whatsapp_collection_sessions (
    id                    UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id            UUID NOT NULL
                          REFERENCES viabilidade_graph.projects(id) ON DELETE CASCADE,
    phone                 TEXT NOT NULL,
    status                TEXT NOT NULL DEFAULT 'active'
                          CHECK (status IN ('active','awaiting_confirmation',
                                            'completed','expired','cancelled')),
    -- nós-raiz ainda pendentes e todos os blocos planejados (3–5 por bloco)
    pending_node_ids      JSONB NOT NULL DEFAULT '[]'::jsonb,
    blocks                JSONB NOT NULL DEFAULT '[]'::jsonb,
    -- valores coletados aguardando confirmação do produtor (por extenso)
    awaiting_confirmation JSONB NOT NULL DEFAULT '{}'::jsonb,
    mensagens_enviadas    INTEGER NOT NULL DEFAULT 0 CHECK (mensagens_enviadas >= 0),
    -- janela de atendimento Meta: último inbound + 24h (otimista na abertura)
    window_expires_at     TIMESTAMPTZ,
    -- vida máxima da sessão de coleta
    session_ttl_at        TIMESTAMPTZ,
    reengagement_attempts INTEGER NOT NULL DEFAULT 0 CHECK (reengagement_attempts >= 0),
    last_inbound_key_id   TEXT,
    -- reconciliação project_id × project_operadores (gate de anexos)
    operador_vinculado    BOOLEAN,
    anexos_recebidos      JSONB NOT NULL DEFAULT '[]'::jsonb,
    anexos_bloqueados     JSONB NOT NULL DEFAULT '[]'::jsonb,
    meta                  JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at            TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at            TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Uma sessão viva por (project_id, phone): reabertura de coleta retoma a
-- sessão ativa em vez de duplicar o rastreamento da janela.
CREATE UNIQUE INDEX IF NOT EXISTS wa_sessions_active_uniq
    ON viabilidade_graph.whatsapp_collection_sessions (project_id, phone)
    WHERE status IN ('active','awaiting_confirmation');

CREATE INDEX IF NOT EXISTS idx_wa_sessions_phone
    ON viabilidade_graph.whatsapp_collection_sessions (phone);
CREATE INDEX IF NOT EXISTS idx_wa_sessions_window
    ON viabilidade_graph.whatsapp_collection_sessions (status, window_expires_at);

CREATE TABLE IF NOT EXISTS viabilidade_graph.whatsapp_inbound_events (
    key_id      TEXT PRIMARY KEY,             -- `key.id` do webhook Evolution
    session_id  UUID REFERENCES viabilidade_graph.whatsapp_collection_sessions(id)
                ON DELETE SET NULL,
    project_id  UUID,
    phone       TEXT,
    kind        TEXT NOT NULL DEFAULT 'text', -- text | attachment | unknown
    received_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    payload     JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE INDEX IF NOT EXISTS idx_wa_inbound_events_session
    ON viabilidade_graph.whatsapp_inbound_events (session_id);
CREATE INDEX IF NOT EXISTS idx_wa_inbound_events_received
    ON viabilidade_graph.whatsapp_inbound_events (received_at DESC);

-- ============================================================================
-- 2. RPCs (SECURITY DEFINER — bypassam RLS como dono; search_path fixado)
-- ============================================================================

-- Abre (ou retoma) a sessão viva de (p_project_id, p_phone). Idempotente:
-- sessão ativa existente é devolvida com a janela renovada em vez de criar
-- duplicata. Em corrida, o UNIQUE parcial vira retry de leitura.
CREATE OR REPLACE FUNCTION viabilidade_graph.wa_session_open(
    p_project_id     UUID,
    p_phone          TEXT,
    p_pending        JSONB    DEFAULT '[]'::jsonb,
    p_blocks         JSONB    DEFAULT '[]'::jsonb,
    p_window_s       INTEGER  DEFAULT 86400,
    p_ttl_s          INTEGER  DEFAULT 604800,
    p_meta           JSONB    DEFAULT '{}'::jsonb,
    p_operador_link  BOOLEAN  DEFAULT NULL
) RETURNS JSONB
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = viabilidade_graph, pg_temp
AS $$
DECLARE
    r whatsapp_collection_sessions%ROWTYPE;
BEGIN
    SELECT * INTO r
      FROM whatsapp_collection_sessions
     WHERE project_id = p_project_id AND phone = p_phone
       AND status IN ('active','awaiting_confirmation')
     ORDER BY created_at DESC
     LIMIT 1;
    IF FOUND THEN
        UPDATE whatsapp_collection_sessions SET
            window_expires_at = now() + make_interval(secs => greatest(coalesce(p_window_s, 86400), 0)),
            pending_node_ids  = CASE
                WHEN p_pending IS NOT NULL AND p_pending <> '[]'::jsonb
                     AND status = 'active' THEN p_pending
                ELSE pending_node_ids
            END,
            blocks            = CASE
                WHEN p_blocks IS NOT NULL AND p_blocks <> '[]'::jsonb
                     AND status = 'active' THEN p_blocks
                ELSE blocks
            END,
            operador_vinculado = coalesce(p_operador_link, operador_vinculado),
            updated_at = now()
         WHERE id = r.id
        RETURNING * INTO r;
        RETURN to_jsonb(r);
    END IF;

    INSERT INTO whatsapp_collection_sessions (
        project_id, phone, pending_node_ids, blocks,
        window_expires_at, session_ttl_at, meta, operador_vinculado
    ) VALUES (
        p_project_id, p_phone,
        coalesce(p_pending, '[]'::jsonb), coalesce(p_blocks, '[]'::jsonb),
        now() + make_interval(secs => greatest(coalesce(p_window_s, 86400), 0)),
        now() + make_interval(secs => greatest(coalesce(p_ttl_s, 604800), 0)),
        coalesce(p_meta, '{}'::jsonb), p_operador_link
    )
    RETURNING * INTO r;
    RETURN to_jsonb(r);
EXCEPTION
    WHEN unique_violation THEN
        SELECT * INTO r
          FROM whatsapp_collection_sessions
         WHERE project_id = p_project_id AND phone = p_phone
           AND status IN ('active','awaiting_confirmation')
         ORDER BY created_at DESC
         LIMIT 1;
        RETURN to_jsonb(r);
END;
$$;

CREATE OR REPLACE FUNCTION viabilidade_graph.wa_session_get(p_session_id UUID)
RETURNS JSONB
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = viabilidade_graph, pg_temp
AS $$
    SELECT to_jsonb(s) FROM whatsapp_collection_sessions s WHERE s.id = p_session_id;
$$;

-- Sessão viva de um projeto/telefone (o inbound pode chegar sem session_id).
CREATE OR REPLACE FUNCTION viabilidade_graph.wa_session_find_active(
    p_project_id UUID DEFAULT NULL,
    p_phone      TEXT DEFAULT NULL
) RETURNS JSONB
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = viabilidade_graph, pg_temp
AS $$
    SELECT to_jsonb(s)
      FROM whatsapp_collection_sessions s
     WHERE s.status IN ('active','awaiting_confirmation')
       AND (p_project_id IS NULL OR s.project_id = p_project_id)
       AND (p_phone IS NULL OR s.phone = p_phone)
     ORDER BY s.created_at DESC
     LIMIT 1;
$$;

-- Patch com whitelist de colunas: a API só controla estes campos — chaves
-- desconhecidas do p_patch são ignoradas (sem UPDATE genérico por jsonb).
CREATE OR REPLACE FUNCTION viabilidade_graph.wa_session_patch(
    p_session_id UUID,
    p_patch      JSONB
) RETURNS JSONB
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = viabilidade_graph, pg_temp
AS $$
DECLARE
    r whatsapp_collection_sessions%ROWTYPE;
    v_status TEXT;
BEGIN
    v_status := p_patch ->> 'status';
    IF v_status IS NOT NULL AND v_status NOT IN
       ('active','awaiting_confirmation','completed','expired','cancelled') THEN
        RAISE EXCEPTION 'wa_session_patch: status invalido (%)', v_status;
    END IF;

    UPDATE whatsapp_collection_sessions SET
        status                 = coalesce(v_status, status),
        pending_node_ids       = coalesce(p_patch -> 'pending_node_ids', pending_node_ids),
        blocks                 = coalesce(p_patch -> 'blocks', blocks),
        awaiting_confirmation  = coalesce(p_patch -> 'awaiting_confirmation', awaiting_confirmation),
        mensagens_enviadas     = coalesce((p_patch ->> 'mensagens_enviadas')::integer, mensagens_enviadas),
        window_expires_at      = coalesce((p_patch ->> 'window_expires_at')::timestamptz, window_expires_at),
        session_ttl_at         = coalesce((p_patch ->> 'session_ttl_at')::timestamptz, session_ttl_at),
        reengagement_attempts  = coalesce((p_patch ->> 'reengagement_attempts')::integer, reengagement_attempts),
        last_inbound_key_id    = coalesce(p_patch ->> 'last_inbound_key_id', last_inbound_key_id),
        operador_vinculado     = coalesce((p_patch ->> 'operador_vinculado')::boolean, operador_vinculado),
        anexos_recebidos       = coalesce(p_patch -> 'anexos_recebidos', anexos_recebidos),
        anexos_bloqueados      = coalesce(p_patch -> 'anexos_bloqueados', anexos_bloqueados),
        meta                   = coalesce(p_patch -> 'meta', meta),
        updated_at             = now()
     WHERE id = p_session_id
    RETURNING * INTO r;
    IF NOT FOUND THEN
        RETURN NULL;
    END IF;
    RETURN to_jsonb(r);
END;
$$;

-- Dedupe atômico do webhook: TRUE = primeira entrega do key.id;
-- FALSE = reenvio (Evolution/Meta reentregam MESSAGES_UPSERT).
CREATE OR REPLACE FUNCTION viabilidade_graph.wa_inbound_claim(
    p_key_id     TEXT,
    p_session_id UUID    DEFAULT NULL,
    p_project_id UUID    DEFAULT NULL,
    p_phone      TEXT    DEFAULT NULL,
    p_kind       TEXT    DEFAULT 'text',
    p_payload    JSONB   DEFAULT '{}'::jsonb
) RETURNS BOOLEAN
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = viabilidade_graph, pg_temp
AS $$
DECLARE
    v_claimed BOOLEAN;
BEGIN
    IF p_key_id IS NULL OR btrim(p_key_id) = '' THEN
        RETURN TRUE;  -- sem key.id não há o que deduplicar — não bloqueia
    END IF;
    INSERT INTO whatsapp_inbound_events
        (key_id, session_id, project_id, phone, kind, payload)
    VALUES (
        left(p_key_id, 200), p_session_id, p_project_id,
        left(coalesce(p_phone, ''), 40), left(coalesce(p_kind, 'text'), 40),
        coalesce(p_payload, '{}'::jsonb)
    )
    ON CONFLICT (key_id) DO NOTHING
    RETURNING TRUE INTO v_claimed;
    RETURN coalesce(v_claimed, FALSE);
END;
$$;

-- Sessões vivas cujo TTL ainda corre mas a janela de 24h já fechou (ou
-- nunca abriu): precisam de reengajamento por template. Teto de tentativas
-- = p_max_attempts (default 2). O claim (incremento) é feito pela API via
-- wa_session_patch — aqui é só a listagem.
CREATE OR REPLACE FUNCTION viabilidade_graph.wa_sessions_due_reengagement(
    p_limit         INTEGER DEFAULT 50,
    p_max_attempts  INTEGER DEFAULT 2
) RETURNS SETOF JSONB
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = viabilidade_graph, pg_temp
AS $$
    SELECT to_jsonb(s)
      FROM whatsapp_collection_sessions s
     WHERE s.status IN ('active','awaiting_confirmation')
       AND (s.session_ttl_at IS NULL OR s.session_ttl_at > now())
       AND (s.window_expires_at IS NULL OR s.window_expires_at < now())
       AND s.reengagement_attempts < greatest(p_max_attempts, 0)
     ORDER BY s.window_expires_at NULLS FIRST
     LIMIT greatest(p_limit, 1);
$$;

-- Fecha sessões cujo TTL expirou (o cron/heartbeat chama junto do due).
CREATE OR REPLACE FUNCTION viabilidade_graph.wa_sessions_expire_stale()
RETURNS INTEGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = viabilidade_graph, pg_temp
AS $$
DECLARE
    v_n INTEGER;
BEGIN
    UPDATE whatsapp_collection_sessions
       SET status = 'expired', updated_at = now()
     WHERE status IN ('active','awaiting_confirmation')
       AND session_ttl_at IS NOT NULL
       AND session_ttl_at <= now();
    GET DIAGNOSTICS v_n = ROW_COUNT;
    RETURN v_n;
END;
$$;

-- Reconciliação project_id × project_operadores (gate de anexos):
-- anon/authenticated não leem a tabela de membership; a função devolve
-- apenas a contagem de operadores vinculados ao projeto.
CREATE OR REPLACE FUNCTION viabilidade_graph.wa_project_operador_count(
    p_project_id UUID
) RETURNS INTEGER
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = viabilidade_graph, pg_temp
AS $$
    SELECT count(*)::integer
      FROM viabilidade_graph.project_operadores
     WHERE project_id = p_project_id;
$$;

-- ============================================================================
-- 3. Privilégios — RPCs executáveis por todos os perfis da API (o deploy
-- atual usa chave anon; endurecer p/ service_role na rotação #manual).
-- As TABELAS ficam restritas a service_role (mesmo padrão da migration 017).
-- ============================================================================

REVOKE ALL ON viabilidade_graph.whatsapp_collection_sessions FROM anon, authenticated;
REVOKE ALL ON viabilidade_graph.whatsapp_inbound_events FROM anon, authenticated;

GRANT EXECUTE ON FUNCTION viabilidade_graph.wa_session_open(UUID, TEXT, JSONB, JSONB, INTEGER, INTEGER, JSONB, BOOLEAN)
    TO anon, authenticated, service_role;
GRANT EXECUTE ON FUNCTION viabilidade_graph.wa_session_get(UUID)
    TO anon, authenticated, service_role;
GRANT EXECUTE ON FUNCTION viabilidade_graph.wa_session_find_active(UUID, TEXT)
    TO anon, authenticated, service_role;
GRANT EXECUTE ON FUNCTION viabilidade_graph.wa_session_patch(UUID, JSONB)
    TO anon, authenticated, service_role;
GRANT EXECUTE ON FUNCTION viabilidade_graph.wa_inbound_claim(TEXT, UUID, UUID, TEXT, TEXT, JSONB)
    TO anon, authenticated, service_role;
GRANT EXECUTE ON FUNCTION viabilidade_graph.wa_sessions_due_reengagement(INTEGER, INTEGER)
    TO anon, authenticated, service_role;
GRANT EXECUTE ON FUNCTION viabilidade_graph.wa_sessions_expire_stale()
    TO anon, authenticated, service_role;
GRANT EXECUTE ON FUNCTION viabilidade_graph.wa_project_operador_count(UUID)
    TO anon, authenticated, service_role;

GRANT ALL PRIVILEGES ON viabilidade_graph.whatsapp_collection_sessions TO service_role;
GRANT ALL PRIVILEGES ON viabilidade_graph.whatsapp_inbound_events TO service_role;

ALTER TABLE viabilidade_graph.whatsapp_collection_sessions ENABLE ROW LEVEL SECURITY;
ALTER TABLE viabilidade_graph.whatsapp_inbound_events ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "service_role_full_access_wa_collection_sessions"
    ON viabilidade_graph.whatsapp_collection_sessions;
CREATE POLICY "service_role_full_access_wa_collection_sessions"
    ON viabilidade_graph.whatsapp_collection_sessions
    FOR ALL TO service_role USING (true) WITH CHECK (true);

DROP POLICY IF EXISTS "service_role_full_access_wa_inbound_events"
    ON viabilidade_graph.whatsapp_inbound_events;
CREATE POLICY "service_role_full_access_wa_inbound_events"
    ON viabilidade_graph.whatsapp_inbound_events
    FOR ALL TO service_role USING (true) WITH CHECK (true);
