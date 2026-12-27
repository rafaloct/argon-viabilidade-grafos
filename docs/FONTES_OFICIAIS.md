# Fontes oficiais por município

Um arquivo por fonte em `src/fontes_oficiais/dados/`. O servidor lê só essa cópia: a tela não
espera pelo órgão, e a queda dele não derruba nada. **Desligado por padrão.**

| Variável | Efeito |
|---|---|
| `FONTES_OFICIAIS` vazia | Nada muda na tela |
| `FONTES_OFICIAIS=bndes,ibama` | Liga só as citadas |
| `FONTES_OFICIAIS=todas` | Liga todas as que têm arquivo válido |

Ligar em produção é decisão do Rafael, separada do merge.

## Regras

1. Todo dado traz órgão, link, licença, data-base e hora da leitura.
2. Sem registro não é zero. Fonte que não foi lida diz o motivo e não mostra número.
3. Nada de nome, CPF, CNPJ, processo ou coordenada. Só total ou limite que o órgão publica.
4. Cópia feita por outro órgão aparece como cópia, com o nome de quem copiou.
5. Resposta cortada, município desconhecido ou campo ausente é erro: o arquivo anterior fica.
6. Se o serviço recusar a leitura, não se contorna. Registra e segue.

## Atualizar uma fonte

`python -m scripts.fontes.<id>` lê a fonte, confere o contrato e troca o arquivo. A mudança entra por PR.
Passada a validade do arquivo, a tela avisa que pode haver dado mais novo.

## Acrescentar uma fonte

Três arquivos novos: `scripts/fontes/<id>.py`, `src/fontes_oficiais/dados/<id>.json` e
`tests/test_fonte_<id>.py`. A tela não muda. O contrato é conferido em `src/fontes_oficiais/__init__.py`.
