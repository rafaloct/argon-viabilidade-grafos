# Corpus Strangler Python×Java — Paridade e Gate de Cutover (FILA-STRAN-01)

Spec: `docs/AGENDA-PESQUISA-2026-11-26.md` §FILA-STRAN-01 (R42–R43).
Âncora: `backend-java/`, corpus diferencial do FILA-PARITY-01
(`tests/parity/parity_corpus.jsonl`, 69 casos).

## Objetivo

Migrar o motor financeiro Python → Java pelo padrão **strangler fig** (GitHub
Scientist): as duas implementações rodam em paralelo sobre o mesmo corpus
sintético de ≥5.000 cenários e cada divergência é classificada e registrada.
O corte (Java assumir o tráfego) só é elegível após sustentar:

- **100% de paridade financeira** — todos os 29 paths monetários por caso
  (centavos, 2dp HALF_EVEN) idênticos entre Python e Java;
- **≥99,99% de paridade geral** — dos 18 paths gerais (TIR/TIRM/payback/ICSD/
  DSCR/margens/status/parecer/aprovado) idênticos;
- **janela de 7–14 dias consecutivos** com os dois critérios verdes
  (`tests/parity/strangler_history.jsonl`).

## Artefatos versionados (`tests/parity/`)

| Arquivo | Conteúdo |
|---|---|
| `strangler_corpus.jsonl` | ~5k casos `{id, kind, preset_id?, inputs, expected}` — `expected` = métricas golden do motor Python (47 paths/caso) |
| `strangler_metrics.json` | paths canônicos comparados (29 financeiros + 18 gerais) |
| `strangler_manifest.json` | contagem por kind, sha256, versão do gerador |
| `strangler_known_diffs.json` | manifesto de tolerâncias para o gate de PR (ver abaixo) |
| `strangler_history.jsonl` | ledger diário de runs (alimenta a janela 7–14d) |
| `reports/strangler_report.{json,md}` | último relatório de paridade completo |

## Camadas do corpus

- `preset` — os 10 presets TO reais;
- `boundary_edge` — fronteiras de arredondamento (.xx5, dízimas, extremos);
- `sign_inversion` — VPL/lucro negativos, TMA<0, 0%/100% financiamento;
- `hypothesis_random` — ~4,5k mutações dos presets via hypothesis
  `derandomize=True` (determinístico): ~45 escalares + opt-ins de regime
  tributário/consumo, TMA fixo/wacc, depreciação IN 1.700, convenções de
  contagem, ICMS-ST, curvas de ocupação 2–8 anos;
- `jqwik_random` — ~500 mutações geradas pelo lado Java
  (`StranglerCorpusGeneratorTest`, seed 42111+i determinística) e mescladas
  pelo gerador Python.

O espaço de mutação cobre o **domínio de entrada real da API** — inclusive
campos que o core Java ainda não implementa (ex.: `metodo_depreciacao`,
`convencao_contagem`, `modo_juros_carencia`, `incluir_tarifas_basa`) e
horizontes >6 anos (o Java projeta vetores fixos de 6 anos). Isso é
proposital: o corpus mede a paridade real de cutover, não a paridade do
subconjunto já implementado.

## Fluxo de execução

```
scripts/generate_strangler_corpus.py        # gera corpus + expected (ProcessPool)
scripts/run_strangler_harness.py          # orquestra o paralelo:
  ├─ Python (referência golden, já materializada em expected)
  └─ Java: ./mvnw -Dtest=StranglerCorpusHarnessTest -Dstrangler.harness=full
       → {"id","metrics"|"error"} por linha
  → relatório JSON+MD + history.jsonl + strangler_known_diffs.json
```

## Manifesto de diffs conhecidos (`strangler_known_diffs.json`)

Ledger de evidência das divergências medidas — o gate de PR do lado Java
(`replayAmostraComDiferencaZero`) tolera apenas o que está listado. Três
granularidades:

- `pairs.<caso>.<path>` — tolerância ponto a ponto (drift de centavo,
  material diff de opt-in não implementado, etc.);
- `pairs.<caso>."*"` — caso inteiro: o motor Java falhou (crash/coverage
  gap; sem métricas para comparar);
- `paths.<path>` — path divergente em 100% dos casos avaliados (divergência
  sistemática de contrato — ex.: `parecer_solvencia_comite`, cuja redação M95
  Python ainda não foi portada ao Java).

