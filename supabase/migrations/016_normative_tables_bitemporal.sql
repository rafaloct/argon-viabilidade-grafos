-- Migration: 016_normative_tables_bitemporal.sql
-- FILA-RTC-01: tabelas normativas bitemporais (docs/AGENDA-PESQUISA-2026-11-26.md §FILA-RTC-01)
--
-- Modelagem bitemporal dos parâmetros normativos da Reforma Tributária do
-- Consumo e do ICMS modal por UF:
--   * valid_at TSTZRANGE — tempo de VIGÊNCIA (quando a norma vale no mundo);
--   * tx_at    TSTZRANGE — tempo de TRANSAÇÃO (quando o registro entrou na base);
--   * EXCLUDE USING gist (chave WITH =, valid_at WITH &&) — a mesma chave não
--     pode ter duas linhas com vigências sobrepostas (integridade temporal
--     garantida pelo banco, não pela aplicação);
--   * source_url + normative_act — proveniência oficial (fonte primária);
--   * payload_sha256 — SHA-256 do JSON canônico da coluna valor (integridade);
--   * revalidate_after — data após a qual a linha deve ser revalidada na fonte
--     (ex.: alíquota de referência do IVA a fixar até 15/12/2026).
--
-- O motor NÃO lê esta tabela em runtime (snapshot offline em src/rtc_data/
-- permanece a fonte de cálculo — guardrail do plano RTC); a tabela é o
-- registro versionado e auditável dos parâmetros legais.
--
-- As linhas-semente abaixo são geradas por src/rtc_tables.normative_seed_rows()
-- (fonte única de verdade — o teste FILA-RTC-01 confere cada chave e cada
-- payload_sha256 literal neste arquivo).

CREATE SCHEMA IF NOT EXISTS viabilidade_graph;

-- btree_gist é requisito para EXCLUDE com coluna de texto (chave WITH =)
CREATE EXTENSION IF NOT EXISTS btree_gist;

CREATE TABLE IF NOT EXISTS viabilidade_graph.normative_tables (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    chave TEXT NOT NULL,
    valor JSONB NOT NULL,
    valid_at TSTZRANGE NOT NULL
        CHECK (lower(valid_at) IS NOT NULL AND NOT isempty(valid_at)),
    tx_at TSTZRANGE NOT NULL DEFAULT tstzrange(now(), 'infinity'::timestamptz)
        CHECK (lower(tx_at) IS NOT NULL AND NOT isempty(tx_at)),
    source_url TEXT NOT NULL,
    normative_act TEXT NOT NULL,
    payload_sha256 CHAR(64) NOT NULL,
    revalidate_after TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    -- Nenhuma vigência sobreposta para a mesma chave (intervalos [) adjacentes OK)
    CONSTRAINT normative_tables_no_overlap_valid_at
        EXCLUDE USING gist (chave WITH =, valid_at WITH &&)
);

CREATE INDEX IF NOT EXISTS idx_normative_tables_revalidate
    ON viabilidade_graph.normative_tables (revalidate_after)
    WHERE revalidate_after IS NOT NULL;

GRANT USAGE ON SCHEMA viabilidade_graph TO anon, authenticated, service_role;
GRANT SELECT ON viabilidade_graph.normative_tables TO anon, authenticated;
GRANT ALL PRIVILEGES ON viabilidade_graph.normative_tables TO service_role;

ALTER TABLE viabilidade_graph.normative_tables ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "allow_public_read_normative_tables" ON viabilidade_graph.normative_tables;
CREATE POLICY "allow_public_read_normative_tables"
    ON viabilidade_graph.normative_tables
    FOR SELECT
    TO anon, authenticated, service_role
    USING (true);

DROP POLICY IF EXISTS "service_role_full_access_normative_tables" ON viabilidade_graph.normative_tables;
CREATE POLICY "service_role_full_access_normative_tables"
    ON viabilidade_graph.normative_tables
    FOR ALL
    TO service_role
    USING (true)
    WITH CHECK (true);

