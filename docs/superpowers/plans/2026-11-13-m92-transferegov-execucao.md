# M92 — Execução Financeira Transferegov (lazy por plano de ação) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Enrich Transferegov opportunity cards with real execution data (empenhos + plano de trabalho) fetched lazily per plan — zero extra calls until the user expands a card.

**Architecture:** `opportunities_feed.py` gains `get_execucao_plano_acao(id_plano_acao)` which fans out 2 parallel calls (`empenhos-especiais?id_plano_acao=X`, `planos-trabalho-especiais?id_plano_acao=X`), aggregates into a normalized execução dict, and caches 24h keyed by plan id inside the existing feed cache. API exposes `GET /territorial/planos-acao/{id_plano_acao}/execucao`. UI adds a lazy "Execução" button inside the Transferegov details `<details>` block.

**Tech Stack:** Python 3.12, FastAPI, pytest + httpx mocks, vanilla JS.

**Spec:** verified live API contracts (below) + repo's honest-degradation invariant (feed failure → honest message, never fabricated numbers).

## Global Constraints

- `pytest` green; Golden Master intact (`python -m src.cli --self-test`).
- **Honest by construction:** API failures/empty responses → explicit "execução não disponível" states; never infer execution from plan values.
- No bulk fetching: the only valid server-side filter is `id_plano_acao` (verified: `id_beneficiario` on empenhos is ignored — returns all 61,485; page size caps at 50). Per-plan lookups ONLY, triggered lazily.
- Reuse existing conventions: `requests` session + timeout + `OPPS_*_URL` env override pattern from `opportunities_feed.py`; `detalhes` card block pattern; `insertAdjacentHTML`-era batch rendering untouched.
- Cache via the existing `_cache` mechanism in `opportunities_feed.py` (24h TTL), separate namespace `execucao:<id>` so `POST /territorial/opportunities/refresh` does NOT clear execução entries (check how cache invalidation works — if refresh wipes the whole dict, key execução entries in a sub-dict exempt from the wipe, OR accept the wipe if the cache is per-key with TTL only; implementer reads the code and rules).
- pt-BR labels; BRL formatting (`R$ 1.234,56`); dates dd/mm/aaaa.

## Verified API contracts (live-probed 2026-11-13)

- `GET {base}/empenhos-especiais?id_plano_acao={id}&pagina=1&tamanhoPagina=50` → `{"data":[...], "total_items": n, "total_pages": p}` — fields per item: `valor_empenho`, `data_emissao_empenho`, `descricao_situacao_empenho`, `descricao_tipo_documento_empenho`, `numero_empenho`, `id_minuta_empenho`, `fonte_recurso_empenho`, `situacao_empenho`, `status_processamento_empenho`.
- `GET {base}/planos-trabalho-especiais?id_plano_acao={id}` → `{"data":[...]}` — fields: `situacao_plano_trabalho`, `data_inicio_execucao_plano_trabalho`, `data_fim_execucao_plano_trabalho`, `prazo_execucao_meses_plano_trabalho`, `dt_hora_pt_aprovado`, `classificacao_orcamentaria_pt`.
- Base: `https://api-publica.transferegov.gestao.gov.br/especiais` (same as existing `OPPS_TRANSFEREGOV_URL` family).
- Opportunity normalization: `_normalizar_transferegov` records carry `id_plano_acao` (int) inside `detalhes`? — verify; if absent, add `detalhes["id_plano_acao"]` (it IS present in the API record — 33 fields, confirmed). The card needs it to call the endpoint.

## Interfaces

- Consumes: `opportunities_feed._get_json`/`_fetch`-style HTTP helper (read the module first and reuse its session/timeout/retry pattern), feed cache, `api.py` territorial router pattern, `static_index.html` `_oppDetalhesHTML`/`_OPP_DET_LABELS`.
- Produces:
  - `opportunities_feed.get_execucao_plano_acao(id_plano_acao: int) -> dict` → `{disponivel: bool, empenhos: {total_empenhado_rs, quantidade, ultima_emissao, situacoes: [str]}, plano_trabalho: {situacao, inicio_execucao, fim_execucao, prazo_meses}, fonte_url: str, erro: str|None}`
  - `GET /territorial/planos-acao/{id_plano_acao}/execucao` → that dict (404-safe: unknown/empty → `{disponivel: false, ...}` HTTP 200, not an error — empty data is honest "não disponível").
  - UI: `_carregarExecucao(idPlanoAcao, el)` + execução block inside the card's `<details>`.

