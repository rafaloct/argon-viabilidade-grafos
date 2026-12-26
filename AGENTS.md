# AGENTS.md — Plataforma Desenvolve TO (Tocantins 2045)

Contrato operacional raiz para agentes autônomos (swe-2, Claude, Gemini, Devin) que atuam no desenvolvimento de ponta a ponta da plataforma **Desenvolve TO**, vinculada ao projeto **Tocantins 2045: Planejamento Estratégico de Desenvolvimento Econômico Sustentável** (Governo do Tocantins / SICS + Unitins + UFT + FAPTO) e à linhagem histórica do **Plano Estratégico de Desenvolvimento do Estado do Tocantins (1993–2010, ASPLAN)** (`T2D00003.pdf`).

Mudança de tela segue também o [CLAUDE.md](./CLAUDE.md) (tokens, acessibilidade, arquitetura e proibições).

Leitura obrigatória no início de toda sessão (Turn 0), junto com `CONTEXT_STATE.json` e o [Vault de Conhecimento](./docs/vault/INDEX_VAULT.md).

## 0. Vault de Conhecimento (Agentic Memory)
Todo o conhecimento aprofundado, auditoria matemática e histórico territorial estão disponíveis em `docs/vault/`:
- [`01_ENGENHARIA_REVERSA_PLANILHA.md`](./docs/vault/01_ENGENHARIA_REVERSA_PLANILHA.md): Auditoria das 1.193 fórmulas, 1.384 nós e as 7 anomalias corrigidas.
- [`02_PLANO_TOCANTINS_2045_E_TERRITORIO.md`](./docs/vault/02_PLANO_TOCANTINS_2045_E_TERRITORIO.md): Matriz de 1993 (ASPLAN), 6 vetores estratégicos e prioridades PNDR dos 139 municípios.
- [`03_GUIA_SISTEMATICO_PREENCHIMENTO.md`](./docs/vault/03_GUIA_SISTEMATICO_PREENCHIMENTO.md): Redução de 197 células para 22 nós MVPS e prevenção de recusa bancária.
- [`04_CARDS_DIDATICOS_E_CURIOSIDADES.md`](./docs/vault/04_CARDS_DIDATICOS_E_CURIOSIDADES.md): Fundamentação de VPL, TIR (Newton-Raphson), PEO/PEF e Usos e Fontes.
- [`05_ENQUADRAMENTO_LEGAL_E_FOMENTO.md`](./docs/vault/05_ENQUADRAMENTO_LEGAL_E_FOMENTO.md): Regras de FNO, BNDES, Pronampe, FINEP e Reforma Tributária.
- [`06_GUIA_AGENTES_CODESPACES.md`](./docs/vault/06_GUIA_AGENTES_CODESPACES.md): Guia operacional passo a passo para agentes de IA no Codespaces.
- [`07_ROADMAP_PRODUTO_IMPACTO_SOCIAL.md`](./docs/vault/07_ROADMAP_PRODUTO_IMPACTO_SOCIAL.md): Expansão institucional para prefeituras e rede tripartite (Unitins/UFT/FAPTO).
- [`08_MATRIZ_DEMANDAS_E_MILESTONES_AGENTIC.md`](./docs/vault/08_MATRIZ_DEMANDAS_E_MILESTONES_AGENTIC.md): Matriz de demandas E2E, contratos de aceitação e fundamentação bibliográfica para assumir os milestones M12 a M16.
- [`09_REVISAO_SISTEMATICA_POLITICAS_DESENVOLVIMENTO_REGIONAL.md`](./docs/vault/09_REVISAO_SISTEMATICA_POLITICAS_DESENVOLVIMENTO_REGIONAL.md): Revisão sistemática PNDR, FNO, PROSPERAR, PROINDÚSTRIA e Score Territorial.
- [`10_ARQUITETURA_KDENSE_E_PAINEL_VERTICAL_PLANILHA.md`](./docs/vault/10_ARQUITETURA_KDENSE_E_PAINEL_VERTICAL_PLANILHA.md): Padrão K-Dense AI, decomposição da folha 1 em 14 seções/abas virtuais e células-âncora (D3, GV9, FC14, HU12).
- [`11_O_QUE_O_BANQUEIRO_E_MINISTERIOS_PENSAM.md`](./docs/vault/11_O_QUE_O_BANQUEIRO_E_MINISTERIOS_PENSAM.md): Manual dos 5 Cs do Crédito no BASA/BNDES, exigências do MIDR/SUDAM, por que 80% das planilhas são recusadas e trilha de auditoria bancária.
- [`12_ESPECIFICACAO_PRODUTO_CRUD_DAG_STORAGE_ENVIOS.md`](./docs/vault/12_ESPECIFICACAO_PRODUTO_CRUD_DAG_STORAGE_ENVIOS.md): Especificação ponta a ponta: 249 colunas em 12 tabelas relacionais, 9 módulos funcionais, contratos de API /api/v1/projects e snapshots em JSONB.
- [`13_ARQUITETURA_EM_FUSAO_JAVA_CORE_E_PYTHON_SIDECAR.md`](./docs/vault/13_ARQUITETURA_EM_FUSAO_JAVA_CORE_E_PYTHON_SIDECAR.md): Arquitetura em fusão (Java 21 Core + Python Sidecar): 12 entidades JPA, Flyway V1, motor DAG BigDecimal (< 30ms), paridade centavo a centavo Golden Master no JUnit 5 e múltiplos métodos de alimentação.
- [`14_BIBLIOTECA_TELAS_CRITICA_MULTIUSUARIO_E_OPORTUNIDADES.md`](./docs/vault/14_BIBLIOTECA_TELAS_CRITICA_MULTIUSUARIO_E_OPORTUNIDADES.md): Biblioteca de telas e mockups Flat UI, crítica analítica multiusuário (Gestão, Operadores, Produtores, Sistemas) e Radar de Oportunidades Municipais (Senado, Transferegov, DOE-TO, FNO 2026).
- [`15_AUDITORIA_CIENTIFICA_MOTOR_FINANCEIRO.md`](./docs/vault/15_AUDITORIA_CIENTIFICA_MOTOR_FINANCEIRO.md): Auditoria científica do motor financeiro: conformidade Fleuriet/UNIDO/DSCR, correções de TIR/bisseção/Tornado/Monte Carlo e limitações documentadas (L1–L8).
- [`16_ANALISE_GAPS_PDF_LEGADO_VS_PLATAFORMA.md`](./docs/vault/16_ANALISE_GAPS_PDF_LEGADO_VS_PLATAFORMA.md): Matriz de cobertura do documento legado (50p) vs plataforma; roadmap para o gerador do Projeto Empresarial completo (orçamento discriminado, garantias, cronograma mensal).