-- Convergência bitemporal da tabela de custos de referência (DATA-1):
-- valid_at/tx_at e proveniência normativa passam a existir também em
-- cost_reference (payload_sha256 espelha o hash SHA-256 já versionado;
-- tx_at espelha o instante de coleta fetched_at). Sem EXCLUDE aqui:
-- re-coletas da mesma fonte/período são legítimas (dedup é pela coluna hash).
ALTER TABLE viabilidade_graph.cost_reference
    ADD COLUMN IF NOT EXISTS valid_at TSTZRANGE,
    ADD COLUMN IF NOT EXISTS tx_at TSTZRANGE,
    ADD COLUMN IF NOT EXISTS source_url TEXT,
    ADD COLUMN IF NOT EXISTS normative_act TEXT,
    ADD COLUMN IF NOT EXISTS payload_sha256 CHAR(64),
    ADD COLUMN IF NOT EXISTS revalidate_after TIMESTAMPTZ;

UPDATE viabilidade_graph.cost_reference
SET payload_sha256 = hash,
    source_url = url,
    tx_at = tstzrange(fetched_at, 'infinity'::timestamptz)
WHERE payload_sha256 IS NULL OR tx_at IS NULL OR source_url IS NULL;

-- ============================================================================
-- Seed — parâmetros normativos RTC/ICMS (gerado por
-- src/rtc_tables.normative_seed_rows(); NÃO editar manualmente)
-- ============================================================================
INSERT INTO viabilidade_graph.normative_tables
    (chave, valor, valid_at, source_url, normative_act, payload_sha256, revalidate_after)
