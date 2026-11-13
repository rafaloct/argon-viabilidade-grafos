# M84/M85 — Pending Nodes: 139-Municipality Coverage + Live Opportunities Feed

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Clear the two agent-implementable items in `CONTEXT_STATE.json → pending_human_inputs`: (M84) coverage of all 139 official TO municipality names even offline, via a verified names-only snapshot as a middle fallback layer; (M85) live ingestion of opportunities (Transferegov, Portal da Transparência emendas, DOE-TO feed) with 24h cache, graceful fallback to the static snapshot, a refresh endpoint, and a versioned n8n schedule workflow.

**Architecture:** Extend `territorial.py`'s existing connector chain to `live IBGE > names snapshot > embedded` (never fabricating PNDR/vocation fields). New `src/opportunities_feed.py` follows the established `fetch_municipios_ibge` pattern (httpx + timeout + retries + None-on-any-failure + TTL cache); `opportunities.py` switches its listing functions to the effective merged base with the static `OPPORTUNITIES_DATABASE` as guaranteed floor. `api.py` gains `GET /territorial/opportunities/status` and `POST /territorial/opportunities/refresh`. New n8n workflow `integrations/desenvolveto-opportunities-refresh.n8n.json` (Schedule Trigger → POST refresh) provides the periodic ingestion.

**Tech Stack:** Python 3.12, FastAPI, httpx, pytest (all HTTP mocked), n8n workflow JSON.

**Spec:** `CONTEXT_STATE.json` (`pending_human_inputs` nodes `MUNICIPALITIES_COVERAGE_119_OF_139` and `OPPORTUNITIES_LIVE_INGESTION`), `AGENTS.md` §4 rules, `docs/vault/14` §5 (coverage note).

## Global Constraints

- **Nunca inventar dados:** `tipologia_pndr`, `vocacao_principal`, `prioritario_fno`, `incentivos_estaduais` stay `None`/`"não mapeado"`/`[]` unless a verified source supplies them. Snapshot records carry `dados_parciais: true`.
- Connector invariant: `fetch_*` returns `None` on ANY failure (no net, timeout, non-2xx, bad payload); never raises; embedded base is the guaranteed floor.
- `MUNICIPALITIES_DATA` and `OPPORTUNITIES_DATABASE` must not be mutated by merge paths.
- Engine invariants untouched (no changes to `src/engine.py`); `python -m src.cli --self-test` stays green.
- Baseline: **344 pytest passed**; suite must remain green. Commit style: semantic pt-BR (`feat:`, `fix:`, `chore:`).
- `pending_human_inputs` in CONTEXT_STATE must be updated at checkpoint (municipality names now covered; PNDR/vocation enrichment for ~20 still needs a verified territorial source; feed ingestion delivered with Transferegov/PT/DOE connectors + n8n schedule).

## Review Focus

- Snapshot name that diverges from the official IBGE spelling (e.g. renamed "Tabocão"): snapshot is consulted ONLY when the live fetch fails, so a divergence never duplicates; records remain `dados_parciais` until live IBGE fills `codigo_ibge`.
- Live source returns an envelope (`{"dados": [...]}`/`{"conteudo": [...]}`) instead of a bare list — normalizer must extract the first list-of-dicts found, else treat as failure.
- Live item missing `municipios_elegiveis`: must NOT claim statewide eligibility — keep `[]` + `dados_parciais`, so per-municipality queries never over-promise.
- Duplicated live `id` across fetches or an id colliding with static `OPP-*` ids: dedup by `id` must prefer the richer/earlier record deterministically.
- Endpoint `/territorial/opportunities` must respond identically when every source is down (offline) — static floor only, no 5xx, `fontes` status reports `falha`/`sem_chave`/`nao_configurado`.

---

### Task 1: M84 — Snapshot IBGE offline dos 139 municípios

**Files:**
- Modify: `src/territorial.py` (connector section, ~lines 223-360)
- Test: `tests/test_municipalities_snapshot.py` (new)
- Modify: `tests/test_ibge_municipios.py` (fallback expectations now hit the snapshot layer)

**Interfaces:**
- Produces: `IBGE_COMPLEMENTO_SNAPSHOT: list[str]` — the 20 official TO municipality names absent from `MUNICIPALITIES_DATA` (names only; no invented fields).
- Produces: `_merge_municipios_ibge(items, origem: str = "ibge_apenas") -> list[dict]` — new param tags `cobertura` on merge-only records (`"ibge_apenas"` live, `"ibge_snapshot"` offline).
- Produces: `_municipalities_base()` fallback order: live IBGE → `fonte="ibge+base_enriquecida"`; else snapshot → `fonte="snapshot_ibge+base_enriquecida"`; else embedded → `fonte="base_embutida"`.

