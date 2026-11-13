# 20 — Brainstorm: do "Assistente de Relato" ao Copiloto do Processo

> Auditoria de coerência da camada de IA (pós-M79, produção em `0c6d03d`).
> Separação epistêmica: **OBSERVED** = verificado no código/staging · **DESIGN** = proposta precisa.

## 1. Diagnóstico — por que o assistente "não ajuda de fato"

### Onde a IA está hoje (OBSERVED)

| Ponto | Endpoint/Módulo | O que faz | Lacuna |
| :--- | :--- | :--- | :--- |
| Intake | `POST /ai/voice-extract` | Extrai ~5 dos 22 nós-raiz de um relato livre e preenche campos da Trilha | **One-shot, sem estado.** Termina em "Responda SIM" — confirmar não muda nada; não pergunta o próximo dado; não persiste rascunho |
| Intake áudio | `POST /ai/voice-extract-audio` | Transcreve áudio (modelo omni) → mesmo pipeline | Idem |
| Memorial | `ai_flows.compose_narrative_tokens` + `polish_narrative_llm` + `_memorial_ia_html` | Narrativa auditável com tokens `{{NODE:*}}` nos docs oficiais | Funciona, mas não conhece anexos/timeline do processo |
| Coleta n8n | webhook `missing-inputs` | Pergunta nós faltantes via WhatsApp | Loop existe fora da app; a Trilha web não usa a mesma lógica |

### Onde o trabalho real acontece — e a IA está ausente (OBSERVED)

| Etapa do processo | O que acontece hoje | O que deveria acontecer |
| :--- | :--- | :--- |
| **Verificar** | Checklist marca `pronto` quando *qualquer* arquivo é anexado com `doc_id` | IA **lê o documento**: é mesmo uma CND? CNPJ bate com o do projeto? Está vencida? |
| **Anexar** | Operador escolhe `doc_id` manualmente num select | IA sugere/`auto-vincula` o doc do checklist pelo conteúdo do arquivo |
| **Montar** | ZIP junta tudo sem julgamento | Antes do despacho, IA aponta divergências (doc vencido, de terceiro, errado) |
| **Despachar** | Form manual, supervisor decide | OK — decisão humana, IA só informa (M79 já dá `prontidao`) |
| **Acompanhar** | Operador redige andamento à mão | IA **interpreta o retorno do gestor**: exigência? deferimento? prazo? e mapeia itens exigidos de volta ao checklist |
| **Fila** | Operador olha a lista | "Próxima melhor ação" + rascunho da mensagem ao proponente |

**Incoerência central**: a IA foi entregue como *demo de entrada* (relato → campos) e *polimento de saída* (memorial), mas o valor da plataforma está no **meio** — a esteira de caso. O "verificar" é nominal: ninguém lê o PDF anexado. O "acompanhar" é digitação pura.

## 2. Matriz ator × jornada

| Ator | Jornada real | Assistência útil |
| :--- | :--- | :--- |
| Proponente | Conta o projeto por voz/texto; responde cobranças de documentos | Conversa contínua que pede **um** dado por vez até o dossiê fechar (B) |
| Operador | Assume processo, cobra docs, anexa, monta | Leitura dos anexos (A), rascunho de cobrança WhatsApp (D) |
| Supervisor/Gestão | Reatribui, confere prontidão, despacha, acompanha | Interpretação do retorno do gestor (C), reabertura de itens |
| Gestor bancário | Externo — recebe dossiê, responde exigências | (fora do app; alimenta C) |

## 3. Regras de coerência (extensão da Lei de Ferro — doc 19)

1. **DAG é a única autoridade numérica** — IA nunca deriva cifra; escreve sobre nós.
2. **IA nunca decide estado sozinha sem evidência**: pode *sugerir* doc_id/transição; só *aplica* quando confiança ≥ limiar **e** zero inconsistências.
3. **Toda ação de IA vira movimentação** (`tipo=sistema`, `metadata.analise`) — auditável como qualquer ato humano.
4. **Toda resposta de IA carrega `engine`/`attempts`** (padrão `ai_status` do M78) — nunca fingir IA quando é regra local.
5. **LGPD**: anexo é dado do próprio proponente já armazenado — enviar só texto extraído, nunca o binário, ao LLM; pseudonimizar razão social se aparecer no prompt de geração de texto (doc 19 §4).
6. **Anexo com inconsistência não pode marcar `pronto`** — eleva `prontidao` a `anexos_suspeitos`.

