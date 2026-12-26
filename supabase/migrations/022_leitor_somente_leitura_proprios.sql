-- Migration: 022_leitor_somente_leitura_proprios.sql
-- Leitor (nivel 1) consulta somente os proprios processos/documentos.
-- Nao cria, nao assume, nao devolve e nao ve a fila nem processos de
-- terceiros. Operador (nivel 2) mantem fila + proprios e as movimentacoes;
-- supervisor/admin (nivel >= 3) mantem acesso de gestao via sou_responsavel().
-- Exige 019 (nivel_operador) e 021 (sou_responsavel/acesso por projeto).

BEGIN;

-- processos: leitura recortada; escrita somente operador+
DROP POLICY IF EXISTS processos_fila_ou_meus ON viabilidade_graph.processos;
DROP POLICY IF EXISTS processos_equipe ON viabilidade_graph.processos;
DROP POLICY IF EXISTS processos_le_fila_ou_meus ON viabilidade_graph.processos;
DROP POLICY IF EXISTS processos_insere_operador ON viabilidade_graph.processos;
DROP POLICY IF EXISTS processos_atualiza_operador ON viabilidade_graph.processos;

CREATE POLICY processos_le_fila_ou_meus ON viabilidade_graph.processos
  FOR SELECT TO authenticated
  USING (
    (SELECT viabilidade_graph.nivel_operador()) >= 1
    AND (
      viabilidade_graph.sou_responsavel(coalesce(responsavel, ''))
      OR ((SELECT viabilidade_graph.nivel_operador()) >= 2 AND responsavel IS NULL)
    )
  );

CREATE POLICY processos_insere_operador ON viabilidade_graph.processos
  FOR INSERT TO authenticated
  WITH CHECK (
    (SELECT viabilidade_graph.nivel_operador()) >= 2
    AND (responsavel IS NULL OR viabilidade_graph.sou_responsavel(responsavel))
  );

CREATE POLICY processos_atualiza_operador ON viabilidade_graph.processos
  FOR UPDATE TO authenticated
  USING (
    (SELECT viabilidade_graph.nivel_operador()) >= 2
    AND (responsavel IS NULL OR viabilidade_graph.sou_responsavel(responsavel))
  )
  WITH CHECK (
    (SELECT viabilidade_graph.nivel_operador()) >= 2
    AND (responsavel IS NULL OR viabilidade_graph.sou_responsavel(responsavel))
  );

-- movimentacoes: leitura herda o recorte de processos; escrita operador+
DROP POLICY IF EXISTS proc_mov_do_processo ON viabilidade_graph.processo_movimentacoes;
DROP POLICY IF EXISTS proc_mov_equipe ON viabilidade_graph.processo_movimentacoes;
DROP POLICY IF EXISTS proc_mov_le_do_processo ON viabilidade_graph.processo_movimentacoes;
DROP POLICY IF EXISTS proc_mov_insere_operador ON viabilidade_graph.processo_movimentacoes;

CREATE POLICY proc_mov_le_do_processo ON viabilidade_graph.processo_movimentacoes
  FOR SELECT TO authenticated
  USING (EXISTS (SELECT 1 FROM viabilidade_graph.processos p WHERE p.id = processo_id));

CREATE POLICY proc_mov_insere_operador ON viabilidade_graph.processo_movimentacoes
  FOR INSERT TO authenticated
  WITH CHECK (
    (SELECT viabilidade_graph.nivel_operador()) >= 2
    AND EXISTS (SELECT 1 FROM viabilidade_graph.processos p WHERE p.id = processo_id)
  );

-- anexos (metadados): leitura somente do responsavel/gestao; escrita operador+
DROP POLICY IF EXISTS proc_anexos_le ON viabilidade_graph.processo_anexos;
DROP POLICY IF EXISTS proc_anexos_insere ON viabilidade_graph.processo_anexos;
DROP POLICY IF EXISTS proc_anexos_atualiza ON viabilidade_graph.processo_anexos;
DROP POLICY IF EXISTS proc_anexos_remove ON viabilidade_graph.processo_anexos;

