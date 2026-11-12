# 18 — Aderência da Plataforma ao Plano de Trabalho do Tocantins 2045

Mapeamento formal de onde a plataforma **Desenvolve TO — Argon Viabilidade** se
associa à planilha do plano de trabalho do projeto Tocantins 2045 (consórcio
SICS + Unitins + UFT + FAPTO). Finalidade: fundamentar a narrativa institucional
perante o SICS/consórcio e orientar o roadmap de aderência contratual.

## 1. O plano de trabalho de referência

O contrato do consórcio estrutura-se em quatro bases e uma contrapartida:

| Base | Itens | Entregas contratadas | Prazos |
| :--- | :--- | :--- | :--- |
| **1. Base Diagnóstica** | 1.1–1.5 | Levantamento de estudos prévios; coleta de dados secundários; análise de demandas junto à sociedade civil organizada; seminário de especialistas (Indústria/Comércio/Serviços); estudo de experiências internacionais/federativas | ago/2022 – jan/2023 |
| **2. Base Prognóstica** | 2.1–2.3 | Cenários futuros para 2045; **Sistema de BI / sala de situação** para o desenvolvimento econômico; plano estratégico por eixos | fev/2023 – jun/2023 |
| **3. Programas Estratégicos** | 3.1–3.3 | Melhoria do ambiente institucional para competitividade sistêmica das cadeias produtivas; **Sistema de gestão de informações estratégicas (nuvem)**; **banco de dados da economia do TO na web para atração de investimentos** | jun/2023 – dez/2023 |
| **4. Contrapartida** | 5.1 | Despesas operacionais do projeto | ago/2022 – dez/2022+ |

## 2. Matriz de aderência (item a item)

| Item do plano | Entrega contratada | Papel da plataforma | Evidência em código |
| :--- | :--- | :--- | :--- |
| 1.1–1.5 Base Diagnóstica | Relatórios | **Consumidor da base** — os resultados desta etapa estão internalizados como insumo de conhecimento | `docs/vault/02` (Plano 1993 ASPLAN × TO2045), `docs/vault/09` (revisão PNDR/PROSPERAR/PROINDÚSTRIA), `src/territorial.py` (vetores, tipologias, vocações dos 139 municípios) |
| 2.1 Cenários 2045 | Relatório | **Insumo** — cenários materializados como vetores consultáveis | `viabilidade_graph.strategic_vectors` (6 vetores `TO2045_*` + baseline `TO1993_*`) |
| 2.2 Sistema de BI / sala de situação | Painel em BI | **Correspondência parcial** — camada analítica/decision-room, porém focada em *projetos* (não em indicadores macro de governo) | Painel K-Dense 14 seções, grafo DAG Cytoscape, Sensibilidade/Tornado, Monte Carlo, observatório territorial (`/territorial/*`), score de impacto |
| 2.3 Eixos de desenvolvimento | Plano estratégico | **Insumo** — eixo estratégico é atributo obrigatório de cada projeto avaliado | `vetor_tocantins_2045_code` em `MinimumViableProjectInputs`, seletor no Módulo 1 e na Trilha |
| 3.1 Competitividade sistêmica das cadeias | Relatório | **Operacionalizado** — a recomendação setorial vira produto: presets territoriais, enquadramento por setor, incentivos estaduais aplicados ao cálculo | `src/presets_to.py`, `src/opportunities.py`, `src/regional_policies.py` (PROSPERAR/PROINDÚSTRIA no `regional-policy`) |
| **3.2 Sistema de gestão de informações estratégicas (nuvem)** | Sistema em nuvem | **Espinha dorsal — correspondência direta** | FastAPI + Supabase/PostgREST + SPA servida em produção (`desenvolveto.ipexdesenvolvimento.cloud`); persistência de projetos, `graph_nodes`, `graph_edges`; API REST documentada (`/docs`, `/redoc`) |
| **3.3 Banco de dados da economia do TO na web p/ atrair investimentos** | Sistema em nuvem | **Correspondência mais direta — é o que a plataforma entrega** | Dados territoriais convertidos em *pipeline de projetos bancáveis*: dossiês FNO/BNDES/Pronampe/FINEP com checklist documental, fontes oficiais e exports (Carta Consulta, Projeto Definitivo, XLSX 13 abas, JSON e-FNO) |
| 4.x Contrapartida | Despesas operacionais | **Fora do escopo** — execução administrativa do consórcio | — |

## 3. Leitura estratégica

O plano de trabalho contrata **diagnóstico, prognóstico e infraestrutura de
informação** — mas nenhum item entrega a "última milha": transformar a
inteligência territorial em **projeto empresarial protocolável no agente
financeiro**. A Desenvolve TO é precisamente esse componente faltante:

```
Plano contratado          →   O que falta executar         →   Nossa plataforma
─────────────────────────────────────────────────────────────────────────────
1.x Diagnóstica           →   internalizar como insumo     →   vault + territorial.py
2.1/2.3 Cenários e eixos  →   materializar como atributo   →   strategic_vectors
2.2 BI/sala de situação   →   camada analítica             →   K-Dense + DAG + MC/Tornado
3.1 Cadeias produtivas    →   operacionalizar no cálculo   →   presets + regional_policies
3.2 Gestão de info (nuvem)→   sistema em operação          →   API + Supabase + SPA
3.3 Atração de investim.  →   dossiês bancáveis na web     →   documents/xlsx/e-FNO
   (lacuna do contrato)   →   projeto pronto p/ protocolo  →   Trilha + checklist + exports
```

**Tese de aderência:** a plataforma é o *braço executivo-operacional* dos itens
3.2 e 3.3. Onde o plano prometia "disponibilizar informações para atrair
investimentos", nós entregamos o investimento em si sendo preparado, avaliado
por motor determinístico auditável e protocolado junto ao Banco da Amazônia,
BNDES e demais fomentadores.

## 4. Gaps de aderência (trabalho futuro)

| Gap | Item do plano | O que faltaria |
| :--- | :--- | :--- |
| Indicadores macro de governo | 2.2 | Painel de KPIs estaduais (PIB setorial, emprego, arrecadação por município) — hoje o BI é por projeto, não por território agregado |
| Sala de situação multiusuário | 2.2/3.2 | Perfis Gestão/Operadores/Produtores com permissões (especificado em `docs/vault/14`, ainda não implementado) |
| Banco de dados público da economia | 3.3 | Camada pública de consulta (séries IBGE/SEPLAN/RAIS por município) além das vocações — hoje o banco é interno ao pipeline |
| Protocolo eletrônico real | 3.3+ | Integração e-FNO/FCO Digital/SUDECO com submissão efetiva (hoje geramos o JSON/documento, não transmitimos) |
| Seminários/sociedade civil | 1.4 | Não aplicável — produto de software, não de consultoria |

## 5. Como citar

Ao apresentar a plataforma institucionalmente:

> "A Desenvolve TO implementa os itens 3.2 e 3.3 do plano de trabalho do
> Tocantins 2045 — o sistema em nuvem de gestão de informações estratégicas e o
> banco de dados para atração de investimentos — e os estende para a etapa que
> o contrato não cobria: a preparação completa do projeto empresarial até o
> protocolo no agente de fomento, calculada por grafo determinístico com
> paridade centavo a centavo à planilha bancária oficial."
