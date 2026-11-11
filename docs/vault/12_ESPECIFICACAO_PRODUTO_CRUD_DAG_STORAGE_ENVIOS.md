# 12. Especificação de Produto, Engenharia de Dados e Motor Financeiro (FCO/FNO)

## 1. Visão Geral da Arquitetura Ponta a Ponta

Mapeamento integral da planilha de apoio a elaboração de projetos empresariais (Modelo FCO / Carta Consulta — 249 colunas e 983 linhas em `Plan1`) para uma plataforma web desacoplada em quatro camadas:

```mermaid
flowchart TD
    subgraph C1["1. Camada de Apresentação e CRUD Guiado (Wizard / Stepper)"]
        W1["Módulo 1: Identificação & Carta Consulta"]
        W2["Módulo 2: CAPEX & Orçamentos (S3)"]
        W3["Módulo 3: Financiamento FCO & Garantias"]
        W4["Módulo 4: Capacidade & Ficha Técnica (BOM)"]
        W5["Módulo 5: Receitas & ICMS Conta-Corrente"]
        W6["Módulo 6: DRE, Encargos & Provisão IR"]
        W7["Módulo 7: Prazos Médios & Capital de Giro"]
        W8["Módulo 8: Fluxo de Caixa Reconciliado"]
        W9["Módulo 9: VPL, TIR e PEO/PEF"]
    end

    subgraph C2["2. Motor Financeiro Determinístico em Grafo DAG (< 50ms)"]
        DAG["Resolução Topológica de 1.193 Fórmulas & Validação de Travas FCO"]
    end

    subgraph C3["3. Armazenamento Híbrido & Snapshots Imutáveis"]
        PG["PostgreSQL (12 Entidades Relacionais)"]
        S3["Object Storage (Orçamentos, Matrículas, ART)"]
        SNAP["JSONB Snapshot Imutável (project_submissions)"]
    end

    subgraph C4["4. Motor de Envios, Documentos e Auditoria"]
        PDF["Carta Consulta FCO & Dossiê Definitivo"]
        EFNO["Payload Oficial e-FNO (Banco da Amazônia)"]
        PROTO["Protocolo Bancário de Envio"]
    end

    C1 --> C2
    C2 --> C3
    C3 --> C4
```

---

## 2. Decomposição das 249 Colunas em 12 Entidades Relacionais

| Tabela Relacional | Colunas Plan1 | Papel no CRUD e Armazenamento | Chaves e Atributos Críticos |
| :--- | :--- | :--- | :--- |
| `projects_fco` | Cols A–E (Linhas 3–58) | Entidade-raiz do CRUD; controla status do workflow e metadados. | `id`, `company_name`, `cnpj_cpf`, `program_code` (FCO/FNO), `city`, `state`, `horizon_years` (6), `tma_rate` (12%), `status` |
| `fixed_asset_items` | Cols G–P (Seções 3.1.3, 3.1.4, 4.1) | CRUD de itens de CAPEX com cálculo de subtotais e link S3 para orçamentos. | `id`, `project_id`, `category` (REALIZADO, MAQ_EQUIP, MOVEIS, OBRAS_CIVIS), `qty`, `unit_price`, `total_price` |
| `financing_rules` | Cols Q–U (Seções 4.2, 4.3) | Parametriza limites regulamentares do FCO e taxa de projeto (2%). | `own_share_pct` (20%), `fco_share_pct` (80%), `wc_cap_pct` (30%), `project_fee_pct` (2%), `interest_annual` (8%) |
| `financing_schedule` | Cols V–Z (Seções 4.4, 4.5) | Tabela gerada pelo motor financeiro para serviço da dívida. | `period_code` (M1..M12, Y2..Y6), `disbursement`, `amortization`, `interest`, `balance` |
| `project_guarantees` | Col AB (Seção 4.6) | CRUD de garantias reais e pessoais com upload de matrículas no S3. | `guarantee_type` (AVAL, TERRENO, CONSTRUCAO, MAQUINAS), `description`, `appraised_value`, `deed_file_url` |
| `products_and_bom` | Cols AC–AZ, CE–CF | CRUD de produtos, capacidade instalada e Ficha Técnica (BOM). | `name`, `installed_cap_kg` (2.000.000), `sale_price` (2,20), `raw_mat_ratio` (1,54), `sec_mat_ratio` (0,02) |
| `capacity_ramp` | Cols AF, AQ, AW | Define a curva anual de maturação industrial que escala receitas e custos. | `year_num` (1..6), `utilization_pct` (50%, 60%, 70%, 80%, 90%, 90%), `produced_volume_kg` |
| `packaging_specs` | Cols BS–CD (Seção 2.7) | CRUD de regras de acondicionamento por fração da produção e custo unitário. | `pack_name` (Saco Vácuo 30kg, Saco 1kg, Caixa 30kg), `share_prod_pct`, `cap_kg`, `unit_cost` |
| `labor_positions` | Cols BG–BK, DL–DN | CRUD do quadro de pessoal operacional, indireto e diretoria com encargos CLT. | `role_type` (MOD, MOI, PRO_LABORE), `title`, `headcount`, `monthly_wage`, `months_year`, `charges_pct` (60%) |
| `indirect_tax_params` | Cols BL–BV, CS–ET | Centraliza parâmetros de utilidades, taxas de depreciação e alíquotas fiscais. | `kwh_full_cap` (57.440), `kwh_rate`, `icms_sales_pct` (17%), `pis_finsocial_pct` (2,65%), `csll_eff_pct` (9,09%) |
| `working_cap_params` | Cols EU–FO (Seção 5.6) | CRUD dos prazos médios do ciclo operacional e financeiro (base 360 dias). | `min_cash_days` (5), `receivables_days` (20), `credit_sales_pct` (30%), `mp_stock_days` (15), `suppliers_days` (10) |
| `project_submissions` | Fluxo de Envios & Auditoria | Registra submissões, congela o resultado exato em JSONB e armazena artefatos no S3. | `version_tag`, `calculated_snapshot_jsonb`, `carta_consulta_pdf_url`, `bank_protocol`, `submitted_at` |

