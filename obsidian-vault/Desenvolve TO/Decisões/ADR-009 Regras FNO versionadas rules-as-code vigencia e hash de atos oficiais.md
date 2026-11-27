# ADR-009 — Regras FNO versionadas (rules-as-code): vigência por `effective_from/to` + SHA-256 dos atos oficiais com fail-closed

- **Data**: 2026-11-27
- **Status**: Aceito
- **Referências**: `docs/AGENDA-PESQUISA-2026-11-26.md` §FILA-RULES-01 (R13–R14) · `src/rules_fno.py`, `src/fno2026.py`, `src/engine.py`, `rules/fno/`, `scripts/build_rules_manifest.py`, `tests/test_rules_fno.py` · modelo temporal OpenFisca/Akoma Ntoso · padrão `tstzrange [)` da migration 016 (tabelas normativas bitemporais)

## Contexto

Os parâmetros normativos do FNO (faixas de porte, Fator de Programa, bônus de adimplência, tarifas BASA, pisos de garantia e teto de comprometimento) viviam apenas como constantes Python em `src/legal.py` — sem janela de vigência explícita, sem vínculo bit a bit com o ato oficial de origem e sem verificação de integridade. A programação financeira do FNO é **anual** (a de 2026 expira com a de 2027): parâmetro sem `effective_to` corre o risco de ficar vigente para sempre por omissão, e alteração de constante não deixa trilha verificável do documento que a originou.

## Decisão

1. **Ruleset versionado em JSON** (`rules/fno/*.json`, schema `desenvolveto.rules/v1`): cada regra declara `rule_id`, `effective_from` (inclusivo) / `effective_to` (exclusivo, `null` = aberta — mesma semântica `[)` do `tstzrange` da migration 016), `ato_oficial{nome, url, arquivo_local, sha256}` e `parametros`.
2. **Atos oficiais arquivados** em `rules/fno/atos/` com SHA-256 real computado sobre os bytes: `Programacao_Financeira_FNO_2026_2_4c915e06ff.pdf` (BASA, 142 págs), `lei_10177_2001_planalto.htm` e `lei_7827_1989_planalto.htm`. Atos externos ao ruleset (motor oficial `1-AmazoniaRural.xlsm`, manual PRONAF — no vault de fontes oficiais) são verificados oportunisticamente quando presentes.
3. **Manifest âncora** (`rules/fno/manifest.json`, gerado por `scripts/build_rules_manifest.py`): lista o SHA-256 de cada arquivo de regra e de cada ato embarcado — adulteração fora do manifest é detectável, e dentro dele exige re-geração explícita (ato autoral, versionado).
4. **Semântica de falha em dois níveis**: indisponibilidade (ruleset ausente no artefato de deploy) → `RulesNotAvailableError` e fallback ao baseline `legal.py`; integridade (hash divergente, arquivo não listado, schema violado, JSON corrompido, manifest ausente) → `RulesIntegrityError` **fail-closed** — nunca se resolve parâmetro sobre base normativa adulterada.
5. **Vigência no consumo**: `parametro`/`regra_vigente` ignoram regra expirada/adiantada (registrada em `ignoradas` com `expirada|antes_do_inicio`) e devolvem o default do chamador — o baseline estático permanece o valor de contingência.
6. **Wiring real, sem mudança de resultado**: `fno2026.resolver_taxa_juros_efetiva`, `fno2026.fator_programa` e `fno2026.bonus_adimplencia_pct` resolvem via ruleset; os parâmetros vigentes espelham `legal.py` exatamente (assertado na suíte), preservando o Golden Master. `auditoria_grafo.regras_fno` reporta disponibilidade/integridade/vigentes (superfície de reporte — nunca levanta).
7. **JSON, não YAML**: PyYAML não é dependência do runtime (`requirements.txt`) — JSON usa a stdlib e segue o padrão já adotado em `src/rtc_data/*.json` (FILA-RTC-01). O spec admitia "YAML/JSON".

## Consequências

- Atualização normativa (ex.: FNO 2027) = novo arquivo de regra + regen do manifest + commit — **sem alterar código**; histórico de vigências fica no ruleset.
- O Dockerfile ganha `COPY rules/ ./rules/` — o ruleset embarca na imagem de produção; no container, atos externos ao ruleset constam como `atos_externos_ausentes` (verificação oportunista), nunca falha.
- Pendência honesta registrada: a Tabela de Tarifas de Serviços BASA nominal ainda não tem cópia arquivada com hash — a regra `fno.tarifas_basa` declara `sha256: null` e a pendência fica explícita em `notas` para arquivamento futuro.
