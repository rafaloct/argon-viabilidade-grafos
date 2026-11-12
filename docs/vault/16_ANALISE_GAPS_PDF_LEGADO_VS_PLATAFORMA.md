# 16 — Análise de Gaps: Documento Legado (PDF 50p) vs Plataforma (M29)

Auditoria estrutural do PDF "anexo 3 planilhas para apoio de elaboração a projetos
empresariais" — o artefato final que a plataforma precisa operacionalizar ponta a
ponta. O PDF é a materialização do Projeto Empresarial que o BASA/FCO aceita:
o produto da plataforma não é o simulador, é **este documento**.

## 1. Estrutura do documento legado (50 páginas)

| # | Seção legado | Conteúdo |
| :-- | :--- | :--- |
| P1 | Capa | Empreendimento, programa (FCO), município/data |
| P2 | Carta Consulta (§13) | Origem dos recursos + itens do projeto (bens e serviços + giro ≤30%) |
| P3 | §3.1.3 Investimentos fixos a realizar | **23 itens de máquinas/equipamentos** (qtd × unitário × total) |
| P4 | §3.1.4 Móveis e utensílios | **17 itens de mobiliário** (qtd × unitário × total) |
| P5-7 | §4.1–4.3 | Investimentos fixos realizados/a realizar; financiamento por item; condições FCO (carência 24m, amort 48m, 8%+TJLP; giro 12m/12m) |
| P7-8 | §4.4–4.5 | Demonstrativo mensal de desembolso (3 parcelas) + Usos e Fontes realizado/a realizar |
| P11 | §4.6 Garantias | Aval dos sócios, terreno, construção, máquinas, outras |
| P11 | §5.1 Capacidade | Linha de produtos × capacidade × ramp-up |
| P13-20 | §5.2–5.3 | Custos de produção + **memória itemizada**: MP/MS por nível, MOD/MOI **por cargo**, encargos, energia (HD/DA/HA), manutenção 0,5%, seguros %, depreciação %, embalagens **por tipo e % da produção**, transporte, outros 1% |
| P24 | §5.4 | Projeção de vendas (produto × preço × ano) |
| P25-33 | §5.5 | DRE completo + memória de ICMS débito/crédito, PIS/FINSOCIAL, CS (9,09%), IR (25%/30%) |
| P34-37 | §5.6 | NCG: 5 necessidades + 4 recursos + variação, com fórmulas explícitas |
| P38-40 | §5.7 | Fluxo de caixa + memória (auto geração, financiamentos, aporte, amortização, IR pago, Δgiro) |
| P41-43 | §V.1 | Análise vertical + margem de contribuição |
| P44-47 | §V.2 | PEO/PEF em %, R$ e **volume físico equivalente (t/mês)** |
| P48 | §V.3 | Quadro de avaliação: fluxo descontado a 12% |
| P49 | §3.1-3.2 | Payback (anos + **meses**), VAL/VPL |
| P49-50 | §3.3 | **TIR por horizonte 3/4/5/6 anos (período/anual/mensal) + TIR descontada** |

## 2. Matriz de cobertura da plataforma

