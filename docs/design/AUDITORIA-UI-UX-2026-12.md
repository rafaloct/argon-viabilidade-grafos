# Auditoria de interface e navegação, dezembro de 2026

Feita sem editar código, sobre a cópia de trabalho do PR #157. Medidas em 360 e
1280 px, com a base real guardada. Parte do decreto (mapa, vocações, zeros, faixa
de fontes, tabela do app e resumo de 1 folha) já estava escrita quando este fluxo
chegou; por isso não aparece como achado, e sim no estado das camadas.

## Inventário

| Área | Onde | Como se chega | Como se volta |
|---|---|---|---|
| Radar | app, `/?aba=municipios`; equipe, “139 Municípios” | aba; busca; link com filtro | app: trilha e link; equipe: só fechar o painel |
| Mapa e marcadores | nos dois | dentro do Radar | “Ver TO inteiro” na equipe; “Voltar para o mapa inteiro” no app; Esc recolhe o grupo |
| Ficha do município | nos dois | mapa, tabela ou busca | painel com Fechar e Esc; no app também tem página própria |
| Drill do autor | só equipe | foto, marcador ou lista | Fechar; não volta ao município de origem |
| Simulador | equipe, 9 módulos; app, 3 passos | aba inicial | “Voltar para …” em cada etapa |
| Outras abas da equipe | 11 abas; 7 visíveis em 1280 e 2 em 360 | uma linha e menu “Mais” | troca de aba |

## Achados, por impacto e esforço

| # | Achado, com medida | Impacto | Esforço | Camada |
|---|---|---|---|---|
| 1 | Painel da equipe não prende o foco: 25 de 25 toques em Shift+Tab caem atrás do fundo escuro; falta `aria-modal` | Alto | Baixo | Componentes |
| 2 | Simulador em 360: 9 tabelas rolam para o lado (até 900 px em 280) e o quadro de Liberação sai da tela | Alto | Médio | Componentes |
| 3 | Detalhe da oportunidade em 360: nome longo de órgão, vocação ou município passa da borda (até 390 px) | Alto | Baixo | Componentes |
| 4 | Tabela do app em 360: “R$” se separa do valor e “Oport.” quebra no ponto | Médio | Baixo | Componentes |
| 5 | Autor aberto a partir da ficha não volta para a ficha | Médio | Baixo | Fluxo |
| 6 | Equipe não guarda município nem aba no endereço: recarregar perde o lugar | Médio | Médio | Fluxo |
| 7 | Equipe em 360: o mapa começa em 1.772 px e a lista em 2.849 px, depois de seis indicadores em blocos | Médio | Médio | Componentes |
| 8 | 37 tamanhos de letra na web, 8 deles abaixo de 12 px (até 9,9 px); 33 no app, 6 abaixo de 12 (até 10,4) | Médio | Médio | Fundação |
| 9 | Selo da aba Demonstrativos com contraste 3,62:1; o mínimo é 4,5 | Médio | Baixo | Fundação |
| 10 | 99 cores escritas na web e 42 no app; parte repete token com outro valor | Baixo | Alto | Fundação |
| 11 | Radar da equipe tem 21.500 px de altura em 360, com 12 itens por grupo | Baixo | Médio | Fluxo |
| 12 | Simulador em 360: a barra dos 9 módulos fica presa no topo e cobre 320 de 740 px; em 1280, “Giro · dinheiro parado” é cortado (visto nas imagens da camada 1) | Alto | Baixo | Componentes |

O botão de ajuda (“!”) também aparece na medição automática, mas é falso alarme:
o fundo dele é um degradê, que o medidor não lê.

## Plano

1. **Fundação:** achados 8 e 9; tokens de letra e espaço; piso de 12 px.
2. **Componentes:** achados 1, 2, 3, 4, 7 e 12; faixa editorial no lugar dos blocos
   de indicador, com os mesmos seis números; revisão de volta, marcador e fontes.
3. **Fluxo:** achados 5 e 6; conferência das abas em uma linha e do resumo de 1
   folha.

Ficam para depois: o 10 inteiro, porque trocar 99 cores de uma vez esconde
regressão, e o 11, que pede decisão sobre a leitura do Radar.

Não mudam: regra de cálculo, dados, cor do mapa e número de abas.

## Resultado por camada

| Camada | Achados resolvidos | Evidência |
|---|---|---|
| Fundação | 8, 9 | `camada1-360.jpg`, `camada1-1280.jpg` |
| Componentes | 1, 2, 3, 4, 12 e parte do 7 | `camada2-360.jpg`, `camada2-1280.jpg` |
| Fluxo | 5, 6 | `camada3-fluxo-e-folhas.jpg` e os dois PDFs |

Medida final em 360 e 1280 px, nas 13 telas da equipe: nenhuma falha de
contraste, alvo ou nome, nenhum texto fora da tela e nenhuma rolagem lateral.

O achado 7 está resolvido em 1280 (uma linha em vez de duas). Em 360 os seis
números continuam em duas colunas, antes do mapa.

O achado 1 vale quando há fundo escuro atrás do painel. Em 1280 o painel fica ao
lado, a página continua em uso e o foco circula livre, de propósito.

Ficam abertos: 10 e 11, com o motivo dito no plano.
