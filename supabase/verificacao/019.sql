-- Só leitura de catálogo, sem dado de cliente. Depois da 019, ok = true em tudo.
WITH t(nome) AS (VALUES ('operadores'), ('processos'), ('processo_movimentacoes'), ('processo_anexos')),
     o AS (SELECT nome, to_regclass('viabilidade_graph.' || nome)::oid AS id FROM t)
SELECT 'anon sem acesso a ' || nome AS verificacao,
       NOT has_table_privilege('anon', id, 'SELECT,INSERT,UPDATE,DELETE') AS ok FROM o
UNION ALL
SELECT 'RLS ligado em ' || nome, (SELECT relrowsecurity FROM pg_class WHERE oid = id) FROM o
UNION ALL
SELECT 'conta logada não escreve em operadores',
       NOT has_table_privilege('authenticated', 'viabilidade_graph.operadores', 'INSERT,UPDATE,DELETE')
UNION ALL
SELECT 'conta logada ainda lê operadores (só a própria linha)',
       has_table_privilege('authenticated', 'viabilidade_graph.operadores', 'SELECT')
       AND EXISTS (SELECT 1 FROM pg_policies WHERE schemaname = 'viabilidade_graph'
                   AND tablename = 'operadores' AND policyname = 'operadores_le_propria_linha')
UNION ALL
SELECT 'nenhuma policy aberta para anon ou conta logada',
       NOT EXISTS (SELECT 1 FROM pg_policies
                   WHERE schemaname = 'viabilidade_graph' AND tablename IN (SELECT nome FROM t)
                     AND roles && ARRAY['anon', 'authenticated', 'public']::name[]
                     AND (qual = 'true' OR with_check = 'true'))
UNION ALL
SELECT 'arquivos do bucket exigem operador ativo',
       (SELECT count(*) = 4 AND bool_and(coalesce(qual, '') || coalesce(with_check, '') LIKE '%nivel_operador%')
        FROM pg_policies WHERE schemaname = 'storage' AND tablename = 'objects'
          AND 'authenticated' = ANY (roles) AND policyname LIKE 'anexos%');
