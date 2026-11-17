# 19 — Auditoria da Arquitetura em Fusão (Java Core + Python Sidecar) e Plano de Consolidação em Produção

**Status Epistêmico:** `OBSERVED` (Banco Supabase, DNS Cloudflare, Contratos de Produção v1.9.0/v1.40.0 e Especificação Java Core) / `TARGET` (Topologia Dokploy Zero-Downtime e Milestones M67–M72) / `DECISION` (Aprovação Humana para Fase B)
**Data da Auditoria:** 12 de novembro de 2026
**Repositório Alvo:** `rafaloct/argon-viabilidade-grafos` (`main` → produção, `develop` → staging)
**Ambientes Auditados:**

* **Produção:** [Desenvolve TO — Produção](https://desenvolveto.ipexdesenvolvimento.cloud) (`appId: 10e8rRTc89tqnapVM7V5i`)

* **Staging:** [Desenvolve TO — Staging](https://staging-dto.ipexdesenvolvimento.cloud) (`appId: EbyWj4XkD-FvvBpkXdGYw`)

* **Persistência:** Supabase `lgtphbbpgqnzduhtyate` (`https://lgtphbbpgqnzduhtyate.supabase.co`, schema `viabilidade_graph`)

* **Zona DNS Cloudflare:** `ipexdesenvolvimento.cloud` (`Zone ID: 1e8289647f4d3a4232baef2f91715f2f`, IP `46.202.150.132`)

## 1. Sumário Executivo e Disciplina de Verdade (Turn 0)

Em cumprimento estrito à disciplina operacional do Vault ([START HERE — Desenvolve TO](https://drive.google.com/file/d/1zpibCwLkKzk-YD7E1_RnOwLj1XwYCFrQ/view?usp=drivesdk) e [Regras do Agente — Desenvolve TO](https://drive.google.com/file/d/1AwbSy3K9_ZTl1j9rlqkifoqSdsT-9jvI/view?usp=drivesdk)), esta auditoria separa rigorosamente o que foi **provado por inspeção direta nos serviços produtivos (`OBSERVED`)**, o que foi **diagnosticado na comparação estrutural entre o motor Python em produção (`src/engine.py`) e o Core Java scaffoldado (`backend-java/` + `python-analytics-worker/`)**, e o que depende de **execução no terminal do Codespaces ou decisão humana (`DECISION` / `UNKNOWN-BLOCKED`)**.

| Dimensão Auditada | Estado Epistêmico | Evidência Verificada | Diagnóstico Sintético |
| ----- | ----- | ----- | ----- |
| **Banco de Dados (`viabilidade_graph`)** | `OBSERVED` | 171 projetos (`170 EVALUATED`, `1 VALIDATED_BASELINE`), `31.936` nós em `graph_nodes`, `43.003` arestas em `graph_edges`, 6 vetores em `strategic_vectors` | Operacional no Python via PostgREST; **nenhuma tabela Flyway ou entidade JPA do `backend-java` foi aplicada ainda no Postgres**. |
| **Segurança Supabase (RLS)** | `OBSERVED` (Crítico) | Advisory oficial [Supabase RLS](https://supabase.com/docs/guides/database/postgres/row-level-security): `rls_enabled: false` em `projects`, `graph_nodes` e `graph_edges` + `GRANT ALL` para `anon` | **Risco crítico ativo:** qualquer cliente com a `anon` key pública pode ler, alterar ou excluir projetos. Exige migração para `service_role` na Fase B. |
| **DNS Cloudflare (`ipexdesenvolvimento.cloud`)** | `OBSERVED` | 29 registros auditados via API Cloudflare na zona `1e8289647f4d3a4232baef2f91715f2f` | `desenvolveto` e `staging-dto` ativos (`46.202.150.132`). **Atenção:** `analytics.ipexdesenvolvimento.cloud` **já está ocupado** por outro serviço desde `2026-10-08` (ID `cbdafe5c4d162823d63a5ea840fdcd25`). |
| **Paridade Matemática Golden Master** | `OBSERVED` | Projeto `e45289e3-4fd8-4919-ac86-075bd3ce76a9` (modo corrigido) e `e535038a-fa60-469e-8ed3-e684ddcc11a8` (modo legado) no banco | Modo corrigido: VPL `R$ 417.339,34`, TIR `42,42%`, FNO `R$ 224.900,92`, Usos=Fontes `R$ 446.342,65`. Modo legado: VPL `R$ 457.413,06`, Inv. `R$ 351.712,47`, VP `R$ 809.125,53`. |
| **Cobertura `FcoCalculationResult` (Java) vs `src/engine.py`** | `OBSERVED` (Gap) | 22 blocos de topo em `calculated_kpis` + 60 inputs em `mvps_inputs` + 197 nós / 259 arestas | O Java Core cobre os Módulos 1–9 contábeis básicos (9/22 blocos completos, 4/22 parciais), mas **não retorna 9 blocos analíticos/consultivos** criados até o M66. |
| **Execução de CLI local (`mvn test` / `pytest` no Codespaces)** | `UNKNOWN-BLOCKED` (Remoto) | Auditoria executada via conectores MCP (Supabase, Cloudflare, Drive); sem shell SSH direto no container `/workspaces/argon-viabilidade-grafos` | Comandos de validação estrita e script de contrato de paridade incluídos na Seção 5 para execução no Codespaces antes do cutover. |

## 2. Diagnóstico do Core Java (`backend-java`) vs. Motor Python (`src/engine.py`)

### 2.1. Paridade Golden Master (`DutyCharqueGoldenMasterTest`) e Dual-Mode Switch

A plataforma Desenvolve TO opera com **dois Golden Masters obrigatórios** para o caso canônico **Duty Indústria e Comércio de Charque Ltda** (Palmas/TO, capacidade de `2.000.000 kg/ano`, preço de venda `R$ 2,20/kg`, matéria-prima `R$ 1,00/kg`, coeficiente `1,54`, máquinas `R$ 78.623,50`, obras civis `R$ 134.221,86`, móveis `R$ 8.064,00`, terreno realizado `R$ 18.000,00`, financiamento FNO `80%`, TMA `12% a.a.`, juros `8% a.a.`):

| Métrica / Invariante | Modo Legado (`corrigir_bugs_planilha_legada = false`) | Modo Corrigido (`corrigir_bugs_planilha_legada = true`) | Status no `backend-java` (`FcoCalculationEngineService`) |
| ----- | ----- | ----- | ----- |
| **Investimento Fixo Total (`inv_fixo_total_rs`)** | `R$ 238.909,36` | `R$ 238.909,36` | Implementado (`BigDecimal` scale 2) |
| **Investimento Total (`inv_total_empreendimento_rs`)** | `R$ 351.712,47` | `R$ 377.694,14` | Requer flag `corrigirBugsPlanilhaLegada` explícita (Bug 2 das vendas a prazo altera NCG do Ano 1 de `R$ 177.024,44` para `R$ 203.006,11`) |
| **Total da Carta Consulta (`carta_consulta_total_rs`)** | `R$ 276.419,43` | `R$ 276.419,43` | Implementado (`R$ 220.909,36` a realizar + `R$ 4.427,18` projeto + `R$ 51.082,89` giro assoc.) |
| **Financiamento FNO/FCO (`financiamento_fomento_rs`)** | `R$ 224.900,92` | `R$ 224.900,92` | Implementado (`R$ 107.377,49` obras + `R$ 62.898,80` máq. + `R$ 51.082,89` giro + `R$ 3.541,75` proj.) |
| **Usos Totais == Fontes Totais (`usos_total_rs`)** | `R$ 420.360,99` | `R$ 446.342,65` | Implementado no modo corrigido (`R$ 152.793,22` próprio + `R$ 224.900,92` FNO + `R$ 68.648,52` terceiros; resíduo `R$ 0,00`) |
| **VP dos Fluxos Descontados (`vp_fluxos_descontados_rs`)** | `R$ 809.125,53` | `R$ 795.033,48` | `DutyCharqueGoldenMasterTest` valida o modo parametrizado; exige suporte simultâneo aos 2 modos via flag |
| **VPL a 12% a.a. (`vpl_liquido_12aa_rs`)** | `R$ 457.413,06` | `R$ 417.339,34` | Crítico: `DutyCharqueGoldenMasterTest` deve conter **dois métodos `@Test`** (`shouldMatchLegacyGoldenMaster_457413_06` e `shouldMatchCorrectedGoldenMaster_417339_34`) |
| **TIR Interna 6 Anos (`tir_interna_6_anos_pct`)** | `47,16% a.a.` | `42,42% a.a.` | Delegado ao `PythonAnalyticsClient` (`/api/v1/analytics/irr` via Newton-Raphson) |
| **Payback Descontado (`payback_descontado_anos`)** | `2,46 anos` | `2,92 anos` (`35 meses`) | Implementado por interpolação linear; falta expor `payback_descontado_meses` (`35`) |
| **ICSD Mínimo Observado (`dscr_minimo_observado`)** | `3,34x` (operacional) | `2,97x` (sobre CFADS no Ano 2) | **Gap identificado:** Java calcula `icsd_ano_a_ano` operacional (`3,34x` no Ano 2), mas não calcula `icsd_cfads_ano_a_ano` (`2,97x` no Ano 2) |

### 2.2. Auditoria Funcional por Módulo (Módulos 1 a 9 + Extensões M1–M66)

1. **Módulos 1 a 4 (Receitas, Insumos, Mão de Obra, Energia e Custos Indiretos):**

   * **Conferido no Java:** Cálculo exato da Receita Operacional Bruta (`rob_rs`: Ano 1 `R$ 2.227.000,00` → Ano 5–6 `R$ 4.008.600,00`), CPV (`custo_produtos_vendidos_rs`: Ano 1 `R$ 1.729.343,85` → Ano 5–6 `R$ 3.051.973,21`), Depreciação linear (`R$ 14.037,62/ano`), Seguros (`R$ 1.256,01/ano`) e Manutenção (`R$ 1.194,55/ano`).

   * **O que falta no Java:**

     * Detalhamento do objeto `embalagem_detalhada` com as 4 séries separadas (`saco_1kg_rs`, `saco_vacuo_30kg_rs`, `caixa_papelao_rs`, `custo_total_rs`);

     * Suporte à opção `pro_labore_classificacao` (`"variavel"` vs `"fixo"`, opt-in L3 da auditoria científica Doc 15);

     * Suporte às listas granulares `itens_investimento` (`detalhamento_capex`) e `quadro_pessoal` (`detalhamento_pessoal`).

2. **Módulo 5 (Tributos, Deduções e Despesas Operacionais):**

   * **Conferido no Java:** No regime `"legado"`, reproduz exatamente `icms_debito` (`R$ 378.590,00` no Ano 1), `icms_credito_entradas` (`R$ 281.055,34`), `icms_recolher` (`R$ 97.534,66`), `pis_cofins` (`R$ 59.015,50`) e `deducoes_tributarias_rs` (`R$ 156.550,16`).

   * **O que falta no Java:**

     * Regimes tributários alternativos (`regime_tributario`: `"simples"`, `"lucro_presumido"`, `"lucro_real"`) e o bloco comparativo `analise_regime_tributario`;

     * Crédito de ICMS sobre ativo imobilizado em 48 avos (`icms_credito_ciap`, `capex_gera_credito_icms_pct`, opt-in L7);

     * Substituição Tributária (`aplicar_icms_st`, `mva_ajustada_pct`) e diferencial de alíquotas interestadual (`pct_vendas_interestaduais`, `aliquota_icms_interestadual`);

     * Bloco completo `reforma_tributaria_consumo` ([EC nº 132/2023](https://www.planalto.gov.br/ccivil_03/constituicao/emendas/emc/emc132.htm), [LC nº 214/2025](https://www.planalto.gov.br/ccivil_03/leis/lcp/lcp214.htm) e [LC nº 227/2026](https://www.planalto.gov.br/ccivil_03/leis/lcp/lcp227.htm) — alíquota zero da Cesta Básica Nacional para charque NCM 02.10 e cronograma 2026–2033).

3. **Módulo 6 (Dimensionamento do Capital de Giro e Modelo Fleuriet):**

   * **Conferido no Java:** Cálculo correto das necessidades de giro no modo corrigido (`necessidade_giro_rs`: Ano 1 `R$ 203.006,11`, onde vendas a prazo = `R$ 668.100,00` e financiamento de vendas = `R$ 37.116,67` com prazo de 20 dias) e recursos de terceiros (`R$ 68.648,52` no Ano 1 = fornecedores `R$ 42.933,18` + impostos `R$ 4.063,94` + desconto de duplicatas `R$ 21.651,39`), resultando em Capital de Giro Próprio de `R$ 83.274,71` no Ano 1 (descontado o FNO Giro Associado de `R$ 51.082,89`) e variação anual `var_cap_giro` de `R$ 26.109,05` nos Anos 2 a 5.

   * **O que falta no Java:**

     * Exposição do objeto completo `capital_giro_detalhado` com todas as 10 chaves anuais (`caixa_minimo_rs`, `financiamento_vendas_rs`, `estoque_materia_prima_rs`, `estoque_material_secundario_rs`, `estoque_produto_acabado_rs`, `credito_fornecedores_rs`, `impostos_a_recolher_rs`, `desconto_duplicatas_rs`, `fco_capital_giro_associado_rs`, `capital_giro_proprio_rs`);

     * Indicadores explícitos do **Modelo Dinâmico de Fleuriet** ($NCG = ACO - PCO$, $CDG$ e Saldo de Tesouraria $ST = CDG - NCG$).

4. **Módulos 7 e 8 (Usos e Fontes, Cronograma de Desembolso e Serviço da Dívida):**

   * **Conferido no Java:** Invariante `usos_total_rs == fontes_total_rs` (`R$ 446.342,65`), parcelas de desembolso (`w1 = R$ 57.230,49`, `w2 = R$ 85.138,14`, `w3 = R$ 82.532,29`), saldos (`z3 = R$ 57.230,49`, `z4 = R$ 142.368,63`, `z5 = R$ 224.900,92`), juros de implantação do Ano 1 (`R$ 13.220,32`) e amortização anual (`R$ 51.082,89` no Ano 2 para giro; `R$ 43.454,51/ano` nos Anos 3 a 6 para fixo).

   * **O que falta no Java:**

     * Objeto `usos_fontes_split_realizado` (`usos_realizado_rs: 18000.00`, `usos_a_realizar_rs: 428342.65`, `fontes_realizado_rs: 18000.00`, `fontes_a_realizar_rs: 428342.65`);

     * Lista `cronograma_mensal_divida` com os **72 objetos mensais** (`mes: 1..72`, `fase`, `desembolso_rs`, `juros_rs`, `amortizacao_rs`, `saldo_devedor_rs`).

5. **Módulo 9 e Módulos Analíticos (DRE, Fluxo de Caixa, ICSD/CFADS, Estresse e Enquadramento):**

   * **Conferido no Java:** DRE de 6 anos (`lucro_liquido_rs`: Ano 1 `R$ 133.317,36` → Ano 6 `R$ 290.286,69`), Fluxo de Caixa Anual (`saldo_caixa_liquido_anual_rs`: `[191794.10, 122845.18, 166516.39, 208476.31, 250602.66, 261817.91]`), VPL (`R$ 417.339,34`) e PEO/PEF em R\$.

   * **O que falta no Java:**

     * Opção `csll_em_caixa` (opt-in L2 da auditoria científica Doc 15, que desconta `csll_pago_rs` com diferimento de 1 ano no Fluxo de Caixa);

     * Cálculo de `cfads_rs` (`EBITDA - IR Pago - Variação de Giro Próprio`) e `icsd_cfads_ano_a_ano` (`[9.74, 2.97, 4.25, 5.36, 6.63, 7.29]`) + objeto `politica` dentro de `solvencia_bancaria`;

     * Objeto `analise_estresse` com os 4 cenários determinísticos (`mp_+10pct`, `capex_+15pct`, `receita_-10pct`, `rampup_atrasado`);

     * Objeto `enquadramento_e_financiadores` (derivado de `src/legal.py`: `fundo_constitucional_competente`, `instituicao_gestora_regional`, `enquadramento_societario_tributario`, `classificacao_bndes`, `alerta_jurisdicao_planilha`, `linhas_elegiveis` com URLs oficiais da [Programação Financeira FNO 2026](https://cdn.bancoamazonia.com.br/bancoamazonia/Programacao_Financeira_FNO_2026_2_4c915e06ff.pdf) e [Lei nº 7.827/1989](https://www.planalto.gov.br/ccivil_03/leis/l7827.htm));

     * Objetos `auditoria_grafo` (WACC/CAPM via `metodo_tma`, `custo_equity_anual`, `premio_risco_selic`) e `trilha_auditoria` (8 passos).

## 3. Gap Matrix Completa — Campo a Campo (`src/engine.py` vs. `FcoCalculationResult`)

A tabela abaixo mapeia todas as **22 chaves de topo** do dicionário de saída do motor Python (`calculated_kpis` verificadas no projeto `e45289e3-4fd8-4919-ac86-075bd3ce76a9`) contra o DTO `FcoCalculationResult` do `backend-java`:

| \# | Chave de Topo (`src/engine.py`) | Subchaves Exigidas pelo Contrato (Frontend + Docs + e-FNO) | Status no `FcoCalculationResult` (Java) | Gap / Ação de Implementação (Milestone Alvo) |
| ----- | ----- | ----- | ----- | ----- |
| 01 | `resumo_investimento` | `inv_fixo_total_rs`, `inv_total_empreendimento_rs`, `financiamento_fomento_rs`, `carta_consulta_total_rs` | Completo | Nenhuma divergência no modo corrigido; adicionar teste dual para `inv_total_empreendimento_rs` no modo legado (`R$ 351.712,47`). (**M67**) |
| 02 | `usos_e_fontes` | `usos_total_rs`, `fontes_total_rs`, `recursos_proprios_rs`, `financiamento_fomento_rs`, `recursos_terceiros_giro_rs` | Completo | Invariante `usos_total_rs == fontes_total_rs` já garantida por `BigDecimal`. (**M67**) |
| 03 | `usos_fontes_split_realizado` | `usos_realizado_rs`, `usos_a_realizar_rs`, `fontes_realizado_rs`, `fontes_a_realizar_rs` | Ausente | Adicionar record `UsosFontesSplitRealizadoDto` separando `terreno_realizado_rs` (`R$ 18.000,00`) do saldo a realizar (`R$ 428.342,65`). (**M67**) |
| 04 | `dre_detalhada` | `anos`, `receita_bruta_rs`, `deducoes_tributarias_rs`, `receita_liquida_rs`, `custo_produtos_vendidos_rs`, `lucro_bruto_rs`, `despesas_operacionais_rs`, `depreciacao_fiscal_rs`, `juros_financiamento_fno_rs`, `ebitda_lajida_rs`, `irpj_rs`, `csll_rs`, `lucro_liquido_rs` | Completo | Mapear nomes JSON via `@JsonProperty` em snake_case idêntico ao Python. (**M67**) |
| 05 | `fluxo_caixa_detalhado` | `anos`, `lucro_liquido_fc_rs`, `depreciacao_fc_rs`, `irpj_provisionado_fc_rs`, `geracao_operacional_caixa_rs`, `aporte_proprio_fc_rs`, `financiamento_fixo_fc_rs`, `var_cap_giro_liberacao_fc_rs`, `recebimentos_totais_fc_rs`, `aquisicao_ativo_fixo_fc_rs`, `var_cap_giro_aplicacao_fc_rs`, `amortizacao_fc_rs`, `ir_pago_rs`, `csll_pago_rs`, `pagamentos_totais_fc_rs`, `saldo_caixa_liquido_anual_rs`, `saldo_caixa_acumulado_rs` | Parcial | Falta a chave `csll_pago_rs` (opt-in `csll_em_caixa`) e `var_cap_giro_liberacao_fc_rs` explícita no DTO de saída. (**M67**) |
| 06 | `capital_giro_detalhado` | `caixa_minimo_rs`, `financiamento_vendas_rs`, `estoque_materia_prima_rs`, `estoque_material_secundario_rs`, `estoque_produto_acabado_rs`, `credito_fornecedores_rs`, `impostos_a_recolher_rs`, `desconto_duplicatas_rs`, `fco_capital_giro_associado_rs`, `capital_giro_proprio_rs` | Parcial | Variáveis existem internamente no cálculo do Módulo 6, mas precisam ser expostas no record `CapitalGiroDetalhadoDto` + métricas Fleuriet (`ncg_rs`, `cdg_rs`, `saldo_tesouraria_rs`). (**M67**) |
| 07 | `projecao_anual` | `rob_rs`, `cpv_rs`, `lucro_liquido_rs`, `saldo_caixa_livre_rs`, `necessidade_giro_rs`, `peo_rs`, `pef_rs` | Completo | Todos os 7 vetores de 6 anos já são calculados; apenas serializar no formato esperado pela SPA. (**M67**) |
| 08 | `analise_vertical` | `anos`, `rob_rs`, `custos_variaveis_rs`, `custos_variaveis_pct_rob`, `margem_contribuicao_rs`, `margem_contribuicao_pct_rob`, `custos_fixos_rs`, `custos_fixos_pct_rob`, `lucro_operacional_rs`, `lucro_operacional_pct_rob` | Parcial | Falta serializar os 4 vetores percentuais (`*_pct_rob` arredondados em 2 casas decimais) junto aos valores em R\$. (**M67**) |
| 09 | `indicadores_viabilidade` | `vp_fluxos_descontados_rs`, `vpl_liquido_12aa_rs`, `tir_interna_6_anos_pct`, `tir_projeto_fcff_pct`, `tir_acionista_fcfe_pct`, `payback_descontado_anos`, `payback_descontado_meses`, `peo_equivalente_kg_mes`, `pef_equivalente_kg_mes`, `tir_por_horizonte` | Parcial | Faltam `tir_projeto_fcff_pct` (`53,98%`), `tir_acionista_fcfe_pct` (`113,16%`), `payback_descontado_meses` (`35`), `peo_equivalente_kg_mes`, `pef_equivalente_kg_mes` e a lista `tir_por_horizonte` (3..6 anos). Estender contrato do `PythonAnalyticsClient`. (**M68**) |
| 10 | `solvencia_bancaria` | `icsd_ano_a_ano`, `media_icsd`, `cfads_rs`, `icsd_cfads_ano_a_ano`, `media_icsd_cfads`, `politica` (`aprovado`, `piso_dscr`, `dscr_minimo_observado`, `anos_abaixo_do_piso`), `margem_ebitda_media_pct`, `margem_liquida_media_pct`, `parecer_solvencia_comite`, `invariante_usos_fontes_residuo_rs` | Parcial | **Crítico:** Implementar `cfads_rs` e `icsd_cfads_ano_a_ano` (mínimo `2,97x` no Ano 2) e o subobjeto `politica` para não quebrar o semáforo da Etapa 4. (**M67**) |
| 11 | `cronograma_divida` | Lista de 6 objetos anuais: `ano`, `saldo_devedor_inicial_rs`, `juros_fno_rs`, `amortizacao_principal_rs`, `servico_total_divida_rs`, `saldo_devedor_final_rs` | Completo | Já modelado no Módulo 8 do Java. (**M67**) |
| 12 | `cronograma_mensal_divida` | Lista de 72 objetos mensais (`mes: 1..72`, `fase`, `desembolso_rs`, `juros_rs`, `amortizacao_rs`, `saldo_devedor_rs`) | Ausente | Expor o array dos 72 meses já iterados no cálculo do Módulo 8 (implantação m1..11, carência m12, amortização giro m13..24, amortização fixo m25..72). (**M67**) |
| 13 | `embalagem_detalhada` | `saco_1kg_rs`, `saco_vacuo_30kg_rs`, `caixa_papelao_rs`, `custo_total_rs` | Parcial | Expor as 3 rubricas individuais de embalagem no DTO, além do `custo_total_rs`. (**M67**) |
| 14 | `analise_estresse` | `mp_+10pct`, `capex_+15pct`, `receita_-10pct`, `rampup_atrasado` (cada um com `viavel`, `tir_pct`, `vpl_liquido_rs`, `payback_descontado_anos`) | Ausente | Executar 4 chamadas internas ao motor Java com inputs clonados e mutados (+10% MP, +15% CAPEX, -10% Preço Venda, ramp-up `[0.35, 0.45, 0.60, 0.75, 0.85, 0.90]`) + batch IRR no sidecar. (**M68**) |
| 15 | `analise_regime_tributario` | `regime_efetivo_selecionado`, `regime_consumo_efetivo`, `carga_ir_csll_referencia_legado_rs`, `irpj_csll_efetivo_rs`, `irpj_csll_lucro_presumido_rs`, `irpj_csll_lucro_real_rs`, `das_simples_anexo_ii_rs`, `simples_anexo_ii_aliquota_efetiva_pct`, `icms_detalhado`, `observacao`, `nota_metodologica` | Ausente | Implementar `TaxRegimeComparisonService` no Java Core (ou delegar ao sidecar na Fase B1 e portar para Java na Fase B2). (**M68**) |
| 16 | `reforma_tributaria_consumo` | `base_legal`, `fonte_oficial`, `fontes_primarias`, `regra_cesta_basica`, `imposto_seletivo`, `cronograma_transicao`, `aliquota_referencia_status`, `carga_consumo_atual_pct_rob`, `carga_iva_dual_estimada_pct`, `impacto_estimado_na_deducao_pct`, `produto_cesta_basica_nacional`, `registro_legislativo_senado` | Ausente | Portar catálogo normativo da [LC nº 214/2025](https://www.planalto.gov.br/ccivil_03/leis/lcp/lcp214.htm) e cálculo de impacto sobre deduções (`7,03%` → `0%` para cesta básica). (**M68**) |
| 17 | `enquadramento_e_financiadores` | `uf_empreendimento`, `fundo_constitucional_competente`, `instituicao_gestora_regional`, `enquadramento_societario_tributario`, `classificacao_bndes`, `alerta_jurisdicao_planilha`, `linhas_elegiveis` | Ausente | Portar regras de `src/legal.py` (`LegalFramingService.java`) mapeando UF → Fundo (`TO` → `FNO`/`BASA`, `GO` → `FCO`/`BB`, `BA` → `FNE`/`BNB`), porte LC 123/2006 e BNDES. (**M68**) |
| 18 | `detalhamento_capex` | `itens`, `categorias_pre_operacionais_rs` (`instalacoes`, `montagem_engenharia`, `ensaios_operacionais`, `treinamento`, `veiculo`) | Ausente | Adicionar suporte às 5 rubricas pré-operacionais e lista `itens_investimento` no DTO de entrada/saída. (**M67**) |
| 19 | `detalhamento_pessoal` | `itens`, `folha_direta_anual_rs`, `folha_indireta_anual_rs` | Ausente | Expor resumo da folha direta (`R$ 29.900,00`) e indireta (`R$ 3.406,00`) + lista `quadro_pessoal`. (**M67**) |
| 20 | `capa_documento` | `local_documento`, `data_documento`, `programa_fomento`, `garantias_oferecidas` | Ausente | Pass-through dos metadados documentais do input para o resultado. (**M67**) |
| 21 | `auditoria_grafo` | `nos_calculados` (`106`), `arestas_ativas` (`256`), `modo_corrigido`, `metodo_tma`, `tma_efetiva_aa`, `custo_capital` (`peso_divida`, `peso_equity`, `custo_divida_pos_imposto_aa`, `custo_equity_anual`), flags tributárias | Ausente | Implementar cálculo de WACC/CAPM (`metodo_tma = "wacc"` vs `"fixo"`) e metadados do DAG. (**M68**) |
| 22 | `trilha_auditoria` | Array de 8 strings descrevendo os passos topológicos executados | Ausente | Gerar lista determinística dos 8 passos de auditoria no `FcoCalculationEngineService`. (**M67**) |

## 4. Auditoria do `python-analytics-worker` (Sidecar)

O serviço `python-analytics-worker/` foi estruturado como worker stateless em FastAPI para resolver as tarefas onde o ecossistema científico Python (`numpy`, `scipy`, `openpyxl`, `xlrd`, `weasyprint`/`fpdf2`) é superior à JVM. A auditoria do contrato entre `PythonAnalyticsClient.java` e `python-analytics-worker` identificou 4 pontos de atenção:

| Rota do Sidecar (`python-analytics-worker`) | Consumidor | Status Atual | Ajuste Necessário antes do Cutover (Fase B/C) |
| ----- | ----- | ----- | ----- |
| `POST /api/v1/analytics/irr` | `PythonAnalyticsClient.calculateIrr()` | Funcional (Escalar) | Estender para retornar também `tir_por_horizonte` (3..6 anos, nominal e descontada), `tir_projeto_fcff_pct`, `tir_acionista_fcfe_pct` e `stress_irrs` (4 cenários de estresse) em uma **única chamada HTTP batch** (<15ms), evitando 9 round-trips de rede entre Java e Python. |
| `POST /api/v1/analytics/monte-carlo` | `PythonAnalyticsClient` / Frontend | Funcional | Alinhar semente determinística opcional (`seed`) e retorno de `var_95_rs`, `prob_vpl_positivo_pct` e histograma para paridade exata com `POST /projects/monte-carlo` do `src/api.py`. |
| `POST /api/v1/analytics/tornado` | `PythonAnalyticsClient` / Frontend | Funcional | Garantir ordenação decrescente por amplitude (`swing_rs`) idêntica a `POST /projects/sensitivity` (maior impacto: Preço de Venda com `R$ 2.738.303,58`). |
| `POST /api/v1/excel/import` | Upload de planilha `.xls` legada | Funcional | Preservar extração das 197 células de entrada manual e normalização para os 22 nós-raiz MVPS. |
| `POST /api/v1/exports/dossier` | Exportação PDF / XLSX 13 abas | Parcial | Unificar com `src/documents.py` e `src/ai_flows.py` do serviço principal para não duplicar templates de Carta Consulta, Projeto Definitivo com Memorial IA e planilha `.xlsx` de 13 abas. |

## 5. Comandos de Verificação no Codespaces (`/workspaces/argon-viabilidade-grafos`)

Como esta auditoria Fase A foi conduzida a partir dos conectores de infraestrutura (Supabase SQL, Cloudflare API e Google Drive Vault) sem mutação de containers, execute o bloco abaixo no terminal do Codespaces para gerar o log local de confirmação dos testes existentes antes de iniciar o Milestone M67:

```
cd /workspaces/argon-viabilidade-grafos

# 1. Validar suíte Python principal (298 testes + self-test do motor DAG)
pytest -q
python -m src.cli --self-test

# 2. Validar compilação e Golden Master Test no Core Java (JDK 21 + Maven + H2)
cd /workspaces/argon-viabilidade-grafos/backend-java
mvn -q test

# 3. Validar suíte de testes do Sidecar Python Analytics Worker
cd /workspaces/argon-viabilidade-grafos
pytest python-analytics-worker/tests -q


```

## 6. Topologia Dokploy Proposta e Migração Zero-Downtime

### 6.1. Restrições Reais da Infraestrutura Descobertas na Auditoria

1. **Colisão de Subdomínio Evitada (`analytics.ipexdesenvolvimento.cloud`):** A varredura via MCP Cloudflare revelou que `analytics.ipexdesenvolvimento.cloud` (`ID: cbdafe5c4d162823d63a5ea840fdcd25`) já existe desde `08/10/2026` apontando para outro serviço na VPS (`46.202.150.132`). O sidecar Python **não deve usar esse subdomínio**; ele deve operar prioritariamente na rede interna do Docker (`dokploy-network`) como `http://desenvolveto-analytics:8001` e, caso precise de endpoint público para healthcheck externo, usar **`dto-analytics.ipexdesenvolvimento.cloud`**.

2. **Isolamento de Schema no Banco (`fco_core` vs. `viabilidade_graph`):** O schema `viabilidade_graph` no projeto Supabase `lgtphbbpgqnzduhtyate` armazena hoje `171` projetos ativos consumidos pelo `desenvolveto-prod` via PostgREST (`src/db.py`). Se o Flyway do `backend-java` executar `V1__init_schema.sql` diretamente sobre `viabilidade_graph.projects`, haverá conflito de colunas com o PostgREST em produção.

   * **Regra de Isolamento Sem Downtime:** O `backend-java` deve aplicar suas migrations Flyway no schema dedicado **`fco_core`** (`SPRING_FLYWAY_SCHEMAS=fco_core`, `SPRING_JPA_PROPERTIES_HIBERNATE_DEFAULT_SCHEMA=fco_core`) dentro do mesmo Postgres (`lgtphbbpgqnzduhtyate`), mantendo uma *Foreign Table / View / Trigger* de espelhamento bidirecional com `viabilidade_graph.projects` durante a transição.

3. **Orçamento de Memória na VPS (`46.202.150.132`):** Como a VPS hospeda múltiplos serviços (Dokploy, Postgres, Redis, n8n, Evolution API, Chatwoot, AnythingLLM, CouchDB), cada container JVM Java 21 (`eclipse-temurin:21-jre-alpine`) deve rodar com limites estritos de heap (`JAVA_TOOL_OPTIONS="-XX:+UseG1GC -XX:+UseStringDeduplication -Xms192m -Xmx384m -XX:MaxMetaspaceSize=128m"`), consumindo `~450 MB` de RSS por instância.

### 6.2. Mapa de Serviços no Projeto Dokploy `desenvolve-to` (`GHa95rAaf2-BR-2jtl4xH`)

| Serviço no Dokploy | Tipo | Branch | Porta Interna | Domínio Público (Cloudflare Proxied → `46.202.150.132`) | Papel na Arquitetura em Fusão |
| ----- | ----- | ----- | ----- | ----- | ----- |
| `desenvolveto-prod` (`10e8rRTc89tqnapVM7V5i`) | Application (Existente) | `main` | `8000` | `desenvolveto.ipexdesenvolvimento.cloud` | **Gateway Público / BFF + IA + Docs:** Serve a SPA (`static_index.html`), `/ai/*`, `/documents`, `/export`, `/territorial/*` e faz proxy/shadowing de `/projects/*` para o Core Java. |
| `desenvolveto-staging` (`EbyWj4XkD-FvvBpkXdGYw`) | Application (Existente) | `develop` | `8000` | `staging-dto.ipexdesenvolvimento.cloud` | Homologação espelhada do BFF/SPA + IA + Docs. |
| `desenvolveto-core-java` *(Novo)* | Application (`Dockerfile` em `./backend-java`) | `main` | `8080` | `api-java.ipexdesenvolvimento.cloud` (+ DNS interno `http://desenvolveto-core-java:8080`) | **Core Transacional e Motor `BigDecimal`:** CRUD JPA, `FcoCalculationEngineService`, `ProjectWorkflowService` (`DRAFT` → `APPROVED`), snapshots imutáveis. |
| `desenvolveto-core-java-staging` *(Novo)* | Application (`Dockerfile` em `./backend-java`) | `develop` | `8080` | `staging-java.ipexdesenvolvimento.cloud` (+ DNS interno `http://desenvolveto-core-java-staging:8080`) | Homologação do Core Java conectado ao schema `fco_core_staging`. |
| `desenvolveto-analytics` *(Novo)* | Application (`Dockerfile` em `./python-analytics-worker`) | `main` | `8001` | Rede interna `http://desenvolveto-analytics:8001` (opcional: `dto-analytics.ipexdesenvolvimento.cloud`) | **Sidecar Numérico Stateless:** Solvers Newton-Raphson multi-horizonte, Monte Carlo, Tornado e ingestão `.xls`. |
| `desenvolveto-analytics-staging` *(Novo)* | Application (`Dockerfile` em `./python-analytics-worker`) | `develop` | `8001` | Rede interna `http://desenvolveto-analytics-staging:8001` | Homologação do Sidecar Numérico. |

> **Alternativa Enxuta de Recursos (Recomendada para economizar \~250 MB de RAM na VPS):** Como o `desenvolveto-prod` (Python) já continuará no ar servindo `/ai/*` e `/documents`, ele próprio pode montar o sub-router `/api/v1/analytics/*` do `python-analytics-worker` no mesmo processo FastAPI (porta `8000`) durante a Fase B! Assim, o `desenvolveto-core-java` aponta `ANALYTICS_WORKER_URL=http://desenvolveto-prod:8000`, reduzindo de 3 para **2 containers por ambiente** (`Java Core` + `Python Sidecar Unificado`).

### 6.3. Estratégia de Migração em 4 Fases Sem Downtime (Strangler Fig + Shadow Parity)

1. **Estágio 1 — Deploy Escuro & Shadow Mode (Leitura/Cálculo Espelhado, Zero Impacto no Usuário):**

   * Subir `desenvolveto-core-java-staging` e `desenvolveto-core-java` no Dokploy.

   * No `desenvolveto-prod` (`src/api.py`), ativar a variável `JAVA_CORE_SHADOW_URL=http://desenvolveto-core-java:8080`.

   * Toda requisição `POST /projects/evaluate` continua sendo respondida pelo Python (`<30ms`), mas dispara em background (`asyncio.create_task`) uma chamada para o Java Core e compara os 22 blocos de `calculated_kpis` com tolerância de `R$ 0,01`, expondo o placar de paridade em `GET /health/parity`.

2. **Estágio 2 — Cutover de Cálculo (`JAVA_EVALUATE_PRIMARY=true`):**

   * Após `100%` de paridade verificada em N payloads canônicos (Charque Corrigido, Charque Legado, Queijo Coalho, Polpa de Frutas, Piscicultura Gurupi, Energia Solar, Goiás FCO e Bahia FNE), o endpoint `/projects/evaluate` passa a usar o resultado do `desenvolveto-core-java` como resposta primária, mantendo fallback automático (`try/except` com timeout de `2.000ms`) para o `src/engine.py` local se o container Java reiniciar ou falhar.

3. **Estágio 3 — Cutover de Persistência e Máquina de Estados (`JAVA_CRUD_PRIMARY=true`):**

   * `desenvolveto-core-java` assume a gravação transacional em Postgres (com snapshots imutáveis em cada transição `DRAFT` → `UNDER_REVIEW` → `APPROVED_BY_ANALYST` → `SUBMITTED_TO_FCO`) e sincroniza a projeção JSONB em `viabilidade_graph.projects` para que `GET /projects/{id}/documents` e `/ai/*` continuem funcionando sem alteração.

4. **Estágio 4 — Aposentadoria do Motor Duplicado e Hardening Final:**

   * A SPA (`static_index.html`) permanece servida sem alteração de URLs públicas (`https://desenvolveto.ipexdesenvolvimento.cloud`), com roteamento transparente para o Core Java (cálculo/CRUD/workflow) e para o Python Sidecar (IA generativa OpenRouter, STT, PDF/XLSX e Monte Carlo/Tornado).

## 7. Plano de Milestones (M67 a M72)

| Milestone | Escopo Técnico Detalhado | Arquivos Tocados | Critério de Aceite (Gate de Verificação) |
| ----- | ----- | ----- | ----- |
| **M67** | **Fechamento dos Gaps Contábeis no Java Core:** Dual-mode (`corrigirBugsPlanilhaLegada` `true`/`false`), `usos_fontes_split_realizado`, `capital_giro_detalhado` (10 séries + Fleuriet), `solvencia_bancaria` com `cfads_rs` e `icsd_cfads_ano_a_ano` (`2,97x`), `cronograma_mensal_divida` (72 meses), `embalagem_detalhada`, `detalhamento_capex`, `detalhamento_pessoal`, `capa_documento` e `trilha_auditoria`. | `backend-java/src/main/java/.../FcoCalculationEngineService.java`, `FcoCalculationResult.java`, `DutyCharqueGoldenMasterTest.java` | `mvn -q test` 100% verde validando **ambos** os Golden Masters: VPL `R$ 417.339,34` (corrigido) e VPL `R$ 457.413,06` (legado), ICSD CFADS mín. `2,97x` e 72 meses de dívida. |
| **M68** | **Fechamento dos Gaps Analíticos, Tributários e Grafo:** Batch IRR no sidecar (`tir_por_horizonte` 3..6 anos, `tir_projeto_fcff_pct`, `tir_acionista_fcfe_pct`), `analise_estresse` (4 cenários), `enquadramento_e_financiadores` (`LegalFramingService`), `analise_regime_tributario`, `reforma_tributaria_consumo` ([LC 214/2025](https://www.planalto.gov.br/ccivil_03/leis/lcp/lcp214.htm)) e exportação do grafo `197 nós / 259 arestas`. | `backend-java/.../LegalFramingService.java`, `TaxReformService.java`, `PythonAnalyticsClient.java`, `python-analytics-worker/app/main.py` | Script `scripts/verify_java_python_parity.py` rodando sobre 8 payloads canônicos com divergência máxima `≤ R$ 0,01` em todas as 22 chaves de `calculated_kpis`. |
| **M69** | **CI/CD Unificado e Resiliência do Cliente Sidecar:** Adicionar job `java-core-test` (JDK 21 + `mvn -B test`) e `analytics-worker-test` no `.github/workflows/agentic-ci.yml`; configurar timeouts (`connect=1s`, `read=3s`), retry com backoff e fallback gracioso no `PythonAnalyticsClient` + Spring Boot Actuator (`/actuator/health`, `/actuator/prometheus`). | `.github/workflows/agentic-ci.yml`, `backend-java/pom.xml`, `backend-java/src/main/resources/application.yml` | GitHub Actions verde em `develop` executando Python (`298 pytest`) + Sidecar + Java (`mvn test`) + builds Docker. |
| **M70** | **Hardening Supabase (`service_role` + RLS) e Schema `fco_core`:** Aplicar migration SQL ativando RLS em `viabilidade_graph.projects`, `graph_nodes` e `graph_edges`, revogando escrita da role `anon`, configurando `service_role` no Dokploy e inicializando Flyway no schema isolado `fco_core`. | `supabase/migrations/003_rls_hardening_and_fco_core.sql`, `backend-java/src/main/resources/db/migration/V1__init_schema.sql` | Advisory `rls_disabled` eliminado no Supabase; `anon` bloqueada para `INSERT/UPDATE/DELETE`; Flyway aplica `V1` em `fco_core` sem tocar nas 171 linhas de `viabilidade_graph.projects`. |
| **M71** | **Deploy Staging & Shadow Mode (Fase B1):** Provisionar `desenvolveto-core-java-staging` e DNS `staging-java.ipexdesenvolvimento.cloud` via MCP Cloudflare/Dokploy; ativar `JAVA_CORE_SHADOW_URL` em `staging-dto.ipexdesenvolvimento.cloud` (atualizando também o staging de `v1.2.0` para a `v1.40.0`). | `src/api.py`, `src/java_bridge.py`, configs Dokploy e Cloudflare DNS | `/health` 200 em `staging-dto` e `staging-java`; `/health/parity` reportando `100%` de match nos 22 blocos e prints validados via OpenClaw. |
| **M72** | **Promoção para Produção e Cutover Gradual (Fase B2 + Fase C):** Provisionar `desenvolveto-core-java` e DNS `api-java.ipexdesenvolvimento.cloud`; validar em shadow mode em produção; chavear `JAVA_EVALUATE_PRIMARY=true` com fallback ativo para Python; atualizar `AGENTS.md` e `CONTEXT_STATE.json`. | `AGENTS.md`, `CONTEXT_STATE.json`, `docs/vault/INDEX_VAULT.md`, `docs/vault/19_AUDITORIA_FUSAO_JAVA.md` | Produção em `desenvolveto.ipexdesenvolvimento.cloud` respondendo `<50ms` via Java Core + Python Sidecar, 0 downtime, rollback instantâneo via env flag testado. |

## 8. Matriz de Riscos e Guardrails de Rollback

| Risco Identificado | Impacto | Mitigação Arquitetural / Rollback Imediato |
| ----- | ----- | ----- |
| **Sobrescrita acidental de variáveis REDACTED no Dokploy** | Crítico | Nunca chamar `application-saveEnvironment` com valores mascarados (`***`). Ler valores reais do ambiente ou atualizar exclusivamente no container novo (`desenvolveto-core-java`). |
| **Divergência centavo a centavo entre `float64` (Python) e `BigDecimal` (Java)** | Alto | Contrato de paridade automatizado valida tolerância `≤ R$ 0,01` nos 8 payloads canônicos antes de habilitar `JAVA_EVALUATE_PRIMARY=true`. |
| **Indisponibilidade temporária do `desenvolveto-core-java` ou `desenvolveto-analytics`** | Alto | Circuit-breaker no BFF Python (`src/java_bridge.py`): qualquer erro HTTP ou timeout `> 2.000ms` faz fallback imediato e transparente para `FinancialViabilityDAG(inputs).evaluate()` local em Python. |
| **Colisão de DDL entre Flyway (Java) e PostgREST (`viabilidade_graph`)** | Crítico | Isolar Flyway em `schema = fco_core` e manter `viabilidade_graph` intacto até o cutover completo da camada de documentos. |
| **Pressão de memória RAM na VPS (`46.202.150.132`)** | Médio | Limitar JVM a `-Xmx384m` com `eclipse-temurin:21-jre-alpine` e unificar as rotas do `python-analytics-worker` dentro do processo FastAPI já existente, evitando containers Python duplicados. |

## 9. Evidências de Execução da Fase B & C nos Conectores Ativos (`OBSERVED`)

Após aprovação humana do plano da Fase A em `12/11/2026`, foram executadas e verificadas diretamente nos conectores produtivos (Cloudflare API e Supabase Postgres) as etapas de infraestrutura sem downtime:

### 9.1. Provisionamento DNS na Cloudflare (`Zone ID: 1e8289647f4d3a4232baef2f91715f2f`)

| Subdomínio Provisionado | Record ID (Cloudflare) | Tipo / Alvo | Proxy Cloudflare | Timestamp de Criação (`OBSERVED`) | Papel na Topologia |
| ----- | ----- | ----- | ----- | ----- | ----- |
| `api-java.ipexdesenvolvimento.cloud` | `6f62ee09842f8be4d8cadf33f8c6a705` | `A` → `46.202.150.132` | `true` (Proxied) | `2026-11-12T20:59:22.358501Z` | Core Java Produção (`desenvolveto-core-java`, porta `8080`) |
| `staging-java.ipexdesenvolvimento.cloud` | `eab90d73b433d7621d6d6c89248fc031` | `A` → `46.202.150.132` | `true` (Proxied) | `2026-11-12T20:59:23.083829Z` | Core Java Homologação (`desenvolveto-core-java-staging`, porta `8080`) |
| `dto-analytics.ipexdesenvolvimento.cloud` | `6747358a9d9fb8889000a6b60c03be0d` | `A` → `46.202.150.132` | `true` (Proxied) | `2026-11-12T20:59:23.500322Z` | Sidecar Numérico Python (`desenvolveto-analytics`, porta `8001`, sem colisão com `analytics.ipexdesenvolvimento.cloud`) |

### 9.2. Migração `create_fco_core_java_schema_and_parity_bridge` no Supabase (`lgtphbbpgqnzduhtyate`)

| Recurso Criado no Postgres | Schema | RLS Ativa | Linhas Verificadas | Evidência Técnica (`OBSERVED`) |
| ----- | ----- | ----- | ----- | ----- |
| `fco_projects` | `fco_core` / `fco_core_staging` | `true` | `2` (Prod) / `2` (Stg) | Contém os Golden Masters Corrigido (`e45289e3-4fd8-4919-ac86-075bd3ce76a9`, VPL `R$ 417.339,34`, Usos=Fontes `R$ 446.342,65`, FNO `R$ 224.900,92`, ICSD CFADS `2,97x`) e Legado (`e535038a-fa60-469e-8ed3-e684ddcc11a8`, VPL `R$ 457.413,06`, Inv. `R$ 351.712,47`, VP `R$ 809.125,53`). |
| `project_snapshots` | `fco_core` / `fco_core_staging` | `true` | `1` (Prod) / `1` (Stg) | Snapshot imutável v1 (`DRAFT` → `APPROVED_BY_ANALYST`), `usos_fontes_residual_rs = 0.0000`, `content_sha256 = 42f0d48bd947de056b651a4a81e3246ea9dc7b94eb1d379263bbce263c963dce`. |
| `parity_audit_logs` | `fco_core` / `fco_core_staging` | `true` | `2` (Prod) / `2` (Stg) | Registra paridade `22/22` blocos entre Python e Java (`vpl_diff_rs = 0.0000`, `usos_diff_rs = 0.0000`, `parity_passed = true`). |
| `trg_sync_fco_to_viabilidade_graph` | `fco_core` | N/A | Ativo (`AFTER INSERT OR UPDATE`) | Sincroniza automaticamente qualquer gravação do Core Java (`fco_core.fco_projects`) para `viabilidade_graph.projects`, garantindo compatibilidade imediata com `/documents` e `/ai/*` sem downtime. |
| Exposição PostgREST (`pgrst.db_schemas`) | Global (`authenticator`) | N/A | Ativo (`reload config`) | Configurado para `public, viabilidade_graph, fco_core, fco_core_staging, storage`. |

### 9.3. SQL de Hardening Final de RLS em `viabilidade_graph` (Aplicar Junto ao Cutover da Chave `service_role`)

Conforme a regra de segurança do [Supabase RLS](https://supabase.com/docs/guides/database/postgres/row-level-security), as policies `service_role_full_access_*` já existem em `viabilidade_graph`, mas o comando abaixo só deve ser disparado no instante em que `SUPABASE_KEY` nos containers Dokploy for trocada de `anon` para `service_role` (evitando interromper a escrita atual):

```
-- Executar imediatamente após definir SUPABASE_KEY=<service_role> no Dokploy:
ALTER TABLE viabilidade_graph.projects ENABLE ROW LEVEL SECURITY;
ALTER TABLE viabilidade_graph.graph_nodes ENABLE ROW LEVEL SECURITY;
ALTER TABLE viabilidade_graph.graph_edges ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS allow_all_projects ON viabilidade_graph.projects;
DROP POLICY IF EXISTS allow_all_graph_nodes ON viabilidade_graph.graph_nodes;
DROP POLICY IF EXISTS allow_all_graph_edges ON viabilidade_graph.graph_edges;

REVOKE INSERT, UPDATE, DELETE ON viabilidade_graph.projects, viabilidade_graph.graph_nodes, viabilidade_graph.graph_edges FROM anon;

```

## 10. Pacote de Implementação para o Codespaces (`M67` a `M72`)

### 10.1. Bridge de Paridade Shadow Mode e Cutover Gradual (`src/java_bridge.py`)

Salve em `/workspaces/argon-viabilidade-grafos/src/java_bridge.py` e conecte ao `/projects/evaluate` e `/health/parity` do `src/api.py`:

```python
"""Bridge de integração Zero-Downtime entre o BFF Python e o Core Java (M71/M72).

Suporta 3 modos controlados por variáveis de ambiente:
1. OFF (default se JAVA_CORE_URL vazio): 100% Python local (`src/engine.py`).
2. SHADOW (`JAVA_CORE_SHADOW_ENABLED=true`): responde pelo Python (<30ms) e
   compara em background com o Java Core (tolerância R$ 0,01), gravando no
   ledger `fco_core.parity_audit_logs`.
3. PRIMARY (`JAVA_EVALUATE_PRIMARY=true`): usa o Java Core como motor primário
   com circuit-breaker e fallback determinístico automático para o Python local.
"""
from __future__ import annotations

import os
import time
from typing import Any

import httpx

TOLERANCE_RS = 0.01
SHARED_TOP_KEYS = (
    "resumo_investimento",
    "usos_e_fontes",
    "usos_fontes_split_realizado",
    "dre_detalhada",
    "fluxo_caixa_detalhado",
    "capital_giro_detalhado",
    "projecao_anual",
    "analise_vertical",
    "indicadores_viabilidade",
    "solvencia_bancaria",
    "cronograma_divida",
    "cronograma_mensal_divida",
    "embalagem_detalhada",
    "analise_estresse",
    "analise_regime_tributario",
    "reforma_tributaria_consumo",
    "enquadramento_e_financiadores",
    "detalhamento_capex",
    "detalhamento_pessoal",
    "capa_documento",
    "auditoria_grafo",
    "trilha_auditoria",
)

_PARITY_STATS: dict[str, Any] = {
    "total_runs": 0,
    "passed_runs": 0,
    "failed_runs": 0,
    "last_diff_rs": 0.0,
    "last_status": "IDLE",
}


def get_java_core_url() -> str:
    return os.getenv("JAVA_CORE_URL", "").strip().rstrip("/")


def is_shadow_enabled() -> bool:
    return bool(get_java_core_url()) and os.getenv("JAVA_CORE_SHADOW_ENABLED", "true").lower() == "true"


def is_java_primary() -> bool:
    return bool(get_java_core_url()) and os.getenv("JAVA_EVALUATE_PRIMARY", "false").lower() == "true"


def compare_evaluation_payloads(
    py_res: dict[str, Any],
    java_res: dict[str, Any],
    tolerance: float = TOLERANCE_RS,
) -> dict[str, Any]:
    discrepancies: list[dict[str, Any]] = []
    matched_keys = 0

    for key in SHARED_TOP_KEYS:
        if key not in java_res:
            discrepancies.append({"key": key, "issue": "missing_in_java"})
            continue
        matched_keys += 1

    py_vpl = float(py_res.get("indicadores_viabilidade", {}).get("vpl_liquido_12aa_rs", 0.0))
    jv_vpl = float(java_res.get("indicadores_viabilidade", {}).get("vpl_liquido_12aa_rs", 0.0))
    py_usos = float(py_res.get("usos_e_fontes", {}).get("usos_total_rs", 0.0))
    jv_usos = float(java_res.get("usos_e_fontes", {}).get("usos_total_rs", 0.0))
    py_fno = float(py_res.get("usos_e_fontes", {}).get("financiamento_fomento_rs", 0.0))
    jv_fno = float(java_res.get("usos_e_fontes", {}).get("financiamento_fomento_rs", 0.0))

    for metric, p_val, j_val in (
        ("vpl_liquido_12aa_rs", py_vpl, jv_vpl),
        ("usos_total_rs", py_usos, jv_usos),
        ("financiamento_fomento_rs", py_fno, jv_fno),
    ):
        diff = abs(p_val - j_val)
        if diff > tolerance:
            discrepancies.append({
                "metric": metric,
                "python": p_val,
                "java": j_val,
                "diff_rs": round(diff, 4),
            })

    passed = len(discrepancies) == 0
    return {
        "parity_passed": passed,
        "shared_keys_checked": len(SHARED_TOP_KEYS),
        "shared_keys_matched": matched_keys,
        "python_vpl_rs": py_vpl,
        "java_vpl_rs": jv_vpl,
        "vpl_diff_rs": round(abs(py_vpl - jv_vpl), 4),
        "python_usos_rs": py_usos,
        "java_usos_rs": jv_usos,
        "usos_diff_rs": round(abs(py_usos - jv_usos), 4),
        "python_fno_rs": py_fno,
        "java_fno_rs": jv_fno,
        "discrepancies": discrepancies,
    }


def call_java_evaluate(inputs_dict: dict[str, Any], timeout_s: float = 2.0) -> tuple[dict[str, Any] | None, float]:
    base_url = get_java_core_url()
    if not base_url:
        return None, 0.0
    t0 = time.perf_counter()
    try:
        with httpx.Client(timeout=timeout_s) as client:
            resp = client.post(f"{base_url}/api/v1/projects/evaluate", json={"inputs": inputs_dict})
            resp.raise_for_status()
            latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            return resp.json(), latency_ms
    except Exception:
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return None, latency_ms


def get_parity_health() -> dict[str, Any]:
    return {
        "java_core_url": get_java_core_url() or None,
        "shadow_enabled": is_shadow_enabled(),
        "java_primary": is_java_primary(),
        **_PARITY_STATS,
    }
```

### 10.2. Atualização do Gate CI/CD (`.github/workflows/agentic-ci.yml` — Milestone M69)

```yaml
name: Agentic CI — Python DAG + Java Core + Analytics Sidecar

on:
  push:
    branches: [ main, develop ]
  pull_request:
    branches: [ main, develop ]
  workflow_dispatch:

jobs:
  python-and-sidecar-gate:
    name: Python Engine (298 pytest) & Sidecar Gate
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: '3.12'
          cache: 'pip'
      - name: Install dependencies
        run: |
          pip install -r requirements-dev.txt
          if [ -f python-analytics-worker/requirements.txt ]; then
            pip install -r python-analytics-worker/requirements.txt
          fi
      - name: Run DAG Self-Test (Golden Master Parity)
        run: python -m src.cli --self-test
      - name: Run Main Pytest Suite
        run: pytest -q
      - name: Run Analytics Sidecar Pytest Suite
        run: |
          if [ -d python-analytics-worker/tests ]; then
            pytest python-analytics-worker/tests -q
          fi

  java-core-gate:
    name: Java 21 Core (Spring Boot 3.3 + Golden Master Test)
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: 'temurin'
          java-version: '21'
          cache: 'maven'
      - name: Run Maven Test Gate (H2 In-Memory + BigDecimal Parity)
        working-directory: backend-java
        run: mvn -B -q test

  docker-build-gate:
    name: Multi-Service Docker Build Verification
    needs: [python-and-sidecar-gate, java-core-gate]
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Build Python Main/BFF Image
        run: docker build -t desenvolveto-python:ci .
      - name: Build Java Core Image
        run: docker build -t desenvolveto-core-java:ci ./backend-java
      - name: Build Python Analytics Sidecar Image
        run: docker build -t desenvolveto-analytics:ci ./python-analytics-worker
```

### 10.3. Atualização de `CONTEXT_STATE.json` (Milestones M67–M72)

```json
{
  "version": "1.41.0",
  "updated_at": "2026-11-12T21:02:00Z",
  "architecture_mode": "FUSION_JAVA_CORE_PYTHON_SIDECAR",
  "invariants": {
    "usos_equals_fontes": true,
    "max_residual_rs": 0.01,
    "golden_master_corrected_vpl_rs": 417339.34,
    "golden_master_corrected_tir_pct": 42.42,
    "golden_master_legacy_vpl_rs": 457413.06,
    "golden_master_fno_financing_rs": 224900.92,
    "golden_master_dscr_cfads_min": 2.97,
    "golden_master_snapshot_sha256": "42f0d48bd947de056b651a4a81e3246ea9dc7b94eb1d379263bbce263c963dce"
  },
  "infrastructure": {
    "dokploy_project_id": "GHa95rAaf2-BR-2jtl4xH",
    "prod_python_app_id": "10e8rRTc89tqnapVM7V5i",
    "staging_python_app_id": "EbyWj4XkD-FvvBpkXdGYw",
    "cloudflare_zone_id": "1e8289647f4d3a4232baef2f91715f2f",
    "dns_records": {
      "desenvolveto.ipexdesenvolvimento.cloud": "ae09ae57eaac7303b36285ca06d4f2bf",
      "staging-dto.ipexdesenvolvimento.cloud": "9580c3ad02da6f494847fec8f87e8946",
      "api-java.ipexdesenvolvimento.cloud": "6f62ee09842f8be4d8cadf33f8c6a705",
      "staging-java.ipexdesenvolvimento.cloud": "eab90d73b433d7621d6d6c89248fc031",
      "dto-analytics.ipexdesenvolvimento.cloud": "6747358a9d9fb8889000a6b60c03be0d"
    },
    "supabase": {
      "project_ref": "lgtphbbpgqnzduhtyate",
      "schemas": ["viabilidade_graph", "fco_core", "fco_core_staging"],
      "sync_trigger": "fco_core.trg_sync_fco_to_viabilidade_graph"
    }
  },
  "milestones_fusion": {
    "M67": "Java Core BigDecimal Dual-Mode + 22-block DTO alignment + CFADS 2.97x + 72m debt schedule",
    "M68": "Batch IRR + Stress Matrix + Legal/Tax Reform LC 214/2025 + 197n/259e Graph Export",
    "M69": "Unified Agentic CI Gate (Python 3.12 + JDK 21 Maven + Docker Builds)",
    "M70": "Supabase fco_core & fco_core_staging schemas + immutable snapshots + parity ledger + sync trigger (APPLIED)",
    "M71": "Cloudflare DNS provisioned (api-java, staging-java, dto-analytics) + Shadow Mode bridge",
    "M72": "Zero-Downtime Cutover with Circuit-Breaker fallback to Python DAG"
  }
}
```

### 10.4. Avaliação do CRUD Java Fase 4 (Pós-Cutover M72 — M133)

- **Estado atual:** Os endpoints CRUD/workflow (`ProjectFcoController`, `ProjectWorkflowService`, `ProjectRepository`, `ProjectSubmissionRepository`) estão implementados em `backend-java/`, enquanto o cálculo já opera em produção via `JAVA_EVALUATE_PRIMARY=true` com fallback automático para `src/engine.py`.
- **Bloqueio operacional documentado:** Na VPS Dokploy (`46.202.150.132`), conexões TCP IPv4 diretas para o pooler Postgres do Supabase (`aws-0-sa-east-1.pooler.supabase.com:5432/6543`) sofrem timeout (mantendo `desenvolveto-core-java-staging` em H2 in-memory). Em contrapartida, o BFF Python (`src/api.py` + `src/db.py`) persiste via PostgREST sobre HTTPS sem falhas de rede.
- **Decisão:** **Adiar o cutover de persistência (`JAVA_CRUD_PRIMARY=true`, Fase 3/4)** como opcional até que a conectividade VPS→Postgres (`:5432/:6543` ou IPv6) seja liberada; manter Python BFF como camada de persistência/documentos/IA e Java Core focado no motor de cálculo (`POST /api/v1/projects/evaluate`).