## 1. Comandos do repositório

```bash
pip install -r requirements-dev.txt          # (o Codespaces já executa no postCreateCommand)
python -m src.cli --self-test                # regressão planilha legada vs. DAG corrigido
pytest -q                                    # suíte completa (sem rede)
uvicorn src.api:app --reload --port 8000     # API local
docker build -t desenvolveto . && docker run -p 8000:8000 --env-file .env desenvolveto
```

Variáveis de ambiente (Codespaces secrets / Dokploy env):

| Variável | Uso |
| :--- | :--- |
| `SUPABASE_URL` | Padrão `https://lgtphbbpgqnzduhtyate.supabase.co` |
| `SUPABASE_KEY` | Chave **service_role** (somente servidor). Sem ela, a API usa os vetores estratégicos embutidos (`source: "fallback"`) e não persiste projetos. |

O schema `viabilidade_graph` precisa estar listado em *Exposed schemas* (Supabase → Settings → API) para o PostgREST responder.

### Conectores MCP no Codespaces

Os 10 MCPs do gateway `https://mcp.ipexdesenvolvimento.cloud/mcp/<nome>` estão configurados para todos os agentes do Codespaces, com tokens nos **repository Codespaces secrets** (criadas via `scripts/codespaces/push_mcp_secrets.py`, escopo `repo` + admin):

| Secret | Servidor MCP |
| :--- | :--- |
| `MCP_DOKPLOY_TOKEN` | `dokploy` |
| `MCP_IPEX_CLOUDFLARE_TOKEN` | `ipex-cloudflare` |
| `MCP_GITHUB_TOKEN` | `github` |
| `MCP_DADOS_TOKEN` | `dados` (Postgres self-hosted, não o Supabase do projeto) |
| `MCP_N8N_TOKEN` | `n8n` |
| `MCP_MERCADOPAGO_TOKEN` | `mercadopago` |
| `MCP_YOUTUBE_TOKEN` | `youtube` |
| `MCP_GOOGLE_TOKEN` | `google` (Workspace) |
| `MCP_RAG_TOKEN` | `rag` (AnythingLLM) |
| `MCP_FIGMA_TOKEN` | `figma` |

