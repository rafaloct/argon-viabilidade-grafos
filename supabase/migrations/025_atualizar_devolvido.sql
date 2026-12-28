-- Migration: 025_atualizar_devolvido.sql
-- Projeto devolvido pelo gestor pode ser corrigido. A versão despachada fica
-- guardada em projects_versoes, como em qualquer atualização.
--
-- Só troca a função da 024: nenhuma tabela, linha ou permissão muda.
-- Continuam recusados: processo despachado ou concluído, taxa cobrada e projeto
-- mudado por outra pessoa. Reversão: supabase/rollback/025_reverter.sql.
BEGIN;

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
    -- Despachado só volta a aceitar mudança quando o gestor devolve: vale o
    -- registro da devolução feito depois do último despacho.
    IF EXISTS (SELECT 1 FROM processos p WHERE p.project_id = p_project_id
               AND (p.status IN ('despachado', 'concluido')
                    OR (p.despachado_em IS NOT NULL AND p.status <> 'devolvido'
                        AND NOT EXISTS (SELECT 1 FROM processo_movimentacoes m
                                        WHERE m.processo_id = p.id AND m.para_status = 'devolvido'
                                          AND m.created_at >= p.despachado_em)))) THEN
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

COMMIT;