| Legado | Status | Onde |
| :--- | :--- | :--- |
| Motor de cálculo completo (golden parity) | FEITO | `FinancialViabilityDAG` — VPL/TIR/payback/PEO/PEF/NCG/FC conferidos |
| Correção dos 7 bugs da planilha | FEITO | flag `corrigir_bugs_planilha_legada` |
| DRE detalhado, fluxo de caixa, cronograma de dívida | FEITO | `dre_detalhada`, `fluxo_caixa_detalhado`, `cronograma_divida` |
| Usos e Fontes | **FEITO (M32/M45)** | totais + split **realizado vs a realizar** (`usos_fontes_split_realizado`), renderizado no documento |
| Composição da NCG por componente | **FEITO (M29)** | `capital_giro_detalhado` (10 componentes) |
| TIR multi-horizonte + TIR descontada + mensal | **FEITO (M29/M45)** | `tir_por_horizonte` renderizado com 7 colunas (nominal + descontada) |
| PEO/PEF em volume físico (kg/mês) | **FEITO (M29)** | `peo_equivalente_kg_mes`, `pef_equivalente_kg_mes` |
| Payback em meses | **FEITO (M29)** | `payback_descontado_meses` |
| Carta Consulta / Projeto Definitivo | **FEITO (M45)** | 22 seções numeradas, DRE completo, cronograma anual, ICSD/DSCR, regimes, reforma — paridade HTML/PDF |
| **Orçamento discriminado de CAPEX (23+17 itens)** | **FEITO (M30)** | `itens_investimento[]` (categoria, desc, qtd, unit) com totais derivados |
| **Quadro de pessoal por cargo (MOD/MOI)** | **FEITO (M30)** | `quadro_pessoal[]` (função, qtd, salário, tipo) com MOD/MOI derivados |
| **Demonstrativo de desembolso mensal (3 parcelas ano 0)** | **FEITO (M32)** | `cronograma_mensal_divida` — 72 meses, 3 desembolsos, carência, amortização giro+fixo |
| Seção de garantias do projeto | **FEITO (M30/M47)** | `capa_documento.garantias_oferecidas` + input na UI técnica |
| Memória de ICMS débito/crédito exposta | **FEITO (M39/M45)** | `icms_credito_detalhado` (CIAP 48 avos) renderizado no documento e XLSX |
| Itens de CAPEX pré-operacionais (veículo, instalações, montagem, ensaios, treinamento) | **FEITO (M30)** | categorias com depreciação própria no pool financiável FNO |
| Embalagem por tipo/% da produção | **FEITO (M34)** | `embalagem_detalhada` — vácuo 30kg, 1kg, caixa papelão × 6 anos |
| Programa de fomento no cabeçalho (FCO/FNO), data/local | **FEITO (M30/M47)** | `capa_documento` (programa, local, data) + seletor na UI |
| Renderização do documento completo 50p equivalente | **FEITO (M41/M45)** | capa formal, sumário, 22 seções numeradas, page-breaks A4 — conteúdo completo |

## 3. Entregue neste milestone (M29)

- `tir_por_horizonte` — reproduz o quadro TIR período/anual/mensal (3-6 anos) e TIR descontada (IRR sobre fluxos descontados à TMA): 6 anos → período 27,16% vs 31,40% legado (fluxos corrigidos).
- `payback_descontado_meses` (35,0 meses no case corrigido).
- `peo_equivalente_kg_mes` / `pef_equivalente_kg_mes` — didática "equivale a vender X toneladas/mês" do legado.
- `capital_giro_detalhado` — os 10 componentes da NCG expostos para renderização.
- UI sem emojis: 50 glifos → ícones flat SVG (stroke `currentColor`, classe `.ico`).

## 4. Roadmap de operacionalização (ordem sugerida)

1. **Schema itemizado**: `itens_investimento[]` (categoria, descrição, qtd, valor unitário) e `quadro_pessoal[]` (função, qtd, salário, MO direta/indireta) — alimentam o orçamento discriminado que o banco exige e derivam os totais automaticamente (totais viram nós derivados, não inputs).
2. **Gerador documento completo**: `render_projeto_empresarial()` reproduzindo as 9 seções do legado (capa → carta consulta → orçamento itemizado → financeiro → projeções → análise), com cronograma mensal de desembolso e seção de garantias.
3. **Campos de capa**: `programa_fomento` (FCO/FNO/BNDES/Pronampe), `local_documento`, `data_documento`, `garantias_oferecidas[]`.
4. **Categorias CAPEX pré-operacionais**: veículo, instalações, montagem/engenharia, ensaios operacionais, treinamento (impacto: depreciação e % financiável por item — o legado financia 80%/20% por categoria).
5. **Breakdown de embalagem** por tipo e participação na produção.

## 5. Nota de UX

A pedido do usuário, a interface migrou de emojis para ícones flat SVG
(monocromáticos, `currentColor`, traço 2px, cantos arredondados — estilo
executivo consistente com a identidade Cerrado/institucional).

## §5 Atualização M30 — Orçamento discriminado implementado (roadmap item 1)

