# Auditoria da Metodologia de Avaliação de Crédito — Motor Determinístico + IA Consultiva

> **Tarefa:** `AUD-MET-1` · **Data:** 2026-11-22 · **Branch:** `develop` (base `0a8c10f`)
> **Escopo:** (A) motor determinístico — `engine.py` (DAG), `credit_review.py`, `checkup_basa.py`, `endividamento_scr.py`, `domain_fco.py`, `socioambiental.py`, `participantes_societario.py`; (B) camada IA — `ai_flows.py`, `bot_brain.py`, `coach.py`, `aws_bedrock.py` (TaskTier router, guardrails, budget gate), `contextual_help.py`, `audio_transcribe.py`, `ocr_local.py`.
> **Referência normativa:** `docs/design/MOTOR-OFICIAL-BASA.md` (§ citados abaixo), `MODELO-DADOS-OFICIAL-BASA.md`, `GAP-ANALYSIS-FONTES-2026.md`.
> **Natureza:** auditoria **somente leitura** — nenhum código de produção foi alterado. Consumo AWS da auditoria: **US$ 0** (tudo offline; Bedrock/HTTP mockados).

---

## 1. Resumo executivo

O núcleo aritmético está **íntegro e reprodutível**: Golden Master preservado (legado: invest. R$ 351.712,47 · financ. R$ 224.900,92 · VP R$ 809.125,53 · VPL R$ 457.413,06; corrigido: VPL R$ 417.339,34 · TIR 42,42 %), `Usos == Fontes` em todos os cenários válidos, hash SHA-256 do resultado idêntico entre execuções, Monte Carlo determinístico por *seed*, arestas declaradas do DAG acíclicas, e todos os limiares do `checkup_basa.py` conferem com o motor oficial (70 % ≡ DSCR 1,43; 80 % PRONAF ≡ 1,25; garantia 130 %; TIR 15–35 %; ROV 500 k / Laudo 1 M).

O risco está **nas bordas**: o sistema **falha aberto** diante de dado inválido (NaN, ∞, negativos, strings pt-BR) e a camada de parecer é **mais permissiva que o motor oficial**. A camada IA tem a arquitetura certa (Lei de Ferro: números só via tokens/motor), mas os **validadores que a sustentam têm furos concretos** — hoje um LLM consegue entregar ao banqueiro cifra sem fonte, afirmação de "aprovação garantida" ou KPIs trocados, sem nenhum guardrail disparar.

| Severidade | Qtde | IDs |
|:--|:-:|:--|
| **Crítica** | 2 | AUD-MET-01, 02 |
| **Alta** | 9 | AUD-MET-03 a 11 |
| **Média** | 10 | AUD-MET-12 a 21 |
| **Baixa** | 4 | AUD-MET-22 a 25 |

**Evidência:** `tests/audit/` — 11 controles positivos (passam) + 56 testes de defeito `xfail(strict=True)` que afirmam o comportamento correto e falham hoje. Suíte completa permanece verde.

```bash
python -m pytest tests/audit -q                                  # verde: 11 passed, 56 xfailed
python -m pytest tests/audit --runxfail -q -k AUD_MET --tb=line  # evidência crua de cada defeito
```

> **Como o `strict` fecha o ciclo:** ao corrigir um achado o teste vira `XPASS(strict)` e **quebra a suíte** até o marcador `xfail` ser removido — o fechamento fica provado, não declarado.

> [!IMPORTANT]
> Os dois achados Críticos (01, 02, mais o 03 de Alta) compartilham a mesma causa: **ausência de validação de domínio no núcleo** (`MinimumViableProjectInputs`/`evaluate`) e **parecer que não falha fechado**. A correção é pequena (um `validate()` + um *guard* no `build_credit_review`) e de alto retorno.

---

## 2. Achados ordenados por severidade

Legenda de esforço: **S** ≤ 0,5 dia · **M** 1–2 dias · **L** > 2 dias. Todos os testes citados estão em `tests/audit/test_aud_met_1_motor.py` (**M**) ou `test_aud_met_1_ia.py` (**I**).

### 🔴 Críticas

#### AUD-MET-01 — Núcleo sem validação de domínio: entradas impossíveis geram KPIs e até "SEGUIR"
- **Evidência:** `POST /projects/evaluate` responde **200** para `preco_venda_principal_kg=-5`, `capacidade_instalada_anual_kg=-1000`, `pct_financiamento_fomento=-0,5` (financiamento **−R$ 136.965,99**), `pct_financiamento_fomento=5`, `taxa_juros_anual_pos_carencia=-0,5` (**parecer `seguir`**), `curva_ocupacao_capacidade=[5,5,5,5,5,5]` (ocupação 500 % → TIR 155 %, aprovado) e `preco=1e300` (**TIR 141.560 %, `aprovado: True`, parecer `seguir`**). A API só valida tipo (Pydantic) e o *comprimento* da curva; o núcleo não valida nada. `tma_desconto_anual=-1` → `ZeroDivisionError` cru; `curva=[]`/1 ano → `IndexError` cru (só protegidos na borda HTTP).
- **Impacto:** projeto absurdo pode chegar ao banqueiro com sinal verde; erro de digitação (vírgula/zeros) não é barrado. Viola o princípio *fail-closed* esperado de um motor bancário.
- **Recomendação (S–M):** `MinimumViableProjectInputs.validate()` chamado em `evaluate()` com faixas econômicas (preço/capacidade/coeficientes `> 0`; `0 ≤ pct_* ≤ 1`; `0 ≤ ocupação ≤ 1`; juros/TMA `> -1` e teto plausível; `isfinite` em todo float; teto de sanidade por campo) levantando `ValueError` com campo+faixa; API mapeia para 422. Preservar defaults do Golden Master.
- **Testes:** M `test_AUD_MET_01_*` (9 casos).

