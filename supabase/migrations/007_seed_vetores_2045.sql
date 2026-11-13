-- Migration: 007_seed_vetores_2045.sql
-- Semeia os vetores Tocantins 2045 referenciados pelos presets (FK
-- projects.vetor_tocantins_2045_code → strategic_vectors.vector_code).
-- Sem eles, todo preset que não seja o Charque falha no insert com
-- violação de FK → HTTP 502 mascarado pelo gateway (bug 2026-11-13).

INSERT INTO viabilidade_graph.strategic_vectors
    (vector_code, horizon_cycle, eixo_estrategico, area_tematica, descricao,
     instituicoes_ancoras, metadata)
SELECT v.vector_code, v.horizon_cycle, v.eixo_estrategico, v.area_tematica,
       v.descricao, v.instituicoes_ancoras, v.metadata
FROM (VALUES
    ('TO2045_AGREGACAO_VALOR_REGIONAL', 'TOCANTINS_2045',
     'Diversificação Produtiva, Vocações Regionais e Sofisticação Econômica',
     'Agroindústria 4.0 e Arranjos Produtivos Locais',
     'Agregação de valor regional: rastreabilidade animal, carnes especiais, derivados nobres de soja/milho e piscicultura intensiva nos reservatórios do Tocantins.',
     ARRAY['SICS-TO', 'UNITINS', 'UFT', 'FAPTO', 'BASA/FNO', 'Ruraltins', 'Embrapa']::text[],
     '{"fonte": "docs/vault/02_PLANO_TOCANTINS_2045_E_TERRITORIO.md"}'::jsonb),
    ('TO2045_SUSTENTABILIDADE_TRANSICAO', 'TOCANTINS_2045',
     'Sustentabilidade Ambiental, Bioeconomia e Transição Energética',
     'Sustentabilidade, Bioeconomia e Energia Solar',
     'Sustentabilidade e transição: geração distribuída fotovoltaica, bioenergia a partir de resíduos, créditos de carbono florestal e agricultura de baixo carbono (Plano ABC+).',
     ARRAY['SICS-TO', 'UNITINS', 'UFT', 'FAPTO', 'Naturatins', 'Energisa']::text[],
     '{"fonte": "docs/vault/02_PLANO_TOCANTINS_2045_E_TERRITORIO.md"}'::jsonb)
) AS v(vector_code, horizon_cycle, eixo_estrategico, area_tematica, descricao,
       instituicoes_ancoras, metadata)
WHERE NOT EXISTS (
    SELECT 1 FROM viabilidade_graph.strategic_vectors sv
    WHERE sv.vector_code = v.vector_code
);
