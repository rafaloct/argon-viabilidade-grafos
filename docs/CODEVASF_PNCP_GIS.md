# CODEVASF pelo PNCP e pelo Geoportal: dá para fazer camada por município?

**Não, hoje.** Conferido em 27/12/2026, só em endereço oficial. Por isso esta entrega é documento, conferência e
testes, sem tela e sem fonte nova. As fontes já usadas estão em `docs/CODEVASF_FONTES.md`.

## O que foi conferido

| Afirmação da pesquisa | Resultado | Onde |
|---|---|---|
| O CNPJ 00.399.857/0001-26 é da CODEVASF no PNCP | **Confirmado.** Órgão federal, ativo | [Cadastro do órgão](https://pncp.gov.br/api/pncp/v1/orgaos/00399857000126) |
| Há unidade no Tocantins | **Confirmado.** Uma de 19: 195018, 10ª Superintendência Regional, em Palmas | [Unidades](https://pncp.gov.br/api/pncp/v1/orgaos/00399857000126/unidades) |
| Dá para achar os contratos do Tocantins pela unidade | **Não.** De julho a setembro de 2026 são 170 contratos, todos na unidade do Distrito Federal, e nenhum na 195018 | [API de consulta](https://pncp.gov.br/api/consulta/swagger-ui/index.html) |
| O contrato diz o município da obra | **Não.** O município é o da unidade que contratou. Só 8 dos 170 citam “Tocantins” no texto | Mesma API |
| O Geoportal tem FeatureServer com limite de 2.000 registros | **Não verificado.** O endereço responde 403 com desafio antirrobô. Não contornamos | `geoportal.codevasf.gov.br` |

## Por que não virou camada

Pôr no mapa pelo município da unidade colocaria as 170 contratações em Brasília. Deduzir o município pelo texto
acertaria poucas e erraria sem aviso. Nos dois casos, a tela afirmaria o que a fonte não diz.

## Limites da API do PNCP

| Ponto | O que observamos |
|---|---|
| Acesso | Aberto, sem chave |
| Página | 50 por vez. Com 500, e o ano inteiro, a resposta passou de 50 segundos |
| Filtro obrigatório | Data inicial e final |
| Sem resultado | Código 204, sem corpo |
| Atualização | Cada órgão envia os seus. A API não informa uma data-base única |
| Licença dos dados | Não encontrada na documentação da API |
| Dado de terceiro | O contrato traz nome e CNPJ ou CPF do fornecedor. **Não lemos para a saída, não mostramos e não guardamos** |

## Como refazer a conferência

```bash
python scripts/conferir_codevasf_pncp.py 20260701 20260930
```

Só leitura, sem chave. Se o total lido não bater com o declarado pela fonte, para com erro. Não roda no CI nem
no sistema.

## O que destrava a camada

1. A CODEVASF informar o endereço público das camadas e a licença, ou enviar o arquivo.
2. Os contratos passarem a sair com a unidade 195018, ou com o campo que liga ao Obrasgov.br.

Até lá, para obra por município, a fonte certa continua sendo o Obrasgov.br, já no sistema.

## Riscos

- Um período mostra um retrato: outro trimestre pode ter contrato na unidade do Tocantins.
- Contar “Tocantins” no texto do contrato é pista, não localização.