Snapshot list (verified vs official IBGE list, 139 total; the 20 not in the embedded 119):
Aliança do Tocantins, Aragominas, Araguacema, Araguaçu, Arapoema, Barra do Ouro, Campos Lindos, Dois Irmãos do Tocantins, Goiatins, Itapiratins, Lagoa da Confusão, Monte Santo do Tocantins, Muricilândia, Novo Jardim, Palmeirópolis, Pindorama do Tocantins, Rio dos Bois, Santa Fé do Araguaia, São Bento do Tocantins, Tabocão.

- [ ] **Step 1: Write the failing tests** in `tests/test_municipalities_snapshot.py`

```python
def test_snapshot_cobre_139_sem_rede(monkeypatch):
    monkeypatch.setattr(territorial, "fetch_municipios_ibge", lambda **k: None)
    base = territorial.get_municipalities()
    assert len(base) == territorial.TOTAL_MUNICIPIOS_TO  # 139
    cov = territorial.get_municipalities_coverage()
    assert cov["mapeados_ricos"] == len(territorial.MUNICIPALITIES_DATA)  # 119
    assert cov["total_base"] == 139
    assert cov["fonte"] == "snapshot_ibge+base_enriquecida"

def test_snapshot_registro_parcial_honesto(monkeypatch):
    monkeypatch.setattr(territorial, "fetch_municipios_ibge", lambda **k: None)
    g = territorial.get_municipality_profile("Goiatins")
    assert g["dados_parciais"] is True and g["cobertura"] == "ibge_snapshot"
    assert g["tipologia_pndr"] is None and g["vocacao_principal"] == "não mapeado"

def test_live_ibge_tem_precedencia_sobre_snapshot(monkeypatch):
    fake = [{"id": 1, "nome": "Palmas"}, {"id": 2, "nome": "Goiatins"}]
    monkeypatch.setattr(territorial, "fetch_municipios_ibge", lambda **k: fake)
    g = territorial.get_municipality_profile("Goiatins")
    assert g["cobertura"] == "ibge_apenas" and g["codigo_ibge"] == 2
    assert territorial.get_municipalities_coverage()["fonte"] == "ibge+base_enriquecida"

def test_snapshot_sem_duplicar_nomes(monkeypatch):
    monkeypatch.setattr(territorial, "fetch_municipios_ibge", lambda **k: None)
    keys = [territorial._chave_nome(m["nome"]) for m in territorial.get_municipalities()]
    assert len(keys) == len(set(keys)) == 139
```

- [ ] **Step 2: Update stale fallback expectations** in `tests/test_ibge_municipios.py`: `test_fallback_base_embutida_quando_fetch_falha` and `test_endpoint_municipalities_expoe_cobertura` now expect the snapshot layer (139 total, fonte `"snapshot_ibge+base_enriquecida"`, ricos=119).

- [ ] **Step 3: Run tests to verify they fail**

Run: `python3 -m pytest tests/test_municipalities_snapshot.py -x -q`
Expected: FAIL (`len(base) == 119`, fonte `base_embutida`).

- [ ] **Step 4: Implement** — in `src/territorial.py`: add `IBGE_COMPLEMENTO_SNAPSHOT` constant; add `origem` param to `_registro_ibge_apenas`/`_merge_municipios_ibge`; in `_municipalities_base`, on live failure build merged base from `[{"id": None, "nome": n} for n in IBGE_COMPLEMENTO_SNAPSHOT]` with `origem="ibge_snapshot"`; keep prior cache on transient failure (existing behavior).

- [ ] **Step 5: Run tests**

Run: `python3 -m pytest tests/test_municipalities_snapshot.py tests/test_ibge_municipios.py -x -q`
Expected: PASS all.

- [ ] **Step 6: Commit**

`git commit -m "feat(territorial): snapshot offline dos 139 municípios IBGE como fallback (M84)"`

### Task 2: M85 — `src/opportunities_feed.py` (fetchers + merge + cache)

**Files:**
- Create: `src/opportunities_feed.py`
- Test: `tests/test_opportunities_feed.py` (new)

**Interfaces:**
- Consumes: `opportunities.OPPORTUNITIES_DATABASE` passed in as static floor (no circular import — feed never imports `opportunities`).
- Produces:
  - `fetch_transferegov(timeout, retries) -> Optional[list[dict]]` — GET `{TRANSFEREGOV_URL}` (env `OPPS_TRANSFEREGOV_URL`, default `https://api.transferegov.gestao.gov.br/fundamentais/transferencias_especiais?unidade_federativa=TO`); extracts first list-of-dicts in payload (bare list or envelope).
  - `fetch_emendas_portal_transparencia(timeout, retries) -> Optional[list[dict]]` — GET `https://api.portaldatransparencia.gov.br/api-de-dados/emendas?uf=TO&pagina=1` with header `chave-api-dados: $PORTAL_TRANSPARENCIA_API_KEY`; returns `None` (status `sem_chave`) when key unset.
  - `fetch_doe_to(timeout, retries) -> Optional[list[dict]]` — GET env `DOE_TO_FEED_URL`; `None`/`nao_configurado` when unset; accepts JSON list-of-dicts.
  - `get_opportunities(static_base: list[dict]) -> list[dict]` — merged effective base (static floor + normalized live items, dedup by `id`), 24h TTL cache, `_oportunidades_cache` reset via `reset_oportunidades_cache()`.
  - `get_feed_status() -> dict` — `{"fontes": {transferegov|portal_transparencia|doe_to: {"status": ok|falha|sem_chave|nao_configurado, "itens": n}}, "live": m, "fonte": "live+snapshot"|"snapshot"}`, plus `atualizado_em` ISO timestamp per source.
