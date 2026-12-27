-- PROPOSTA, NÃO APLICADA. Fica fora de supabase/migrations de propósito.
-- Camadas geográficas públicas com a origem de cada registro.
-- Desenho, riscos e passos: docs/GEO_PROVENIENCIA.md
-- Reverter: supabase/propostas/023_reverter.sql   Conferir: 023_verificar.sql
--
-- Só cria objetos novos, no schema fontes_publicas. Não toca em viabilidade_graph.

BEGIN;

CREATE SCHEMA IF NOT EXISTS extensions;
CREATE EXTENSION IF NOT EXISTS postgis WITH SCHEMA extensions;

CREATE SCHEMA fontes_publicas;
SET LOCAL search_path = fontes_publicas, extensions, public;

-- O que é a fonte e o que ela deixa fazer.
CREATE TABLE fonte (
  id                 text PRIMARY KEY CHECK (id ~ '^[a-z0-9_]{3,60}$'),
  nome               text NOT NULL CHECK (nome <> ''),
  orgao              text NOT NULL CHECK (orgao <> ''),
  pagina_oficial     text NOT NULL CHECK (pagina_oficial ~ '^https://'),
  licenca            text NOT NULL CHECK (licenca <> ''),
  licenca_url        text CHECK (licenca_url ~ '^https://'),
  licenca_lida_em    date NOT NULL,
  uso_comercial      text NOT NULL CHECK (uso_comercial IN ('permitido', 'com_condicao', 'proibido', 'nao_confirmado')),
  credito            text NOT NULL CHECK (credito <> ''),
  frequencia         text NOT NULL,
  campos_permitidos  text[] NOT NULL,
  so_agregado        boolean NOT NULL DEFAULT false,
  CONSTRAINT licenca_tem_endereco CHECK (uso_comercial = 'nao_confirmado' OR licenca_url IS NOT NULL)
);
COMMENT ON COLUMN fonte.so_agregado IS 'Verdadeiro: não guardar registro que aponte imóvel, pessoa ou família.';

-- Cada ida à fonte, inclusive a que falhou.
CREATE TABLE coleta (
  id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  fonte_id        text NOT NULL REFERENCES fonte (id),
  url             text NOT NULL CHECK (url ~ '^https://' AND url !~* '(token|api_?key|senha|password|secret)='),
  coletada_em     timestamptz NOT NULL,
  data_base       date,
  sha256_arquivo  text CHECK (sha256_arquivo ~ '^[0-9a-f]{64}$'),
  tamanho_bytes   bigint CHECK (tamanho_bytes >= 0),
  registros       integer CHECK (registros >= 0),
  situacao        text NOT NULL CHECK (situacao IN ('completa', 'falhou')),
  motivo          text,
  UNIQUE (id, fonte_id),
  CONSTRAINT completa_tem_prova CHECK (situacao = 'falhou' OR (sha256_arquivo IS NOT NULL AND registros IS NOT NULL)),
  CONSTRAINT falha_tem_motivo CHECK (situacao = 'completa' OR motivo IS NOT NULL)
);
CREATE INDEX coleta_por_fonte ON coleta (fonte_id, coletada_em DESC);
COMMENT ON COLUMN coleta.data_base IS 'Data que a fonte declara. Vazia quando ela não informa: nunca usar a data da coleta no lugar.';

-- Uma linha por versão de cada registro. Mudou na fonte: fecha a antiga e abre outra.
CREATE TABLE feicao (
  id                bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  fonte_id          text NOT NULL,
  chave_na_fonte    text NOT NULL CHECK (chave_na_fonte <> ''),
  coleta_id         bigint NOT NULL,
  ultima_coleta_id  bigint NOT NULL,
  encerrada_por     bigint,
  codigo_ibge       integer CHECK (codigo_ibge BETWEEN 1100000 AND 5399999),
  propriedades      jsonb NOT NULL CHECK (jsonb_typeof(propriedades) = 'object'),
  sha256_registro   text NOT NULL CHECK (sha256_registro ~ '^[0-9a-f]{64}$'),
  geom              geometry(Geometry, 4674),
  FOREIGN KEY (coleta_id, fonte_id) REFERENCES coleta (id, fonte_id),
  FOREIGN KEY (ultima_coleta_id, fonte_id) REFERENCES coleta (id, fonte_id),
  FOREIGN KEY (encerrada_por, fonte_id) REFERENCES coleta (id, fonte_id),
  CONSTRAINT geometria_valida CHECK (geom IS NULL OR (NOT ST_IsEmpty(geom) AND ST_IsValid(geom))),
  -- Pega latitude trocada por longitude e coordenada em metros.
  CONSTRAINT geometria_no_brasil CHECK (geom IS NULL OR ST_CoveredBy(geom, ST_MakeEnvelope(-74.1, -33.9, -28.8, 5.4, 4674))),
  CONSTRAINT sem_dado_de_pessoa CHECK (NOT propriedades ?| ARRAY[
    'cpf', 'cpf_cnpj', 'cnpj_cpf', 'nome_proprietario', 'proprietario', 'autuado', 'nome_autuado', 'infrator', 'telefone', 'email'])
);
CREATE UNIQUE INDEX feicao_vigente ON feicao (fonte_id, chave_na_fonte) WHERE encerrada_por IS NULL;
CREATE INDEX feicao_geom ON feicao USING gist (geom) WHERE encerrada_por IS NULL;
CREATE INDEX feicao_municipio ON feicao (codigo_ibge, fonte_id) WHERE encerrada_por IS NULL;

-- O que uma tela pode ler: registro vigente, sempre com a origem junto.
CREATE VIEW vigente WITH (security_invoker = true) AS
SELECT f.id, f.fonte_id, f.chave_na_fonte, f.codigo_ibge, f.propriedades, f.geom, f.sha256_registro,
       s.nome AS fonte, s.orgao, s.pagina_oficial, s.credito, s.licenca, s.licenca_url, s.uso_comercial,
       c.url AS url_coleta, c.data_base, c.coletada_em, c.sha256_arquivo
FROM feicao f
JOIN fonte s ON s.id = f.fonte_id
JOIN coleta c ON c.id = f.ultima_coleta_id
WHERE f.encerrada_por IS NULL;

-- Só o servidor acessa. Sem policy, anon e authenticated não leem nem com GRANT acidental.
ALTER TABLE fonte ENABLE ROW LEVEL SECURITY;
ALTER TABLE coleta ENABLE ROW LEVEL SECURITY;
ALTER TABLE feicao ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON SCHEMA fontes_publicas FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA fontes_publicas FROM PUBLIC;
GRANT USAGE ON SCHEMA fontes_publicas, extensions TO service_role;
GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA fontes_publicas TO service_role;

COMMIT;
