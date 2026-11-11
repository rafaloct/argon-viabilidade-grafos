# 13. Arquitetura em Fusão: Java Core + Python Sidecar (Sistema FCO / FNO)

Este documento formaliza a arquitetura corporativa em fusão da plataforma **Desenvolve TO / FCO Viabilidade**, combinando a robustez transacional, tipagem estrita e precisão arbitrária do **Java 21 (Spring Boot 3.3)** no Core (80%–85%) com a agilidade científica e documental do **Python Sidecar** (15%–20%).

---

## 1. Mapeamento De-Para do Rascunho Python para Arquitetura em Fusão

| Componente Original (Rascunho Python) | Destino na Arquitetura em Fusão | Responsabilidade & Stack |
| :--- | :--- | :--- |
| `src/domain_fco.py` e `src/engine.py` (Módulos 1 a 9) | **Java Core (`backend-java`)** | `FcoCalculationEngineService.java` em `BigDecimal` (`MathContext.DECIMAL128`), determinístico, < 30 ms em memória. Suporte à flag `legacyExcelMode`. |
| `src/api_fco.py` e rotas de CRUD | **Java Core (`backend-java`)** | `ProjectFcoController.java`, Spring Web, Spring Security, máquina de estados (`DRAFT -> VALIDATED -> CARTA_CONSULTA_READY -> SUBMITTED -> APPROVED`). |
| `supabase/migrations/003_fco_crud_hybrid_storage.sql` | **Java Core (`backend-java`)** | Flyway Migration `V1__init_fco_schema.sql` com as 12 tabelas normalizadas e schema `fco_core`. |
| Entidades e Schemas Pydantic | **Java Core (`backend-java`)** | Entidades JPA (`ProjectEntity`, `ProjectSubmissionEntity`, etc.) e Records Java 21 imutáveis. |
| Ingestão/parsing de planilhas `.xls`/`.xlsx` | **Python Sidecar (`python-analytics-worker`)** | Endpoint `POST /internal/v1/import-xls` via `openpyxl`/`xlrd`. |
| Solvers de raízes de TIR/IRR (Newton-Raphson com fallbacks) | **Python Sidecar (`python-analytics-worker`)** | Endpoint `POST /internal/v1/irr-metrics` (IRR nominal, anual e mensal legada para 3, 4, 5 e 6 anos). |
| Geração e estilização de planilhas `.xlsx` e relatórios `.pdf` | **Python Sidecar (`python-analytics-worker`)** | Endpoint `POST /internal/v1/export-dossier` com formatação bancária corporativa. |
| Simulação estocástica de crédito | **Python Sidecar (`python-analytics-worker`)** | Monte Carlo e Tornado (`scipy`/`numpy`). |

---

## 2. Resultados da Validação Golden Master (Centavo a Centavo)

O teste automatizado em JUnit 5 (`DutyCharqueGoldenMasterTest.java`) foi executado e aprovado com 100% de sucesso sobre os valores oficiais da planilha original do Programa FCO (caso *Duty Charque*):

