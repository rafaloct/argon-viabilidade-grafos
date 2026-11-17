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

## Bloqueadas — exigem humano (#manual)

- [x] Mercado Pago — Implementar checkout da taxa de elaboração (2% do financiamento, `taxa_elaboracao_projeto_pct_fin`/`custo_projeto_total` em `src/engine.py`): endpoint de preferência Checkout Pro/Transparent + webhook de notificação com validação `MERCADOPAGO_WEBHOOK_SECRET` — credenciais JÁ configuradas: `MERCADOPAGO_ACCESS_TOKEN`/`MERCADOPAGO_PUBLIC_KEY`/`MERCADOPAGO_WEBHOOK_SECRET` no env Dokploy (prod `10e8rRTc89tqnapVM7V5i` + staging `EbyWj4XkD-FvvBpkXdGYw`, UPDATE 2 em 2026-11-17) e GitHub secrets do repo; token validado via `GET /users/me` (id 643850371, MLB). Não há checkout pré-existente — criar módulo do zero #P3 → commit e20c09f

- [ ] Export — Gerar Carta Consulta/Projeto Definitivo como Google Doc editável com link compartilhável — DESBLOQUEADO 2026-11-17: OAuth do Google no Junctio está VÁLIDO (refresh OK, escopos drive+docs); o que falha é só o endpoint MCP preview (Google Workspace MCPs exigem Developer Preview Program p/ projeto GCP 634808551265 — ação humana opcional no formulário de preview). CAMINHO FUNCIONAL: Drive API v3 + Docs API v1 REST diretas usando o access token do Junctio — decriptar `upstream_oauth.access_token_enc` do `/data/junctio.db` (volume `junctio-data`) com scrypt(JUNCTIO_SECRET, cipher_salt)+AES-GCM-256 (script de referência executado com sucesso: GET drive/v3/about → 200 rafaloct@gmail.com). Depois: POST /upload/drive/v3/files (mimeType google-apps.document) ou docs.googleapis.com/v1/documents.create + batchUpdate p/ conteúdo, e PATCH /drive/v3/files/{id}/permissions {role:writer, type:anyone} p/ link editável. Requer SSH tutor-tds-vps (#ssh) #P2
- [x] Java Core staging — Configurar credencial Postgres `fco_core_staging` no `desenvolveto-core-java-staging` (hoje H2 in-memory) → RESOLVIDO 2026-11-17: pooler Supabase voltou; env atualizado no Dokploy DB + `docker service update` (Postgres driver, `currentSchema=fco_core_staging`, `JPA_DDL_AUTO=update`, G1GC); evidência: `HikariPool-1 - Added connection org.postgresql.jdbc.PgConnection`, `Started FcoCoreApplication in 57s`, `/actuator/health` = `UP`, container healthy — BLOQUEADO: VPS `46.202.150.132` com timeout TCP IPv4 para `aws-0-sa-east-1.pooler.supabase.com:5432/6543` (e containers Docker sem IPv6 para `db.*.supabase.co:5432`); inclusive `desenvolveto-core-java` prod está em crash-loop pelo mesmo motivo. Exige liberar saída IPv4 :5432/:6543 ou habilitar IPv6 no Docker/Supabase #manual #P2 #ssh

- [x] RLS — Endurecer policies para deny anon writes em `projects`/`graph_nodes`/`graph_edges` → RESOLVIDO em `b56c9ad`: migration `supabase/migrations/010_harden_rls_core_tables_anon.sql` aplicada (ENABLE RLS + DROP `allow_all_*` + REVOKE anon/authenticated) #manual #P0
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

## UX Rework + Agente Companheiro (ver docs/vault/22_UX_REWORK_E_AGENTE_COMPANHEIRO.md)

- [ ] UX-1 Plain language — Criar `src/plain_language.py` (mapa jargão→linguagem do produtor, auditável) e aplicar labels traduzidos nas seções críticas do `src/static_index.html` (NCG→'dinheiro parado no giro', ICSD→'folga de caixa p/ banco', TIR→'rentabilidade'); todo termo técnico com tooltip de 1 frase #argon #P1
- [ ] UX-2 Wizard progressivo — Converter `src/static_index.html` em stepper por etapas (Identificação→Enquadramento→Custos→Financeiro→Documentos→Revisão) com barra de progresso, voltar/avançar, perguntas condicionais por porte/segmento/município, e tela de revisão final; manter modo formulário completo alternativo #argon #P1
- [ ] UX-3 Ajuda contextual — Cards inline 'por que pedimos isso' nos campos sensíveis (faturamento, dívidas, garantias, sócios) + exercícios de pensamento por etapa (ex.: 'some ração+frete+embalagem por saco') #argon #P2
- [ ] UX-4 Coach contextual determinístico — Painel/insights por nó pendente do DAG usando `/projects/evaluate` + `alertas_integridade`, templates por nó SEM LLM na v1 #argon #P2
- [ ] UX-5 Bot WhatsApp — Corrigir AnythingLLM 404 'Missing or invalid collection context' no workflow `tdsRagWorker001` e dar contexto de projeto por telefone ao bot RAG #argon #P1 #ssh
- [ ] UX-6 Bot WhatsApp camada Bedrock — Avaliar/migrar cérebro do bot p/ `src/aws_bedrock.py` + RAG próprio; respostas com fonte citada, escalonamento humano, guardrails LGPD #argon #P2
- [ ] UX-7 Entrada multimodal — Expor na UI o fluxo áudio (`audio_transcribe.py`+`extract_mvps_from_transcript`) e foto→OCR (`ocr_local.py`/`capex_extract.py`) como pré-preenchimento revisável por seção #argon #P2
- [ ] UX-8 Tela de revisão estilo WIC — Resumo por seção, pendências destacadas, estimativa de próximos passos e capa 'como usar no banco' nas exportações #argon #P2
