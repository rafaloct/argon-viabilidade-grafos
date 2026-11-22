# Fila — Auto-desenvolvimento (Desenvolve TO / argon-viabilidade-grafos)

> **Fonte única de verdade** das tarefas do loop autônomo `loop-agy.sh`.
> O agente (`agy`) drena esta fila em ciclos; você pode adicionar, reordenar
> ou bloquear tarefas editando este arquivo no Obsidian.
> Protocolo completo (guardrails + runbook de infra): `docs/vault/21_CICLO_AUTO_DESENVOLVIMENTO.md`.

## Formato

Cada tarefa é uma linha neste padrão:

`- [ ] Título da tarefa — detalhe do que fazer #argon #P1`

| Tag | Significado |
|---|---|
| `#argon` | Tarefa deste repositório (Desenvolve TO). Tasks de outros projetos ficam fora desta fila. |
| `#P0`–`#P3` | Prioridade (P0 urgente … P3 backlog) — o loop pega sempre a primeira linha não-`#manual` |
| `#manual` | **Exige humano** (dashboard, UI externa, credencial) — o loop ignora |
| `#ssh` | Depende de SSH `tutor-tds-vps` no codespace — se a chave faltar, vira `#manual` (ver protocolo §4.2) |

## Regras para quem edita a fila

- Uma tarefa = uma fatia vertical completa (backend + UI + teste + doc), pequena o suficiente para um ciclo.
- Critérios de aceite objetivos sempre que possível (endpoint, teste, contagem).
- Nunca colocar segredos, tokens ou dados pessoais em tarefas.
- O agente marca `- [x]` na **mesma linha** com sufixo ` → commit <sha>` ao concluir.
- Se a tarefa estiver já feita, marque `- [x]` direto — o agente não refaz.

---

## Pronto para agentes

### P1 — Infra e segurança de endpoints

