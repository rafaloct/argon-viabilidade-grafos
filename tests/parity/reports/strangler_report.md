# Relatório de Paridade — Corpus Strangler Python×Java

- Gerado em: `2026-12-07T06:26:51+00:00`
- Corpus: `tests/parity/strangler_corpus.jsonl` — 5150 casos (sha256 `cc03be7a0b454322…`)
- Kinds: `{"preset": 10, "boundary_edge": 25, "sign_inversion": 10, "hypothesis_random": 4105, "jqwik_random": 1000}`
- Java: mvn — 3705/5150 casos avaliados (1445 erros de motor)

## Resultado

| Métrica | Comparações | Idênticas | Paridade | Gate | Status |
|---|---|---|---|---|---|
| Financeira (centavos, 29 paths/caso) | 149350 | 79440 | 53.1905% | 100% | FAIL |
| Geral (taxas/status, 18 paths/caso) | 92700 | 46450 | 50.1079% | ≥99.99% | FAIL |

## Gate de cutover (GitHub Scientist)

- Janela sustentada: **0 dias** (mínimo 7d, alvo conservador 14d)
- Histórico: 10 runs / 0 dias verdes
- **Corte elegível: NÃO**

  - paridade financeira 53.1905% < 100% (69910 diffs)
  - paridade geral 50.1079% < 99.99% (46250 diffs)
  - janela sustentada 0d < 7d (evidência acumulada de 0 dias verdes em 10 runs)

## Erros do motor Java

| Motivo | Casos |
|---|---|
| `IndexOutOfBoundsException: Index 6 out of bounds for length 6` | 1445 |

## Taxonomia de diffs

| Classe | Ocorrências |
|---|---|
| `tie_drift` | 1361 |
| `sub_centavo_drift` | 0 |
| `centavo_drift` | 1337 |
| `material_diff` | 37883 |
| `beyond_f64_range` | 0 |
| `missing_field` | 1445 |
| `indefinido_mismatch` | 5411 |
| `type_mismatch` | 0 |
| `string_mismatch` | 2253 |

## Por kind

| Kind | Casos | Limpos | Diffs |
|---|---|---|---|
| `preset` | 10 | 0 | 10 |
| `boundary_edge` | 25 | 0 | 38 |
| `sign_inversion` | 10 | 0 | 16 |
| `hypothesis_random` | 4105 | 0 | 36956 |
| `jqwik_random` | 1000 | 0 | 12670 |

Total de diffs: **49690** (amostra de 200 abaixo).

