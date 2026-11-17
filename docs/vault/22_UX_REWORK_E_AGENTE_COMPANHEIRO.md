# 22 — Rework de UX/Usabilidade e Agente Companheiro (M-series UX)

> Especificação estruturada a partir de auditoria da base teórica do produto +
> revisão sistemática de práticas de mercado (govtech, agritech, assistentes
> conversacionais). Objetivo: produto formalmente rigoroso **e** preenchível
> por quem tem baixa familiaridade digital.

## 1. Veredito sobre a base teórica — SIM, validada e auditada

O sistema **já opera sobre referencial explícito**, verificado em
`15_AUDITORIA_CIENTIFICA_MOTOR_FINANCEIRO.md` (M26/M27) e
`05_ENQUADRAMENTO_LEGAL_E_FOMENTO.md`:

| Dimensão | Referencial | Status |
| :--- | :--- | :--- |
| Matemática financeira | Fleuriet (NCG), UNIDO COMFAR III, Gitman, Tesouro Nacional (WACC), ABNT NBR 14653-4 | ✅ auditado empiricamente (TIR por bisseção ≡ Newton-Raphson; golden master preservado) |
| Prática bancária | World Bank PPP Guide (DSCR/ICSD piso 1,30), Bodmer Debt Sizing, normas FNO/BASA, Res. CMN 4.889/2021 | ✅ |
| Fiscal/contábil | IN RFB 1.700/2017 (vidas úteis), regimes IRPJ/CSLL/LP/Simples (LC 123/2006), Reforma Tributária EC 132/2023 + LC 214/2025 | ✅ com cronograma 2026→2033 |
| Legal/fomento | Lei 7.827/1989 (FNO/FCO), Lei 13.999/2020 (Pronampe/FGO), BNDES Finame, FINEP, PROSPERAR/PROINDÚSTRIA (TO) | ✅ `src/legal.py` |
| Anti-alucinação IA | Token binding `[ref: nó]`, Leak Detector, pseudonimização LGPD, `REQUIRES_CONFIRMATION` | ✅ `src/guardrails.py` + `19_CAMADA_IA` |

**Lacuna real identificada:** a fundamentação existe nos docs e no código,
mas **não é visível para o usuário leigo** no momento do preenchimento —
exatamente onde a confiança se constrói ou se perde.

## 2. O que a pesquisa sistemática mostrou (fontes)

### Govtech / benefícios públicos
- **US DoL CX principles**: linguagem simples, perguntas condicionais
  (só o relevante), ajuda **contextual inline** — não FAQ destacada.
- **Redesenho galês (Digital Public Services Wales)**: 1 pergunta por tela,
  lógica condicional → **73% menos perguntas**, tela de revisão antes de
  enviar, pré-checagem de elegibilidade com dados mínimos.
- **WIC USDA toolkit**: fluxo de 6 estágios (intro → elegibilidade → dados →
  opcional → revisão → confirmação), estimativa de tempo upfront,
  recuperação de erro orientada.
- **Code for America**: explicar **por que** cada dado sensível é pedido;
  marcar obrigatório vs opcional; reforçar segurança em perguntas de
  ansiedade (renda, dívidas, garantias).
- **Child Care TA**: progresso de etapa visível, validação inline,
  "o que acontece depois" explícito.

### Fintech para pequenos negócios
- **Qapital**: onboarding linear de 40+ telas → drop-off massivo; solução =
  **progressive disclosure** (mostrar o essencial, revelar o resto sob demanda).
- **CashFlowTool**: conceito "key inflows/outflows" — declutter, foco no que
  move o caixa; o resto agrupado.
- **Fidelity wizard / BizPlanner**: wizard de 3 passos, linguagem de
  resultado ("quanto preciso captar", "quando empato"), cenários what-if.

### Agritech / baixa literacia digital (Brasil)
- **Embrapa (app certificação orgânica)**: usuário real não reconhece ícone
  de disquete nem sabe que caixa de texto é pra digitar; medo de roubo de
  dados; preferência por áudio e linguagem oral.
- **Estudo Springer (86 diretrizes, apps agrícolas BR)**: 304 violações em
  apps analisados — falta de voz, documentação e canal de contato humano.
