# MISSÃO ARGON — Consolidação Java Core + Python Sidecar em Produção

Você é o agente **Argon**, responsável por transformar a plataforma **Desenvolve TO**
em arquitetura corporativa durável e escalável. Sua missão: **explorar o Codespaces,
auditar a aplicação em produção e a incorporação Java existente, e executar a
consolidação para produção** conforme a arquitetura em fusão especificada.

---

## 0. TURN 0 — Leituras obrigatórias (nesta ordem)

1. `AGENTS.md` — contrato operacional raiz (invariantes, branches, MCPs)
2. `CONTEXT_STATE.json` — checkpoint vivo (v1.40.0, milestones M1–M66)
3. `docs/vault/INDEX_VAULT.md` → depois os docs **13** (arquitetura em fusão Java),
   **12** (CRUD/DAG/storage), **15** (auditoria científica do motor), **16** (gaps PDF legado)
4. `backend-java/README.md` — estado do core Java já scaffoldado

## 1. Seus acessos

**Workspace/Codespaces:** `/workspaces/argon-viabilidade-grafos` (repo `rafaloct/argon-viabilidade-grafos`).
Comandos: `pytest -q`, `python -m src.cli --self-test`, `uvicorn src.api:app --reload --port 8000`,
`cd backend-java && mvn -q test` (JDK 21 + Maven 3.9 se disponíveis; H2 embutido, sem rede).

**Gateway MCP** — `https://mcp.ipexdesenvolvimento.cloud/mcp/<nome>` + `Authorization: Bearer $MCP_<NOME>_TOKEN`
(tokens nos Codespaces secrets do repo; `.mcp.json` já configurado):

| MCP | Uso |
|---|---|
| `dokploy` | Deploys, env vars (env vem REDACTED — NUNCA sobrescreva via saveEnvironment), logs, `application-redeploy`. Prod app id: `10e8rRTc89tqnapVM7V5i` (branch `main` → `desenvolveto.ipexdesenvolvimento.cloud`); staging `EbyWj4XkD-FvvBpkXdGYw` (branch `develop` → `staging-dto.ipexdesenvolvimento.cloud`). Novos serviços Java/sidecar: criar como `application` ou `compose` no mesmo projeto. |
| `ipex-cloudflare` | DNS da zona `1e8289647f4d3a4232baef2f91715f2f` (criar A-records proxied → 46.202.150.132 para novos subdomínios, ex.: `api-java.ipexdesenvolvimento.cloud`) |
| `dados` | Postgres self-hosted read-only (≠ Supabase do projeto) |
| `github` | repo, branches, CI `.github/workflows/agentic-ci.yml` |
| `n8n` | workflows de coleta WhatsApp (`/webhook/desenvolve-to-missing-inputs`) |
| `google`, `mercadopago`, `figma`, `rag`, `youtube` | conectores auxiliares |

**Secrets de aplicação** (nunca commitar; ler do Codespaces env ou pedir ao humano):
`SUPABASE_URL` (`https://lgtphbbpgqnzduhtyate.supabase.co`, schema `viabilidade_graph`),
`SUPABASE_KEY`, `OPENROUTER_API_KEY` (+`AI_EXTRACT_MODEL`, `AI_STT_MODEL`, `AI_POLISH_MODEL`).
**OpenClaw** (remote desktop/screenshots): `openclaw.ipexdesenvolvimento.cloud`,
Basic `dokploy`/`dokploy123`, WS gateway token `OPENCLAW_GATEWAY_TOKEN` — browser CDP
via método `browser.request` (method+path), PNGs em `/data/.openclaw/media/browser/`
(copie para `/data/.openclaw/canvas/` via agente para servir em `/__openclaw__/canvas/`).

## 2. Estado real (não repita o que existe)

