-- Rastreamento de status dos documentos obrigatórios por projeto.
-- Mapa doc_id -> {status, updated_at}; escrito via /projects/{id}/documentacao.
ALTER TABLE viabilidade_graph.projects
  ADD COLUMN IF NOT EXISTS documentacao_status JSONB NOT NULL DEFAULT '{}'::jsonb;