CREATE POLICY proc_anexos_le ON viabilidade_graph.processo_anexos
  FOR SELECT TO authenticated
  USING (
    (SELECT viabilidade_graph.nivel_operador()) >= 1
    AND EXISTS (
      SELECT 1 FROM viabilidade_graph.processos p
      WHERE p.id = processo_id
        AND viabilidade_graph.sou_responsavel(coalesce(p.responsavel, ''))
    )
  );

CREATE POLICY proc_anexos_insere ON viabilidade_graph.processo_anexos
  FOR INSERT TO authenticated
  WITH CHECK (
    (SELECT viabilidade_graph.nivel_operador()) >= 2
    AND EXISTS (
      SELECT 1 FROM viabilidade_graph.processos p
      WHERE p.id = processo_id
        AND viabilidade_graph.sou_responsavel(coalesce(p.responsavel, ''))
    )
  );

CREATE POLICY proc_anexos_atualiza ON viabilidade_graph.processo_anexos
  FOR UPDATE TO authenticated
  USING (
    (SELECT viabilidade_graph.nivel_operador()) >= 2
    AND EXISTS (
      SELECT 1 FROM viabilidade_graph.processos p
      WHERE p.id = processo_id
        AND viabilidade_graph.sou_responsavel(coalesce(p.responsavel, ''))
    )
  )
  WITH CHECK (
    (SELECT viabilidade_graph.nivel_operador()) >= 2
    AND EXISTS (
      SELECT 1 FROM viabilidade_graph.processos p
      WHERE p.id = processo_id
        AND viabilidade_graph.sou_responsavel(coalesce(p.responsavel, ''))
    )
  );

CREATE POLICY proc_anexos_remove ON viabilidade_graph.processo_anexos
  FOR DELETE TO authenticated
  USING ((SELECT viabilidade_graph.nivel_operador()) >= 3);

-- arquivos do bucket: mesma regua (caminho comeca pelo id do processo)
DROP POLICY IF EXISTS anexos_leitura ON storage.objects;
DROP POLICY IF EXISTS anexos_escrita ON storage.objects;
DROP POLICY IF EXISTS anexos_update ON storage.objects;
DROP POLICY IF EXISTS anexos_delete ON storage.objects;

CREATE POLICY anexos_leitura ON storage.objects
  FOR SELECT TO authenticated
  USING (
    bucket_id = 'processos-anexos'
    AND (SELECT viabilidade_graph.nivel_operador()) >= 1
    AND EXISTS (
      SELECT 1 FROM viabilidade_graph.processos p
      WHERE p.id::text = split_part(name, '/', 1)
        AND viabilidade_graph.sou_responsavel(coalesce(p.responsavel, ''))
    )
  );

CREATE POLICY anexos_escrita ON storage.objects
  FOR INSERT TO authenticated
  WITH CHECK (
    bucket_id = 'processos-anexos'
    AND (SELECT viabilidade_graph.nivel_operador()) >= 2
    AND EXISTS (
      SELECT 1 FROM viabilidade_graph.processos p
      WHERE p.id::text = split_part(name, '/', 1)
        AND viabilidade_graph.sou_responsavel(coalesce(p.responsavel, ''))
    )
  );

CREATE POLICY anexos_update ON storage.objects
  FOR UPDATE TO authenticated
  USING (
    bucket_id = 'processos-anexos'
    AND (SELECT viabilidade_graph.nivel_operador()) >= 2
    AND EXISTS (
      SELECT 1 FROM viabilidade_graph.processos p
      WHERE p.id::text = split_part(name, '/', 1)
        AND viabilidade_graph.sou_responsavel(coalesce(p.responsavel, ''))
    )
  )
  WITH CHECK (
    bucket_id = 'processos-anexos'
    AND (SELECT viabilidade_graph.nivel_operador()) >= 2
    AND EXISTS (
      SELECT 1 FROM viabilidade_graph.processos p
      WHERE p.id::text = split_part(name, '/', 1)
        AND viabilidade_graph.sou_responsavel(coalesce(p.responsavel, ''))
    )
  );

CREATE POLICY anexos_delete ON storage.objects
  FOR DELETE TO authenticated
  USING (
    bucket_id = 'processos-anexos'
    AND (SELECT viabilidade_graph.nivel_operador()) >= 3
  );

COMMIT;
