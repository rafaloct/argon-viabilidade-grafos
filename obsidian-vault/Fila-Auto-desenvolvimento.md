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

- [ ] Mercado Pago — Fluxo de cobrança da taxa de elaboração (2% do financiamento) integrado ao checkout existente — BLOQUEADO: credenciais `MERCADOPAGO_ACCESS_TOKEN`/`MERCADOPAGO_PUBLIC_KEY` ausentes no ambiente/Dokploy/Segredos; `mercadopago__get_credentials` para `AppID 7302012936068082` (`App-Checkout-Transparente-20261107-c63786dc72`) retorna `OAuth ownership validation failed` ("The access token does not belong to an OAuth application"); e não há checkout pré-existente neste repositório. Requer credenciais via painel Mercado Pago Developers ou reautenticação OAuth do MCP e definição do checkout alvo #manual #P3

- [ ] Export — Gerar Carta Consulta/Projeto Definitivo como Google Doc editável via conector `google` MCP (link compartilhável) — BLOQUEADO: conector `google` MCP retorna `The caller does not have permission` (ex. `google-drive__list_recent_files`, `google-drive__search_files`), `MCP_GOOGLE_TOKEN` está ausente no ambiente e o MCP `google` não expõe tool para alterar permissões/compartilhamento público (`link compartilhável`). Requer autorização OAuth/escopos no gateway `mcp.ipexdesenvolvimento.cloud/mcp/google` e injeção de `MCP_GOOGLE_TOKEN` no Codespace/Dokploy #manual #P2
- [ ] Java Core staging — Configurar credencial Postgres `fco_core_staging` no `desenvolveto-core-java-staging` (hoje H2 in-memory) — BLOQUEADO: VPS `46.202.150.132` com timeout TCP IPv4 para `aws-0-sa-east-1.pooler.supabase.com:5432/6543` (e containers Docker sem IPv6 para `db.*.supabase.co:5432`); inclusive `desenvolveto-core-java` prod está em crash-loop pelo mesmo motivo. Exige liberar saída IPv4 :5432/:6543 ou habilitar IPv6 no Docker/Supabase #manual #P2 #ssh

- [ ] RLS — Endurecer policies para deny anon writes em `projects`/`graph_nodes`/`graph_edges` (dashboard Supabase ou Management PAT) #manual #P0
- [ ] Rotação de segredos — `SUPABASE_SERVICE_ROLE_KEY`, OpenRouter e `chave-api-dados` expostos em chat: gerar novos, atualizar env Dokploy (via §4.3) + Codespaces/GitHub secrets (fora do alcance do agente — `gh` ausente) #manual #P0
- [ ] n8n — `create_workflow` falha por FK `workflow_entity.versionId → workflow_history.versionId`; importar JSONs pela UI ou atualizar a instância n8n #manual #P1
- [ ] Dokploy envs — Definir `N8N_MISSING_INPUTS_WEBHOOK` e `EVOLUTION_*` nos apps staging/prod (depende de §4.3/SSH ou painel) #manual #P1
- [ ] Evolution→n8n — Validar fluxo completo com mensagem real de WhatsApp (exige celular/conta real) #manual #P1
- [ ] Obsidian Livesync — Configurar plugin Self-hosted Livesync no vault apontando para `obsidian-livesync` do Dokploy (credenciais em `Segredos e acessos.md`) — sem isso o vault vive só neste codespace #manual #P0
- [x] SSH codespace — Instalar chave `tutor_tds_vps` em `~/.ssh/` do codespace para destravar as tarefas `#ssh` → feito: chave copiada, `~/.ssh/config` criado, `ssh tutor-tds-vps` testado OK (hostname srv1533541, containers desenvolveto visíveis) #manual #P0
