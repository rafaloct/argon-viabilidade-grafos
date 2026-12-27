# Gemini: o que existe e o que falta

Conferido em 27/12/2026 na documentação do Google. **Nada foi ligado e nenhuma chave foi criada.**

## Como entra

O app já fala o formato da OpenAI (`src/ai_flows.py`). O Google oferece o Gemini nesse mesmo formato,
em `https://generativelanguage.googleapis.com/v1beta/openai/`. Não é preciso código novo de conexão:

| Variável | Valor |
|---|---|
| `OPENROUTER_BASE_URL` | `https://generativelanguage.googleapis.com/v1beta/openai` |
| `OPENROUTER_API_KEY` | chave do Gemini |
| `AI_EXTRACT_MODEL` | nome do modelo, sem prefixo `google/` |
| `AI_EXTRACT_MODEL_FALLBACKS` | outro modelo do Gemini; vazio tenta nomes do OpenRouter, que o Google não tem |
| `AI_GEMINI_PAGO` | `true` só com cobrança ativa no projeto da chave |

O endereço vale também para o áudio e para o texto do projeto. `AI_STT_MODEL` e `AI_POLISH_MODEL`
precisam de modelo do Gemini, senão essas duas partes falham e o app segue sem IA nelas.

## A trava

Pelos [termos da API](https://ai.google.dev/gemini-api/terms), no nível gratuito o Google usa o conteúdo
para melhorar produtos, pessoas podem ler, e dado pessoal não deve ser enviado. No nível pago, não.
A chave e o modelo são os mesmos nos dois, então o app não descobre sozinho em qual está.

- Sem `AI_GEMINI_PAGO=true`, o endereço do Google conta como gratuito.
- Provedor gratuito não recebe relato com dado pessoal, áudio nem **documento anexado**.
- Documento não passava por essa trava em nenhum provedor. Agora passa, e a tela diz que não foi lido.

## O que depende do Rafael

1. Criar a chave, que inclui aceitar os termos do Google.
2. Ativar a cobrança e definir um teto de gasto.
3. Autorizar o envio de dado de cliente ao Google.

Estado até lá: **não ligado**. A chamada real não foi testada, porque depende da chave.