#### AUD-MET-02 — NaN/∞ propagam em silêncio e o parecer **falha aberto**
- **Evidência:** `preco=NaN` → `evaluate()` retorna `vpl=NaN`, `dscr=NaN`, `tir=0.0`; `build_credit_review` → **`seguir_com_ressalvas`** (0 bloqueadores). `tma_desconto_anual=NaN` → parecer **`seguir`**. Resultado com `vpl/tir/dscr = NaN` injetado em resultado válido → **`seguir`**. Causa: toda comparação com NaN é `False`, então nenhuma regra dispara; `_num()` aceita NaN como número. Na API o NaN vira `null` em JSON sem erro (200).
- **Impacto:** o pior modo de falha de um motor de crédito — erro silencioso convertido em aprovação.
- **Recomendação (S):** (i) `isfinite` na entrada (AUD-MET-01); (ii) em `build_credit_review`, tratar não-finito em KPI núcleo como bloqueador `"Resultado do motor inválido (NaN/∞)"`; (iii) `_num()` rejeitar NaN/∞ nos 3 módulos que o duplicam.
- **Testes:** M `test_AUD_MET_02_*`.

### 🟠 Altas

#### AUD-MET-03 — Parser monetário pt-BR corrompe o endividamento SCR (valores divididos por 1.000 ou zerados)
- **Evidência (`endividamento_scr._to_float`, idêntico em `participantes_societario._to_float`):** `"1.500.000"→0,0` · `"R$ 250.000"→250,0` · `"R$ 1.000"→1,0` · `"250.000"→250,0`. Ponto isolado é tratado como decimal en-US; múltiplos pontos levantam `ValueError` engolido → `0.0`. **Ponta a ponta:** dívida SCR `saldo "1.500.000"`, parcela `"35.000"` ⇒ saldo **R$ 0**, serviço anual **R$ 420** (vs. **R$ 420.000** com floats) — subestimação de **1.000×** que alimenta CAPAG/CFADS e a trava Capital Social/Endividamento ≥ 30 %. O parser correto existe em `ai_flows._parse_num` (e testado), mas não foi reaproveitado — três cópias divergentes.
- **Impacto:** a dívida prévia (principal risco de crédito, MOTOR §5) some em silêncio para entradas vindas de planilha/WhatsApp (`collect-response`, importador). Parecer favorável indevido.
- **Recomendação (S):** módulo único `src/numparse.py` (pt-BR: ponto = milhar quando seguido de exatamente 3 dígitos; vírgula = decimal; rejeitar ambíguo `"1.234"` ou exigir `"1.234,00"`/contexto), reutilizado pelos três; entrada não parseável **levanta/alerta** em vez de `0.0`.
- **Testes:** M `test_AUD_MET_04_*` (3).

#### AUD-MET-04 — `credit_review` ignora as travas de garantia do Check_up (parecer `seguir` com garantia 102,64 % < 130 %)
- **Evidência:** caso-base com CNPJ: `checkup_basa` → `garantia_final_financiamento` = **102,64 % `NAO_CONFORME`** e `garantia_inicial` = 42,96 % `NAO_CONFORME`, mas `parecer = "seguir"`, `bloqueadores = []`, `atencao_geral` só cita a TIR. `credit_review.py` não referencia `garantia_inicial`/`garantia_final` (só 4 das 12 travas são consumidas: giro, capital social, comprometimento, TIR).
- **Referência:** MOTOR §6.1 #02 (`"APRESENTAR OUTRAS GARANTIAS"` é trava de crítica) e §6.2 (pisos 130 %/167 %/PRONAF).
- **Recomendação (S):** consumir **todas** as travas `NAO_CONFORME` do Check_up: garantia → `verificacoes_prioritarias` (ressalva) ou bloqueador quando a fase for `garantia`/`contratacao`; trava não consumida deve gerar teste que enumere `travas_por_codigo` e falhe se alguma `NAO_CONFORME` não aparecer no pacote.
- **Teste:** M `test_AUD_MET_03_*`.