Semântica do gate de PR: **rede de regressão** — qualquer divergência nova
(par não listado) reprova o build; divergências medidas não.

## Taxonomia de diffs

`tie_drift`, `sub_centavo_drift`, `centavo_drift`, `material_diff`,
`beyond_f64_range`, `missing_field` (crash Java → `"*"`),
`indefinido_mismatch` (ex.: payback INDEFINIDO Python × número Java),
`type_mismatch`, `string_mismatch` (status/prosa).

## Gates

| Gate | Onde | Critério |
|---|---|---|
| PR (Java) | `StranglerCorpusHarnessTest` via `mvn test` no CI | amostra de ~120 casos (stride), diferença zero fora do manifesto |
| PR (Python) | `tests/test_strangler_corpus.py` via `pytest` | contrato do corpus + amostra de 40 casos reexecutada no motor Python (deriva do golden) |
| Nightly | `.github/workflows/strangler-parity.yml` | harness completo + relatório + ledger (não falha por diffs; `strict=true` força gate duro) |
| Cutover | `evaluate_cutover_gate` no relatório | 100% fin + ≥99,99% geral + ≥7d verdes consecutivos |

## Como rodar

```bash
# gerar casos jqwik (lado Java) e o corpus completo
cd backend-java && ./mvnw -q test -Dtest=StranglerCorpusGeneratorTest \
    -Dstrangler.generate=500 && cd ..
python3 scripts/generate_strangler_corpus.py \
    --jqwik-file backend-java/target/strangler_jqwik_cases.jsonl --workers 4

# harness paralelo completo + relatório + ledger
python3 scripts/run_strangler_harness.py
```

Determinismo: hypothesis `derandomize`, jqwik `SEED_BASE + i`, sem rede
(`metodo_tma` restrito a `fixo`/`wacc` — `selic` chamaria o BCB).

## Limitações conhecidas (medidas, não ocultas)

O corpus evidencia os gaps de cobertura Java já catalogados em
`docs/vault/19_AUDITORIA_FUSAO_JAVA.md` (item 10 e correlatos): opt-ins de
regime/métodos/encargos ignorados pelo DTO, horizonte >6 anos não suportado
(IndexOutOfBounds), payback sem supressão de "não recupera" (INDEFINIDO),
redação pré-M95 do parecer. Cada gap aparece no relatório por taxonomia e
por kind — o gate de cutover permanece vermelho até que sejam resolvidos.

## Atualização BL-06 — Guardrails aplicados e decisão arquitetural pendente

Guardrails aplicados no PR-E (BL-06):
1. **Horizonte > 6 anos (`n_years` 7–10):** Python (`src/engine.py`) e Java (`FcoCalculationEngineService.java`) agora limitam a amortização anual ao saldo devedor remanescente (`min(saldo_ano2/4, saldo_anterior)`), eliminando amortização >100% da dívida no Python e os **1.445 crashes `IndexOutOfBoundsException`** no Java.
2. **Payback não alcançado:** Java passa a devolver `null` (`INDEFINIDO`) em `payback_descontado_anos`/`meses` quando o investimento não se recupera no horizonte (em paridade com Python).
3. **Guarda PEO/PEF e redação M95:** divisão protegida para `mgContr == 0` e alinhamento de `parecer_solvencia_comite` ao texto M95 do Python.

**Bloqueios declarados antes de qualquer cutover (decisão de arquitetura necessária):**
- Seguem pendentes no Java Core 5 clusters funcionais do Python: `regime_consumo="iva_dual_transicao"`, `metodo_depreciacao="in1700_item"`, bônus/tarifas FNO 2026 (`aplicar_bonus_adimplencia`, `incluir_tarifas_basa`), endividamento prévio SCR (`dividas_existentes_scr`) e TMA `selic`. Decisão necessária: **portar esses 5 clusters para o Java** ou **aposentar o motor Java duplicado**.
- A reexecução completa de `scripts/run_strangler_harness.py` (para regenerar `tests/parity/reports/strangler_report.{json,md}` e `strangler_history.jsonl`) deve ser disparada no workflow `.github/workflows/strangler-parity.yml` após merge (neste ambiente em nuvem `repo.maven.apache.org` retornou HTTP 429; a validação Java do PR ocorre via job `java-core` no GitHub Actions).

