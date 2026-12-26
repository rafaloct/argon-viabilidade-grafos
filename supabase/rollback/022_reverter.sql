-- Reverte a 022 as policies da 021/019 (leitor volta a fila e a movimentar).
BEGIN;
DROP POLICY IF EXISTS processos_le_fila_ou_meus ON viabilidade_graph.processos;
DROP POLICY IF EXISTS processos_insere_operador ON viabilidade_graph.processos;
DROP POLICY IF EXISTS processos_atualiza_operador ON viabilidade_graph.processos;
CREATE POLICY processos_fila_ou_meus ON viabilidade_graph.processos
  FOR ALL TO authenticated
  USING ((SELECT viabilidade_graph.nivel_operador()) >= 1
         AND (responsavel IS NULL OR viabilidade_graph.sou_responsavel(responsavel)))
  WITH CHECK ((SELECT viabilidade_graph.nivel_operador()) >= 1
         AND (responsavel IS NULL OR viabilidade_graph.sou_responsavel(responsavel)));

DROP POLICY IF EXISTS proc_mov_le_do_processo ON viabilidade_graph.processo_movimentacoes;
DROP POLICY IF EXISTS proc_mov_insere_operador ON viabilidade_graph.processo_movimentacoes;
CREATE POLICY proc_mov_do_processo ON viabilidade_graph.processo_movimentacoes
  FOR ALL TO authenticated
  USING (EXISTS (SELECT 1 FROM viabilidade_graph.processos p WHERE p.id = processo_id))
  WITH CHECK (EXISTS (SELECT 1 FROM viabilidade_graph.processos p WHERE p.id = processo_id));

DROP POLICY IF EXISTS proc_anexos_le ON viabilidade_graph.processo_anexos;
DROP POLICY IF EXISTS proc_anexos_insere ON viabilidade_graph.processo_anexos;
DROP POLICY IF EXISTS proc_anexos_atualiza ON viabilidade_graph.processo_anexos;
DROP POLICY IF EXISTS proc_anexos_remove ON viabilidade_graph.processo_anexos;
CREATE POLICY proc_anexos_le ON viabilidade_graph.processo_anexos
  FOR SELECT TO authenticated USING ((SELECT viabilidade_graph.nivel_operador()) >= 1);
CREATE POLICY proc_anexos_insere ON viabilidade_graph.processo_anexos
  FOR INSERT TO authenticated WITH CHECK ((SELECT viabilidade_graph.nivel_operador()) >= 2);
CREATE POLICY proc_anexos_atualiza ON viabilidade_graph.processo_anexos
  FOR UPDATE TO authenticated
  USING ((SELECT viabilidade_graph.nivel_operador()) >= 2)
  WITH CHECK ((SELECT viabilidade_graph.nivel_operador()) >= 2);
CREATE POLICY proc_anexos_remove ON viabilidade_graph.processo_anexos
  FOR DELETE TO authenticated USING ((SELECT viabilidade_graph.nivel_operador()) >= 3);

DROP POLICY IF EXISTS anexos_leitura ON storage.objects;
DROP POLICY IF EXISTS anexos_escrita ON storage.objects;
DROP POLICY IF EXISTS anexos_update ON storage.objects;
DROP POLICY IF EXISTS anexos_delete ON storage.objects;
CREATE POLICY anexos_leitura ON storage.objects
  FOR SELECT TO authenticated
  USING (bucket_id = 'processos-anexos' AND (SELECT viabilidade_graph.nivel_operador()) >= 1);
CREATE POLICY anexos_escrita ON storage.objects
  FOR INSERT TO authenticated
  WITH CHECK (bucket_id = 'processos-anexos' AND (SELECT viabilidade_graph.nivel_operador()) >= 2);
CREATE POLICY anexos_update ON storage.objects
  FOR UPDATE TO authenticated
  USING (bucket_id = 'processos-anexos' AND (SELECT viabilidade_graph.nivel_operador()) >= 2)
  WITH CHECK (bucket_id = 'processos-anexos' AND (SELECT viabilidade_graph.nivel_operador()) >= 2);
CREATE POLICY anexos_delete ON storage.objects
  FOR DELETE TO authenticated
  USING (bucket_id = 'processos-anexos' AND (SELECT viabilidade_graph.nivel_operador()) >= 3);
COMMIT;
