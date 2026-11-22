-- Migration: 015_operadores_deny_anon.sql
-- FIX-CONF-05 (AUD-CONF-05): a tabela `operadores` (nome/e-mail/papel da
-- equipe de apoio) deixa de ser legível pela role `anon`.
--
-- Problema (docs/audit/AUDITORIA-CONFIDENCIALIDADE-2026-11-22.md §AUD-CONF-05):
-- a policy `operadores_read_anon` (migration 006) concedia SELECT a `anon`
-- `USING (true)` — qualquer cliente PostgREST com a chave anon pública
-- (exposta de propósito via /config/public) listava nome, e-mail e papel de
-- toda a equipe, sem sessão: enumeração para phishing direcionado e exposição
-- de papéis internos (admin/supervisor).
--
-- Correção (2 camadas, convergente para bancos que já aplicaram a 006
-- original — a 006 versionada já sai corrigida para fresh-install):
--   1. remove a policy que abria SELECT a `anon` (o RLS volta a negar);
--   2. revoga o GRANT de `anon` sobre a tabela (defesa em profundidade —
--      cobre também grants herdados dos default privileges da migration 002).
--
-- A consulta de papel do backend passou a usar `service_role`
-- (`db.get_service_role_client()` em src/auth.py); sem a chave privilegiada,
-- o JWT `authenticated` do próprio operador cobre a leitura da sua linha via
-- `operadores_api`. Nenhum consumidor legítimo usava `anon` nesta tabela.

DROP POLICY IF EXISTS operadores_read_anon ON viabilidade_graph.operadores;

REVOKE SELECT, INSERT, UPDATE, DELETE
    ON viabilidade_graph.operadores
    FROM anon;

-- Estado final esperado:
--   * anon → zero acesso a operadores (sem grant e sem policy);
--   * authenticated → acesso pleno via `operadores_api` (equipe de apoio —
--     o papel fino leitor/operador/supervisor/admin é aplicado na API);
--   * service_role → acesso pleno (consulta de papel do backend, gestão).
