-- Migration: 001_viabilidade_graph.sql
-- Esquema em Grafo de Propriedades para Projetos de Viabilidade e Fomento (Compatível com PostgreSQL 17 / Supabase)

CREATE SCHEMA IF NOT EXISTS viabilidade_graph;

CREATE TABLE IF NOT EXISTS viabilidade_graph.projects (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    cnpj_cpf TEXT,
    razao_social TEXT NOT NULL,
    municipio TEXT NOT NULL,
    uf CHAR(2) NOT NULL DEFAULT 'TO',
    setor TEXT NOT NULL,
    porte_enquadrado TEXT,
    fundo_competente TEXT,
    mvps_inputs JSONB NOT NULL DEFAULT '{}'::jsonb,
    calculated_kpis JSONB NOT NULL DEFAULT '{}'::jsonb,
    missing_human_nodes JSONB NOT NULL DEFAULT '[]'::jsonb,
    status TEXT NOT NULL DEFAULT 'DRAFT',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS viabilidade_graph.graph_nodes (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id UUID NOT NULL REFERENCES viabilidade_graph.projects(id) ON DELETE CASCADE,
    node_key TEXT NOT NULL,
    node_type TEXT NOT NULL CHECK (node_type IN ('INPUT_ROOT', 'INTERMEDIATE', 'TERMINAL_KPI', 'LEGAL_RULE', 'DOCUMENT_REQ')),
    formula_expr TEXT,
    node_value JSONB NOT NULL,
    UNIQUE (project_id, node_key)
);

CREATE TABLE IF NOT EXISTS viabilidade_graph.graph_edges (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id UUID NOT NULL REFERENCES viabilidade_graph.projects(id) ON DELETE CASCADE,
    source_node_key TEXT NOT NULL,
    target_node_key TEXT NOT NULL,
    edge_relation TEXT NOT NULL DEFAULT 'FEEDS_INTO',
    UNIQUE (project_id, source_node_key, target_node_key)
);

ALTER TABLE viabilidade_graph.projects ENABLE ROW LEVEL SECURITY;
ALTER TABLE viabilidade_graph.graph_nodes ENABLE ROW LEVEL SECURITY;
ALTER TABLE viabilidade_graph.graph_edges ENABLE ROW LEVEL SECURITY;