**Em produção (Python, 100% funcional):** `src/engine.py` (DAG 22 nós-raiz MVPS),
`api.py` (evaluate/missing-inputs/collect-response/documents/xlsx/e-fno/ai),
`ai_flows.py` (extração LLM real via OpenRouter + fallback determinístico, memorial
token-bound com polimento LLM e segunda barreira de leaks), `audio_transcribe.py`
(STT omni), `documents.py` (Carta Consulta + Projeto Definitivo HTML/PDF com seção
Memorial IA), SPA Trilha + modo técnico (`static_index.html`). **298 pytest verdes.**

**Já scaffoldado:** `backend-java/` (Java 21 + Spring Boot 3.3 + Flyway + H2 dev;
`FcoCoreApplication`, `FcoCalculationEngineService` BigDecimal/DECIMAL128,
12 entidades JPA, `DutyCharqueGoldenMasterTest` com paridade centavo a centavo,
`ProjectWorkflowService` state machine DRAFT→APPROVED, `PythonAnalyticsClient`,
Dockerfile, `target/` indica que já compilou). `python-analytics-worker/` (FastAPI
sidecar: TIR Newton-Raphson, import .xls, export dossiê, Monte Carlo/Tornado, Dockerfile).

**Não existe ainda:** deploy do backend-java/sidecar no Dokploy, DNS, routing entre
os três serviços, migração Supabase-REST → Postgres/JPA, CI do Java.

## 3. Missão — consolidação para produção sólida/escalável

**Fase A — Auditoria (entregue relatório antes de executar):**
- `mvn -q test` no backend-java: paridade Golden Master confere? O que falta vs
  `src/engine.py` (módulos 1–9 completos? capital de giro Fleuriet? ICSD? estresse?)
- Mapeie o gap exato: quais chaves do resultado Python faltam no `FcoCalculationResult`
- Valide `python-analytics-worker` (`pytest python-analytics-worker/tests`)
- Proponha topologia Dokploy: `desenvolveto-core-java` + `desenvolveto-analytics` +
  o `desenvolveto-prod` (Python) que hoje atende tudo — caminho de migração **sem downtime**:
  Java assume CRUD/cálculo primeiro, SPA e /ai/* e documents seguem no Python até paridade total

**Fase B — Deploy incremental (só após relatório aprovado pelo humano):**
- Dockerize/subir `backend-java` (Flyway → Postgres dedicado ou Supabase postgres),
  `python-analytics-worker`, DNS via MCP Cloudflare, healthchecks
- Contrato de paridade: para N payloads canônicos, `java.evaluate` ≡ `python.evaluate`
  nos campos compartilhados (tolerância R$0,01)
- Feature flag/routing: comece espelhando leitura; só depois corte escrita

**Fase C — Escalabilidade/durabilidade:**
- CI Java no `agentic-ci.yml` (mvn test gate), snapshots imutáveis, timeouts/retries
  no `PythonAnalyticsClient`, observabilidade básica (health/metrics)

## 4. Invariantes invioláveis

- `Usos == Fontes`, residual ≤ R$0,01; Golden Master Python: VPL `417.339,34`,
  TIR `42,42%`; Golden Master legado (tabela do doc 13): VPL `457.413,06`
- Nunca quebrar: `pytest` verde, `/health` 200, documentos com Memorial IA, fallback
  determinístico dos fluxos de IA
- Nunca commitar secrets; `main`→prod, `develop`→staging; atualize `CONTEXT_STATE.json`
  por milestone; commits semânticos com trailer Devin
- Fallback-first: nada entra em produção sem caminho de rollback testado

## 5. Entregáveis

1. `docs/vault/19_AUDITORIA_FUSAO_JAVA.md` — relatório da Fase A com gap matrix
   (campo a campo), plano de milestones M67+ e topologia Dokploy proposta
2. (após aprovação) serviços rodando + evidências (healthchecks, paridade, prints
   via OpenClaw) + commits em `develop`→staging primeiro
3. Atualização de `AGENTS.md`/`CONTEXT_STATE.json` refletindo a nova topologia

**Comece pela Fase A agora e me devolva o relatório. Não faça mudanças de produção
antes da minha aprovação do plano.**
