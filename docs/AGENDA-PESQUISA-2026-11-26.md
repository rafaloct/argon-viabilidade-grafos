# Desenvolve TO — Itens Prioritários 2026 para `obsidian-vault/Fila-Auto-desenvolvimento.md`

> Derivado da execução da agenda de pesquisa técnica em **2026-11-26**. Cada item está estruturado para consumo direto pelo loop autônomo (1 tarefa por ciclo, com âncoras de arquivo, critérios de aceite testáveis e tag `#manual` apenas onde há ação humana/console).

---

## Pendentes (Autônomos)

- [ ] **FILA-PII-01 — Endurecer detecção e pseudonimização de PII brasileiro no pipeline LLM**
  - **Âncoras:** `src/guardrails.py`, `src/ai_flows.py`, `tests/`
  - **Por que agora:** Benchmark brasileiro com `Microsoft Presidio` + `spaCy pt_core_news_sm` detectou apenas 6/11 PIIs, falhando totalmente em CPF, CNPJ e placa Mercosul e trocando RG por `PERSON` e cartão por `LOCATION` ([candido.ai](https://candido.ai/blog/presidio-pii-brasileiro)).
  - **Escopo:**
    - Adicionar `PatternRecognizer` customizados com validação de dígito verificador (`validate-docbr`) para CPF, CNPJ, RG, CNH, PIS e placa Mercosul (custo medido de +0,16 ms em textos curtos).
    - Implementar token vault efêmero por requisição para re-hidratação local pós-LLM e manter bloqueio de modelos `:free` quando PII for detectado.
    - Garantir contrato ZDR (*Zero Data Retention*) documentado nos provedores pagos usados com pseudonimização reversível (LGPD art. 12/13).
  - **Critério de aceite:** Suíte unitária cobrindo 100% dos 11 casos brasileiros (com e sem pontuação) sem falsos negativos nem reclassificação indevida; zero regressão em `tests/audit/`.

- [ ] **FILA-XLSX-01 — Pré-calcular cache de fórmulas nos workbooks `.xlsx` via LibreOffice headless**
  - **Âncoras:** `src/export_xlsx.py`, `src/export_pacote.py`, `Dockerfile`, `tests/`
  - **Por que agora:** Nem `openpyxl` nem `xlsxwriter` avaliam fórmulas ao salvar; visualizadores web/móveis e parsers `data_only=True` exibem `0` ou `None` em células com fórmula ([office-xlsx](https://verified-skill.com/skills/deepseek-ai/deepseek-harness/office-xlsx)).
  - **Escopo:**
    - Incluir etapa pós-geração executando `soffice --headless --convert-to xlsx` (com perfil temporário isolado em `/tmp` e timeout) sobre o workbook gerado antes de empacotar no ZIP ou retornar via `/projects/{id}/export/xlsx`.
    - Alinhar estrutura de abas ao [FAST Standard 02c](https://fast-standard.org/wp-content/uploads/2019/10/FAST-Standard-02c-July-2019.pdf) (separação explícita Inputs / Workings / Outputs, bloco de Checks no topo, zero constantes hardcoded em fórmulas).
  - **Critério de aceite:** Teste automatizado abre o `.xlsx` gerado com `openpyxl.load_workbook(..., data_only=True)` e valida que KPIs críticos (VPL, TIR, ICSD, Usos == Fontes) possuem valores cacheados não nulos e coerentes com `engine.py`.

- [ ] **FILA-PARITY-01 — Alinhar arredondamento `HALF_EVEN` Python×Java e expandir corpus diferencial multi-preset**
  - **Âncoras:** `src/engine.py`, `src/java_bridge.py`, `backend-java/`, `tests/`
  - **Por que agora:** Python `float` acumula erro binário em 6–10 anos × 120 nós, e divergência entre `ROUND_HALF_EVEN` (Python `Decimal`) e `RoundingMode.HALF_UP` (Java) quebra a paridade do Strangler Fig ([Arredondamento bancário — ABNT NBR 5891](http://blog.mhavila.com.br/2019/08/10/arredondamento-bancario/)).
  - **Escopo:**
    - Padronizar precisão intermediária estendida (`Decimal(prec=28, rounding=ROUND_HALF_EVEN)` em Python e `BigDecimal(MathContext.DECIMAL128)` + `RoundingMode.HALF_EVEN` em Java), quantizando `0.01` apenas nas fronteiras contábeis e eliminando `Decimal(float)`.
    - Criar gerador `hypothesis` produzindo corpus sintético JSONL cobrindo os 8 presets do Tocantins + casos de borda (`0.005`, `0.015`, múltiplas inversões de sinal) executado em paralelo em `pytest` e `jqwik` ([Hypothesis](https://hypothesis.readthedocs.io/en/latest/stateful.html); [jqwik](https://jqwik.net/docs/current/user-guide.html)).
  - **Critério de aceite:** 100% de paridade em valores monetários finais (tolerância `0.00`) entre Python e Java nos 8 presets e no corpus diferencial em CI; `/health/parity` registra taxonomia de diffs (`value_diff`, `missing_field`, `type_mismatch`).

- [ ] **FILA-RTC-01 — Migrar tabelas normativas para modelagem bitemporal e contabilização IBS/CBS por fora (2026–2033)**
  - **Âncoras:** `supabase/migrations/`, `src/rtc_tables.py`, `src/cost_reference.py`, `src/fomento_sources.py`, `src/engine.py`
  - **Por que agora:** 2026 é o ano-teste da CBS (**0,9%**) e do IBS (**0,1%**) conforme [LC 214/2025](https://www.planalto.gov.br/ccivil_03/leis/lcp/lcp214.htm) e [LC 227/2026](https://www.planalto.gov.br/ccivil_03/leis/lcp/lcp227.htm) ([RFB](https://www.gov.br/receitafederal/pt-br/acesso-a-informacao/acoes-e-programas/reforma-tributaria-do-consumo/entenda)); pela **OT CFC nº 1/2026**, IBS e CBS são cobrados *por fora* da receita líquida e créditos recuperáveis ficam fora do custo do estoque/imobilizado ([Buscador NCM / OT CFC 1/2026](https://buscadorncm.com.br/reforma/contabilizacao-ibs-cbs)).
  - **Escopo:**
    - Criar migration adicionando `valid_at tstzrange`, `tx_at tstzrange`, `EXCLUDE USING gist (chave WITH =, valid_at WITH &&)` (`btree_gist`), `source_url`, `normative_act`, `payload_sha256` e `revalidate_after` ([PostgreSQL 19 Temporal Tables](https://www.postgresql.org/docs/19/ddl-temporal-tables.html)).
    - Ajustar os nós `iva_*` em `src/engine.py` para refletir cálculo por fora na DRE e conta separada de crédito a apropriar no fluxo de caixa/NCG.
  - **Critério de aceite:** Migration aplicada sem overlap de vigência (teste de constraint GiST falhando em inserção sobreposta) e testes unitários cobrindo 2026 (ano-teste) e a rampa 2027–2033.

- [ ] **FILA-WA-01 — Consolidar mensagens WhatsApp e migrar coleta estruturada para WhatsApp Flows**
  - **Âncoras:** `integrations/desenvolveto-missing-inputs.n8n.json`, `integrations/desenvolveto-whatsapp-inbound.n8n.json`, `src/api.py`, `supabase/migrations/`
  - **Por que agora:** Desde **01/10/2026**, a Meta cobra por mensagem entregue também em mensagens `service` dentro da janela de 24h ([Meta WhatsApp Pricing](https://developers.facebook.com/documentation/business-messaging/whatsapp/pricing/non-template-messages)); **WhatsApp Flows** entregam 2–3x mais conclusão que links externos ([Meta WhatsApp Flows](https://developers.facebook.com/documentation/business-messaging/whatsapp/flows); [AiSensy](https://m.aisensy.com/blog/whatsapp-forms-vs-google-forms/)).
  - **Escopo:**
    - Persistir máquina de estados `whatsapp_collection_sessions` no PostgreSQL (fora do n8n) com `window_expires_at`, `session_ttl_at`, `reengagement_attempts` e reconciliação de `project_id` validada contra `project_operadores`.
    - Agrupar perguntas faltantes em blocos enxutos ou telas de WhatsApp Flows (3–5 telas) e devolver valores monetários informais por extenso (`num2words(val, lang='pt_BR')`) para confirmação em 1 mensagem.
  - **Critério de aceite:** Teste de fluxo ponta-a-ponta comprovando redução do número de mensagens enviadas por sessão de coleta, idempotência por `key.id` do webhook e bloqueio de anexos sem vínculo válido em `project_operadores`.

- [ ] **FILA-FINOPS-01 — Mover budget gate LLM para estado compartilhado (Postgres/Redis) com circuito fail-closed**
  - **Âncoras:** `src/aws_bedrock.py`, `src/api.py`, `tests/`
  - **Por que agora:** O estado de gasto em disco local (`_spend_state_path`) se perde em redeploys e diverge entre réplicas Dokploy, além de AUD-MET-19 apontar risco *fail-open* em `NaN`.
  - **Escopo:**
    - Substituir persistência em arquivo local por tabela transacional no PostgreSQL (ou Redis) contabilizando gasto por `tenant_id`, `feature` e provedor, com bloqueio *fail-closed* em caso de erro de leitura ou `NaN`.
    - Adicionar circuit breaker por provedor e metadados por requisição nos logs de invocação do Bedrock ([AWS Bedrock Cost Management](https://docs.aws.amazon.com/bedrock/latest/userguide/cost-management.html)).
  - **Critério de aceite:** Teste simulando 2 processos concorrentes + falha de banco/valor `NaN` comprovando bloqueio *fail-closed* e contagem compartilhada exata.

---

## Bloqueadas — exigem ação humana (`#manual`)

- [ ] **FILA-FINOPS-02 `#manual` — Atualizar filtros do AWS Budgets e Cost Anomaly Detection para incluir `AWS Marketplace`**
  - **Âncoras:** `infra/aws/cloudformation-desenvolveto-sa-east-1.yaml`
  - **Por que agora:** Modelos 3P no Bedrock (Anthropic Claude) são faturados sob `AWS Marketplace`, não sob `Amazon Bedrock` ([Economize Bedrock Pricing 2026](https://www.economize.cloud/blog/aws-bedrock-pricing/)). Embora o Cost Anomaly Detection passe a cobrir modelos 3P automaticamente desde 19/08/2026 ([AWS What's New Ago/2026](https://aws.amazon.com/about-aws/whats-new/2026/08/aws-cost-anomaly-detection-bedrock-3P/)), o `AWS Budgets` de US$ 200 precisa incluir explicitamente o serviço `AWS Marketplace`.
  - **Ação humana:** Atualizar template CloudFormation / console AWS Budgets adicionando `AWS Marketplace` ao filtro de custo e ativar tags de alocação de custo (`project`, `feature`, `tenant_id`).

## Onda 2 — Núcleo financeiro R4–R12 (injetada 2026-11-26, sequência do loop)

### FILA-TIR-01 — TIR multi-raiz + TIRM canônica (R5)
Objetivo: substituir o cálculo atual de TIR por `scipy.optimize.brentq`;
quando o fluxo de caixa tiver mais de uma inversão de sinal, emitir
`MULTIPLE_IRR_WARNING` no resultado e reportar a TIRM (MIRR) como métrica
bancária canônica. Convergir Python (`src/engine.py`/`src/money.py`) e Java
(`backend-java/`) — shadow/golden master devem refletir a mesma decisão.
Aceite: teste com fluxo multi-raiz sintético emite warning + TIRM; fluxo
simples permanece bit-a-bit; `pytest` verde.

### FILA-DEPR-01 — Depreciação IN RFB 1.700/2017 (R8)
Objetivo: tabela versionada `item CAPEX → classe de depreciação` conforme
IN RFB 1.700/2017 — edificações 4% a.a., máquinas 10% (20% ind. química),
TI/autos 20%, tratores/caminhões 25%, aves 50% — com depreciação pro-rata
mensal a partir da entrada em operação. Mapear presets TO existentes
(`src/capex_extract.py`, presets de custo) para as classes.
Aceite: depreciação mensal de 1 caso confere com cálculo manual; tabela
versionada no repo; `pytest` verde.

### FILA-FNO26-01 — FNO 2026: faixas, adimplência e tarifas BASA (R9)
Objetivo: incorporar as 6 faixas de porte da Programação Financeira FNO
2026; toggle de cenário para o bônus de adimplência de 15%
(Lei 10.177/2001 — Projecap); tarifas BASA parametrizadas (análise até
1,25% e avaliação de garantias até 0,5%, teto R$ 50 mil) refletidas no
demonstrativo de custos/fontes.
Aceite: toggle altera resultado do cenário; tarifas aparecem no output;
`pytest` verde.

### FILA-FLEUR-01 — Fleuriet mensal NCG/ST (R6)
Objetivo: calcular `NCG = ACC − PCC` e `ST = CDG − NCG` mês a mês no motor;
alertar efeito tesoura (`ST < 0` com `ΔNCG > ΔCDG`) e levar `ΔNCG` ao
CFADS. Expor série mensal no memorial/export (`src/sheet_sections.py`,
`src/export_xlsx.py`).
Aceite: série mensal presente nos outputs; alerta dispara em cenário
sintético de tesoura; `pytest` verde.

### FILA-QMC-01 — Sobol + QMC scramble + sanidade CNAE×NCM (R10–R12)
Objetivo: substituir análise de sensibilidade OAT por índices de Sobol
(SALib) e Monte Carlo por `scipy.stats.qmc.Sobol(scramble=True)` com
`N = 2^m` (2048/4096) + amostras antitéticas; validar CNAE×NCM e faixas
setoriais via CNAE 2.0 e PIA/PAC IBGE (tabela versionada).
Aceite: OAT substituído por Sobol; N sempre potência de 2; validação
CNAE×NCM presente nos presets; `pytest` verde.

### FILA-MENSAL-01 — Motor nativo em meses t=0..120 (R4)
Objetivo (maior da onda — executar por último): rodar o motor de projeção
em meses (`t = 0..120`) em vez de apenas anos; parametrizar convenção de
contagem (`30/360`, `ACT/365`, `BUS/252` — Santander MaM) e modo de juros
na carência (`PAY_INTEREST` vs `CAPITALIZE`). Manter saída anual
reconciliável com a soma/derivação do mensal.
Aceite: resultado anual reconcilia com o mensal dentro da tolerância
contábil; convenção parametrizada coberta por teste; golden master
atualizado conscientemente com justificativa no commit.

## Onda 3 — Rules-as-Code, Crédito, documentos e UX (injetada 2026-11-27)

### FILA-RULES-01 — Regras FNO versionadas em YAML/JSON (R13–R14)
Objetivo: versionar as regras FNO/programa em arquivos YAML/JSON com
`effective_from`/`effective_to` e SHA-256 dos PDFs/atos oficiais de origem,
inspirado no modelo temporal OpenFisca/Akoma Ntoso. Loader com validação
de vigência (regra expirada não se aplica) e teste de integridade de hash.
Âncoras prováveis: `src/engine.py`, `src/connectors_bcb.py` (padrão de
fonte versionada), novo `src/rules_fno.py` + `rules/fno/*.yaml`.
Aceite: regra fora de vigência é ignorada; hash divergente falha fechado;
`pytest` verde.

### FILA-CREDIT-01 — Score de prontidão 5Cs + Altman Z'' (R15)
Objetivo: estender `src/credit_review.py` com score de prontidão de
protocolo usando indicadores dos 5Cs e Altman Z'' para empresas privadas.
Saída: score 0–100 + classificação + justificativa por indicador no
checkup/memorial. Thresholds parametrizados e documentados.
Aceite: score calculado em caso sintético; justificativa por indicador
presente; `pytest` verde.

### FILA-GARANT-01 — Piso de garantia FNO 130% + dedução SCR no CFADS (R18–R21)
Objetivo: formalizar piso de garantia FNO de 130% com referência a laudos
NBR 14653 e dedução obrigatória do serviço de dívida prévia (SCR) no
CFADS. Estender `src/endividamento_scr.py`/`src/engine.py` — flag opt-in
para não quebrar Golden Master (mesmo padrão FILA-MENSAL-01).
Aceite: cenário com SCR deduz CFADS corretamente; piso 130% validado;
`pytest` verde + GM intacto.

### FILA-SOCIO-01 — Pré-check socioambiental CAR/SIRGAS2000/grupos (R15)
Objetivo: formalizar regras de CAR, coordenadas SIRGAS2000 e enquadramento
de grupos econômicos/cooperativas (ROB/RABAP) no pré-check socioambiental
(`src/checkup_basa.py` ou módulo afim). Regras determinísticas com saída
de conformidade/não-conformidade + evidência.
Aceite: casos sintéticos conforme/não-conforme cobertos por teste;
`pytest` verde.

### FILA-EXTR-01 — Extração estruturada com confiança + confirmação extenso (R22)
Objetivo: avaliar gap restante do R22 após FILA-WA-01 (num2words já entrou):
extração via Instructor/Pydantic com `low_confidence_fields`, pré-reparo
confident-extract offline e valores monetários por extenso (num2words
pt_BR) para confirmação. Se WA-01 já cobriu o essencial, entregar o que
faltar + testes de confiança.
Aceite: campo de baixa confiança é sinalizado; valor por extenso confere;
`pytest` verde.

### FILA-EFNO-01 — Pacote e-FNO completo + cópia campo-a-campo (R29)
Objetivo: como não há API pública e-FNO no BASA, gerar pacote completo
(PDF + XLSX + checklist) e botões de cópia campo-a-campo na UI do portal
e-FNO. Estender `src/export_pacote.py`/`src/documentos_guia.py` +
`src/static_index.html`.
Aceite: checklist e-FNO presente; cópia campo-a-campo funcional na UI;
`pytest` verde.

### FILA-NARR-01 — Narrativas slot-filling + verificador numérico (R32)
Objetivo: narrativas geradas por slot-filling estrito vinculado a nós do
DAG; polimento LLM (quando usado) submetido a verificador numérico
pós-geração — número na narrativa deve existir no DAG ou ser marcado.
Âncoras: `src/documents.py`, `src/bot_brain.py`, `src/ai_flows.py`.
Aceite: narrativa gerada sem LLM é determinística; número inventado é
bloqueado pelo verificador; `pytest` verde.

### FILA-CYTO-01 — Cytoscape compound nodes + upstream trace (R39)
Objetivo: no DAG Cytoscape, agrupar nós por bloco contábil via compound
nodes com layout CoSE; modo "explique este número" exibindo só o subgrafo
ancestral (upstream trace). Frontend em `src/static_index.html` +
`src/static/` JS.
Aceite: agrupamento visível; upstream trace filtra subgrafo ancestral;
teste JS/pytest do endpoint de trace; `pytest` verde.

### FILA-STRAN-01 — Corpus Strangler Python×Java 5k–20k cenários (R42–R43)
Objetivo (maior da onda — por último): expandir o golden master do Charque
para corpus sintético JSONL de 5k–20k cenários com `hypothesis` executado
em paralelo contra Python e Java (jqwik), padrão GitHub Scientist — corte
somente após 100% paridade financeira e ≥99,99% geral por 7–14 dias.
Âncoras: `backend-java/`, `tests/` corpus diferencial existente do
FILA-PARITY-01.
Aceite: corpus JSONL gerado e versionado; harness paralelo roda; relatório
de paridade emitido; `pytest`/CI verdes.
