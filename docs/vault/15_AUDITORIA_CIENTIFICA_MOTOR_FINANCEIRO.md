# 15 — Auditoria Científica do Motor Financeiro (M26)

Revisão metodológica do `FinancialViabilityDAG` contra a literatura de avaliação de
projetos, finanças corporativas e prática bancária de fomento, com verificação
empírica dos resultados simulados e levantamento de soluções análogas.
Milestone **M26** — *Scientific & Methodological Audit*.

## 1. Verificação empírica executada

| Verificação | Método | Resultado |
| :--- | :--- | :--- |
| TIR = raiz de VPL(r)=0 | Bisseção independente em [−0,90; +20] vs `_compute_irr` | Raiz única **0,424195** — idêntica ao Newton-Raphson (resíduo ≈ 0) |
| TIR exibida (42,42% a.a.) | `tir_interna_6_anos_pct = tir_periodo_6y × 100` | **Correta** — fluxos anuais ⇒ a raiz já é a taxa anual |
| Golden values | `python -m src.cli --self-test` | VPL R$ 417.339,34 · TIR 42,42% · payback 2,92 a · Usos≡Fontes preservados |

## 2. Conformidade com a literatura (sem ação)

| Bloco do motor | Referência | Status |
| :--- | :--- | :--- |
| NCG por ciclo operacional (caixa mínimo + clientes + estoques − fornecedores/impostos) | Fleuriet (1980); Brasil & Brasil, *RAE* 42(4) 2002; Matarazzo | ✅ Modelo dinâmico corretamente implementado |
| ICSD = (EBITDA − IR pago) / serviço da dívida; piso 1,30 | World Bank *PPP Guide*; Bodmer (*Debt Sizing*); prática 1,25–1,40 | ✅ Dentro da faixa bancária internacional |
| VPL descontado à TMA; payback descontado por interpolação | UNIDO, *Manual for the Preparation of Industrial Feasibility Studies*; Gitman | ✅ |
| Depreciação 4% obras / 10% máquinas / 10–20% móveis | IN RFB nº 1.700/2017 (vida útil fiscal) | ✅ |
| Amortização SAC/Price, carência e juros de carência | Normas FNO/BASA; Res. CMN 4.889/2021 | ✅ |
| Estrutura CAPEX→WC→DRE→FCF→VPL/TIR/payback→sensibilidade | UNIDO COMFAR III; "Plano de Negócio" Sebrae | ✅ Arquitetura isomorfa |
| Tornado ±10%/±20% com elasticidade | Prática FIDIC/lenders; World Bank | ✅ |

## 3. Correções aplicadas nesta auditoria

| # | Defeito | Correção |
| :--- | :--- | :--- |
| C1 | `tir_anual_6y` aplicava `(1+i)^(1/n)−1` sobre uma TIR **já anual**, gerando um nó fantasma de ~6% a.a. no grafo (confundiria auditoria BASA). | Identidade: `tir_anual_6y = tir_periodo_6y` + rótulo corrigido. Display 42,42% inalterado (sempre esteve certo). |
| C2 | `_compute_irr` sem guarda de sinal (fluxos unipolares retornavam taxa espúria) e sem verificação de convergência. | Guarda de sinal + cheque de resíduo de VPL + **fallback de bisseção** com varredura de sinal (múltiplas raízes de fluxos não convencionais — Hazen, 2003). |
| C3 | `sensitivity_analysis`: exceção de avaliação virava `vpl=0`, contaminando amplitude e elasticidade do Tornado. | `continue` — cenário inviável não entra no ranking. |
| C4 | Monte Carlo amostrava preço de venda e matéria-prima **independentes** — subestimava correlação positiva de commodities (repasse inflacionário). | Fator de mercado comum (±10%) × choque idiossincrático (±5%) — induz correlação positiva entre preço e MP. |

## 3b. Aprimoramentos M27 (aditivos — Golden Master preservado)

