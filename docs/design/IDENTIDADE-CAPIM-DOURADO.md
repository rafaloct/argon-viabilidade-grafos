# Identidade visual: solo, vereda, rio e um fio de capim dourado

Vale para o app Flutter (`apps/desenvolve_to_flutter/lib/cerrado.dart`) e para a
tela da equipe (`src/static_index.html`). Só muda a apresentação.

## Escolhas

| Elemento | Regra |
|---|---|
| Fundo | Areia `#F3F2EC` na página e branco no conteúdo. O creme amarelado saiu. |
| Vereda | `#123638` na abertura e `#1B4D4F` em títulos de seção, botões e abas. |
| Solo | `#8A3F20` em foco do teclado, passo concluído e “Por que perguntamos”. |
| Rio | `#1D5B7E` em informação; é também a escala do mapa de investimento. |
| Dourado | `#D49B2A` só como traço de 1 ou 2 px. Nunca é fundo nem texto sobre claro. |
| Cantos | 2 px em marca e barra; 4 px em botão, campo e superfície. |
| Sombra | Só no que passa por cima da página (a lista da busca). O resto se separa por fio. |
| Títulos | Fraunces, alinhados à esquerda. |
| Números | Plus Jakarta Sans com `tnum`: a Fraunces não tem algarismos de largura igual. |
| Situação | Palavra com uma marca quadrada na cor. Sem fundo colorido. |
| Volta | Um botão só, “Voltar para …”, com seta, no alto à esquerda (ou à esquerda do rodapé, nas etapas). |

As cores do mapa de investimento passam no validador de escala ordenada: um tom
só, do claro para o escuro, com a ponta clara em 2,18:1 sobre branco.

## Limite cultural

O capim dourado aparece como ideia de estrutura: fios retos e paralelos, em quatro
cores e espessuras. Os fios não se cruzam e não formam trama.

Fica de fora: grafismo indígena, cópia de cestaria ou de trançado tradicional,
símbolo sagrado e foto de pessoa ou comunidade usada como enfeite. O zigue-zague
que existia antes, chamado de “trançado” no código, foi retirado por esse motivo.
Usar referência direta de uma comunidade depende de conversa e autorização dela.

As fotos oficiais de autores de emenda continuam: são informação da fonte.

## O que os testes garantem

- `test/identidade_test.dart`: contraste de cada par de cor, cantos e sombra só
  pelos tokens, abas em uma linha com teclado, alvo de 48 e volta única.
- `tests/test_identidade_visual.py`: o mesmo contrato na tela da equipe.

## Autores de emenda e fotos

- As 14 fotos são as da Câmara já guardadas no projeto, com fonte, termos e
  SHA-256 em `lib/analises/parlamentares.dart`. A tela da equipe usa os mesmos
  arquivos por `/static/parlamentares/{id}.jpg`; não há link para fora.
- A foto só aparece quando o nome da base é igual ao do cadastro. Nos outros
  casos ficam as iniciais, e o cargo diz “não informado na fonte”.
- No mapa, cada marcador é um autor em um município. Marcadores que se encostam
  viram um número; tocar aproxima ou abre a roda de autores. Escape recolhe.
- O marcador mostra investimento registrado na base, nunca presença física. A
  legenda diz isso, e a lista ordenável traz os mesmos dados em texto.

## Texto e impressão

- Nenhum texto termina em reticências. Campo estreito repete a escolha por
  extenso embaixo. No celular, tabela larga vira blocos: o título da coluna
  aparece ao lado de cada valor, e o leitor de tela continua ouvindo uma tabela.
- O resumo de 1 folha (município ou oportunidade) existe além da versão completa.
- Na impressão ficam conteúdo, fonte e números, em preto sobre branco, sem menu,
  mapa ou botão. Cartão e linha não se partem entre folhas.

## Próxima onda

- Cores das regiões e da PNDR no mapa: categorias demais para distinguir só por
  cor. O mapa ficou como estava, a pedido.
- Impressão direta pelo app Flutter: o navegador só imprime a parte visível do
  desenho. Por enquanto o app aponta para a versão da tela da equipe.