---

## 3. Os 9 Módulos Funcionais e Equações Mapeadas

### Módulo 1: Identificação & Carta Consulta (Cols A–E)
- **Bens e Serviços Financiáveis (E44):** $\text{Máquinas} (78.623,50) + \text{Obras} (134.221,86) + \text{Móveis} (8.064,00) + \text{Projeto} (4.427,18) = \text{R\$} 225.336,54$.
- **Capital de Giro Associado (E57):** Limitado a 30% dos fixos financiados = $\text{R\$} 51.082,89$.
- **Valor Total Carta Consulta (E58):** $\text{R\$} 276.419,43$ (Recursos FCO $81,36\% = \text{R\$} 224.900,92$; Recursos Próprios $18,64\% = \text{R\$} 51.518,51$).

### Módulo 2: CAPEX & Orçamentos (Cols G–P)
- **Investimentos Realizados (P9):** Terreno 10.000 m² = $\text{R\$} 18.000,00$.
- **Investimentos a Realizar (P16):** $\text{R\$} 220.909,36$ (Obras 580 m² $\text{R\$} 134.221,86$ + Máquinas $\text{R\$} 78.623,50$ + Móveis $\text{R\$} 8.064,00$).
- **Investimento Total do Empreendimento (P20):** Fixos ($238.909,36$) + Giro Total ($108.375,93$) + Projeto ($4.427,18$) = **$\text{R\$} 351.712,47$**.

### Módulo 3: Financiamento FCO, Amortização e Usos e Fontes (Cols Q–AB)
- **Financiamento FCO (T7):** $\text{R\$} 224.900,92$ ($80\%$ de Obras e Máquinas + $100\%$ do Giro Associado + $80\%$ da taxa de projeto).
- **Serviço da Dívida:** 8% a.a., 24 meses de carência para fixos e 12 meses para giro. Amortização do giro no Ano 2 ($\text{R\$} 51.082,89$) e fixos em 4 parcelas anuais nos Anos 3 a 6 ($\text{R\$} 43.454,51$/ano), zerando no Ano 6.
- **Invariante de Fechamento (V16:Z31):** $\text{Usos Totais} (\text{R\$} 420.360,98) \equiv \text{Fontes Totais} (\text{FCO } 224.900,92 + \text{Próprios } 126.811,55 + \text{Terceiros } 68.648,52)$. Resíduo: **R$ 0,00**.