O motor agora aceita `itens_investimento[]` (categoria × descrição × qtd × valor unitário) e `quadro_pessoal[]` (função × qtd × salário mensal × MOD/MOI) — os totais agregados são **derivados**, cobrindo o formato das seções 1.3 e 1.4 do PDF legado (23 itens de máquinas, 17 de móveis, quadro por cargo). Categorias pré-operacionais adicionadas: `veiculo` (dep. 20%/ano), `instalacoes` (4%), `montagem_engenharia` (10%), `ensaios_operacionais` e `treinamento` (despesas — entram no investimento, sem depreciação). Capa do documento: `programa_fomento`, `local_documento`, `data_documento`, `garantias_oferecidas`. Resposta: `detalhamento_capex`, `detalhamento_pessoal`, `capa_documento`.

**Pendente:** renderização das seções no `documents.py` (item 2) e demonstrativo mensal de desembolso/carência (item 3).

## §6 Atualização M31 — Renderização das seções legadas no documento

`render_projeto_definitivo` agora cobre as seções essenciais do PDF de 50 páginas: orçamento discriminado de investimentos (1.3/1.4), quadro de pessoal por cargo (MOD/MOI), composição da NCG (2.7), PEO/PEF com equivalente kg/mês (2.8/2.9), fluxo de caixa (3.1), TIR e TIR descontada por horizonte (3.3) e garantias do projeto (4.6), com capa `programa · local · data`. Espelho correspondente no PDF texto (`_pdf_lines`). **Pendente:** demonstrativo mensal de desembolso/carência (3 parcelas ano 0 + 12×12), split Usos realizado×a realizar e breakdown de embalagem.

## §7 Atualizações M32–M35 — fechamento quase completo do roadmap

- **M32**: `cronograma_mensal_divida` (72 meses; desembolsos m1/m3/m4; juros implantação R$ 13.220,29 ≈ planilha; giro 12×, fixo 48×, taxa mensal equivalente) + `usos_fontes_split_realizado` + resumo por fase no documento.
- **M33**: orçamento discriminado na UI técnica (linhas dinâmicas, 9 categorias CAPEX, MOD/MOI).
- **M34**: `metodo_tma="wacc"` (TMA efetiva 9,21% no case; pesos sobre capital remunerado) + `solvencia_bancaria.politica` (piso DSCR 1,30, anos abaixo, aprovado) + `analise_estresse` (4 cenários adversos) + seletor TMA na UI + tabela de estresse no documento.
- **M35**: detalhamento item a item na Trilha do Produtor (passo 3); `reforma_tributaria_consumo` com fontes primárias auditadas — EC 132/2023, LC 214/2025 (Anexo I item 19, NCM 02.01–02.10, cClassTrib 200003/CST 200), **LC 227/2026** (CGIBS, altera a LC 214), matérias Senado 158930/164914 via API dados abertos, status da alíquota de referência (trava legal 26,5%, **ainda não fixada**: TCU calculou CBS 11,3% em out/2026, resolução do Senado até 15/12/2026, estimativas ~27,9–28,1%). Correção factual: VET 7/2025 **não** vetou cesta básica nem alíquota de referência.
- Extras: `embalagem_detalhada` (3 componentes × 6 anos); `_logical_view` satisfaz `orcamento_capex` com `itens_investimento` (sem pergunta redundante ao usuário).

**Pendente estrutural:** documento PDF fiel de ~50 páginas (layout/paginação do original — hoje as seções existem mas em documento autocontínuo resumido); cronograma de amortização SAC vs. regra planilha documentado; split recursos próprios realizado×a realizar refinado (hoje terreno = realizado em ambos os lados).

## §8 Atualizações M36–M42 — documento quase completo

- **M36**: conector IBGE — 139 municípios (ricos preservados, novos `ibge_apenas`, cache 24h, cobertura honesta na UI).
- **M37**: L2 `csll_em_caixa` e L3 `pro_labore_classificacao="fixo"` (opt-in).
- **M38**: `POST /projects/collect-response` — retorno da coleta WhatsApp (merge em MVPS, resposta pronta p/ n8n).
- **M39**: L7 `icms_credito_detalhado` (crédito entradas + CIAP 48 avos + saldo credor) e **XLSX com 16 abas cobrindo as 9 seções legadas**.
- **M40**: `connectors_bcb` Selic SGS-432 + `metodo_tma="selic"`.
- **M41**: documento HTML/PDF com **capa formal, sumário e numeração 1–17** — formato paginável A4 do legado.
- **M42**: UI de resultados exibe todos os blocos novos (DSCR badge, TIR FCFF/FCFE/horizonte, estresse, NCG, ICMS, dívida mensal).