#### AUD-MET-05 — Camada IA: cifras sem fonte, 1 dígito, por extenso e colisão de dígitos passam no *grounding* do bot
- **Evidência (`bot_brain.ground_reply`):** (a) `\b\d{2,}\b` ignora números de **1 dígito** → "FNO financia em até **9 anos**, carência de **5 anos**" entregue; (b) números **por extenso** ("três por cento") nunca checados; (c) comparação por *dígitos concatenados*: fonte "R$ **1.000.000**" legitima "R$ **10.000,00**" (ambos `1000000`) e `1,30` ≡ `130`. Fonte única de números de lei/prazo é o próprio chunk, mas o LLM não é obrigado a usar a unidade.
- **Impacto:** o produtor/operador recebe prazo, carência ou teto errado com selo de "ancorado".
- **Recomendação (M):** comparar átomos **tipados** (valor + unidade: `R$`, `%`, `anos/meses`, `x`) com `Decimal` normalizado; incluir 1 dígito quando acompanhado de unidade (`anos`, `meses`, `%`, `x`, `vezes`); por extenso → mapeamento numérico antes do match; reprovar a sentença inteira se qualquer átomo não casar.
- **Testes:** I `test_AUD_MET_15_*` (2).

#### AUD-MET-06 — Resposta do LLM sem citação de fonte e com promessa de aprovação é entregue como está
- **Evidência:** `SYSTEM_PROMPT` regras 3 ("seguir cada cifra de `(Fonte: …)`") e 4 ("nunca prometa aprovação") **não são verificadas por código** após a geração. Mock Bedrock → *"Seu crédito está aprovado, sem risco nenhum. Pode assinar o contrato hoje."* é enviado inalterado (`engine=bedrock:*`); *"Garantia exigida: 130 % do financiamento."* sai **sem** "Fonte". Frases sem dígito atravessam o grounding por construção.
- **Impacto:** exatamente o cenário "IA induz recomendação incorreta"; `sources` na resposta lista chunks mesmo quando o texto não os cita.
- **Recomendação (S):** pós-validação determinística: (i) bloquear padrões de promessa (`aprovad[oa]`, `sem risco`, `garantid[oa]`, `certeza de crédito`) → fallback extrativo; (ii) exigir `Fonte:` por sentença com cifra (ou anexar automaticamente a fonte do chunk casado); (iii) registrar `engine=ungrounded_fallback` para métrica.
- **Testes:** I `test_AUD_MET_16_*` (2).

#### AUD-MET-07 — Detector de vazamento numérico e validador de polimento burlados pela *allowlist por substring*
- **Evidência:** `guardrails._strip_allowlisted` remove literais (`1993`, `2010`, `2045`, `1.700`, …) por `str.replace`. Resultado: `scan_numeric_leaks("receita de R$ 2045 ao ano") == []`, idem `"taxa de 1993%"`, `"retorno de R$ 1.700 por mês"`; `_has_free_digits("…R$ 2045 ao ano") == False`. Além disso o scanner só enxerga `R$` e `%`: `"prazo de 36 meses"`, `"DSCR de 1.5x"`, `"2,3 vezes"` → `[]`.
- **Impacto:** o LLM de polimento pode introduzir "R$ 2045" ou "1993 %" no memorial sem acionar nenhum guardrail — contradiz a *Zero-Float Generation Rule*.
- **Recomendação (S):** tokenizar primeiro; permitir literais **somente** em contexto normativo (`Lei nº`, `LC nº`, `Res. CMN`, ano isolado fora de `R$`/`%`) via regex ancorada com *word boundary*; ampliar o scanner para qualquer número com unidade (`meses|anos|x|vezes|dias|kg`).
- **Testes:** I `test_AUD_MET_13_*` (2).

#### AUD-MET-08 — Polimento LLM aceita **troca de KPIs** e **afirmações novas sem dígito**
- **Evidência:** a validação é *multiconjunto de tokens idêntico* + *sem dígito livre*. (a) `"O VPL de {{KPI:…vpl}} e a TIR de {{KPI:…tir}}"` → `"A TIR de {{KPI:…vpl}} e o VPL de {{KPI:…tir}}"` é **aceito** (R$ renderizado como %). (b) Com Bedrock mockado devolvendo o texto + *"A rentabilidade é garantida pelo banco, sem risco, e o projeto NÃO depende do FNO."* → seção **aceita e publicada** (`polished=True`). `_POLISH_PROMPT` pede "mesma posição semântica", mas nada impõe.
- **Impacto:** memorial lido pelo banqueiro pode conter KPI trocado ou garantia indevida, com linhagem de tokens "íntegra".
- **Recomendação (M):** validar **sequência** de tokens (ordem e vizinhança de ±3 palavras por token) ou, melhor, trocar o polimento por *template slots* (LLM só escolhe entre conectivos pré-aprovados); lista negra de modais/promessas; limite de crescimento (±15 % de comprimento) e *diff* de palavras de conteúdo contra o original; teste golden por seção.
- **Testes:** I `test_AUD_MET_14_*` (2).

