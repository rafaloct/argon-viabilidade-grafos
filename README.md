# Desenvolve TO — Argon Viabilidade (Tocantins 2045)
### Motor em Teoria dos Grafos (DAG) para Análise de Viabilidade Econômico-Financeira, Governança Territorial e Enquadramento Legal

[![CI / CD](https://github.com/rafaloct/argon-viabilidade-grafos/actions/workflows/agentic-ci.yml/badge.svg)](https://github.com/rafaloct/argon-viabilidade-grafos/actions)
[![Python Version](https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688.svg?logo=fastapi)](https://fastapi.tiangolo.com)
[![Supabase PostgREST](https://img.shields.io/badge/Supabase-PostgreSQL%2017-3ECF8E.svg?logo=supabase)](https://supabase.com)
[![Dokploy](https://img.shields.io/badge/Deploy-Dokploy%20PaaS-6366F1.svg)](https://dokploy.com)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

Plataforma de alta precisão para elaboração, avaliação e estruturação de projetos de financiamento empresarial perante fundos constitucionais (**FNO — Banco da Amazônia**, **FCO**, **FNE**), bancos de desenvolvimento (**BNDES**), agências de fomento (**FINEP**) e programas de crédito (**Pronampe**).

Vinculada ao planejamento estratégico **Tocantins 2045** e à matriz histórica do **Plano Estratégico de Desenvolvimento do Estado do Tocantins (1993–2010, ASPLAN)**, a plataforma substitui planilhas manuais frágeis por um **Grafo Direcionado Acíclico (DAG)** determinístico, eliminando anomalias matemáticas e integrando resolução cadastral automática (BrasilAPI) e mensageria via WhatsApp (n8n + Evolution API).

---

## 🌐 Ambientes e Aplicações no Ar

| Ambiente | Domínio Oficial | Branch Git | Propósito |
| :--- | :--- | :--- | :--- |
| **Produção** | [desenvolveto.ipexdesenvolvimento.cloud](https://desenvolveto.ipexdesenvolvimento.cloud/) | `main` | Ambiente estável para uso público, empresários e secretarias |
| **Staging** | [staging-dto.ipexdesenvolvimento.cloud](https://staging-dto.ipexdesenvolvimento.cloud/) | `develop` | Validação de novos recursos e homologação contínua |
| **Swagger API** | [/docs](https://desenvolveto.ipexdesenvolvimento.cloud/docs) | — | Documentação interativa de rotas e schemas da API |
| **ReDoc** | [/redoc](https://desenvolveto.ipexdesenvolvimento.cloud/redoc) | — | Especificação OpenAPI para integração com outros sistemas |

---

## 🏛️ Vault de Conhecimento e Documentação Completa

O repositório foi desenhado como um **Vault de Conhecimento (Obsidian / Agentic Vault)** estruturado para permitir que desenvolvedores e agentes autônomos de IA no **GitHub Codespaces** operem com **Zero Perda de Contexto**:

- 📖 **[Mapa Central de Conteúdo (MOC)](./docs/vault/INDEX_VAULT.md)**
- 🔬 **[01. Engenharia Reversa da Planilha e Auditoria em Grafos](./docs/vault/01_ENGENHARIA_REVERSA_PLANILHA.md)**: Auditoria das 1.193 fórmulas e correção das 7 anomalias matemáticas/legais.
- 🏛️ **[02. Plano Estratégico Tocantins 2045 e Matriz Territorial](./docs/vault/02_PLANO_TOCANTINS_2045_E_TERRITORIO.md)**: Matriz de 1993 (ASPLAN), 6 vetores estratégicos e vocações dos 139 municípios.
- 📋 **[03. Guia Sistemático de Preenchimento e Prevenção de Falhas](./docs/vault/03_GUIA_SISTEMATICO_PREENCHIMENTO.md)**: Redução de 197 células manuais para 22 nós-raiz essenciais (MVPS).
- 💡 **[04. Cards Didáticos e Curiosidades sobre os Cálculos](./docs/vault/04_CARDS_DIDATICOS_E_CURIOSIDADES.md)**: Intuição matemática e financeira sobre VPL, TIR (Newton-Raphson), PEO/PEF e Usos e Fontes.
- ⚖️ **[05. Matriz de Enquadramento Legal e Linhas de Fomento](./docs/vault/05_ENQUADRAMENTO_LEGAL_E_FOMENTO.md)**: FNO, BNDES, Pronampe, FINEP, Reforma Tributária e incentivos fiscais (PROSPERAR/PROINDÚSTRIA).
- 🤖 **[06. Guia Operacional para Agentes no Codespaces](./docs/vault/06_GUIA_AGENTES_CODESPACES.md)**: Contrato operacional de Turn 0, regras de desenvolvimento e limites de código.
- 🚀 **[07. Roadmap do Produto, Expansão e Impacto Social](./docs/vault/07_ROADMAP_PRODUTO_IMPACTO_SOCIAL.md)**: Democratização do crédito, prefeituras, parceria tripartite (Unitins + UFT + FAPTO).
- 🎯 **[08. Matriz de Demandas E2E e Milestones Agentic](./docs/vault/08_MATRIZ_DEMANDAS_E_MILESTONES_AGENTIC.md)**: Especificação formal dos milestones (M12 a M16), fundamentação bibliográfica e critérios de aceitação para agentes de IA no Codespaces.

---

## 🏗️ Arquitetura do Sistema

```mermaid
graph TD
    subgraph Frontend["Interface Web & Clientes"]
        WEB["Portal Web Desenvolve TO (HTML/CSS responsivo)"]
        CLIENT_EXT["Sistemas de Prefeituras & APIs Externas"]
        WA["WhatsApp do Empreendedor (Evolution API)"]
    end

    subgraph API_Engine["API & Motor Algorítmico (FastAPI)"]
        ROUTER["FastAPI Router (src/api.py)"]
        DAG["FinancialViabilityDAG (src/engine.py)<br/>• 152 Nós Ativos | 235 Arestas Topológicas<br/>• Newton-Raphson TIR | VPL | PEO/PEF | NCG"]
        LEGAL["Legal Matching Engine (src/legal.py)<br/>• FNO / FCO / BNDES / Pronampe / FINEP"]
        TERRITORIAL["Territorial Alignment (src/territorial.py)<br/>• Tocantins 2045 & PNDR"]
        DOCS["Document Engine (src/documents.py)<br/>• Carta Consulta (HTML) & Projeto Definitivo (PDF)"]
        ENRICH["BrasilAPI Client (src/enrich.py)<br/>• Resolução Cadastral de CNPJ & CNAE"]
    end

    subgraph Persistence_Integration["Persistência & Mensageria"]
        SUPABASE[("Supabase PostgREST (PostgreSQL 17)<br/>Schema: viabilidade_graph<br/>Tabelas: projects, graph_nodes, graph_edges")]
        N8N["n8n Workflow Engine<br/>• Workflow: Desenvolve TO — Missing Inputs"]
    end

    WEB --> ROUTER
    CLIENT_EXT --> ROUTER
    ROUTER --> DAG
    ROUTER --> LEGAL
    ROUTER --> TERRITORIAL
    ROUTER --> DOCS
    ROUTER --> ENRICH
    ROUTER --> SUPABASE
    ROUTER -.->|Webhook Missing Inputs| N8N
    N8N -.->|Disparo de Mensagem| WA
```

---

## ⚡ Inicialização Rápida

### 1. Clonar o Repositório e Instalar Dependências
```bash
git clone https://github.com/rafaloct/argon-viabilidade-grafos.git
cd argon-viabilidade-grafos

# Criar ambiente virtual Python
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows: .venv\Scripts\Activate.ps1

pip install -r requirements-dev.txt
```

### 2. Executar Verificação e Testes
```bash
# Teste de regressão estrito (Planilha Legada vs DAG Corrigido)
python -m src.cli --self-test

# Executar a suíte de testes automatizados (unit, integration e e2e)
pytest -v
```

---

## 📡 Rotas Principais da API (FastAPI v1.4.0)

| Método | Endpoint | Descrição e Propósito |
| :--- | :--- | :--- |
| `GET` | `/` | Portal Web Interativo com Cytoscape, Tornado, Monte Carlo e e-FNO |
| `GET` | `/health` | Health check da API e status da conexão Supabase PostgREST |
| `GET` | `/vectors/tocantins-2045` | Consulta aos 6 vetores estratégicos (1993 → 2045) |
| `POST` | `/projects/evaluate` | Avaliação do projeto pelo DAG, cálculo dos KPIs e persistência opcional |
| `POST` | `/projects/graph` | Retorna o Grafo DAG completo (nós e arestas) para renderização no Cytoscape.js |
| `POST` | `/projects/sensitivity` | Análise de sensibilidade paramétrica e ranking para Diagrama de Tornado |
| `POST` | `/projects/monte-carlo` | Simulação estocástica de risco (100 a 1.000 iterações, VaR 95% e histograma) |
| `GET` | `/projects/{id}/export/e-fno` | Exporta proposta padronizada compatível com e-FNO do Banco da Amazônia |
| `POST` | `/projects/export/e-fno` | Exportação direta para e-FNO a partir de inputs sem exigência de persistência |
| `GET` | `/territorial/municipalities` | Observatório dos 139 municípios do Tocantins (filtro por microrregião e busca) |
| `GET` | `/territorial/municipalities/{name}` | Perfil socioeconômico e vocação produtiva de um município específico |
| `POST` | `/projects/enrich` | Dados públicos do CNPJ via BrasilAPI, para conferência (só por clique; 10 consultas/h por IP; `CNPJ_CONSULTA_EXTERNA=false` desliga) |
| `POST` | `/projects/missing-inputs` | Identificação de dados faltantes e disparo via n8n / Evolution WhatsApp |
| `POST` | `/projects/collect-response` | Callback inbound: respostas WhatsApp mescladas nos inputs do projeto |
| `GET` | `/projects/{id}/documents` | Emissão da Carta Consulta e Projeto Definitivo em HTML ou PDF |
| `GET` | `/projects/{id}/documentacao` | Projeto Definitivo completo (26 seções, HTML/PDF) para o banco |
| `POST` | `/projects/credit-review` | Parecer de crédito estruturado (5 Cs) para análise bancária |
| `GET` | `/territorial/opportunities` | Radar de oportunidades: Transferegov + CGU emendas + DOE-TO (live ~24h de cache) |
| `GET` | `/territorial/opportunities/status` | Status das fontes live (`inicializando`/`snapshot`/`live+snapshot`) |
| `POST` | `/territorial/opportunities/refresh` | Força recoleta das fontes (`X-Refresh-Token` quando `OPPS_REFRESH_TOKEN` setado) |
| `GET` | `/territorial/municipalities/{name}/opportunities` | Oportunidades elegíveis filtradas por município |
| `GET` | `/health/parity` | Paridade Python×Java (Strangler Fig shadow) — PASS/diff |
| `POST` | `/ai/next-question` | Próxima pergunta mais valiosa do intake (determinístico) |
| `POST` | `/ai/voice-extract` · `/ai/voice-extract-audio` | Extração MVPS de texto/áudio via OpenRouter |
| `POST` | `/ai/capex-extract` | Extração de CAPEX a partir de orçamento (foto/PDF/texto) |
| `POST` | `/intake` · `GET` `/proposals` | Classificação de propostas + checklist documental |
| `GET`/`POST` | `/processos[...]` | CRUD do ciclo de financiamento (12 entidades FCO + state machine) |

### 🔒 Segurança e Rate Limits

| Proteção | Escopo |
| :--- | :--- |
| Rate limit 3 envios/telefone/24h + 30/IP/hora | `POST /projects/missing-inputs` (WhatsApp) |
| Rate limit 20 req/IP/hora | `POST /ai/*` (créditos OpenRouter) |
| `X-Refresh-Token` | `POST /territorial/opportunities/refresh` (quando `OPPS_REFRESH_TOKEN` setado) |
| `X-Collect-Token` | `POST /projects/collect-response` (quando `COLLECT_RESPONSE_TOKEN` setado) |
| `X-DTO-Webhook-Auth` | Webhooks n8n Desenvolve TO (headerAuth credential) |
| Uploads MIME-allowlist + limites de tamanho | anexos/CAPEX/STT |


### 3. Rodar a API Localmente
```bash
uvicorn src.api:app --reload --port 8000
# Acesse http://localhost:8000 no navegador
```

### 4. Executar via Docker
```bash
docker build -t desenvolveto .
docker run -p 8000:8000 desenvolveto
```

---

## 📊 Presets de Estudo de Caso Pré-Calibrados

O sistema acompanha 4 modelos pré-calibrados com as cadeias produtivas prioritárias do Tocantins:
1. **Frigorífico e Charque Bovina (Palmas/TO):** R$ 377 mil / FNO Banco da Amazônia.
2. **Agroindústria de Grãos (Porto Nacional/TO):** R$ 850 mil / FNO + BNDES Finame.
3. **Usina Solar Fotovoltaica e Geração Distribuída (Araguaína/TO):** R$ 600 mil / Pronampe + FNO Energia Verde.
4. **Piscicultura e Frigorífico de Tambaqui (Gurupi/TO):** R$ 450 mil / FNO Amazônia Agroindústria.

---

## 🏛️ Governança Institucional e Parcerias

O desenvolvimento desta plataforma está alinhado às diretrizes do **Governo do Estado do Tocantins** (Secretaria da Indústria, Comércio e Serviços - SICS) em cooperação com as instituições de ciência e tecnologia do estado:
- **Universidade Estadual do Tocantins (UNITINS)**
- **Universidade Federal do Tocantins (UFT)**
- **Fundação de Apoio Científico e Tecnológico do Tocantins (FAPTO)**

