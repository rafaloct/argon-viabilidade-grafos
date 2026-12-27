-- Migration: 023_operador_membership_intake.sql  (PROPOSTA — NÃO aplicada em produção)
-- BL-05: Resolve o deadlock RLS para projetos criados por operadores via POST /intake
-- preservando intacta a regra de 2026-12-25 (projetos soltos sem dono seguem restritos à gestão).
--
-- Pré-requisitos: migrations 019, 020, 021 e 022 (além do rollout ordenado de 011–018
-- conforme janela aprovada no Supabase). NÃO executar automaticamente neste PR.

-- 1. Função SECURITY DEFINER restrita a service_role para registrar posse do criador
--    de forma idempotente (ON CONFLICT DO NOTHING) e apenas para operadores ativos.
CREATE OR REPLACE FUNCTION viabilidade_graph.registrar_posse_projeto_criador(
    p_project_id uuid,
    p_operador_id uuid,
    p_granted_by text DEFAULT 'intake'
)
RETURNS boolean
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = viabilidade_graph, pg_temp
AS $$
DECLARE
    v_ativo boolean;
BEGIN
    SELECT o.ativo INTO v_ativo
    FROM viabilidade_graph.operadores o
    WHERE o.id = p_operador_id;

    IF NOT COALESCE(v_ativo, false) THEN
        RETURN false;
    END IF;

    INSERT INTO viabilidade_graph.project_operadores (
        project_id,
        operador_id,
        papel_no_projeto,
        granted_by
    )
    VALUES (
        p_project_id,
        p_operador_id,
        'apoiador',
        COALESCE(NULLIF(btrim(p_granted_by), ''), 'intake')
    )
    ON CONFLICT (project_id, operador_id) DO NOTHING;

    RETURN true;
END;
$$;

REVOKE ALL ON FUNCTION viabilidade_graph.registrar_posse_projeto_criador(uuid, uuid, text)
    FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION viabilidade_graph.registrar_posse_projeto_criador(uuid, uuid, text)
    TO service_role;
