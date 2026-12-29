# Auditoria da entrega técnica e da metodologia, 28/12/2026

**Fato** foi medido ou lido no código. **Inferência** é conclusão tirada de fatos. **[confirmar]** depende de fonte ou
pessoa de fora. Caso de referência: charque, VPL R$ 417.339,34, TIR 42,42%, crédito R$ 224.900,92.

**Estado:** tudo o que está como corrigido foi publicado e provado no staging e em produção em 28/12/2026.

## Veredito: preenchimento facilitado ou maquiado?

**No Radar, facilitado.** Todo número da ficha traz órgão, data e unidade, e base velha é marcada.

**No simulador, era maquiado.** A conta era real e refeita por fora sem erro, mas a tela escondia de quem eram os
números: um clique dava resultado verde com dados do charque, 15 premissas não apareciam, e os modelos de referência
levavam só parte dos seus dados à conta. Nove dos dez saíam de 1,5 a 5,4 vezes melhores do que são.

**Agora é facilitado, com um limite.** O esforço é o mesmo, tudo o que entra na conta está à vista e os modelos valem o
que são. O limite: 13 das 15 premissas ainda não têm campo. A pessoa vê, mas não muda.

| Medida | Antes | Depois |
|---|---|---|
| Campos visíveis de início | 17 | 17 |
| Campos em "Ajustes técnicos", sem contar itens e equipe | 23 | 23 |
| Cliques até o resultado, sem digitar nada | 1 | 1, com aviso de que os números são do exemplo |
| Premissas usadas sem informar e mostradas com valor | 0 de 15 | 15 de 15 |
| Dessas 15, as que a pessoa consegue mudar na tela | 2 | 2 |
| Notas de método no resultado | 0 | 6 |
| Dados do modelo de queijo que chegam à conta | 15 de 42 | 42 de 42 |

Nenhum passo ou campo foi acrescentado. As 15 incluem as garantias padrão e quatro custos fixos na fórmula.

## Frente 1: cálculos

**Fato, confere**
- VPL, TIR e Usos = Fontes refeitos por fora em 400 cenários sorteados.
- A CSLL **sai do caixa** no próprio ano. A opção "CSLL no caixa" só adia o pagamento: o VPL sobe para R$ 449.129,26.
- Juros de R$ 65.975,99 (anual) e R$ 56.176,42 (mensal) são dois métodos. O VPL usa o primeiro.
- Dívida quitada no 6º ano. A sobra de R$ 0,08 na amortização mensal é arredondamento de parcela.