- `preset_charque_bovino` `solvencia_bancaria.parecer_solvencia_comite` [general/string_mismatch]: esperado `Alta Solvência (ICSD > 1.30) — sinal positivo para a análise de crédito` × java `Aprovado / Alta Solvência (ICSD > 1.30)`
- `preset_queijo_coalho` `solvencia_bancaria.parecer_solvencia_comite` [general/string_mismatch]: esperado `Alta Solvência (ICSD > 1.30) — sinal positivo para a análise de crédito` × java `Aprovado / Alta Solvência (ICSD > 1.30)`
- `preset_polpa_frutas` `solvencia_bancaria.parecer_solvencia_comite` [general/string_mismatch]: esperado `Alta Solvência (ICSD > 1.30) — sinal positivo para a análise de crédito` × java `Aprovado / Alta Solvência (ICSD > 1.30)`
- `preset_farinha_mandioca` `solvencia_bancaria.parecer_solvencia_comite` [general/string_mismatch]: esperado `Alta Solvência (ICSD > 1.30) — sinal positivo para a análise de crédito` × java `Aprovado / Alta Solvência (ICSD > 1.30)`
- `preset_mel_abelhas` `solvencia_bancaria.parecer_solvencia_comite` [general/string_mismatch]: esperado `Alta Solvência (ICSD > 1.30) — sinal positivo para a análise de crédito` × java `Aprovado / Alta Solvência (ICSD > 1.30)`
- `preset_piscicultura_tilapia` `solvencia_bancaria.parecer_solvencia_comite` [general/string_mismatch]: esperado `Alta Solvência (ICSD > 1.30) — sinal positivo para a análise de crédito` × java `Aprovado / Alta Solvência (ICSD > 1.30)`
- `preset_ceramica_tijolo` `solvencia_bancaria.parecer_solvencia_comite` [general/string_mismatch]: esperado `Alta Solvência (ICSD > 1.30) — sinal positivo para a análise de crédito` × java `Aprovado / Alta Solvência (ICSD > 1.30)`
- `preset_capim_dourado_artesanato` `solvencia_bancaria.parecer_solvencia_comite` [general/string_mismatch]: esperado `Alta Solvência (ICSD > 1.30) — sinal positivo para a análise de crédito` × java `Aprovado / Alta Solvência (ICSD > 1.30)`
- `preset_bovinocultura_corte` `solvencia_bancaria.parecer_solvencia_comite` [general/string_mismatch]: esperado `Alta Solvência (ICSD > 1.30) — sinal positivo para a análise de crédito` × java `Aprovado / Alta Solvência (ICSD > 1.30)`
- `preset_energia_solar_rural` `solvencia_bancaria.parecer_solvencia_comite` [general/string_mismatch]: esperado `Alta Solvência (ICSD > 1.30) — sinal positivo para a análise de crédito` × java `Aprovado / Alta Solvência (ICSD > 1.30)`
- `edge_preco_p0005` `indicadores_viabilidade.payback_descontado_anos` [general/indefinido_mismatch]: esperado `INDEFINIDO` × java `6.00`
- `edge_preco_p0005` `indicadores_viabilidade.payback_descontado_meses` [general/indefinido_mismatch]: esperado `INDEFINIDO` × java `72.00`
- `edge_preco_p0015` `indicadores_viabilidade.payback_descontado_anos` [general/indefinido_mismatch]: esperado `INDEFINIDO` × java `6.00`
- `edge_preco_p0015` `indicadores_viabilidade.payback_descontado_meses` [general/indefinido_mismatch]: esperado `INDEFINIDO` × java `72.00`
- `edge_preco_p0025` `indicadores_viabilidade.payback_descontado_anos` [general/indefinido_mismatch]: esperado `INDEFINIDO` × java `6.00`
- `edge_preco_p0025` `indicadores_viabilidade.payback_descontado_meses` [general/indefinido_mismatch]: esperado `INDEFINIDO` × java `72.00`
- `edge_preco_p0045` `indicadores_viabilidade.payback_descontado_anos` [general/indefinido_mismatch]: esperado `INDEFINIDO` × java `6.00`
- `edge_preco_p0045` `indicadores_viabilidade.payback_descontado_meses` [general/indefinido_mismatch]: esperado `INDEFINIDO` × java `72.00`
- `edge_preco_p1005` `indicadores_viabilidade.payback_descontado_anos` [general/indefinido_mismatch]: esperado `INDEFINIDO` × java `6.00`
- `edge_preco_p1005` `indicadores_viabilidade.payback_descontado_meses` [general/indefinido_mismatch]: esperado `INDEFINIDO` × java `72.00`
- `edge_preco_p2675` `solvencia_bancaria.parecer_solvencia_comite` [general/string_mismatch]: esperado `Alta Solvência (ICSD > 1.30) — sinal positivo para a análise de crédito` × java `Aprovado / Alta Solvência (ICSD > 1.30)`
- `edge_preco_p10005` `solvencia_bancaria.parecer_solvencia_comite` [general/string_mismatch]: esperado `Alta Solvência (ICSD > 1.30) — sinal positivo para a análise de crédito` × java `Aprovado / Alta Solvência (ICSD > 1.30)`
- `edge_preco_p12345` `solvencia_bancaria.parecer_solvencia_comite` [general/string_mismatch]: esperado `Alta Solvência (ICSD > 1.30) — sinal positivo para a análise de crédito` × java `Aprovado / Alta Solvência (ICSD > 1.30)`
- `edge_preco_p99995` `solvencia_bancaria.parecer_solvencia_comite` [general/string_mismatch]: esperado `Alta Solvência (ICSD > 1.30) — sinal positivo para a análise de crédito` × java `Aprovado / Alta Solvência (ICSD > 1.30)`
- `edge_coef_mp_c0335` `solvencia_bancaria.parecer_solvencia_comite` [general/string_mismatch]: esperado `Alta Solvência (ICSD > 1.30) — sinal positivo para a análise de crédito` × java `Aprovado / Alta Solvência (ICSD > 1.30)`
- `edge_coef_mp_c1005` `solvencia_bancaria.parecer_solvencia_comite` [general/string_mismatch]: esperado `Alta Solvência (ICSD > 1.30) — sinal positivo para a análise de crédito` × java `Aprovado / Alta Solvência (ICSD > 1.30)`
- `edge_coef_mp_c0125` `solvencia_bancaria.parecer_solvencia_comite` [general/string_mismatch]: esperado `Alta Solvência (ICSD > 1.30) — sinal positivo para a análise de crédito` × java `Aprovado / Alta Solvência (ICSD > 1.30)`
- `edge_coef_mp_c0005` `solvencia_bancaria.parecer_solvencia_comite` [general/string_mismatch]: esperado `Alta Solvência (ICSD > 1.30) — sinal positivo para a análise de crédito` × java `Aprovado / Alta Solvência (ICSD > 1.30)`
- `edge_capacidade_1` `indicadores_viabilidade.payback_descontado_anos` [general/indefinido_mismatch]: esperado `INDEFINIDO` × java `6.00`
- `edge_capacidade_1` `indicadores_viabilidade.payback_descontado_meses` [general/indefinido_mismatch]: esperado `INDEFINIDO` × java `72.00`
- `edge_capacidade_3` `indicadores_viabilidade.payback_descontado_anos` [general/indefinido_mismatch]: esperado `INDEFINIDO` × java `6.00`
- `edge_capacidade_3` `indicadores_viabilidade.payback_descontado_meses` [general/indefinido_mismatch]: esperado `INDEFINIDO` × java `72.00`
- `edge_capacidade_7` `indicadores_viabilidade.payback_descontado_anos` [general/indefinido_mismatch]: esperado `INDEFINIDO` × java `6.00`
- `edge_capacidade_7` `indicadores_viabilidade.payback_descontado_meses` [general/indefinido_mismatch]: esperado `INDEFINIDO` × java `72.00`
- `edge_capacidade_999` `indicadores_viabilidade.payback_descontado_anos` [general/indefinido_mismatch]: esperado `INDEFINIDO` × java `6.00`
- `edge_capacidade_999` `indicadores_viabilidade.payback_descontado_meses` [general/indefinido_mismatch]: esperado `INDEFINIDO` × java `72.00`
- `edge_capacidade_1001` `indicadores_viabilidade.payback_descontado_anos` [general/indefinido_mismatch]: esperado `INDEFINIDO` × java `6.00`
- `edge_capacidade_1001` `indicadores_viabilidade.payback_descontado_meses` [general/indefinido_mismatch]: esperado `INDEFINIDO` × java `72.00`
- `edge_capacidade_3333` `indicadores_viabilidade.payback_descontado_anos` [general/indefinido_mismatch]: esperado `INDEFINIDO` × java `6.00`
- `edge_capacidade_3333` `indicadores_viabilidade.payback_descontado_meses` [general/indefinido_mismatch]: esperado `INDEFINIDO` × java `72.00`
- `edge_tarifa_0665` `solvencia_bancaria.parecer_solvencia_comite` [general/string_mismatch]: esperado `Alta Solvência (ICSD > 1.30) — sinal positivo para a análise de crédito` × java `Aprovado / Alta Solvência (ICSD > 1.30)`
- `edge_aliquota_icms_0005` `solvencia_bancaria.parecer_solvencia_comite` [general/string_mismatch]: esperado `Alta Solvência (ICSD > 1.30) — sinal positivo para a análise de crédito` × java `Aprovado / Alta Solvência (ICSD > 1.30)`
- `edge_aliquota_pis_0015` `solvencia_bancaria.parecer_solvencia_comite` [general/string_mismatch]: esperado `Alta Solvência (ICSD > 1.30) — sinal positivo para a análise de crédito` × java `Aprovado / Alta Solvência (ICSD > 1.30)`
- `edge_prazos_zero` `solvencia_bancaria.parecer_solvencia_comite` [general/string_mismatch]: esperado `Alta Solvência (ICSD > 1.30) — sinal positivo para a análise de crédito` × java `Aprovado / Alta Solvência (ICSD > 1.30)`
- `edge_prazos_teto` `indicadores_viabilidade.payback_descontado_anos` [general/indefinido_mismatch]: esperado `INDEFINIDO` × java `6.00`
- `edge_prazos_teto` `indicadores_viabilidade.payback_descontado_meses` [general/indefinido_mismatch]: esperado `INDEFINIDO` × java `72.00`
- `edge_prazos_teto` `solvencia_bancaria.parecer_solvencia_comite` [general/string_mismatch]: esperado `Alta Solvência (ICSD > 1.30) — sinal positivo para a análise de crédito` × java `Aprovado / Alta Solvência (ICSD > 1.30)`
- `edge_curva_tercos` `solvencia_bancaria.parecer_solvencia_comite` [general/string_mismatch]: esperado `Alta Solvência (ICSD > 1.30) — sinal positivo para a análise de crédito` × java `Aprovado / Alta Solvência (ICSD > 1.30)`
- `sign_prejuizo_profundo` `indicadores_viabilidade.payback_descontado_anos` [general/indefinido_mismatch]: esperado `INDEFINIDO` × java `6.00`
- `sign_prejuizo_profundo` `indicadores_viabilidade.payback_descontado_meses` [general/indefinido_mismatch]: esperado `INDEFINIDO` × java `72.00`
