-- Migration: 021_acesso_por_projeto.sql  (PROPOSTA — não aplicada)
-- Separa o acesso por projeto dentro da equipe (#112). Exige a 019.
--
-- Regra: supervisor/admin acessam tudo; leitor/operador acessam a fila e os
-- projetos dos processos que assumiram. É a regra que GET /processos já anuncia
-- na listagem e que hoje não vale para quem abre um processo pelo id.
--
-- Independe das 011–018 (não aplicadas em produção) e converge se a 014 já
-- tiver sido: usa a mesma tabela `project_operadores` e a mesma função.

-- 1. Posse projeto ↔ operador (mesma definição da 014) -------------------------
CREATE TABLE IF NOT EXISTS viabilidade_graph.project_operadores (
    project_id  UUID NOT NULL REFERENCES viabilidade_graph.projects(id)   ON DELETE CASCADE,
    operador_id UUID NOT NULL REFERENCES viabilidade_graph.operadores(id) ON DELETE CASCADE,
    papel_no_projeto TEXT NOT NULL DEFAULT 'responsavel'
        CHECK (papel_no_projeto IN ('responsavel', 'apoiador')),
    granted_by  TEXT,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (project_id, operador_id)
);
CREATE INDEX IF NOT EXISTS idx_project_operadores_operador
    ON viabilidade_graph.project_operadores (operador_id);
ALTER TABLE viabilidade_graph.project_operadores ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON viabilidade_graph.project_operadores FROM anon, authenticated;
GRANT SELECT ON viabilidade_graph.project_operadores TO authenticated;
GRANT ALL ON viabilidade_graph.project_operadores TO service_role;

DROP POLICY IF EXISTS "authenticated_read_own_membership" ON viabilidade_graph.project_operadores;
CREATE POLICY "authenticated_read_own_membership" ON viabilidade_graph.project_operadores
    FOR SELECT TO authenticated
    USING (EXISTS (SELECT 1 FROM viabilidade_graph.operadores o
                   WHERE o.id = operador_id AND o.user_id = auth.uid() AND o.ativo));
DROP POLICY IF EXISTS "service_role_full_access_project_operadores" ON viabilidade_graph.project_operadores;
CREATE POLICY "service_role_full_access_project_operadores" ON viabilidade_graph.project_operadores
    FOR ALL TO service_role USING (true) WITH CHECK (true);

-- `processos.responsavel` guarda o NOME. Dois operadores ativos com o mesmo nome
-- veriam os processos um do outro; o índice impede o cadastro do segundo.
CREATE UNIQUE INDEX IF NOT EXISTS operadores_nome_ativo_unico
    ON viabilidade_graph.operadores (lower(btrim(nome))) WHERE ativo;

-- 2. Funções de decisão --------------------------------------------------------
CREATE OR REPLACE FUNCTION viabilidade_graph.is_project_member(p_project_id uuid)
RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = viabilidade_graph, pg_temp
AS $$
    SELECT EXISTS (
        SELECT 1
        FROM viabilidade_graph.project_operadores po
        JOIN viabilidade_graph.operadores o ON o.id = po.operador_id
        WHERE po.project_id = p_project_id
          AND o.user_id = auth.uid()
          AND o.ativo
    );
$$;

-- Usada nas policies e, via RPC, pela API: uma regra só para os dois caminhos.
CREATE OR REPLACE FUNCTION viabilidade_graph.acesso_projeto(p_project_id uuid)
RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = viabilidade_graph, pg_temp
AS $$
    SELECT viabilidade_graph.nivel_operador() >= 3
        OR viabilidade_graph.is_project_member(p_project_id);
$$;

CREATE OR REPLACE FUNCTION viabilidade_graph.sou_responsavel(p_responsavel text)
RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = viabilidade_graph, pg_temp
AS $$
    SELECT viabilidade_graph.nivel_operador() >= 3
        OR EXISTS (
            SELECT 1 FROM viabilidade_graph.operadores o
            WHERE o.user_id = auth.uid() AND o.ativo
              AND lower(btrim(p_responsavel)) IN (lower(btrim(o.nome)), lower(btrim(o.email)))
              AND btrim(p_responsavel) <> ''
        );
$$;

REVOKE ALL ON FUNCTION viabilidade_graph.is_project_member(uuid),
                       viabilidade_graph.acesso_projeto(uuid),
                       viabilidade_graph.sou_responsavel(text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION viabilidade_graph.is_project_member(uuid),
                          viabilidade_graph.acesso_projeto(uuid),
                          viabilidade_graph.sou_responsavel(text) TO authenticated, service_role;

-- 3. Posse inicial a partir dos responsáveis atuais ----------------------------
INSERT INTO viabilidade_graph.project_operadores (project_id, operador_id, papel_no_projeto, granted_by)
SELECT DISTINCT p.project_id, o.id, 'responsavel', 'migration 021'
FROM viabilidade_graph.processos p
JOIN viabilidade_graph.operadores o
  ON o.ativo AND btrim(p.responsavel) <> ''
 AND lower(btrim(p.responsavel)) IN (lower(btrim(o.nome)), lower(btrim(o.email)))
ON CONFLICT DO NOTHING;

-- 4. projects: a API lê e atualiza o checklist com o JWT do operador ------------
-- Sem policy, essas leituras voltavam vazias: abrir processo dava "Projeto não
-- encontrado" e o detalhe vinha sem os dados do projeto.
REVOKE ALL ON viabilidade_graph.projects FROM anon, authenticated;
GRANT SELECT, UPDATE (documentacao_status) ON viabilidade_graph.projects TO authenticated;
DROP POLICY IF EXISTS projects_le_por_acesso ON viabilidade_graph.projects;
CREATE POLICY projects_le_por_acesso ON viabilidade_graph.projects
  FOR SELECT TO authenticated USING (viabilidade_graph.acesso_projeto(id));
DROP POLICY IF EXISTS projects_checklist_por_acesso ON viabilidade_graph.projects;
CREATE POLICY projects_checklist_por_acesso ON viabilidade_graph.projects
  FOR UPDATE TO authenticated
  USING ((SELECT viabilidade_graph.nivel_operador()) >= 2 AND viabilidade_graph.acesso_projeto(id))
  WITH CHECK ((SELECT viabilidade_graph.nivel_operador()) >= 2 AND viabilidade_graph.acesso_projeto(id));

-- 5. processos: fila + os próprios ---------------------------------------------
-- O CHECK impede atribuir processo a terceiro sem ser gestão.
DROP POLICY IF EXISTS processos_equipe ON viabilidade_graph.processos;
DROP POLICY IF EXISTS processos_fila_ou_meus ON viabilidade_graph.processos;
CREATE POLICY processos_fila_ou_meus ON viabilidade_graph.processos
  FOR ALL TO authenticated
  USING ((SELECT viabilidade_graph.nivel_operador()) >= 1
         AND (responsavel IS NULL OR viabilidade_graph.sou_responsavel(responsavel)))
  WITH CHECK ((SELECT viabilidade_graph.nivel_operador()) >= 1
         AND (responsavel IS NULL OR viabilidade_graph.sou_responsavel(responsavel)));

-- As tabelas filhas herdam a decisão: o EXISTS passa pelo RLS de `processos`.
DROP POLICY IF EXISTS proc_mov_equipe ON viabilidade_graph.processo_movimentacoes;
DROP POLICY IF EXISTS proc_mov_do_processo ON viabilidade_graph.processo_movimentacoes;
CREATE POLICY proc_mov_do_processo ON viabilidade_graph.processo_movimentacoes
  FOR ALL TO authenticated
  USING (EXISTS (SELECT 1 FROM viabilidade_graph.processos p WHERE p.id = processo_id))
  WITH CHECK (EXISTS (SELECT 1 FROM viabilidade_graph.processos p WHERE p.id = processo_id));

-- 6. Anexos e arquivos: só depois de assumir (fila não abre documento) ----------
-- RESTRICTIVE soma-se às policies por papel da 019, sem reescrevê-las.
DROP POLICY IF EXISTS proc_anexos_do_responsavel ON viabilidade_graph.processo_anexos;
CREATE POLICY proc_anexos_do_responsavel ON viabilidade_graph.processo_anexos
  AS RESTRICTIVE FOR ALL TO authenticated
  USING (EXISTS (SELECT 1 FROM viabilidade_graph.processos p
                 WHERE p.id = processo_id AND viabilidade_graph.sou_responsavel(coalesce(p.responsavel, ''))))
  WITH CHECK (EXISTS (SELECT 1 FROM viabilidade_graph.processos p
                 WHERE p.id = processo_id AND viabilidade_graph.sou_responsavel(coalesce(p.responsavel, ''))));

-- O caminho do arquivo começa pelo id do processo (processos.salvar_anexo).
DROP POLICY IF EXISTS anexos_do_responsavel ON storage.objects;
CREATE POLICY anexos_do_responsavel ON storage.objects
  AS RESTRICTIVE FOR ALL TO authenticated
  USING (bucket_id <> 'processos-anexos' OR EXISTS (
      SELECT 1 FROM viabilidade_graph.processos p
      WHERE p.id::text = split_part(name, '/', 1)
        AND viabilidade_graph.sou_responsavel(coalesce(p.responsavel, ''))))
  WITH CHECK (bucket_id <> 'processos-anexos' OR EXISTS (
      SELECT 1 FROM viabilidade_graph.processos p
      WHERE p.id::text = split_part(name, '/', 1)
        AND viabilidade_graph.sou_responsavel(coalesce(p.responsavel, ''))));
