-- Reverte a 019 ao estado de policies observado em produção em 2026-12-25.
-- ATENÇÃO: reabre a autopromoção a admin. Usar só se a equipe perder acesso.
-- Fora de supabase/migrations de propósito: nunca é aplicado em sequência.
BEGIN;

DROP POLICY IF EXISTS operadores_le_propria_linha ON viabilidade_graph.operadores;
DROP POLICY IF EXISTS operadores_service_role ON viabilidade_graph.operadores;
DROP POLICY IF EXISTS processos_equipe ON viabilidade_graph.processos;
DROP POLICY IF EXISTS processos_service_role ON viabilidade_graph.processos;
DROP POLICY IF EXISTS proc_mov_equipe ON viabilidade_graph.processo_movimentacoes;
DROP POLICY IF EXISTS proc_mov_service_role ON viabilidade_graph.processo_movimentacoes;
DROP POLICY IF EXISTS proc_anexos_le ON viabilidade_graph.processo_anexos;
DROP POLICY IF EXISTS proc_anexos_insere ON viabilidade_graph.processo_anexos;
DROP POLICY IF EXISTS proc_anexos_atualiza ON viabilidade_graph.processo_anexos;
DROP POLICY IF EXISTS proc_anexos_remove ON viabilidade_graph.processo_anexos;
DROP POLICY IF EXISTS proc_anexos_service_role ON viabilidade_graph.processo_anexos;
DROP POLICY IF EXISTS anexos_service_role ON storage.objects;
DROP POLICY IF EXISTS anexos_leitura ON storage.objects;
DROP POLICY IF EXISTS anexos_escrita ON storage.objects;
DROP POLICY IF EXISTS anexos_update ON storage.objects;
DROP POLICY IF EXISTS anexos_delete ON storage.objects;

GRANT SELECT, INSERT, UPDATE, DELETE
  ON viabilidade_graph.operadores,
     viabilidade_graph.processos,
     viabilidade_graph.processo_movimentacoes,
     viabilidade_graph.processo_anexos
  TO authenticated;

-- anon não é devolvido: nenhum fluxo legítimo o usa nessas tabelas.
CREATE POLICY operadores_api ON viabilidade_graph.operadores
  FOR ALL TO authenticated, service_role USING (true) WITH CHECK (true);
CREATE POLICY processos_api ON viabilidade_graph.processos
  FOR ALL TO authenticated, service_role USING (true) WITH CHECK (true);
CREATE POLICY proc_mov_api ON viabilidade_graph.processo_movimentacoes
  FOR ALL TO authenticated, service_role USING (true) WITH CHECK (true);
CREATE POLICY proc_anexos_api ON viabilidade_graph.processo_anexos
  FOR ALL TO authenticated, service_role USING (true) WITH CHECK (true);

CREATE POLICY anexos_leitura ON storage.objects
  FOR SELECT TO authenticated, service_role USING (bucket_id = 'processos-anexos');
CREATE POLICY anexos_escrita ON storage.objects
  FOR INSERT TO authenticated, service_role WITH CHECK (bucket_id = 'processos-anexos');
CREATE POLICY anexos_update ON storage.objects
  FOR UPDATE TO authenticated, service_role
  USING (bucket_id = 'processos-anexos') WITH CHECK (bucket_id = 'processos-anexos');
CREATE POLICY anexos_delete ON storage.objects
  FOR DELETE TO authenticated, service_role USING (bucket_id = 'processos-anexos');

DROP FUNCTION IF EXISTS viabilidade_graph.nivel_operador();
COMMIT;