| Linha / Indicador da Planilha | Ano 1 | Ano 2 | Ano 3 | Ano 4 | Ano 5 | Ano 6 | Situação Golden Master |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :---: |
| **Receita Operacional Bruta (ROB)** | R$ 2.227.000,00 | R$ 2.672.400,00 | R$ 3.117.800,00 | R$ 3.563.200,00 | R$ 4.008.600,00 | R$ 4.008.600,00 | ✅ EXATO |
| **Deduções sobre Vendas (ICMS/PIS)** | R$ 156.550,17 | R$ 187.860,19 | R$ 219.170,23 | R$ 250.480,26 | R$ 281.790,29 | R$ 281.790,29 | ✅ EXATO |
| **Receita Operacional Líquida (ROL)** | R$ 2.070.449,83 | R$ 2.484.539,81 | R$ 2.898.629,77 | R$ 3.312.719,74 | R$ 3.726.809,71 | R$ 3.726.809,71 | ✅ EXATO |
| **Custo dos Produtos Vendidos (CPV)** | R$ 1.729.343,82 | R$ 2.060.001,19 | R$ 2.390.658,53 | R$ 2.721.315,87 | R$ 3.051.973,21 | R$ 3.051.973,21 | ✅ EXATO |
| **Lucro Operacional Bruto** | R$ 341.106,01 | R$ 424.538,61 | R$ 507.971,24 | R$ 591.403,87 | R$ 674.836,50 | R$ 674.836,50 | ✅ EXATO |
| **Despesas Operacionais** | R$ 145.575,82 | R$ 171.058,67 | R$ 187.683,14 | R$ 204.917,88 | R$ 222.152,62 | R$ 218.676,26 | ✅ EXATO |
| **Lucro Operacional Líquido (LOL)** | R$ 195.530,20 | R$ 253.479,94 | R$ 320.288,10 | R$ 386.485,99 | R$ 452.683,88 | R$ 456.160,24 | ✅ EXATO |
| **Provisão CSLL (9,09%)** | R$ 17.773,69 | R$ 23.041,33 | R$ 29.114,19 | R$ 35.131,58 | R$ 41.148,96 | R$ 41.464,97 | ✅ EXATO |
| **Lucro Antes do IR (LAIR)** | R$ 177.756,50 | R$ 230.438,61 | R$ 291.173,91 | R$ 351.354,41 | R$ 411.534,91 | R$ 414.695,27 | ✅ EXATO |
| **Provisão para IRPJ** | R$ 44.439,13 | R$ 69.131,58 | R$ 87.352,17 | R$ 105.406,32 | R$ 123.460,47 | R$ 124.408,58 | ✅ EXATO |
| **Lucro Líquido Final** | R$ 133.317,38 | R$ 161.307,03 | R$ 203.821,74 | R$ 245.948,09 | R$ 288.074,44 | R$ 290.286,69 | ✅ EXATO |
| **Necessidades de Giro (NCG)** | R$ 177.024,44 | R$ 211.660,23 | R$ 246.296,01 | R$ 280.931,79 | R$ 315.567,57 | R$ 315.567,57 | ✅ EXATO |
| **Recursos de Giro** | R$ 119.731,40 | R$ 82.371,58 | R$ 96.094,65 | R$ 109.817,72 | R$ 123.540,78 | R$ 123.540,78 | ✅ EXATO |
| **Capital de Giro Próprio** | R$ 57.293,04 | R$ 129.288,64 | R$ 150.201,36 | R$ 171.114,08 | R$ 192.026,79 | R$ 192.026,79 | ✅ EXATO |
| **Variação Anual NCG** | R$ 57.293,04 | R$ 20.912,72 | R$ 20.912,72 | R$ 20.912,72 | R$ 20.912,72 | R$ 0,00 | ✅ EXATO |
| **Autogeração de Caixa** | R$ 191.794,13 | R$ 244.476,24 | R$ 305.211,54 | R$ 365.392,04 | R$ 425.572,54 | R$ 428.732,90 | ✅ EXATO |
| **Saldo Líquido de Caixa** | R$ 191.794,13 | R$ 128.041,51 | R$ 171.712,73 | R$ 213.672,64 | R$ 255.798,99 | R$ 261.817,91 | ✅ EXATO |
| **Saldo Acumulado de Caixa** | R$ 191.794,13 | R$ 319.835,63 | R$ 491.548,36 | R$ 705.221,00 | R$ 961.019,99 | R$ 1.222.837,90 | ✅ EXATO |
| **Fluxo Descontado (TMA 12%)** | R$ 171.244,75 | R$ 102.073,91 | R$ 122.221,73 | R$ 135.792,82 | R$ 145.147,22 | R$ 132.645,10 | ✅ EXATO |
| **VPL Soma dos Fluxos (1 a 6)** | **R$ 809.125,53** | — | — | — | — | — | ✅ EXATO |
| **VPL Líquido (com Investimento)** | **R$ 457.413,06** | — | — | — | — | — | ✅ EXATO |

---

## 3. Bônus: 5 Formas Diferentes de Alimentar Dados e Obter Resultados

A arquitetura em fusão foi desenhada com múltiplos canais de ingestão e saída:

```mermaid
flowchart TD
    subgraph Ingestao["Múltiplos Métodos de Alimentação"]
        A1["1. API RESTful JSON (/api/v1/projects)"]
        A2["2. Upload Planilha XLS/XLSX (/internal/v1/import-xls)"]
        A3["3. Coleta Conversacional (WhatsApp / n8n Webhook)"]
        A4["4. Simulação Direta In-Memory (< 30ms)"]
        A5["5. Enriquecimento CNPJ Automático (Receita/IBGE)"]
    end

    subgraph Core["Java 21 Core + BigDecimal"]
        J1["FcoCalculationEngineService"]
        J2["PostgreSQL 16 (12 Tabelas JPA)"]
        J3["Snapshots Imutáveis JSONB"]
    end

    subgraph Sidecar["Python Sidecar Worker"]
        P1["Solvers Polinomiais TIR (SciPy/NumPy)"]
        P2["Exportador Planilhas Auditadas XLSX"]
        P3["Gerador de Dossiês PDF"]
        P4["Simulação Estocástica Monte Carlo"]
    end

    subgraph Saidas["Múltiplos Formatos de Resultado"]
        S1["Carta Consulta Oficial FCO/FNO"]
        S2["Planilha XLSX com Fórmulas Vivas"]
        S3["Dossiê PDF de Crédito Bancário"]
        S4["Payload JSON compatível e-FNO (BASA)"]
        S5["Dashboard Web Interativo e Cytoscape DAG"]
    end

    A1 & A2 & A3 & A4 & A5 --> Core
    Core <--> Sidecar
    Core & Sidecar --> Saidas
```

1. **API RESTful Parametrizada (`POST /api/v1/projects/{id}/evaluate`):** Entrada estruturada via JSON com validação estrita de tipos em Java.
2. **Ingestão Automática de Arquivo Excel (`POST /internal/v1/import-xls`):** O usuário faz o upload de sua planilha antiga em `.xls` ou `.xlsx`; o sidecar extrai os 22 nós-raiz e popula o banco de dados.
3. **Canal Conversacional (WhatsApp / Webhook n8n):** O empreendedor envia respostas via WhatsApp; o n8n consome o endpoint `POST /projects/missing-inputs` e injeta no Core.
4. **Modo Direto In-Memory (`POST /api/v1/projects/calculate-direct`):** Executa o DAG financeiro em microssegundos sem tocar em banco de dados, ideal para simuladores web em tempo real (sliders e inputs reativos).
5. **Snapshots Imutáveis e Repositório S3/MinIO:** Toda avaliação cria um registro versionado com link pré-assinado para download de Carta Consulta, Projeto Definitivo, Planilha Excel e Proposta e-FNO.