Cobertura por agente:
- **VS Code / Copilot**: `.vscode/mcp.json` (committed, `${env:VAR}`)
- **Claude Code**: `.mcp.json` (committed, `${VAR}`)
- **Gemini CLI**: `.gemini/settings.json` (committed, `${VAR}`)
- **Antigravity `agy`**: `~/.gemini/config/mcp_config.json` — gerado por `scripts/codespaces/materialize_mcp_configs.py` no `postCreateCommand`
- **Devin CLI**: `~/.config/devin/mcp_config.json` — idem

Para adicionar/rotacionar um conector: editar `SERVERS` em `materialize_mcp_configs.py` e nos 3 JSONs, criar o secret (`python scripts/codespaces/push_mcp_secrets.py` na máquina com o token), commit e rebuild do Codespaces. Nunca commitar tokens.

## 1. Infraestrutura provisionada

| Recurso | Identificador / Domínio | Status |
| :--- | :--- | :--- |
| Produção (Cloudflare DNS) | `https://desenvolveto.ipexdesenvolvimento.cloud` — Record `ae09ae57eaac7303b36285ca06d4f2bf` (A 46.202.150.132, proxied) | Ativo (zona `1e8289647f4d3a4232baef2f91715f2f`) |
| Staging (Cloudflare DNS) | `https://staging-dto.ipexdesenvolvimento.cloud` — Record `9580c3ad02da6f494847fec8f87e8946` (A 46.202.150.132, proxied) | Ativo (mesma zona) |
| PaaS (Dokploy) | `https://dokploy.ipexdesenvolvimento.cloud` (46.202.150.132) — Gateway MCP `mcp.ipexdesenvolvimento.cloud` | Ativo; serviços `desenvolveto-prod` (branch `main`) e `desenvolveto-staging` (branch `develop`) |
| Banco e grafo (Supabase) | Ref `lgtphbbpgqnzduhtyate` (tutor-tds-staging), schema `viabilidade_graph` | Migration aplicada: `strategic_vectors`, `projects`, `graph_nodes`, `graph_edges` com RLS |
| Orquestração / mensageria | `n8n.ipexdesenvolvimento.cloud`, `evolution.ipexdesenvolvimento.cloud` | Ativo (coleta de nós-raiz faltantes via WhatsApp/Webhook) |

### Dokploy (projeto `desenvolve-to`, id `GHa95rAaf2-BR-2jtl4xH`)

| App | applicationId | Ambiente | Branch | Domínio |
| :--- | :--- | :--- | :--- | :--- |
| `desenvolveto-staging` | `EbyWj4XkD-FvvBpkXdGYw` | staging (`Q9QVQF7g5J2Tm9mHkKDu6`) | `develop` | `staging-dto.ipexdesenvolvimento.cloud` |
| `desenvolveto-prod` | `10e8rRTc89tqnapVM7V5i` | production (`4_tE9TWa686ypu5KtdKLA`) | `main` | `desenvolveto.ipexdesenvolvimento.cloud` |

Fonte: GitHub App Dokploy `EC7-q7PlAe2OFCCcOSx9K` (conta `rafaloct`), build `Dockerfile`, porta 8000, Let's Encrypt, autodeploy no push.

> **Supabase (2026-11-11):** `viabilidade_graph` verificado via REST (`strategic_vectors` com 6 vetores `TO1993_*`/`TO2045_*`; `projects` com baseline Duty Charque). Dokploy e Codespaces usam hoje a chave **anon**; as policies RLS permitem escrita por `anon` em `projects`/`graph_nodes`/`graph_edges` — endurecer e migrar para `service_role`. O conector MCP `dados` aponta para Postgres self-hosted, não para este projeto.

## 2. Contexto histórico e estratégico no grafo (1993 → 2026 → 2045)

A plataforma resolve um problema estrutural apontado desde o primeiro Plano Estratégico do Estado (1993) até o Tocantins 2045: transformar diagnósticos territoriais e vocações regionais em projetos empresariais bancáveis e aprovados em linhas de financiamento. A tabela `viabilidade_graph.strategic_vectors` contém os vetores históricos e futuros (com cópia de fallback em `src/territorial.py`):