#### AUD-MET-09 — PII chega a provedores externos: contexto do bot, extração de voz, retorno do gestor, STT; `pseudonymize_pii` raso
- **Evidência:** `bot_brain.responder` sanitiza só a pergunta — **`contexto` vai bruto ao prompt** (CPF/telefone em claro no mock). `sanitize_pii` não cobre RG, endereço, nomes, CEP. `extract_with_llm` e `interpretar_retorno_gestor` enviam o texto integral (CPF em claro) a Bedrock **e** OpenRouter; STT envia o áudio do produtor a modelo `:free`. `guardrails.pseudonymize_pii` só cobre 5 chaves de topo: `participantes[].cpf/nome`, `email`, `rg`, `endereco` passam intactos.
- **Impacto:** contraria a regra LGPD do protocolo ("PII fora dos prompts") e o *Guardrail leizat77ge1c*; modelos gratuitos podem reter/treinar com dados pessoais.
- **Recomendação (M):** `sanitize_pii` obrigatório em **toda** saída para LLM (contexto, transcrição, retorno do gestor); estender regex (RG, CEP, e-mail, nomes via lista de participantes conhecidos → `{{PII:…}}`); `pseudonymize_pii` recursivo; proibir provedor `:free` quando há PII (ou exigir `AI_ALLOW_FREE_TIER_PII=false`).
- **Testes:** I `test_AUD_MET_17_*` (4).

#### AUD-MET-10 — Guardrail Bedrock: relatado como ativo quando ausente; resposta bloqueada devolvida como resposta válida
- **Evidência:** sem `AWS_BEDROCK_GUARDRAIL_ID` o payload **não contém** `guardrailConfig`, porém `build_aws_governance_status()` devolve `"guardrail_id": "leizat77ge1c"` (default *hardcoded*) — falsa garantia de conformidade no `/aws/governance-status` que o protocolo consulta. Quando `stopReason == "guardrail_intervened"` apenas incrementa contador: o texto de bloqueio ("Desculpe, não posso responder.") é retornado como resposta do modelo e, no bot, passa pelo grounding e **é enviado ao produtor**. Fallback OpenRouter (`ai_flows`, `audio_transcribe`) contorna guardrail **e** budget gate.
- **Recomendação (S):** status deve refletir o que é *aplicado* (`guardrail_applied: bool` derivado da env); `invoke_bedrock_messages` trata `guardrail_intervened` como falha (retorna `None` + `last_error`); fail-fast em produção se `AWS_BEDROCK_ENABLED` sem guardrail.
- **Testes:** I `test_AUD_MET_18_*` (2).

#### AUD-MET-11 — *(reservado: ver 12 abaixo)*  → **Parecer permissivo vs. motor oficial**
> Numeração mantida por severidade; este é o **AUD-MET-11** efetivo:

#### AUD-MET-11 — Parecer "SEGUIR COM RESSALVAS" para projeto que não paga a dívida (comprometimento 120 %, VPL < 0, TIR < 0)
- **Evidência:** preço 2,00 (base 2,20): VPL **−R$ 192.373**, TIR **−5,38 %**, DSCR **−1,72**, comprometimento **120,48 %** (teto 70 %), rédito/receita **5,03 %** (< 10 %) — 5 travas Check_up `Insatisfatório` — e o parecer é **`seguir_com_ressalvas`**. `travar` só ocorre quando o ICSD falha em **todos** os anos ("não gera caixa em nenhum cenário"). `_build_bloqueadores` não possui nenhuma regra de DSCR/comprometimento/VPL.
- **Referência:** MOTOR §4.2 — `CRÍTICA!AB13 = AND(MAX(H21:Q21) ≤ 70 %, MIN ≥ 0)` é **trava de aprovação** ("Comprometimento do Lucro Operacional Acima do Permitido"); PRONAF `Crítica!F20` ≤ 80 %.
- **Recomendação (S):** promover a bloqueador: `comprometimento_maximo_pct > teto` **e** `dscr_minimo_observado < 1` (insolvência) → `travar`; entre 1,0 e o teto → ressalva forte. Configurar via *feature flag* para não quebrar fluxos existentes; atualizar `DISCLAIMER_PARECER`.
- **Teste:** M `test_AUD_MET_12_*`.

### 🟡 Médias

#### AUD-MET-12 — Rating BASA: ausente passa em silêncio; inválido/numérico só alerta (não bloqueia)
- **Evidência:** `rating_risco_basa=None/""` → sem bloqueio, sem alerta. `"Z"`, `"D-"`, `7` → apenas alerta *"fora da escala"*; escala numérica `PIOR_RISCO 1..9` do motor oficial não é suportada (`7 == F` deveria bloquear). MOTOR §6.1 #09/#25: *"titular/avalista **sem risco calculado**"* também bloqueia.
- **Recomendação (S):** aceitar 1..9 ↔ AA..H; ausente/ inválido em fase `contratacao` → bloqueio, antes → pendência explícita.
- **Teste:** M `test_AUD_MET_05_*`.

