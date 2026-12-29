# Relatório de Paridade — Corpus Strangler Python×Java

- Gerado em: `2026-12-29T13:56:44+00:00`
- Corpus: `tests/parity/strangler_corpus.jsonl` — 5150 casos (sha256 `a880f05ed133eb21…`)
- Kinds: `{"preset": 10, "boundary_edge": 25, "sign_inversion": 10, "hypothesis_random": 4105, "jqwik_random": 1000}`
- Java: mvn — 5150/5150 casos avaliados (0 erros de motor)

## Resultado

| Métrica | Comparações | Idênticas | Paridade | Gate | Status |
|---|---|---|---|---|---|
| Financeira (centavos, 29 paths/caso) | 149350 | 109914 | 73.5949% | 100% | FAIL |
| Geral (taxas/status, 18 paths/caso) | 92700 | 75015 | 80.9223% | ≥99.99% | FAIL |

## Gate de cutover (GitHub Scientist)

- Janela sustentada: **0 dias** (mínimo 7d, alvo conservador 14d)
- Histórico: 11 runs / 0 dias verdes
- **Corte elegível: NÃO**

  - paridade financeira 73.5949% < 100% (39436 diffs)
  - paridade geral 80.9223% < 99.99% (17685 diffs)
  - janela sustentada 0d < 7d (evidência acumulada de 0 dias verdes em 11 runs)

## Taxonomia de diffs

| Classe | Ocorrências |
|---|---|
| `tie_drift` | 1517 |
| `sub_centavo_drift` | 0 |
| `centavo_drift` | 1725 |
| `material_diff` | 51858 |
| `beyond_f64_range` | 0 |
| `missing_field` | 0 |
| `indefinido_mismatch` | 46 |
| `type_mismatch` | 0 |
| `string_mismatch` | 1975 |

## Por kind

| Kind | Casos | Limpos | Diffs |
|---|---|---|---|
| `preset` | 10 | 10 | 0 |
| `boundary_edge` | 25 | 25 | 0 |
| `sign_inversion` | 10 | 9 | 1 |
| `hypothesis_random` | 4105 | 885 | 42866 |
| `jqwik_random` | 1000 | 152 | 14254 |

Total de diffs: **57121** (amostra de 200 abaixo).

