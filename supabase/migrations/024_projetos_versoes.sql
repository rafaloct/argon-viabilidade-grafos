-- Migration: 024_projetos_versoes.sql  (PROPOSTA — não aplicada)
-- Atualizar um projeto salvo sem perder a versão anterior.
--
-- Só acrescenta: uma tabela e uma função. Não altera nem apaga linha existente.
-- A cópia da versão anterior e a gravação da nova acontecem na mesma transação:
-- se uma falhar, nenhuma acontece. Independe da 023.
BEGIN;

CREATE TABLE IF NOT EXISTS viabilidade_graph.projects_versoes (
    id             UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    -- RESTRICT: projeto com histórico não é apagado sem decisão sobre o histórico.
    project_id     UUID NOT NULL REFERENCES viabilidade_graph.projects(id) ON DELETE RESTRICT,
    versao         INTEGER NOT NULL CHECK (versao > 0),
    projeto        JSONB NOT NULL,  -- a linha inteira de projects, como estava
    grafo          JSONB NOT NULL,  -- nós e arestas, como estavam
    substituida_em TIMESTAMPTZ NOT NULL DEFAULT now(),
    substituida_por      UUID,      -- operadores.id
    substituida_por_nome TEXT,
    UNIQUE (project_id, versao)
);

COMMENT ON TABLE viabilidade_graph.projects_versoes IS
    'Versões anteriores de projects. Só recebe linhas: a API não altera nem apaga.';

ALTER TABLE viabilidade_graph.projects_versoes ENABLE ROW LEVEL SECURITY;
-- Sem policy: anon e authenticated não leem. A API confere o acesso ao projeto.
REVOKE ALL ON viabilidade_graph.projects_versoes FROM PUBLIC, anon, authenticated, service_role;
GRANT SELECT, INSERT ON viabilidade_graph.projects_versoes TO service_role;

CREATE OR REPLACE FUNCTION viabilidade_graph.atualizar_projeto(
    p_project_id     UUID,
    p_inputs_vistos  JSONB,  -- mvps_inputs que a API leu antes de calcular
    p_novo           JSONB,  -- colunas novas de projects
    p_nos            JSONB,
    p_arestas        JSONB,
    p_autor_id       UUID,
    p_autor_nome     TEXT,
    p_descricao      TEXT,
    p_metadados      JSONB
) RETURNS JSONB
LANGUAGE plpgsql SECURITY INVOKER
SET search_path = viabilidade_graph, pg_temp
AS $$
DECLARE
    v_atual  viabilidade_graph.projects%ROWTYPE;
    v_versao INTEGER;
BEGIN
    -- A trava também segura a abertura de processo novo (chave estrangeira).
    SELECT * INTO v_atual FROM projects WHERE id = p_project_id FOR UPDATE;
    IF NOT FOUND THEN
        RETURN jsonb_build_object('ok', false, 'motivo', 'nao_encontrado');
    END IF;

    PERFORM 1 FROM processos WHERE project_id = p_project_id FOR UPDATE;
    IF EXISTS (SELECT 1 FROM processos WHERE project_id = p_project_id
               AND (despachado_em IS NOT NULL OR status IN ('despachado', 'devolvido', 'concluido'))) THEN
        RETURN jsonb_build_object('ok', false, 'motivo', 'processo_despachado');
    END IF;
    IF v_atual.status = 'TAXA_ELABORACAO_PAGA' OR v_atual.calculated_kpis ? 'pagamento_taxa_elaboracao' THEN
        RETURN jsonb_build_object('ok', false, 'motivo', 'taxa_cobrada');
    END IF;
    IF v_atual.mvps_inputs IS DISTINCT FROM p_inputs_vistos THEN
        RETURN jsonb_build_object('ok', false, 'motivo', 'mudou');
    END IF;

    SELECT coalesce(max(versao), 0) + 1 INTO v_versao FROM projects_versoes WHERE project_id = p_project_id;
    INSERT INTO projects_versoes (project_id, versao, projeto, grafo, substituida_por, substituida_por_nome)
    VALUES (p_project_id, v_versao, to_jsonb(v_atual), jsonb_build_object(
        'nos', (SELECT coalesce(jsonb_agg(to_jsonb(n)), '[]') FROM graph_nodes n WHERE n.project_id = p_project_id),
        'arestas', (SELECT coalesce(jsonb_agg(to_jsonb(a)), '[]') FROM graph_edges a WHERE a.project_id = p_project_id)
    ), p_autor_id, p_autor_nome);

    UPDATE projects SET
        razao_social = p_novo->>'razao_social',
        municipio = p_novo->>'municipio',
        uf = p_novo->>'uf',
        setor = p_novo->>'setor',
        porte_enquadrado = p_novo->>'porte_enquadrado',
        fundo_competente = p_novo->>'fundo_competente',
        -- Vetor ainda não cadastrado fica só em mvps_inputs, como no salvamento.
        vetor_tocantins_2045_code = (SELECT s.vector_code FROM strategic_vectors s
                                     WHERE s.vector_code = p_novo->>'vetor_tocantins_2045_code'),
        mvps_inputs = p_novo->'mvps_inputs',
        calculated_kpis = p_novo->'calculated_kpis',
        missing_human_nodes = p_novo->'missing_human_nodes',
        status = p_novo->>'status',
        updated_at = now()
    WHERE id = p_project_id;

    INSERT INTO graph_nodes (project_id, node_key, node_type, formula_expr, node_value)
    SELECT p_project_id, n->>'node_key', n->>'node_type', n->>'formula_expr', n->'node_value'
    FROM jsonb_array_elements(p_nos) n
    ON CONFLICT (project_id, node_key) DO UPDATE SET
        node_type = EXCLUDED.node_type, formula_expr = EXCLUDED.formula_expr, node_value = EXCLUDED.node_value;
    INSERT INTO graph_edges (project_id, source_node_key, target_node_key, edge_relation)
    SELECT p_project_id, a->>'source_node_key', a->>'target_node_key', a->>'edge_relation'
    FROM jsonb_array_elements(p_arestas) a
    ON CONFLICT (project_id, source_node_key, target_node_key) DO UPDATE SET
        edge_relation = EXCLUDED.edge_relation;

    INSERT INTO processo_movimentacoes (processo_id, tipo, descricao, autor, metadata)
    SELECT id, 'sistema', p_descricao, p_autor_nome,
           coalesce(p_metadados, '{}') || jsonb_build_object('versao_guardada', v_versao)
    FROM processos WHERE project_id = p_project_id;

    RETURN jsonb_build_object('ok', true, 'versao_guardada', v_versao,
        'mvps_inputs', (SELECT mvps_inputs FROM projects WHERE id = p_project_id));
END;
$$;

REVOKE ALL ON FUNCTION viabilidade_graph.atualizar_projeto(
    UUID, JSONB, JSONB, JSONB, JSONB, UUID, TEXT, TEXT, JSONB) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION viabilidade_graph.atualizar_projeto(
    UUID, JSONB, JSONB, JSONB, JSONB, UUID, TEXT, TEXT, JSONB) TO service_role;

COMMIT;
