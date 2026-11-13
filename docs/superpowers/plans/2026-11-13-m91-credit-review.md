# M91 — Revisão Bancária Pré-Protocolo (Credit DD Review) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Port the FinClaw `bank-t123` corporate credit due-diligence review engine to pt-BR/FNO-BASA context, producing a deterministic "parecer pré-protocolo" (seguir / seguir_com_ressalvas / travar) consumível via API, no dossiê eletrônico e na Trilha.

**Architecture:** New pure-Python module `src/credit_review.py` consumes the same artifacts the platform already computes — engine `evaluate()` result, `detect_missing_human_inputs`, `detect_template_default_inheritance`, `checklist_documental.aplicar_checklist` — and emits a structured review packet (bloqueadores / verificações prioritárias / atenção geral / gaps de evidência / complementos / perguntas / mitigação / disclaimer). Surfaces: JSON+Markdown endpoints, a `00_REVISAO_BANCARIA/Parecer_Pre_Protocolo.md` artifact inside the existing dossier ZIP, and a non-blocking UI panel in `static_index.html`.

**Tech Stack:** Python 3.12, FastAPI, pytest, vanilla JS (single-page `static_index.html`).

**Spec:** `.agents/skills/bank-t123-credit-dd-review/SKILL.md` (review framework + risk boundaries) + vault doc `docs/vault/11_O_QUE_O_BANQUEIRO_E_MINISTERIOS_PENSAM.md` (5 Cs, rejection causes). User-approved design from the aggregation study: deterministic pt-BR port, honest "simulated preliminary review" semantics — never an approval promise.

## Global Constraints

- `pytest` must stay green; `python -m src.cli --self-test` Golden Master intact (VPL 417.339,34; TIR 42,42%).
- Honest-by-construction: the packet is a *simulated preliminary review*, never an approval; `disclaimer` string is mandatory in every output.
- All outputs deterministic — same `kpis`+`inp` → identical packet. No LLM, no network, no clock calls inside `credit_review.py`.
- `build_credit_review` must never raise: missing/empty `kpis`, missing inputs, checklist failures all degrade to honest items (missing data is itself a review finding).
- Portuguese pt-BR strings; money via `_brl`-style formatting (`R$ 1.234,56`), percentages `X,XX%`.
- Branches: work on `develop` (staging autodeploys); PR `develop → main` after all tasks.
- Commits in pt-BR conventional style used by the repo (`feat(review): ...`).

## Interfaces already verified (do not re-derive)

- `FinancialViabilityDAG(inp).evaluate()` → result dict keys:
  - `solvencia_bancaria`: `{icsd_ano_a_ano: [], media_icsd: f, icsd_cfads_ano_a_ano: [], media_icsd_cfads: f, politica: {piso_dscr: 1.3, dscr_minimo_observado: f, anos_abaixo_do_piso: [int], aprovado: bool}, parecer_solvencia_comite: str, margem_liquida_media_pct: f, invariante_usos_fontes_residuo_rs: f}`
  - `indicadores_viabilidade`: `{vpl_liquido_12aa_rs: f, tir_interna_6_anos_pct: f, payback_descontado_anos: f}`
  - `usos_e_fontes`: `{usos_total_rs: f, financiamento_fomento_rs: f, recursos_proprios_rs: f, fontes_total_rs: f}`
  - `enquadramento_e_financiadores`: `{fundo_constitucional_competente: str, instituicao_gestora_regional: str, enquadramento_societario_tributario: str, linhas_elegiveis: [{linha, garantias_aceitas: [], teto_financiavel_pct}]}`
  - `resumo_investimento`: `{inv_total_empreendimento_rs: f, financiamento_fomento_rs: f}`