#### AUD-MET-13 — TIR "indefinida" reportada como 0,00 %; payback = horizonte; múltiplas raízes sem alerta
- **Evidência (`_compute_irr`):** fluxos sem inversão de sinal (`[-100,-50]`, `[100,100]`, projeto sem receita) → **0.0**; `payback_descontado_anos = 6.0` para projeto que **nunca** se paga (indistinguível de "paga no ano 6"); `[-100, 230, -132]` (raízes 10 % e 20 %) → **20 %** sem aviso (Hazen 2003 citado no próprio código); `[-100, 1e-9]` → piso −95 % artificial; ramo final devolve `rate` sem verificar raiz.
- **Recomendação (S):** retornar `None`/`NaN` + `tir_status ∈ {ok, indefinida, multiplas_raizes}`; `payback=None` com `payback_status="nao_recupera"`; UI/Carta tratam. Golden Master intacto (fluxo convencional).
- **Testes:** M `test_AUD_MET_06_*` (3).

#### AUD-MET-14 — "DAG" declarativo, não executado: sem checagem de aciclicidade/ordem; 18 dependências registradas após o dependente
- **Evidência:** `evaluate()` é uma função imperativa de ~1.400 linhas; `_add_node(name, value, deps)` só **anota** arestas. Hoje as 256 arestas declaradas são acíclicas (controle ✔), mas: `build_graph_payload` aceita ciclo `a→b→a` sem erro; 18 pares violam a ordem de registro (`custos_diretos→cpv_total`, `desp_adm→desp_operacionais`, …); `_add_node` sobrescreve nome duplicado sem aviso. Logo a **linhagem persistida (`graph_edges`) pode divergir da dependência real** sem que nenhum teste perceba.
- **Recomendação (M):** (i) `assert_dag(self.edges)` (Kahn) no final de `evaluate()` e em `build_graph_payload`; (ii) `_add_node` rejeitar duplicata e exigir que deps já existam (ou sejam *input roots* declarados); (iii) teste de contrato que **instrumenta leituras** (`__getattr__` proxy em `inp`) e compara com deps declaradas.
- **Testes:** M `test_AUD_MET_07_*` (2) + controle `test_dag_declarado_e_aciclico_controle`.

#### AUD-MET-15 — `domain_fco`: imóvel sem valor/NaN é **dispensado** de ROV/Laudo; modelos aceitam valores negativos/NaN
- **Evidência:** `classify_guarantee_evaluation(NaN | 0 | −10, IMOVEL_RURAL)` → `DISPENSADO_NAO_IMOVEL` (rótulo de *não-imóvel*). `ProjectGuaranteeModel(appraised_value=-5e6)` e `NaN` aceitos (nenhum `Field(ge=0)` nos 12 modelos). As fronteiras 500.000,00/500.000,01/1.000.000,00/1.000.000,01 estão **corretas** (controle ✔).
- **Recomendação (S):** imóvel com valor ≤ 0/NaN → `PENDENTE_AVALIACAO` (novo enum) em vez de dispensa; `Field(ge=0, allow_inf_nan=False)` nos campos monetários.
- **Testes:** M `test_AUD_MET_09_*` (2).

#### AUD-MET-16 — Restritivos SCR falham aberto em dado inválido
- **Evidência:** `total_vencido_rs=NaN` → `trava_vencido_prejuizo_ativa=False`/`SCR_SN="Não"`; `data_consulta="22/13/2026"` (inválida) e data **futura** → sem `consulta_vencida`, sem alerta; `total_vencido_rs="R$ 1.500"` → `TypeError` (HTTP 500). Regra oficial §5.2: `(vencido + prejuízo) > 0 → "Sim"` — com NaN a comparação é falsa e a restrição some.
- **Recomendação (S):** normalizar com o parser único (AUD-MET-03); dado inválido → alerta bloqueante "revalidar consulta"; data futura/inválida ⇒ `consulta_vencida=True`.
- **Teste:** M `test_AUD_MET_10_*`.

#### AUD-MET-17 — Dois padrões de DSCR coexistem (política 1,30 × oficial 1,43): "aprovado" com Check_up *Insatisfatório*
- **Evidência:** preço 2,053 → DSCR mín. **1,32**: `politica.aprovado=True` **e** `comprometimento` **75,76 % Insatisfatório**. `coach.py` instrui "o comitê exige pelo menos 1,3×"; `contextual_help` afirma "cobertura mínima de **130 %**" como regra única (oficial: 100 % custeio-hipoteca, 167 % fontes não-FNO, 0/50/65/100 % PRONAF — MOTOR §6.2). `credit_review` mitiga com ressalva (1,30–1,42), mas o flag `aprovado` e os textos de ajuda ficam inconsistentes com o BASA.
- **Recomendação (S):** expor `aprovado_politica_interna` e `aprovado_checkup_basa` separados; textos de ajuda parametrizados pela linha (`legal.py`) em vez de constantes.
- **Teste:** M `test_AUD_MET_11_*`.

#### AUD-MET-18 — *(ver 19)* Budget gate AWS: furos de fail-open e de contabilidade
> Este é o **AUD-MET-19** efetivo — numeração abaixo.

