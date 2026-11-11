-- Migration 003: Hardening de RLS e isolamento da role anon (ADR-002)
-- Contexto: Fecha as permissões de escrita concedidas temporariamente na migration 002 à role `anon`.
-- Pré-requisito: A API FastAPI no Dokploy/Codespaces deve estar utilizando a chave `service_role`.

-- 1. Revogar permissões de escrita da role anon em todas as tabelas do schema viabilidade_graph
REVOKE INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA viabilidade_graph FROM anon;

-- 2. Garantir que a role anon mantenha apenas leitura estritamente necessária
-- strategic_vectors é dado público de referência para o planejamento Tocantins 2045:
GRANT USAGE ON SCHEMA viabilidade_graph TO anon, authenticated;
GRANT SELECT ON viabilidade_graph.strategic_vectors TO anon, authenticated;

-- Revogar SELECT de projects, graph_nodes e graph_edges para anon público (dados de projetos empresariais confidenciais)
REVOKE SELECT ON viabilidade_graph.projects FROM anon;
REVOKE SELECT ON viabilidade_graph.graph_nodes FROM anon;
REVOKE SELECT ON viabilidade_graph.graph_edges FROM anon;

-- 3. Assegurar privilégios totais para a service_role (usada pela API backend)
GRANT USAGE ON SCHEMA viabilidade_graph TO service_role;
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA viabilidade_graph TO service_role;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA viabilidade_graph TO service_role;

-- 4. Definir default privileges futuros para que novas tabelas pertençam à service_role sem escrita anon
ALTER DEFAULT PRIVILEGES IN SCHEMA viabilidade_graph
    REVOKE INSERT, UPDATE, DELETE ON TABLES FROM anon;

ALTER DEFAULT PRIVILEGES IN SCHEMA viabilidade_graph
    GRANT ALL PRIVILEGES ON TABLES TO service_role;

-- 5. Hardening de Políticas RLS explícitas
ALTER TABLE viabilidade_graph.projects ENABLE ROW LEVEL SECURITY;
ALTER TABLE viabilidade_graph.graph_nodes ENABLE ROW LEVEL SECURITY;
ALTER TABLE viabilidade_graph.graph_edges ENABLE ROW LEVEL SECURITY;
ALTER TABLE viabilidade_graph.strategic_vectors ENABLE ROW LEVEL SECURITY;

-- Limpar policies permissivas legadas
DROP POLICY IF EXISTS "anon_read_projects" ON viabilidade_graph.projects;
DROP POLICY IF EXISTS "anon_write_projects" ON viabilidade_graph.projects;
DROP POLICY IF EXISTS "allow_anon_all" ON viabilidade_graph.projects;

DROP POLICY IF EXISTS "anon_write_graph_nodes" ON viabilidade_graph.graph_nodes;
DROP POLICY IF EXISTS "allow_anon_all" ON viabilidade_graph.graph_nodes;

DROP POLICY IF EXISTS "anon_write_graph_edges" ON viabilidade_graph.graph_edges;
DROP POLICY IF EXISTS "allow_anon_all" ON viabilidade_graph.graph_edges;

DROP POLICY IF EXISTS "allow_public_read_strategic_vectors" ON viabilidade_graph.strategic_vectors;

-- Permitir acesso total via service_role
CREATE POLICY "service_role_full_access_projects"
    ON viabilidade_graph.projects
    FOR ALL
    TO service_role
    USING (true)
    WITH CHECK (true);

CREATE POLICY "service_role_full_access_graph_nodes"
    ON viabilidade_graph.graph_nodes
    FOR ALL
    TO service_role
    USING (true)
    WITH CHECK (true);

CREATE POLICY "service_role_full_access_graph_edges"
    ON viabilidade_graph.graph_edges
    FOR ALL
    TO service_role
    USING (true)
    WITH CHECK (true);

-- Leitura de vetores estratégicos aberta para anon e authenticated
CREATE POLICY "allow_public_read_strategic_vectors"
    ON viabilidade_graph.strategic_vectors
    FOR SELECT
    TO anon, authenticated, service_role
    USING (true);

