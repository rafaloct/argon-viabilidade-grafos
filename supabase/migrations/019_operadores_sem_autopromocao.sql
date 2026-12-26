-- Migration: 019_operadores_sem_autopromocao.sql
-- Fecha a autopromoção de papel e o acesso a processos por conta sem vínculo (#112).
--
-- Problema, reproduzido em Postgres 16 com as migrations 001–018 aplicadas:
--   * `operadores_api` (006) era FOR ALL TO authenticated USING (true): qualquer
--     conta do Supabase Auth inseria a própria linha com papel 'admin' via
--     PostgREST e passava em todo `require_role` da API;
--   * `processos_api`, `proc_mov_api`, `proc_anexos_api` e as policies do bucket
--     `processos-anexos` também eram USING (true) para authenticated.
-- Com cadastro aberto no Supabase Auth, "authenticated" não significa "equipe".
--
-- Modelo: `nivel_operador()` devolve o nível do operador ATIVO dono do JWT
-- (0 = sem vínculo). Os níveis espelham `ROLE_LEVEL` e os `require_role` das
-- rotas /processos, porque a API acessa essas tabelas com o JWT do operador.
-- O cadastro de operadores passa a ser só via service_role.
--
-- Independe das migrations 011–018 e converge se a 015 já tiver sido aplicada.

CREATE OR REPLACE FUNCTION viabilidade_graph.nivel_operador()
RETURNS integer
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = viabilidade_graph, pg_temp
AS $$
    SELECT COALESCE((
        SELECT CASE o.papel
                 WHEN 'leitor' THEN 1
                 WHEN 'operador' THEN 2
                 WHEN 'supervisor' THEN 3
                 WHEN 'admin' THEN 4
                 ELSE 0
               END
        FROM viabilidade_graph.operadores o
        WHERE o.user_id = auth.uid()
          AND o.ativo
    ), 0);
$$;

REVOKE ALL ON FUNCTION viabilidade_graph.nivel_operador() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION viabilidade_graph.nivel_operador() TO authenticated, service_role;

-- 1. operadores: cada um lê só a própria linha; ninguém escreve com JWT -------
DROP POLICY IF EXISTS operadores_read_anon ON viabilidade_graph.operadores;
DROP POLICY IF EXISTS operadores_api ON viabilidade_graph.operadores;
DROP POLICY IF EXISTS operadores_le_propria_linha ON viabilidade_graph.operadores;
DROP POLICY IF EXISTS operadores_service_role ON viabilidade_graph.operadores;
CREATE POLICY operadores_le_propria_linha ON viabilidade_graph.operadores
  FOR SELECT TO authenticated USING (user_id = auth.uid());
CREATE POLICY operadores_service_role ON viabilidade_graph.operadores
  FOR ALL TO service_role USING (true) WITH CHECK (true);

REVOKE ALL ON viabilidade_graph.operadores FROM anon, authenticated;
GRANT SELECT ON viabilidade_graph.operadores TO authenticated;

-- 2. processos, movimentações e anexos: exige operador ativo -------------------
REVOKE ALL
  ON viabilidade_graph.processos,
     viabilidade_graph.processo_movimentacoes,
     viabilidade_graph.processo_anexos
  FROM anon, authenticated;
-- Sem DELETE em processos; a linha do tempo só recebe inserção.
GRANT SELECT, INSERT, UPDATE ON viabilidade_graph.processos TO authenticated;
GRANT SELECT, INSERT ON viabilidade_graph.processo_movimentacoes TO authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON viabilidade_graph.processo_anexos TO authenticated;

DROP POLICY IF EXISTS processos_api ON viabilidade_graph.processos;
DROP POLICY IF EXISTS processos_service_role ON viabilidade_graph.processos;
DROP POLICY IF EXISTS processos_equipe ON viabilidade_graph.processos;
CREATE POLICY processos_service_role ON viabilidade_graph.processos
  FOR ALL TO service_role USING (true) WITH CHECK (true);
-- Leitor também abre, assume e devolve processo pela API.
CREATE POLICY processos_equipe ON viabilidade_graph.processos
  FOR ALL TO authenticated
  USING ((SELECT viabilidade_graph.nivel_operador()) >= 1)
  WITH CHECK ((SELECT viabilidade_graph.nivel_operador()) >= 1);

DROP POLICY IF EXISTS proc_mov_api ON viabilidade_graph.processo_movimentacoes;
DROP POLICY IF EXISTS proc_mov_service_role ON viabilidade_graph.processo_movimentacoes;
DROP POLICY IF EXISTS proc_mov_equipe ON viabilidade_graph.processo_movimentacoes;
CREATE POLICY proc_mov_service_role ON viabilidade_graph.processo_movimentacoes
  FOR ALL TO service_role USING (true) WITH CHECK (true);
CREATE POLICY proc_mov_equipe ON viabilidade_graph.processo_movimentacoes
  FOR ALL TO authenticated
  USING ((SELECT viabilidade_graph.nivel_operador()) >= 1)
  WITH CHECK ((SELECT viabilidade_graph.nivel_operador()) >= 1);

DROP POLICY IF EXISTS proc_anexos_api ON viabilidade_graph.processo_anexos;
DROP POLICY IF EXISTS proc_anexos_service_role ON viabilidade_graph.processo_anexos;
DROP POLICY IF EXISTS proc_anexos_le ON viabilidade_graph.processo_anexos;
DROP POLICY IF EXISTS proc_anexos_insere ON viabilidade_graph.processo_anexos;
DROP POLICY IF EXISTS proc_anexos_atualiza ON viabilidade_graph.processo_anexos;
DROP POLICY IF EXISTS proc_anexos_remove ON viabilidade_graph.processo_anexos;
CREATE POLICY proc_anexos_service_role ON viabilidade_graph.processo_anexos
  FOR ALL TO service_role USING (true) WITH CHECK (true);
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

-- 3. Arquivos no bucket privado: mesma régua ----------------------------------
DROP POLICY IF EXISTS anexos_leitura ON storage.objects;
DROP POLICY IF EXISTS anexos_escrita ON storage.objects;
DROP POLICY IF EXISTS anexos_update ON storage.objects;
DROP POLICY IF EXISTS anexos_delete ON storage.objects;
DROP POLICY IF EXISTS anexos_service_role ON storage.objects;
CREATE POLICY anexos_service_role ON storage.objects
  FOR ALL TO service_role
  USING (bucket_id = 'processos-anexos') WITH CHECK (bucket_id = 'processos-anexos');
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
