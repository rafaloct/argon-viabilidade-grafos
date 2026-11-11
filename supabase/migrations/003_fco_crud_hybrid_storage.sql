-- ==============================================================================
-- Migration 003: Esquema Relacional Completo FCO / FNO (12 Entidades)
-- Mapeamento das 249 colunas da Plan1 da Planilha de Apoio a Projetos
-- ==============================================================================

CREATE SCHEMA IF NOT EXISTS viabilidade_graph;

-- 1. Tabela-Raiz: projects
CREATE TABLE IF NOT EXISTS viabilidade_graph.projects_fco (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    company_name VARCHAR(255) NOT NULL,
    cnpj_cpf VARCHAR(20) NOT NULL,
    program_code VARCHAR(20) NOT NULL DEFAULT 'FCO', -- FCO ou FNO
    city VARCHAR(100) NOT NULL,
    state VARCHAR(2) NOT NULL DEFAULT 'TO',
    horizon_years INTEGER NOT NULL DEFAULT 6,
    tma_rate NUMERIC(6, 4) NOT NULL DEFAULT 0.1200, -- 12% a.a.
    status VARCHAR(50) NOT NULL DEFAULT 'DRAFT', -- DRAFT, VALIDATED, CARTA_CONSULTA_READY, SUBMITTED, APPROVED
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 2. Itens de Ativo Fixo: fixed_asset_items (Cols G-P)
CREATE TABLE IF NOT EXISTS viabilidade_graph.fixed_asset_items (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id UUID NOT NULL REFERENCES viabilidade_graph.projects_fco(id) ON DELETE CASCADE,
    category VARCHAR(50) NOT NULL, -- REALIZADO, MAQ_EQUIP, MOVEIS, OBRAS_CIVIS
    description VARCHAR(255) NOT NULL,
    qty NUMERIC(12, 2) NOT NULL DEFAULT 1.0,
    unit VARCHAR(20) NOT NULL DEFAULT 'UN',
    unit_price NUMERIC(14, 2) NOT NULL DEFAULT 0.0,
    total_price NUMERIC(14, 2) GENERATED ALWAYS AS (qty * unit_price) STORED,
    quote_file_url TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 3. Regras de Financiamento: financing_rules (Cols Q-U)
CREATE TABLE IF NOT EXISTS viabilidade_graph.financing_rules (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id UUID NOT NULL UNIQUE REFERENCES viabilidade_graph.projects_fco(id) ON DELETE CASCADE,
    own_share_pct NUMERIC(6, 4) NOT NULL DEFAULT 0.2000, -- 20%
    fco_share_pct NUMERIC(6, 4) NOT NULL DEFAULT 0.8000, -- 80%
    wc_cap_pct NUMERIC(6, 4) NOT NULL DEFAULT 0.3000,    -- 30% do fixo financiado
    project_fee_pct NUMERIC(6, 4) NOT NULL DEFAULT 0.0200, -- 2%
    interest_annual NUMERIC(6, 4) NOT NULL DEFAULT 0.0800, -- 8% a.a.
    grace_months_fix INTEGER NOT NULL DEFAULT 24,
    amort_months_fix INTEGER NOT NULL DEFAULT 48,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 4. Cronograma de Financiamento: financing_schedule (Cols V-Z)
CREATE TABLE IF NOT EXISTS viabilidade_graph.financing_schedule (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id UUID NOT NULL REFERENCES viabilidade_graph.projects_fco(id) ON DELETE CASCADE,
    period_code VARCHAR(10) NOT NULL, -- M1..M12, Y2..Y6
    disbursement NUMERIC(14, 2) NOT NULL DEFAULT 0.0,
    amortization NUMERIC(14, 2) NOT NULL DEFAULT 0.0,
    interest NUMERIC(14, 2) NOT NULL DEFAULT 0.0,
    balance NUMERIC(14, 2) NOT NULL DEFAULT 0.0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 5. Garantias: project_guarantees (Col AB)
CREATE TABLE IF NOT EXISTS viabilidade_graph.project_guarantees (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id UUID NOT NULL REFERENCES viabilidade_graph.projects_fco(id) ON DELETE CASCADE,
    guarantee_type VARCHAR(50) NOT NULL, -- AVAL, TERRENO, CONSTRUCAO, MAQUINAS
    description VARCHAR(255) NOT NULL,
    appraised_value NUMERIC(14, 2) NOT NULL DEFAULT 0.0,
    deed_file_url TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 6. Produtos e BOM (Ficha Técnica): products_and_bom (Cols AC-AZ, CE-CF)
CREATE TABLE IF NOT EXISTS viabilidade_graph.products_and_bom (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id UUID NOT NULL REFERENCES viabilidade_graph.projects_fco(id) ON DELETE CASCADE,
    name VARCHAR(100) NOT NULL,
    installed_cap_kg NUMERIC(14, 2) NOT NULL DEFAULT 2000000.0,
    sale_price NUMERIC(10, 2) NOT NULL DEFAULT 2.20,
    is_byproduct BOOLEAN NOT NULL DEFAULT FALSE,
    raw_mat_ratio NUMERIC(8, 4) NOT NULL DEFAULT 1.5400, -- kg MP / kg produto
    sec_mat_ratio NUMERIC(8, 4) NOT NULL DEFAULT 0.0200, -- kg sal / kg produto
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 7. Curva de Rampa de Capacidade: capacity_ramp (Cols AF, AQ, AW)
CREATE TABLE IF NOT EXISTS viabilidade_graph.capacity_ramp (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id UUID NOT NULL REFERENCES viabilidade_graph.projects_fco(id) ON DELETE CASCADE,
    year_num INTEGER NOT NULL, -- 1..6
    utilization_pct NUMERIC(6, 4) NOT NULL, -- 0.50, 0.60, 0.70, 0.80, 0.90, 0.90
    produced_volume_kg NUMERIC(14, 2) NOT NULL DEFAULT 0.0,
    CONSTRAINT unq_capacity_project_year UNIQUE(project_id, year_num)
);

-- 8. Especificações de Embalagem: packaging_specs (Cols BS-CD)
CREATE TABLE IF NOT EXISTS viabilidade_graph.packaging_specs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id UUID NOT NULL REFERENCES viabilidade_graph.projects_fco(id) ON DELETE CASCADE,
    pack_name VARCHAR(100) NOT NULL, -- Saco Vácuo 30kg, Saco 1kg, Caixa 30kg
    share_prod_pct NUMERIC(6, 4) NOT NULL, -- 0.70, 0.30, 1.00
    cap_kg NUMERIC(10, 2) NOT NULL,
    unit_cost NUMERIC(10, 2) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 9. Quadro de Pessoal: labor_positions (Cols BG-BK, DL-DN)
CREATE TABLE IF NOT EXISTS viabilidade_graph.labor_positions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id UUID NOT NULL REFERENCES viabilidade_graph.projects_fco(id) ON DELETE CASCADE,
    role_type VARCHAR(50) NOT NULL, -- MOD, MOI, PRO_LABORE
    title VARCHAR(100) NOT NULL,
    headcount INTEGER NOT NULL DEFAULT 1,
    monthly_wage NUMERIC(12, 2) NOT NULL DEFAULT 0.0,
    months_year INTEGER NOT NULL DEFAULT 13, -- 13 para CLT, 12 para pró-labore
    charges_pct NUMERIC(6, 4) NOT NULL DEFAULT 0.6000, -- 60% ou 68%
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 10. Tributos e Indiretos: indirect_tax_params (Cols BL-BV, CS-ET)
CREATE TABLE IF NOT EXISTS viabilidade_graph.indirect_tax_params (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id UUID NOT NULL UNIQUE REFERENCES viabilidade_graph.projects_fco(id) ON DELETE CASCADE,
    kwh_full_cap NUMERIC(12, 2) NOT NULL DEFAULT 57440.0,
    kwh_rate NUMERIC(10, 5) NOT NULL DEFAULT 0.05236,
    icms_energy_pct NUMERIC(6, 4) NOT NULL DEFAULT 0.3300,
    icms_sales_pct NUMERIC(6, 4) NOT NULL DEFAULT 0.1700,
    pis_finsocial_pct NUMERIC(6, 4) NOT NULL DEFAULT 0.0265,
    csll_eff_pct NUMERIC(6, 4) NOT NULL DEFAULT 0.0909, -- 10% / (1 + 10%)
    irpj_base_pct NUMERIC(6, 4) NOT NULL DEFAULT 0.2500,
    irpj_excess_pct NUMERIC(6, 4) NOT NULL DEFAULT 0.3000,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 11. Capital de Giro: working_cap_params (Cols EU-FO)
CREATE TABLE IF NOT EXISTS viabilidade_graph.working_cap_params (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id UUID NOT NULL UNIQUE REFERENCES viabilidade_graph.projects_fco(id) ON DELETE CASCADE,
    min_cash_days NUMERIC(8, 2) NOT NULL DEFAULT 5.0,
    receivables_days NUMERIC(8, 2) NOT NULL DEFAULT 20.0,
    credit_sales_pct NUMERIC(6, 4) NOT NULL DEFAULT 0.3000,
    mp_stock_days NUMERIC(8, 2) NOT NULL DEFAULT 15.0, -- ajustável para 1 dia
    ms_stock_days NUMERIC(8, 2) NOT NULL DEFAULT 15.0,
    pa_stock_days NUMERIC(8, 2) NOT NULL DEFAULT 15.0,
    suppliers_days NUMERIC(8, 2) NOT NULL DEFAULT 10.0,
    discount_days NUMERIC(8, 2) NOT NULL DEFAULT 5.0,
    tax_days NUMERIC(8, 2) NOT NULL DEFAULT 15.0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 12. Submissões e Snapshots Imutáveis: project_submissions
CREATE TABLE IF NOT EXISTS viabilidade_graph.project_submissions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id UUID NOT NULL REFERENCES viabilidade_graph.projects_fco(id) ON DELETE CASCADE,
    version_tag VARCHAR(50) NOT NULL DEFAULT 'v1.0',
    calculated_snapshot_jsonb JSONB NOT NULL,
    carta_consulta_pdf_url TEXT,
    xlsx_export_url TEXT,
    bank_protocol VARCHAR(100),
    submitted_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Habilita RLS em todas as tabelas
ALTER TABLE viabilidade_graph.projects_fco ENABLE ROW LEVEL SECURITY;
ALTER TABLE viabilidade_graph.fixed_asset_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE viabilidade_graph.financing_rules ENABLE ROW LEVEL SECURITY;
ALTER TABLE viabilidade_graph.financing_schedule ENABLE ROW LEVEL SECURITY;
ALTER TABLE viabilidade_graph.project_guarantees ENABLE ROW LEVEL SECURITY;
ALTER TABLE viabilidade_graph.products_and_bom ENABLE ROW LEVEL SECURITY;
ALTER TABLE viabilidade_graph.capacity_ramp ENABLE ROW LEVEL SECURITY;
ALTER TABLE viabilidade_graph.packaging_specs ENABLE ROW LEVEL SECURITY;
ALTER TABLE viabilidade_graph.labor_positions ENABLE ROW LEVEL SECURITY;
ALTER TABLE viabilidade_graph.indirect_tax_params ENABLE ROW LEVEL SECURITY;
ALTER TABLE viabilidade_graph.working_cap_params ENABLE ROW LEVEL SECURITY;
ALTER TABLE viabilidade_graph.project_submissions ENABLE ROW LEVEL SECURITY;

-- Policies permissivas para leitura e escrita pela API do servidor
DO $$
BEGIN
    DROP POLICY IF EXISTS "Permitir full access service_role projects_fco" ON viabilidade_graph.projects_fco;
    CREATE POLICY "Permitir full access service_role projects_fco" ON viabilidade_graph.projects_fco FOR ALL USING (true) WITH CHECK (true);
    
    DROP POLICY IF EXISTS "Permitir full access service_role fixed_asset_items" ON viabilidade_graph.fixed_asset_items;
    CREATE POLICY "Permitir full access service_role fixed_asset_items" ON viabilidade_graph.fixed_asset_items FOR ALL USING (true) WITH CHECK (true);

    DROP POLICY IF EXISTS "Permitir full access service_role project_submissions" ON viabilidade_graph.project_submissions;
    CREATE POLICY "Permitir full access service_role project_submissions" ON viabilidade_graph.project_submissions FOR ALL USING (true) WITH CHECK (true);
END $$;