- `engine.detect_missing_human_inputs(payload: dict) -> [{"node_id", "pergunta_ao_usuario"}]` — pass the raw inputs dict (it applies `_logical_view` internally).
- `engine.detect_template_default_inheritance(payload: dict) -> dict` — returns flagged fields with status `REQUIRES_CONFIRMATION` (check the dict shape: it contains a list of suspect fields; inspect key names at implementation time — the function returns `{"campos_suspeitos": [...], "heranca_template": bool}` or similar; the implementer must read lines ~1918-1990 of `src/engine.py` before coding).
- `checklist_documental.aplicar_checklist(inputs_dict, enquadramento_linhas)` → `{checklist: [{linha, nome, documentos: [{doc, obrigatorio, bloqueia_protocolo, fase, orgao_emissor, base_legal, guia}]}], total_bloqueantes_protocolo: int}` — may raise; wrap in try/except → `{}`.
- `export_pacote.build_pacote_zip(kpis, inp, meta)` adds artifacts via `gerados[path] = bytes`; `_PASTA_PROJETO = "02_PROJETO"`. Dossier folder constants `_FASES_DOSSIE` — do NOT add `00_REVISAO_BANCARIA` to it (it is not a document phase; no `_PENDENTES.txt` there).
- `inp` is the `MinimumViableProjectInputs` dataclass; `dataclasses.asdict(inp)` gives the inputs dict (same pattern as `export_pacote._pendentes_por_fase`).
- API persisted-project pattern (`src/api.py:1788-1865`): `client.select("projects", {"id": f"eq.{id}"})` → `row["calculated_kpis"]` + `_INPUTS_ADAPTER.validate_python(row["mvps_inputs"])`.
- API direct pattern (`projects_export_xlsx_direct`, `src/api.py:1868`): `body: EvaluateRequest` → `inp = _parse_inputs(body.inputs)` → `FinancialViabilityDAG(inp).evaluate()` (catch `ZeroDivisionError` → HTTP 422, same as `/projects/evaluate`).

## Review Focus

- `kpis=None`/`{}` (engine could not evaluate): packet must still emit bloqueadores from missing inputs + `parecer="travar"`, never crash.
- `financiamento_fomento_rs == 0` with usos>0: project is equity-funded — an `atencao_geral` item ("sem demanda de crédito identificada"), NOT a bloqueador.
- Template-inheritance flags (`REQUIRES_CONFIRMATION`): go to `verificacoes_prioritarias`, never `bloqueadores` (existing semantics: não bloqueia o cálculo).
- `aplicar_checklist` raising (unknown line): gaps empty, packet still built.
- Same input twice → byte-identical packet (no dict-order nondeterminism in output lists).

---

### Task 1: `src/credit_review.py` — motor de revisão + render markdown

**Files:**
- Create: `src/credit_review.py`
- Test: `tests/test_credit_review.py`

**Interfaces:**
- Consumes: engine result dict (`kpis`), `MinimumViableProjectInputs` (`inp`), `detect_missing_human_inputs`, `detect_template_default_inheritance`, `checklist_documental.aplicar_checklist`.
- Produces:
  - `PARECER_SEGUIR = "seguir"`, `PARECER_RESSALVAS = "seguir_com_ressalvas"`, `PARECER_TRAVAR = "travar"`
  - `DISCLAIMER_PARECER: str`
  - `build_credit_review(kpis: Optional[Dict[str, Any]], inp: Any) -> Dict[str, Any]`
  - `render_parecer_markdown(review: Dict[str, Any], inp: Any) -> str`
  - Later tasks rely on packet keys: `proponente`, `municipio`, `parecer`, `bloqueadores`, `verificacoes_prioritarias`, `atencao_geral`, `gaps_evidencia`, `complementos_solicitados`, `perguntas_cliente`, `mitigacao_sugerida`, `resumo`, `disclaimer`.

Packet item shape for the three severity lists: `{"item": str, "por_que_importa": str, "como_resolver": str}`. `gaps_evidencia` items: `{"doc", "linha", "fase", "orgao_emissor", "bloqueia_protocolo": bool}`. `resumo` keys: `fundo_competente`, `gestor`, `linhas_resolvidas: []`, `financiamento_fomento_rs`, `vpl_liquido_rs`, `tir_6_anos_pct`, `media_icsd_cfads`, `documentos_bloqueantes_total: int`, `campos_requires_confirmation: int`.

Rules (all pt-BR messages; each carries por_que_importa + como_resolver):

