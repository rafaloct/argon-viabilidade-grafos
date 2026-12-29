-- Desfaz 026_captacao.sql. Recusa se já houver leitura: exporte antes.
BEGIN;
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM captacao.leitura) THEN RAISE EXCEPTION 'há leituras guardadas: exporte antes de reverter'; END IF;
END $$;
SELECT cron.unschedule('captacao-enfileirar');
SELECT pgmq.drop_queue('captacao');
DROP FUNCTION viabilidade_graph.captacao_pegar(), viabilidade_graph.captacao_ultimo_sha(text),
  viabilidade_graph.captacao_concluir(bigint, text, text, text, bigint, text[], integer, text, jsonb),
  viabilidade_graph.captacao_falhar(bigint, text, integer, text), viabilidade_graph.captacao_situacao();
DROP SCHEMA captacao CASCADE;
-- As extensões ficam: outra parte do banco pode ter passado a usá-las.
COMMIT;