- `sign_sem_fomento` `solvencia_bancaria.parecer_solvencia_comite` [general/string_mismatch]: esperado `Check_up BASA OK (comprometimento 0.0% ≤ teto 70.0%), porém abaixo do piso da política interna (ICSD 1.30x) — Em Análise de Risco pelo Comitê` × java `Em Análise de Risco pelo Comitê`
- `hypo_0000_charque_bovino` `solvencia_bancaria.parecer_solvencia_comite` [general/string_mismatch]: esperado `Check_up BASA OK (comprometimento 0.0% ≤ teto 70.0%), porém abaixo do piso da política interna (ICSD 1.00x) — Em Análise de Risco pelo Comitê` × java `Em Análise de Risco pelo Comitê`
- `hypo_0001_energia_solar_rural` `solvencia_bancaria.parecer_solvencia_comite` [general/string_mismatch]: esperado `Check_up BASA OK (comprometimento 0.0% ≤ teto 70.0%), porém abaixo do piso da política interna (ICSD 1.00x) — Em Análise de Risco pelo Comitê` × java `Em Análise de Risco pelo Comitê`
- `hypo_0002_energia_solar_rural` `analise_vertical.custos_variaveis_pct_rob[-1]` [general/material_diff]: esperado `30.09` × java `31.51`
- `hypo_0002_energia_solar_rural` `analise_vertical.lucro_operacional_pct_rob[-1]` [general/material_diff]: esperado `69.12` × java `67.70`
- `hypo_0002_energia_solar_rural` `analise_vertical.margem_contribuicao_pct_rob[-1]` [general/material_diff]: esperado `69.91` × java `68.49`
- `hypo_0002_energia_solar_rural` `capital_giro_detalhado.capital_giro_proprio_rs[-1]` [financial/material_diff]: esperado `6846222.78` × java `7463148.47`
- `hypo_0002_energia_solar_rural` `dre_detalhada.ebitda_lajida_rs[-1]` [financial/material_diff]: esperado `127982980.04` × java `125362871.76`
- `hypo_0002_energia_solar_rural` `dre_detalhada.lucro_liquido_rs[-1]` [financial/material_diff]: esperado `81090794.37` × java `79423436.07`
- `hypo_0002_energia_solar_rural` `fluxo_caixa_detalhado.pagamentos_totais_fc_rs[-1]` [financial/material_diff]: esperado `52993753.57` × java `52657929.29`
- `hypo_0002_energia_solar_rural` `fluxo_caixa_detalhado.recebimentos_totais_fc_rs[0]` [financial/material_diff]: esperado `197553547.80` × java `197688299.16`
- `hypo_0002_energia_solar_rural` `fluxo_caixa_detalhado.saldo_caixa_acumulado_rs[-1]` [financial/material_diff]: esperado `403337958.24` × java `401009640.22`
- `hypo_0002_energia_solar_rural` `indicadores_viabilidade.tir_acionista_fcfe_pct` [general/material_diff]: esperado `1610.89` × java `1591.77`
- `hypo_0002_energia_solar_rural` `indicadores_viabilidade.tir_interna_6_anos_pct` [general/material_diff]: esperado `1152.07` × java `1142.14`
- `hypo_0002_energia_solar_rural` `indicadores_viabilidade.tir_modificada_6_anos_pct` [general/material_diff]: esperado `-14.53` × java `-14.81`
- `hypo_0002_energia_solar_rural` `indicadores_viabilidade.tir_projeto_fcff_pct` [general/material_diff]: esperado `1157.22` × java `1147.26`
- `hypo_0002_energia_solar_rural` `indicadores_viabilidade.vp_fluxos_descontados_rs` [financial/material_diff]: esperado `1781582398.55` × java `1742494676.81`
- `hypo_0002_energia_solar_rural` `indicadores_viabilidade.vpl_liquido_12aa_rs` [financial/material_diff]: esperado `1765798203.42` × java `1726575730.32`
- `hypo_0002_energia_solar_rural` `projecao_anual.lucro_liquido_rs[-1]` [financial/material_diff]: esperado `81090794.37` × java `79423436.07`
- `hypo_0002_energia_solar_rural` `resumo_investimento.inv_total_empreendimento_rs` [financial/material_diff]: esperado `15784195.13` × java `15918946.49`
- `hypo_0002_energia_solar_rural` `solvencia_bancaria.media_icsd` [general/material_diff]: esperado `87.69` × java `87.10`
- `hypo_0002_energia_solar_rural` `solvencia_bancaria.media_icsd_cfads` [general/material_diff]: esperado `83.98` × java `83.22`
- `hypo_0002_energia_solar_rural` `solvencia_bancaria.parecer_solvencia_comite` [general/string_mismatch]: esperado `No pior ano, o caixa não paga a dívida (índice -30.27; mínimo 1.11). A média dos anos, de 87.69, não muda isso` × java `No pior ano, o caixa não paga a dívida (índice -30.27; mínimo 1.11). A média dos anos, de 87.10, não muda isso`
- `hypo_0002_energia_solar_rural` `usos_e_fontes.recursos_proprios_rs` [financial/material_diff]: esperado `11333446.21` × java `11468197.57`
- `hypo_0002_energia_solar_rural` `usos_e_fontes.recursos_terceiros_giro_rs` [financial/material_diff]: esperado `40460760.28` × java `40326008.92`
- `hypo_0003_queijo_coalho` `solvencia_bancaria.parecer_solvencia_comite` [general/string_mismatch]: esperado `Check_up BASA OK (comprometimento 0.0% ≤ teto 70.0%), porém abaixo do piso da política interna (ICSD 1.00x) — Em Análise de Risco pelo Comitê` × java `Em Análise de Risco pelo Comitê`
- `hypo_0004_queijo_coalho` `analise_vertical.custos_variaveis_pct_rob[-1]` [general/centavo_drift]: esperado `90.67` × java `90.69`
- `hypo_0004_queijo_coalho` `analise_vertical.lucro_operacional_pct_rob[-1]` [general/centavo_drift]: esperado `7.45` × java `7.43`
- `hypo_0004_queijo_coalho` `analise_vertical.margem_contribuicao_pct_rob[-1]` [general/centavo_drift]: esperado `9.33` × java `9.31`
- `hypo_0004_queijo_coalho` `dre_detalhada.lucro_liquido_rs[-1]` [financial/material_diff]: esperado `2453508.19` × java `2447768.92`
- `hypo_0004_queijo_coalho` `dre_detalhada.lucro_liquido_rs[0]` [financial/material_diff]: esperado `7150584.14` × java `7121735.92`
- `hypo_0004_queijo_coalho` `fluxo_caixa_detalhado.pagamentos_totais_fc_rs[-1]` [financial/material_diff]: esperado `2900670.14` × java `2890831.67`
- `hypo_0004_queijo_coalho` `fluxo_caixa_detalhado.recebimentos_totais_fc_rs[0]` [financial/material_diff]: esperado `-51770718.46` × java `-51816050.93`
- `hypo_0004_queijo_coalho` `fluxo_caixa_detalhado.saldo_caixa_acumulado_rs[-1]` [financial/material_diff]: esperado `-154389410.81` × java `-154555794.64`
- `hypo_0004_queijo_coalho` `indicadores_viabilidade.tir_modificada_6_anos_pct` [general/centavo_drift]: esperado `-12.74` × java `-12.76`
- `hypo_0004_queijo_coalho` `indicadores_viabilidade.vp_fluxos_descontados_rs` [financial/material_diff]: esperado `-154409630.93` × java `-154576039.11`
- `hypo_0004_queijo_coalho` `indicadores_viabilidade.vpl_liquido_12aa_rs` [financial/material_diff]: esperado `-92235470.51` × java `-92401878.69`
- `hypo_0004_queijo_coalho` `projecao_anual.lucro_liquido_rs[-1]` [financial/material_diff]: esperado `2453508.19` × java `2447768.92`
- `hypo_0004_queijo_coalho` `solvencia_bancaria.media_icsd` [general/material_diff]: esperado `12.24` × java `10.89`
- `hypo_0004_queijo_coalho` `solvencia_bancaria.media_icsd_cfads` [general/material_diff]: esperado `-8.49` × java `-8.98`
- `hypo_0004_queijo_coalho` `solvencia_bancaria.parecer_solvencia_comite` [general/string_mismatch]: esperado `No pior ano, o caixa não paga a dívida (índice -77.08; mínimo 1.32). A média dos anos, de 12.24, não muda isso` × java `No pior ano, o caixa não paga a dívida (índice -73.91; mínimo 1.32). A média dos anos, de 10.89, não muda isso`
- `hypo_0004_queijo_coalho` `solvencia_bancaria.politica.dscr_minimo_observado` [general/material_diff]: esperado `-77.08` × java `-73.91`
- `hypo_0005_queijo_coalho` `solvencia_bancaria.parecer_solvencia_comite` [general/string_mismatch]: esperado `Check_up BASA OK (comprometimento 0.0% ≤ teto 70.0%), porém abaixo do piso da política interna (ICSD 1.00x) — Em Análise de Risco pelo Comitê` × java `Em Análise de Risco pelo Comitê`
- `hypo_0006_queijo_coalho` `dre_detalhada.lucro_liquido_rs[-1]` [financial/material_diff]: esperado `1609192657.82` × java `1609191381.97`
- `hypo_0006_queijo_coalho` `dre_detalhada.lucro_liquido_rs[0]` [financial/material_diff]: esperado `2179817893.74` × java `2179814908.43`
- `hypo_0006_queijo_coalho` `fluxo_caixa_detalhado.pagamentos_totais_fc_rs[-1]` [financial/material_diff]: esperado `2279326116.07` × java `2279324415.00`
- `hypo_0006_queijo_coalho` `fluxo_caixa_detalhado.recebimentos_totais_fc_rs[0]` [financial/material_diff]: esperado `22837733159.81` × java `22837728468.66`
- `hypo_0006_queijo_coalho` `fluxo_caixa_detalhado.saldo_caixa_acumulado_rs[-1]` [financial/material_diff]: esperado `-14368474095.30` × java `-14368484648.68`
- `hypo_0006_queijo_coalho` `indicadores_viabilidade.vp_fluxos_descontados_rs` [financial/material_diff]: esperado `-19766944391.19` × java `-19766956735.13`
- `hypo_0006_queijo_coalho` `indicadores_viabilidade.vpl_liquido_12aa_rs` [financial/material_diff]: esperado `-39179451816.83` × java `-39179464160.76`
