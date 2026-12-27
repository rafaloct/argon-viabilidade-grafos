# Obrasgov.br: qual API usar e como

Conferido na fonte em 27/12/2026.

## A API certa

- **Usar:** `https://api-publica.obrasgov.gestao.gov.br/obras`. Aberta, sem chave, licença ODbL 1.0. Documentação: <https://api-publica.obrasgov.gestao.gov.br/obras/docs>.
- **Não usar:** `https://api.obrasgov.gestao.gov.br`. O [aviso oficial](https://www.gov.br/obrasgov/pt-br/ferramentas-de-gestao-e-transparencia/api-de-dados-abertos-obrasgov-br_novo) deu prazo até 31/08/2026, e ela nos devolve 403. Um teste impede que volte ao código.

## Rotas

| Rota | O que traz | Uso hoje |
|---|---|---|
| `/data-atualizacao` | Data da última carga | Data-base das obras da CODEVASF |
| `/projeto-investimento` | Obra, situação, responsável, valor previsto. Tocantins: 3.022 | Obras da CODEVASF |
| `/geometria` | Município do ponto da obra | Obras da CODEVASF |
| `/execucao-fisica` | Percentual informado | Obras da CODEVASF |
| `/empenho` | Valor empenhado e pago | Obras da CODEVASF |
| `/contrato` | Contratos da obra, com fornecedor | Não usada |
| `/historico-situacao-cancelada-paralisada` | Motivo de parada ou cancelamento | Não usada |
| `/estudo-viabilidade` | Se há estudo e de que tipo | Não usada |

## Como o marcador entra no desenho

Hoje a coleta lê `/data-atualizacao` primeiro, guarda como data-base e refaz tudo a cada 7 dias. A troca proposta é conferir só o marcador uma vez por dia e refazer a coleta apenas quando ele mudar. Assim o dado fica mais novo com menos pedidos. Se o marcador não responder, a cópia continua valendo pelos 7 dias atuais.

Essa troca mexe em `src/codevasf_obras.py`, que o PR #159 também altera. Por isso ela fica para depois do #159.

## Como saber se a fonte mudou

`tests/fixtures/obrasgov_contrato.json` guarda rotas, filtros e campos do openapi oficial. Os testes conferem, sem rede, que o código só pede o que existe ali. Para comparar com a fonte atual:

```bash
python scripts/conferir_obrasgov.py
```

O comando falha se sumiu alguma rota, filtro ou campo. Campo novo é só avisado.
