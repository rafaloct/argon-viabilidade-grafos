-- Migration: 013_participantes_arvore_societaria.sql
-- GAP-06: Multi-participantes (titular, sócios, cônjuge, avalistas, anuentes),
-- árvore societária do Grupo Econômico (>= 10% ou ingerência) e estrutura de
-- Capital Social (autorizado, subscrito, integralizado) + dados bancários BASA.
-- Fontes: conhecimento/01-linhas-fomento-basa-elegibilidade.md §2.2;
--         conhecimento/05-planilha-projeto-economico-e-roteiros-basa.md §1 (Blocos 1-3);
--         conhecimento/06-declaracoes-termos-comprovacao-e-dossie-spdoc.md §2;
--         docs/design/MODELO-DADOS-OFICIAL-BASA.md §4.1 & §5.2.
-- Segurança: RLS habilitado; escrita restrita a service_role (padrão pós-M10).
-- AUD-CONF-03: leitura `authenticated` restrita a operadores ativos da equipe
-- (gate mínimo); a migration 014 substitui por posse por projeto
-- (viabilidade_graph.project_operadores + is_project_member).

CREATE SCHEMA IF NOT EXISTS viabilidade_graph;

-- 1. Estrutura de Capital Social e Identificação Societária Complementar (1:1 por projeto)
CREATE TABLE IF NOT EXISTS viabilidade_graph.project_capital_structure (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id UUID NOT NULL UNIQUE REFERENCES viabilidade_graph.projects(id) ON DELETE CASCADE,
    data_constituicao DATE,
    telefone_contato TEXT,
    capital_autorizado_rs NUMERIC(16, 2) CHECK (capital_autorizado_rs IS NULL OR capital_autorizado_rs >= 0),
    capital_subscrito_rs NUMERIC(16, 2) CHECK (capital_subscrito_rs IS NULL OR capital_subscrito_rs >= 0),
    capital_integralizado_rs NUMERIC(16, 2) CHECK (capital_integralizado_rs IS NULL OR capital_integralizado_rs >= 0),
    tipo_participacao TEXT, -- QUOTAS | ACOES_ON | ACOES_PN
    quantidade_quotas_acoes NUMERIC(16, 2) CHECK (quantidade_quotas_acoes IS NULL OR quantidade_quotas_acoes >= 0),
    valor_unitario_rs NUMERIC(16, 4) CHECK (valor_unitario_rs IS NULL OR valor_unitario_rs >= 0),
    lucro_liquido_atual_rs NUMERIC(16, 2),
    patrimonio_liquido_atual_rs NUMERIC(16, 2),
    codigo_agencia_conta TEXT,
    numero_conta_corrente TEXT,
    debito_automatico BOOLEAN,
    rating_externo_agencia TEXT,
    rating_externo_nota TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 2. Multi-Participantes (Titular, Sócios, Cônjuge, Avalistas, Garantidores, Proprietários de Imóvel, Projetista)
CREATE TABLE IF NOT EXISTS viabilidade_graph.project_participants (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id UUID NOT NULL REFERENCES viabilidade_graph.projects(id) ON DELETE CASCADE,
    cpf_cnpj TEXT NOT NULL DEFAULT '',
    nome TEXT NOT NULL,
    tipo_pessoa TEXT NOT NULL DEFAULT 'PF' CHECK (tipo_pessoa IN ('PF', 'PJ')),
    papel TEXT NOT NULL DEFAULT 'SOCIO'
        CHECK (papel IN (
            'TITULAR',
            'SOCIO_ADMINISTRADOR',
            'SOCIO',
            'CONJUGE',
            'AVALISTA',
            'COEMITENTE',
            'GARANTIDOR',
            'PROPRIETARIO_IMOVEL',
            'ASSISTENCIA_TECNICA',
            'CONDOMINO'
        )),
    cargo_funcao TEXT,
    telefone TEXT,
    email TEXT,
    participacao_pct NUMERIC(7, 4) CHECK (participacao_pct IS NULL OR (participacao_pct >= 0 AND participacao_pct <= 100)),
    participacao_rs NUMERIC(16, 2) CHECK (participacao_rs IS NULL OR participacao_rs >= 0),
    estado_civil TEXT CHECK (estado_civil IS NULL OR estado_civil IN ('SOLTEIRO', 'CASADO', 'UNIAO_ESTAVEL', 'DIVORCIADO', 'SEPARADO', 'VIUVO')),
    regime_bens TEXT,
    conjuge_nome TEXT,
    conjuge_cpf TEXT,
    outorga_conjugal_obtida BOOLEAN,
    carta_anuencia_assinada BOOLEAN,
    nao_servidor_federal BOOLEAN,
    endividamento_autorizado BOOLEAN,
    codigo_agencia_conta TEXT,
    numero_conta_corrente TEXT,
    debito_automatico BOOLEAN,
    numero_dap_caf TEXT,
    id_pessoa_basa BIGINT,
    codigo_tipo_participacao_controper INTEGER,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_project_participants_project_id
    ON viabilidade_graph.project_participants (project_id);

CREATE INDEX IF NOT EXISTS idx_project_participants_papel
    ON viabilidade_graph.project_participants (project_id, papel);

-- 3. Árvore Societária do Grupo Econômico (coligadas >= 10% ou função de ingerência)
CREATE TABLE IF NOT EXISTS viabilidade_graph.project_economic_group (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id UUID NOT NULL REFERENCES viabilidade_graph.projects(id) ON DELETE CASCADE,
    cnpj TEXT NOT NULL DEFAULT '',
    razao_social TEXT NOT NULL,
    pct_participacao NUMERIC(7, 4) NOT NULL DEFAULT 0.0000 CHECK (pct_participacao >= 0 AND pct_participacao <= 100),
    ingerencia BOOLEAN NOT NULL DEFAULT FALSE,
    rob_anual_rs NUMERIC(18, 2) NOT NULL DEFAULT 0.00 CHECK (rob_anual_rs >= 0),
    vinculo_societario TEXT,
    qualificada_grupo BOOLEAN GENERATED ALWAYS AS (pct_participacao >= 10.0000 OR ingerencia) STORED,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_project_economic_group_project_id
    ON viabilidade_graph.project_economic_group (project_id);

-- Permissões e RLS (deny anon writes; leitura autenticada; escrita exclusiva service_role)
GRANT USAGE ON SCHEMA viabilidade_graph TO authenticated, service_role;
GRANT SELECT ON
    viabilidade_graph.project_capital_structure,
    viabilidade_graph.project_participants,
    viabilidade_graph.project_economic_group
    TO authenticated;
GRANT ALL PRIVILEGES ON
    viabilidade_graph.project_capital_structure,
    viabilidade_graph.project_participants,
    viabilidade_graph.project_economic_group
    TO service_role;

ALTER TABLE viabilidade_graph.project_capital_structure ENABLE ROW LEVEL SECURITY;
ALTER TABLE viabilidade_graph.project_participants ENABLE ROW LEVEL SECURITY;
ALTER TABLE viabilidade_graph.project_economic_group ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "authenticated_read_project_capital_structure" ON viabilidade_graph.project_capital_structure;
CREATE POLICY "authenticated_read_project_capital_structure"
    ON viabilidade_graph.project_capital_structure
    FOR SELECT
    TO authenticated
    USING (EXISTS (
        SELECT 1
        FROM viabilidade_graph.operadores o
        WHERE o.user_id = auth.uid()
          AND o.ativo
    ));

DROP POLICY IF EXISTS "service_role_full_access_project_capital_structure" ON viabilidade_graph.project_capital_structure;
CREATE POLICY "service_role_full_access_project_capital_structure"
    ON viabilidade_graph.project_capital_structure
    FOR ALL
    TO service_role
    USING (true)
    WITH CHECK (true);

DROP POLICY IF EXISTS "authenticated_read_project_participants" ON viabilidade_graph.project_participants;
CREATE POLICY "authenticated_read_project_participants"
    ON viabilidade_graph.project_participants
    FOR SELECT
    TO authenticated
    USING (EXISTS (
        SELECT 1
        FROM viabilidade_graph.operadores o
        WHERE o.user_id = auth.uid()
          AND o.ativo
    ));

DROP POLICY IF EXISTS "service_role_full_access_project_participants" ON viabilidade_graph.project_participants;
CREATE POLICY "service_role_full_access_project_participants"
    ON viabilidade_graph.project_participants
    FOR ALL
    TO service_role
    USING (true)
    WITH CHECK (true);

DROP POLICY IF EXISTS "authenticated_read_project_economic_group" ON viabilidade_graph.project_economic_group;
CREATE POLICY "authenticated_read_project_economic_group"
    ON viabilidade_graph.project_economic_group
    FOR SELECT
    TO authenticated
    USING (EXISTS (
        SELECT 1
        FROM viabilidade_graph.operadores o
        WHERE o.user_id = auth.uid()
          AND o.ativo
    ));

DROP POLICY IF EXISTS "service_role_full_access_project_economic_group" ON viabilidade_graph.project_economic_group;
CREATE POLICY "service_role_full_access_project_economic_group"
    ON viabilidade_graph.project_economic_group
    FOR ALL
    TO service_role
    USING (true)
    WITH CHECK (true);