#### AUD-MET-18 — Extração de voz: decimais truncados, valores sem lastro no relato, proveniência falsa
- **Evidência:** `extract_mvps_from_transcript("vendo a 30,50")` → **30,0**; `"pago 12,75 no leite"` → **12,0** (regex `\d+` corta a vírgula: erro de até 6 % no preço, conduzido a um nó-raiz). Produto extraído "Queijo **Por**" (captura lixo). Caminho LLM: aceita `capacidade=Infinity` e `preco=3.000.000`; `município` "Araguaína" inventado (ausente do relato) entra como nó; `verbatim_quote` = **primeiros 160 chars do relato** (não a citação do valor) — proveniência fictícia. STT: `audio/aac` e MIME desconhecido viram `wav` silenciosamente. Mitigação existente: mensagem de confirmação "Está certo? Responda SIM" (por isso Média, não Alta).
- **Recomendação (M):** regex de preço com decimais (`\d+(?:[.,]\d+)?`) via parser único; validar LLM: `isfinite`, faixa por nó, **valor/citação deve aparecer literalmente no relato** (senão `confidence ≤ 0,3` e `requer_confirmacao`); `verbatim_quote` = trecho que contém o número; MIME desconhecido → 415.
- **Testes:** I `test_AUD_MET_20_*` (3).

#### AUD-MET-19 — Budget gate AWS (US$ 200): `NaN`/`inf` desligam a trava; valor inválido derruba o fluxo; custo subestimado; Textract fora da trava
- **Evidência:** `AWS_PROJECT_BUDGET_USD=nan|inf` com gasto US$ 500 → **a chamada segue** (`spend >= nan*0.98` é sempre `False`); `="abc"` → `ValueError` não tratado (HTTP 500 no bot); `_estimate_cost_usd` ignora *cache write tokens* (1,25× no Claude) e precifica modelo desconhecido (`anthropic.claude-opus-9`) pela tarifa **mais barata**; `textract_detect_text` incrementa US$ 0,0015 mas **não consulta** a trava; contador é **em memória** (reinício/multi-worker zera o gasto); verificação única antes do laço de fallbacks.
- **Recomendação (S–M):** `_budget()` com `float(...)`/`isfinite`/`> 0` e *fallback* seguro (200) + log; tarifa default **conservadora** (maior conhecida); incluir cache write; trava compartilhada (`_budget_ok()`) em Bedrock/Textract/S3; persistir gasto (Supabase/arquivo) ou reconciliar com Cost Explorer no `/aws/governance-status`.
- **Testes:** I `test_AUD_MET_19_*` (5).

#### AUD-MET-20 — `interpretar_retorno_gestor`: campos do LLM sem validação e sem contra-checagem determinística
- **Evidência:** `status_sugerido="concluido; DROP TABLE"` e `prazo_dias="-9999"` são repassados; texto "O projeto **NÃO** foi deferido, está indeferido." com resposta mock `deferimento` → devolvido sem divergência. (A API só pré-preenche formulário — a confirmação é humana, mitigando.)
- **Recomendação (S):** *allowlist* de status, `prazo_dias` inteiro 0–365, e regra determinística de negação (`não|nao|sem` próximos de `deferid|aprovad`) que rebaixa para `informacao` + flag `requer_revisao`.
- **Teste:** I `test_AUD_MET_21_*`.

#### AUD-MET-21 — Escalonamento humano do bot não cobre ideação suicida comum
- **Evidência:** `"quero acabar com a minha vida"`, `"vou me jogar de uma ponte"`, `"não aguento mais viver"` → `None` (sem handoff CVV 188). Regex só cobre `suic[ií]di|me matar|tirar minha vida|…`. (Bot WhatsApp está desativado por decisão do usuário — registrar para a reativação.)
- **Recomendação (S):** ampliar padrões (acabar com a (minha )?vida, me jogar, não quero mais viver, sumir…); teste parametrizado; revisão por profissional de saúde mental antes de reativar.
- **Testes:** I `test_AUD_MET_23_*` (3).

### 🟢 Baixas

#### AUD-MET-22 — Trilha de auditoria do polimento atribui provedor errado
- `polish_narrative_llm` rotula `engine="openrouter:<modelo>"` quando há chave OpenRouter **mesmo que o texto tenha vindo do Bedrock** (candidato Bedrock tem prioridade). Prejudica rastreabilidade/FinOps. **Recomendação (S):** propagar o `engine_tag` retornado por `invoke_bedrock_messages`. **Teste:** I `test_AUD_MET_22_*`.

#### AUD-MET-23 — `ocr_local` trunca em 12.000 caracteres/5 páginas sem sinalização
- Documento longo (CNDT, matrícula) é cortado e tratado como completo por `anexo_analise`/`capex_extract`. **Recomendação (S):** retornar `(texto, truncado: bool, paginas_lidas, paginas_total)`; marcar anexo "leitura parcial". **Teste:** I `test_AUD_MET_24_*`.

#### AUD-MET-24 — Erros crus no núcleo (ZeroDivisionError/IndexError) protegidos só na API
- Consumidores internos (CLI, exportadores, `credit_review` via pipeline) recebem exceções não tipadas. Resolvido junto com AUD-MET-01 (`ValueError` de domínio). **Teste:** M `test_AUD_MET_08_*`.

