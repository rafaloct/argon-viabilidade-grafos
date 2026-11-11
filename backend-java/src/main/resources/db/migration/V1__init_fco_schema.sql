-- V1__init_fco_schema.sql
-- Schema Relacional Completo do Sistema de Viabilidade FCO/FNO (12 Entidades)

CREATE SCHEMA IF NOT EXISTS fco_core;

-- 1. Projetos de Viabilidade
CREATE TABLE IF NOT EXISTS projects (
    id VARCHAR(36) PRIMARY KEY,
    proponente_razao_social VARCHAR(255) NOT NULL,
    cnpj_cpf VARCHAR(20) NOT NULL,
    municipio VARCHAR(100) NOT NULL,
    uf VARCHAR(2) NOT NULL DEFAULT 'TO',
    setor VARCHAR(50) NOT NULL DEFAULT 'INDUSTRIA',
    programa_fomento VARCHAR(50) NOT NULL DEFAULT 'FCO_EMPRESARIAL',
    horizonte_anos INT NOT NULL DEFAULT 6,
    tma_anual NUMERIC(6, 4) NOT NULL DEFAULT 0.1200,
    legacy_excel_mode BOOLEAN NOT NULL DEFAULT TRUE,
    status VARCHAR(30) NOT NULL DEFAULT 'DRAFT',
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 2. Itens de Investimento Fixo (CAPEX)
CREATE TABLE IF NOT EXISTS fixed_asset_items (
    id VARCHAR(36) PRIMARY KEY,
    project_id VARCHAR(36) NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    categoria VARCHAR(30) NOT NULL, -- REALIZADO, MAQ_EQUIP, MOVEIS, OBRAS_CIVIS
    discriminacao VARCHAR(255) NOT NULL,
    quantidade NUMERIC(14, 4) NOT NULL DEFAULT 1.0,
    unidade VARCHAR(20) NOT NULL DEFAULT 'un',
    valor_unitario NUMERIC(16, 2) NOT NULL,
    valor_total NUMERIC(16, 2) NOT NULL,
    quote_file_url VARCHAR(500),
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 3. Regras e Condições de Financiamento
CREATE TABLE IF NOT EXISTS financing_rules (
    id VARCHAR(36) PRIMARY KEY,
    project_id VARCHAR(36) NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    own_share_pct NUMERIC(6, 4) NOT NULL DEFAULT 0.2000,
    fco_share_pct NUMERIC(6, 4) NOT NULL DEFAULT 0.8000,
    wc_cap_pct NUMERIC(6, 4) NOT NULL DEFAULT 0.3000,
    project_fee_pct NUMERIC(6, 4) NOT NULL DEFAULT 0.0200,
    interest_month_y1 NUMERIC(8, 6) NOT NULL DEFAULT 0.006430,
    interest_annual NUMERIC(6, 4) NOT NULL DEFAULT 0.0800,
    grace_months_fix INT NOT NULL DEFAULT 24,
    amort_months_fix INT NOT NULL DEFAULT 48,
    grace_months_wc INT NOT NULL DEFAULT 12,
    amort_months_wc INT NOT NULL DEFAULT 12,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 4. Cronograma de Desembolso e Amortização da Dívida
CREATE TABLE IF NOT EXISTS financing_schedule (
    id VARCHAR(36) PRIMARY KEY,
    project_id VARCHAR(36) NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    periodo_rotulo VARCHAR(20) NOT NULL, -- M1, M2, M3, M4_12, Y2, Y3, Y4, Y5, Y6
    ano_referencia INT NOT NULL,
    desembolso NUMERIC(16, 2) NOT NULL DEFAULT 0.00,
    amortizacao NUMERIC(16, 2) NOT NULL DEFAULT 0.00,
    juros NUMERIC(16, 2) NOT NULL DEFAULT 0.00,
    saldo_devedor NUMERIC(16, 2) NOT NULL DEFAULT 0.00,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 5. Garantias do Projeto
CREATE TABLE IF NOT EXISTS project_guarantees (
    id VARCHAR(36) PRIMARY KEY,
    project_id VARCHAR(36) NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    tipo VARCHAR(50) NOT NULL, -- AVAL_SOCIOS, TERRENO, CONSTRUCAO_A_REALIZAR, MAQUINAS_EQUIPAMENTOS, OUTRAS
    descricao VARCHAR(255) NOT NULL,
    valor_avaliado NUMERIC(16, 2) NOT NULL,
    grau_hipoteca INT NOT NULL DEFAULT 1,
    documento_s3_url VARCHAR(500),
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 6. Produtos e Ficha Técnica (BOM)
CREATE TABLE IF NOT EXISTS products_and_bom (
    id VARCHAR(36) PRIMARY KEY,
    project_id VARCHAR(36) NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    produto_principal VARCHAR(100) NOT NULL DEFAULT 'Charque (kg)',
    capacidade_instalada_anual NUMERIC(16, 2) NOT NULL DEFAULT 2000000.00,
    preco_venda_unitario NUMERIC(14, 4) NOT NULL DEFAULT 2.2000,
    subproduto_nome VARCHAR(100) DEFAULT 'Ossos (kg)',
    preco_venda_subproduto NUMERIC(14, 4) DEFAULT 0.0500,
    raw_mat_ratio NUMERIC(10, 4) NOT NULL DEFAULT 1.5400,
    raw_mat_price NUMERIC(14, 4) NOT NULL DEFAULT 1.0000,
    sec_mat_ratio NUMERIC(10, 4) NOT NULL DEFAULT 0.0200,
    sec_mat_price NUMERIC(14, 4) NOT NULL DEFAULT 0.1200,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 7. Curva de Ocupação da Capacidade (% ao ano)
CREATE TABLE IF NOT EXISTS capacity_ramp (
    id VARCHAR(36) PRIMARY KEY,
    project_id VARCHAR(36) NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    ano INT NOT NULL,
    ocupacao_pct NUMERIC(6, 4) NOT NULL,
    CONSTRAINT uk_capacity_ramp_proj_year UNIQUE(project_id, ano)
);

-- 8. Especificações de Embalagem
CREATE TABLE IF NOT EXISTS packaging_specs (
    id VARCHAR(36) PRIMARY KEY,
    project_id VARCHAR(36) NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    tipo_embalagem VARCHAR(50) NOT NULL,
    fracao_producao NUMERIC(6, 4) NOT NULL,
    capacidade_unit_kg NUMERIC(10, 2) NOT NULL,
    preco_unitario NUMERIC(14, 4) NOT NULL
);

-- 9. Quadro de Pessoal e Mão de Obra
CREATE TABLE IF NOT EXISTS labor_positions (
    id VARCHAR(36) PRIMARY KEY,
    project_id VARCHAR(36) NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    tipo VARCHAR(20) NOT NULL, -- MOD, MOI, PRO_LABORE
    cargo VARCHAR(100) NOT NULL,
    quantidade INT NOT NULL,
    salario_unitario_mensal NUMERIC(14, 2) NOT NULL,
    meses_por_ano INT NOT NULL DEFAULT 13,
    aliquota_encargos NUMERIC(6, 4) NOT NULL DEFAULT 0.6000
);

-- 10. Parâmetros Tributários e Custos Indiretos
CREATE TABLE IF NOT EXISTS indirect_tax_params (
    id VARCHAR(36) PRIMARY KEY,
    project_id VARCHAR(36) NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    energia_base_kwh NUMERIC(14, 2) NOT NULL DEFAULT 57440.00,
    tarifa_energia_kwh NUMERIC(10, 5) NOT NULL DEFAULT 0.05236,
    icms_energia_pct NUMERIC(6, 4) NOT NULL DEFAULT 0.3300,
    manutencao_pct_fixos NUMERIC(6, 4) NOT NULL DEFAULT 0.0050,
    seguro_obras_pct NUMERIC(6, 4) NOT NULL DEFAULT 0.0035,
    seguro_maquinas_pct NUMERIC(6, 4) NOT NULL DEFAULT 0.0100,
    deprec_moveis_pct NUMERIC(6, 4) NOT NULL DEFAULT 0.1000,
    deprec_obras_pct NUMERIC(6, 4) NOT NULL DEFAULT 0.0400,
    deprec_maquinas_pct NUMERIC(6, 4) NOT NULL DEFAULT 0.1000,
    transporte_mensal NUMERIC(14, 2) NOT NULL DEFAULT 500.00,
    outros_indiretos_pct NUMERIC(6, 4) NOT NULL DEFAULT 0.0100,
    icms_vendas_pct NUMERIC(6, 4) NOT NULL DEFAULT 0.1700,
    pis_finsocial_pct NUMERIC(6, 4) NOT NULL DEFAULT 0.0265,
    csll_pct NUMERIC(6, 4) NOT NULL DEFAULT 0.0909,
    irpj_faixa1_pct NUMERIC(6, 4) NOT NULL DEFAULT 0.2500,
    irpj_faixa2_pct NUMERIC(6, 4) NOT NULL DEFAULT 0.3000,
    irpj_limite_isencao NUMERIC(16, 2) NOT NULL DEFAULT 179999.99
);

-- 11. Parâmetros de Capital de Giro (NCG)
CREATE TABLE IF NOT EXISTS working_cap_params (
    id VARCHAR(36) PRIMARY KEY,
    project_id VARCHAR(36) NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    dias_caixa_minimo INT NOT NULL DEFAULT 5,
    dias_financiamento_vendas INT NOT NULL DEFAULT 20,
    parcela_vendas_prazo_pct NUMERIC(6, 4) NOT NULL DEFAULT 0.3000,
    dias_estoque_mp INT NOT NULL DEFAULT 15,
    dias_estoque_ms_emb INT NOT NULL DEFAULT 15,
    dias_estoque_pa INT NOT NULL DEFAULT 15,
    dias_fornecedores INT NOT NULL DEFAULT 10,
    dias_desconto_duplicatas INT NOT NULL DEFAULT 5,
    fator_desconto_duplicatas NUMERIC(6, 4) NOT NULL DEFAULT 0.7000,
    dias_impostos_recolher INT NOT NULL DEFAULT 15
);

-- 12. Submissões e Snapshots Imutáveis de Auditoria
CREATE TABLE IF NOT EXISTS project_submissions (
    id VARCHAR(36) PRIMARY KEY,
    project_id VARCHAR(36) NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    numero_versao INT NOT NULL,
    snapshot_jsonb JSONB NOT NULL,
    status_submissao VARCHAR(30) NOT NULL DEFAULT 'VALIDATED',
    protocolo_bancario VARCHAR(100),
    relatorio_pdf_s3_url VARCHAR(500),
    planilha_xlsx_s3_url VARCHAR(500),
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_projects_status ON projects(status);
CREATE INDEX IF NOT EXISTS idx_submissions_project ON project_submissions(project_id);
