-- 003: Oficina de Projetos — propostas e documentos (schema viabilidade_graph)
-- Single-tenant. Estende o schema existente conforme decisao de arquitetura.

create table if not exists viabilidade_graph.proposals (
  id uuid primary key default gen_random_uuid(),
  titulo text not null,
  tipo text not null default 'outro',
  descricao text,
  cnpj_cpf text,
  responsavel text,
  telefone text,
  origem text not null default 'api',
  project_id uuid references viabilidade_graph.projects(id) on delete set null,
  status text not null default 'RECEBIDO',
  classificacao jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists viabilidade_graph.proposal_documents (
  id uuid primary key default gen_random_uuid(),
  proposal_id uuid not null references viabilidade_graph.proposals(id) on delete cascade,
  doc_kind text not null,
  status text not null default 'PENDENTE',
  payload jsonb not null default '{}'::jsonb,
  file_url text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (proposal_id, doc_kind)
);

create index if not exists idx_proposals_status on viabilidade_graph.proposals(status);
create index if not exists idx_proposals_project on viabilidade_graph.proposals(project_id);
create index if not exists idx_proposal_documents_proposal on viabilidade_graph.proposal_documents(proposal_id);

grant usage on schema viabilidade_graph to anon, authenticated, service_role;
grant select, insert, update, delete on viabilidade_graph.proposals to anon, authenticated, service_role;
grant select, insert, update, delete on viabilidade_graph.proposal_documents to anon, authenticated, service_role;
alter default privileges in schema viabilidade_graph
  grant select, insert, update, delete on tables to anon, authenticated, service_role;