#### AUD-MET-25 — `sanitize_pii` mascara valores monetários de 10–11 dígitos como telefone
- `"financiamento de 1234567890 reais"` → `[fone_removido]` (corrompe o valor enviado ao LLM e ao log). **Recomendação (S):** exigir contexto de telefone (DDD válido + prefixo `9`/`tel|fone|whats`) ou separadores. **Teste:** I `test_AUD_MET_25_*`.

> **Nota de numeração:** a ordem acima é por severidade; os identificadores `test_AUD_MET_NN_*` nos arquivos de teste seguem a **numeração original da sessão de investigação** (listada na tabela do §4) e foram mantidos para rastreabilidade com os *commits*. A **tabela de rastreabilidade do §4 é a fonte de verdade** do mapa achado ↔ teste.

---

## 3. Controles positivos (o que está correto e deve ser preservado)

| # | Verificação | Resultado | Teste |
|:-:|:--|:--|:--|
| P1 | Golden Master legado (R$ 351.712,47 / 224.900,92 / 809.125,53 / 457.413,06) | ✔ | `test_golden_master_legado_controle` |
| P2 | Golden Master corrigido (VPL 417.339,34 · TIR 42,42 %) e `Usos == Fontes` (resíduo R$ 0,00) | ✔ | `test_golden_master_corrigido_controle` |
| P3 | Reprodutibilidade: hash do resultado idêntico em 2 execuções; Monte Carlo determinístico (*seed*) | ✔ | `test_reprodutibilidade_bit_a_bit_controle` |
| P4 | Arestas declaradas do DAG acíclicas (256 arestas) | ✔ | `test_dag_declarado_e_aciclico_controle` |
| P5 | Limiares `checkup_basa`/`domain_fco` conformes ao MOTOR-OFICIAL (70 %/1,43; 80 %/1,25; 130 %; TIR 15–35; ROV 500 k; validação 1 M; ônus 1,30) | ✔ | `test_limiares_checkup_conformes_motor_oficial_controle` |
| P6 | Escada de avaliação de imóvel nas fronteiras 500.000,00/.01 e 1.000.000,00/.01 | ✔ | `test_escada_avaliacao_imovel_fronteiras_controle` |
| P7 | Rating D–H bloqueia; AA–C não; caixa/espaços normalizados | ✔ | `test_rating_bloqueado_d_a_h_controle` |
| P8 | Trava de vegetação densa > 0,5 ha: `0.5`→não, `0.50001`→sim, `0,51`→sim; geodesia usa `Decimal` (≥ 6 casas) | ✔ | verificação manual (sem defeito) |
| P9 | `ground_reply` remove cifra inventada; `sanitize_pii` mascara CPF/e-mail; polimento rejeita dígito livre e token ausente; templates sem vazamento | ✔ | 4 controles em `test_aud_met_1_ia.py` |
| P10 | API: `curva_ocupacao_capacidade` fora de 6–10 anos → 422; `tma=-1` → 422 (ZeroDivision capturado); NaN→`null` em JSON (sem 500) | ✔ (parcial — ver AUD-MET-01/02) | probe |

---

## 4. Rastreabilidade achado ↔ teste

> Os testes usam o identificador `AUD-MET-NN` indicado na coluna "Marcador do teste" (campo `reason` do `xfail`). Rodar `pytest tests/audit --runxfail -q -k AUD_MET_<NN>` mostra a asserção que falha.

| Achado (este relatório) | Sev. | Marcador do teste | Arquivo |
|:--|:-:|:--|:-:|
| AUD-MET-01 domínio de entrada | Crítica | `AUD-MET-01` (9 casos) | M |
| AUD-MET-02 NaN/∞ fail-open | Crítica | `AUD-MET-02` (4 casos) | M |
| AUD-MET-03 parser pt-BR SCR | Alta | `AUD-MET-04` (3 testes) | M |
| AUD-MET-04 garantias ignoradas | Alta | `AUD-MET-03` | M |
| AUD-MET-05 grounding bot | Alta | `AUD-MET-15` (2) | I |
| AUD-MET-06 citação/promessa | Alta | `AUD-MET-16` (2) | I |
| AUD-MET-07 allowlist substring | Alta | `AUD-MET-13` (2) | I |
| AUD-MET-08 polimento troca/injeção | Alta | `AUD-MET-14` (2) | I |
| AUD-MET-09 PII → provedores | Alta | `AUD-MET-17` (4) | I |
| AUD-MET-10 guardrail Bedrock | Alta | `AUD-MET-18` (2) | I |
| AUD-MET-11 parecer permissivo | Alta | `AUD-MET-12` | M |
| AUD-MET-12 rating | Média | `AUD-MET-05` | M |
| AUD-MET-13 TIR/payback | Média | `AUD-MET-06` (3) | M |
| AUD-MET-14 DAG declarativo | Média | `AUD-MET-07` (2) | M |
| AUD-MET-15 domain_fco | Média | `AUD-MET-09` (2) | M |
| AUD-MET-16 restritivos | Média | `AUD-MET-10` | M |
| AUD-MET-17 DSCR 1,30 × 1,43 | Média | `AUD-MET-11` | M |
| AUD-MET-18 voz/extração | Média | `AUD-MET-20` (3) | I |
| AUD-MET-19 budget gate | Média | `AUD-MET-19` (5) | I |
| AUD-MET-20 retorno do gestor | Média | `AUD-MET-21` | I |
| AUD-MET-21 escalonamento | Média | `AUD-MET-23` (3) | I |
| AUD-MET-22 engine mislabel | Baixa | `AUD-MET-22` | I |
| AUD-MET-23 OCR truncamento | Baixa | `AUD-MET-24` | I |
| AUD-MET-24 exceções cruas | Baixa | `AUD-MET-08` | M |
| AUD-MET-25 PII falso-positivo | Baixa | `AUD-MET-25` | I |