Implementados após pesquisa da Reforma Tributária (EC 132/2023 + LC 214/2025)
e das práticas de project finance:

| # | Entrega | Detalhe |
| :--- | :--- | :--- |
| A1 | **TIR do Projeto (FCFF)** `tir_projeto_fcff_pct` | Desalavancada: `[-inv_total] + [auto_geracao − Δgiro]`. Charque: 53,98% a.a. |
| A2 | **TIR do Acionista (FCFE)** `tir_acionista_fcfe_pct` | Alavancada: `[-aporte] + saldo_caixa`. Charque: 113,16% a.a. — o FNO a 8% cria alavancagem positiva massiva (separação UNIDO COMFAR). |
| A3 | **CFADS + DSCR completo** | `cfads = EBITDA − IR pago − ΔNCG` e `icsd_cfads` (média 6,04 vs 7,39 do ICSD simplificado) em `solvencia_bancaria`. |
| A4 | **Comparativo de regimes** `analise_regime_tributario` | IRPJ+CSLL: legado × Lucro Real (15%+10%>R$240k / CSLL 9%) × Lucro Presumido (presunção 8%/12%) × Simples Anexo II (DAS efetivo por faixa, fórmula oficial). Consultivo. |
| A5 | **Bloco Reforma Tributária** `reforma_tributaria_consumo` | Cronograma IBS/CBS 2026→2033 (LC 214/2025, arts. 343-348), detecção de Cesta Básica Nacional (Anexo I → alíquota zero, carnes inclusas), carga atual × IVA dual estimado, nota de não-cumulatividade plena e Imposto Seletivo. Override via input `produto_cesta_basica`. |

## 4. Limitações conhecidas (preservadas para manter o Golden Master / paridade legada)

| # | Item | Observação científica | Roadmap |
| :--- | :--- | :--- | :--- |
| L1 | ~~CSLL 9,09% e IRPJ 25%/30% efetivos~~ **RESOLVIDO (M28)** | `regime_tributario` agora aceita `lucro_real` (15%+10%>240k / CSLL 9%), `lucro_presumido` (presunção 8%/12%) e `simples_anexo_ii` (DAS unificado); `regime_consumo="iva_dual"` aplica IBS/CBS pleno (0% cesta básica). Default `"legado"` preserva o Golden Master. Sensibilidade do case charque: LP/legado VPL R$ 538,3k · TIR 47,7% vs Simples VPL R$ 326,8k · TIR 37,0% vs LP+IVA-dual VPL R$ 1,44 M · TIR 95,3%. | ✅ Implementado — parâmetros `regime_tributario`/`regime_consumo` nos inputs MVPS. |
| L2 | ~~Assimetria caixa×competência~~ **RESOLVIDO opt-in (M37)** | `csll_em_caixa=True`: CSLL desembolsa em t+1 (mesma convenção do IRPJ); VPL cai para R$ 327,5k. | ✅ |
| L3 | ~~Pró-labore variável~~ **RESOLVIDO opt-in (M37)** | `pro_labore_classificacao="fixo"`: migra R$ 28.800/ano para custos fixos no PEO/PEF (PEO ano1 622k→776k); DRE inalterada. | ✅ |
| L4 | ~~`desc_duplicatas` 70%/5d~~ **RESOLVIDO (M36-cycle)** | `pct_rob_desconto_duplicatas` (0,70) e `prazo_desconto_duplicatas_dias` (5) paramétricos; zerar remove a fonte implícita (giro próprio +R$ 21,6k). | ✅ |
| L5 | ~~TIR híbrida~~ **RESOLVIDO (M27)** | `tir_projeto_fcff_pct` (desalavancada, 53,98%) e `tir_acionista_fcfe_pct` (113,16%) separados; TIR híbrida mantida para paridade legada. | ✅ |
| L6 | ~~TMA fixa em 12% a.a.~~ **RESOLVIDO (M34)** | `metodo_tma="wacc"`: custo equity (15%) e dívida pós-IR (8%×0,66=5,28%) ponderados sobre capital remunerado → TMA efetiva 9,21%, VPL R$ 490.897. `"fixo"` preserva golden. | ✅ (Selic via conector BCB ainda pendente) |
| L7 | ~~ICMS simplificado~~ **RESOLVIDO opt-in (M39/M49)** | `icms_credito_detalhado=True`: crédito de entradas c/ `aliquota_icms_compras` + CIAP 48 avos × 4 anos + `saldo_credor_icms`; VPL 417k→429k no case. **ICMS-ST (M49)**: camada consultiva `icms_st` opt-in (PVPA = receita inter × (1+MVA); ST = PVPA × alíquota destino − ICMS próprio inter) com `cnae_principal`, `pct_vendas_interestaduais`, `mva_ajustada_pct`, alíquota inter 4% (Res. SF 13/2012); renderizado em documento/XLSX/UI (M50). | ✅ |
| L8 | ~~ICSD sem ΔNCG~~ **RESOLVIDO (M27+M34)** | CFADS com ΔNCG; `solvencia_bancaria.politica`: piso 1,30, mínimo observado 2,97, anos abaixo, `aprovado`. | ✅ |

