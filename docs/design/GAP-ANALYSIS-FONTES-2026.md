# Gap Analysis — Desenvolve TO vs. Fontes Oficiais (BASA + SICS-TO 2026)

> **Tarefa:** `DTO-KB-2` (`M170`) · **Data:** 2026-11-21 · **Escopo:** Auditoria sistemática comparando a implementação atual da plataforma **Desenvolve TO** (motor DAG Python/Java, entidades de domínio, documentos gerados, checklists, exports e memorial técnico IA) contra as regras oficiais extraídas em `obsidian-vault/Desenvolve TO/conhecimento/` (`01` a `07` + `MOC-CONHECIMENTO-OFICIAL.md`) e nos documentos irmãos [`MOTOR-OFICIAL-BASA.md`](./MOTOR-OFICIAL-BASA.md) (`DTO-RE-1`) e [`MODELO-DADOS-OFICIAL-BASA.md`](./MODELO-DADOS-OFICIAL-BASA.md) (`DTO-RE-2`).
>
> **Invariante de Evolução:** Todas as ações corretivas e aditivas propostas preservam integralmente o **Golden Master** do motor (`Usos == Fontes`, resíduo `R$ 0,00`, VPL legado `R$ 457.413,06`, VPL corrigido `R$ 417.339,34`, TIR `42,42%`), introduzindo parâmetros bancários/rurais via flags opt-in, validadores aditivos e novos blocos opcionais.

---

## Sumário Executivo & Scorecard de Cobertura

A auditoria cruzou os **7 domínios normativos oficiais** consolidados a partir dos documentos primários do Banco da Amazônia (**BASA**) e da Secretaria da Indústria, Comércio e Serviços do Tocantins (**SICS-TO**) contra **14 módulos ativos** da plataforma (`src/engine.py`, `src/legal.py`, `src/regional_policies.py`, `src/domain_fco.py`, `src/checklist_documental.py`, `src/socioambiental.py`, `src/credit_review.py`, `src/despacho_agencia.py`, `src/documents.py`, `src/ai_flows.py`, `src/guardrails.py`, `src/export_xlsx.py`, `src/export_pacote.py`, `src/cost_reference.py`) e o núcleo espelho **Java 21** (`backend-java/.../FcoProjectInputs.java` e `FcoCalculationEngineService.java`).

### Diagnóstico Síntese

- **Onde o Desenvolve TO já supera as ferramentas oficiais:** modelagem econômica industrial via DAG auditável com paridade Python↔Java (`BigDecimal`), fechamento contábil exato (`Usos == Fontes`), Reforma Tributária do Consumo (`EC 132/2023`, `LC 214/2025`, `LC 227/2026`) com snapshot versionado RFB (`Portaria Cotec 342/2026`), simulação estocástica (Monte Carlo + Tornado + 4 cenários de estresse), ingestão oficial de preços (`src/cost_reference.py`: SIDRA/IBGE, ANEEL Energisa-TO, CONAB, PNCP/Compras.gov, SINAPI), guardrails determinísticos da camada IA (`Zero-Float Generation` + LGPD + Bedrock `leizat77ge1c`) e gestão de processos/anexos + observatório territorial dos 139 municípios.
- **Onde estão os riscos reais de recusa ou diligência no BASA / SICS-TO:** foram identificadas **8 divergências diretas** (`DIV-01` a `DIV-08`, incluindo erros normativos objetivos em código de produção), **44 grupos de campos faltantes** nas entidades e **24 gaps priorizados** (`7 P0`, `9 P1`, `5 P2`, `3 P3`). Os maiores bloqueadores bancários hoje são: (1) ausência de **Endividamento SCR / Restritivos** na capacidade de pagamento; (2) piso **DSCR `1,30×`** do app mais frouxo que a trava oficial BASA de **comprometimento ≤ 70% (`1,43×`)**; (3) cálculo de **garantias** sem separação Inicial vs. Final e sem dedução de **`1,3×` dívidas em ser**; (4) **enquadramento de porte** sem Grupo Econômico (`≥ 10%` ou ingerência), sem faixa Pequena-Média (`R$ 4,8M–16M`) e sem **RABAP rural** (redutor 50% / regra 70% cooperativas); e (5) **leis de incentivos fiscais TO** trocadas/incompletas (`PROSPERAR` vs. `PROINDÚSTRIA`, ausência de 5 leis estaduais e `FINAM/SUDAM`).

### Scorecard Consolidado por Nota de Conhecimento Oficial

| Nota (`conhecimento/`) | Tema Oficial | Cobertura Atual | Divergências | Principal Lacuna Bloqueante |
|---|---|:---:|:---:|---|
| `01-linhas-fomento-basa-elegibilidade.md` | 9 linhas BASA, porte rural (RABAP) e empresarial (Grupo), nacionalização ≥ 60% | **35%** | `DIV-04` | Faltam PRONAF, Plano Safra/PRONAMP, FDA, FMM, FUNGETUR, faixa Pequena-Média, Grupo Econômico (≥ 10%) e redutor 50% RABAP |
| `02-sistemas-projetista-amazonia-rural-e-pronaf.md` | Amazônia Rural V1.3/V6, PRONAF Consolidado V1.1, ATER, índices zootécnicos/piscicultura | **10%** | `DIV-02` | Fluxos rurais de custeio/PRONAF, regras `Custo/Receita ≤ 60%`, `Dívida/Fluxo ≤ 80%`, suporte forrageiro por bioma, PROAGRO/ZARC e ordem de rebanho não modelados |
| `03-basa-ambiental-socioambiental-fisa-asg-geodesia.md` | BASA Ambiental (06/07/2026), vegetação > 0,5 ha, CAR/dispensas, Agrotools, ASG NP 415, Geodésia NP 440 | **35%** | `DIV-08` | Pré-check qualitativo (10 critérios) sem validade 90d, regra > 0,5 ha, limite 3 MB, SIRGAS2000 ≥ 6 casas + shapefile, dispensas/CAR coletivo e blocos expandidos do ASG |
| `04-diretrizes-engenharia-construcao-civil-maquinas-e-avaliacao.md` | Crítica > R$ 1,5M, SINAPI/SICRO/SEINF-TO, BDI TCU 2.622/2013, 15 peças, nacionalização ≥ 60%, ROV/Laudo | **25%** | `DIV-03` | Sem gatilho > R$ 1,5M, sem BDI TCU (e 0% adm. direta), sem SEINF/TO ou SICRO, sem validação de unidades proibidas (`LOTE` usado no baseline), sem escada ROV ≤ 500k / Laudo > 500k / BASA > 1M |
| `05-planilha-projeto-economico-e-roteiros-basa.md` | 12 travas `Check_up`, Planilha 51 abas, Carta Consulta 14 blocos, Roteiro Rural, Quadro SCR 12 cols | **45%** | `DIV-02`, `DIV-03`, `DIV-05`, `DIV-06` | Faltam 8 das 12 travas `Check_up` (incl. TIR `[15%, 35%]`, Cap. Social/Endiv ≥ 30%, Comp. ≤ 70%), Quadro SCR, 3 balanços + balancete ≤ 60d e regra dos 6 meses |
| `06-declaracoes-termos-comprovacao-e-dossie-spdoc.md` | Dossiê SPDOC (extensões), 7 declarações/termos (LGPD, Anexo 2, NP 436/438, Anuência), Anexo 5 parcelas | **30%** | `DIV-07` | ZIP inclui `.md/.txt/.html/.json/.xlsx` fora da lista SPDOC; faltam 8 declarações oficiais no checklist e planilhas pós-contratação (Anexo 5) |
| `07-incentivos-fiscais-distritos-industriais-to-sics.md` | FINAM/SUDAM (Lei 9.532/97), 7 leis ICMS TO, Distritos Industriais CDE-TO | **20%** | `DIV-01` | Leis trocadas em `regional_policies.py`, PROSPERAR tratado como 75% ICMS genérico em vez de Turismo, 5 leis estaduais + FINAM + CDE-TO ausentes |

---

## 1. Divergências Críticas & Contradições Diretas (App vs. Fontes Oficiais)

Esta seção cataloga divergências onde a implementação atual **contradiz diretamente** uma regra oficial documentada em `conhecimento/` ou `MOTOR-OFICIAL-BASA.md`, gerando risco concreto de devolução, reenquadramento ou cálculo incorreto em comitê bancário.

### `DIV-01` [P0 — Crítico Legal/Fiscal] — Leis Estaduais de Incentivos do Tocantins Trocadas e PROSPERAR Modelado Incorretamente
- **O que o app faz hoje:**
  - `src/regional_policies.py` (linha 5) documenta `"PROSPERAR - Lei nº 1.385/2003 e PROINDÚSTRIA - Lei nº 1.201/2000"`.
  - Tanto `src/regional_policies.py` (linhas 66–69, 148–154) quanto `src/despacho_agencia.py` (linhas 532–547, 578–592) aplicam **PROSPERAR** como programa genérico de "financiamento/redução de até 75% do ICMS apurado" para qualquer setor/município (inclusive comércio, serviços e fallback padrão).
- **O que determinam as fontes oficiais (`conhecimento/07-incentivos-fiscais-distritos-industriais-to-sics.md` · `to-sics/6b9wypu38j6p.md`):**
  - **PROINDÚSTRIA** = **Lei Estadual nº 1.385/2003** (isenções de ICMS sobre MP/insumos/ativo fixo/energia/importação + **crédito fiscal presumido de 75%** sobre o ICMS apurado em escrituração própria + 100% no transporte interestadual).
  - **PROSPERAR** = **Lei Estadual nº 1.355/2002**, voltado especificamente à **indústria do turismo** (ecoturismo, turismo de aventura, geração de emprego e renda) — não é o programa genérico de ICMS para indústria ou comércio.
  - O outro benefício de **75% de crédito presumido de ICMS** pertence ao **PROLOGÍSTICA** (**Lei nº 2.679/2012** alterada pela **Lei nº 3.074/2016**, condicionado ao recolhimento tempestivo no calendário fiscal).
  - Existem outras 4 leis estaduais setoriais (Internet `1.641/2005`, Complexos Agroindustriais `1.695/2006`, Atacadista Farmacêutico `1.790/2007`, Confecção `2.229/2009`) + o incentivo federal **FINAM/SUDAM** (**Lei nº 9.532/1997**: destinação de 18% do IR + **redução de 75% do IRPJ**, exclusivo para **Lucro Real**).
