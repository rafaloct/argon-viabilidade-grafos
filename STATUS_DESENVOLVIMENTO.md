# STATUS DE DESENVOLVIMENTO — Plataforma Desenvolve TO

> Registro contínuo por ciclo (o que foi feito / como foi testado / resultado / próximos passos).
> Fonte de verdade complementar: `CONTEXT_STATE.json` + `docs/vault/`.

## Estado atual (2026-11-14)

- **Produção**: `https://desenvolveto.ipexdesenvolvimento.cloud` — `main`, health ok, v1.29.0
- **Staging**: `https://staging-dto.ipexdesenvolvimento.cloud` — `develop`
- **Suíte**: 658 pytest verdes · Golden Master intacto (VPL 417.339,34 / TIR 42,42%)
- **Radar territorial**: 3 fontes live operacionais — Transferegov (1959), Emendas CGU (2198 varridos), DOE-TO (11 edições)

## Ciclos recentes

| Ciclo | Entrega | Teste | Resultado |
|---|---|---|---|
| M97 | Reconciliação territorial: PNDR III oficial + 8 regiões SEPLAN Port. 91/2024 (139 municípios) | pytest + prod Goiatins/Gurupi | ✅ PR #15 `0fa3207` |
| M98 | Parser numérico BR/US no CAPEX + LLM em threadpool | pytest + CAPEX live | ✅ PR #16 `06116ba` |
| M99 | Emendas CGU Portal da Transparência — recorte TO client-side, BR money, IDs únicos | pytest + prod Gurupi (2 emendas reais) | ✅ PR #17 `c323ecc` |
| M100 | OCR local tesseract (sessão paralela, direto no main) | test_ocr_local.py | ✅ `513f860` (merge trazido p/ develop) |
| M101 | Feed DOE-TO `api.json` — edições diárias normalizadas | pytest + staging/prod `doe_to=ok` 11 itens | ✅ PR #18 `79486a5` |
| M102 | Atos de fomento extraídos dos PDFs DOE (segmentação + filtro 2-tiers + exclusão intimações + dedup) | pytest + staging 66→41 atos de qualidade | ✅ PR #19 `6ed5908` |
| M102b | Atribuição municipal nos atos via citação canônica | staging Araguaína/Palmas verificado | ✅ PR #20 |
| M102c | `valor_global` extraído da ementa dos atos (BR money) + fix bloco inteiro | pytest; staging 20/41 atos com valor | ✅ PR #21 + #22 |
| OPS-1 | `JAVA_CORE_URL` prod apontava p/ app de staging → corrigido p/ `app-connect-auxiliary-matrix-95cpdv` | `/health/parity` `PASS` diff R$0,00 staging+prod | ✅ redeploy Dokploy |
| M103 | Deploy n8n: 3 workflows ativos (missing-inputs sync, whatsapp-inbound, opportunities-refresh 06:00) + fan-out Evolution + env `N8N_MISSING_INPUTS_WEBHOOK` | E2E live: `notified:true` stg+prod; inbound→Supabase→collect-response `atualizado:true`; exec n8n 6458 | ✅ PR #23 `b944f9f` |
| M104 | Header auth `X-DTO-Webhook-Auth` nos webhooks n8n (cred dedicada) + `N8N_WEBHOOK_AUTH_VALUE` na API | live: 403 sem header / 200 com header; `notified:true` staging c/ auth | ✅ PR #23 `b944f9f` |
| M105 | Warm-up do feed de oportunidades no startup (daemon thread) + `/status` honesto `inicializando` em cache frio | pytest 70 feed-verdes; antes `/status` timeout >60s pós-deploy | ✅ `40de771` (develop) |
| M106 | `POST /territorial/opportunities/refresh` com token `OPPS_REFRESH_TOKEN` (opt-in; 403 sem `X-Refresh-Token`) | pytest: sem-header/errado→403, correto→200 | ✅ `bc49416` (develop) — **ops parked:** header no workflow n8n + env Dokploy aguardam gateway MCP |
| M107 | Rate limit anti-spam no WhatsApp de `missing-inputs` (3/telefone/24h + 30/IP/h, sliding window em memória) | pytest 667 verdes; 3 testes novos | ✅ `d3e7c70` (develop) |
| M108 | Rate limit 20 req/IP/hora nos `POST /ai/*` (middleware) — fecha drenagem de créditos OpenRouter | pytest: 21ª req → 429, outras rotas livres | ✅ PR #24 `c344636` |
| M109 | Token opt-in `X-Collect-Token` em `/projects/collect-response` (`COLLECT_RESPONSE_TOKEN`) | pytest: 403 sem/errado, 200 correto | ✅ PR #24 `c344636` — wiring n8n parked c/ M106 |
| M110 | Logging `desenvolveto` (warm-up, rate-limit trips, 403s, notify — telefone mascarado) | suite limpa | ✅ PR #25 `824e7b3` |
| M111 | `/health` enriquecido (feed + uptime) + `on_event`→lifespan + `/config/public` não expõe chave não-anon (guarda role no JWT) | pytest 673: anon servida, service_role barrada; 1 warning só (httpx/testclient 3rd-party) | ✅ PR #26 `1355644` |
| M112–M115 | Agent Toolkit for AWS (`sa-east-1`, `634781127625`) + Stack CFN `desenvolveto-governance-sa-east-1` (Bucket S3 Vault + Guardrail `leizat77ge1c` + Budget US$ 200) + Roteador Frontier (`mistral-large-3-675b` 219ms, `deepseek.v3.2` 236ms, `qwen3-vl-235b` 331ms, `claude-sonnet-4-6`) + Revisão Trabalhista/Simulador CLT + 4 Despachos por Entidade (incl. Termo Tripartite TO-2045) + Orquestrador E2E Paralelo (`POST /projects/run-e2e-cycle` em 1,72s) + Auto-Ancoragem Proporcional em `PRESETS_TO` | pytest 679 verdes + E2E live S3/Bedrock | ✅ PR #27 `b8b99e4` |
| M116 | Análise documental paralela em lote (`POST /processos/{id}/analisar-lote` + botão UI) + Folga de Caixa Tolerável de Bodmer (`folga_caixa_toleravel_bodmer_pct` — Vault Doc 15 §5) em `credit_review` e `despacho_agencia` | pytest 680 verdes | ✅ PR #28 `2a7db84` |
| M117 | Guarda preventiva de janela de validade de certidões para contratação ($\le 15$ dias: `dias_ate_vencimento` + `avisos_renovacao` não-bloqueante em `anexo_analise` e `despacho_agencia`) | pytest 681 verdes | ✅ PR #29 `9fd1eed` |
| M118 | Resumo Mobile-Ready / WhatsApp do Roteiro do Portador (`render_resumo_whatsapp_portador` + `formato=whatsapp` nas rotas de despacho + botão `📲 Copiar Roteiro p/ WhatsApp` na UI) | pytest 682 verdes | ✅ PR #30 `282498d` |
| M119 | Simulador de Sensibilidade de Solvência sob Estresse (`simular_sensibilidade_solvencia_estresse`: `DSCR-CFADS` e Folga de Bodmer sob `-10%` receita e `+10%` matéria-prima) integrado à Revisão Preventiva do Plano | pytest 683 verdes | ✅ PR #31 `b26b98c` |
| M120 | Score de Prontidão para Protocolo Bancário (`calcular_score_prontidao_protocolo`: 0–100 nos 4 pilares contábil, solvência, trabalhista e cofre documental) | pytest 683 verdes | ✅ PR #32 `9adea87` |
| M121+M123 | Orquestração paralela: Cobertura de Garantias Reais (`130%` FNO/BASA + `FGO`/`FGI`/`FAMPE`) e Enquadramento Fiscal Estadual TO (`PROINDÚSTRIA`/`PROSPERAR`/`TARE-TO` em `DESPACHO_01`) | pytest 685 verdes | ✅ PR #33 `3d8b66a` |
| M122 | Memória Analítica de Capital de Giro e Ciclo Financeiro Fleuriet (`avaliar_ciclo_financeiro_capital_giro`: NCG Ano 1→Maturidade, dias cobertos, giro associado FNO) | pytest 686 verdes | ✅ PR #34 `d13db9e` |
| M124+M125 | Orquestração paralela: Auditoria de Carência vs. Ramp-Up 70% e Payback Descontado FNO (`auditar_prazos_carencia_e_payback`) + aba `Despacho Agencias` do XLSX enriquecida | pytest 688 verdes | ✅ PR #35 |

