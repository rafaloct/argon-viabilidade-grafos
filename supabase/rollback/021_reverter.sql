-- Reverte a 021 às policies da 019. Mantém `project_operadores` (nada é apagado).
BEGIN;
DROP POLICY IF EXISTS projects_le_por_acesso ON viabilidade_graph.projects;
DROP POLICY IF EXISTS projects_checklist_por_acesso ON viabilidade_graph.projects;
REVOKE UPDATE (documentacao_status) ON viabilidade_graph.projects FROM authenticated;
DROP POLICY IF EXISTS processos_fila_ou_meus ON viabilidade_graph.processos;
DROP POLICY IF EXISTS proc_mov_do_processo ON viabilidade_graph.processo_movimentacoes;
DROP POLICY IF EXISTS proc_anexos_do_responsavel ON viabilidade_graph.processo_anexos;
DROP POLICY IF EXISTS anexos_do_responsavel ON storage.objects;
CREATE POLICY processos_equipe ON viabilidade_graph.processos
  FOR ALL TO authenticated
  USING ((SELECT viabilidade_graph.nivel_operador()) >= 1)
  WITH CHECK ((SELECT viabilidade_graph.nivel_operador()) >= 1);
CREATE POLICY proc_mov_equipe ON viabilidade_graph.processo_movimentacoes
  FOR ALL TO authenticated
  USING ((SELECT viabilidade_graph.nivel_operador()) >= 1)
  WITH CHECK ((SELECT viabilidade_graph.nivel_operador()) >= 1);
DROP FUNCTION IF EXISTS viabilidade_graph.acesso_projeto(uuid);
DROP FUNCTION IF EXISTS viabilidade_graph.sou_responsavel(text);
DROP INDEX IF EXISTS viabilidade_graph.operadores_nome_ativo_unico;
COMMIT;