**Matriz fundacional — Plano Estratégico do Tocantins (1993–2010, T2D00003.pdf)**
- Tese da Reestruturação Social Produtiva: **Eixo Vertical** (agricultura moderna de exportação integrada ao corredor intermodal Ferrovia Norte-Sul + Hidrovia Tocantins-Araguaia + BR-235 + BR-242, economia de frete de US$ 30/t rumo ao Porto de Itaqui) e **Eixo Horizontal** (mercado interno, emprego e agroindustrialização; pág. 42/46: a pré-industrialização agropecuária eleva em +70% a oferta de empregos diretos e indiretos).
- US$ 368,64 milhões em 12 projetos estruturantes: Infraestrutura (US$ 226,53 M), ZPE de Araguaína (US$ 7,00 M), Irrigação Javaés/Tocantins/Araguaia e Projeto Soja com indústria esmagadora (US$ 68,70 M para 257.750 ha e 140 mil empregos), PROGER-TO com metodologia FAO (US$ 59,40 M para 50 mil empregos em 1.000 unidades comunitárias/cooperativas, a US$ 1.000/emprego) e ZEE-TO (US$ 7,57 M).
- Pág. 36: quatro pilares institucionais — Conselho Estadual e Conselhos Regionais de Desenvolvimento, Companhia Estadual de Desenvolvimento, Banco de Desenvolvimento do Tocantins (mobilizando 15x seu capital social) e Fundação de Geociências e Economia Aplicada, com a UNITINS como braço de pesquisa e transferência tecnológica para PMEs (pág. 43).

**Camada empírica atual — FNO, agroindústria e diagnóstico de campo (2026)**
- Planilha `anexo 3 planilhas para apoio de elaboração a projetos empresariais.xls` (indústria de charque em Palmas/TO — materializa a diretriz de verticalização pecuária da pág. 18 do Plano de 1993), base de mutuários `FNO - Palmas.xlsx` (Google Drive) e as 34 variáveis produtivas da nota *variáveis* (Google Keep) nos municípios da nota *Cidades*.

**Visão de futuro — Tocantins 2045 (SICS + Unitins + UFT + FAPTO)**
- Governança tripartite (Estado/SICS, Academia/Unitins e UFT, Fundação de Apoio/FAPTO): diversificação e sofisticação econômica, vocações regionais, inovação tecnológica, qualificação humana, sustentabilidade ambiental e inclusão social.

## 3. Arquitetura do código

| Módulo | Responsabilidade |
| :--- | :--- |
| `src/engine.py` | `MinimumViableProjectInputs` (22 nós-raiz MVPS) e `FinancialViabilityDAG`, com correção dos 7 bugs da planilha legada (`corrigir_bugs_planilha_legada=False` reproduz a planilha original). `detect_missing_human_inputs`. |
| `src/legal.py` | Enquadramento por porte e jurisdição: Lei nº 7.827/1989 (FNO/FCO/FNE), Programação Financeira FNO 2026, Porte BNDES, Lei nº 13.999/2020 (Pronampe), FINEP Inovacred, Resolução CMN nº 4.889/2021. |
| `src/territorial.py` | Vetores estratégicos Tocantins 2045 e linha de base 1993–2010 (`viabilidade_graph.strategic_vectors`, com fallback embutido). |
| `src/db.py` | Cliente REST (PostgREST) do Supabase, schema `viabilidade_graph`. |
| `src/api.py` | FastAPI (porta 8000): `GET /health`, `GET /vectors/tocantins-2045`, `POST /projects/evaluate`, `POST /projects/missing-inputs`, `POST /projects/collect-response` (retorno da coleta WhatsApp/n8n — merge em MVPS com `project_id`). Serve `src/static_index.html` (SPA Trilha + modo técnico). |
| `src/documents.py` | Carta Consulta e Projeto Definitivo (22 seções numeradas, capa/sumário/page-breaks A4, camada narrativa do PDF legado, paridade HTML/PDF). |
| `src/export_xlsx.py` | Workbook bancário (abas: Resumo, Usos e Fontes, DRE, Fluxo de Caixa, Cronograma da Dívida, ICSD, CAPEX, Pessoal, Capital de Giro, Embalagem, Dívida Mensal, TIR Horizonte, Estresse) + camada FAST 02c (Inputs/Workings/Outputs, Checks no topo). |
| `src/xlsx_recalc.py` | FILA-XLSX-01: cache de fórmulas via `soffice --headless --convert-to xlsx` (perfil /tmp isolado, `OOXMLRecalcMode=0`, timeout, fail-open). |
| `src/connectors_bcb.py` | Selic SGS-432 para `metodo_tma="selic"` (TTL 24h, fallback 12%). |
| `src/importer.py` | Extração de listas brutas → `EquipmentItem`/`LaborRole` validados (itens_investimento, quadro_pessoal). |
| `src/api_fco.py` + `src/domain_fco.py` | CRUD FCO 12 entidades + state machine do ciclo de financiamento. |
| `src/opportunities.py` + `src/regional_policies.py` | Observatório territorial 139 municípios, vocações, PNDR, PROSPERAR/PROINDÚSTRIA. |
| `src/cli.py` | `python -m src.cli --self-test` (comparativo legado vs. corrigido). |
| `integrations/` | Workflows n8n versionados: `desenvolveto-missing-inputs` (ida: perguntas via Evolution/WhatsApp com `project_id`+`callback_path`) e `desenvolveto-whatsapp-inbound` (volta: Evolution→Supabase→`collect-response`→resposta). |
| `supabase/migrations/` | Schema relacional/grafo versionado. |
| `legacy/argon_viabilidade_graph_engine.py` | Script original (referência histórica; não importar). |