SELECT v.chave, v.valor, v.valid_at, v.source_url, v.normative_act, v.payload_sha256, v.revalidate_after::timestamptz
FROM (VALUES
    ('rtc.aliquota_teste_2026.cbs', '{"aliquota":0.009,"tributo":"CBS"}'::jsonb, tstzrange('2026-01-01T00:00:00+00:00', '2027-01-01T00:00:00+00:00', '[)'), 'https://www.planalto.gov.br/ccivil_03/leis/lcp/lcp214.htm', 'EC nº 132/2023 (ADCT — ano-teste 2026) + LC nº 214/2025, arts. 343-348; LC nº 227/2026 — CBS 0,9% / IBS 0,1% integralmente compensáveis', 'be68a46eed662d633c985b4a97cb11f44688cf22affe11def4a4aecbbc0dac90', '2026-12-15T00:00:00+00:00'),
    ('rtc.aliquota_teste_2026.ibs_uf', '{"aliquota":0.001,"tributo":"IBS-UF"}'::jsonb, tstzrange('2026-01-01T00:00:00+00:00', '2027-01-01T00:00:00+00:00', '[)'), 'https://www.planalto.gov.br/ccivil_03/leis/lcp/lcp214.htm', 'EC nº 132/2023 (ADCT — ano-teste 2026) + LC nº 214/2025, arts. 343-348; LC nº 227/2026 — CBS 0,9% / IBS 0,1% integralmente compensáveis', 'b9732c90d6d9fd00b51688b9ff1d6eb9a3fa73c6930cf8de6d081904b228de04', '2026-12-15T00:00:00+00:00'),
    ('rtc.aliquota_teste_2026.ibs_mun', '{"aliquota":0.0,"tributo":"IBS-Mun"}'::jsonb, tstzrange('2026-01-01T00:00:00+00:00', '2027-01-01T00:00:00+00:00', '[)'), 'https://www.planalto.gov.br/ccivil_03/leis/lcp/lcp214.htm', 'EC nº 132/2023 (ADCT — ano-teste 2026) + LC nº 214/2025, arts. 343-348; LC nº 227/2026 — CBS 0,9% / IBS 0,1% integralmente compensáveis', '570076caf2b53e4a510e2baaa4e5e6a4653b61d82814eb3edf31a0926b1da6f5', '2026-12-15T00:00:00+00:00'),
    ('rtc.cbs.desconto_transicao_2027_2028', '{"desconto_pp":0.001,"tributo":"CBS"}'::jsonb, tstzrange('2027-01-01T00:00:00+00:00', '2029-01-01T00:00:00+00:00', '[)'), 'https://www.planalto.gov.br/ccivil_03/leis/lcp/lcp214.htm', 'LC nº 214/2025, art. 347 — CBS na alíquota de referência menos 0,1 p.p. em 2027-2028', 'cee84518f10eefd4bf745c5530b1bd7b68244be03ceef499f67fcf2bebed96e5', '2026-12-15T00:00:00+00:00'),
    ('rtc.ibs_teste_2027_2028.ibs_uf', '{"aliquota":0.0005,"tributo":"IBS-UF"}'::jsonb, tstzrange('2027-01-01T00:00:00+00:00', '2029-01-01T00:00:00+00:00', '[)'), 'https://www.planalto.gov.br/ccivil_03/leis/lcp/lcp214.htm', 'LC nº 214/2025, art. 347 — IBS 0,1% (0,05% UF + 0,05% município) em 2027-2028', 'b0dac09a3e66e1dfe224e77b63054a4701bd944496eb482a099d38bd52065c15', '2026-12-15T00:00:00+00:00'),
    ('rtc.ibs_teste_2027_2028.ibs_mun', '{"aliquota":0.0005,"tributo":"IBS-Mun"}'::jsonb, tstzrange('2027-01-01T00:00:00+00:00', '2029-01-01T00:00:00+00:00', '[)'), 'https://www.planalto.gov.br/ccivil_03/leis/lcp/lcp214.htm', 'LC nº 214/2025, art. 347 — IBS 0,1% (0,05% UF + 0,05% município) em 2027-2028', 'd7abeedb155cb47a0f989dc48a85a58ab4f07b14ab6a1ee4ed7f147fd3c9f758', '2026-12-15T00:00:00+00:00'),
    ('rtc.transicao.icms_iss_fator.2029', '{"fator_vigente":0.9,"tributo":"ICMS/ISS"}'::jsonb, tstzrange('2029-01-01T00:00:00+00:00', '2030-01-01T00:00:00+00:00', '[)'), 'https://www.planalto.gov.br/ccivil_03/leis/lcp/lcp214.htm', 'LC nº 214/2025, art. 344 — redução progressiva de ICMS/ISS (90%→60%) e extinção em 2033', '1e49abe6697f9ee608fde337d09542d05df9909f5c935e0525e57fb5fe617a88', NULL),
    ('rtc.transicao.icms_iss_fator.2030', '{"fator_vigente":0.8,"tributo":"ICMS/ISS"}'::jsonb, tstzrange('2030-01-01T00:00:00+00:00', '2031-01-01T00:00:00+00:00', '[)'), 'https://www.planalto.gov.br/ccivil_03/leis/lcp/lcp214.htm', 'LC nº 214/2025, art. 344 — redução progressiva de ICMS/ISS (90%→60%) e extinção em 2033', '5bd817f770fafb1fca431a61e34a559750f3ce8e197b4b7aa3bf6d95265b7726', NULL),
    ('rtc.transicao.icms_iss_fator.2031', '{"fator_vigente":0.7,"tributo":"ICMS/ISS"}'::jsonb, tstzrange('2031-01-01T00:00:00+00:00', '2032-01-01T00:00:00+00:00', '[)'), 'https://www.planalto.gov.br/ccivil_03/leis/lcp/lcp214.htm', 'LC nº 214/2025, art. 344 — redução progressiva de ICMS/ISS (90%→60%) e extinção em 2033', 'bcf060139d3309b1bb8ca224ee20381fa2adf577834eb1c6a22c214224d2a880', NULL),
    ('rtc.transicao.icms_iss_fator.2032', '{"fator_vigente":0.6,"tributo":"ICMS/ISS"}'::jsonb, tstzrange('2032-01-01T00:00:00+00:00', '2033-01-01T00:00:00+00:00', '[)'), 'https://www.planalto.gov.br/ccivil_03/leis/lcp/lcp214.htm', 'LC nº 214/2025, art. 344 — redução progressiva de ICMS/ISS (90%→60%) e extinção em 2033', '0ab9a6646a9e12b2615a1b92c6e1d48494502b4154c7ad4b9c98fff07cd789dc', NULL),
    ('rtc.transicao.icms_iss_fator.2033', '{"fator_vigente":0.0,"tributo":"ICMS/ISS"}'::jsonb, tstzrange('2033-01-01T00:00:00+00:00', 'infinity', '[)'), 'https://www.planalto.gov.br/ccivil_03/leis/lcp/lcp214.htm', 'LC nº 214/2025, art. 344 — redução progressiva de ICMS/ISS (90%→60%) e extinção em 2033', '43a645b0401ace6f9bd756c5a64a28e663acd5a1c20f649bbbc3f63e80f01208', NULL),
    ('rtc.iva_referencia.trava_ec132', '{"aliquota_referencia_max":0.265,"base":"ADCT art. 127"}'::jsonb, tstzrange('2027-01-01T00:00:00+00:00', 'infinity', '[)'), 'https://www.planalto.gov.br/ccivil_03/constituicao/emendas/emc/emc132.htm', 'EC nº 132/2023, art. 127 do ADCT — trava de 26,5% da carga tributária de referência', '1451fab6acb465013aaa5e520b62be1654f5659d346c4f6b60618491bb06c864', '2026-12-15T00:00:00+00:00'),
    ('icms.modal_uf.AC', '{"aliquota_modal":0.19,"uf":"AC"}'::jsonb, tstzrange('2025-01-01T00:00:00+00:00', 'infinity', '[)'), 'https://www.confaz.fazenda.gov.br/legislacao/aliquotas-e-diferencial-de-aliquotas-por-estados', 'CONFAZ/COMSEFAZ — ''Alíquotas modais praticadas'' (vigência 2025)', '48098e97f550a5dd23d2724eabc00e1b24d90d023a02c2e30d724f96dc1eb5ff', '2027-01-01T00:00:00+00:00'),
    ('icms.modal_uf.AL', '{"aliquota_modal":0.19,"uf":"AL"}'::jsonb, tstzrange('2025-01-01T00:00:00+00:00', 'infinity', '[)'), 'https://www.confaz.fazenda.gov.br/legislacao/aliquotas-e-diferencial-de-aliquotas-por-estados', 'CONFAZ/COMSEFAZ — ''Alíquotas modais praticadas'' (vigência 2025)', 'e6ab3e7dc0f1020b0a43ecd50be8b1563da82876b12da21a763510d4c4042fa1', '2027-01-01T00:00:00+00:00'),
    ('icms.modal_uf.AM', '{"aliquota_modal":0.2,"uf":"AM"}'::jsonb, tstzrange('2025-01-01T00:00:00+00:00', 'infinity', '[)'), 'https://www.confaz.fazenda.gov.br/legislacao/aliquotas-e-diferencial-de-aliquotas-por-estados', 'CONFAZ/COMSEFAZ — ''Alíquotas modais praticadas'' (vigência 2025)', '65bbe00d38f6755ace62023224bb0d8d4da2414aacb15e093cbfafb10d507de6', '2027-01-01T00:00:00+00:00'),
    ('icms.modal_uf.AP', '{"aliquota_modal":0.18,"uf":"AP"}'::jsonb, tstzrange('2025-01-01T00:00:00+00:00', 'infinity', '[)'), 'https://www.confaz.fazenda.gov.br/legislacao/aliquotas-e-diferencial-de-aliquotas-por-estados', 'CONFAZ/COMSEFAZ — ''Alíquotas modais praticadas'' (vigência 2025)', 'cc8e3532fb7c2b1cbd379df30407ae5da4f84d37669277888aed6e16bb28e290', '2027-01-01T00:00:00+00:00'),
    ('icms.modal_uf.BA', '{"aliquota_modal":0.205,"uf":"BA"}'::jsonb, tstzrange('2025-01-01T00:00:00+00:00', 'infinity', '[)'), 'https://www.confaz.fazenda.gov.br/legislacao/aliquotas-e-diferencial-de-aliquotas-por-estados', 'CONFAZ/COMSEFAZ — ''Alíquotas modais praticadas'' (vigência 2025)', '23e1be2139a828573fc83b7d4bd1e708deaacdc6e9c8b847ae224ec391e219d5', '2027-01-01T00:00:00+00:00'),
    ('icms.modal_uf.CE', '{"aliquota_modal":0.2,"uf":"CE"}'::jsonb, tstzrange('2025-01-01T00:00:00+00:00', 'infinity', '[)'), 'https://www.confaz.fazenda.gov.br/legislacao/aliquotas-e-diferencial-de-aliquotas-por-estados', 'CONFAZ/COMSEFAZ — ''Alíquotas modais praticadas'' (vigência 2025)', 'f9a7ff604d58e7d23d55d0024f839f97091b7589e8aa87290550f774f010feb8', '2027-01-01T00:00:00+00:00'),
    ('icms.modal_uf.DF', '{"aliquota_modal":0.2,"uf":"DF"}'::jsonb, tstzrange('2025-01-01T00:00:00+00:00', 'infinity', '[)'), 'https://www.confaz.fazenda.gov.br/legislacao/aliquotas-e-diferencial-de-aliquotas-por-estados', 'CONFAZ/COMSEFAZ — ''Alíquotas modais praticadas'' (vigência 2025)', 'e31b39c48b7868fc758825fe8f08b3239a09a346487e796cf7f24921451deb06', '2027-01-01T00:00:00+00:00'),
    ('icms.modal_uf.ES', '{"aliquota_modal":0.17,"uf":"ES"}'::jsonb, tstzrange('2025-01-01T00:00:00+00:00', 'infinity', '[)'), 'https://www.confaz.fazenda.gov.br/legislacao/aliquotas-e-diferencial-de-aliquotas-por-estados', 'CONFAZ/COMSEFAZ — ''Alíquotas modais praticadas'' (vigência 2025)', '35a0484a9da9f92b39088f3df86ebcd4772dbf77638475acd388dcfd00309df5', '2027-01-01T00:00:00+00:00'),
    ('icms.modal_uf.GO', '{"aliquota_modal":0.19,"uf":"GO"}'::jsonb, tstzrange('2025-01-01T00:00:00+00:00', 'infinity', '[)'), 'https://www.confaz.fazenda.gov.br/legislacao/aliquotas-e-diferencial-de-aliquotas-por-estados', 'CONFAZ/COMSEFAZ — ''Alíquotas modais praticadas'' (vigência 2025)', 'ace16f02716e0d461eb28f1ac6dca4d5083c29904158df7271f9a4a6fd705d23', '2027-01-01T00:00:00+00:00'),
    ('icms.modal_uf.MA', '{"aliquota_modal":0.23,"uf":"MA"}'::jsonb, tstzrange('2025-01-01T00:00:00+00:00', 'infinity', '[)'), 'https://www.confaz.fazenda.gov.br/legislacao/aliquotas-e-diferencial-de-aliquotas-por-estados', 'CONFAZ/COMSEFAZ — ''Alíquotas modais praticadas'' (vigência 2025)', '21654978269202fa6e2cd413a1ef71c892d88b933f8a134f4ca60d914621b4a4', '2027-01-01T00:00:00+00:00'),
    ('icms.modal_uf.MG', '{"aliquota_modal":0.18,"uf":"MG"}'::jsonb, tstzrange('2025-01-01T00:00:00+00:00', 'infinity', '[)'), 'https://www.confaz.fazenda.gov.br/legislacao/aliquotas-e-diferencial-de-aliquotas-por-estados', 'CONFAZ/COMSEFAZ — ''Alíquotas modais praticadas'' (vigência 2025)', 'f9ca8f6cd555d233671d5323154b7f9e795442f59cf889144eefb29e676962e5', '2027-01-01T00:00:00+00:00'),
    ('icms.modal_uf.MS', '{"aliquota_modal":0.17,"uf":"MS"}'::jsonb, tstzrange('2025-01-01T00:00:00+00:00', 'infinity', '[)'), 'https://www.confaz.fazenda.gov.br/legislacao/aliquotas-e-diferencial-de-aliquotas-por-estados', 'CONFAZ/COMSEFAZ — ''Alíquotas modais praticadas'' (vigência 2025)', '5dca8e7243eb6f6e29f73aef1ecfa15963f76d71b15b5a41e73e56799a1c5a55', '2027-01-01T00:00:00+00:00'),
    ('icms.modal_uf.MT', '{"aliquota_modal":0.17,"uf":"MT"}'::jsonb, tstzrange('2025-01-01T00:00:00+00:00', 'infinity', '[)'), 'https://www.confaz.fazenda.gov.br/legislacao/aliquotas-e-diferencial-de-aliquotas-por-estados', 'CONFAZ/COMSEFAZ — ''Alíquotas modais praticadas'' (vigência 2025)', '6370aae42538673308a6ea6ff1ae4c814043ae4c77624c1c6e532d40e044d84f', '2027-01-01T00:00:00+00:00'),
    ('icms.modal_uf.PA', '{"aliquota_modal":0.19,"uf":"PA"}'::jsonb, tstzrange('2025-01-01T00:00:00+00:00', 'infinity', '[)'), 'https://www.confaz.fazenda.gov.br/legislacao/aliquotas-e-diferencial-de-aliquotas-por-estados', 'CONFAZ/COMSEFAZ — ''Alíquotas modais praticadas'' (vigência 2025)', '6c7e7bec6fdb4f31a3360b8549ba496f8a86f193e6f07347222759b23d34856d', '2027-01-01T00:00:00+00:00'),
    ('icms.modal_uf.PB', '{"aliquota_modal":0.2,"uf":"PB"}'::jsonb, tstzrange('2025-01-01T00:00:00+00:00', 'infinity', '[)'), 'https://www.confaz.fazenda.gov.br/legislacao/aliquotas-e-diferencial-de-aliquotas-por-estados', 'CONFAZ/COMSEFAZ — ''Alíquotas modais praticadas'' (vigência 2025)', 'e734b981af038481a0cdd55d53a8894e498cbd40191f92ba4b238310afdae9b6', '2027-01-01T00:00:00+00:00'),
    ('icms.modal_uf.PE', '{"aliquota_modal":0.205,"uf":"PE"}'::jsonb, tstzrange('2025-01-01T00:00:00+00:00', 'infinity', '[)'), 'https://www.confaz.fazenda.gov.br/legislacao/aliquotas-e-diferencial-de-aliquotas-por-estados', 'CONFAZ/COMSEFAZ — ''Alíquotas modais praticadas'' (vigência 2025)', '9e16660644b7b179389624e55dc761bfc5f538486ce5749d49d9da2851cb1e1d', '2027-01-01T00:00:00+00:00'),
    ('icms.modal_uf.PI', '{"aliquota_modal":0.225,"uf":"PI"}'::jsonb, tstzrange('2025-01-01T00:00:00+00:00', 'infinity', '[)'), 'https://www.confaz.fazenda.gov.br/legislacao/aliquotas-e-diferencial-de-aliquotas-por-estados', 'CONFAZ/COMSEFAZ — ''Alíquotas modais praticadas'' (vigência 2025)', 'cc6d0b6324bba72f98ca631b2dca20cc1de1964825ccd39d466f6b7e06510b00', '2027-01-01T00:00:00+00:00'),
    ('icms.modal_uf.PR', '{"aliquota_modal":0.195,"uf":"PR"}'::jsonb, tstzrange('2025-01-01T00:00:00+00:00', 'infinity', '[)'), 'https://www.confaz.fazenda.gov.br/legislacao/aliquotas-e-diferencial-de-aliquotas-por-estados', 'CONFAZ/COMSEFAZ — ''Alíquotas modais praticadas'' (vigência 2025)', 'b4883627254498b343f12f6199b8b60b18c1223f220af547c70b8300c3cf3e45', '2027-01-01T00:00:00+00:00'),
    ('icms.modal_uf.RJ', '{"aliquota_modal":0.2,"uf":"RJ"}'::jsonb, tstzrange('2025-01-01T00:00:00+00:00', 'infinity', '[)'), 'https://www.confaz.fazenda.gov.br/legislacao/aliquotas-e-diferencial-de-aliquotas-por-estados', 'CONFAZ/COMSEFAZ — ''Alíquotas modais praticadas'' (vigência 2025)', '1414757f74de5354f449b31267f9ac31d97e06401a095f4ccd02a1f1cba9c3ec', '2027-01-01T00:00:00+00:00'),
    ('icms.modal_uf.RN', '{"aliquota_modal":0.2,"uf":"RN"}'::jsonb, tstzrange('2025-01-01T00:00:00+00:00', 'infinity', '[)'), 'https://www.confaz.fazenda.gov.br/legislacao/aliquotas-e-diferencial-de-aliquotas-por-estados', 'CONFAZ/COMSEFAZ — ''Alíquotas modais praticadas'' (vigência 2025)', 'cb1a1fbe2f174d2448a16021d9047ab856104b6506ae8e86d200670802b80736', '2027-01-01T00:00:00+00:00'),
    ('icms.modal_uf.RO', '{"aliquota_modal":0.195,"uf":"RO"}'::jsonb, tstzrange('2025-01-01T00:00:00+00:00', 'infinity', '[)'), 'https://www.confaz.fazenda.gov.br/legislacao/aliquotas-e-diferencial-de-aliquotas-por-estados', 'CONFAZ/COMSEFAZ — ''Alíquotas modais praticadas'' (vigência 2025)', '34ef0f55cc060918634d06378824e2a299f35429a00498ea2ce5ebe0e6d26753', '2027-01-01T00:00:00+00:00'),
    ('icms.modal_uf.RR', '{"aliquota_modal":0.2,"uf":"RR"}'::jsonb, tstzrange('2025-01-01T00:00:00+00:00', 'infinity', '[)'), 'https://www.confaz.fazenda.gov.br/legislacao/aliquotas-e-diferencial-de-aliquotas-por-estados', 'CONFAZ/COMSEFAZ — ''Alíquotas modais praticadas'' (vigência 2025)', 'b0f44731502ba29408a18edea831f222362198c0c8bc6619d3b735130874246c', '2027-01-01T00:00:00+00:00'),
    ('icms.modal_uf.RS', '{"aliquota_modal":0.17,"uf":"RS"}'::jsonb, tstzrange('2025-01-01T00:00:00+00:00', 'infinity', '[)'), 'https://www.confaz.fazenda.gov.br/legislacao/aliquotas-e-diferencial-de-aliquotas-por-estados', 'CONFAZ/COMSEFAZ — ''Alíquotas modais praticadas'' (vigência 2025)', '6b977beccd377b759b97fc31d6f4fe76b7e3d7559808f578073a0f77a3d76f28', '2027-01-01T00:00:00+00:00'),
    ('icms.modal_uf.SC', '{"aliquota_modal":0.17,"uf":"SC"}'::jsonb, tstzrange('2025-01-01T00:00:00+00:00', 'infinity', '[)'), 'https://www.confaz.fazenda.gov.br/legislacao/aliquotas-e-diferencial-de-aliquotas-por-estados', 'CONFAZ/COMSEFAZ — ''Alíquotas modais praticadas'' (vigência 2025)', '6d308343eb3ecfab2e932b63e72a3dd4a70a5260896c938b663992d3b053ce57', '2027-01-01T00:00:00+00:00'),
    ('icms.modal_uf.SE', '{"aliquota_modal":0.19,"uf":"SE"}'::jsonb, tstzrange('2025-01-01T00:00:00+00:00', 'infinity', '[)'), 'https://www.confaz.fazenda.gov.br/legislacao/aliquotas-e-diferencial-de-aliquotas-por-estados', 'CONFAZ/COMSEFAZ — ''Alíquotas modais praticadas'' (vigência 2025)', 'de7bdbf84b33191c44cbac0bcdf8616647f672821f641183230234e570603d82', '2027-01-01T00:00:00+00:00'),
    ('icms.modal_uf.SP', '{"aliquota_modal":0.18,"uf":"SP"}'::jsonb, tstzrange('2025-01-01T00:00:00+00:00', 'infinity', '[)'), 'https://www.confaz.fazenda.gov.br/legislacao/aliquotas-e-diferencial-de-aliquotas-por-estados', 'CONFAZ/COMSEFAZ — ''Alíquotas modais praticadas'' (vigência 2025)', 'a2e13e52ab8fb29822d3abcb140d84cd83d42b17470a7bd453db83e3b9d84a50', '2027-01-01T00:00:00+00:00'),
    ('icms.modal_uf.TO', '{"aliquota_modal":0.2,"uf":"TO"}'::jsonb, tstzrange('2023-04-01T00:00:00+00:00', 'infinity', '[)'), 'https://www.confaz.fazenda.gov.br/legislacao/aliquotas-e-diferencial-de-aliquotas-por-estados', 'Lei nº 4.141/2023 (TO) — art. 27, II, da Lei nº 1.287/2001: modal 20%', '7f5207d494fddafd8ddde50c3272404a85eb690439b0aa4939b8e034832fcf75', '2027-01-01T00:00:00+00:00')
) AS v(chave, valor, valid_at, source_url, normative_act, payload_sha256, revalidate_after)
WHERE NOT EXISTS (
    SELECT 1 FROM viabilidade_graph.normative_tables n WHERE n.chave = v.chave
);