- **Impacto:** Minutas de despacho (`DESPACHO_01`), pareceres socioeconômicos e projetos definitivos citam lei errada e recomendam programa de turismo para projetos industriais/comerciais, derrubando a credibilidade jurídica junto à SICS-TO, SEFAZ-TO e BASA.
- **Ação corretiva:** Corrigir as citações legais em `src/regional_policies.py`, restringir `PROSPERAR` ao segmento de Turismo, mapear as 7 leis estaduais por CNAE/setor + `FINAM/SUDAM` (com guarda `regime_tributario == "lucro_real"`) e adicionar alerta de transição ICMS→IBS (2029–2032, `EC 132/2023` + `LC 214/2025`).

### `DIV-02` [P0 — Crítico Solvência] — Piso DSCR `1,30×` Mais Permissivo que a Trava Oficial BASA `≤ 70%` (`1,43×`) e Sem Regras PRONAF
- **O que o app faz hoje:**
  - `src/engine.py` (linha 247), `src/credit_review.py` (linha 60) e `src/despacho_agencia.py` (linha 356) adotam um piso único `dscr_minimo_politica = 1.30` (ICSD-CFADS ≥ `1,30×`).
- **O que determinam as fontes oficiais (`conhecimento/05 §2.1–2.2`, `conhecimento/02 §4.2`, `MOTOR-OFICIAL-BASA.md §4`):**
  - Na Planilha Oficial de Projeto Econômico Não-Rural (`Cap_Pag!V27 = 0,70`, `Check_up` trava #12) e no FCR/ProjRural (`CRÍTICA!AB13`), a trava oficial é **`Amortizações / Disponibilidade Bruta ≤ 70%`** (pós-juros e IR), o que corresponde a um **DSCR/ICSD mínimo de `1 / 0,70 = 1,4286×` (`1,43×`)**.
  - No **PRONAF Consolidado** (`Manual_PRONAF_CONSOLIDADO_V1_1.pdf`, p. 26), vigoram duas travas cumulativas distintas: **`Custo / Receita ≤ 60%`** e **`Saldo Devedor / Fluxo Bruto ≤ 80%`** (DSCR ≥ `1,25×`), com **reinversão de lucro proibida** (`Manual PRONAF`, p. 26) ou limitada a `≤ 60%` em no máximo 2 anos no Amazônia Rural/FCR.
- **Impacto:** Um projeto empresarial com DSCR entre `1,30×` e `1,42×` recebe sinal verde (`SEGUIR`) no Desenvolve TO, mas é classificado como **`Insatisfatório`** na aba `Check_up` do BASA.
- **Ação corretiva:** Expor, ao lado do `ICSD-CFADS` (mantendo o default `1,30` no Golden Master), o indicador oficial **`comprometimento_disponibilidade_bruta_pct`** com trava `≤ 70%` (`1,43×`) para FNO Empresarial/Rural e modo PRONAF (`Custo/Receita ≤ 60%`, `Serviço/Fluxo ≤ 80%`).

### `DIV-03` [P0 — Crítico Garantias] — Cobertura de Garantias Mistura Bens Iniciais e Progressivos, Ignora Ônus Prévio (`1,3×` em Ser) e Piso por Linha
- **O que o app faz hoje:**
  - `src/despacho_agencia.py` (`avaliar_cobertura_garantias_bancarias`, linhas 599–677) soma todo o CAPEX (`terreno + obras_civis + instalacoes + maquinas + veiculos`) como `garantias_reais_totais_rs` e compara contra um único piso de `130%` (`_PISO_COBERTURA_GARANTIAS_FNO_PCT = 130.0`).
- **O que determinam as fontes oficiais (`conhecimento/05 §2.1–2.2`, `conhecimento/04 §5`, `MOTOR-OFICIAL-BASA.md §6.2`):**
  - A aba `Garant` + `Check_up` (travas #10 e #11) exige **dois índices separados**:
    1. **Relação Inicial Garantias / Financiamento ≥ 130%** *(Preexistentes + Máquinas/Equipamentos a adquirir; **exclui obras civis a construir**)* → abaixo gera `Ver Normativo`;
    2. **Relação Final Garantias Totais / Financiamento ≥ 130%** *(inclui Garantia Progressiva de obras a construir)* → abaixo gera `Insuficiente`.
  - É obrigatório descontar **`1,3 × Responsabilidades em Ser no BASA`** para apurar a margem livre de garantias já vinculadas a contratos anteriores.
  - Os pisos variam por linha/modalidade: **130%** (FNO geral), **100%** (custeio FNO com hipoteca cobrindo 100% do principal), **167%** (outras fontes não-FNO no `FCR.xlsm`) e **0% / 50% / 65% / 100%** escalonados no PRONAF (`≤ R$ 30k` / `R$ 30k–60k` / `> R$ 60k` / alienação fiduciária ou inadimplência municipal ≥ 8%).
  - A forma de avaliação depende do valor do imóvel (`conhecimento/04 §5`): **ROV** aceito somente até **R$ 500.000,00** (imóvel rural); acima exige **Laudo ABNT NBR 14.653 + ART**; acima de **R$ 1.000.000,00** exige **validação técnica interna do BASA**.
- **Impacto:** Superestima sistematicamente a garantia inicial em projetos com obra civil relevante (incluindo construção não edificada na cobertura inicial) e superestima a margem livre de clientes com contratos prévios no BASA.
- **Ação corretiva:** Separar `garantias_preexistentes`, `garantias_a_adquirir` e `garantias_progressivas`, deduzir `1,3 × saldo_em_ser_basa`, parametrizar pisos por fonte e disparar alerta automático de ROV / Laudo NBR 14.653 / validação interna BASA.

### `DIV-04` [P0 — Crítico Enquadramento] — Classificação de Porte Incompleta, Sem Grupo Econômico e Sem Regras Rurais (RABAP)
- **O que o app faz hoje:**
  - `src/legal.py` (`match_financing_lines`, linhas 55–85) classifica o porte usando exclusivamente `rob_ano1` da empresa proponente isolada, em 5 faixas: `≤ 81k` (MEI), `≤ 360k` (ME), `≤ 4,8M` (EPP), `≤ 90M` (Médio), `> 90M` (Grande).
- **O que determinam as fontes oficiais (`conhecimento/01 §2.1–2.2`, `MOTOR-OFICIAL-BASA.md §6.3`):**
  - **Grupo Econômico obrigatório:** o porte empresarial é calculado por `MAX(ROB_Proponente, ROB_Grupo_Economico)`, somando **todas as empresas coligadas/interligadas** nas quais a empresa, sócios ou dirigentes detenham **≥ 10% do capital** ou exerçam **função de ingerência**.
  - **Faixas oficiais FNO / BNDES:** o FNO possui a faixa intermediária **Pequena-Média Empresa (`R$ 4,8M` a `R$ 16,0M`)** — cujo teto de R$ 16M também governa a **vedação de máquinas importadas com nacionalização < 60%** (`conhecimento/01 §3`) — e divide Médio em **Médio I (`R$ 16M–90M`)** e **Médio II (`R$ 90M–300M`)**, reservando **Grande** para **`> R$ 300M`** (hoje `legal.py` marca `> R$ 90M` como Grande no regime geral!).
  - **Regras Rurais (RABAP):** ausentes em `src/legal.py` — (a) **redutor de 50%** sobre a RBA em avicultura não integrada, pecuária leiteira, olericultura, sericicultura, suinocultura e piscicultura/aquicultura; (b) condomínio/parceria assume o porte do integrante de **maior RBA**; (c) cooperativas/associações seguem a **regra dos 70% do quadro social ativo**, mas **basta 1 único associado Grande** para reenquadrar toda a cooperativa como Grande.
- **Impacto:** Projetos de leite, piscicultura ou suinocultura podem ser enquadrados em faixa mais cara sem o redutor de 50%; empresas com coligadas podem receber taxa/teto FNO inválidos; empresas entre R$ 4,8M e R$ 16M ficam sem verificação da regra de nacionalização.
- **Ação corretiva:** Evoluir `src/legal.py` com campos opcionais `rob_grupo_economico_rs`, `atividade_rural_redutor_50`, `tipo_entidade_rural` (`INDIVIDUAL`/`CONDOMINIO`/`COOPERATIVA`) e tabela completa de portes FNO/BNDES/NP-411.

### `DIV-05` [P1 — Financeiro & Auditoria] — Divergências de Taxa de Elaboração, Parâmetros `D-M-S`, Horizonte/TFC, Alerta de TIR (`[15%, 35%]`) e Bug Textual em `credit_review.py`
- **O que o app faz hoje:**
  - **Taxa de elaboração:** `src/engine.py` (L158) usa `2,0%` (`0.02`, herdado da planilha legada GO), enquanto `Planilha_projeto_economico_2018.xls` (`Plan-Apl-4`, `conhecimento/05 §2.1`) adota **`1,5%`** (e o `Anexo 2` veda financiar assessoria de informações subsidiárias, `conhecimento/06 §3`).
  - **Depreciação, Manutenção e Seguro (`src/engine.py` L516–525 vs. aba `D-M-S`, `conhecimento/05 §2.1`):**

| Classe do Imobilizado | App (`src/engine.py`) Dep. / Manut. / Seg. | Oficial BASA (`D-M-S`) Dep. / Manut. / Seg. | Divergência |
|---|---|---|---|
| Construções Civis | `4,0%` / `0,5%`*(global)* / `0,35%` | **`2,5%`** / `0,5%` / **`0,5%`** | Depreciação 60% maior; seguro 30% menor |
| Máquinas e Equipamentos | `10,0%` / `0,5%`*(global)* / `1,0%` | `10,0%` / **`1,5%`** / `1,0%` | Manutenção subestimada em 3× |
| Móveis e Utensílios | `10,0%` / `0,5%`*(global)* / `0,0%` | `10,0%` / **`1,5%`** / **`2,0%`** | Manutenção 3× menor; seguro ausente |
| Veículos | `20,0%` / `0,5%`*(global)* / `0,0%` | `20,0%` / **`10,0%`** / **`4,0%`** | Manutenção 20× menor; seguro ausente |
| Embarcações | *Não modelado* | **`4,0%`** / **`10,0%`** / **`2,0%`** | Classe ausente (crítica p/ Amazônia/FMM/FUNGETUR) |

  - **Amortização, Encargos e Horizonte:** o app fixa horizonte de **6 anos** (72 meses sintéticos, SAC fixo mensal `(1+i)^(1/12)-1`), sem **TFC/TLP/FAM em dias úteis (252)**, sem aplicação do **bônus de adimplência 15%** sobre juros na série de caixa (apenas exibido consultivamente em `regional_policies.py`), sem **capitalização parcial de juros na carência**, sem **PRICE/SAM** e sem cálculo de **CET (base 365)** com IOF/FLAT (`MOTOR-OFICIAL-BASA.md §2–3`).
  - **Faixa de Auditoria da TIR:** `src/credit_review.py` (L311–342) só alerta se `TIR < TMA`. Na aba `Check_up` do BASA (`conhecimento/05 §2.2`), **TIR < 15% OU TIR > 35%** dispara **`ALERTA`** de revisão crítica (inclusive o Golden Master `42,42%` geraria alerta de conferência no BASA!).
  - **Bug textual confirmado em `src/credit_review.py` (L301):** exibe `"VPL de R$ {_brl(vpl)} no horizonte de 12 anos"` quando o horizonte real do DAG é de **6 anos** (a chave `vpl_liquido_12aa_rs` refere-se à TMA de `12% a.a.`, não 12 anos!).
- **Ação corretiva:** Corrigir imediatamente o texto `"horizonte de 12 anos"` → `"horizonte do projeto (6 anos)"` em `src/credit_review.py`; adicionar alerta consultivo BASA quando `TIR ∉ [15%, 35%]`; criar preset opt-in `parametros_dms="basa_oficial"` e modo opt-in `TFC/TLP + CET` sem alterar o modo padrão Golden Master.

### `DIV-06` [P1 — Capital de Giro & Usos/Fontes] — Teto de Giro Divergente, Ausência da Regra dos 6 Meses e Exclusão de Terreno
- **O que o app faz hoje:**
  - `src/regional_policies.py` (L46, L50) fixa `teto_giro_associado_pct = 25%` (alta renda) / `35%` (baixa/média renda); `src/engine.py` (L168) usa `pct_capital_giro_associado = 0.30` sobre os itens fixos financiados.
  - `terreno_realizado_rs` entra em `inv_fixo_total` e contrapartida sem data de realização e sem aviso de que terreno/benfeitorias preexistentes não ampliam a base financiável do BASA.
  - `src/engine.py` (L815–850) calcula NCG sem **Produtos em Processo** (base **300 dias úteis/ano**), sem **Peças de Reposição** (`% × (Máq+Veíc+Emb)`), sem **Combustível/Mercadorias** e sem deduzir **Giro Existente** (Ativo Circulante do último balancete).
- **O que determinam as fontes oficiais (`conhecimento/01 §1`, `conhecimento/05 §1–2`):**
  - Planilha FNO Empresarial (`Check_up` #3): trava `Capital de Giro / Financiamento ≤ 50%` (`Acima Limite FNO`) + dupla limitação em `Mem-Cal2`: `min(% financiável × Giro a Complementar ; % × Financ. Ativo Fixo)`.
  - **BNDES FINAME** (`conhecimento/01 §1`): giro associado limitado a **`≤ 30%`** do valor financiado (somente se beneficiária for usuária do bem).
  - **Roteiro Carta Consulta 2021 (`conhecimento/05 §1`):** contrapartida já realizada só pode computar gastos dos **últimos 6 meses**, e aquisição de terrenos/benfeitorias **não entra na base de participação financiável** do BASA.
- **Ação corretiva:** Adicionar trava `Check_up` #3 (`giro / financiamento ≤ 50%` FNO e `≤ 30%` FINAME), campo opcional `data_realizacao_contrapartida` com validação `≤ 180 dias`, e explicitar na tabela Usos e Fontes a exclusão de terreno da base financiável.

### `DIV-07` [P1 — Protocolo SPDOC] — Pacote ZIP Gera Extensões Não Aceitas pelo Dossiê Eletrônico BASA
- **O que o app faz hoje:**
  - `src/export_pacote.py` (`build_pacote_zip`, L272–281 e L367–386) gera **16 arquivos** distribuídos em `00_REVISAO_BANCARIA` + `01_CADASTRO`..`05_CONTRATACAO`, incluindo `.md` (4 arquivos), `.txt` (6 arquivos), `.xlsx` (1), `.pptx` (1), `.html` (1), `.json` (1) e apenas **2 `.pdf`** (`Projeto_Definitivo.pdf` e `Carta_Consulta.pdf`).
- **O que determinam as fontes oficiais (`conhecimento/06 §1` · `orientacoes-fomento.md`):**
  - O Dossiê Eletrônico oficial (**SPDOC**) exige **dupla entrega** (via física + via digital, exceto socioambiental via BASA Ambiental que dispensa papel) e aceita **exclusivamente** estas extensões na via eletrônica:
    `*.pdf`, `*.xls`, `*.xlsm`, `*.dwg`, `*.prj`, `*.shp`, `*.shx`, `*.dbf`, `*.tif`, `*.tiff`.
  - Documentos `.md`, `.txt`, `.html`, `.pptx`, `.json` e `.xlsx` sem conversão não constam da lista oficial de entrega final e causam retrabalho ou rejeição na triagem do `CheckList Externo`.
- **Ação corretiva:** Oferecer perfil de export **`modo="spdoc_estrito"`** (convertendo Parecer, Despacho, Pré-Check Socioambiental e Manifesto para `.pdf` e segregando arquivos de trabalho `.xlsx/.pptx/.json/.txt` em pasta `99_AUXILIARES_NAO_PROTOCOLAR/`), além de validador de extensões e limite de tamanho (`≤ 3 MB` para anexos BASA Ambiental).

### `DIV-08` [P1 — Socioambiental & Geodésia] — Pré-Check Não Cobre Regras Obrigatórias do BASA Ambiental (2026), ASG (NP 415) e Geodésia SIRGAS2000 (NP 440)
- **O que o app faz hoje:**
  - `src/socioambiental.py` avalia 10 critérios (`EMBARGOS`, `TRABALHO_ESCRAVO`, `SOBREPOSICAO_TERRITORIAL`, `CAR`, `GEODESICAS`, `LICENCA_AMBIENTAL`, `APP_RL`, `OUTORGA_AGUA`, `CTF_IBAMA`, `DISPENSA_DOCUMENTAL`) via autodeclaração booleana.
  - `src/domain_fco.py` (L199–200) utiliza `unit="LOTE"` em itens de orçamento CAPEX — unidade genérica que contraria o Caderno de Engenharia 2025 quando aplicável a obras civis.
- **O que determinam as fontes oficiais (`conhecimento/03 §1–5` · `TUTORIAL_BASA_AMBIENTAL_WEB_V1_3_2.pdf`, `Apendice_G_Formulario_ASG.odt`, `anexo_7_coordenadas_geodesicas.docx`):**
  - **BASA Ambiental** (única via aceita nas agências piloto desde **06/07/2026**, substituindo TERRAS): **validade de 90 dias** (SICAR), bloqueio automático para **vegetação densa > 0,5 ha**, upload limitado a **PDF ≤ 3 MB**, inclusão obrigatória de **todos os coproprietários do CAR** + Declaração LGPD assinada pelos 4 papéis (proponente, projetista, proprietário do CAR, proprietário do imóvel), **3 dispensas legais de CAR** (pescadores artesanais, extrativistas sem propriedade fora de UC, indígenas em TI Funai), **3 hipóteses de CAR Perímetro/Coletivo** (UCs de uso sustentável, quilombolas, assentamentos) e **fotos georreferenciadas via app Agrotools** (obrigatório no PRONAF).
  - **Formulário ASG (NP 415 — Apêndice G)** evoluiu sobre o FISA e acrescentou: **avaliação de risco climático**, **TCFA/IBAMA**, **provisão contábil para passivo ambiental no balanço**, **autuações ambientais e trabalhistas dos últimos 2 anos**, **diversidade/PcD/assédio/PLR**, **conformidade tributária**, **regularidade trabalhista de terceirizados**, **Código de Ética anticorrupção** e **Relatório de Sustentabilidade**.
  - **Coordenadas Geodésicas (NP 440 — Anexo 7 / MCR 2-1-2):** exige **SIRGAS2000**, **Grau Decimal com ≥ 6 casas decimais**, **Altitude Ortométrica (Geoide)**, declaração da soma de **áreas internas não cultivadas** e arquivo vetorial **Shapefile** (`.shp/.shx/.dbf/.prj`).
- **Ação corretiva:** Expandir `src/socioambiental.py` com critérios de validade 90d, regra `> 0,5 ha`, dispensa/CAR coletivo, validador técnico de coordenadas SIRGAS2000 (≥ 6 casas + altitude ortométrica), alerta de limite PDF `≤ 3 MB` e bloco opcional de questionário **ASG (7 pilares NP 415)**.

---

## 2. Gap Analysis Detalhado por Camada da Plataforma

### 2.1 Camada 1 — Motor DAG, Enquadramento Legal, Políticas Regionais e Revisão de Crédito

Arquivos auditados: `src/engine.py` (84 campos MVPS, 22 blocos KPI), `backend-java/.../FcoCalculationEngineService.java` (80 campos), `src/legal.py`, `src/regional_policies.py`, `src/credit_review.py`, `src/despacho_agencia.py`, `src/cost_reference.py`.

#### A) Cobertura das 12 Travas Oficiais da Aba `Check_up` (`Planilha_projeto_economico_2018.xls`)

| # | Indicador Oficial (`Check_up`) | Regra / Faixa Oficial | Cobertura no App Atual | Status | Gap & Ação |
|---|---|---|---|---|---|
| 1 | **Porte** | ROB do Grupo Econômico (≥ 10% ou ingerência); 6 faixas FNO | `src/legal.py` usa só `rob_ano1` isolada; sem faixa `4,8M–16M` | **PARCIAL** | Adicionar `rob_grupo_economico_rs`, faixa Pequena-Média e RABAP rural (`DIV-04`) |
| 2 | **Valor do Crédito** | Ativo Fixo + Giro + Elaboração | `usos_e_fontes.financiamento_fomento_rs` | **COBERTO** | Explicitar exclusão de terreno da base financiável (`DIV-06`) |
| 3 | **Capital de Giro / Financiamento** | **`≤ 50%`** FNO (`Acima Limite FNO`); **`≤ 30%`** FINAME | Não checado em `credit_review.py`; `regional_policies.py` cita 25%/35% | **AUSENTE** | Implementar trava por linha em `credit_review.py` + `Check_up` |
| 4 | **Capital Social / Endividamento** | **`≥ 30%`** (`Insuficiente`) | Capital social não existe no MVPS | **AUSENTE** | Adicionar `capital_social_integralizado_rs` e checar `≥ 30%` do endividamento total |
| 5 | **Relação Rédito / Receita** | **`≥ 10%`** (`Insatisfatório`) | `margem_liquida_media_pct` só alerta se `< 0%` (`credit_review.py` L367) | **PARCIAL** | Adicionar trava `LAIR / ROB ≥ 10%` (e margem operacional) |
| 6 | **T.I.R.** | Entre **`15%` e `35%`** a.a. (`ALERTA` fora da faixa) | `credit_review.py` só alerta se `< TMA` | **PARCIAL** | Adicionar alerta `TIR < 15%` ou `TIR > 35%` (revisão de superestimação) |
| 7 | **Ponto de Nivelamento (PN)** | Entre **`5%` e `40%`** da capacidade (`ALERTA`) | DAG calcula `peo_pct`/`pef_pct`, mas `credit_review.py` não aplica faixa | **PARCIAL** | Adicionar trava `PEO% ∉ [5%, 40%]` em `credit_review.py` |
| 8 | **Receita Atual / Receita Média 12m** | Entre **`1,0` e `1,2`** (`Verificar` / `Prejudicado`) | Não existe faturamento histórico 12m no modelo | **AUSENTE** | Adicionar `faturamento_ultimos_12m_rs` (empresas existentes) |
| 9 | **Rédito Atual / LAIR DRE Anualizada** | Entre **`0,8` e `1,2`** (`Verificar` / `Prejudicado`) | Não existe DRE histórica no modelo | **AUSENTE** | Adicionar `lair_dre_ultimo_exercicio_rs` (empresas existentes) |
| 10 | **Garantia Inicial / Financiamento** | **`≥ 130%`** (`Ver Normativo`) — *exclui obras a construir* | `despacho_agencia.py` mistura obras a construir no total | **DIVERGENTE** | Separar `Garantia Inicial` (`preexistentes + máquinas a adquirir − 1,3× em ser`) |
| 11 | **Garantia Final / Financiamento** | **`≥ 130%`** (`Insuficiente`) — *inclui obras progressivas* | `despacho_agencia.py` calcula 130% sem deduzir `1,3× em ser` | **PARCIAL** | Deduzir `1,3×` responsabilidades em ser + suportar `167%` / PRONAF `0–100%` |
| 12 | **Comprometimento Máximo Disp. Bruta** | **`≤ 70%`** (`Insatisfatório`) ≡ DSCR **`≥ 1,43×`** | `credit_review.py` usa piso DSCR **`1,30×`** (`≤ 76,9%`) | **DIVERGENTE** | Expor `Amortizações / Disp. Bruta ≤ 70%` (e `≤ 80%` PRONAF) (`DIV-02`) |

#### B) Regras Oficiais Não Cobertas no Motor, Enquadramento e Custos

| Área | Regra Oficial Não Coberta | Fonte (`conhecimento/` / `MOTOR-OFICIAL-BASA`) | Prioridade |
|---|---|---|---|
| **Portfólio de Linhas (9 linhas BASA)** | `src/legal.py` modela FNO/FCO/FNE, BNDES, Pronampe e FINEP; faltam **PRONAF** (13 sublinhas + CAF), **Plano Safra 2026/2027** (R$ 13 bi / PRONAMP RBA ≤ R$ 3,5M), **BNDES Rural vs. Urbano** (alerta de **IOF** no Urbano), **BNDES FINAME** (código CFI + giro ≤ 30%), **FDA/SUDAM**, **FMM** e **FUNGETUR** (CADASTUR, INPC+5%, bens usados vida útil ≥ 60%, giro isolado 48m) | `conhecimento/01 §1` | **P1** |
| **Endividamento SCR & CAPAG** | Ingestão do Quadro SCR (12 colunas + data-base), regra `Vencido + Prejuízo > 0`, restrições `SERASA/CADIN/CIOB` na data do protocolo, projeção de dívidas pré-existentes descontada do CFADS/CAPAG | `conhecimento/05 §4`, `MOTOR-OFICIAL-BASA §5` | **P0** |
| **Rating de Risco & Limites RAS / Alçadas** | Redutor por pior risco do grupo (`AA=100%`, `A=95%`, `B=90%`, `C=85%`, `D..H=bloqueado`), limites RAS (`4%/12%/20% PR`), e estimador de **Alçada Decisória** (`CCOA/CCOS/CODG/DIREX/CONSAD` com regra `InadAg > 5%`) | `MOTOR-OFICIAL-BASA §6.3–6.4` | **P1** |
| **Engenharia Civil & Orçamento (Jul/2025)** | Gatilho **> R$ 1.500.000,00** exclusivo de Construção Civil (segregando silos CFI em Máquinas); hierarquia **SINAPI Desonerado → SEINF/TO → CPU → Cotação** (hoje `cost_reference.py` tem SINAPI, mas faltam **SEINF/TO**, **SICRO** e **BDAGRO/RIS**); fórmula e tetos **BDI TCU 2.622/2013** (25,00% edifícios; 16,80% mero fornecimento; **0% em Administração Direta**); bloqueio de unidades proibidas (`verba/vb/cj/und/LOTE`); aço por bitola; 7 cruzamentos de consistência | `conhecimento/04 §1–4, §6` | **P1** |
| **Nacionalização de Máquinas** | Regra **nacionalização ≥ 60% + CFI/BNDES**; vedação de importados para **ROB > R$ 16.000.000** (salvo Ex-tarifário CAMEX, PPB ou II 0%; exceção FUNGETUR) | `conhecimento/01 §3`, `04 §5` | **P1** |
| **Fluxo Rural, PRONAF & Índices Técnicos** | **Reserva Técnica obrigatória de 3%**, manutenção familiar, juros sobre déficit de caixa, **RBC (Relação Benefício-Custo)**, conversão piscicultura (`1:2`, ração `25/50/25%`), suporte forrageiro limitado à área legal por bioma (`20%` floresta / `65%` cerrado), culturas permanentes (`Ano 1 = ano 2`), **PROAGRO/ZARC**, vedação de financiar seguro prestamista e defensivos retidos em crédito | `conhecimento/02 §4.2`, `05 §3` | **P2** |
| **Incentivos Fiscais TO (7 leis) + FINAM** | **FINAM/SUDAM** (Lei 9.532/1997: 18% IR + redução 75% IRPJ exclusivo Lucro Real), **PROLOGÍSTICA** (Lei 2.679/2012 + 3.074/2016), **Internet** (1.641/2005 — permanência 5 anos), **Complexos Agroindustriais** (1.695/2006), **Farmacêutico** (1.790/2007), **Confecção** (2.229/2009), **Distritos Industriais CDE-TO** (Lei 1.799/2007, Res. CDE-TO 01/2026) | `conhecimento/07 §1–3` | **P0** (fix leis) / **P1** (catálogo) |

---

### 2.2 Camada 2 — Entidades e Modelo de Dados

Arquivos auditados: `src/engine.py::MinimumViableProjectInputs` (84 campos), `src/domain_fco.py` (12 modelos Pydantic), `backend-java/.../FcoProjectInputs.java` (80 campos), `supabase/migrations/001..011`. Esta análise complementa a comparação técnica VBA/`.accdb`/`FIP_CONTROPER` de [`MODELO-DADOS-OFICIAL-BASA.md §5`](./MODELO-DADOS-OFICIAL-BASA.md) com os campos extraídos das 7 notas documentais em `conhecimento/`.

| Domínio / Entidade | O que Existe Hoje no App | Campos Obrigatórios Faltantes (Fontes Oficiais) | Origem Oficial | Prioridade |
|---|---|---|---|---|
| **1. Proponente, Societário & Grupo Econômico** | `cnpj_ou_cpf`, `razao_social`, `municipio`, `uf`, `setor`, `cnae_principal` | `data_constituicao`, `capital_social_autorizado_rs`, `capital_social_subscrito_rs`, `capital_social_integralizado_rs`, `participantes[]` (`cpf_cnpj`, `nome`, `papel`: titular/sócio-adm/cônjuge/avalista/coemitente/garantidor/proprietário-imóvel/projetista, `%_capital`, `estado_civil`, `regime_bens`, `nao_servidor_federal`), `grupo_economico[]` (`cnpj`, `razao_social`, `pct_participacao`, `ingerencia_bool`, `rob_anual_rs`), `dados_bancarios` (`codigo_agencia`, `conta_corrente`, `debito_automatico`), `rating_externo` (Fitch/Moody's/S&P) | `conhecimento/01 §2.2`, `05 §1`, `06 §2`, `MODELO-DADOS §5.2` | **P0** |
| **2. Endividamento Prévio (Quadro SCR 12 cols) & Restritivos** | *Ausente* (apenas menção documental) | `scr_data_base`, `autorizacao_scr_assinada`, `dividas_existentes[]` (**12 colunas oficiais:** `banco`, `num_contrato`, `valor_contratado_rs`, `taxa_juros`, `finalidade`, `imovel_objeto`, `garantias_vinculadas`, `num_parcelas`, `valor_parcela_rs`, `data_prox_parcela`, `saldo_devedor_rs`, `data_vencimento_final`, + `basa_sn`, `vencido_rs`, `prejuizo_rs`), `restritivos` (`data_consulta`, `serasa_ok`, `cadin_ok`, `ciob_ok`, `rating_risco_basa`) | `conhecimento/05 §4`, `MOTOR-OFICIAL-BASA §5` | **P0** |
| **3. Garantias Estruturadas & Avaliação** | `garantias_oferecidas: List[str]` (MVPS); `ProjectGuaranteeModel` (4 enums, `appraised_value`) | `fase_garantia` (`PREEXISTENTE`/`A_ADQUIRIR`/`PROGRESSIVA`/`SUPLEMENTAR`), `titular_cpf_cnpj`, `id_subtipo_garantia_bacen`, `grau_garantia`, `valor_avaliado_rs`, `responsabilidades_em_ser_basa_rs`, `valor_disponivel_margem_rs`, `tipo_avaliacao` (`ROV_ATE_500K`/`LAUDO_NBR_14653`/`VALIDACAO_BASA_1M`), `matricula_registro`, `outorga_conjugal_obtida`, `carta_anuencia_terceiros` | `conhecimento/04 §5`, `05 §2.1`, `06 §2`, `MODELO-DADOS §5.2` | **P0** |
| **4. Imóveis Rurais, CAR, Glebas & BASA Ambiental (ASG)** | `terreno_realizado_rs`; dict passthrough `socioambiental` (12 flags) | `imoveis[]` (`numero_car`, `coproprietarios_car[]`, `dispensa_car_tipo`, `car_coletivo_tipo`, `numero_cib_nirf`, `numero_sncr_ccir`, `matricula`, `papel_operacao`: `CREDITO`/`GARANTIA`, `area_total_ha`, `bioma`, `area_rl_ha`, `area_app_ha`, `area_uso_legal_ha`, `arrendamento_prazo_fim`, `arrendamento_registrado_cartorio`), `protocolo_basa_ambiental` (`numero`, `data_emissao`, `validade_90d`, `status`, `vegetacao_densa_acima_05ha`, `fotos_agrotools_sync`, `lgpd_4_assinaturas_ok`), `glebas[]` (`nome`, `tipo`, `area_ha`, `area_nao_cultivada_ha`, `vertices_sirgas2000[]` c/ `lat_6d`, `lon_6d`, `altitude_ortometrica`, `shapefile_url`), `formulario_asg` (7 pilares NP 415: risco climático, TCFA, provisão passivo, autuações 2 anos, diversidade/PcD/assédio, ética anticorrupção) | `conhecimento/03 §1–5`, `05 §3`, `MODELO-DADOS §5.2` | **P0** (Rural) / **P1** (Emp.) |
| **5. Engenharia Civil, BDI, Máquinas & Nacionalização** | `itens_investimento[]` (4 chaves), `FixedAssetItemModel` (4 enums; usa `unit="LOTE"`) | `regime_execucao_obra` (`DIRETA`/`INDIRETA`), `tipo_obra_tcu`, `bdi_composicao` (`grupo_a`, `grupo_b`, `grupo_c_tributos`, `grupo_d`, `bdi_pct`), `base_preco_referencia` (`SINAPI_DESONERADO`/`SICRO`/`ANEEL`/`SEINF_TO`/`CPU`/`COTACAO`), `data_base_orcamento`, `silo_codigo_cfi_bool`, `alvara_construcao`, `cno_obra`, `licenca_sanitaria_tipo` (`SIF`/`SIE`/`SIM`/`PROTOCOLO_6M`/`POS_OBRA_60D`), por item de máquina: `codigo_cfi_bndes`, `indice_nacionalizacao_pct`, `excecao_importacao` (`EX_TARIFARIO`/`PPB`/`II_ZERO`), `vida_util_remanescente_pct`, `alocacao_rubrica` (`FRETE->OUTROS_FIXOS`, `INSTALACAO->INSTALACOES`), `valor_financiado_item`, `valor_proprio_item`, `data_realizacao_gasto` | `conhecimento/01 §3`, `04 §1–5`, `05 §1` | **P1** |
| **6. Enquadramento Setorial, Mercado & Histórico Contábil PJ** | `programa_fomento`, `setor`, projeções futuras Ano 1–6 | `codigo_agencia_basa`, `codigo_programa_controper`, `codigo_subprograma`, `sigla_finalidade`, `sigla_atividade`, `tipo_instrumento` (`CCB`/`CCR`), `numero_caf_dap`, `numero_cadastur`, `codigo_municipio_bacen`, `modulo_fiscal_ha`, `historico_contabil_3anos[]` (Balanço + DRE + Balancete `data_base ≤ 60d/90d`), `mercado_destinacao_pct` (`estado`, `outros_estados`, `exterior`), `principais_concorrentes[]`, `origem_aporte_proprio` | `conhecimento/01 §4`, `05 §1–2`, `MODELO-DADOS §4–5` | **P1** |
| **7. Crédito Rural, Multi-Destinações SICOR & Pós-Contratação** | 1 produto principal + 1 subproduto; sem bloco pós-contratação | `destinacoes[]` (`recorSicor`, `sistemaProducaoSicor`, `safra`, `proagro`, `zarc_ok`, `seguro_prestamista_informativo`, `rebanho_existente`, `animal_comercializado`, `manutencao_familiar_anual_rs`), `comprovacao_parcelas[]` (colunas Anexo 5 Rural 14 cols / Não-Rural 9 cols + `numero_ccb`), `acompanhamento_projetista` (`crea_crmv_crb`, `nf_honorarios`, `relatorios_visita[]` c/ prazo ≤ 15d) | `conhecimento/02 §3–4`, `05 §3`, `06 §3–4`, `MODELO-DADOS §4` | **P2** |
| **8. Incentivos Fiscais TO & Distritos Industriais (SICS-TO)** | `incentivos_estaduais` (string list) em `territorial.py` | `elegibilidade_finam_sudam` (relatório ADA/SUDAM + certidão CVM/UGEFIN), `lei_icms_to_enquadrada` (enum das 7 leis), `solicitacao_distrito_industrial` (`fase_preliminar_cde01_2026`, `fase_habilitatoria`, `area_m2_solicitada`) | `conhecimento/07 §1–3` | **P2** |

> **Atenção de Paridade Python ↔ Java (`backend-java`):** `FcoProjectInputs.java` possui hoje **80 campos** contra **84** em `MinimumViableProjectInputs` (delta de 4 campos recentes de RTC/transição). Toda nova extensão de motor da Onda 1/2 deve ser espelhada com `@JsonAlias` no DTO Java para manter o gate de paridade `PASS` (`diff R$ 0,00`).

---

### 2.3 Camada 3 — Documentos Gerados, Checklists e Exports

Arquivos auditados: `src/documents.py` (Carta Consulta 11 seções; Projeto Definitivo 27 seções numeradas; `generate_efno_payload` v2.0 com 18 chaves), `src/checklist_documental.py` (6 linhas; `fno_basa` com 22 docs), `src/socioambiental.py` (10 critérios), `src/export_xlsx.py` (19 abas), `src/export_pacote.py` (ZIP 16 membros), `src/despacho_agencia.py`.

#### A) Carta Consulta (`render_carta_consulta`, 11 seções) vs. Roteiro Oficial BASA 2021 (14 Blocos + 4 Anexos)

| Bloco Oficial (Roteiro BASA 2021 — `conhecimento/05 §1`) | Status em `render_carta_consulta` | Lacuna Específica |
|---|:---:|---|
| 1. Identificação da Empresa + Capital Social (autorizado/subscrito/integralizado) + lucro/patrimônio | **PARCIAL** | Faltam data de constituição, estrutura do Capital Social (quotas/ações ON/PN) e lucro/patrimônio atual |
| 2. Direção e Controle Societário (nome, cargo, CPF, telefone, participação R$ e %) | **AUSENTE** | Bloco inteiro ausente na Carta Consulta |
| 3. Árvore Societária do Grupo Econômico (≥ 10% ou ingerência) | **AUSENTE** | Bloco inteiro ausente (causa #1 de reenquadramento silencioso) |
| 4. Objetivos da Consulta (Ativo Fixo + Giro + Elaboração, carência + amortização) | **COBERTO** | Presente em *Quadro de Financiamento* |
| 5. Finalidade / Caracterização (justificativa, metas, inovações, empregos) | **COBERTO** | Presente em *Identificação* + *Memorial IA* + *Quadro de Pessoal* |
| 6. Localização (local, MP, transporte, incentivos fiscais, terreno) | **PARCIAL** | Incentivos fiscais precisam da correção `DIV-01` + logística/terreno estruturados |
| 7. Quadro de Usos e Fontes (Ativo Fixo 7 classes + Giro × Fontes + regra 6 meses/terreno) | **PARCIAL** | Falta classe *Embarcações*, declaração da regra de 6 meses e exclusão explícita de terreno da base financiável |
| 8. Disponibilidade de Aporte de Recursos Próprios (origem e capacidade de aporte) | **AUSENTE** | Mostra o valor de recursos próprios, mas não a origem/comprovação do aporte |
| 9. Produção e Receita (Atual vs. Projetada + % Capacidade Instalada) | **PARCIAL** | Traz projetada; falta coluna **Produção/Receita Atual** para empresas em operação |
| 10. Projeções Financeiras (DRE, Fluxo de Caixa, Fluxo de Amortização) | **PARCIAL** | Na Carta Consulta atual, DRE/Fluxo/Amortização só aparecem completos no Projeto Definitivo (anexo obrigatório #3 da Carta Consulta pede fluxo projetado) |
| 11. Indicadores (Utilização pós-estabilização, **Rédito/Receita**, **TIR**) | **PARCIAL** | Traz VPL/TIR/Payback/ICSD; falta destaque explícito da **Relação Rédito/Receita (≥ 10%)** e faixa de auditoria da TIR `[15%, 35%]` |
| 12. Garantias Oferecidas (estimativa; laudos dispensados nesta fase) | **PARCIAL** | Lista textual no `Definitivo`, mas ausente como bloco próprio na `Carta Consulta` (deve indicar dispensa de laudos nesta etapa) |
| 13. Avaliação de Risco Externa (rating Fitch, Moody's, S&P, se houver) | **AUSENTE** | Bloco ausente |
| 14. Mercado (destinação % Estado / Outros Estados / Exterior + concorrentes) | **AUSENTE** | Bloco inteiro ausente |
| **Anexos Obrigatórios da Carta Consulta (4 itens)** | **AUSENTE** | Falta checklist dedicado dos 4 anexos: (1) 3 últimos Balanços+DRE+balancete+quadro de financiamentos; (2) Atos constitutivos; (3) Fluxo de Caixa projetado; (4) **Autorização de Consulta ao SCR** (`Res. CMN 5.037/2022`) |

#### B) Projeto Definitivo (`render_projeto_definitivo`, 27 seções) & Workbook XLSX (`export_xlsx.py`, 19 abas)

- **Pontos bem cobertos:** Usos e Fontes (com split realizado), Orçamento CAPEX, Pessoal, DRE 6 anos, Fluxo de Caixa detalhado A1–A6/B1–B4, NCG/Fleuriet, Análise Vertical, Cronograma Anual e Mensal da Dívida, ICSD/DSCR, PEO/PEF, TIR por Horizonte, Regimes Tributários + IVA Dual + Lastro RTC, Análise de Estresse, Despacho de Agências.
- **Lacunas frente à Planilha Oficial (51 abas + 37 Anexos) e Caderno de Engenharia 2025:**
  1. Falta **Seção / Aba `Check_up BASA (12 Travas)`** com semáforo automático das 12 verificações oficiais;
  2. Falta **Seção / Aba `Quadro de Endividamento — SCR` (12 colunas oficiais)**;
  3. Falta **Seção / Aba `Histórico Contábil & Análise Financeira (An_Fin)`** (3 últimos balanços + balancete ≤ 60d + índices de liquidez Geral/Corrente/Seca e endividamento);
  4. Falta **Seção / Aba `Composição do BDI (TCU 2.622/2013)`**, **Curva ABC** e **Cronograma Físico-Financeiro Mensal da Obra** (separado do Cronograma de Desembolso) quando `obras_civis_total_rs > R$ 1.500.000,00`;
  5. A aba `Orçamento CAPEX` do XLSX precisa garantir **ausência de células mescladas e subtotais intermediários** + bloqueio de unidades genéricas (`verba/vb/cj/und/LOTE`) quando destinada à crítica de engenharia BASA (`conhecimento/04 §6`);
  6. Falta **bloco de Pós-Contratação** com layout das Planilhas de Comprovação de Parcelas (`Anexo 5` Não-Rural 9 colunas / Rural 14 colunas, com nota `exceto FDA`).

#### C) Checklist Documental (`src/checklist_documental.py`, 22 docs em `fno_basa`)

- **Linhas de fomento ausentes no catálogo (`CHECKLIST_DOCUMENTAL`):** hoje existem 6 chaves (`fno_basa`, `fco`, `fne`, `bndes`, `pronampe`, `finep_inovacred`). Faltam: **`pronaf_basa`**, **`fungetur`**, **`fda_sudam`**, **`fmm`** e **`sics_distritos_industriais_to`** (CDE-TO Fase Preliminar + Habilitatória).
- **8 Declarações/Termos Oficiais BASA ausentes ou incompletos em `fno_basa` (`conhecimento/06 §2`, `03 §5`):**
  1. **Termo de Consentimento LGPD (`Apêndice A`)** — pré-requisito para consultas automatizadas SCR/SICOR/CADIN/SERASA e acesso do projetista;
  2. **Termo de Responsabilidade Técnica do Projetista (`Anexo 2`)** — exige NF de honorários, CREA/CRMV/CRB, 3 relatórios/safra (custeio) ou 1/ano (investimento) em ≤ 15 dias;
  3. **Declaração de Regularidade CVM e Fundos Constitucionais (`NP 438 — Anexo 11`)** — obrigatória para FNO (e FINAM + relatório ADA/SUDAM);
  4. **Declaração de Existência de Operações em Recursos Controlados (`NP 438 — Anexo 5` / MCR 10.01.18)**;
  5. **Declaração de Dispensa de CND INSS e FGTS (`NP 436 — Anexo 1`, 3 modelos)** — incluindo alerta duro de que **"produtor rural PF" e "segurado especial" são excludentes no Modelo 2** e de perda da dispensa se vender no varejo a PF ou exportar;
  6. **Carta de Anuência (`Anexo 12`)** para imóvel de terceiros (arrendamento/comodato/parceria), destacando **assinatura obrigatória do cônjuge do proprietário anuente** e registro em cartório com prazo ≥ vigência do financiamento;
  7. **Declaração de Coordenadas Geodésicas (`NP 440 — Anexo 7` / MCR 2-1-2)** — SIRGAS2000, Grau Decimal ≥ 6 casas, Altitude Ortométrica + Shapefile;
  8. **Planilhas de Comprovação de Liberação de Parcelas (`Anexo 5` Rural e Não-Rural)** na fase `contratacao` (todas as fontes exceto FDA).
- **Documentos adicionais dos 37 Anexos Empresariais e Caderno de Engenharia 2025 ausentes no checklist:**
  - 3 últimos Balanços Patrimoniais + DRE da empresa **e das coligadas > 10%**, mais **Balancete ≤ 60 dias** (empresarial) ou **≤ 90 dias** (rural PF c/ > 50% em empresas);
  - Certidão de **Cadeia Dominial** e **Averbação de Benfeitorias**; IRPF + recibo dos sócios/avalistas; CV dos dirigentes;
  - **Licenças sanitárias MAPA/ANVISA/SIF/SIE/SIM** com a regra oficial de prazo (implantação: até **60 dias pós-obra**; em operação: protocolo anterior ao vencimento vale por **6 meses**);
  - **15 peças técnicas de engenharia** (`Grupo I` `.xls+.pdf`, `Grupo II` `.dwg+.pdf`, `Grupo III` `.pdf`: Memorial na mesma ordem da planilha, ARTs/RRTs sem jogar atividade codificada em "Observações", Alvará, CNO, Disponibilidade de Energia, Bombeiros/SPDA com AVCB 60d pós-obra) condicionadas ao gatilho **Construção Civil > R$ 1.500.000,00**;
  - **Escada ROV (≤ R$ 500k) / Laudo ABNT NBR 14.653 (> R$ 500k) / Validação interna BASA (> R$ 1M)** na fase `garantia`.
- **Detalhe de cotações (`checklist_documental.py` L161):** exige "mínimo de 3 cotações por item" indiscriminadamente, enquanto o Caderno de Engenharia Jul/2025 (`conhecimento/04 §2`) determina que para obras civis a cotação é **4ª prioridade excepcional**, após **SINAPI Desonerado → SEINF/TO → CPU** (e para máquinas/veículos exige propostas atualizadas + **catálogos/folders do fabricante** + layout com ART para indústria).

#### D) Exportador Digital (`generate_efno_payload` v2.0 vs. `FIP_CONTROPER` v03/v04) e ZIP (`export_pacote.py`)
- `generate_efno_payload()` v2.0 (18 chaves `snake_case`) continua útil como espelho empresarial, mas **não** atende ao protocolo automatizado `FIP_CONTROPER` (`modelo_03`/`modelo_04`, `camelCase`, `destinacoes[]`, `recorSicor`, `glebas[]`, `orcamentoAplicacao` 3 níveis, `garantias[]`, typos literais `receitaBrutalAgropecuaria` e `codigofaseCiclo`) — requer adaptador dedicado `generate_fip_controper_payload()` conforme [`MODELO-DADOS-OFICIAL-BASA.md §5.3`](./MODELO-DADOS-OFICIAL-BASA.md).
- `export_pacote.py` precisa de modo **`spdoc_estrito`** para respeitar a whitelist de extensões oficiais (`DIV-07`).

---

### 2.4 Camada 4 — Memorial Técnico IA & Guardrails

Arquivos auditados: `src/ai_flows.py` (`compose_narrative_tokens`, `polish_narrative_llm`), `src/guardrails.py` (`TOKEN_RE`, `NORMATIVE_LITERAL_ALLOWLIST`, `scan_numeric_leaks`), `src/documents.py` (`_memorial_ia_html`).

| Dimensão do Memorial IA | Estado Atual | Gap Frente às Fontes Oficiais | Prioridade |
|---|---|---|---|
| **Cobertura de Seções** | **Carta Consulta (3 seções):** Enquadramento, Estratégia Territorial, Solvência. **Definitivo (4 seções):** `+ Engenharia do Processo` (+ opcional `tramitacao_dossie`). | Faltam **5 seções narrativas críticas** para comitê BASA/SICS: (1) **Conformidade Socioambiental & BASA Ambiental (ASG/FISA/CAR/desmatamento zero)**; (2) **Estrutura de Garantias (Inicial/Final, ônus prévio, ROV/Laudo) e Endividamento SCR**; (3) **Mercado, Destinação Geográfica e Concorrentes** (Bloco 14 Carta Consulta); (4) **Engenharia Civil (SINAPI/SEINF-TO/BDI TCU) e Nacionalização de Máquinas (CFI ≥ 60%)**; (5) **Incentivos Fiscais Federais (FINAM/SUDAM) e Estaduais TO (7 leis + transição IBS/CBS)**. | **P1** |
| **Allowlist Normativa (`src/guardrails.py` L34–47)** | Apenas **12 literais** (`7.827/1989`, `13.999/2020`, `13.709/2018`, `123/2006`, `214/2025`, `227/2026`, `132/2023`, `4.889/2021`, `1.700`, `1993`, `2010`, `2045`). | Faltam os diplomas oficiais recorrentes das notas `01`–`07`: **`9.532/1997`** (FINAM), **`1.385/2003`** (PROINDÚSTRIA), **`1.355/2002`** (PROSPERAR), **`2.679/2012`** e **`3.074/2016`** (PROLOGÍSTICA), **`1.695/2006`** (Agroindústria TO), **`1.799/2007`** (Distritos Industriais), **`4.327/2014`** (PRSA), **`5.037/2022`** (SCR), **`12.651/2012`** (Código Florestal), **`2.622/2013`** (Acórdão BDI TCU), **`14.653`** (ABNT NBR Avaliação), **`105/2001`** (Sigilo Bancário), **`12.846/2013`** (Anticorrupção), **`237/1997`** (CONAMA), **`9.433/1997`** (Águas), **`4.427/2015`** (MCR Geodésia). Sem incluí-los na allowlist, citações jurídicas legítimas contendo dígitos ou percentuais próximos podem acionar falso-positivo no polimento LLM (`_rendered_free_digits` / `scan_numeric_leaks`). | **P1** |
| **Coerência de Discurso com Travas BASA** | Defesa de solvência referencia `ICSD-CFADS` contra piso `1,30×` e não comenta faixa da TIR `[15%, 35%]` nem `Check_up`. | Atualizar templates determinísticos de `compose_narrative_tokens` para justificar proativamente qualquer alerta `Check_up` (ex.: TIR > 35% por escala/verticalização, comprometimento ≤ 70%, garantias iniciais/finais ≥ 130%) usando tokens `{{KPI:...}}` sem jamais quebrar a Lei de Ferro. | **P2** |

---

## 3. Matriz de Rastreabilidade Completa (7 Notas `conhecimento/` × Módulos do App)

| Nota Oficial (`obsidian-vault/Desenvolve TO/conhecimento/`) | Módulos do App Impactados | IDs de Divergência / Gap Vinculados |
|---|---|---|
| `01-linhas-fomento-basa-elegibilidade.md` | `src/legal.py`, `src/engine.py`, `src/credit_review.py`, `src/documents.py` | `DIV-04`, `GAP-04`, `GAP-08`, `GAP-12` |
| `02-sistemas-projetista-amazonia-rural-e-pronaf.md` | `src/engine.py`, `src/credit_review.py`, `src/checklist_documental.py`, `src/documents.py` | `DIV-02`, `GAP-17`, `GAP-18`, `GAP-21` |
| `03-basa-ambiental-socioambiental-fisa-asg-geodesia.md` | `src/socioambiental.py`, `src/checklist_documental.py`, `src/export_pacote.py`, `src/documents.py` | `DIV-08`, `GAP-07`, `GAP-11`, `GAP-16` |
| `04-diretrizes-engenharia-construcao-civil-maquinas-e-avaliacao.md` | `src/cost_reference.py`, `src/domain_fco.py`, `src/export_xlsx.py`, `src/checklist_documental.py`, `src/despacho_agencia.py` | `DIV-03`, `GAP-03`, `GAP-10`, `GAP-12`, `GAP-19` |
| `05-planilha-projeto-economico-e-roteiros-basa.md` | `src/engine.py`, `src/credit_review.py`, `src/documents.py`, `src/export_xlsx.py`, `backend-java` | `DIV-02`, `DIV-03`, `DIV-05`, `DIV-06`, `GAP-01`, `GAP-02`, `GAP-05`, `GAP-06`, `GAP-09`, `GAP-13`, `GAP-20` |
| `06-declaracoes-termos-comprovacao-e-dossie-spdoc.md` | `src/checklist_documental.py`, `src/export_pacote.py`, `src/despacho_agencia.py` | `DIV-07`, `GAP-11`, `GAP-14`, `GAP-22` |
| `07-incentivos-fiscais-distritos-industriais-to-sics.md` | `src/regional_policies.py`, `src/despacho_agencia.py`, `src/documents.py`, `src/checklist_documental.py`, `src/ai_flows.py` | `DIV-01`, `GAP-01`, `GAP-15`, `GAP-23`, `GAP-24` |

---

## 4. Backlog Priorizado de Fechamento de Gaps (P0 → P3)

Critério de priorização: **(Risco de recusa bancária/jurídica × Impacto nos casos reais do TO) ÷ Esforço**, respeitando estritamente a **invariante do Golden Master** (toda mudança em cálculo é opt-in ou consultiva; bugs de texto/lei são corrigidos de imediato).

### P0 — Críticos (Corrigem Divergência Direta ou Removem Causa #1 de Recusa Bancária)

| ID | Gap / Entrega | Módulos Alvo | Esforço | Critério de Aceite Objetivo |
|---|---|---|---|---|
| `GAP-01` | **Corrigir Leis Estaduais TO + PROSPERAR vs. PROINDÚSTRIA + FINAM/SUDAM (`DIV-01`)** — corrigir `src/regional_policies.py` L5, restringir `PROSPERAR` (Lei 1.355/2002) a Turismo, mapear as 7 leis de ICMS TO por setor/CNAE, incluir `FINAM/SUDAM` (Lei 9.532/1997, guarda `lucro_real`) e alerta transição IBS 2029–2032 | `src/regional_policies.py`, `src/despacho_agencia.py`, `tests/` | P (1 ciclo) | Zero referência a "Lei 1.201/2000" ou PROSPERAR p/ indústria; 7 leis TO + FINAM cobertas por testes unitários; Golden Master intacto |
| `GAP-02` | **Motor `Check_up` BASA (12 Travas Oficiais) + Fix Comprometimento `≤ 70%` (`1,43×`) e Bug "12 anos" (`DIV-02`, `DIV-05`)** — adicionar bloco `checkup_basa` determinístico (12 travas: Giro ≤ 50%, Cap. Social/Endiv ≥ 30%, Rédito/Receita ≥ 10%, TIR `[15%, 35%]`, PN `[5%, 40%]`, Comprometimento `≤ 70%` / PRONAF `≤ 80%`, Receita/LAIR histórico quando informado) + corrigir `"horizonte de 12 anos"` em `src/credit_review.py` L301 | `src/credit_review.py`, `src/engine.py`, `src/documents.py`, `src/export_xlsx.py` | M (1 ciclo) | Bloco `checkup_basa` com 12 itens em `evaluate`/`credit_review`/XLSX; caso com DSCR `1,35×` sinaliza `Insatisfatório` no Check_up BASA; Golden Master intacto |
| `GAP-03` | **Garantias Estruturadas: Inicial vs. Final, Dedução `1,3×` Dívidas em Ser, Pisos por Linha e Escada ROV/Laudo (`DIV-03`)** — separar bens preexistentes, máquinas a adquirir e obras progressivas; deduzir `1,3 × responsabilidades_em_ser_basa_rs`; aplicar `130%` FNO / `100%` hipoteca custeio / `167%` outras / `0–100%` PRONAF; disparar trava ROV (`≤ 500k`), Laudo NBR 14.653 (`> 500k`), Validação BASA (`> 1M`) | `src/despacho_agencia.py`, `src/domain_fco.py`, `src/documents.py` | M (1 ciclo) | Cobertura Inicial exclui obras a construir; dedução `1,3×` testada; limiares R$ 500k e R$ 1M validados em testes |
| `GAP-04` | **Enquadramento de Porte Oficial: Grupo Econômico (`≥ 10%`), Faixa Pequena-Média (`4,8M–16M`) e RABAP Rural (`DIV-04`)** — expandir `src/legal.py` com `rob_grupo_economico_rs`, 6 faixas FNO/BNDES (Médio I `16M–90M`, Médio II `90M–300M`, Grande `> 300M`), redutor de 50% RABAP (6 atividades), regra condomínio e regra 70% cooperativas (1 Grande contamina) | `src/legal.py`, `src/engine.py`, `backend-java/.../LegalFramingService.java` | M (1 ciclo) | Testes cobrindo leite/piscicultura com redutor 50%, cooperativa com 1 Grande, coligada ≥ 10% e faixa R$ 4,8M–16M |
| `GAP-05` | **Entidade & Bloco Opt-in de Endividamento Prévio (Quadro SCR 12 Colunas) + Restritivos na Data do Protocolo** — adicionar `dividas_existentes_scr[]` (12 colunas oficiais + `basa_sn` + `vencido_rs`/`prejuizo_rs`) e `restritivos` (`data_consulta`, `serasa/cadin/ciob/rating AA..H`), deduzindo serviço da dívida prévia do CFADS/CAPAG quando informado e travando `vencido + prejuizo > 0` ou rating `D..H` | `src/engine.py`, `src/credit_review.py`, `src/documents.py`, `src/export_xlsx.py`, `supabase/migrations/` | G (2 ciclos) | Quadro SCR 12 cols renderizado no Definitivo/XLSX; serviço da dívida prévia reduz ICSD/CAPAG no modo opt-in; defaults vazios preservam Golden Master |
| `GAP-06` | **Multi-Participantes & Árvore Societária (Titular, Sócios, Cônjuge, Avalistas, Grupo Econômico)** — entidade aditiva `participantes[]` + `grupo_economico[]` + `capital_social` (autorizado/subscrito/integralizado) alimentando Carta Consulta (Blocos 1–3), Garantias (outorga conjugal) e `FIP_CONTROPER` | `src/engine.py`, `src/domain_fco.py`, `src/documents.py`, `supabase/migrations/` | M (1 ciclo) | Blocos 1–3 da Carta Consulta populados a partir das entidades; outorga conjugal verificada para avalistas e Carta de Anuência |
| `GAP-07` | **Conformidade BASA Ambiental (2026) + Geodésia SIRGAS2000 (NP 440) + Formulário ASG (NP 415) (`DIV-08`)** — expandir `src/socioambiental.py` com validade 90d, vegetação densa `> 0,5 ha`, PDF `≤ 3 MB`, 3 dispensas de CAR, 3 CAR coletivos, coproprietários do CAR + 4 assinaturas LGPD, validador SIRGAS2000 (≥ 6 casas + altitude ortométrica + `.shp`) e bloco opt-in dos 7 pilares ASG | `src/socioambiental.py`, `src/documents.py`, `src/export_pacote.py` | M (1 ciclo) | Validador rejeita coordenadas < 6 casas ou GMS, alerta análise > 90 dias e identifica dispensa/CAR coletivo; testes unitários |

### P1 — Alta Prioridade (Completude Documental, Engenharia, SPDOC e Memorial IA)

| ID | Gap / Entrega | Módulos Alvo | Esforço | Critério de Aceite Objetivo |
|---|---|---|---|---|
| `GAP-08` | **Portfólio Completo das 9 Linhas BASA no Enquadramento** — adicionar PRONAF (13 sublinhas + CAF), Plano Safra/PRONAMP (RBA ≤ R$ 3,5M), BNDES Rural vs. Urbano (alerta IOF), BNDES FINAME (CFI + giro ≤ 30%), FDA/SUDAM, FMM e FUNGETUR (CADASTUR, INPC+5%, usados ≥ 60% vida útil) | `src/legal.py`, `src/checklist_documental.py` | M (1 ciclo) | `match_financing_lines` e `CHECKLIST_DOCUMENTAL` cobrem PRONAF, FUNGETUR, FDA, FMM e FINAME com testes |
| `GAP-09` | **Completude da Carta Consulta BASA (14 Blocos + 4 Anexos Obrigatórios) e Regra dos 6 Meses (`DIV-06`)** — incluir Blocos 2, 3, 8, 12, 13, 14, Produção Atual vs. Projetada, Rédito/Receita, checklist dos 4 anexos (incl. Autorização SCR Res. 5.037/2022) e trava `data_realizacao_contrapartida ≤ 180 dias` + exclusão de terreno da base financiável | `src/documents.py`, `src/engine.py` | M (1 ciclo) | `render_carta_consulta` cobre 14/14 blocos do Roteiro 2021 + 4 anexos |
| `GAP-10` | **Diretrizes de Engenharia Civil Jul/2025: Gatilho > R$ 1,5M, BDI TCU 2.622/2013, Unidades Proibidas e SEINF/TO** — ativar alerta/checklist das 15 peças técnicas quando Construção Civil > R$ 1,5M (segregando silos CFI em Máquinas), calcular/validar BDI TCU (0% adm. direta), bloquear unidades `verba/vb/cj/und/LOTE` (corrigir `domain_fco.py` L199–200), remover células mescladas no CAPEX XLSX e adicionar **SEINF/TO + SICRO** em `cost_reference.py` | `src/cost_reference.py`, `src/credit_review.py`, `src/export_xlsx.py`, `src/domain_fco.py` | G (2 ciclos) | Validador trava BDI > 0% em adm. direta e unidades proibidas; gatilho > R$ 1,5M aciona 15 peças técnicas + 7 cruzamentos |
| `GAP-11` | **Catálogo Completo de Declarações Oficiais (NP 436/438/440/415) e 37 Anexos no `checklist_documental.py`** — incorporar os 8 termos/declarações oficiais (LGPD Apêndice A, Projetista Anexo 2, CVM Anexo 11, Existência Operações Anexo 5, Dispensa CND 3 modelos com trava excludente, Carta de Anuência Anexo 12 c/ cônjuge, Geodésia Anexo 7, Comprovação Parcelas Anexo 5) + 3 balanços/balancete ≤ 60d + sanitário SIF/SIE/SIM (60d pós-obra / 6m protocolo) | `src/checklist_documental.py`, `src/despacho_agencia.py` | M (1 ciclo) | Todos os 8 documentos oficiais e regras condicionais testados em `tests/test_checklist_documental.py` |
| `GAP-12` | **Validador de Nacionalização de Máquinas (≥ 60% / CFI / Vedação Importados > R$ 16M)** — checar código CFI/BNDES e índice de nacionalização por item de máquina; para ROB > R$ 16M exigir exceção válida (Ex-tarifário CAMEX, PPB ou II 0%) e alocar fretes em `Outros Fixos` / montagens em `Instalações` | `src/credit_review.py`, `src/engine.py` | P (1 ciclo) | Item importado sem exceção em projeto com ROB > R$ 16M gera bloqueador/ressalva |
| `GAP-13` | **Modo Opt-in TFC/TLP + Bônus de Adimplência 15% + Sistemas `PRICE/SAC/SAM` + Cálculo de CET (Base 365) (`DIV-05`)** — implementar no motor DAG (opt-in) taxa FNO TFC/FAM em 252 DU, bônus de adimplência 15% efetivo nos juros, `% juros capitalizados na carência`, `PRICE/SAC/SAM` e `CET` determinístico (IOF + FLAT), além do preset `parametros_dms="basa_oficial"` (incl. Embarcações) | `src/engine.py`, `backend-java/.../FcoCalculationEngineService.java` | G (2 ciclos) | Paridade com fórmulas de `MOTOR-OFICIAL-BASA §2–3`; Golden Master legado/corrigido 100% intacto |
| `GAP-14` | **Modo `spdoc_estrito` no Pacote ZIP (`DIV-07`)** — opção em `export_pacote.py` que converte Parecer, Despacho, Pré-Check e Manifesto para `.pdf`, valida a whitelist SPDOC (`pdf/xls/xlsm/dwg/shp/...`) e separa arquivos auxiliares (`.xlsx/.pptx/.json/.txt`) fora das pastas de protocolo | `src/export_pacote.py`, `src/api.py` | M (1 ciclo) | ZIP em `modo="spdoc_estrito"` contém 0 extensões inválidas nas pastas `01..05` |
| `GAP-15` | **Memorial Técnico IA Expandido + Atualização da `NORMATIVE_LITERAL_ALLOWLIST`** — adicionar 5 novas seções token-bound em `src/ai_flows.py` (Socioambiental/ASG, Garantias/SCR, Mercado/Concorrentes, Engenharia/Nacionalização, Incentivos FINAM+TO) e ampliar `NORMATIVE_LITERAL_ALLOWLIST` em `src/guardrails.py` com os 16 diplomas oficiais das notas `01`–`07` | `src/ai_flows.py`, `src/guardrails.py`, `src/documents.py` | M (1 ciclo) | 0 vazamentos numéricos (`scan_numeric_leaks == []`) com citações das leis oficiais; seções renderizadas em HTML/PDF |
| `GAP-16` | **Estimador de Alçadas Decisórias BASA (`CCOA/CCOS/CODG/DIREX/CONSAD`) & Limites RAS (`4%/12%/20% PR`)** — integrar matriz de alçadas de `MOTOR-OFICIAL-BASA §6.4` (incl. `InadAg > 5%` e trava `CCB` para alienação fiduciária) no `despacho_agencia.py` e no `credit_review.py` | `src/despacho_agencia.py`, `src/credit_review.py` | P (1 ciclo) | Alçada sugerida e instrumento (`CCB`/`CCR`) exibidos na minuta de despacho e validados por testes |

### P2 — Média Prioridade (Crédito Rural Completo, `FIP_CONTROPER`, Histórico Contábil e Pós-Contratação)

| ID | Gap / Entrega | Módulos Alvo | Esforço | Critério de Aceite Objetivo |
|---|---|---|---|---|
| `GAP-17` | **Entidade Imóveis Rurais + Glebas + Multi-Destinações SICOR + Adaptador `generate_fip_controper_payload(v03\|v04)`** — espelhar contrato oficial `json_FIP_CONTROPER_modelo_03/04` (preservando `receitaBrutalAgropecuaria`, `codigofaseCiclo`, árvore 3 níveis `orcamentoAplicacao`, `glebas[].vertices[]`) mantendo `generate_efno_payload()` v2.0 retrocompatível | `src/documents.py`, `src/domain_fco.py`, `supabase/migrations/` | G (2 ciclos) | Payload gerado valida contra o schema real dos JSONs `m03` e `m04` |
| `GAP-18` | **Modo Rural & PRONAF no Motor (Reserva Técnica 3%, RBC, Suporte Forrageiro por Bioma, Piscicultura, PROAGRO)** — implementar particularidades do Roteiro Rural 2017 e PRONAF Consolidado V1.1 (Reserva Técnica 3%, manutenção familiar, juros sobre déficit de caixa, RBC, conversão 1:2 piscicultura, limite área legal por bioma 20%/65%, bloqueio seguro prestamista financiado) | `src/engine.py`, `src/credit_review.py` | G (2 ciclos) | Cenário rural/PRONAF calcula RBC, valida suporte forrageiro e aplica travas 60%/80% |
| `GAP-19` | **NCG Completa (`Cap-Giro` 300 DU Produtos em Processo + Peças Reposição + Giro Existente)** — adicionar opt-in de estoque em processo (base 300 dias), peças de reposição e abatimento de giro preexistente (Ativo Circulante do último balancete) | `src/engine.py`, `src/export_xlsx.py` | P (1 ciclo) | Paridade com `Cap-Giro` / `Mem-Cal2`; defaults 0 preservam Golden Master |
| `GAP-20` | **Histórico Contábil PJ (3 Balanços + DRE + Balancete ≤ 60d/90d + Índices `An_Fin`)** — tabela/bloco para empresas em operação com cálculo automático de Liquidez (Geral/Corrente/Seca), Endividamento e travas #8/#9 do `Check_up` | `src/domain_fco.py`, `src/documents.py`, `src/export_xlsx.py` | M (1 ciclo) | Alerta de balancete vencido (> 60d emp. / > 90d rural) + tabela `An_Fin` no Definitivo/XLSX |
| `GAP-21` | **Enriquecimento dos 139 Municípios TO com `codigo_municipio_bacen` e `modulo_fiscal_ha`** — cruzar base INCRA/Bacen em `src/territorial.py` para destravar validação automática de 4 módulos fiscais (PRONAF) e chave `codigoMunicipioBacen` no `FIP_CONTROPER` | `src/territorial.py`, `tests/` | P (1 ciclo) | 139/139 municípios TO com `codigo_ibge`, `codigo_bacen` e `modulo_fiscal_ha` |

### P3 — Baixa Prioridade / Pós-Contratação & Fluxos Estaduais Complementares

| ID | Gap / Entrega | Módulos Alvo | Esforço | Critério de Aceite Objetivo |
|---|---|---|---|---|
| `GAP-22` | **Módulo de Pós-Contratação: Comprovação de Liberação de Parcelas (`Anexo 5` Rural/Não-Rural) e Agenda do Projetista (`Anexo 2`)** — gerador de planilhas Excel no layout oficial (9 cols Não-Rural / 14 cols Rural, bloqueado p/ FDA) + alertas de relatórios de visita (3/safra custeio, 1/ano investimento, prazo ≤ 15 dias) | `src/export_xlsx.py`, `src/processos.py` | M (1 ciclo) | Export XLSX `Anexo 5` válido + lembrete de visitas na esteira de processos |
| `GAP-23` | **Fluxo SICS-TO / Distritos Industriais (`CDE-TO` Lei 1.799/2007 + Res. 01/2026)** — checklist e dossiê de Fase Preliminar e Fase Habilitatória (dependendo da 2ª passada de raspagem dos 10 arquivos `central.to.gov.br/download/*`) | `src/checklist_documental.py`, `src/documents.py` | M (após 2ª passada) | Checklist CDE-TO + requerimento de área industrial gerados a partir das fontes primárias |
| `GAP-24` | **Paridade Completa DTO Java (`FcoProjectInputs.java` 80 → 84+ campos)** — sincronizar os 4 campos recentes de transição RTC e os novos blocos opt-in da Onda 1 no backend Java 21 para manter paridade estrita | `backend-java/.../FcoProjectInputs.java`, `FcoCalculationEngineService.java` | M (contínuo) | `mvnw test` 100% verde + `/health/parity` `PASS` (`diff = 0.0`) |

---

## 5. Dependências Externas e Lacunas de 2ª Passada de Raspagem

Conforme registrado em `obsidian-vault/Desenvolve TO/conhecimento/MOC-CONHECIMENTO-OFICIAL.md`, há **3 conjuntos de documentos primários** ainda não baixados na 1ª passada de raspagem que devem ser incorporados em uma 2ª passada antes de implementar `GAP-23` e refinar tetos/encargos por sublinha (`GAP-08`):

1. **SICS-TO (`https://central.to.gov.br/download/*`) — 10 arquivos sem extensão na URL:** `EBOOK - LEIS DE INCENTIVOS FISCAIS completo.pdf` (`290298`), `ROTEIRO DE PROJETO DE VIABILIDADE ECONOMICO E FINANCEIRO.docx` (`290300`), `CARTA CONSULTA.docx` (`290302`), `RESOLUÇÃO CDE-TO 01.2026` (`482883`), `RELAÇÃO DOCUMENTOS FASE HABILITATÓRIA.pdf` (`482884`), `Lei 1.799/2007` (`463867`), `Decreto 3.076/2007` (`463865`), `REQUERIMENTO SOLICITAÇÃO DE AREA INDUSTRIAL.xls` (`463864`), `ROTEIRO DISTRITOS INDUSTRIAIS.docx` (`463866`) e `Carta-SICS-FINAL.pdf` (`247938`).
2. **BASA — Documentos `.odt` e subpáginas de encargos 2026:** `ROTEIRO_CARTA_CONSULTA_2026_899d391096.odt` (para confrontar eventuais mudanças frente ao Roteiro 2021) e as subpáginas individuais das **8 linhas FNO** (`/linhas-de-fomento/fno/*`) e **13 linhas PRONAF** (`/pronaf/*`) com taxas/prazos vigentes do exercício.
3. **Programação Financeira FNO 2026 (encargos e limites vigentes):** confrontar as faixas históricas da `Planilha_projeto_economico_2018.xls` com os tetos atualizados do exercício 2026/2027 antes de codificar limites fixos em `GAP-04` e `GAP-08`.

---

## 6. Referências Cruzadas

- **Conhecimento Consolidado (`DTO-KB-1`):** `obsidian-vault/Desenvolve TO/conhecimento/{MOC-CONHECIMENTO-OFICIAL,01-linhas-fomento-basa-elegibilidade,02-sistemas-projetista-amazonia-rural-e-pronaf,03-basa-ambiental-socioambiental-fisa-asg-geodesia,04-diretrizes-engenharia-construcao-civil-maquinas-e-avaliacao,05-planilha-projeto-economico-e-roteiros-basa,06-declaracoes-termos-comprovacao-e-dossie-spdoc,07-incentivos-fiscais-distritos-industriais-to-sics}.md`
- **Engenharia Reversa do Motor (`DTO-RE-1`):** [`docs/design/MOTOR-OFICIAL-BASA.md`](./MOTOR-OFICIAL-BASA.md)
- **Modelo de Dados Oficial (`DTO-RE-2`):** [`docs/design/MODELO-DADOS-OFICIAL-BASA.md`](./MODELO-DADOS-OFICIAL-BASA.md)
- **Código Auditado:** `src/engine.py`, `src/legal.py`, `src/regional_policies.py`, `src/domain_fco.py`, `src/checklist_documental.py`, `src/socioambiental.py`, `src/credit_review.py`, `src/despacho_agencia.py`, `src/documents.py`, `src/ai_flows.py`, `src/guardrails.py`, `src/export_xlsx.py`, `src/export_pacote.py`, `src/cost_reference.py`, `backend-java/src/main/java/br/gov/to/desenvolve/fco/dto/FcoProjectInputs.java`