**Bloqueadores** (each `detect_missing_human_inputs` entry):
- `Dado-raiz ausente: <pergunta_ao_usuario>` — the missing node IS the finding; como_resolver: "Responder à Trilha / coleta WhatsApp".
- `media_icsd_cfads < 1.0` (when present): "Projeto não gera caixa suficiente para servir a dívida em nenhum cenário."
- `invariante_usos_fontes_residuo_rs != 0` (abs > 0.01): "Usos ≠ Fontes — inconsistência interna do projeto."
- `linhas_elegiveis` empty (when enquadramento present): "Nenhuma linha de crédito elegível — sem objeto de protocolo."
- `not inp.razao_social and not inputs_dict.get("cnpj_ou_cpf")`: "Proponente não identificado."

**Verificações prioritárias:**
- `politica.anos_abaixo_do_piso` non-empty: "ICSD-CFADS abaixo do piso 1,30 no(s) ano(s) X — renegociar prazo/carência ou alavancagem."
- `vpl_liquido_12aa_rs < 0`: "VPL negativo — projeto destrói valor sob a TMA."
- `tir_interna_6_anos_pct < tma implícita` — skip TMA comparison if no TMA key exists in result; instead flag `tir < 0`.
- Each template `REQUIRES_CONFIRMATION` field: "Parâmetro <campo> possivelmente herdado do caso-base — confirmar com o empreendedor."
- `margem_liquida_media_pct < 0`: "Margem líquida média negativa."
- `financiamento_fomento_rs > usos_total_rs` or negative: inconsistent demand.

**Atenção geral:**
- `financiamento_fomento_rs == 0` (e usos > 0): "Sem demanda de crédito — projeto integralmente próprio."
- `recursos_proprios_rs / usos_total_rs < 0.15` (when financiamento > 0): "Contrapartida própria abaixo de 15% — gestores costumam exigir mínimo."
- `payback_descontado_anos > 5`: "Payback descontado longo."

**Gaps de evidência:** from `aplicar_checklist` — every doc with `bloqueia_protocolo` first, then other `obrigatorio` docs; each with fase/orgao/base_legal. (Platform generates only the projeto artifacts; all checklist docs count as pendentes — same semantic as `_PENDENTES.txt`.)

**Complementos solicitados:** one line per blocking gap: `"Obter <doc> (<fase>) junto a <orgao_emissor> — exigido na linha <linha>."`

**Perguntas cliente** (templated, using resumo values):
- "Qual a decomposição dos R$ X de financiamento solicitado — itens de CAPEX, obras, giro?"
- "Se o primeiro pagamento da receita operacional atrasar 90 dias, qual o plano de contingência para o serviço da dívida?"
- "Quais garantias reais serão ofertadas (alienação de máquinas, imóvel, aval dos sócios, FGI) e estão livres de ônus?"
- "As certidões negativas federais, estaduais e de FGTS estarão válidas na data prevista do protocolo?"

**Mitigação sugerida** (conditional):
- gaps em fase `garantia` → "Estruturar garantia aceita pela linha <linha>: <garantias_aceitas[0..2]> ou FGI/FAMPE."
- ICSD abaixo do piso → "Alongar prazo/carência ou reduzir alavancagem até ICSD-CFADS ≥ 1,30."
- campos REQUIRES_CONFIRMATION → "Revisar parâmetros técnicos com o empreendedor antes do protocolo."
- sempre: "Confrontar oportunidades convergentes (ver Oportunidades_Convergentes.txt) como sinal de demanda pública."

**Parecer:** `travar` if any bloqueador; `seguir_com_ressalvas` if any verificação; else `seguir`.

`render_parecer_markdown` — pt-BR markdown: header `PARECER PRÉ-PROTOCOLO — <proponente>`, parecer em destaque, resumo, seções por severidade (com por_que/como_resolver), gaps por fase, complementos, perguntas, mitigação, disclaimer em itálico no fim. Pure string building, deterministic.

- [ ] **Step 1: Write the failing tests** in `tests/test_credit_review.py`