### Módulo 4: Capacidade, BOM e Custos de Produção (Cols AC–CD)
- Produção de Charque: 1.000 ton (Ano 1, 50%) até 1.800 ton (Anos 5-6, 90%).
- Matéria-Prima: 1,54 kg Ponta de Agulha por kg charque ($\text{R\$} 1,00$/kg).
- Subproduto: 0,54 kg de Ossos por kg charque vendido a $\text{R\$} 0,05$/kg.
- CPV: $\text{R\$} 1.729.343,82$ (Ano 1) a $\text{R\$} 3.051.973,21$ (Ano 6).

### Módulo 5: Receitas e Conta-Corrente de ICMS (Cols CE–DD)
- Faturamento Bruto: $\text{R\$} 2.227.000,00$ (Ano 1) a $\text{R\$} 4.008.600,00$ (Ano 6).
- ICMS Débito (17%): $\text{R\$} 378.590,00$ (Ano 1).
- ICMS Crédito sobre Insumos (17% s/ MP + MS + Embalagem + Energia): $\text{R\$} 281.055,33$ (Ano 1).
- ICMS Efetivo a Recolher: $\text{R\$} 97.534,67$ (Ano 1).
- PIS / FINSOCIAL (2,65% s/ ROB): $\text{R\$} 59.015,50$ (Ano 1).

### Módulo 6: DRE, Despesas Operacionais e Lucro Líquido (Cols CL–ET)
- Despesas Comerciais (1,5% ROB): $\text{R\$} 33.405,00$ (Ano 1).
- Despesas Administrativas (Pró-labore + 3% ROB): $\text{R\$} 95.610,00$ (Ano 1).
- CSLL: Cálculo por dentro $\text{LOL} \times \frac{0,10}{1 + 0,10} = \text{LOL} \times 0,0909$.
- IRPJ: $25\%$ se $\text{LLAIR} \le 180.000,00$, senão $30\%$.
- Lucro Líquido: $\text{R\$} 133.317,38$ (Ano 1) a $\text{R\$} 290.286,69$ (Ano 6).

### Módulo 7: Capital de Giro / NCG (Cols EU–FO)
- Prazos médios comerciais: Caixa mínimo (5 dias), Vendas a prazo (20 dias), Estoques MP/MS/PA (15 dias), Fornecedores (10 dias).
- NCG Própria: $\text{R\$} 57.293,04$ no Ano 1; estabilizada em $\text{R\$} 192.026,79$ no Ano 6.

### Módulo 8: Fluxo de Caixa Reconciliado (Cols FP–GJ)
- Autogeração de Caixa: Lucro Líquido + Depreciação + IR provisionado.
- Defasagem do IR: O imposto provisionado no ano $t$ é desembolsado no ano $t+1$.
- Saldos anuais estritamente positivos: $\text{R\$} 191.794,13$ (Ano 1) acumulando **$\text{R\$} 1.222.837,90$** no Ano 6.

### Módulo 9: Análise Econômico-Financeira e Retorno (Cols GK–IO)
- **VPL Líquido (TMA 12% a.a.):** **$\text{R\$} 457.413,06$** (modo legado) e **$\text{R\$} 417.339,34$** (modo calibrado).
- **TIR 6 Anos:** $47,16\%$ (nominal) e $42,42\%$ (calibrada no DAG).
- **Payback Descontado:** $2,92$ anos por interpolação exata de caixa.
- **PEO (Ponto de Equilíbrio Operacional):** $27,93\%$ da capacidade no Ano 1, caindo para $14,25\%$ no Ano 6.

---

## 4. Máquina de Estados e Ciclo de Vida da Submissão

```
[ DRAFT ] ➔ Edição e parametrização nos 9 módulos do Stepper
    │
    ▼ (POST /api/v1/projects/{id}/calculate)
[ VALIDATED ] ➔ Travas FCO checadas (Usos == Fontes, Giro <= 30%)
    │
    ▼ (Geração de Carta Consulta e Dossiê)
[ CARTA_CONSULTA_READY ] ➔ Visualização prévia aprovada pelo usuário
    │
    ▼ (POST /api/v1/projects/{id}/submit)
[ SUBMITTED ] ➔ Snapshot JSONB imutável congelado + Protocolo bancário
    │
    ▼ (Feedback do analista do Banco da Amazônia / BNDES)
[ APPROVED ] ➔ Contratação e liberação de crédito
```
