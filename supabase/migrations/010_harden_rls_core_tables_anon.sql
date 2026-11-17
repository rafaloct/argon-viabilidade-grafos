-- Migration: 010_harden_rls_core_tables_anon.sql
-- Hardening RLS das tabelas-core do grafo (ADR-002, gatilho atendido em
-- 2026-11-17): a chave service_role (sb_secret_*) ja estava configurada como
-- SUPABASE_SERVICE_ROLE_KEY nos apps Dokploy e o codigo (src/db.py,
-- src/auth.py, src/processos.py) ja a prefere — o bloqueio documentado no
-- ADR-002 ("sem service_role, endurecer quebraria a API") deixou de existir.
--
-- Estado encontrado no banco (diagnóstico via pooler sa-east-1):
--   * projects/graph_nodes/graph_edges estavam com relrowsecurity = FALSE e
--     policies "allow_all_*" (anon+authenticated+service_role, USING true)
--     inertes — ou seja, anon tinha CRUD total via GRANT de tabela.
--   * As policies "service_role_full_access_*" da migration 003_harden ja
--     existiam, mas o ENABLE ROW LEVEL SECURITY havia sido revertido.
--
-- Aplicada manualmente via pooler em 2026-11-17 (mesma sessão que trocou a
-- credencial literal do workflow n8n "Desenvolve TO — WhatsApp Inbound" de
-- anon JWT para sb_secret, preservando o round-trip human-in-the-loop).
-- Verificado: anon SELECT -> [] ; anon INSERT -> 401 42501 ;
-- service_role CRUD pleno; strategic_vectors segue leitura pública.

ALTER TABLE viabilidade_graph.projects ENABLE ROW LEVEL SECURITY;
ALTER TABLE viabilidade_graph.graph_nodes ENABLE ROW LEVEL SECURITY;
ALTER TABLE viabilidade_graph.graph_edges ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "allow_all_projects" ON viabilidade_graph.projects;
DROP POLICY IF EXISTS "allow_all_graph_nodes" ON viabilidade_graph.graph_nodes;
DROP POLICY IF EXISTS "allow_all_graph_edges" ON viabilidade_graph.graph_edges;

-- Defesa em profundidade: revoga escrita de anon/authenticated nas tabelas-core.
-- SELECT permanece concedido, mas sem policy RLS o resultado é conjunto vazio.
REVOKE INSERT, UPDATE, DELETE, TRUNCATE
  ON viabilidade_graph.projects,
     viabilidade_graph.graph_nodes,
     viabilidade_graph.graph_edges
  FROM anon, authenticated;

-- Estado final esperado: RLS ON nas 8 tabelas de viabilidade_graph;
-- policies restantes nas tabelas-core = somente service_role_full_access_*;
-- strategic_vectors mantém leitura pública (anon/authenticated/service_role);
-- processos*/operadores seguem o modelo da migration 006
-- (authenticated + service_role; operadores_read_anon apenas SELECT).
--
-- ATENÇÃO para migrations futuras: 003_fco_crud_hybrid_storage.sql e
-- 003_proposals_oficina.sql (ainda não aplicadas) concedem DML a anon sem
-- ENABLE ROW LEVEL SECURITY — se forem aplicadas, revisar os GRANTs antes.
-- Os schemas fco_core/fco_core_staging já negam anon por ausência de GRANT.
</content>
</invoke>','file_path'" type="string"<|sep|>C:\Users\Usuario\Downloads\planilha_auto\argon-wt-develop\supabase\migrations\010_harden_rls_core_tables_anon.sql