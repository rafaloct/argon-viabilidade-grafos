-- Migration: 014_project_operadores_posse_rls.sql
-- FIX-CONF-03 (AUD-CONF-03): posse explícita por projeto e isolamento de
-- PII/financeiro no RLS — encerra a leitura cross-tenant da role
-- `authenticated` nas tabelas de dossiê sensível.
--
-- Problema (docs/audit/AUDITORIA-CONFIDENCIALIDADE-2026-11-22.md §AUD-CONF-03):
-- as policies `authenticated_read_*` das 5 tabelas de PII/financeiro
-- (project_debts_scr, project_restrictives, project_capital_structure,
-- project_participants, project_economic_group) eram `USING (true)` —
-- qualquer JWT authenticated lia CPF, telefone, dados bancários, saldo SCR,
-- rating e árvore societária de TODOS os projetos.
--
-- Modelo de posse adotado: tabela de membership
-- `viabilidade_graph.project_operadores` (projeto ↔ operador), escrita
-- exclusiva do backend via `service_role` — o agente nunca concede posse a
-- si mesmo. As 5 policies passam a exigir membership via
-- `viabilidade_graph.is_project_member(project_id)` (SECURITY DEFINER).
-- A supervisão/gestão continua enxergando tudo pela API (service_role) —
-- a policy `authenticated` é a defesa de profundidade para acesso PostgREST
-- direto com JWT de usuário.
--
-- Interim vs. final: as migrations 012/013 foram corrigidas para o gate
-- mínimo recomendado pela auditoria (EXISTS operador ativo). Esta migration
-- substitui esse gate pela posse por projeto. Bancos que já aplicaram as
-- 012/013 originais convergem ao mesmo estado final ao rodar esta migration.
--
-- ATENÇÃO (AUD-CONF-07): `ALTER DEFAULT PRIVILEGES` da migration 002
-- auto-concede DML a `anon`/`authenticated` em tabelas novas — por isso os
-- REVOKEs abaixo são explícitos.

-- 1. Posse explícita: projeto ↔ operador da equipe de apoio -------------------
CREATE TABLE IF NOT EXISTS viabilidade_graph.project_operadores (
    project_id  UUID NOT NULL REFERENCES viabilidade_graph.projects(id)   ON DELETE CASCADE,
    operador_id UUID NOT NULL REFERENCES viabilidade_graph.operadores(id) ON DELETE CASCADE,
    papel_no_projeto TEXT NOT NULL DEFAULT 'responsavel'
        CHECK (papel_no_projeto IN ('responsavel', 'apoiador')),
    granted_by  TEXT,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (project_id, operador_id)
);

CREATE INDEX IF NOT EXISTS idx_project_operadores_operador
    ON viabilidade_graph.project_operadores (operador_id);

-- Grants: membership NÃO é autoatribuível — escrita só via service_role.
REVOKE ALL ON viabilidade_graph.project_operadores FROM anon;
REVOKE INSERT, UPDATE, DELETE ON viabilidade_graph.project_operadores FROM authenticated;
GRANT SELECT ON viabilidade_graph.project_operadores TO authenticated;
GRANT ALL PRIVILEGES ON viabilidade_graph.project_operadores TO service_role;

ALTER TABLE viabilidade_graph.project_operadores ENABLE ROW LEVEL SECURITY;

-- O operador enxerga apenas as próprias linhas de membership (transparência
-- de posse); leitura de memberships alheias permanece exclusiva de service_role.
DROP POLICY IF EXISTS "authenticated_read_own_membership" ON viabilidade_graph.project_operadores;
CREATE POLICY "authenticated_read_own_membership"
    ON viabilidade_graph.project_operadores
    FOR SELECT
    TO authenticated
    USING (EXISTS (
        SELECT 1
        FROM viabilidade_graph.operadores o
        WHERE o.id = project_operadores.operador_id
          AND o.user_id = auth.uid()
          AND o.ativo
    ));

