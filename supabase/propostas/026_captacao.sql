-- PROPOSTA, NÃO APLICADA. Fica fora de supabase/migrations de propósito.
-- Fila de captação das fontes públicas, histórico de leituras e resumo por município.
-- Desenho, prova e passos: docs/FASE_AGORA.md
-- Reverter: supabase/propostas/026_reverter.sql
--
-- Só cria objetos novos, no schema captacao, e cinco funções em viabilidade_graph, para o servidor chamar pela
-- API. Nenhuma fonte nasce ativa: aplicar não dispara leitura nenhuma. As extensões estão no plano gratuito.

BEGIN;

CREATE EXTENSION IF NOT EXISTS pgmq;
CREATE EXTENSION IF NOT EXISTS pg_cron;

CREATE SCHEMA captacao;

CREATE TABLE captacao.fonte (
  id       text PRIMARY KEY CHECK (id ~ '^[a-z0-9-]{2,40}$'),
  ativa    boolean NOT NULL DEFAULT false,
  a_cada   interval NOT NULL DEFAULT '1 day' CHECK (a_cada >= '1 hour')
);
INSERT INTO captacao.fonte (id, a_cada) VALUES
  ('ibama', '1 day'), ('icmbio', '7 days'), ('funai', '7 days'), ('incra', '30 days'), ('ana', '30 days');

-- Cada ida à fonte, inclusive a que falhou. 'igual': mesmo conteúdo da última boa, nada novo foi guardado.
CREATE TABLE captacao.leitura (
  id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  fonte_id     text NOT NULL REFERENCES captacao.fonte (id),
  terminada_em timestamptz NOT NULL DEFAULT now(),
  situacao     text NOT NULL CHECK (situacao IN ('completa', 'igual', 'falhou')),
  sha256       text CHECK (sha256 ~ '^[0-9a-f]{64}$'),
  bytes        bigint CHECK (bytes >= 0),
  chaves       text[] NOT NULL DEFAULT '{}',
  registros    integer CHECK (registros >= 0),
  base         text,
  motivo       text CHECK (length(motivo) <= 200),
  CONSTRAINT boa_tem_prova CHECK (situacao = 'falhou' OR (sha256 IS NOT NULL AND registros IS NOT NULL)),
  CONSTRAINT falha_tem_motivo CHECK (situacao <> 'falhou' OR motivo IS NOT NULL)
);
CREATE INDEX leitura_por_fonte ON captacao.leitura (fonte_id, terminada_em DESC);

-- A última leitura boa de cada fonte, por município. Só total público, no contrato de src/fontes_oficiais.
CREATE TABLE captacao.resumo (
  fonte_id    text NOT NULL REFERENCES captacao.fonte (id),
  codigo_ibge integer NOT NULL CHECK (codigo_ibge BETWEEN 1700000 AND 1799999),
  leitura_id  bigint NOT NULL REFERENCES captacao.leitura (id),
  linhas      jsonb NOT NULL CHECK (jsonb_typeof(linhas) = 'array'),
  PRIMARY KEY (fonte_id, codigo_ibge)
);

CREATE MATERIALIZED VIEW captacao.mv_municipio_resumo AS
SELECT r.codigo_ibge,
       count(*)::int AS fontes,
       max(l.terminada_em) AS leitura_mais_nova,
       jsonb_object_agg(r.fonte_id, jsonb_build_object('linhas', r.linhas, 'base', l.base, 'lido_em', l.terminada_em,
                                                       'sha256', l.sha256) ORDER BY r.fonte_id) AS resumo
FROM captacao.resumo r JOIN captacao.leitura l ON l.id = r.leitura_id
GROUP BY r.codigo_ibge;
-- Sem índice único, REFRESH ... CONCURRENTLY não funciona, e atualizar travaria quem lê.
CREATE UNIQUE INDEX mv_municipio_resumo_uk ON captacao.mv_municipio_resumo (codigo_ibge);

SELECT pgmq.create('captacao');

-- Põe na fila a fonte ativa que venceu e ainda não está nela. Rodar duas vezes não duplica.
CREATE FUNCTION captacao.enfileirar() RETURNS integer LANGUAGE sql SECURITY DEFINER SET search_path = '' AS $$
  WITH postas AS (
    SELECT pgmq.send('captacao', jsonb_build_object('fonte', f.id)) FROM captacao.fonte f
    WHERE f.ativa
      AND NOT EXISTS (SELECT 1 FROM pgmq.q_captacao q WHERE q.message ->> 'fonte' = f.id)
      AND NOT EXISTS (SELECT 1 FROM captacao.leitura l WHERE l.fonte_id = f.id AND l.situacao <> 'falhou'
                      AND l.terminada_em > now() - f.a_cada))
  SELECT count(*)::int FROM postas
$$;

