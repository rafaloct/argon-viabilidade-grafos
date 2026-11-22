-- Controle de acesso da gestão de atendimento.
-- Papéis (hierarquia): leitor < operador < supervisor < admin
-- O papel é consultado no banco a cada request; a sessão vem do Supabase Auth (JWT).

CREATE TABLE IF NOT EXISTS viabilidade_graph.operadores (
  id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id    UUID NOT NULL UNIQUE,          -- auth.users.id do Supabase Auth
  email      TEXT,
  nome       TEXT NOT NULL DEFAULT '',
  papel      TEXT NOT NULL DEFAULT 'operador'
             CHECK (papel IN ('leitor','operador','supervisor','admin')),
  ativo      BOOLEAN NOT NULL DEFAULT true,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- anon não recebe grant sobre operadores (AUD-CONF-05): nome/e-mail/papel da
-- equipe não são enumeráveis pela chave pública. A consulta de papel do
-- backend usa service_role (fallback: JWT authenticated do próprio operador).
GRANT SELECT, INSERT, UPDATE, DELETE
  ON viabilidade_graph.operadores TO authenticated, service_role;

ALTER TABLE viabilidade_graph.operadores ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS operadores_api ON viabilidade_graph.operadores;
CREATE POLICY operadores_api ON viabilidade_graph.operadores
  FOR ALL TO authenticated, service_role USING (true) WITH CHECK (true);
DROP POLICY IF EXISTS operadores_read_anon ON viabilidade_graph.operadores;

-- Endurece as tabelas de processos: somente sessão autenticada (JWT do
-- Supabase Auth) ou service_role acessam — a chave anon isolada não basta.
-- O papel fino (leitor/operador/supervisor) é aplicado na camada FastAPI.
DROP POLICY IF EXISTS processos_api ON viabilidade_graph.processos;
CREATE POLICY processos_api ON viabilidade_graph.processos
  FOR ALL TO authenticated, service_role USING (true) WITH CHECK (true);

DROP POLICY IF EXISTS proc_mov_api ON viabilidade_graph.processo_movimentacoes;
CREATE POLICY proc_mov_api ON viabilidade_graph.processo_movimentacoes
  FOR ALL TO authenticated, service_role USING (true) WITH CHECK (true);

DROP POLICY IF EXISTS proc_anexos_api ON viabilidade_graph.processo_anexos;
CREATE POLICY proc_anexos_api ON viabilidade_graph.processo_anexos
  FOR ALL TO authenticated, service_role USING (true) WITH CHECK (true);

-- Storage: bucket de anexos passa a ser privado; objetos só sobem/descem
-- com JWT authenticated (o FastAPI encaminha o token do operador).
UPDATE storage.buckets SET public = false WHERE id = 'processos-anexos';

DROP POLICY IF EXISTS anexos_leitura ON storage.objects;
DROP POLICY IF EXISTS anexos_escrita ON storage.objects;
DROP POLICY IF EXISTS anexos_delete ON storage.objects;

CREATE POLICY anexos_leitura ON storage.objects
  FOR SELECT TO authenticated, service_role
  USING (bucket_id = 'processos-anexos');
CREATE POLICY anexos_escrita ON storage.objects
  FOR INSERT TO authenticated, service_role
  WITH CHECK (bucket_id = 'processos-anexos');
CREATE POLICY anexos_update ON storage.objects
  FOR UPDATE TO authenticated, service_role
  USING (bucket_id = 'processos-anexos') WITH CHECK (bucket_id = 'processos-anexos');
CREATE POLICY anexos_delete ON storage.objects
  FOR DELETE TO authenticated, service_role
  USING (bucket_id = 'processos-anexos');
