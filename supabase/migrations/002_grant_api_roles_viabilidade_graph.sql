-- Migration 002: grants de tabela para as roles da API (PostgREST).
-- As policies RLS de 001 já existem; sem GRANT de tabela o PostgREST
-- retornava "permission denied for table ..." (erro 42501).
-- Aplicada em produção via supabase-mcp-server (apply_migration) em 2026-…;
-- este arquivo é o registro versionado da mesma alteração.

GRANT USAGE ON SCHEMA viabilidade_graph TO anon, authenticated, service_role;

GRANT SELECT, INSERT, UPDATE, DELETE
  ON ALL TABLES IN SCHEMA viabilidade_graph
  TO anon, authenticated, service_role;

ALTER DEFAULT PRIVILEGES IN SCHEMA viabilidade_graph
  GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES
  TO anon, authenticated, service_role;