-- O servidor pega uma fonte por vez. Se cair no meio, a mensagem volta sozinha em 10 minutos.
CREATE FUNCTION viabilidade_graph.captacao_pegar() RETURNS TABLE (mensagem bigint, fonte text, tentativa integer)
LANGUAGE sql SECURITY DEFINER SET search_path = '' AS $$
  SELECT m.msg_id, m.message ->> 'fonte', m.read_ct FROM pgmq.read('captacao', 600, 1) m
$$;

CREATE FUNCTION viabilidade_graph.captacao_ultimo_sha(p_fonte text) RETURNS text
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = '' AS $$
  SELECT l.sha256 FROM captacao.leitura l WHERE l.fonte_id = p_fonte AND l.situacao <> 'falhou'
  ORDER BY l.terminada_em DESC, l.id DESC LIMIT 1
$$;

CREATE FUNCTION viabilidade_graph.captacao_concluir(p_mensagem bigint, p_fonte text, p_situacao text, p_sha256 text, p_bytes bigint,
  p_chaves text[], p_registros integer, p_base text, p_municipios jsonb) RETURNS bigint
LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
DECLARE nova bigint;
BEGIN
  INSERT INTO captacao.leitura (fonte_id, situacao, sha256, bytes, chaves, registros, base)
  VALUES (p_fonte, p_situacao, p_sha256, p_bytes, p_chaves, p_registros, p_base) RETURNING id INTO nova;
  IF p_situacao = 'completa' THEN
    -- Troca a fonte inteira de uma vez: município que saiu da base sai do resumo.
    DELETE FROM captacao.resumo WHERE fonte_id = p_fonte;
    INSERT INTO captacao.resumo (fonte_id, codigo_ibge, leitura_id, linhas)
    SELECT p_fonte, m.key::int, nova, m.value FROM jsonb_each(p_municipios) m;
    REFRESH MATERIALIZED VIEW CONCURRENTLY captacao.mv_municipio_resumo;
  END IF;
  PERFORM pgmq.delete('captacao', p_mensagem);
  RETURN nova;
END $$;

-- Falhou: registra e deixa a mensagem para nova tentativa em 1 h. Na quinta, sai da fila e fica no arquivo.
CREATE FUNCTION viabilidade_graph.captacao_falhar(p_mensagem bigint, p_fonte text, p_tentativa integer, p_motivo text) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
BEGIN
  INSERT INTO captacao.leitura (fonte_id, situacao, motivo) VALUES (p_fonte, 'falhou', left(p_motivo, 200));
  IF p_tentativa >= 5 THEN PERFORM pgmq.archive('captacao', p_mensagem);
  ELSE PERFORM pgmq.set_vt('captacao', p_mensagem, 3600);
  END IF;
END $$;

-- Para o painel de serviços: tamanho da fila e o que aconteceu com cada fonte. Sem conteúdo.
CREATE FUNCTION viabilidade_graph.captacao_situacao() RETURNS jsonb
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = '' AS $$
  SELECT jsonb_build_object(
    'na_fila', (SELECT count(*) FROM pgmq.q_captacao),
    'desistiu', (SELECT count(*) FROM pgmq.a_captacao),
    'fontes', coalesce((SELECT jsonb_object_agg(f.id, jsonb_build_object('ativa', f.ativa, 'a_cada_horas', extract(epoch FROM f.a_cada) / 3600,
      'proxima', (SELECT min(q.vt) FROM pgmq.q_captacao q WHERE q.message ->> 'fonte' = f.id),
      'leituras', (SELECT coalesce(jsonb_agg(to_jsonb(u) - 'id' - 'fonte_id' - 'chaves'), '[]') FROM (
        SELECT * FROM captacao.leitura l WHERE l.fonte_id = f.id ORDER BY l.terminada_em DESC, l.id DESC LIMIT 5) u)))
      FROM captacao.fonte f), '{}'))
$$;

-- Só o servidor. Visão materializada não tem RLS: a proteção é não dar acesso ao schema.
ALTER TABLE captacao.fonte ENABLE ROW LEVEL SECURITY;
ALTER TABLE captacao.leitura ENABLE ROW LEVEL SECURITY;
ALTER TABLE captacao.resumo ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON SCHEMA captacao FROM PUBLIC;
REVOKE ALL ON FUNCTION captacao.enfileirar(), viabilidade_graph.captacao_pegar(), viabilidade_graph.captacao_ultimo_sha(text),
  viabilidade_graph.captacao_concluir(bigint, text, text, text, bigint, text[], integer, text, jsonb),
  viabilidade_graph.captacao_falhar(bigint, text, integer, text), viabilidade_graph.captacao_situacao()
  FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION viabilidade_graph.captacao_pegar(), viabilidade_graph.captacao_ultimo_sha(text),
  viabilidade_graph.captacao_concluir(bigint, text, text, text, bigint, text[], integer, text, jsonb),
  viabilidade_graph.captacao_falhar(bigint, text, integer, text), viabilidade_graph.captacao_situacao() TO service_role;

-- De hora em hora. Com todas as fontes inativas, não põe nada na fila.
SELECT cron.schedule('captacao-enfileirar', '17 * * * *', 'SELECT captacao.enfileirar()');

COMMIT;
