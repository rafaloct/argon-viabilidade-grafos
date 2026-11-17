# ADR-006 — Cérebro do bot WhatsApp em Bedrock + RAG próprio no backend

- **Data**: 2026-11-17
- **Status**: Aceito (código + workflow versionado entregues no ciclo M143; reativação do bot segue `#manual` a pedido do usuário)

## Contexto

O bot WhatsApp (Camada B do Agente Companheiro — `docs/vault/22`) respondia via
AnythingLLM hospedado no mesmo VPS saturado (`kreativ-rag:3001`), falhando sob
carga (timeouts e o 404 de coleção corrigido no M142) e dependendo de um segundo
provedor de IA fora do padrão do projeto. A especificação UX-6 pedia a migração
do cérebro para `src/aws_bedrock.py` (TaskTier router já consolidado) com RAG
próprio, **fonte citada**, **escalonamento humano** e **guardrails LGPD**.

## Decisão

1. **RAG próprio no backend (`src/bot_brain.py`), sem vetor externo**: corpus
   auditável ~70 chunks — FAQ normativo curado com fontes reais de
   `src/legal.py` (Lei 7.827/1989, LC 123/2006, Res. CMN 4.889/2021, Lei
   13.999/2020, FINEP, e-FNO v2.0) + glossário `plain_language` + cards
   `contextual_help` + templates `coach`. Retrieval determinístico
   (lexical + idf + bônus de keywords), zero rede e zero custo por consulta.
2. **Geração ancorada no Bedrock**: `invoke_bedrock_messages` com
   `task_tier="reasoning"` (cadeia frontier já aferida em sa-east-1) e guardrail
   `leizat77ge1c` via `AWS_BEDROCK_GUARDRAIL_ID`. O prompt recebe SOMENTE os
   chunks recuperados + contexto de projeto livre de PII.
3. **Grounding numérico (`ground_reply`)**: Lei de Ferro aplicada ao chat —
   toda cifra na resposta precisa constar literalmente de um chunk recuperado
   (ou da allowlist normativa de `guardrails`); sentenças com número
   desancorado são removidas e, se a resposta perde substância, cai no
   fallback extrativo (`resposta_curta` do chunk + fonte).
4. **Escalonamento humano determinístico**: gatilhos `pedido_humano`,
   `tema_sensivel` (dívida/protesto/judicial), `dados_pessoais_lgpd`,
   `emergencia` e `baixa_confianca` retornam `escalate=true` + template de
   handoff — o worker n8n registra `outcome=handoff_*` na telemetria.
5. **LGPD em camadas**: `sanitize_pii` server-side (CPF/CNPJ/e-mail/fone)
   reaplicada mesmo quando o worker já sanitiza; contexto de projeto via
   `rag_context.build_project_context` (sem CNPJ/razão social/valores); logs
   sem conteúdo de mensagem; endpoint atrás de `X-Collect-Token`.
6. **Endpoint interno `POST /bot/reply`**: mesma credencial do
   collect-response; resolve contexto por telefone/`project_id` em best-effort
   (Supabase fora do ar não derruba a resposta).

## Motivos

- **Menos dependência do VPS**: o cérebro sai do container `kreativ-rag` para o
  servidor FastAPI + Bedrock serverless — alinha com a mitigação "Carga do VPS"
  da doc 22 e unifica o provedor de IA do ecossistema (ADR-004).
- **Auditabilidade**: corpus versionado em código-fonte com fonte declarada por
  chunk; qualquer resposta errada é rastreável ao trecho que a fundamentou.
- **Custo**: ~1 chamada Bedrock por mensagem (tier reasoning, ~2-4k tokens) ≈
  centésimos de centavo — compatível com o orçamento FinOps de US$ 200.
- **Degradação honesta**: sem Bedrock o bot responde extrativo com fonte; sem
  confiança de retrieval não chuta — sinaliza handoff à equipe.

## Alternativa rejeitada

- **pgvector/Supabase para embeddings semânticos** (sugerido na doc 22 como
  "médio prazo"): adicionaria extensão, migração e custo de embedding por chunk
  para um corpus de ~70 itens onde o score lexical já resolve; revisitar se o
  corpus crescer além de ~500 chunks ou se surgir ingestão de PDFs longos.

## Consequências

- `integrations/tds-rag-worker.n8n.json` passa a chamar `/bot/reply` (nó
  `Consultar Bot Brain`) — o AnythingLLM deixa de ser dependência do caminho
  quando o workflow for reimportado/reativado.
- `Escalate=true` hoje vira outcome `handoff_*` na telemetria PocketBase; um
  ramo de notificação ativa à equipe (sendText ao número interno) pode ser
  adicionado no n8n quando o bot for reativado — registrado como follow-up.
- Respostas do bot nunca carregam cifras fora das fontes — mudanças nas normas
  (ex.: nova Programação FNO) exigem atualizar os chunks curados, que são
  auditáveis em `src/bot_brain.py`.
