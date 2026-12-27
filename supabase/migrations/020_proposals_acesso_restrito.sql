-- Migration: 020_proposals_acesso_restrito.sql
-- Cria/completa `proposals` e `proposal_documents`, usadas por /intake e
-- /proposals. As tabelas não existiam no banco de produção em 2026-12-25 (a 003
-- não foi aplicada): GET /proposals respondia 502 e POST /intake não gravava.
--
-- A API grava `municipio`, coluna que a 003 não tinha. Autossuficiente: serve ao
-- banco sem a 003 e ao banco que aplicou a versão antiga, com GRANT para anon.

CREATE TABLE IF NOT EXISTS viabilidade_graph.proposals (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  titulo TEXT NOT NULL,
  tipo TEXT NOT NULL DEFAULT 'outro',
  descricao TEXT,
  cnpj_cpf TEXT,
  responsavel TEXT,
  telefone TEXT,
  origem TEXT NOT NULL DEFAULT 'api',
  project_id UUID REFERENCES viabilidade_graph.projects(id) ON DELETE SET NULL,
  status TEXT NOT NULL DEFAULT 'RECEBIDO',
  classificacao JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
ALTER TABLE viabilidade_graph.proposals ADD COLUMN IF NOT EXISTS municipio TEXT;

CREATE TABLE IF NOT EXISTS viabilidade_graph.proposal_documents (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  proposal_id UUID NOT NULL REFERENCES viabilidade_graph.proposals(id) ON DELETE CASCADE,
  doc_kind TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'PENDENTE',
  payload JSONB NOT NULL DEFAULT '{}'::jsonb,
  file_url TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (proposal_id, doc_kind)
);

CREATE INDEX IF NOT EXISTS idx_proposals_status ON viabilidade_graph.proposals(status);
CREATE INDEX IF NOT EXISTS idx_proposals_project ON viabilidade_graph.proposals(project_id);
CREATE INDEX IF NOT EXISTS idx_proposal_documents_proposal ON viabilidade_graph.proposal_documents(proposal_id);

-- Só o backend (service_role) acessa; o papel do operador é exigido na API.
ALTER TABLE viabilidade_graph.proposals ENABLE ROW LEVEL SECURITY;
ALTER TABLE viabilidade_graph.proposal_documents ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON viabilidade_graph.proposals, viabilidade_graph.proposal_documents FROM anon, authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE
  ON viabilidade_graph.proposals, viabilidade_graph.proposal_documents TO service_role;

DROP POLICY IF EXISTS proposals_service_role ON viabilidade_graph.proposals;
CREATE POLICY proposals_service_role ON viabilidade_graph.proposals
  FOR ALL TO service_role USING (true) WITH CHECK (true);
DROP POLICY IF EXISTS proposal_documents_service_role ON viabilidade_graph.proposal_documents;
CREATE POLICY proposal_documents_service_role ON viabilidade_graph.proposal_documents
  FOR ALL TO service_role USING (true) WITH CHECK (true);

-- A versão antiga da 003 também devolvia DML a anon em toda tabela futura.
ALTER DEFAULT PRIVILEGES IN SCHEMA viabilidade_graph
  REVOKE INSERT, UPDATE, DELETE ON TABLES FROM anon;
