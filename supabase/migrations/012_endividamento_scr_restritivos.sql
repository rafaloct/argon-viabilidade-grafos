-- Migration: 012_endividamento_scr_restritivos.sql
-- GAP-05: Entidades relacionais de Endividamento Prévio SCR (Quadro 12 colunas oficiais BASA)
-- e Restritivos na Data do Protocolo (SERASA / CADIN / CIOB / SCR / Rating AA..H).
-- Fontes: conhecimento/05-planilha-projeto-economico-e-roteiros-basa.md §4;
--         docs/design/MOTOR-OFICIAL-BASA.md §5 e §6.1/§6.3;
--         docs/design/GAP-ANALYSIS-FONTES-2026.md §4 GAP-05.
-- Segurança: RLS habilitado; escrita restrita a service_role (padrão pós-M10).
-- AUD-CONF-03: leitura `authenticated` restrita a operadores ativos da equipe
-- (gate mínimo); a migration 014 substitui por posse por projeto
-- (viabilidade_graph.project_operadores + is_project_member).

CREATE SCHEMA IF NOT EXISTS viabilidade_graph;

-- 1. Quadro de Endividamento SCR (12 colunas oficiais + governança BASA)
CREATE TABLE IF NOT EXISTS viabilidade_graph.project_debts_scr (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id UUID NOT NULL REFERENCES viabilidade_graph.projects(id) ON DELETE CASCADE,
    scr_data_base TEXT,
    -- 12 colunas oficiais do Quadro_de_endividamento_SCR.xlsx
    banco TEXT NOT NULL,
    num_contrato TEXT NOT NULL DEFAULT '',
    valor_contratado_rs NUMERIC(16, 2) NOT NULL DEFAULT 0.00 CHECK (valor_contratado_rs >= 0),
    taxa_juros NUMERIC(8, 4) NOT NULL DEFAULT 0.0000 CHECK (taxa_juros >= 0),
    finalidade TEXT NOT NULL DEFAULT '',
    imovel_objeto TEXT NOT NULL DEFAULT '',
    garantias_vinculadas TEXT NOT NULL DEFAULT '',
    num_parcelas INTEGER NOT NULL DEFAULT 0 CHECK (num_parcelas >= 0),
    valor_parcela_rs NUMERIC(16, 2) NOT NULL DEFAULT 0.00 CHECK (valor_parcela_rs >= 0),
    data_prox_parcela DATE,
    saldo_devedor_rs NUMERIC(16, 2) NOT NULL DEFAULT 0.00 CHECK (saldo_devedor_rs >= 0),
    data_vencimento_final DATE,
    -- Campos de crítica e governança BASA (MOTOR-OFICIAL-BASA §5)
    basa_sn BOOLEAN NOT NULL DEFAULT FALSE,
    vencido_rs NUMERIC(16, 2) NOT NULL DEFAULT 0.00 CHECK (vencido_rs >= 0),
    prejuizo_rs NUMERIC(16, 2) NOT NULL DEFAULT 0.00 CHECK (prejuizo_rs >= 0),
    periodicidade_parcela TEXT NOT NULL DEFAULT 'mensal'
        CHECK (periodicidade_parcela IN ('mensal', 'bimestral', 'trimestral', 'quadrimestral', 'semestral', 'anual')),
    tipo_divida TEXT NOT NULL DEFAULT 'investimento',
    desconsiderar_analise BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_project_debts_scr_project_id
    ON viabilidade_graph.project_debts_scr (project_id);

CREATE INDEX IF NOT EXISTS idx_project_debts_scr_basa_sn
    ON viabilidade_graph.project_debts_scr (project_id, basa_sn);

-- 2. Restritivos na Data do Protocolo & Rating de Risco BASA (AA..H)
CREATE TABLE IF NOT EXISTS viabilidade_graph.project_restrictives (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id UUID NOT NULL UNIQUE REFERENCES viabilidade_graph.projects(id) ON DELETE CASCADE,
    scr_data_base TEXT,
    autorizacao_scr_assinada BOOLEAN,
    data_consulta DATE,
    data_protocolo DATE,
    serasa_ok BOOLEAN,
    cadin_ok BOOLEAN,
    ciob_ok BOOLEAN,
    scr_ok BOOLEAN,
    rating_risco_basa TEXT
        CHECK (rating_risco_basa IS NULL OR rating_risco_basa IN ('AA', 'A', 'B', 'C', 'D', 'E', 'F', 'G', 'H')),
    tratamento_restricao TEXT,
    observacoes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_project_restrictives_rating
    ON viabilidade_graph.project_restrictives (rating_risco_basa);

-- Permissões e RLS (deny anon writes; leitura autenticada; escrita exclusiva service_role)
GRANT USAGE ON SCHEMA viabilidade_graph TO authenticated, service_role;
GRANT SELECT ON viabilidade_graph.project_debts_scr, viabilidade_graph.project_restrictives TO authenticated;
GRANT ALL PRIVILEGES ON viabilidade_graph.project_debts_scr, viabilidade_graph.project_restrictives TO service_role;

ALTER TABLE viabilidade_graph.project_debts_scr ENABLE ROW LEVEL SECURITY;
ALTER TABLE viabilidade_graph.project_restrictives ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "authenticated_read_project_debts_scr" ON viabilidade_graph.project_debts_scr;
CREATE POLICY "authenticated_read_project_debts_scr"
    ON viabilidade_graph.project_debts_scr
    FOR SELECT
    TO authenticated
    USING (EXISTS (
        SELECT 1
        FROM viabilidade_graph.operadores o
        WHERE o.user_id = auth.uid()
          AND o.ativo
    ));

DROP POLICY IF EXISTS "service_role_full_access_project_debts_scr" ON viabilidade_graph.project_debts_scr;
CREATE POLICY "service_role_full_access_project_debts_scr"
    ON viabilidade_graph.project_debts_scr
    FOR ALL
    TO service_role
    USING (true)
    WITH CHECK (true);

DROP POLICY IF EXISTS "authenticated_read_project_restrictives" ON viabilidade_graph.project_restrictives;
CREATE POLICY "authenticated_read_project_restrictives"
    ON viabilidade_graph.project_restrictives
    FOR SELECT
    TO authenticated
    USING (EXISTS (
        SELECT 1
        FROM viabilidade_graph.operadores o
        WHERE o.user_id = auth.uid()
          AND o.ativo
    ));

DROP POLICY IF EXISTS "service_role_full_access_project_restrictives" ON viabilidade_graph.project_restrictives;
CREATE POLICY "service_role_full_access_project_restrictives"
    ON viabilidade_graph.project_restrictives
    FOR ALL
    TO service_role
    USING (true)
    WITH CHECK (true);
