# Handoff: onde o trabalho está

Atualizado em 28/12/2026, 15:40 de Brasília. Quem continuar começa por aqui e atualiza este arquivo ao
fim de cada item. Sem segredo e sem dado de pessoa: o repositório é público.

## Estado

| Ambiente | Commit no ar | Observação |
|---|---|---|
| Produção | `fbaa794` (`main`) | Publica a cada merge, em cerca de 1 min |
| Staging | `a3ab078` (`develop`) | Mesmo código. Banco próprio desde 28/12. Publica em 20 a 40 min; envio novo cancela o anterior |

Caso de referência, que não pode mudar sem decisão: VPL R$ 417.339,34, TIR 42,42%, financiamento
R$ 224.900,92. Issues abertas: 18. Fila e histórico: issue #176.

## Frente ativa: auditoria científica (pedido do Rafael, 28/12)

**Regra:** mesclar só o que não muda valor calculado, preço, especificação nem dado real, com CI verde no
commit exato e prova no staging e em produção. O que muda valor fica em rascunho, com antes e depois.

| PR | O que é | Situação | Próximo passo |
|---|---|---|---|
| #261 | Tela da equipe lê `18.000` como dezoito mil; antes lia 18, e `1,54` virava 154 em Chrome fora do português | CI verde (`ad03be7`) | Staging, merge, prova |
| #262 | Premissas do modelo e método à vista na API, no PDF e na planilha; tira afirmações sem base ("parecer favorável") | Em andamento | Terminar o teste do quadro de estresse e a suíte |

### Conferido e certo
VPL, TIR e Usos = Fontes refeitos por fora em 400 cenários. PDF, planilha (fórmulas recalculadas) e motor batem
em três casos, um deles com prejuízo. Projeto salvo: salvar, atualizar, restaurar, 13 rotas de documento, respostas
socioambientais e acesso de quem criou funcionam com operador comum; quem não tem vínculo recebe 404.

### Relatório do Gemini, conferido no código

| Item | Resultado | O que fazer |
|---|---|---|
| P0.1 Carta Consulta R$ 276.419,43 × total R$ 446.342,65 | **Não é erro de conta.** É a parte a realizar (R$ 220.909,36) mais projeto e giro financiado. O rótulo "valor total" engana | Trocar o rótulo em `banco.dart` e `static_index.html` e testar a soma |
| P0.2 Juros R$ 65.975,99 × R$ 56.176,42 | **Dois métodos**, anual e mensal; a nota do PDF fecha. O "bônus de 15%" é coincidência: está desligado no cálculo. A diferença de R$ 0,08 na amortização mensal é arredondamento real | Levar a nota à tela; última parcela absorve os centavos |
| P0.3 Troca de modelo | **Confirmado, com causa.** `aplicarModelo` (`insumos.dart`) aplica 15 campos e descarta 22 do modelo; itens e pessoal do projeto anterior ficam | Limpar o estado e mostrar as premissas (não muda conta). Usar o modelo completo **muda valor**: ver abaixo |
| P0.4 Regime e CSLL | Alíquotas confirmadas. **ICMS de 4,25% não entra na conta**: é texto da política regional; o cálculo usa 17% com crédito de entradas | Declarar o regime. Mudar o padrão é decisão do Rafael |
| P0.5 Veredito contraditório | **Confirmado.** Selo `PROJETO_ELEGIVEL` e planilha "favorável" convivem com "não avançar" | Situação pré-protocolo como cabeçalho único |
| P1 solar kWp × Wp | **Confirmado no rótulo.** Quantidade (800.000) e preço (R$ 3,80) estão em Wp | Corrigir o nome para Wp em `presets_to.py` |
| P1 FNO R$ 2,1 bi | A API já diz "Região Norte"; falta conferir o card | Conferir na tela |
| P1 `?ver=fontes`, exportação pública | Não conferidos | Conferir |
| P2 coluna Ano 6, somas visuais | Não conferidos | Conferir |

### Outros achados desta auditoria
- **Sem mudar conta:** no aplicativo, a prévia mostra "TIR 0,0%" quando é indefinida e "12% ao ano" com qualquer
  TMA; no fluxo de caixa, geração e recebimentos aparecem somando, embora uma esteja dentro da outra; o aviso de
  "1.540" repete o que foi digitado; valores herdados saem com nome de variável; a pergunta "quanto consegue
  vender" é tratada como capacidade, com 50% no 1º ano. Na equipe, falta reabrir projeto salvo no formulário.
- **Paridade Java × Python:** o último relatório completo é de 27/11/2026 (53,19% nos valores). Nova rodada em curso.

## Mudam valor: preparar, não mesclar

| Tema | Antes | Depois |
|---|---|---|
| Modelo de polpa de frutas completo | VPL R$ 1.754.334 | R$ 326.912 |
| Modelo de queijo coalho completo | R$ 1.859.894 | R$ 1.269.332 |
| Modelo solar completo | R$ 1.570.053 | R$ 428.832 |
| IRPJ do último ano pago dentro do prazo | R$ 417.339 | R$ 354.310 |
| Juros do 1º ano pela taxa digitada (5% ao ano) | R$ 13.220 de juros | R$ 8.377 |
| Imposto negativo em ano de prejuízo (preço R$ 1,80) | IRPJ de −R$ 24.380 no ano 1 | zero |

## Decisões do Rafael em aberto
Itens da tabela acima; regime tributário padrão e CSLL no caixa; contrato da Embrapa (R$ 250 por mês) para ligar
em produção; autoria e termos dos desenhos (`docs/PROCEDENCIA_DESENHOS.md`); datas e oferta comercial dos milestones.

## Como trabalhar aqui
- `main` publica produção: merge por squash, um de cada vez. Regra em `VERSIONING.md`; esteira em `docs/ENTREGA_CI_CD.md`.
- Para o staging: ramo novo a partir da `develop`, com merge do PR, e um só envio por lote.
- Teste de projeto salvo só no staging, com nome começando por `SINTETICO`.
- Banco: a migration entra primeiro no staging, com prova, e depois na produção.

## Próximo passo exato
1. Levar #261 ao staging, provar e mesclar.
2. Terminar o #262: `documents.py` ainda escreve "TIR -%" no quadro de estresse; usar `_tir_pct`.
3. P0.1 a P0.5 em ordem, um PR por item, atualizando este arquivo.
