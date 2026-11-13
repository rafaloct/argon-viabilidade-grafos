# M96 — Consolidação: varredura dos parked follow-ups (M91–M95)

Fila de features fechada; consolida antes de abrir nova frente. Subconjunto
de maior risco dos itens revisados e parkados — todos foram achados reais de
review, não especulativos.

## Backend

1. `formato` → `Literal["json","md"]` nos 4 endpoints (credit-review POST/GET,
   socioambiental-pre-check POST/GET) — valor livre hoje cai silenciosamente
   no JSON.
2. `_execucao_cache` com cap LRU (512) — hoje cresce sem bound.
3. Leitura bounded nos 2 endpoints de upload: multipart `upload.read(max+1)`
   e envelope JSON via stream capado (Content-Length ausente/desonesto).
4. Whitelist MIME em `/ai/capex-extract` (`image/*`, `application/pdf`,
   `text/plain`, `application/octet-stream`, vazio) — senão 422.
5. `llm_json` não-dict em `capex_extract` → ramo honesto `disponivel:false`
   (hoje `llm_json.get` quebraria com lista/str).

## UI (`static_index.html`)

6. XSS: `escHTML` em `_oppCardHTML`, `_fmtDetValor` (default) e
   `openMunicipalityOpportunities`; `link_oficial` via `_oppHref`
   (allowlist http/https → `#` caso contrário — vetor `javascript:`).
7. Retry: `_carregarExecucao` falha → botão "tentar novamente" (pid em escopo).
8. CAPEX: dedup de avisos acumulados + aviso "itens detalhados substituem o
   valor agregado já informado" quando a categoria tem campo total preenchido
   (semântica M30 `_resolve_itemized_inputs` — hoje troca silenciosa).
9. CAPEX retry: `_capexLastFile` + botão "tentar novamente" no erro.

## Fora de escopo (permanecem parked)

LGPD service_role (credencial humana), PNDR dos ~20 municípios (fonte
verificada), envs Dokploy Transparência/DOE-TO, n8n FK fix, OCR local,
US number format, threadpool LLM, socioambiental dedup docs.

## Testes — `tests/test_m96_consolidacao.py`

formato inválido → 422; cache cap evicta mais antigo; MIME rejeitado → 422;
llm_json lista → disponivel:false sem crash; asserções de copy/HTML
(escHTML nos cards, _oppHref, retry, aviso agregado).