- Normalization (`_normalizar_*`): keys picked defensively (`.get` chains); `id` = f"{prefixo}-{slug(titulo)[:40]}-{abs(hash)}" when absent; `municipios_elegiveis` only when the source supplies a municipality/localidade field — else `[]`; `dados_parciais: True` whenever any of `titulo`/`descricao`/`valor_global` is missing; `cobertura: "live"`.

- [ ] **Step 1: Write the failing tests** — cover: network failure → static floor identical; envelope-vs-list extraction; PT skip without key (`sem_chave`); DOE skip unconfigured; normalized live item gains `id`/`cobertura`/`dados_parciais`; dedup by `id`; `municipios_elegiveis` empty by default (no false statewide claim); cache TTL + `reset_oportunidades_cache`; status dict shape.

- [ ] **Step 2: Run tests** — Expected: FAIL (`ModuleNotFoundError: src.opportunities_feed`).

- [ ] **Step 3: Implement `src/opportunities_feed.py`** per interfaces (constants, `_request_json`, fetchers, `_normalizar`, merge, cache, status).

- [ ] **Step 4: Run tests** — Expected: PASS.

- [ ] **Step 5: Commit** — `git commit -m "feat(opportunities): conectores live Transferegov/PortalTransparencia/DOE-TO com cache e fallback (M85)"`

### Task 3: M85 — Wire endpoints + n8n refresh workflow

**Files:**
- Modify: `src/opportunities.py` (`list_opportunities`, `get_opportunities_for_municipality` read effective base via `opportunities_feed.get_opportunities(OPPORTUNITIES_DATABASE)`)
- Modify: `src/api.py` (`/territorial/opportunities` response gains `fontes`/`live`; new `GET /territorial/opportunities/status`, `POST /territorial/opportunities/refresh`)
- Create: `integrations/desenvolveto-opportunities-refresh.n8n.json`
- Test: extend `tests/test_opportunities_feed.py` + `tests/test_opportunities.py` as needed

**Interfaces:**
- Consumes: `opportunities_feed.{get_opportunities, get_feed_status, reset_oportunidades_cache}` from Task 2.
- Produces: `POST /territorial/opportunities/refresh` → `{fontes, live, total}`; refresh is public like the sibling territorial GETs (fixed outbound URLs only, no user-controlled URL — no SSRF surface).

- [ ] **Step 1: Write the failing tests** — endpoint returns static floor offline with `fonte == "snapshot"`; status endpoint reports per-source states; refresh POST returns 200 and rebuilds; `get_opportunities_for_municipality` does NOT match a live item with empty `municipios_elegiveis`, DOES match one whose source supplied the municipality.

- [ ] **Step 2: Run tests** — Expected: FAIL (404 on new routes / missing keys).

- [ ] **Step 3: Implement** wiring in `opportunities.py` + `api.py`; write the n8n workflow JSON (Schedule Trigger daily → HTTP Request POST `{DESENVOLVETO_URL}/territorial/opportunities/refresh` for staging and prod URLs via environment variable placeholder, following `integrations/*.n8n.json` node format).

- [ ] **Step 4: Run tests** — `python3 -m pytest tests/test_opportunities_feed.py tests/test_opportunities.py tests/test_api.py -x -q` — Expected: PASS.

- [ ] **Step 5: Commit** — `git commit -m "feat(api): status/refresh do feed de oportunidades + workflow n8n diário (M85)"`

### Task 4: Checkpoint CONTEXT_STATE + full verification

**Files:** Modify `CONTEXT_STATE.json`; run `python -m src.cli --self-test` + full `pytest -q`.

- [ ] **Step 1:** Full suite `python3 -m pytest -q` → expect 344 + new tests all green; `python -m src.cli --self-test` → Golden Master intact.
- [ ] **Step 2:** Update CONTEXT_STATE: append `M84_MUNICIPALITIES_139_SNAPSHOT_FALLBACK` and `M85_OPPORTUNITIES_LIVE_INGESTION_FEED` to `completed_milestones`; revise `pending_human_inputs` (municipality node → residual: tipologia/vocação of the ~20 still needs a verified source; opportunities node → delivered, residual: Transferegov/PT keys + DOE feed URL in Dokploy env + n8n workflow import/activation); bump `ultima_atualizacao`, add milestones_log entry.
- [ ] **Step 3: Commit** — `git commit -m "chore: checkpoint M84/M85 — cobertura 139 + ingestão live de oportunidades"`
