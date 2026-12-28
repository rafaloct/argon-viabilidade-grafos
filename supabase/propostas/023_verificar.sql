-- Só leitura de catálogo. Depois da 023, ok = true em tudo.
SELECT 'postgis instalada' AS verificacao, EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'postgis') AS ok
UNION ALL
SELECT 'três tabelas com RLS ligada', count(*) = 3 FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
  WHERE n.nspname = 'fontes_publicas' AND c.relkind = 'r' AND c.relrowsecurity
UNION ALL
SELECT 'anon e authenticated sem acesso ao schema',
  NOT has_schema_privilege('anon', 'fontes_publicas', 'USAGE')
  AND NOT has_schema_privilege('authenticated', 'fontes_publicas', 'USAGE')
UNION ALL
SELECT 'servidor não apaga registro', NOT has_table_privilege('service_role', 'fontes_publicas.feicao', 'DELETE')
UNION ALL
SELECT 'geometria em SIRGAS 2000', extensions.find_srid('fontes_publicas', 'feicao', 'geom') = 4674;
