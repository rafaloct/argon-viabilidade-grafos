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
<<<<<<< HEAD
| M102c | `valor_global` extraído da ementa dos atos (BR money) | pytest 660 verdes | ✅ PR #21 |
| OPS-1 | `JAVA_CORE_URL` prod apontava p/ app de staging → corrigido p/ `app-connect-auxiliary-matrix-95cpdv` | `/health/parity` `PASS` diff R$0,00 | ✅ redeploy Dokploy |
=======
>>>>>>> origin/main

## Integrações operacionais (verificadas live)

- Supabase (anon + service_role server-side, M99)
- Transferegov API (planos de ação lazy por município)
<<<<<<< HEAD
- DOE-TO atos: PDFs das 3 edições recentes → 41 atos filtrados (convênios, chamadas, regimes SEFAZ) com atribuição municipal + valor
- Java Core shadow parity: **PASS** em prod (antes JAVA_UNREACHABLE — URL apontava p/ staging)
=======
- DOE-TO atos: PDFs das 3 edições recentes → 41 atos filtrados (convênios, chamadas, regimes SEFAZ) com atribuição municipal
>>>>>>> origin/main
- Portal da Transparência CGU `/emendas` (`chave-api-dados`, recorte client-side honesto)
- DOE-TO `api.json` (`DOE_TO_FEED_URL`, edições diárias)
- OpenRouter (IA: extração CAPEX, anexos, STT, classificação, fallback OCR local)
- Dokploy autodeploy (develop→staging, main→prod)

## Parked / bloqueados

| Item | Bloqueio |
|---|---|
| RLS hardening (deny anon writes) | SQL dashboard Supabase ou Management PAT |
| n8n workflow create (`whatsapp-inbound`) | MCP sem tool de create; exige UI/credencial |
| EVOLUTION_* + N8N_MISSING_INPUTS_WEBHOOK | confirmar se existiam antes do overwrite de env |
| Vocações refinadas dos 20 municípios | Perfil SEPLAN-TO inacessível do Codespace |
| Emendas individuais TO | cobertura limitada ao cap de páginas/ano (honesto) |
| Paginação física idêntica ao PDF legado | baixo valor marginal |

## Segurança

- Segredos colados no chat devem ser rotacionados (service_role, OpenRouter, chave-api-dados).