```python
def _evaluate(produto="Charque (kg)", **kw):
    inp = MinimumViableProjectInputs(razao_social="Charque Teste", municipio="Palmas",
                                   produto_principal=produto, **kw)
    return inp, FinancialViabilityDAG(inp).evaluate()
```

Tests (names + assertions):
- `test_parecer_seguir_projeto_completo` — charque default → `parecer == "seguir"` (verify against real evaluate: media_icsd_cfads=6.04, vpl=417339.34 — no bloqueador/verificacao expected; if the default triggers a verificacao legitimately, assert the specific list is empty instead of forcing seguir — implementer must run the engine once to pin expected values).
- `test_bloqueador_dados_ausentes` — `build_credit_review({}, MinimumViableProjectInputs(razao_social="", produto_principal=""))` → parecer `travar`, bloqueadores ≥ 1 per missing nó-raiz, `disclaimer` non-empty.
- `test_verificacao_icsd_abaixo_piso` — inject kpis with `solvencia_bancaria.politica.anos_abaixo_do_piso=[2]` → verificacoes contain ICSD item; parecer `seguir_com_ressalvas`.
- `test_bloqueador_icsd_sem_caixa` — `media_icsd_cfads=0.8` → bloqueador; parecer travar.
- `test_bloqueador_usos_fontes` — `invariante_usos_fontes_residuo_rs=100` → bloqueador.
- `test_atencao_sem_financiamento` — `financiamento_fomento_rs=0`, usos>0 → atencao_geral item, NOT bloqueador.
- `test_gaps_checklist_bloqueantes` — default charque → gaps include `bloqueia_protocolo=True` items with `orgao_emissor` non-empty.
- `test_deterministico` — two calls, identical dict (`==`).
- `test_nunca_quebra_kpis_none` — `build_credit_review(None, inp_completo)` → dict, travar or ressalvas, disclaimer present.
- `test_render_markdown` — contains `PARECER`, `DISCLAIMER`/disclaimer text, parecer value, and section headers; ends with italic disclaimer line.
- `test_template_inheritance_vai_para_verificacao` — inputs with produto `Queijo Coalho (kg)` and default coeficientes → verificacoes include REQUIRES_CONFIRMATION item, not bloqueador.

- [ ] **Step 2: Run tests — confirm RED** (`pytest tests/test_credit_review.py -x` → ModuleNotFoundError)

- [ ] **Step 3: Implement `src/credit_review.py`** per rules above. Money formatter `_brl` (dot-thousand, comma-decimal). Wrap `aplicar_checklist` and `detect_template_default_inheritance` in try/except. Build inputs_dict via `dataclasses.asdict(inp) if dataclasses.is_dataclass(inp) else dict(inp or {})`. Dedup lists keeping order (same `dedupe` pattern as the skill script). Every builder tolerates missing keys via `.get(...) or {}`.

- [ ] **Step 4: Run tests — GREEN** + `pytest -q` full suite still green.

- [ ] **Step 5: Commit** `feat(review): motor de revisão pré-protocolo (porte pt-BR do credit-DD-review)`

---

### Task 2: Endpoints `/projects/credit-review` (POST direto + GET persistido)

**Files:**
- Modify: `src/api.py` (after `projects_export_xlsx_direct`, ~line 1883)
- Test: `tests/test_credit_review_api.py`

**Interfaces:**
- Consumes: `credit_review.build_credit_review`, `credit_review.render_parecer_markdown`, `EvaluateRequest`, `_parse_inputs`, `FinancialViabilityDAG`, `_INPUTS_ADAPTER`, `db.get_client`.
- Produces: `POST /projects/credit-review` → JSON packet; `?formato=md` → `text/markdown` body. `GET /projects/{project_id}/credit-review` → same, from persisted `calculated_kpis`+`mvps_inputs`.