## Review Focus

- Empenho pagination: a plan can exceed 50 empenhos — must paginate until `total_pages` (or break when data empty); cap at a sane max (e.g., 10 pages = 500 empenhos) and note truncation honestly.
- `valor_empenho` may be null/string — coerce defensively; sum only numerics.
- Non-numeric `id_plano_acao` in path → 404-style honest response, no crash.
- Feed HTTP failure (timeout/5xx) → `{disponivel: false, erro: "..."}` 200, no exception to the caller.
- Endpoint must not hammer upstream: same `id_plano_acao` twice → served from cache (assert via mock call count in tests).

---

### Task 1: `get_execucao_plano_acao` no feed + testes

**Files:**
- Modify: `src/opportunities_feed.py`
- Test: `tests/test_opportunities_feed.py` (extend — match existing httpx-mock style; read the file's mock helpers first)

**Interfaces:**
- Consumes: module's HTTP + cache patterns.
- Produces: `get_execucao_plano_acao(id_plano_acao)` dict shape above; `TRANSFEREGOV_EXECUCAO_TTL` constant if the cache needs one.

- [ ] **Step 1: failing tests** — (a) empenhos paginated across 2 pages sum correctly + ultima_emissao = latest `data_emissao_empenho`; (b) empty data → `disponivel: false`; (c) HTTP error → `disponivel:false` + `erro` set, no raise; (d) second call same id → 1 upstream hit (cache); (e) plano_trabalho fields mapped (situacao, datas, prazo). Mock `httpx`/`requests` exactly as existing tests do.
- [ ] **Step 2: RED.**
- [ ] **Step 3: implement** — parallel fetch (ThreadPoolExecutor like the planos fetcher, or sequential — 2 calls, keep it simple), aggregate, cache.
- [ ] **Step 4: GREEN + full suite.**
- [ ] **Step 5: Commit** `feat(feed): execução financeira lazy por plano de ação (empenhos + plano trabalho)`

### Task 2: Endpoint `GET /territorial/planos-acao/{id}/execucao`

**Files:**
- Modify: `src/api.py` (near the territorial endpoints ~line 1884)
- Test: `tests/test_opportunities_feed.py` or new `tests/test_execucao_api.py` — TestClient, mock `opportunities_feed.get_execucao_plano_acao` via monkeypatch (pattern from test_credit_review_api.py).

**Interfaces:** path param `id_plano_acao: int`; returns the dict; non-integer path → FastAPI 422 automatically; feed exceptions must not propagate (function already never-raises, but keep a try/except → `{disponivel:false}`).

- [ ] **Step 1: failing test** — monkeypatched feed returns fixture dict → 200 + shape; feed raising → 200 `{disponivel:false}`.
- [ ] **Step 2-5:** RED → implement → GREEN+suíte → commit `feat(api): GET /territorial/planos-acao/{id}/execucao`

### Task 3: Card lazy "Execução" no Observatório

**Files:**
- Modify: `src/static_index.html`
- Test: none automated — delimiter/syntax verification.

**Interfaces:**
- Consumes: `GET /territorial/planos-acao/{id}/execucao`; `detalhes.id_plano_acao` on each opportunity (verify present — if the feed drops it, Task 1 must add `detalhes["id_plano_acao"]` during normalization: implementer checks `_detalhes_transferegov` and adds the field + a test).
- Produces: inside `_oppDetalhesHTML` block — a button/link "▸ Execução financeira" that calls `_carregarExecucao(id, container)`, replaces itself with a spinner, then renders: total empenhado (BRL), quantidade, última emissão, situações (deduped), período de execução do PT (início–fim, prazo em meses), situação PT; on `disponivel:false` → muted "Execução ainda não disponível para este plano" + erro if present. Reuse `_fmtDetValor`/BRL/date formatters where possible. Escape strings (use existing escHTML or textContent). Fire lazily — no fetch at render time.

- [ ] **Step 1: verify `detalhes.id_plano_acao` presence** (read `_detalhes_transferegov`); if missing, add to Task-1-side normalization + test.
- [ ] **Step 2: implement** button + `_carregarExecucao` + render.
- [ ] **Step 3: verify** — delimiter balance on script blocks; grep markers.
- [ ] **Step 4: Commit** `feat(ui): execução financeira lazy nos cards Transferegov`

---

## Finishing (controller)

Whole-branch review → `pytest -q` → `--self-test` → CONTEXT_STATE (M92 + prod evidence) → push develop → PR → merge → prod verify.