## 4. Fatias de desenvolvimento precisas

### Fatia A — Leitura documental do anexo (o coração de "verificar > anexar")

- `POST /processos/{id}/anexos/{anexo_id}/analisar` (operador+) **e** flag `analisar=true` no upload.
- Extração de texto: `pypdf` p/ PDF com camada de texto; imagem/PDF escaneado → **modelo VL** (`nvidia/nemotron-3.5-super-vl` já é o configurado e aceita imagem) com `image_url` base64; sem texto legível → `analise.ilegivel=true`.
- Prompt: lista dos `doc_id`+nomes do checklist **daquele** projeto + texto extraído → JSON estrito:
  `{doc_id_sugerido, tipo_documento, confianca, campos:{cnpj, data_emissao, data_validade, emitente}, inconsistencias:[...]}`
- Persistência: coluna `analise JSONB` em `processo_anexos` (**migration 008**) + movimentação `sistema` com o veredito.
- Regras: `confianca≥0.7` e sem `inconsistencias` e `doc_id` ausente → auto-vínculo + `documentacao_status=pronto` (origem `anexo_processo_ia`); inconsistências → status `em_andamento`, prontidão reporta `anexos_suspeitos`.
- Aceite: upload de PDF de CND real → doc_id correto; CND vencida → `inconsistencias` não vazio e bloqueante **não** vira pronto.

### Fatia C — Interpretar retorno do gestor ("acompanhar protocolo")

- `POST /processos/{id}/interpretar-andamento` (operador+): texto do gestor → `{tipo: exigencia|deferimento|indeferimento|complemento|informacao, protocolo, prazo, itens_exigidos[], status_sugerido}`.
- UI do formulário de andamento: botão "interpretar" pre-enche tipo/fonte/protocolo.
- **Loop fechado**: `exigencia` mapeia `itens_exigidos` a `doc_id`s → reabre o item do checklist (`pendente`) + movimentação — gestor diz "CND vencida", o item volta para a fila de anexos.
- Aceite: "BASA devolveu: CND federal vencida, complementar orçamento" → tipo `exigencia`, doc CND reaberto, andamento registrado com protocolo.

### Fatia B — Intake contínuo (conversa, não one-shot)

- `POST /ai/next-question`: dado `mvps_inputs` parcial → o **único** próximo nó mais valioso + pergunta em linguagem simples (reusa `detect_missing_human_inputs`).
- UI: após "Analisar meu relato", a resposta da IA passa a **perguntar** o próximo dado; cada resposta re-executa até o dossiê mínimo.
- Aceite: relato só com produto → pergunta capacidade; resposta "200kg/mês" → converte e pergunta o seguinte.

### Fatia D — Próxima melhor ação do operador

- No detalhe do processo: regra determinística (barata, sem LLM) + rascunho LLM opcional:
  `sem responsável→"assumir"`; `bloqueantes_sem_anexo≠∅→"cobrar doc X"` (+ texto WhatsApp); `pronto_despacho→"despachar"`; `despachado→"registrar andamento"`.
- Endpoint: `GET /processos/{id}/proxima-acao` ou campo em `prontidao`.

### Fatia E — Memorial contextual (fase 2)

- `compose_narrative_tokens` passa a citar evidências reais: anexos do dossiê, datas de movimentação, protocolo — `{{REF:anexo:id}}` resolve nome/data do anexo.

## 5. Sequenciamento

1. **A + C** — são literalmente a reclamação "verificar > anexar > acompanhar protocolo" (maior impacto, usa VL já configurado).
2. **B** — conserta o intake one-shot.
3. **D** — quase grátis (regras) com opção LLM.
4. **E** — depende de A (evidências reais no memorial).

Risco principal: modelos `:free` do OpenRouter têm rate-limit instável — toda chamada nova deve entrar na **cadeia de fallback** (`_llm_models()`) e degradar para regra determinística, nunca para erro.

## 6. Anti-escopo (o que a IA **não** deve fazer)

- Não calcula, não aprova, não despacha, não assume processos.
- Não altera `responsavel`, `status` ou `documentacao_status` fora das regras acima.
- Não inventa número de protocolo, data ou CNPJ — extrai do texto ou deixa vazio.