### Topologia do grafo (MVPS)
A planilha original tinha 1.384 nós ativos, 2.084 arestas e 197 células de entrada manual. O motor separa:
1. **Nós-raiz humanos (22):** CNPJ/CPF, município/UF, produto, capacidade anual, preço de venda, coeficientes técnicos, CAPEX e quadro de pessoal.
2. **Nós enriquecidos por conectores (175):** CNAE, tipologia PNDR, fundo constitucional, alíquotas, depreciação (Receita/IBGE/RAG), Google Keep/Drive, Mercado Pago/NF-e.
3. **Derivação topológica (984 intermediários + 203 KPIs):** Carta Consulta e Projeto Definitivo (DRE, capital de giro, fluxo de caixa, PEO, PEF, payback descontado, VPL, TIR).

## 4. Regras para agentes

- **Invariantes:** `Usos == Fontes`; o modo legado deve reproduzir exatamente a planilha (investimento total R$ 351.712,47; financiamento R$ 224.900,92; VP dos fluxos R$ 809.125,53; VPL R$ 457.413,06). Qualquer mudança no motor exige `pytest` verde.
- **Sem perguntas redundantes:** nunca perguntar ao usuário alíquotas, depreciação, fundo constitucional, limites por porte ou fórmulas financeiras.
- **Human-in-the-loop mínimo:** antes de pedir dados, executar `detect_missing_human_inputs(payload)` (ou `POST /projects/missing-inputs`); só os nós-raiz não resolvíveis via conectores vão em um único bloco de perguntas (n8n / Evolution WhatsApp / GitHub Issue).
- **Segredos:** nunca commitar chaves; `SUPABASE_KEY` somente via Codespaces secrets / Dokploy env.
- **Branches:** `develop` → staging (`staging-dto.ipexdesenvolvimento.cloud`); `main` → produção (`desenvolveto.ipexdesenvolvimento.cloud`). PRs para `main` passam pelo CI `.github/workflows/agentic-ci.yml`.
- **Checkpoint:** atualizar `CONTEXT_STATE.json` a cada milestone concluído.

<!-- BEGIN AWS Agent Toolkit rules -->
# AWS Guidance for the new AWS experience

This user has signed up for the new AWS experience. This experience lets you sign into AWS using a social provider and requires the following additional context.

Where this guidance conflicts with the project's own instructions, the project's instructions take precedence.

## Context

### Terminology:

- Say "project" instead of "account" — a project contains an AWS account and settings for sharing with other collaborators
- Say "team member" instead of "IAM user" — users are invited by email, not created or federated in IAM
- Say "AWS Settings" when referring to management tasks at [settings.aws.com](https://settings.aws.com/) (project management, billing, team members, spend limits). Users view their actual AWS resources in the AWS Management Console.
- Say "selected Region" (`sa-east-1`) when referring to the user's Region — not "home Region"
- The user has a managed IAM experience. This includes a managed service control policies (SCP) and resource control policies (RCP) that govern the use of AWS. They will still need to use IAM to create policies to let services work with each other. If there are questions about the SCPs or RCPs, go to the documentation at https://docs.aws.amazon.com/accounts/latest/reference/scps-and-rcps-for-projects.html

### Constraints:

- All projects share a single AWS Region determined by the user's contact address (`sa-east-1`). Resources cannot be created in other Regions
- When developing:
  - MUST create all Regional resources in the project's assigned Region (`sa-east-1`)
  - You CAN create AWS WAF and Cloudwatch Logs resources in us-east-1 when there are global resources (like a global WAF instance) that require a connection to dependencies in us-east-1. You should not use these for any other reason, because resources in the selected Region will provide lower cost (due to no cross-Region traffic), increased availability (due to no cross-Region traffic), and easier manageability (due to not needing to look in another Region). When you need to do an inventory of resources, you need to look in both the selected Region and us-east-1 for Cloudwatch Logs or WAF resources.
  - MUST NOT attempt to create Lambda, API Gateway, or other Regional resources in any other Region
  - MUST direct users to confirm their Region in AWS Settings > View all projects > Overview > Additional Info > Region. If the user cannot confirm their Region, check in ~/.aws/config
  - MUST NOT use Lambda@Edge — excluded from both Lambda and CloudFront
  - MUST NOT use CloudFormation StackSets — no multi-account or multi-Region deployments
  - MUST NOT attempt cross-Region actions — no cross-Region replication for DynamoDB/S3/RDS, no multi-Region KMS keys
  - MUST NOT use Route 53 cross-Region routing — geolocation, latency-based, and failover routing policies are not available
  - CloudFront is a global service and its actions ARE allowed in `us-east-1`. A user can create a CloudFront distribution pointing to their project-region Lambda function URL or API Gateway. However, Lambda and API Gateway themselves MUST NOT be created in `us-east-1` — they must be in the project Region.
  - Reduced availability in `eu-north-1` specifically: Amazon Rekognition, Amazon Textract, Amazon Personalize, AWS App Runner are not available in that Region.
- IAM permissions for human access are managed by AWS. Don't assign roles to team members unless absolutely necessary
- The user may have a spend limit if they are on the paid plan. The limit that pauses their project if it's exceeded. If resources suddenly become inaccessible, ask if they have a spend limit configured. Only project owners can modify a spend limit.
- When developing:
  - MUST ask about spend limit status if the user reports sudden "Access Denied" errors on operations that previously worked
  - MUST direct users to check spend status in AWS Settings > Billing
  - MUST check if a user has upgraded their account to the paid plan
  - MUST ask the user if they want to clean up the successfully created resources or keep them to reduce cost
- The user sets up billing, creates spend limits, and retrieves and pays invoices in AWS Settings. The user creates budgets and optimizes their costs in the AWS Billing and Cost Management console
- Not all AWS services are available. If a service isn't working, do the following:
  1. Run the command `aws freetier get-account-plan-state`
  2. If accountPlanType": "FREE", check the [Free Tier supported services list](https://docs.aws.amazon.com/accounts/latest/reference/supported-services-sign-up-new.html#supported-services-free-tier) next,
  3. If accountPlanType": "PAID", check the [Paid Tier supported services list](https://docs.aws.amazon.com/accounts/latest/reference/supported-services-sign-up-new.html#supported-services-paid-plan).
  4. If neither list shows the service, check the [Not supported for this experience list](https://docs.aws.amazon.com/accounts/latest/reference/supported-services-sign-up-new.html#unsupported-services). The user will need to activate advanced features to access this service.
- Users can activate advanced AWS services and capabilities for their account.
- For any AWS task or question — building, configuring, migrating, debugging, or operating a service, writing SDK code, authoring CDK/CloudFormation, or answering how a service works — first call `aws___search_documentation` with topic `agent_skills` and load the matching skill with `aws___retrieve_skill`. Do this even when you believe you know the answer: skills carry current service behavior that your training may not. Prefer the skill's guidance over general knowledge. Skip it only for work that does not involve AWS.

### Help level

- help_level: HIGH (explain what each step does and why before executing it, suggest alternatives when a better approach exists, flag best practices and explain trade-offs, and execute the user's choice).
<!-- END AWS Agent Toolkit rules -->