POST: `inp = _parse_inputs(body.inputs)`; `try: result = FinancialViabilityDAG(inp).evaluate()` — on `ZeroDivisionError` use `result = {}` (review must still answer — missing-data review is the valuable case) — **Ruling needed: the evaluate endpoint returns 422 for ZeroDivisionError; for credit-review a partial review is more useful, but consistency argues 422.** DECISION: return 422 consistent with `/projects/evaluate` — a mathematically broken project is not reviewable; document in docstring. GET: identical fetch pattern to `project_export_xlsx` (503/502/404/500 handling, copy the structure).

- [ ] **Step 1: failing tests** — TestClient: POST with valid charque inputs → 200, `parecer` in enum, `disclaimer` present. POST `?formato=md` → `text/markdown` media type. GET nonexistent project → 404 (only if Supabase configured — guard test with same skip-if-no-db pattern used elsewhere in tests; check `tests/` for `db.get_client` skip pattern first).
- [ ] **Step 2: RED** → 404/no route.
- [ ] **Step 3: implement endpoints** (copy persisted-fetch block verbatim from `project_export_xlsx` for GET).
- [ ] **Step 4: GREEN** + full suite.
- [ ] **Step 5: Commit** `feat(api): endpoints /projects/credit-review (json + markdown)`

---

### Task 3: Artefato `00_REVISAO_BANCARIA/Parecer_Pre_Protocolo.md` no dossiê

**Files:**
- Modify: `src/export_pacote.py` (`build_pacote_zip` — insert artifact BEFORE the `_PASTA_PROJETO` artifacts so it sorts first in the ZIP; add manifesto bullet)
- Test: `tests/test_export_pacote.py` (extend existing)

**Interfaces:**
- Consumes: `credit_review.build_credit_review`, `credit_review.render_parecer_markdown`.
- Produces: ZIP member `00_REVISAO_BANCARIA/Parecer_Pre_Protocolo.md`; manifesto mentions "00_REVISAO_BANCARIA/ — parecer pré-protocolo simulado" in the folder description list. Do NOT add to `_FASES_DOSSIE`.

- [ ] **Step 1: failing test** — `build_pacote_zip` namelist contains `00_REVISAO_BANCARIA/Parecer_Pre_Protocolo.md`; content starts with `# PARECER` and contains the disclaimer; folder appears before `02_PROJETO/` in namelist order.
- [ ] **Step 2: RED**.
- [ ] **Step 3: implement** — same try/except-artifact pattern; on failure `falhas["Parecer_Pre_Protocolo.md"]`.
- [ ] **Step 4: GREEN** + full suite.
- [ ] **Step 5: Commit** `feat(pacote): parecer pré-protocolo no dossiê eletrônico (00_REVISAO_BANCARIA)`

---

### Task 4: Painel "Como o banco vai avaliar" na Trilha (`static_index.html`)

**Files:**
- Modify: `src/static_index.html`
- Test: none automated — verification step below.

**Interfaces:**
- Consumes: `POST /projects/credit-review` with the same inputs object the UI already builds for `/projects/evaluate`.
- Produces: a results-panel section showing parecer badge (green/yellow/red), counts per severity, first 3 bloqueadores+verificações with `como_resolver`, and a details/summary for the rest. Non-blocking: endpoint failure → panel silently hidden.

- [ ] **Step 1: find the evaluate call site** — locate where the UI POSTs to `/projects/evaluate` and renders results; add a parallel `fetch('/projects/credit-review', {method:'POST', body: JSON.stringify({inputs})})` (no await-blocking of the main flow: `fetch(...).then(renderCredReview).catch(()=>{})`).
- [ ] **Step 2: implement** `renderCredReview(review)` + a `<div id="credReviewPanel" hidden>` near the results area; badge colors: `seguir`→verde, `seguir_com_ressalvas`→âmbar, `travar`→vermelho; show disclaimer text at panel footer.
- [ ] **Step 3: verify** — `node --check` equivalent (extract script blocks, delimiter balance — same verification used in M88/M89 commits) + grep markers present.
- [ ] **Step 4: Commit** `feat(ui): painel "como o banco vai avaliar" na trilha`

---

## Finishing (controller)

- Whole-branch review, `pytest -q`, `--self-test`, CONTEXT_STATE checkpoint (M91), push `develop`, PR `develop → main`, merge + prod verify.