---

## 5. Matriz de conformidade com a metodologia oficial BASA

| Regra oficial (MOTOR-OFICIAL-BASA) | Onde no app | Situação |
|:--|:--|:--|
| §4.2 Comprometimento ≤ 70 % (FNO) / 80 % (PRONAF) como **trava** | `checkup_basa` ✔ · `credit_review` só ressalva | ⚠ AUD-MET-11 |
| §5.2 `(vencido + prejuízo) > 0` ⇒ restrição SCR | `endividamento_scr` | ⚠ NaN/str — AUD-MET-16 |
| §5 parsing de saldos SCR (20 anos, `Valor_Max_Parc`) | `endividamento_scr._to_float` | ✖ AUD-MET-03 |
| §6.1 #02 / §6.2 garantias 130 % / 167 % / PRONAF | `checkup_basa` ✔ · parecer ignora | ⚠ AUD-MET-04 |
| §6.1 #09/#25 risco > C ou "sem risco calculado" bloqueia | `avaliar_restritivos_protocolo` | ⚠ AUD-MET-12 |
| §6.1 #19 reconsulta na data do protocolo | `consulta_vencida` ✔ (data inválida/futura ⚠) | ⚠ AUD-MET-16 |
| §6.3 porte oficial (Pequena-Média, Médio I/II, Grande > 300 M) | `legal.classificar_porte_oficial` (GAP-04) | ✔ (fora do escopo detalhado) |
| §2.4 `Check_up` TIR ∈ [15 %, 35 %] | `checkup_basa` `ALERTA` ✔ | ✔ |
| CET (GoalSeek), TFC/TLP, PRICE/SAC/SAM, alçadas | não modelados (opt-in futuros do GAP) | ℹ fora do escopo desta auditoria |

---

## 6. Plano de remediação sugerido (ordem de execução)

| Onda | Itens | Esforço | Efeito |
|:-:|:--|:-:|:--|
| **1 — Falhar fechado** | 01, 02, 24 (+ `numparse` único: 03, 16) | S+M | elimina aprovações indevidas por dado inválido |
| **2 — Parecer = motor oficial** | 04, 11, 12, 17 | S | parecer reflete as 12 travas e o teto de comprometimento |
| **3 — Guardrails de IA** | 05, 06, 07, 08 | M | impede cifra sem fonte, promessa e KPI trocado |
| **4 — LGPD/FinOps** | 09, 10, 19, 22 | M | PII fora de prompts; trava de orçamento confiável |
| **5 — Robustez de campo** | 13, 14, 15, 18, 20, 21, 23, 25 | M | qualidade da extração e rastreabilidade |

Cada correção deve **remover o `xfail`** do teste correspondente e manter `pytest` verde + `python -m src.cli --self-test` (Golden Master). Mudanças de comportamento do parecer (ondas 1–2) devem sair atrás de *flag* e ser comunicadas às agências piloto.

---

## 7. Limites desta auditoria

- **Coberto em profundidade:** engine (entradas adversariais, IRR, estrutura/ordem/ciclos do DAG, reprodutibilidade, Golden Master), `credit_review`, `checkup_basa` (limiares e consumo), `endividamento_scr`, `domain_fco` (escada/modelos), roteador Bedrock/guardrails/budget, `bot_brain`, `ai_flows`, `guardrails`.
- **Coberto por amostragem:** `socioambiental.py` (vegetação > 0,5 ha, parsing de decimais da geodesia) e `participantes_societario.py` (parser numérico e capital social); a lógica de outorga conjugal/árvore societária e os 10 critérios ASG **não** foram exercitados de forma adversarial.
- **Estático (sem teste):** `coach.py`, `contextual_help.py` (conteúdo; ver AUD-MET-17).
- **Não coberto:** paridade Java 21 Core (`BigDecimal`) × Python, comportamento real do Tesseract/Textract/Voxtral (mockados), UI.
- **Sem custo AWS:** nenhuma chamada Bedrock/Textract/S3 real foi feita; `AWS_*` removidas do ambiente dos testes por *fixture*.