**Fato, corrigido, muda valor**
- Prejuízo gerava imposto negativo, que entrava como dinheiro a favor, em 51 dos 400 cenários (#268).
- Juros do 1º ano ficavam em 0,643% ao mês com qualquer taxa (#269).

**Fato, aberto**
- O regime padrão não existe na lei. Acima de R$ 180 mil de lucro, cobra 30% sobre todo o lucro, em degrau.
- O IRPJ do último ano, de R$ 124.408,58, fica fora do VPL. Dentro do prazo, o VPL seria R$ 354.310,08.
  Corrigido (#284).
- O giro padrão é 30% dos itens fixos, ou 22,7% do financiamento. O FNO 2026 permite até 1/3. O teto de 25% em Palmas,
  citado pela política regional do sistema, não tem fonte.

**Convenção, não erro:** o VPL desconta o investimento inteiro e usa o saldo já sem a dívida. Só do projeto, seria
R$ 611.660,06; só do sócio, R$ 642.240,26. A tela diz isso agora.

**Paridade Java × Python:** 5.150 casos, nenhum erro do Java. Modelos e bordas idênticos (35 de 35). Nos sorteados,
72,7% dos valores (eram 53,2% em 27/11). Inferência: a diferença está nas opções avançadas (reforma tributária, bônus,
ICMS-ST). O Java não responde a ninguém.

**Fato, corrigido (#280):** a frase da solvência usava a média. No modelo de capim-dourado, a tela dizia "Alta Solvência" (média de
3,96) ao lado de "projeto não paga a dívida" (pior ano abaixo de 1,00).

## Frente 2: preenchimento

- Fato, corrigido: na tela da equipe, `18.000` virava 18, `2.000.000` virava 2 e, em Chrome fora do português, `1,54`
  virava 154. São 28 campos na página e mais os que ela cria; todos leem o formato brasileiro (#261).
- Fato, corrigido: "Lido como 1.540" repetia o digitado (#264).
- Fato, corrigido: trocar o modelo deixava documento, garantias, itens e equipe do projeto anterior (#265).
- Fato, corrigido (#270): os modelos vão inteiros para a conta, no aplicativo e na equipe. Tilápia e gado têm ICMS zero, e o
  formulário trocava zero por 17%.
- Fato, corrigido (#274): na equipe, a resposta atrasada de um cálculo cobria a do mais novo, e a abertura da página
  trocava o percentual financiado já digitado.
- Fato, aberto: zero digitado pela pessoa vira o valor padrão em seis campos. O aplicativo avisa; a equipe, não.
- Inferência: premissas do charque puxam o VPL para cima em outros produtos. Medido no caso de referência: energia a
  R$ 0,60 por kWh, −R$ 73.470; folha em dobro, −R$ 157.455; vendas de 40% a 80% da quantidade, −R$ 149.368.
  **[confirmar]** a tarifa de energia atual; a usada é R$ 0,05236 por kWh.

## Frente 3: projeto salvo

- Fato, confere no staging, com operador comum: salvar com respostas socioambientais, atualizar, restaurar, abrir os
  documentos, acesso de quem criou. Quem não tem vínculo recebe 404.
- Fato, aberto: a equipe não reabre no formulário um projeto salvo em outra visita.

## Frente 4: fontes

- Fato, confere em Palmas: IBAMA, INPE, ANA, INCRA, ICMBio, FUNAI, BNDES, Tesouro, Banco Central, Conab e Transferegov
  com data. ANA 2021, FUNAI 2022 e INCRA 2013 saem como "base antiga".
- Fato: a Conab traz praça, mês e unidade, e avisa quando a pesquisa é por arroba ou litro. Embrapa só no staging.
- Fato, corrigido no #271: as emendas de Palmas somavam R$ 11,8 mi na lista e R$ 11.685.737 no título.
- **[confirmar]** com a Conab a licença dos arquivos. A ficha já diz que falta consultar.

## Frente 5: documentos

- Fato: tela, PDF, página e planilha trazem os mesmos VPL, crédito, total, recurso próprio e valor presente em quatro
  casos, um deles com prejuízo. O resumo sai em uma folha, com o mesmo total da ficha.
- Fato, corrigido (#262): a planilha dizia "PARECER BANCÁRIO FAVORÁVEL", "GARANTIDO" e "CONFORME LIMITE" sem verificar;
  o PDF escrevia "TIR -%", ponto de equilíbrio negativo, "12%" com outra taxa e "Palmas/TO" em todo documento.
- Fato: o texto do memorial e o hash não mudaram.

## Frente 6: metodologia declarada

- Fato, corrigido: o Resultado, o PDF e a planilha dizem o que foi informado, o que é premissa e como o VPL é feito.
- Fato, corrigido (#266): a situação pré-protocolo abre o Resultado e o memorial. Antes, resultado verde e "não avançar"
  apareciam em telas diferentes.
- Fato, aberto: 13 das 15 premissas ainda não têm campo. A pessoa confere, mas não contesta na tela.

## Relatório do Gemini

| Item | Conclusão |
|---|---|
| P0.1 Carta × investimento total | Refutado como erro de conta; confirmado como rótulo enganoso. No ar (#264) |
| P0.2 Dois totais de juros | Refutado como erro. O bônus de 15% está desligado. Nota no ar (#264) |
| P0.3 Estado ao trocar modelo | Provado. Estado corrigido (#265); modelo inteiro na conta (#270) |
| P0.4 CSLL fora do caixa | Refutado |
| P0.4 ICMS reduzido a 4,25% | Refutado: o cálculo usa 17% |
| P0.4 Regime da planilha; serviço com ICMS e sem ISS | Provados e declarados na tela; mudar é decisão |
| P0.5 Veredito contraditório | Provado e corrigido (#266) |
| P1 kWp × Wp | Provado no nome, corrigido (#262). Não muda valor: quantidade e preço já estavam em Wp |
| P1 FNO R$ 2,1 bi | Já saía como Região Norte, com aviso |
| P1 catálogo negado sem login | Não reproduz |
| P1 exportação pública | Provado que faltava. Rascunho pronto em CSV: abrir ao público é decisão de produto |
| P2 Ano 6 e somas à vista | Provados. #271 |

## O que mudou de valor: antes e depois

Decisão de 28/12/2026, 16:56 de Brasília: aplicar as três correções. Fundamento: são erros, não mudança de
especificação, e manter número inflado depois de auditado seria a maquiagem que a auditoria mandou corrigir.

| Caso | Antes | Depois |
|---|---|---|
| Referência | R$ 417.339,34 | R$ 417.339,34 |
| Preço de R$ 1,80 (#268) | −R$ 839.932,14 | −R$ 953.274,33 |
| Juros de 15% ao ano (#269) | R$ 395.663,05 | R$ 388.818,27 |
| Modelo de queijo coalho (#270) | R$ 1.859.894 | R$ 1.263.516 |
| Modelo de polpa de frutas | R$ 1.754.334 | R$ 318.761 |
| Modelo de farinha de mandioca | R$ 1.295.206 | R$ 578.904 |
| Modelo de mel | R$ 975.427 | R$ 489.312 |
| Modelo de tilápia | R$ 1.304.863 | R$ 440.809 |
| Modelo de cerâmica | R$ 1.769.066 | R$ 938.172 |
| Modelo de capim-dourado | R$ 1.039.089 | R$ 304.155 |
| Modelo de gado de corte | R$ 741.323 | R$ 302.326 |
| Modelo de energia solar | R$ 1.570.053 | R$ 422.572 |

Projeto já salvo guarda o resultado da época no PDF, na planilha e no memorial do processo. O número novo só aparece
quando alguém recalcula ou atualiza. Dos 628 projetos em produção, 33 têm juros diferentes de 8% e 11 têm imposto
negativo; nenhum foi alterado.

## Ainda para decidir

| Tema | Hoje | Depois |
|---|---|---|
| Nenhuma | — | — |

Decidido em 28/12/2026, às 22:16 de Brasília: os tetos de giro da tela (25%, 35% e 50%) deram lugar a 1/3 do
financiamento, a regra do FNO 2026. Nenhum valor mudou.

Decididos às 20:49: imposto do último ano dentro do VPL (#284), Presumido de serviço em 32%
(#283) e memória de cálculo em CSV sem login (#279). As tabelas deste relatório trazem os valores de antes dessas três.

**Regime tributário:** nenhum é sempre melhor, então trocar o padrão só muda o erro de lugar.

| Caso | Planilha (hoje) | Lucro Real | Presumido | Simples |
|---|---|---|---|---|
| Referência | 417.339 | 527.801 | 538.300 | 326.793 |
| Preço de R$ 2,00 | −192.373 | −162.161 | −312.585 | −634.563 |
| Polpa de frutas | −315.229 | −234.444 | −213.568 | 318.761 |
| Energia solar | 422.572 | 512.089 | 628.446 | 446.402 |

Decisão do Rafael em 28/12/2026, 19:32 de Brasília: a pessoa escolhe o regime antes de calcular, sem padrão. No ar (#280).
