# Handoff: onde o trabalho está

Atualizado em 28/12/2026, 16:50 de Brasília. Quem continuar começa por aqui e atualiza este arquivo ao
fim de cada item. Sem segredo e sem dado de pessoa: o repositório é público.

## Estado

| Ambiente | Commit | Observação |
|---|---|---|
| Produção | `1dcf6d5` ou mais novo (`main`) | Publica a cada merge, em cerca de 1 min |
| Staging | `800398d` (`develop`) | Mesmo código. Banco próprio desde 28/12. Publica em 25 a 40 min; envio novo cancela o anterior |

Caso de referência, que não pode mudar sem decisão: VPL R$ 417.339,34, TIR 42,42%, financiamento
R$ 224.900,92. Issues abertas: 18. Fila e histórico: issue #176.

**Esteira do staging:** um executor só. Cada envio, em qualquer ramo, cria uma sincronização que disputa com ele.
Junte tudo numa ida e não envie mais nada até publicar.

## Frente ativa: auditoria científica (pedido do Rafael, 28/12)

**Regra:** mesclar só o que não muda valor calculado, preço, especificação nem dado real, com CI verde no
commit exato e prova no staging e em produção. O que muda valor fica em rascunho, com antes e depois.

### No ar, provado no staging e em produção
Seis cenários comparados: nenhum valor mudou.

| PR | O que resolve |
|---|---|
| #261 | Equipe lê `18.000` como dezoito mil |
| #262 | Premissas e método na API, no PDF e na planilha; sai "parecer favorável" sem base; "não há" e "indefinida" no lugar de número sem sentido; local do documento pelo município; Wp no modelo solar |
| #264 | Carta, investimento e crédito com nome próprio; dois totais de juros explicados; prévia com a TMA usada |
| #265 | Trocar o modelo limpa o projeto anterior; premissas no Resultado |
| #266 | Situação pré-protocolo no alto do Resultado e do memorial |

### Em andamento
**#271** (rascunho): Ano 6 inteiro em 1280 px; aviso dos números que ainda são do exemplo; emendas da ficha somam o
total; centavos da amortização explicados; giro acima do teto regional avisado. Falta passar pelo staging e mesclar.

### Aguardam decisão do Rafael (mudam valor; CI vermelho esperado)
As gravações de paridade guardam os valores de hoje e só são refeitas depois da decisão.

| PR ou tema | Hoje | Depois |
|---|---|---|
| #270 modelo vai inteiro para o cálculo: polpa de frutas | VPL R$ 1.754.334 | R$ 326.912 |
| #270 energia solar | R$ 1.570.053 | R$ 428.832 |
| #268 prejuízo não gera imposto a favor (preço R$ 1,80) | −R$ 839.932 | −R$ 953.274 |
| #269 juros do 1º ano pela taxa do contrato (15% ao ano) | R$ 395.663 | R$ 388.818 |
| Regime padrão: de "planilha" para Lucro Presumido | R$ 417.339 | R$ 538.300 |
| Regime padrão: de "planilha" para Lucro Real | R$ 417.339 | R$ 527.801 |
| IRPJ do último ano pago dentro do prazo | R$ 417.339 | R$ 354.310 |
| Giro no teto regional de Palmas (25% em vez de 30%) | R$ 417.339 | R$ 425.041 |

Também em aberto: contrato da Embrapa (R$ 250 por mês) para ligar em produção; autoria e termos dos desenhos
(`docs/PROCEDENCIA_DESENHOS.md`); datas e oferta comercial dos milestones.

## Relatório do Gemini, conferido no código

| Item | Resultado |
|---|---|
| P0.1 Carta × total | Não era erro de conta; o rótulo enganava. Corrigido (#264) |
| P0.2 Juros | Dois métodos; a nota fecha a diferença. O bônus de 15% está desligado: era coincidência. Os R$ 0,08 são arredondamento |
| P0.3 Troca de modelo | Confirmado. Estado corrigido (#265); os 22 campos descartados estão no #270 |
| P0.4 CSLL fora do caixa | **Refutado.** A CSLL sai do caixa no próprio ano. Ligar "CSLL no caixa" só adia o pagamento e **sobe** o VPL para R$ 449.129 |
| P0.4 ICMS reduzido a 4,25% | **Refutado.** É texto da política regional; o cálculo usa 17% |
| P0.4 regime da planilha | Confirmado: não é regime da lei e cobra 30% sobre todo o lucro acima de R$ 180 mil, em degrau |
| P0.4 serviço com ICMS e sem ISS | Confirmado e declarado na tela; calcular ISS é especificação nova |
| P0.5 veredito contraditório | Confirmado e corrigido (#266) |
| P1 solar | Rótulo corrigido para Wp (#262) |
| P1 `?ver=fontes` negado | **Não reproduz**: `?aba=municipios&ver=fontes` abre sem login |
| P1 FNO R$ 2,1 bi | Já saía como "Região Norte", com aviso de que a parte do Tocantins não foi publicada |
| P1 exportação pública | Não existe: PDF e planilha exigem login da equipe. Abrir é decisão de produto |
| P2 Ano 6 cortado, emendas de Palmas | Confirmados; #271 |

## Conferido e certo
- VPL, TIR e Usos = Fontes refeitos por fora em 400 cenários. Tela, PDF, página e planilha batem em quatro casos.
- Projeto salvo: salvar, atualizar, restaurar, documentos e acesso de quem criou, com operador comum.
- Fontes da ficha: todo número traz órgão, data e unidade; ANA 2021, FUNAI 2022 e INCRA 2013 saem como "base antiga".
- Paridade Java × Python em 5.150 casos: modelos (10 de 10) e bordas (25 de 25) idênticos; sorteados, 72,7% nos
  valores (eram 53,2% em 27/11) e nenhum erro do Java. O Java não responde a ninguém: roda só em comparação.

## Lacunas conhecidas, sem PR
1. **Equipe não reabre no formulário um projeto salvo em outra visita.** Desenho: botão no processo; rota que devolve os
   dados e a base; o formulário envia o que estava salvo mais o que a pessoa mudou, sem perder campo que não aparece.
2. Premissas sem campo na tela: ritmo de venda, energia, prazos, retirada dos sócios. Efeito no VPL de referência:
   energia a R$ 0,60 por kWh, −R$ 73.470; folha em dobro, −R$ 157.455; ritmo de 40% a 80%, −R$ 149.368.
3. Zero digitado vira o padrão em seis campos. O aplicativo avisa; a equipe, não.
4. Diferença Java × Python nos casos sorteados: causa não isolada.

## Como trabalhar aqui
- `main` publica produção: merge por squash, um de cada vez. Regra em `VERSIONING.md`; esteira em `docs/ENTREGA_CI_CD.md`.
- Para o staging: ramo novo a partir da `develop`, com merge do PR, e um só envio por lote.
- Teste de projeto salvo só no staging, com nome começando por `SINTETICO`.
- Banco: a migration entra primeiro no staging, com prova, e depois na produção.

## Próximo passo exato
1. #271: staging, prova, merge, prova em produção.
2. Com a decisão do Rafael: atualizar o rascunho aprovado, refazer as gravações de paridade e seguir a regra acima.
3. Lacuna 1.
