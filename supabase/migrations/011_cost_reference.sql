-- Migration: 011_cost_reference.sql
-- DATA-1: Camada de ingestão de bases oficiais de custos (docs/vault/28_BASES_DADOS_CUSTOS_OFICIAIS.md)
-- Cria a tabela versionada viabilidade_graph.cost_reference com RLS habilitada
-- (leitura pública; escrita restrita a service_role) e índices por caso-base,
-- fonte, tabela e código IBGE do município.

CREATE SCHEMA IF NOT EXISTS viabilidade_graph;

CREATE TABLE IF NOT EXISTS viabilidade_graph.cost_reference (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    fonte TEXT NOT NULL,
    orgao TEXT NOT NULL,
    tabela TEXT NOT NULL,
    municipio_ibge TEXT NOT NULL,
    periodo TEXT NOT NULL,
    valor NUMERIC(18, 6) NOT NULL CHECK (valor > 0),
    url TEXT NOT NULL,
    fetched_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    hash CHAR(64) NOT NULL UNIQUE,
    caso_base TEXT NOT NULL DEFAULT 'transversal',
    fase TEXT NOT NULL DEFAULT 'fase_1' CHECK (fase IN ('fase_1', 'fase_2')),
    indicador TEXT NOT NULL DEFAULT '',
    unidade TEXT NOT NULL DEFAULT 'R$',
    versao INTEGER NOT NULL DEFAULT 1,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_cost_reference_fonte_tabela
    ON viabilidade_graph.cost_reference (fonte, tabela);

CREATE INDEX IF NOT EXISTS idx_cost_reference_municipio_periodo
    ON viabilidade_graph.cost_reference (municipio_ibge, periodo);

CREATE INDEX IF NOT EXISTS idx_cost_reference_caso_base
    ON viabilidade_graph.cost_reference (caso_base, fase);

GRANT USAGE ON SCHEMA viabilidade_graph TO anon, authenticated, service_role;
GRANT SELECT ON viabilidade_graph.cost_reference TO anon, authenticated;
GRANT ALL PRIVILEGES ON viabilidade_graph.cost_reference TO service_role;

ALTER TABLE viabilidade_graph.cost_reference ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "allow_public_read_cost_reference" ON viabilidade_graph.cost_reference;
CREATE POLICY "allow_public_read_cost_reference"
    ON viabilidade_graph.cost_reference
    FOR SELECT
    TO anon, authenticated, service_role
    USING (true);

DROP POLICY IF EXISTS "service_role_full_access_cost_reference" ON viabilidade_graph.cost_reference;
CREATE POLICY "service_role_full_access_cost_reference"
    ON viabilidade_graph.cost_reference
    FOR ALL
    TO service_role
    USING (true)
    WITH CHECK (true);
