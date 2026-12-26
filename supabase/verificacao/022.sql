-- So leitura de catalogo. Depois da 022, ok = true em tudo.
SELECT 'processos sem policy FOR ALL para authenticated' AS verificacao,
       NOT EXISTS (
         SELECT 1 FROM pg_policies
         WHERE schemaname = 'viabilidade_graph' AND tablename = 'processos'
           AND 'authenticated' = ANY (roles) AND cmd = 'ALL'
       ) AS ok
UNION ALL
SELECT 'leitura de processos recortada por responsavel/fila de operador',
       EXISTS (
         SELECT 1 FROM pg_policies
         WHERE schemaname = 'viabilidade_graph' AND tablename = 'processos'
           AND policyname = 'processos_le_fila_ou_meus' AND cmd = 'SELECT'
           AND qual LIKE '%sou_responsavel%'
           AND qual LIKE '%nivel_operador%>= 2%'
       )
UNION ALL
SELECT 'escrita de processos exige operador',
       (SELECT count(*) = 2 AND bool_and(coalesce(qual, '') || coalesce(with_check, '') LIKE '%nivel_operador%>= 2%')
        FROM pg_policies
        WHERE schemaname = 'viabilidade_graph' AND tablename = 'processos'
          AND policyname IN ('processos_insere_operador', 'processos_atualiza_operador'))
UNION ALL
SELECT 'movimentacoes: leitura herdada e insercao de operador',
       EXISTS (SELECT 1 FROM pg_policies
               WHERE schemaname = 'viabilidade_graph'
                 AND tablename = 'processo_movimentacoes'
                 AND policyname = 'proc_mov_le_do_processo' AND cmd = 'SELECT')
       AND EXISTS (SELECT 1 FROM pg_policies
                   WHERE schemaname = 'viabilidade_graph'
                     AND tablename = 'processo_movimentacoes'
                     AND policyname = 'proc_mov_insere_operador' AND cmd = 'INSERT'
                     AND with_check LIKE '%nivel_operador%>= 2%')
UNION ALL
SELECT 'anexos: leitura do responsavel e escrita de operador',
       EXISTS (SELECT 1 FROM pg_policies
               WHERE schemaname = 'viabilidade_graph'
                 AND tablename = 'processo_anexos'
                 AND policyname = 'proc_anexos_le' AND cmd = 'SELECT'
                 AND qual LIKE '%sou_responsavel%')
       AND (SELECT count(*) = 2
            FROM pg_policies
            WHERE schemaname = 'viabilidade_graph'
              AND tablename = 'processo_anexos'
              AND policyname IN ('proc_anexos_insere', 'proc_anexos_atualiza'))
UNION ALL
SELECT 'arquivos: leitura do responsavel e escrita de operador',
       EXISTS (SELECT 1 FROM pg_policies
               WHERE schemaname = 'storage' AND tablename = 'objects'
                 AND policyname = 'anexos_leitura' AND cmd = 'SELECT'
                 AND qual LIKE '%sou_responsavel%')
       AND (SELECT count(*) = 2
            FROM pg_policies
            WHERE schemaname = 'storage' AND tablename = 'objects'
              AND policyname IN ('anexos_escrita', 'anexos_update'));