## 5. Soluções análogas estudadas

- **UNIDO COMFAR III Expert** — padrão-ouro de avaliação industrial por computador; nossa decomposição DAG é isomorfa (módulos CAPEX→WC→DRE→FCF→indicadores). Lição: COMFAR separa explicitamente FCFF/FCFE — apoia o item L5.
- **Sebrae "Plano de Negócio" / Análise de Viabilidade** — fluxo guiado por etapas como o nosso, mas sem auditoria de fórmulas; nossa vantagem é a trilha de auditoria (K-Dense) — aprendizado já incorporado na Trilha do Produtor (M25).
- **BNDES / BASA (Carta Consulta e Projeto Definitivo)** — estrutura de anexos replicada; DSCR 1,30 alinhado à prática (L: World Bank PPP Guide recomenda análise de sensibilidade sobre o DSCR — já temos no Tornado).
- **LivePlan / Upmetrics** — referência de *progressive disclosure* e narrativa "contador → empreendedor"; valida a decisão de UX do M25.
- **Bodmer (edbodmer.com)** — DSCR como "redução percentual de caixa tolerável": DSCR 1,30 tolera queda de ~23% no CFADS — métrica que pode ser exibida ao usuário como "folga de caixa" didática.

## 6. Bibliografia

1. FLEURIET, M. *Dinâmica Financeira das Empresas Brasileiras*. Fundação Dom Cabral.
2. BRASIL, H. G.; BRASIL, H. V. "Análise dinâmica do capital de giro: o modelo Fleuriet". *RAE*, v.42 n.4, 2002.
3. HAZEN, G. B. "A New Perspective on Multiple Internal Rates of Return". *The Engineering Economist*, 48(1), 2003.
4. SIMERSKÁ, C. "Remarks on the economic criterion — the Internal Rate of Return". *PANM* 14, 2008.
5. UNIDO. *Manual for the Preparation of Industrial Feasibility Studies*. Vienna.
6. TESOURO NACIONAL. *Metodologia de Cálculo do WACC*. 2018.
7. ABNT NBR 14653-4 — Avaliações de empreendimentos (TMA).
8. BENVENHO, A. C. *Análise de risco e definição da taxa de desconto pelo FCD pela combinação do CAPM e Simulação de Monte Carlo*. IBAPE.
9. WORLD BANK. *Public-Private Partnerships Reference Guide* — seção de rácios financeiros (DSCR).
10. BODMER, E. *Project and Corporate Finance — Debt Sizing / DSCR*.
11. IN RFB nº 1.700/2017 — vidas úteis fiscais; Lei nº 7.827/1989 (fundos constitucionais); Res. CMN nº 4.889/2021.
