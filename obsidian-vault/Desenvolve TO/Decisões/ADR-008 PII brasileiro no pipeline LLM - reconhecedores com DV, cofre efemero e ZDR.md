# ADR-008 — PII brasileiro no pipeline LLM: PatternRecognizers com dígito verificador, cofre efêmero por requisição e contrato ZDR

- **Data**: 2026-11-26
- **Status**: Aceito
- **Referências**: `docs/AGENDA-PESQUISA-2026-11-26.md` §FILA-PII-01 · benchmark [candido.ai — Presidio PII brasileiro](https://candido.ai/pt-br/blog/presidio-pii-brasileiro) · `src/pii_recognizers.py`, `src/guardrails.py`, `src/ai_flows.py`, `tests/test_pii_br_recognizers.py` · FIX-MET-09/25 (AUD-MET-17/25)

## Contexto

O benchmark externo mediu o Microsoft Presidio de fábrica (spaCy `pt_core_news_sm`) em 11 casos de PII brasileiro: detectou 6/11, falhou totalmente em CPF, CNPJ e placa Mercosul e reclassificou RG como `PERSON`, CEP e cartão como `LOCATION`. Nossa camada própria (`guardrails.sanitize_pii`, FIX-MET-09/25) já mascarava CPF/CNPJ/RG por regex, mas **sem dígito verificador** — corridas de 11/14 dígitos eram mascaradas cegamente e CNH, PIS/PASEP, placa e cartão não tinham reconhecedor próprio (o mesmo déficit de cobertura e reclassificação medido no Presidio).

## Decisão

1. **Reconhecedores dedicados** (`src/pii_recognizers.BR_PII_RECOGNIZERS`): `email, cartao, cnpj, cpf, pis, cnh, phone, placa, cep, rg, endereco` — tipos próprios por entidade, nunca rótulos genéricos.
2. **Dígito verificador obrigatório em corridas nuas** via `validate-docbr` (CPF, CNPJ, CNH, PIS — mod-11 oficial) e Luhn para cartão: um número nu só é PII quando valida de fato (anti-falso-positivo/anti-reclassificação). Documento **pontuado** com DV suspeito ainda mascara (typo de documento real continua sensível — lado seguro da LGPD). Custo medido em texto curto: ~0,16 ms (regex + mod-11).
3. **RG sem DV**: não existe dígito verificador nacional unificado (cada UF tem regra própria; o caso do benchmark `12.345.678-9` nem passaria na regra de SP) — RG permanece por formato/contexto, documentado.
4. **Placa**: Mercosul `LLLNLNN` (`BRA2E19`) sempre detectada (formato exclusivo). Formato antigo `LLL-NNNN`/`LLL NNNN` só com contexto (`placa`/`veículo`/`carro`/`moto`/`renavam`) — protocolos `FNO-2026-777` e marcos `FNO 2026` colidem com o formato e não são PII (regressão detectada e corrigida na suíte).
5. **Cofre efêmero `PiiTokenVault`**: PII vira `{{PII:<tipo>.<rand8>}}` (`secrets`, não-adivinhável, único por requisição); o mapa vive só em memória, nunca é persistido nem enviado a provedores, e `rehydrate` restaura valores localmente no resultado pós-LLM (pseudonimização reversível — LGPD art. 12/13). Já aplicado em `interpretar_retorno_gestor` (resumo/itens/protocolo saem reidratados para o operador). `pseudonymize_pii`/`rehydrate_pii` seguem cobrindo o cofre por-campo em payloads estruturados.
6. **Fronteira `:free` intacta**: `detect_pii` alimenta o mesmo `if pii and not free_tier_pii_allowed()` — qualquer tipo novo também bloqueia modelos `:free` (CNH/placa testadas).
7. **`extract_with_llm` mantém máscara irreversível** (`[cpf_removido]`…): a saída é estruturada (não ecoa PII) e o contrato AUD-MET-17 pinado no benchmark interno exige a máscara no prompt — cofre só onde a re-hidratação agrega valor.

## Contrato ZDR (Zero Data Retention) — provedores

| Provedor | Retenção de prompt | Uso no pipeline |
| :--- | :--- | :--- |
| **AWS Bedrock** (`invoke_bedrock_messages`, tiers do TaskTier) | ZDR nativo por contrato de serviço AWS — conteúdo não é retido nem usado para treino; guardrail `leizat77ge1c` ativo | Provider preferencial; recebe texto já pseudonimizado |
| **OpenRouter — modelos pagos** | Depende da política de cada provedor subjacente; assume-se ZDR somente em endpoints pagos documentados | Só recebe texto mascarado/pseudonimizado |
| **OpenRouter — `:free`** | **Sem ZDR garantido** (conteúdo pode ser retido/usado) | **Bloqueado** quando `detect_pii` encontra qualquer tipo — única exceção: `AI_ALLOW_FREE_TIER_PII` explícita |

## Consequências

- 11/11 casos do benchmark BR cobertos com tipo correto e zero falso negativo (suíte `test_pii_br_recognizers.py`, incl. com/sem pontuação, ambiguidade CNH×PIS por contexto e prioridade determinística).
- Números monetários, protocolos e marcos normativos não são mais mascarados por engano (DV/contexto como gate).
- O valor real de PII nunca cruza a fronteira do provedor; a reversibilidade é estritamente local e efêmera por requisição.
- Nova dependência pinada `validate-docbr==1.10.0` (pure-python, release estável).
- Adoção futura do `PiiTokenVault` em outros fluxos que ecoe prosa com PII (ex.: polimento narrativo) é plugável via `sanitize_pii(..., vault=)`.