- **RAImundo (Embrapa×AZap)** e **JÃO iAGRO**: assistentes WhatsApp nativos
  com **6–10 mil usuários/dia**, áudio→resposta, respostas **com fonte
  citada**, memória de contexto ("conte uma vez, ele lembra").
- **Emater-DF Extensionista Digital**: WhatsApp + escalonamento para
  extensionista humano quando a IA não resolve.
- **Code for America (chatbot benefits)**: começar simples (templates ok),
  opções clicáveis, vocabulário do usuário (não jargão interno), fluxo
  lógico por frequência de dúvidas, **sempre escalar para humano**.
- **USA.gov chatbot**: para serviços de alto risco, fluxo **conversacional
  > busca**; cadeias de parâmetros como guardrail; fluxos guiados com
  gatilhos; **projetar para falha** com rotas de saída claras.
- **ACM FAccT 2025 (value-driven design)**: autonomia do cidadão,
  escalonamento humano, proteção de dados como requisitos, não opcionais.

## 3. Rework de UX — 6 pilares propostos

### P1 — Camada de linguagem (plain language)
- Dicionário de tradução jargão→vocabulário do produtor: "NCG" →
  "quanto de dinheiro fica parado no giro"; "DSCR/ICSD" →
  "folga de caixa para pagar o banco" (Bodmer: DSCR 1,30 ≈ tolera queda de
  ~23% no caixa); "TIR" → "rentabilidade do projeto".
- Todo rótulo técnico carrega `title`/popover com a explicação em 1 frase.
- Implementação: `src/plain_language.py` (mapa estático auditável) +
  cobertura obrigatória nos labels de `static_index.html`.

### P2 — Wizard progressivo em vez de formulário monolítico
- `static_index.html` (7.700 linhas) vira **stepper**: Etapas
  Identificação → Enquadramento → Engenharia de custos → Financeiro →
  Documentos → Revisão, com barra de progresso e "voltar/avançar".
- **Perguntas condicionais**: porte/segmento/município escondem campos
  irrelevantes (padrão Welsh — meta: reduzir >50% dos campos visíveis por
  perfil).
- Mobile-first: o produtor preenche no celular; WhatsApp é o canal real.

