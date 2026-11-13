-- Gestão de processos de atendimento (equipe de apoio → despacho ao gestor).
-- Um processo nasce de um projeto avaliado e acompanha: status, histórico de
-- movimentações (andamentos), anexos de documentos obrigatórios e o despacho
-- final para o órgão/banco/instituição gestora.

CREATE TABLE IF NOT EXISTS viabilidade_graph.processos (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  project_id      UUID NOT NULL REFERENCES viabilidade_graph.projects(id) ON DELETE CASCADE,
  numero          TEXT NOT NULL DEFAULT '',
  status          TEXT NOT NULL DEFAULT 'recebido',
  linha_fomento   TEXT,
  orgao_destino   TEXT,
  responsavel     TEXT,
  prioridade      TEXT NOT NULL DEFAULT 'normal',
  observacoes     TEXT,
  despachado_em   TIMESTAMPTZ,
  despacho_forma  TEXT,
  despacho_protocolo TEXT,
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS processos_status_idx ON viabilidade_graph.processos(status);
CREATE INDEX IF NOT EXISTS processos_project_idx ON viabilidade_graph.processos(project_id);

CREATE TABLE IF NOT EXISTS viabilidade_graph.processo_movimentacoes (
  id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  processo_id  UUID NOT NULL REFERENCES viabilidade_graph.processos(id) ON DELETE CASCADE,
  tipo         TEXT NOT NULL DEFAULT 'nota',
  de_status    TEXT,
  para_status  TEXT,
  descricao    TEXT NOT NULL DEFAULT '',
  autor        TEXT,
  metadata     JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS proc_mov_processo_idx
  ON viabilidade_graph.processo_movimentacoes(processo_id, created_at);

CREATE TABLE IF NOT EXISTS viabilidade_graph.processo_anexos (
  id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  processo_id  UUID NOT NULL REFERENCES viabilidade_graph.processos(id) ON DELETE CASCADE,
  doc_id       TEXT,
  nome_arquivo TEXT NOT NULL,
  storage_path TEXT NOT NULL,
  mime         TEXT,
  tamanho      BIGINT,
  uploaded_by  TEXT,
  created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS proc_anexos_processo_idx
  ON viabilidade_graph.processo_anexos(processo_id);

-- Permissões PostgREST (mesmo padrão das demais tabelas do schema;
-- hardening para service_role/RLS fino fica para a fase de produção).
GRANT SELECT, INSERT, UPDATE, DELETE
  ON viabilidade_graph.processos,
     viabilidade_graph.processo_movimentacoes,
     viabilidade_graph.processo_anexos
  TO anon, authenticated, service_role;

ALTER TABLE viabilidade_graph.processos ENABLE ROW LEVEL SECURITY;
ALTER TABLE viabilidade_graph.processo_movimentacoes ENABLE ROW LEVEL SECURITY;
ALTER TABLE viabilidade_graph.processo_anexos ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS processos_api ON viabilidade_graph.processos;
CREATE POLICY processos_api ON viabilidade_graph.processos
  FOR ALL TO anon, authenticated, service_role USING (true) WITH CHECK (true);

DROP POLICY IF EXISTS proc_mov_api ON viabilidade_graph.processo_movimentacoes;
CREATE POLICY proc_mov_api ON viabilidade_graph.processo_movimentacoes
  FOR ALL TO anon, authenticated, service_role USING (true) WITH CHECK (true);

DROP POLICY IF EXISTS proc_anexos_api ON viabilidade_graph.processo_anexos;
CREATE POLICY proc_anexos_api ON viabilidade_graph.processo_anexos
  FOR ALL TO anon, authenticated, service_role USING (true) WITH CHECK (true);