## Integrações operacionais (verificadas live)

- Supabase (anon + service_role server-side, M99)
- Transferegov API (planos de ação lazy por município)
- DOE-TO atos: PDFs das 3 edições recentes → 41 atos filtrados (convênios, chamadas, regimes SEFAZ) com atribuição municipal + valor
- Java Core shadow parity: **PASS** em prod (antes JAVA_UNREACHABLE — URL apontava p/ staging)
- DOE-TO atos: PDFs das 3 edições recentes → 41 atos filtrados com atribuição municipal + valor
- Portal da Transparência CGU `/emendas` (`chave-api-dados`, recorte client-side honesto)
- DOE-TO `api.json` (`DOE_TO_FEED_URL`, edições diárias)
- OpenRouter (IA: extração CAPEX, anexos, STT, classificação, fallback OCR local)
- Dokploy autodeploy (develop→staging, main→prod)
- n8n workflows Desenvolve TO: missing-inputs `NZragGltaoFmDNfH`, inbound `5c5n3A96xynoSidQ`, refresh `N0Ff3owUE4K3eQr3` — todos ATIVOS, webhooks com headerAuth (cred `TQFmVdo8Sakn4JUk`)
- Evolution API (`tds_suporte_audiovisual`): sendText verificado (cred `tdsEvoCred001x`); inbound recebe via fan-out do workflow `tds-evo-wa`

## Parked / bloqueados

| Item | Bloqueio |
|---|---|
| RLS hardening (deny anon writes) | SQL dashboard Supabase ou Management PAT |
| Evolution→n8n em número real | fan-out configurado; validar com mensagem WhatsApp real |
| n8n Public API create quebrado (FK versionId→workflow_history) | workaround: update_full_workflow em registros inativos |
| Vocações refinadas dos 20 municípios | Perfil SEPLAN-TO inacessível do Codespace |
| Emendas individuais TO | cobertura limitada ao cap de páginas/ano (honesto) |
| Paginação física idêntica ao PDF legado | baixo valor marginal |

## Segurança

- Segredos colados no chat devem ser rotacionados (service_role, OpenRouter, chave-api-dados).