### P3 — Ajuda contextual + "por que pedimos isso"
- Cada campo sensível (faturamento, dívidas, garantias, sócios) ganha
  card inline: por que é necessário, onde encontrar ("fature os últimos
  12 meses no seu bloco de notas"), exemplo preenchido.
- Exercícios de pensamento por etapa: ex. engenharia de custos →
  "some quanto você gasta de ração, frete e embalagem por saco";
  financeiro → "qual mês do ano sua conta aperta mais?".

### P4 — Entrada multimodal já existente, agora exposta
- `audio_transcribe.py` + `extract_mvps_from_transcript` (já existem!) →
  botão "falar em vez de digitar" por seção; transcrição revisável antes
  de aplicar.
- Foto de documento → `ocr_local.py`/`capex_extract.py` → pré-preenche
  campos com badge "conferir".

### P5 — Revisão e expectativa
- Tela final estilo WIC: resumo por seção, pendências destacadas, estimativa
  de próximos passos ("seu plano fica pronto para protocolo quando X").
- Exportações existentes (HTML/PDF/XLSX) ganham capa "como usar este
  documento no banco".

### P6 — Presença de confiança
- "Quem faz / quem valida": selo do referencial (auditoria M26, leis
  citadas) visível na UI — o rigor teórico vira argumento de venda.
- Canal humano sempre visível (WhatsApp do TDS) — requisito FAccT/Emater.

## 4. Agente Companheiro — arquitetura proposta

Três camadas, todas reaproveitando infra existente:

### Camada A — Coach contextual no formulário (in-app)
- Painel lateral/inline que lê o **estado do DAG** do projeto
  (`/projects/evaluate` já retorna nós + `alertas_integridade`).
- Sugestões determinísticas por nó pendente: qual documento falta, qual
  campo correlacionado precisa de confirmação, exercício de pensamento
  da etapa.
- Implementação inicial **sem LLM** (templates por nó — padrão Code for
  America "start small"); LLM só para reformular.

### Camada B — Companion conversacional (WhatsApp)
- O bot RAG já existe (`7Z1ybqdVCr91gxKm` + `tdsRagWorker001`) mas a
  resposta IA falha com AnythingLLM 404 sob carga do VPS.
- **Curto prazo**: corrigir AnythingLLM (workspace `tds` + LanceDB) e
  dar ao bot **contexto do projeto**: lookup por telefone → projeto →
  próximos passos personalizados ("você está na etapa de documentos,
  falta o balanço").
- **Médio prazo**: migrar o cérebro do bot de AnythingLLM para
  **Bedrock** (`src/aws_bedrock.py` já tem cadeias por tier + guardrails)
  com RAG via pgvector/Supabase — reduz dependência do VPS saturado e
  unifica o provedor de IA do ecossistema.
- Guardrails obrigatórios (já implementados): pseudonimização LGPD,
  respostas com fonte, escalonamento humano, "não sou contador/jurídico".

### Camada C — Exercícios de pensamento guiados
- Fluxo conversacional no WhatsApp: o agente faz **uma pergunta por vez**
  (padrão conversacional > formulário para base rural), valida a resposta,
  e alimenta o DAG via `/projects/evaluate` ou `extract_mvps_from_transcript`.
- Ex.: "Quanto você vende de [produto] por safra?" → "E qual o preço médio
  de venda?" → sistema calcula faturamento estimado e mostra o resultado
  parcial — **feedback imediato é o que retém o usuário** (padrão Monit/
  CashFlowTool).

## 5. Sequência de implementação proposta (alimenta a fila)

| # | Entrega | Depende de |
| :--- | :--- | :--- |
| UX-1 | `src/plain_language.py` + labels traduzidos nas seções críticas | — |
| UX-2 | Wizard/stepper no `static_index.html` (etapas + progresso + revisão) | UX-1 |
| UX-3 | Cards "por que pedimos" + exercícios de pensamento por etapa | UX-2 |
| UX-4 | Coach contextual determinístico (templates por nó do DAG) | — |
| UX-5 | Bot WhatsApp: corrigir AnythingLLM 404 + contexto de projeto por telefone | fix VPS carga |
| UX-6 | Bot WhatsApp: camada Bedrock + RAG próprio (Sefaz-style: fonte citada, escalonamento) | UX-5 |
| UX-7 | Áudio/foto → pré-preenchimento exposto na UI | — |
| UX-8 | Tela de revisão estilo WIC + próximos passos explícitos | UX-2 |

## 6. Riscos e mitigações

| Risco | Mitigação |
| :--- | :--- |
| LLM inventa número | Guardrails existentes (`[ref:]`, Leak Detector) — inegociável |
| Produtor não usa WhatsApp | P1 in-app funciona standalone; WhatsApp é canal, não requisito |
| Wizard quebra fluxos legados | Manter modo "formulário completo" alternativo; golden master intacto |
| Carga do VPS | Camada A/B migram para Bedrock (serverless) — alivia o ipex |
| Privacidade (LGPD) | Pseudonimização antes de qualquer LLM; dados de projeto nunca saem do SupServ |

## 7. Fontes da revisão sistemática

1. US DoL — CX principles for online applications (dol.gov/agencies/eta/ui-modernization)
2. Digital Public Services Wales — "Simpler, faster, clearer" (redesign benefits)
3. USDA FNA — WIC Online Application Toolkit
4. Code for America — "Creating Government Forms that Build Trust" + chatbot checklist
n5. Child Care TA Network — Guidelines for designing a successful online application
6. Qapital onboarding case (Allie Primak); CashFlowTool forecast mode (thi nguyen)
7. Fidelity Option Trade Builder (Chris Locke); BizPlanner
8. Embrapa Territorial — app certificação orgânica (baixa literacia digital)
9. Springer LNCS — "Inclusivity of Brazilian Mobile Agricultural Applications for Older Farmers" (86 diretrizes)
10. AZap/Embrapa — RAImundo; JÃO iAGro; Emater-DF Extensionista Digital; IFAD Solis/ATDT
11. Raul Sosa — USA.gov AI chatbot design; ACM FAccT 2025 — value-driven design gov chatbot
12. Bodmer — DSCR como "folga de caixa" didática (já citado em `15_AUDITORIA`)

---
*Gerado em 2026-11-17 por Devin (SWE-2 Max) — orquestrador unificado argon-viabilidade-grafos.*
*Próximo passo: tarefas UX-1..UX-8 entram na `Fila-Auto-desenvolvimento.md` como executáveis.*
