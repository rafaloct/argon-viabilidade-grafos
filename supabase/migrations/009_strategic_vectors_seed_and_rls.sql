-- Migration: 009_strategic_vectors_seed_and_rls.sql
-- Versiona a tabela viabilidade_graph.strategic_vectors, o vínculo FK em
-- projects.vetor_tocantins_2045_code, o seed idempotente dos 6 vetores
-- fundacionais (TO1993_* e TO2045_DIVERSIFICACAO_SOFISTICACAO) e as policies
-- RLS de leitura pública / escrita restrita a service_role.
-- Os 2 vetores complementares (TO2045_AGREGACAO_VALOR_REGIONAL e
-- TO2045_SUSTENTABILIDADE_TRANSICAO) permanecem versionados na migration 007.

CREATE SCHEMA IF NOT EXISTS viabilidade_graph;

CREATE TABLE IF NOT EXISTS viabilidade_graph.strategic_vectors (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    vector_code TEXT NOT NULL UNIQUE,
    horizon_cycle TEXT NOT NULL,
    eixo_estrategico TEXT NOT NULL,
    area_tematica TEXT NOT NULL,
    descricao TEXT NOT NULL,
    investimento_estimado_usd_mi NUMERIC,
    multiplicador_emprego_estimado INTEGER,
    instituicoes_ancoras TEXT[] NOT NULL DEFAULT '{}'::text[],
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Garante a coluna FK em projects para instalações limpas a partir de 001
ALTER TABLE viabilidade_graph.projects
    ADD COLUMN IF NOT EXISTS vetor_tocantins_2045_code TEXT
    REFERENCES viabilidade_graph.strategic_vectors(vector_code);

-- Seed idempotente dos 6 vetores estratégicos fundacionais (1993-2010 + 2045)
INSERT INTO viabilidade_graph.strategic_vectors (
    vector_code,
    horizon_cycle,
    eixo_estrategico,
    area_tematica,
    descricao,
    investimento_estimado_usd_mi,
    multiplicador_emprego_estimado,
    instituicoes_ancoras,
    metadata
)
SELECT
    v.vector_code,
    v.horizon_cycle,
    v.eixo_estrategico,
    v.area_tematica,
    v.descricao,
    v.investimento_estimado_usd_mi,
    v.multiplicador_emprego_estimado,
    v.instituicoes_ancoras,
    v.metadata
FROM (VALUES
    (
        'TO1993_INFRA_INTERMODAL',
        'PLANO_1993_2010',
        'Eixo Vertical (Produtividade & Exportação)',
        '1. Infraestrutura (Transporte, Energia e Comunicações)',
        'Ferrovia Norte-Sul (US$ 100M), BR-235 (US$ 42M), BR-242 (US$ 66.6M), Hidrovia do Tocantins 550km (US$ 9.52M), LT Imperatriz-Porto Franco (US$ 8.41M) e Teletins. Redução de US$ 30/ton no frete para o Porto de Itaqui.',
        226.53::numeric,
        750000,
        ARRAY['Governo do Tocantins', 'ASPLAN', 'VALEC', 'Eletronorte']::text[],
        '{"fonte_documento": "T2D00003.pdf (p. 37-39, 46)", "economia_frete_usd_ton": 30.0, "potencial_hidreletrico_mw": 10500}'::jsonb
    ),
    (
        'TO1993_ZPE_ARAGUAINA',
        'PLANO_1993_2010',
        'Eixo Vertical & Industrial',
        '2. Desenvolvimento Industrial',
        'Implantação da Zona de Processamento de Exportações (ZPE) de Araguaína e estímulo ao parque agroindustrial e minero-industrial (calcário, gipsita, ouro em Almas/Natividade, quartzo de alta pureza para semicondutores).',
        7.0::numeric,
        25000,
        ARRAY['Governo do Tocantins', 'ASPLAN', 'FIETO']::text[],
        '{"fonte_documento": "T2D00003.pdf (p. 18-19, 46)", "ocorrencias_minerais": 29}'::jsonb
    ),
    (
        'TO1993_AGRO_IRRIGACAO_SEQUEIRO',
        'PLANO_1993_2010',
        'Eixo Vertical & Horizontal (+70% Emprego via Pré-Industrialização)',
        '3. Desenvolvimento Agropecuário',
        'Programa Plurianual de Irrigação (107.750 ha: Projeto Javaés US$ 17.5M, Projeto Tocantins US$ 8.0M, Projeto Araguaia US$ 2.1M) e Sequeiro/Soja 150.000 ha com esmagadora e correção de solo (US$ 40.54M + US$ 0.56M estudos). Elevação de 70% no emprego pela agroindustrialização local.',
        68.7::numeric,
        140000,
        ARRAY['Governo do Tocantins', 'ASPLAN', 'Ruraltins', 'Embrapa']::text[],
        '{"fonte_documento": "T2D00003.pdf (p. 41-43, 46)", "potencial_graos_ton": 45000000, "area_agricultavel_ha": 15000000, "produtividade_soja_corrigida_ton_ha": 2.1, "produtividade_milho_corrigida_ton_ha": 4.5}'::jsonb
    ),
    (
        'TO1993_PROGER_SOCIAL',
        'PLANO_1993_2010',
        'Eixo Horizontal (Inclusão Produtiva & Mercado Interno)',
        '4. Desenvolvimento Social (PROGER-TO)',
        'Programa de Geração de Emprego e Renda (metodologia FAO) estruturando mais de 1.000 unidades produtivas comunitárias/cooperativas desconcentradas ao custo de ~US$ 1.000/emprego para erradicação da pobreza.',
        59.4::numeric,
        50000,
        ARRAY['Governo do Tocantins', 'FAO', 'SEBRAE', 'SENAR', 'SENAI', 'SENAC']::text[],
        '{"fonte_documento": "T2D00003.pdf (p. 44-46)", "custo_por_emprego_usd": 1000, "populacao_beneficiada": 200000}'::jsonb
    ),
    (
        'TO1993_ZEE_INSTITUCIONAL',
        'PLANO_1993_2010',
        'Governança, Ciência, Tecnologia e Financiamento',
        '5. Pesquisa, Planejamento (ZEE-TO) e Arquitetura Institucional',
        'Zoneamento Ecológico-Econômico (US$ 7.57M), fortalecimento da UNITINS como polo de CT&I e proposta de criação do Conselho Estadual, Companhia de Desenvolvimento, Banco de Desenvolvimento do Tocantins (alavancagem 15x) e Fundação de Geociências e Economia Aplicada.',
        7.57::numeric,
        5000,
        ARRAY['ASPLAN', 'UNITINS', 'Naturatins', 'IBGE', 'SAE']::text[],
        '{"fonte_documento": "T2D00003.pdf (p. 35-36, 40-41, 46)", "alavancagem_banco_fomento": 15.0}'::jsonb
    ),
    (
        'TO2045_DIVERSIFICACAO_SOFISTICACAO',
        'TOCANTINS_2045',
        'Diversificação Produtiva, Vocações Regionais e Sofisticação Econômica',
        'Planejamento Estratégico Tocantins 2045 (Horizonte 2025-2045)',
        'Iniciativa coordenada pela SICS em parceria com Unitins, UFT e apoio técnico da FAPTO (CDR). Foco em diversificar e sofisticar a matriz econômica, fortalecer vocações regionais, inovação, qualificação humana, sustentabilidade ambiental e redução de desigualdades territoriais.',
        NULL::numeric,
        NULL::integer,
        ARRAY['SICS-TO', 'UNITINS', 'UFT', 'FAPTO', 'CDR', 'BASA/FNO']::text[],
        '{"url_referencia": "https://cdrcentro.org/projetos/tocantins-2045/", "dominios_operacionais": ["https://desenvolveto.ipexdesenvolvimento.cloud", "https://staging-dto.ipexdesenvolvimento.cloud"]}'::jsonb
    )
) AS v(
    vector_code,
    horizon_cycle,
    eixo_estrategico,
    area_tematica,
    descricao,
    investimento_estimado_usd_mi,
    multiplicador_emprego_estimado,
    instituicoes_ancoras,
    metadata
)
WHERE NOT EXISTS (
    SELECT 1
    FROM viabilidade_graph.strategic_vectors sv
    WHERE sv.vector_code = v.vector_code
);

-- Permissões e RLS em strategic_vectors (leitura pública; escrita restrita a service_role)
GRANT USAGE ON SCHEMA viabilidade_graph TO anon, authenticated, service_role;
GRANT SELECT ON viabilidade_graph.strategic_vectors TO anon, authenticated;
GRANT ALL PRIVILEGES ON viabilidade_graph.strategic_vectors TO service_role;

ALTER TABLE viabilidade_graph.strategic_vectors ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "allow_public_read_strategic_vectors" ON viabilidade_graph.strategic_vectors;
CREATE POLICY "allow_public_read_strategic_vectors"
    ON viabilidade_graph.strategic_vectors
    FOR SELECT
    TO anon, authenticated, service_role
    USING (true);

DROP POLICY IF EXISTS "service_role_full_access_strategic_vectors" ON viabilidade_graph.strategic_vectors;
CREATE POLICY "service_role_full_access_strategic_vectors"
    ON viabilidade_graph.strategic_vectors
    FOR ALL
    TO service_role
    USING (true)
    WITH CHECK (true);
