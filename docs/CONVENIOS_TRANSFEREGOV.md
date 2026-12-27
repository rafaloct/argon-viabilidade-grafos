# Convênios das prefeituras (Transferegov)

Mostra, na ficha do município, os convênios, contratos de repasse e termos de compromisso que a prefeitura pediu ou assinou com a União.

## Fonte

- API pública de transferências discricionárias: <https://api-publica.transferegov.gestao.gov.br/discricionarias>, sem chave, licença ODbL declarada na página da API. Conferida em 27/12/2026.
- Limite de pedidos: não encontrado na documentação. Por isso são no máximo 4 ao mesmo tempo, com cópia guardada.
- Rotas usadas: `/data-atualizacao`, `/propostas` e `/instrumento`.

## O que entra

- Pedidos dos últimos quatro anos, mais os aprovados que ainda estão no prazo.
- Só a administração municipal: prefeitura, fundos e fundações. Na API, a cidade é a da **sede de quem pede**. Sem esse filtro, Palmas receberia os convênios do governo do Estado inteiro.
- Valor do repasse e pago até agora. Pagamento vazio aparece como "a fonte não informa", nunca como zero.

Ficam de fora e-mail, telefone, endereço, conta bancária e nome de responsável, que a API devolve.

## O que já existia

`src/opportunities_feed.py` continua cuidando dos programas que recebem proposta (com quem pode pedir e prazo) e das emendas. Um convênio pode vir de emenda que já está na ficha: a tela avisa para não somar.

## Leitura e cópia

A API varia de menos de 1 segundo a mais de 25. Por isso:

1. A leitura é por município, só quando alguém abre a ficha, com até 4 pedidos ao mesmo tempo.
2. O resultado fica em arquivo e só é refeito quando `/data-atualizacao` muda. Essa data é conferida no máximo a cada hora, por trás: quem abre a ficha com cópia guardada não espera.
3. Se a leitura demora, a rota responde `buscando` em 10 segundos e a tela tenta de novo.
4. Fonte fora do ar: a tela usa a cópia guardada e avisa, ou diz que não houve resposta. Nova tentativa só depois de 30 minutos.
5. Página de propostas que falta invalida a leitura. Convênio sem resposta é contado na tela.

## Ligar

Desligado por padrão. No staging: `TRANSFEREGOV_CONVENIOS_ATIVO=true` e `TRANSFEREGOV_CONVENIOS_PASTA=/app/estado/convenios` (volume persistente).