- [x] CI self-hosted — Java gate quebrado: `mvn: command not found` no runner EC2 `devin-ec2` desde a migração `418142f` (ubuntu-latest → self-hosted); falha idêntica em todos os pushes posteriores (5+, incluindo docs-only). Corrigir instalando Maven no runner/AMI **ou** adicionar step de setup no job `java-core-gate` (apt `maven`, sdkman ou `mvnw` wrapper no `backend-java`) — BLOQUEIA merge autônomo em main (PR #42 e todos os futuros) #argon #P0 → commit 27c7d4c
- [x] Tokens de endpoint — Gerar `OPPS_REFRESH_TOKEN` e `COLLECT_RESPONSE_TOKEN` (`openssl rand -hex 32`), gravar no env Dokploy staging+prod (protocolo §4.3), adicionar headers `X-Refresh-Token`/`X-Collect-Token` nos workflows n8n `N0Ff3owUE4K3eQr3` e `5c5n3A96xynoSidQ` via MCP + `.env.example`, validar 403 sem token e 200 com token #argon #P1 #ssh → commit 696a10f
- [x] ADR-004 — Registrar no vault a decisão de versionamento do obsidian-vault (segredos fora via .gitignore, sincronização Livesync pendente) #argon #P1 → commit 057599e
- [x] Migration Supabase — Versionar seed dos 6 vetores strategic_vectors (TO1993_*/TO2045_*) e policies RLS em `supabase/migrations/` #argon #P1 → commit 90a4a31
- [x] Testes — Cobrir `src/despacho_agencia.py`: conformidade trabalhista (5 obrigações), cofre de arquivos em 3 grupos, roteiro de agências BASA e minutas de despacho com canhoto #argon #P1 → commit 0922b27
- [x] Testes — Cobrir `src/aws_bedrock.py`: TaskTier router (reasoning/extraction/vision/deep_audit), fallback entre modelos, guardrail on/off, gate de orçamento 80% #argon #P1 → commit a17dfdd

### P2 — Persistência e integrações

- [x] parity_audit_logs — Persistir logs de auditoria de paridade Java↔Python usando `service_role` (ler valor do env do container via §4.3; pendência pós-cutover M72) #argon #P2 #ssh → commit dbe097d
- [x] Backfill — Persistir o grafo baseline do projeto Duty Charque via `POST /projects/evaluate?persist_graph=true` e conferir contagens (~152n/235e) no Supabase #argon #P2 → commit 947fbb1
- [x] M96 follow-ups — Deduplicação de documentos no pré-check socioambiental, formato numérico US e avaliação do CRUD Java fase 4 (opcional) #argon #P2 → commit 14ac90b

### P3 — Produto e dados

- [x] SEPLAN-TO — Refinar vocações dos 20 municípios do snapshot IBGE com Perfil Socioeconômico Municipal (pesquisa web; fontes: PNDR III MIDR + Portaria SEPLAN 91/2024 + LC 172/2026) #argon #P3 → commit c5f4190
- [x] Observatório — Validação visual/funcional do render em produção (primeira carga, filtros, "Carregar mais oportunidades") via curl/browser disponível #argon #P3 → commit e2696da

- [x] DATA-1 Camada de ingestão de bases oficiais de custos — Implementar coletores + tabela `cost_reference` versionada (fonte, orgao, tabela, municipio_ibge, periodo, valor, url, fetched_at, hash) alimentando os 4 casos-base. Fase 1: API SIDRA v3 (PAM 5457, PPM 3939/3940, Abate 1092, IPCA 1737, IPP 6903) + ANEEL CKAN tarifas Energisa TO (A4/B2-rural/B3) + CONAB preços (fallback CSV). Fase 2: PNCP/Compras.gov para equipamentos, SINAPI-TO composições. Aplicar regras do catálogo: gross-up ICMS/PIS-COFINS no ANEEL, deflator IPCA p/ séries nominais, bloquear fontes privadas na lista de alerta. Spec: docs/vault/28_BASES_DADOS_CUSTOS_OFICIAIS.md #argon #P2 → commit 9826a0c

## Onda GAP-P0 — fechamento de gaps vs fontes oficiais (docs/design/GAP-ANALYSIS-FONTES-2026.md §4)

> Backlog priorizado do DTO-KB-2. Fontes: `obsidian-vault/Desenvolve TO/conhecimento/` + `docs/design/MOTOR-OFICIAL-BASA.md` + `MODELO-DADOS-OFICIAL-BASA.md`. **Invariante Golden Master**: mudanças de cálculo são opt-in/consultivas; bugs de lei/texto corrigidos de imediato; `pytest` verde obrigatório.

- [x] GAP-01 Corrigir leis estaduais TO + PROSPERAR vs PROINDUSTRIA + FINAM/SUDAM (DIV-01) — spec: GAP-ANALYSIS §4 GAP-01; fontes: conhecimento/07-incentivos + to-sics/6b9wypu38j6p; modulos src/regional_policies.py (L5, L66-69, L148-154), src/despacho_agencia.py (L532-547, L578-592), tests/; criterio: zero "Lei 1.201/2000", PROSPERAR (Lei 1.355/2002) restrito a Turismo, 7 leis ICMS TO por setor/CNAE + FINAM/SUDAM (Lei 9.532/1997, guarda lucro_real) testadas, alerta transicao IBS 2029-2032, Golden Master intacto #argon #P0 #backend → commit b063fab
- [x] GAP-02 Motor Check_up BASA (12 travas oficiais) + comprometimento <=70% (1,43x) + fix bug "12 anos" (DIV-02/DIV-05) — spec: GAP-ANALYSIS §4 GAP-02; modulos src/credit_review.py (L301), src/engine.py, src/documents.py, src/export_xlsx.py; criterio: bloco checkup_basa deterministico com 12 travas (Giro<=50%, Cap.Social/Endiv>=30%, Redito/Receita>=10%, TIR[15%,35%], PN[5%,40%], Comprometimento<=70%/PRONAF<=80%, Receita/LAIR historico) em evaluate/credit_review/XLSX; DSCR 1,35x sinaliza Insatisfatorio; Golden Master intacto #argon #P0 #backend → commit daa0723
- [x] GAP-03 Garantias estruturadas: Inicial vs Final, deducao 1,3x dividas em ser, pisos por linha e escada ROV/Laudo (DIV-03) — spec: GAP-ANALYSIS §4 GAP-03; fontes: conhecimento/04 §5, 05 §2.1, MOTOR-OFICIAL §6; modulos src/despacho_agencia.py, src/domain_fco.py, src/documents.py; criterio: separacao preexistentes/a-adquirir/progressivas, deducao 1,3x responsabilidades_em_ser_basa_rs, pisos 130% FNO/100% hipoteca custeio/167% outras/0-100% PRONAF, trava ROV<=500k, Laudo NBR 14653 >500k, Validacao BASA >1M — tudo testado #argon #P0 #backend → commit e7bc457
- [x] GAP-04 Enquadramento de porte oficial: Grupo Economico (>=10% ou ingerencia), faixa Pequena-Media (R$4,8M-16M) e RABAP rural (DIV-04) — spec: GAP-ANALYSIS §4 GAP-04; fontes: conhecimento/01 §2.2; modulos src/legal.py, src/engine.py, backend-java LegalFramingService.java; criterio: rob_grupo_economico_rs, 6 faixas FNO/BNDES, redutor 50% RABAP (6 atividades), regra condominio, regra 70% cooperativas (1 Grande contamina); testes leite/piscicultura/cooperativa/coligada>=10%/faixa 4,8-16M #argon #P0 #backend → commit 794165d
- [x] GAP-05 Entidade endividamento previo SCR (Quadro 12 colunas) + restritivos opt-in na data do protocolo — spec: GAP-ANALYSIS §4 GAP-05 (esforco G, pode aterrar em 2 commits); fontes: conhecimento/05 §4, MOTOR-OFICIAL §5; modulos src/engine.py, src/credit_review.py, src/documents.py, src/export_xlsx.py, supabase/migrations/; criterio: dividas_existentes_scr[] com 12 colunas oficiais + basa_sn + vencido_rs/prejuizo_rs, restritivos (data_consulta, serasa/cadin/ciob/rating AA..H), servico da divida previa deduzido do CFADS/CAPAG em modo opt-in, trava vencido+prejuizo>0 ou rating D..H, defaults vazios preservam Golden Master, quadro renderizado no Definitivo/XLSX #argon #P0 #backend → commit 4c101d6
- [x] GAP-06 Multi-participantes e arvore societaria (titular, socios, conjuge, avalistas, grupo economico, capital social) — spec: GAP-ANALYSIS §4 GAP-06; fontes: conhecimento/01 §2.2, 05 §1, 06 §2, MODELO-DADOS §5.2; modulos src/engine.py, src/domain_fco.py, src/documents.py, supabase/migrations/; criterio: participantes[] + grupo_economico[] + capital_social (autorizado/subscrito/integralizado) alimentando Carta Consulta blocos 1-3, outorga conjuugal para avalistas, Carta de Anuencia, FIP_CONTROPER; entidade aditiva sem quebrar Golden Master #argon #P0 #backend → commit 34d75c8
- [x] GAP-07 Conformidade BASA Ambiental 2026 + Geodesia SIRGAS2000 (NP 440) + Formulario ASG (NP 415) (DIV-08) — spec: GAP-ANALYSIS §4 GAP-07; fontes: conhecimento/03 §1-5, 05 §3; modulos src/socioambiental.py, src/documents.py, src/export_pacote.py; criterio: validade protocolo 90d, vegetacao densa >0,5ha, PDF<=3MB, 3 dispensas CAR + 3 CAR coletivos, coproprietarios CAR + 4 assinaturas LGPD, validador SIRGAS2000 (>=6 casas + altitude ortometrica + .shp), bloco opt-in 7 pilares ASG; testes unitarios #argon #P0 #backend → commit 0a355bf

## Onda AUDITORIA-CLAUDE — teste de metodologia e confidencialidade (solicitacao do mantenedor 2026-11-22)

> Auditoria adversarial rodada com modelo Claude (claude-sonnet-5-5-high). Escopo: SOMENTE relatorio + evidencias reproduziveis; NAO corrigir achados em logica de producao (correcoes viram itens de fila proprios). Nunca imprimir valores de secrets/env — verificar apenas presenca/absorcao. Golden Master intacto; pytest verde.

- [x] AUD-MET-1 Auditoria da metodologia de avaliacao de credito (motor deterministico + IA consultiva) — auditar engine.py (DAG), credit_review.py, checkup_basa.py, endividamento_scr.py, domain_fco.py, socioambiental.py, participantes_societario.py contra a metodologia oficial BASA (docs/design/MOTOR-OFICIAL-BASA.md, MODELO-DADOS-OFICIAL-BASA.md, GAP-ANALYSIS-FONTES-2026.md); e a camada IA ai_flows.py, bot_brain.py, coach.py, aws_bedrock.py (TaskTier router, guardrails, budget gate), contextual_help.py, audio_transcribe.py, ocr_local.py. Testes adversariais: entradas zero/negativas/NaN/extremas, ordem e ciclos no DAG, reproducibilidade de resultados, integridade Golden Master, risco da IA induzir recomendacao incorreta a banqueiro (alucinacao de formula, ausencia de citacao de fonte, bypass de guardrail). Saida: docs/audit/AUDITORIA-METODOLOGIA-2026-11-22.md com achados AUD-MET-NN ordenados por severidade, cada um com evidencia reproduzivel (script/teste em tests/audit/ ou scripts/) e recomendacao #argon #P0 #docs #backend → commit ebae186
- [x] AUD-CONF-1 Auditoria de confidencialidade e seguranca do Desenvolve TO — mapear e testar: auth.py (autenticacao/sessao/PIN), db.py + supabase/migrations/*.sql (RLS, service_role, exposicao anon/authenticated), cofre de documentos (documents.py, documentos_guia.py, checklist_documental.py, importer.py, capex_extract.py), fluxos IA (aws_bedrock.py, bot_brain.py, ai_flows.py — que dados saem p/ Bedrock/OpenRouter: PII, financeiros, sigilo? RAG vaza contexto entre projetos/tenants?), exports (gdocs_export.py com links anyone_writer, export_xlsx.py, export_pacote.py), frontend static_index.html e assets (segredos/chaves no client), webhooks/endpoints (mercadopago_checkout.py, api.py, api_fco.py), Google OAuth. Verificar PRESENCA de secrets sem imprimir valores. Saida: docs/audit/AUDITORIA-CONFIDENCIALIDADE-2026-11-22.md com achados AUD-CONF-NN por severidade, evidencia reproduzivel e recomendacao #argon #P0 #docs #backend → commit f5515ea

## Bloqueadas — exigem humano (#manual)

- [x] Mercado Pago — Implementar checkout da taxa de elaboração (2% do financiamento, `taxa_elaboracao_projeto_pct_fin`/`custo_projeto_total` em `src/engine.py`): endpoint de preferência Checkout Pro/Transparent + webhook de notificação com validação `MERCADOPAGO_WEBHOOK_SECRET` — credenciais JÁ configuradas: `MERCADOPAGO_ACCESS_TOKEN`/`MERCADOPAGO_PUBLIC_KEY`/`MERCADOPAGO_WEBHOOK_SECRET` no env Dokploy (prod `10e8rRTc89tqnapVM7V5i` + staging `EbyWj4XkD-FvvBpkXdGYw`, UPDATE 2 em 2026-11-17) e GitHub secrets do repo; token validado via `GET /users/me` (id 643850371, MLB). Não há checkout pré-existente — criar módulo do zero #P3 → commit e20c09f

- [x] Export — Gerar Carta Consulta/Projeto Definitivo como Google Doc editável com link compartilhável — RESOLVIDO 2026-11-17 (M137): `src/gdocs_export.py` (OAuth refresh flow + upload multipart/related HTML→`application/vnd.google-apps.document` + permission anyone/writer|reader|restricted); endpoints `POST /projects/export/google-doc` e `POST /projects/{id}/export/google-doc` (kind=carta_consulta|definitivo, share=anyone_writer|anyone_reader|restricted); UI com 2 botões na seção Dossiês; credenciais `GOOGLE_OAUTH_*` decriptadas do `upstream_oauth` do Junctio (scrypt+AES-GCM) e provisionadas no env Dokploy staging+prod; E2E real em staging: Doc `1PX0OSC4b62j8pT8t0WyIGe1P-S-JunINRzlgETJ3BYY` + `1hXq7-Rur7Cqhm0wvqItkXciPNuEDPoDBz8C0X7f0YDA` com link público 200 e conteúdo oficial; 805 testes verdes → commit 04b499e
- [x] Java Core staging — Configurar credencial Postgres `fco_core_staging` no `desenvolveto-core-java-staging` (hoje H2 in-memory) → RESOLVIDO 2026-11-17: pooler Supabase voltou; env atualizado no Dokploy DB + `docker service update` (Postgres driver, `currentSchema=fco_core_staging`, `JPA_DDL_AUTO=update`, G1GC); evidência: `HikariPool-1 - Added connection org.postgresql.jdbc.PgConnection`, `Started FcoCoreApplication in 57s`, `/actuator/health` = `UP`, container healthy — BLOQUEADO: VPS `46.202.150.132` com timeout TCP IPv4 para `aws-0-sa-east-1.pooler.supabase.com:5432/6543` (e containers Docker sem IPv6 para `db.*.supabase.co:5432`); inclusive `desenvolveto-core-java` prod está em crash-loop pelo mesmo motivo. Exige liberar saída IPv4 :5432/:6543 ou habilitar IPv6 no Docker/Supabase #manual #P2 #ssh

- [x] RLS — Endurecer policies para deny anon writes em `projects`/`graph_nodes`/`graph_edges` → RESOLVIDO em `b56c9ad`: migration `supabase/migrations/010_harden_rls_core_tables_anon.sql` aplicada (ENABLE RLS + DROP `allow_all_*` + REVOKE anon/authenticated) #manual #P0
- [x] DTO-UI-1 Redesign UI Desenvolve TO — disciplina Taste Skill no app (static_index.html): tokens elevados, iconografia SVG autoral substituindo TODOS os 60 emojis (⚠🏛✅📄✔⚡🧠🤖 etc.), ritmo/densidade, zero regressão funcional; loop de crítica visual com agy (visão nativa) + Playwright conforme spec docs/design/REDESIGN-UI-TASTE-2026-11-21.md #P1 #frontend → commit 3cf0622
- [x] DTO-RE-1 Minerar motor de calculo oficial BASA do VBA extraido — em obsidian-vault/fontes-oficiais/basa-amazonia/reversao/vba/ (amazonia_vba.txt 81k linhas + projrural_vba.txt 44k): extrair TIR/VPL/payback, amortizacao (PRICE/SAC/carencias FNO), CAPAG, endividamento SCR e regras de aprovacao; saida = docs/design/MOTOR-OFICIAL-BASA.md com formulas e campos citando modulo VBA de origem #P0 #docs → commit 33bccb5
- [x] DTO-RE-2 Extrair modelo de dados oficial — campos de formularios (Frm_*.frm nos dumps VBA), tabelas .accdb (via Jackcess/strings MSysObjects) e JSONs FIP_CONTROPER; saida = docs/design/MODELO-DADOS-OFICIAL-BASA.md comparavel ao modelo atual do app #P1 #docs → commit a952f7a
- [x] DTO-KB-1 Consolidar conhecimento das fontes oficiais — ler os PDFs-chave em obsidian-vault/fontes-oficiais/basa-amazonia/documentos/ (manual projetista V1.3, cartilha engenharia 2025, planilha projeto economico, SCR, roteiros, declaracoes) e TO SICS; extrair regras de elegibilidade, campos obrigatorios, documentos exigidos e armadilhas em notas estruturadas obsidian-vault/Desenvolve TO/conhecimento/ (uma nota por tema, com fonte citada); atualizar MOC #P1 #docs → commit 8181d37
- [x] DTO-KB-2 Gap analysis app vs fontes oficiais — comparar o que o Desenvolve TO modela hoje (motor DAG, entidades, documentos gerados, memorial) contra as regras extraidas em conhecimento/: listar divergencias, campos faltantes e regras oficiais nao cobertas; saida = docs/design/GAP-ANALYSIS-FONTES-2026.md priorizado #P1 #docs → commit ad1e4c2
- [ ] Rotação de segredos — `SUPABASE_SERVICE_ROLE_KEY`, OpenRouter e `chave-api-dados` expostos em chat: gerar novos, atualizar env Dokploy (via §4.3) + Codespaces/GitHub secrets (fora do alcance do agente — `gh` ausente) #manual #P0
- [x] n8n — `create_workflow` falha por FK `workflow_entity.versionId → workflow_history.versionId` → RESOLVIDO 2026-11-17: bug upstream n8n (saveVersion() engole erro de insert em workflow_history — PR n8n-io/n8n#26675); instância atualizada 2.15.0→2.48.4 via `docker compose pull/up` no host Dokploy; evidência: create+delete de workflow teste via gateway MCP OK, 78 workflows intactos #manual #P1
- [x] Dokploy envs — Definir `N8N_MISSING_INPUTS_WEBHOOK` e `EVOLUTION_*` nos apps staging/prod → VERIFICADO ao vivo 2026-11-17: as 6 vars presentes no env dos containers prod (`desenvolveto-prod`) e staging (`desenvolveto-staging`, réplica nova) #manual #P1
- [x] Evolution→n8n — Validar fluxo completo com mensagem real de WhatsApp → RESOLVIDO 2026-11-17: webhook per-instance `tds-evo-wa` registrado na Evolution (MESSAGES_UPSERT/UPDATE, SEND_MESSAGE, CONNECTION_UPDATE, QRCODE_UPDATED); evidência exec n8n 7763-7771 (17:22 UTC): msg real c/ DDD 63 → workflow 7Z1ybqdVCr91gxKm → fan-out → 5c5n3A96xynoSidQ → Responder Sem Projeto → Evolution sendText → SERVER_ACK (resposta entregue ao WhatsApp). Pendente não-bloqueante: resposta IA do RAG bot falha c/ AnythingLLM 404 "Missing or invalid collection context" sob carga do VPS (load 18) #P1
- [x] Obsidian Livesync — Configurar plugin Self-hosted Livesync no vault apontando para `obsidian-livesync` do Dokploy → CONFIGURADO 2026-11-17: CouchDB `brain.ipexdesenvolvimento.cloud` (container `desenvolveto-obsidianlivesync-matw8w-couchdb-1`) verificado — DBs `vault_fomento`/`brain` existiam vazias (doc_count=0, nenhum sync anterior); plugin obsidian-livesync 1.0.50 instalado em `Documents/Obsidian Vault/.obsidian/plugins/`, `community-plugins.json` habilitado, `data.json` com URI/user/db `vault_fomento` + criptografia ON (passphrase em `.livesync-passphrase.txt` no vault — copiar p/ gerenciador de senhas). PENDENTE verificação: usuário reiniciar Obsidian p/ primeiro sync encher `vault_fomento` #P0
- [x] SSH codespace — Instalar chave `tutor_tds_vps` em `~/.ssh/` do codespace para destravar as tarefas `#ssh` → feito: chave copiada, `~/.ssh/config` criado, `ssh tutor-tds-vps` testado OK (hostname srv1533541, containers desenvolveto visíveis) #manual #P0


## Bot WhatsApp DESATIVADO A PEDIDO DO USUARIO (2026-11-17) — NAO REATIVAR

Usuario esta usando outra aplicacao (Chatwoot, instancia whatsapp_chatwoot) com
o mesmo numero. NAO reativar nada abaixo sem pedido explicito do usuario:

- Webhook Evolution tds-evo-wa em tds_suporte_audiovisual -> enabled=false
- n8n NZragGltaoFmDNfH (Missing Inputs -> WhatsApp) -> active=false
- n8n 5c5n3A96xynoSidQ (Inbound -> collect-response) -> active=false
- n8n 7Z1ybqdVCr91gxKm (TDS Evolution RAG Bot) -> active=false
- Obs: ao reativar webhook, restaurar events: MESSAGES_UPSERT, MESSAGES_UPDATE, SEND_MESSAGE, CONNECTION_UPDATE, QRCODE_UPDATED (a API zerou a lista no disable)

Tarefas UX-5/UX-6 (bot WhatsApp): implementar codigo e OK, mas NAO testar com
mensagens reais nem reativar webhook/workflows enquanto esta nota existir.

## Auditoria UX producao (input do usuario, 2026-11-18)

Fonte: inspecao manual de https://desenvolveto.ipexdesenvolvimento.cloud (home, Modo Tecnico c/ Duty Charque, /manual, /docs) + proposta de design ergonomico. Spec completa: docs/vault/23_AUDITORIA_UX_PRODUCAO.md

- [x] UXF-1 Abas vazias Modo Tecnico — `Painel da Planilha (14 Abas K-Dense)` e `Grafo DAG (Cytoscape)` renderizam so cabecalho/filtros, canvas em branco: implementar conteudo OU ocultar ate ter dados; nunca deixar aba vazia visivel #argon #P0 → commit a53709f
- [x] UXF-2 Link quebrado + artefatos no manual — `/vault/INDEX_VAULT.md` retorna JSON {"detail":"Not Found"} (remover link ou servir arquivo); `/manual` exibe `---` literais acima dos <hr> #argon #P0 → commit 7444f7f
- [x] UXF-3 Separar produto de infra — remover botoes Swagger/ReDoc/Health da barra do Modo Tecnico; restringir `/docs` e `/redoc` em producao (env flag, auth ou 404 fora de staging) #argon #P0 → commit 1b9fa08
- [x] UXF-4 Copy + responsividade Modo Tecnico — trocar jargao de engenharia ("14 Abas K-Dense", "Grafo DAG (Cytoscape)", "Engenharia reversa e reestruturacao algoritmica") por termos de analise de viabilidade; encurtar placeholders truncados ("Ex.: Queijaria Capim Dourado — Associação de M...", "Buscar nó (ex: rob, vpl, pef, obra"); corrigir overflow horizontal da barra de abas em desktop #argon #P1 → commit 00d37cb
- [x] UXF-5 Dobra inicial — recolher bloco do assistente IA ("Prefere so contar do seu jeito?") para acionador discreto; remover link duplicado p/ modo tecnico (manter so "Visao do Analista" no cabecalho) #argon #P1 → commit 151b6f3
- [x] UXF-6 Versao unica — sincronizar numero entre UI (`v1.9.0` barra), manual (`1.27`) e API (`1.29.0` Swagger): fonte unica de verdade (ex.: version.py ou build stamp) #argon #P2 → commit 81c50cf

- [x] UXF-7 Vazamento de parametros do caso-base — ao trocar o produto na Etapa 2 (ex.: Queijo coalho), a avaliacao bancaria da Etapa 4 herda coeficientes do caso-base Charque bovino (`subproduto_nome`, `coef_materia_prima_por_kg`, marcados REQUIRES_CONFIRMATION): isolar estado inicial do projeto para que novo produto nao misture coeficientes de outra cadeia produtiva #argon #P0 → commit 836fcc4
- [x] UXF-8 Card flutuante sobrepoe avancar — `PREVIA AO VIVO DO SEU PROJETO` (canto inferior direito) cobre parcialmente o botao primario e o quadro informativo do FNO na Etapa 3: reposicionar/recolher para nunca sobrepor navegacao #argon #P0 → commit ff46173
- [x] UXF-9 CNPJ fallback silencioso no e-FNO — exportador injeta `00000000000191` quando CNPJ vazio: exigir CNPJ real OU aviso explicito e confirmacao antes de gerar o payload e-FNO (risco de protocolo invalido) #argon #P1 → commit ff63b65
- [x] UXF-10 Modelo de IA exposto — memorial tecnico da Etapa 4 exibe identificador interno `openrouter:nvidia/nemotron-3.5-super-vl:free`: substituir por rotulo neutro (ex.: assistente de analise) ou omitir #argon #P1 → commit 02903d5
- [x] UXF-11 Auditoria mobile 375px — revisar Trilha do Produtor em viewport mobile (Etapa 1-4, Modo Tecnico, manual): prioridade ao card PREVIA AO VIVO, barra de abas e campos truncados #argon #P2 #audit → commit 3230614

## Integracao Receita RTC + CNPJ publico (input do usuario, 2026-11-18; spec docs/vault/25_CALCULADORA_RTC_E_BASE_CNPJ.md)

- [x] TRIB-1 Auditoria tributaria OBSERVED — mapear onde aliquotas/impostos entram hoje no fluxo de caixa (ICSD/VPL/TIR) e avaliar `ReceitaFederal/calculadora-rtc-regime-regular` + `calculadora-rtc-simples-nacional` (MIT, Java 21, LC 214/2025): decidir sidecar API vs port das tabelas `/dados-abertos/aliquota-*` p/ projeção CBS/IBS/IS por UF/municipio; plano em docs/vault/26_PLANO_RTC.md sem implementar ainda #argon #P0 #audit → commit 40705a0
- [x] TRIB-2 CNPJ autofill inteligente — estender `searchCNPJ` da Etapa 1 com base publica CNPJ (ETL `aphonsoar/Receita_Federal_do_Brasil_-_Dados_Publicos_CNPJ` ou API equivalente): razao social, municipio, CNAE e flag Simples Nacional → auto-selecionar regime tributario e sugerir cadeia produtiva na Etapa 2; elimina fallback generico e reduz atrito #argon #P1 #backend → commit 9bf452c
- [x] TRIB-3 Lastro oficial no memorial — apos TRIB-1, referenciar calculadora RTC e codigos de verificacao da Portaria Cotec 342/2026 no memorial tecnico/exportacoes (credibilidade na analise BASA) #argon #P2 → commit 004c5a1

- [x] TRIB-4 F1 Snapshot tabelas RTC — `scripts/extract_rtc_tables.py`: clona repo RFB pinado commit 150cccbe, verifica SHA-512 zip + SHA-1 commit vs Portaria Cotec 342/2026, gera SQLite (flyway:migrate) OU parse INSERTs das tabelas ALIQUOTA_*/SITUACAO_TRIBUTARIA/CLASSIF_TRIBUTARIA/NCM; exporta `src/rtc_data/*.json` com _meta {fonte, repo, commit, sha512_zip, portaria, gerado_em}; teste de schema/integridade; zero fetch em runtime (§7-F1 do plano 26) #argon #P1 #backend → commit 7fe3505
- [x] TRIB-5 F2 Transicao IVA dual opt-in — `src/rtc_tables.py` (padrao connectors_bcb) + inputs opcionais `ano_inicio_operacao`, `ncm_produto` (8 dig), `codigo_ibge_municipio`; `regime_consumo="iva_dual_transicao"` projeta ano a ano o blend LC 214 arts.343-348 (2026 teste · 2027-28 CBS plena+IBS 0,1% · 2029-32 ICMS/ISS 90→60% inverso · 2033 pleno); credito IVA espelhando icms_credito (G4); aliquota ICMS por UF (G1); cenarios ref 26,5%/oficial/28%; GUARDRAIL: Golden Master intacto, so opt-in; ICMS-TO corrige p/ 20% derivado (§7-F2) #argon #P0 #backend → commit 391befd
- [x] TRIB-6 F3 Nota Simples — documentar no bloco `reforma_tributaria_consumo` que aliquota efetiva interna (RBT12) cobre desembolso do mutuario e que split IBS/CBS no DAS aguarda PGDAS-D/Receita Integra (R16); sem codigo (§7-F3) #argon #P3 → commit 9ab7397
- [x] TRIB-7 F4 Lastro rtc_fonte — bloco `rtc_fonte` em `reforma_tributaria_consumo` citando repo+commit+Portaria+hash verificado; mapa curado `presets_to → ncm` p/ ~10 casos-base TO; `ncm_produto` como override no memorial (§7-F4) #argon #P2 → commit 004c5a1
- [x] TRIB-8 F5 Sidecar RTC (gatilho condicional) — `desenvolveto-rtc`: eclipse-temurin:21 + clone pinado + flyway:migrate + api-regime-geral.jar perfil offline; `src/rtc_client.py` timeout+fail-open p/ tabelas F1; adaptador projeto→operacao anual (NCM+cClassTrib F2, aliquotasNominais=cenario); Dokploy staging; endpoint interno POST /rtc/regime-geral → CALCULO_SIMULADO; SO IMPLEMENTAR se fidelidade total ao motor oficial for exigida (avaliar necessidade antes — default: pular e registrar decisao) (§7-F5) #argon #P3 #backend → commit 4e0f9e6

## UX Rework + Agente Companheiro (ver docs/vault/22_UX_REWORK_E_AGENTE_COMPANHEIRO.md)

- [x] UX-1 Plain language — Criar `src/plain_language.py` (mapa jargão→linguagem do produtor, auditável) e aplicar labels traduzidos nas seções críticas do `src/static_index.html` (NCG→'dinheiro parado no giro', ICSD→'folga de caixa p/ banco', TIR→'rentabilidade'); todo termo técnico com tooltip de 1 frase #argon #P1 → commit d3c01f3
- [x] UX-2 Wizard progressivo — Converter `src/static_index.html` em stepper por etapas (Identificação→Enquadramento→Custos→Financeiro→Documentos→Revisão) com barra de progresso, voltar/avançar, perguntas condicionais por porte/segmento/município, e tela de revisão final; manter modo formulário completo alternativo #argon #P1 → commit 0b06d0e
- [x] UX-3 Ajuda contextual — Cards inline 'por que pedimos isso' nos campos sensíveis (faturamento, dívidas, garantias, sócios) + exercícios de pensamento por etapa (ex.: 'some ração+frete+embalagem por saco') #argon #P2 → commit 053b58b
- [x] UX-4 Coach contextual determinístico — Painel/insights por nó pendente do DAG usando `/projects/evaluate` + `alertas_integridade`, templates por nó SEM LLM na v1 #argon #P2 → commit ac06fb4
- [x] UX-5 Bot WhatsApp — Corrigir AnythingLLM 404 'Missing or invalid collection context' no workflow `tdsRagWorker001` e dar contexto de projeto por telefone ao bot RAG #argon #P1 #ssh → commit dd7949a
- [x] UX-6 Bot WhatsApp camada Bedrock — Avaliar/migrar cérebro do bot p/ `src/aws_bedrock.py` + RAG próprio; respostas com fonte citada, escalonamento humano, guardrails LGPD #argon #P2 → commit 4f67fb8
- [x] UX-7 Entrada multimodal — Expor na UI o fluxo áudio (`audio_transcribe.py`+`extract_mvps_from_transcript`) e foto→OCR (`ocr_local.py`/`capex_extract.py`) como pré-preenchimento revisável por seção #argon #P2 → commit 6669fcb
- [x] UX-8 Tela de revisão estilo WIC — Resumo por seção, pendências destacadas, estimativa de próximos passos e capa 'como usar no banco' nas exportações #argon #P2 → commit 3ef9092