**Cobertura vs. PDF 50p:** todas as 9 seções estruturais agora têm representação computável + renderizável (HTML/XLSX/PDF-texto). Pendências finas: textos narrativos/memoriais do original (redação "memória de cálculo" em prosa), paginação física idêntica, e ICMS-ST (depende de CNAE/movimentação interestadual).

## §9 Atualizações M43–M47 — auditoria e fechamento de lacunas

- **M43**: payload e-FNO v2.0 — linhas de financiamento itemizadas, emprego, condições, garantias, indicadores bancários, split e embalagem.
- **M44** (auditoria de chaves mortas): `documents.py` lia nomes de chaves inexistentes — `_fluxo_caixa_html` renderizava 100% vazio, `_ncg_html` metade vazio, `_peo_pef_html` lia bloco errado. Corrigido + testes de conteúdo (valores reais, não só títulos). `export_xlsx.py`: abas duplicadas consolidadas, split 70/30 → `pct_financiamento_fomento` real, piso ICSD 1.20x → `dscr_minimo_politica` (1.30), parecer bancário condicional a VPL>0, emoji removido.
- **M45**: Projeto Definitivo content-complete — 22 seções numeradas (DRE 12 linhas, cronograma anual, ICSD/DSCR ano a ano + política, análise de regimes, reforma tributária IVA dual, TIR 7 colunas, split realizado×a realizar), paridade HTML/PDF.
- **M46**: loop WhatsApp fechado — `missing-inputs` carrega `project_id` + snapshot + `callback_path`; novo workflow n8n inbound (Evolution → Supabase → `collect-response` → resposta).
- **M47**: UI técnica expõe `programa_fomento`, `data_documento`, `garantias_oferecidas`, `pro_labore_classificacao`, `csll_em_caixa`, `icms_credito_detalhado`; blocos de resultado Custo de Capital (WACC/TMA), Regime Tributário e Reforma Tributária. Versão sincronizada (1.24.0); fallback `_INDEX_HTML` legado reduzido a página mínima.

**Nota arquitetural:** `EquipmentItem`/`LaborRole` não são órfãos — são o contrato de `src/importer.py` (extração de listas brutas → objetos validados). Backend Java delega ao sidecar Python (`PythonAnalyticsClient`) — Python é a fonte analítica única, sem reimplementação a sincronizar.

## §10 Atualizações M48–M49 — camada narrativa e ICMS-ST

- **M48**: camada de prosa do documento legado — 21 parágrafos `narrativa` interpolando valores reais (memória Fleuriet com prazos/dias, fases da dívida 3 desembolsos/carência/12m giro/48m fixo, memória de custos 13º+60% encargos, notas VPL/PEO/TIR). HTML +17% (39,8k→46,6k chars); espelhado no `_pdf_lines`. Blocos narrativos mapeados do PDF: §4.1-4.6, §5.3-5.7, §V.2-V.3.
- **M49**: `icms_st` — camada **consultiva** opt-in de Substituição Tributária: PVPA = receita interestadual × (1+MVA); ST a recolher = PVPA × alíquota interna destino − ICMS próprio inter. Novos campos: `cnae_principal`, `pct_vendas_interestaduais`, `aplicar_icms_st`, `mva_ajustada_pct` (default 0.40), `aliquota_icms_interna_destino`, `aliquota_icms_interestadual` (4%, Res. SF 13/2012). Sem efeito em DRE/FC (golden preservado). Case charque 30% inter: ST a recolher ano 1 = R$ 132.283,80.

**Backlog fino remanescente:** deploy do workflow `desenvolveto-whatsapp-inbound.n8n.json` na instância n8n de produção (operação com credenciais); paginação física idêntica ao PDF (margens/quebras exatas — baixo valor marginal).
