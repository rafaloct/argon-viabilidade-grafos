-- Só leitura de catálogo, sem dado de cliente. Depois da 020, ok = true em tudo.
WITH t(nome) AS (VALUES ('proposals'), ('proposal_documents')),
     o AS (SELECT nome, to_regclass('viabilidade_graph.' || nome)::oid AS id FROM t)
SELECT nome || ' existe' AS verificacao, id IS NOT NULL AS ok FROM o
UNION ALL
SELECT nome || ' com RLS', coalesce((SELECT relrowsecurity FROM pg_class WHERE oid = id), false) FROM o
UNION ALL
SELECT nome || ' fechada para ' || papel,
       coalesce(NOT has_table_privilege(papel, id, 'SELECT,INSERT,UPDATE,DELETE'), false)
FROM o CROSS JOIN (VALUES ('anon'), ('authenticated')) p(papel)
UNION ALL
SELECT nome || ' acessível ao backend',
       coalesce(has_table_privilege('service_role', id, 'SELECT') AND has_table_privilege('service_role', id, 'INSERT'), false) FROM o
UNION ALL
SELECT 'proposals tem municipio', EXISTS (
  SELECT 1 FROM information_schema.columns
  WHERE table_schema = 'viabilidade_graph' AND table_name = 'proposals' AND column_name = 'municipio');
