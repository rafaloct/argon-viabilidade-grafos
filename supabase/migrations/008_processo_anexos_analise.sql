-- M80: coluna de análise documental da IA em processo_anexos (vault doc 20, Fatia A)
ALTER TABLE viabilidade_graph.processo_anexos
    ADD COLUMN IF NOT EXISTS analise JSONB;

COMMENT ON COLUMN viabilidade_graph.processo_anexos.analise IS
    'Resultado da leitura documental da IA: metodo_extracao, doc_id_sugerido, tipo_documento, confianca, campos {cnpj, data_emissao, data_validade, emitente}, inconsistencias[], engine.';
