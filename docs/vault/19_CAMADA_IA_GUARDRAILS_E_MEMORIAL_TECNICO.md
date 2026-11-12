# 19 — Camada de IA Generativa: Guardrails, Memorial Técnico e Anti-Contaminação

> Fase 1 do blueprint "Projetos que Nascem Prontos para Protocolo" (staging/`develop`).
> Separação epistêmica: **OBSERVED** = testado/verificado · **INFERRED** = provável, não verificado · **TARGET** = arquitetura futura.

## 1. Lei de Ferro (invariante da camada)

O motor DAG (`src/engine.py`) é a **única autoridade numérica**. A camada de linguagem —
LLM ou template determinístico — escreve SOBRE os nós, nunca deriva cifra. Toda afirmação
quantitativa do texto carrega `[ref: <nó>]` apontando para o nó do grafo de onde foi lida.

## 2. OBSERVED — o que foi implementado e testado

| Componente | Arquivo | Função |
| :--- | :--- | :--- |
| Token Binding | `src/guardrails.py` | `{{NODE:chave}}`, `{{NODE:chave.ano_N}}`, `{{NODE:chave:fmt}}` com `fmt ∈ {brl, pct, num, raw}` resolvidos de `dag.nodes` + catálogo enriquecido |
| Numeric Leak Detector | `src/guardrails.py` | Regex varre `R$ x.xxx,xx` e `xx,x%` soltos no texto; cifras com `[ref:]` e números normativos (Lei/LC/Resolução) são ignorados |
| Pseudonimização LGPD | `src/guardrails.py` | `pseudonymize()`/`rehydrate()` — PII (razão social, CNPJ/CPF) troca por `{{PROPONENTE_*}}` antes do LLM; reidratação é local |
| Anti-contaminação | `src/guardrails.py` | `detect_inherited_defaults()`: se `produto_principal` muda e campos correlacionados não são enviados, cada um vira alerta `REQUIRES_CONFIRMATION` em `alertas_integridade` na resposta de `/projects/evaluate` |
| `narrativeComposerFlow` | `src/ai_flows.py` | `compose_memorial()` compõe 5 seções em padrão de comitê de crédito; `fonte='template'` (determinístico, zero deps) ou `fonte='llm'` quando `GOOGLE_API_KEY`/`GENAI_API_KEY` + `google-generativeai` disponíveis |
| Endpoint memorial | `src/api.py` | `POST /projects/memorial-ia` — devolve seções, `fonte`, `leaks`, `refs`, `unresolved` |
| Documentos | `src/documents.py` | `?narrative=ai` em `GET /projects/{id}/documents`: seção "Memorial Técnico — Narrativa Auditável" no HTML definitivo e bloco `MEMORIAL TECNICO` no PDF definitivo |
| Service role | `src/db.py` | `SUPABASE_SERVICE_ROLE_KEY` tem precedência sobre `SUPABASE_KEY` (prepara p/ RLS da migration `003_harden_rls_service_role.sql`) |

**Verificado:** 260 testes verdes (17 novos em `tests/test_ai_guardrails.py`);
endpoint ao vivo respondeu `fonte=template`, 5 seções, `leaks=[]`; VPL `R$ 417.339,34`,
TIR `42,42%`, ICSD `2,97x` aparecem na prosa com refs corretas; `alertas_integridade`
emite 11 alertas `REQUIRES_CONFIRMATION` ao trocar `produto_principal` para
"Queijo Coalho (kg)" sem reenviar os campos correlacionados.

## 3. As 5 seções do Memorial Técnico

1. **Enquadramento Normativo e Jurisdicional** — fundo constitucional, banco gestor, porte, % financiado, serviço anual da dívida.
2. **Justificativa Estratégica e Inserção Regional** — município/UF, vetor TO2045, linhagem ASPLAN-1993 (sem cifras → sem tokens).
3. **Engenharia do Processo Produtivo** — `mp_kg`→`qtd_produzida` a `coef_mp` kg/kg + insumos secundários; `rob` ano 1→6 com `ocupacao`; `cpv_total`, `custos_indiretos`.
4. **Capacidade de Pagamento, Liquidez e Estresse** — `icsd_cfads.ano_2` (pior exercício, transição carência→amortização), média, `necessidades_giro` vs `auto_geracao_caixa`.
5. **Análise Econômica e Eficiência** — `tma_efetiva`, `vpl_liquido`, `tir_anual_6y`, `payback_descontado_anos`, `peo_rs.ano_1`.

## 4. Modo LLM (Gemini) — contrato

- Ativo só se `GOOGLE_API_KEY`/`GENAI_API_KEY` + pacote `google-generativeai`.
- Envio ao modelo: prosa **pseudonimizada** (`{{PROPONENTE_*}}`), instrução de sistema
  proibindo cifras literais e exigindo tokens `{{NODE:*}}` intactos (`temperature=0.2`).
- Pós-condição: se a saída não contiver nenhum token `{{NODE:`/`{{PROPONENTE`, degrada
  silenciosamente para o template — **o conector nunca quebra o request**.
- Modelo default `gemini-2.5-flash` (env `GEMINI_MODEL`).

## 5. INFERRED / PROVÁVEL (não verificado nesta fase)

- Qualidade da prosa reescrita pelo Gemini em produção (depende de chave real e
  versão do pacote `google-generativeai`, hoje fora do `requirements`).
- Persistência dos alertas `REQUIRES_CONFIRMATION` como nós `REQUIRES_CONFIRMATION`
  em `graph_nodes` — hoje são apenas campo `alertas_integridade` no JSON.
- RLS efetivamente aplicada no Supabase (migration `003_harden_rls_service_role.sql`
  existe; aplicação é manual/operação fora do CI).

## 6. TARGET — fases seguintes do blueprint

- **Fase 2 (Genkit/estruturado):** flows declarativos com schemas JSON estritos
  (`NarrativeDraft`, `DocumentDossier`), tools para `evaluate`/`graph`/`checklist`,
  citação de nós como campo estruturado (não só `[ref:]` inline).
- **Fase 3 (ingestão):** Document AI/Vision para OCR de holerite/IPTU/balanço;
  Speech-to-Text para áudios WhatsApp (Evolution); ViaCEP/BrasilAPI já existem
  em `src/enrich.py`.
- **Fase 4 (materialização):** Google Workspace APIs preenchendo templates oficiais
  BASA/FNO (`.docx`/`.xlsx`) a partir de `calculated_kpis` + `checklist_documental`.
- **Fase 5 (protocolo):** state machine `DRAFT→EVALUATED→COMPLIANCE_VERIFIED→
  READY_FOR_PROTOCOL→PROTOCOLED→DILIGENCE_RESOLVED`; conectores e-FNO/FCO Digital/BNDES.
- **Persistir `REQUIRES_CONFIRMATION` como tipo de nó** no grafo persistido e
  bloquear `status=READY_FOR_PROTOCOL` enquanto houver alertas abertos.

## 7. Riscos e mitigações observadas

| Risco | Mitigação implementada |
| :--- | :--- |
| LLM inventa cifra | Leak Detector pós-render + `leaks` exposto no payload e alerta visual no documento |
| LLM apaga tokens | Pós-condição de integridade → fallback para template |
| PII vaza para LLM | Pseudonimização antes do envio; reidratação local |
| Default de charque contamina projeto de outro produto | `alertas_integridade` com `REQUIRES_CONFIRMATION` nos 11 campos correlacionados |
| Bug de f-string gera `{NODE:}` com chave única | Detector de "stray tokens" no campo `unresolved` |