DROP POLICY IF EXISTS "service_role_full_access_project_operadores" ON viabilidade_graph.project_operadores;
CREATE POLICY "service_role_full_access_project_operadores"
    ON viabilidade_graph.project_operadores
    FOR ALL
    TO service_role
    USING (true)
    WITH CHECK (true);

-- 2. Função de posse (SECURITY DEFINER: lê membership/operadores como dono,
--    evitando recursão de RLS e exigência de GRANT nas tabelas consultadas) --
CREATE OR REPLACE FUNCTION viabilidade_graph.is_project_member(p_project_id uuid)
RETURNS boolean
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = viabilidade_graph, pg_temp
AS $$
    SELECT EXISTS (
        SELECT 1
        FROM viabilidade_graph.project_operadores po
        JOIN viabilidade_graph.operadores o ON o.id = po.operador_id
        WHERE po.project_id = p_project_id
          AND o.user_id = auth.uid()
          AND o.ativo
    );
$$;

REVOKE ALL ON FUNCTION viabilidade_graph.is_project_member(uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION viabilidade_graph.is_project_member(uuid)
    TO authenticated, service_role;

-- 3. Isolamento por projeto nas 5 tabelas de PII/financeiro -------------------
-- anon nunca lê PII/financeiro: revoga qualquer grant herdado dos default
-- privileges da migration 002 (defesa em profundidade — o RLS já negava).
REVOKE SELECT, INSERT, UPDATE, DELETE
    ON viabilidade_graph.project_debts_scr,
       viabilidade_graph.project_restrictives,
       viabilidade_graph.project_capital_structure,
       viabilidade_graph.project_participants,
       viabilidade_graph.project_economic_group
    FROM anon;

DROP POLICY IF EXISTS "authenticated_read_project_debts_scr" ON viabilidade_graph.project_debts_scr;
CREATE POLICY "authenticated_read_project_debts_scr"
    ON viabilidade_graph.project_debts_scr
    FOR SELECT
    TO authenticated
    USING (viabilidade_graph.is_project_member(project_id));

DROP POLICY IF EXISTS "authenticated_read_project_restrictives" ON viabilidade_graph.project_restrictives;
CREATE POLICY "authenticated_read_project_restrictives"
    ON viabilidade_graph.project_restrictives
    FOR SELECT
    TO authenticated
    USING (viabilidade_graph.is_project_member(project_id));

DROP POLICY IF EXISTS "authenticated_read_project_capital_structure" ON viabilidade_graph.project_capital_structure;
CREATE POLICY "authenticated_read_project_capital_structure"
    ON viabilidade_graph.project_capital_structure
    FOR SELECT
    TO authenticated
    USING (viabilidade_graph.is_project_member(project_id));

DROP POLICY IF EXISTS "authenticated_read_project_participants" ON viabilidade_graph.project_participants;
CREATE POLICY "authenticated_read_project_participants"
    ON viabilidade_graph.project_participants
    FOR SELECT
    TO authenticated
    USING (viabilidade_graph.is_project_member(project_id));

DROP POLICY IF EXISTS "authenticated_read_project_economic_group" ON viabilidade_graph.project_economic_group;
CREATE POLICY "authenticated_read_project_economic_group"
    ON viabilidade_graph.project_economic_group
    FOR SELECT
    TO authenticated
    USING (viabilidade_graph.is_project_member(project_id));

-- Estado final esperado:
--   * anon → zero acesso às 5 tabelas PII/financeiro e à membership;
--   * authenticated → lê somente projetos onde possui membership ativa
--     (e as próprias linhas de membership);
--   * service_role → acesso pleno (backend FastAPI, trilha de gestão);
--   * projects/graph_nodes/graph_edges permanecem deny-all para
--     anon+authenticated (mais estrito que o pedido — o painel do processo
--     e o dossiê seguem servidos pela API com service_role).
