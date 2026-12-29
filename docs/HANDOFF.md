# Handoff: onde o trabalho está

Atualizado em 29/12/2026, 10:00 de Brasília. Quem continuar começa por aqui e atualiza este arquivo ao
fim de cada item. Sem segredo e sem dado de pessoa: o repositório é público.

## Estado

| Ambiente | Commit | Observação |
|---|---|---|
| Produção | `0bdb9fd` ou mais novo (`main`) | Publica a cada merge, em cerca de 1 min |
| Staging | `dbe5d89` ou mais novo (`develop`) | Mesmo código. Banco próprio desde 28/12. Publica em 25 a 40 min; envio novo cancela o anterior |

Caso de referência, que não pode mudar sem decisão: VPL R$ 354.310,08, TIR 40,25%, financiamento
R$ 224.900,92. Issues abertas: 18. Fila e histórico: issue #176.

**Esteira do staging:** um executor só. Cada envio, em qualquer ramo, cria uma sincronização que disputa com ele.
Junte tudo numa ida e não envie mais nada até publicar.

## Frente ativa: auditoria científica (pedido do Rafael, 28/12)

**Regra:** mesclar só o que não muda valor calculado, preço, especificação nem dado real, com CI verde no
commit exato e prova no staging e em produção. O que muda valor fica em rascunho, com antes e depois.

### No ar, provado no staging e em produção
Estes não mudaram nenhum valor, conferido em seis cenários.

| PR | O que resolve |
|---|---|
| #261 | Equipe lê `18.000` como dezoito mil |
| #262 | Premissas e método na API, no PDF e na planilha; sai "parecer favorável" sem base; "não há" e "indefinida" no lugar de número sem sentido; local do documento pelo município; Wp no modelo solar |
| #264 | Carta, investimento e crédito com nome próprio; dois totais de juros explicados; prévia com a TMA usada |
| #265 | Trocar o modelo limpa o projeto anterior; premissas no Resultado |
| #266 | Situação pré-protocolo no alto do Resultado e do memorial |
| #271 | Ano 6 inteiro; números que ainda são do exemplo; somas das emendas; centavos; giro acima do teto |

### Mudam valor: aprovados em 28/12, às 16:56 de Brasília, e no ar
Prova no staging e em produção: 15 cálculos pela API, os dez modelos na tela da equipe e o de capim-dourado no
aplicativo, todos com o número esperado. Os 628 projetos salvos não foram tocados.

**Fundamento da decisão:** são correções de erro, não mudança de especificação. Manter número inflado depois de auditado
seria a maquiagem que a auditoria mandou corrigir.

| PR | O que muda | Antes | Depois |
|---|---|---|---|
| #268 | Prejuízo não gera imposto a favor (preço R$ 1,80) | −R$ 839.932 | −R$ 953.274 |
| #269 | Juros do 1º ano pela taxa do contrato (15% ao ano) | R$ 395.663 | R$ 388.818 |
| #270 | Modelo inteiro na conta, no aplicativo e na equipe (capim-dourado) | R$ 1.039.089 | R$ 304.155 |

A referência não mudou nesses três. Tabela completa em `docs/audit/2026-12-28-auditoria-cientifica.md`. As gravações
de paridade foram refeitas com as mesmas entradas, e cada PR diz quantas mudaram. Projeto já salvo guarda o resultado da
época até alguém recalcular.

Junto, o #274: na equipe, resposta atrasada não cobre o cálculo mais novo, e abrir a página não troca o percentual
já digitado.

### Regime tributário escolhido pela pessoa: decidido em 28/12, às 19:32 de Brasília, e no ar (#280)
- Nada vem marcado, nem no exemplo nem ao escolher um modelo. Sem a escolha, as telas não calculam.
- Cada opção diz para quem costuma servir, sem recomendar. A convenção da planilha antiga continua, com o aviso de que
  não é regime da lei.
- Resultado, memoriais, Carta Consulta, Projeto Definitivo, planilha e apresentação dizem o regime. Fonte: `src/regimes.py`.
- Salvar e atualizar exigem o regime, também pela API. Projeto antigo mantém o resultado guardado, e o documento diz que
  o regime não foi escolhido.
- Nenhuma conta mudou. Só a frase de solvência, que olhava a média e agora olha o pior ano.

**O motor não tem, e a tela avisa:** ISS; Anexos I, III, IV e V do Simples; base menor de alguns serviços no Presumido; e
o aumento de 10% na base do Presumido acima de R$ 5 milhões por ano, que vale desde 2026. Incluir muda valor e depende
de decisão.

### Decisões de 28/12, às 20:49 de Brasília
**Fundamento:** corrigir erro e aplicar regra oficial, sem maquiagem e sem esconder imposto. Especificação comercial para
e volta para decisão.

| PR | O que muda | Antes | Depois |
|---|---|---|---|
| #279 | Memória de cálculo em CSV, sem login | não existia | só o cálculo da tela, com marca de pré-protocolo e regime |
| #283 | Presumido em serviço: 32% da receita (Lei nº 9.249/1995, arts. 15 e 20), modelo solar | R$ 628.446 | R$ 134.061 |
| #284 | Imposto do último ano, que vence depois do prazo, sai do VPL (referência) | R$ 417.339 | R$ 354.310 |

Prova no staging e em produção: 26 cálculos pela API (os dez modelos, quatro regimes, Serviços, prejuízo, juros e CSLL
adiada) e o CSV baixado em três regimes. Os 628 projetos salvos não foram tocados.

- **CSV:** não lê projeto salvo, não chama rota com login e não leva CPF nem CNPJ. Os números foram comparados com a tela.
- **Presumido:** só muda o setor Serviços. Com o #284 por cima, o modelo solar fica em R$ 35.329. Confirmar com o
  contador: base menor de alguns serviços, limites de receita e o aumento de 10%.
- **Imposto do último ano:** sai no fechamento, no valor cheio, também quando a CSLL é adiada. Não entra no índice de
  pagamento da dívida. No Lucro Real, o modelo de cerâmica passa de R$ 62.916 para −R$ 9.035. O modo que reproduz a
  planilha original não mudou.

### Teto do giro associado: decidido em 28/12, às 22:16 de Brasília
**Decisão do Rafael:** trocar os tetos sem fonte (25%, 35% e 50%) pela regra oficial, com a fonte citada.

- **Regra:** giro de até **1/3 do financiamento total** nas linhas empresariais, igual em todo município. Fonte: Plano de
  Aplicação do FNO 2026, Banco da Amazônia, janeiro de 2026, páginas 79, 83 e 87. Fica em `rules/fno/`, com o PDF
  oficial guardado; a leitura e a frase da tela estão em `src/fno2026.py`.
- **Onde aparece:** resultado, memorial, CSV, Carta Consulta, Projeto Definitivo, planilha, check-up, revisão de crédito e
  política regional. O campo do giro explica o limite.
- **Acima do limite:** diz quanto passa e até quanto baixar o campo (cerca de 51%). O cálculo não corta o giro.
- **Nenhum valor mudou:** os 5.150 casos gravados deram o mesmo resultado. A referência usa 22,7% e segue em R$ 354.310,08.
- **Linha rural:** o plano tem outra regra, de custeio (30% ou 40%, conforme a linha). A tela avisa e manda confirmar.
- **Vence em 01/01/2027:** o plano é anual. Conferir o de 2027 e atualizar o cadastro; até lá vale o mesmo 1/3.

### Lote de 28/12, 23:11 de Brasília: "caminho natural", só o que não exige pessoa
**TIR do projeto sem a dívida.** Correção de erro, não de especificação. A conta ignorava o IRPJ, tirava os juros que dizia
não considerar e contava duas vezes o giro do 1º ano. Agora o imposto é o do regime, sobre o lucro sem juros, no mesmo
calendário do fluxo do projeto. VPL, TIR principal e índice da dívida não mudaram.

| Referência | Antes | Só com o IRPJ | E sem repetir o giro | Final, sem os juros |
|---|---|---|---|---|
| Convenção da planilha | 53,98% | 41,15% | 49,08% | **51,19%** |
| Lucro Real | 54,04% | 47,02% | 54,87% | **57,71%** |
| Presumido | 52,81% | 47,01% | 54,67% | **58,14%** |
| Simples (imposto já no DAS) | 38,64% | 38,64% | 45,74% | **49,38%** |

**Percentuais sem fonte: os dois têm regra oficial, e as telas estavam erradas.**
- **FNO, participação:** Quadro 3 do Plano de 2026, página 21. Baixa e Média Renda: 100% dos itens, 95% para grande empresa.
  Alta Renda (só Palmas): 100% para micro e pequena; nas maiores, 80%, 75% e 60%, ou de 100% a 70% em linha verde. Antes,
  64 municípios de Média Renda e Palmas apareciam com 80%. O erro era usar "prioritário", que muda os juros, como limite.
- **Nenhum valor mudou.** Ao escolher o município, a equipe continua vendo 100% nos prioritários e 80% nos outros, como
  ponto de partida editável. Preencher 100% nos 64 levaria a referência de R$ 354.310 para R$ 307.701: é escolha
  comercial, fica para decisão. O aplicativo não preenche por município.
- **FCO, giro:** Programação do FCO 2026, Sudeco, 14ª edição, de 23/11/2026, página 52, Tabela 26: 30% do **valor
  financiado**, 33% para MEI. O código media 30% dos itens fixos. Projeto fora do Tocantins deixou de citar regra do FNO.
- **Confirmar com o banco:** o plano não cita micro e pequena na ressalva das linhas que não são verdes em Alta Renda.

**Folha, energia e ritmo de venda na Etapa 1.** Campos em "Custos do ano e ritmo de venda", no aplicativo e no formulário
técnico da equipe. Começam com os valores do modelo, ou os do exemplo. Só vai no pedido o que a pessoa muda: sem editar, o
pedido e o resultado são os de antes. A lista de pessoal, se preenchida, vale no lugar da folha.

**Reabrir projeto salvo no formulário (equipe).** Em Gestão de Atendimento, "Projetos salvos" lista os que a pessoa pode ver
(quem decide é a policy do banco, com a sessão dela), e o processo tem o mesmo botão. O formulário abre com regime e
premissas guardados, e o resultado é o guardado: nada recalcula nem grava. O pedido sai do que foi salvo, até o que não tem
campo; só muda o que a pessoa mexer. Atualizar continua perguntando antes e guardando a versão anterior. Projeto sem regime
escolhido pede a escolha antes de recalcular. Rotas: `GET /projects` e `GET /projects/{id}/formulario`.

Também em aberto: contrato da Embrapa (R$ 250 por mês) para ligar em produção; autoria e termos dos desenhos
(`docs/PROCEDENCIA_DESENHOS.md`); datas e oferta comercial dos milestones.

## Relatório do Gemini, conferido no código

| Item | Resultado |
|---|---|
| P0.1 Carta × total | Não era erro de conta; o rótulo enganava. Corrigido (#264) |
| P0.2 Juros | Dois métodos; a nota fecha a diferença. O bônus de 15% está desligado: era coincidência. Os R$ 0,08 são arredondamento |
| P0.3 Troca de modelo | Confirmado e corrigido (#265, #270) |
| P0.4 CSLL fora do caixa | **Refutado.** A CSLL sai do caixa no próprio ano. Ligar "CSLL no caixa" só adia o pagamento e **sobe** o VPL (hoje, de R$ 354.310 para R$ 365.093) |
| P0.4 ICMS reduzido a 4,25% | **Refutado.** É texto da política regional; o cálculo usa 17% |
| P0.4 regime da planilha | Confirmado: não é regime da lei e cobra 30% sobre todo o lucro acima de R$ 180 mil, em degrau. Deixou de ser padrão (#280) |
| P0.4 serviço com ICMS e sem ISS | Confirmado e declarado na tela; calcular ISS é especificação nova |
| P0.5 veredito contraditório | Confirmado e corrigido (#266) |
| P1 solar | Rótulo corrigido para Wp (#262) |
| P1 `?ver=fontes` negado | **Não reproduz**: `?aba=municipios&ver=fontes` abre sem login |
| P1 FNO R$ 2,1 bi | Já saía como "Região Norte", com aviso de que a parte do Tocantins não foi publicada |
| P1 exportação pública | A memória de cálculo sai em CSV sem login (#279). PDF e planilha continuam com login da equipe |
| P2 Ano 6 cortado, emendas de Palmas | Confirmados; #271 |

## Conferido e certo
- VPL, TIR e Usos = Fontes refeitos por fora em 400 cenários. Tela, PDF, página e planilha batem em quatro casos.
- Projeto salvo: salvar, atualizar, restaurar, documentos e acesso de quem criou, com operador comum.
- Fontes da ficha: todo número traz órgão, data e unidade; ANA 2021 e INCRA 2013 saem como "base antiga"; a FUNAI vem da planilha dela.
- Paridade Java × Python em 5.150 casos: modelos (10 de 10) e bordas (25 de 25) idênticos; sorteados, 72,7% nos
  valores (eram 53,2% em 27/11) e nenhum erro do Java. O Java não responde a ninguém: roda só em comparação.

## Arquivos gerados: bucket privado com par legível por IA
Decisão do Rafael em 29/12/2026, 07:55 de Brasília. Bucket R2 privado `desenvolveto-arquivos`, sem domínio público.

- **O que grava:** PDF e página da Carta Consulta e do Projeto Definitivo, apresentação, planilha, pacote e Google Doc. Cada um vai
  com `resultado.json`, `premissas.json`, `fontes.json`, `memoria-calculo.csv` e `metadados.json`, ligados pelo `run_id`, em
  `projetos/<project_id>/<run_id>/` ou `documentos/<tipo>/<run_id>/`. Tudo entra em `index/manifest.json`.
- **Quem gera não espera:** o envio roda depois da resposta. Falha vira registro `parcial`; com o bucket fora do ar, o registro
  espera no volume de estado e segue na próxima geração. O `run_id` volta no cabeçalho `X-Arquivo-Run-Id`.
- **Identidade:** os arquivos para IA não levam nome, CNPJ/CPF, telefone nem sócios. Planilha ou documento gerado **sem login** é
  refeito sem identidade antes de ser guardado. Os anexos do proponente no dossiê não vão para o bucket.
- **Qualidade:** `completo`, `parcial` (falta dado, valor herdado do projeto de exemplo, regime não escolhido ou falha de envio) ou
  `sem-fonte`. Limite: projeto salvo de charque com os valores do exemplo não é acusado, porque lá eles podem ser verdadeiros. A equipe vê só
  contagens em Gestão de Atendimento, "Qualidade dos arquivos gerados" (`GET /arquivos/qualidade`, operador ou acima).
- **Código:** `src/arquivos.py` e `src/r2.py`. Variáveis `ARQUIVOS_R2_*`, `ARQUIVOS_AMBIENTE` e `ARQUIVOS_PENDENTES_PATH`, só no
  Dokploy. Sem elas, nada é gravado e nada muda. Staging e produção usam o mesmo bucket e se separam pelo campo `ambiente`.
- **Provado em 29/12 (#292):** seis formatos de projeto salvo no staging e a planilha sem login no staging e em produção. Hash igual no
  arquivo, no par e no manifesto; números do `resultado.json` iguais aos da tela. A página HTML baixada difere da guardada porque a
  Cloudflare insere o script de estatística dela no caminho. Os primeiros sete registros `completo` do staging são de antes da regra
  do valor de exemplo (commit `f2a4438`): não usar.
- **Fora, por enquanto:** `radar/` está vazio, porque a plataforma ainda não gera ficha em PDF; o CSV do aplicativo é feito no
  navegador e não passa pelo servidor.

## Cópia de segurança da produção
Tirada em 28/12/2026, às 08:27 de Brasília, só com leitura, e cifrada com `age`. Guardada fora da sessão em 29/12.

| O quê | Onde | Tamanho |
|---|---|---|
| Cópia cifrada, `desenvolveto-producao-2026-12-28.tar` | Computador do Rafael, área de agentes, pasta `copias-desenvolveto` | 23.818.240 bytes |
| A mesma cópia, desde 29/12 | Bucket privado, `copias/2026-12-28/`, com `manifesto.json` legível | 23.818.240 bytes |
| Chave, separada da cópia | Cofre do Google (Secret Manager) do Rafael, segredo `desenvolveto-copia-producao-2026-12-28-chave`, versão 1 | 183 bytes |

- **SHA-256 da cópia:** `17cc0a5a3cc751ec8427d20b9da09d780f851778598a7662ddaecae674f46c91`, igual na origem, no computador e relida do bucket.
- **Prova:** a chave relida do cofre abriu a cópia relida do computador. Os 21 arquivos conferem por hash; as 18 tabelas também
  batem em número de linhas com o manifesto da coleta (628 projetos). O texto claro só passou pela memória.
- **Para restaurar:** ler o segredo no cofre, abrir cada `.age` com `age -d` e carregar as tabelas a partir dos `.jsonl.gz`.
- **Limites:** é uma foto de 28/12, em dois lugares, e não há rotina que a repita. As senhas das contas não entram nela.

## Lacunas conhecidas, sem PR
1. Premissas ainda sem campo na tela: encargos, retirada dos sócios, insumo secundário, vendas a prazo e prazos do giro.
2. O aviso "valores do modelo Charque" mostra nome de variável e acusa a folha como não informada quando há quadro de
   pessoal.
3. Zero digitado vira o padrão em seis campos. O aplicativo avisa; a equipe, não.
4. Diferença Java × Python nos casos sorteados: causa não isolada.

## Como trabalhar aqui
- `main` publica produção: merge por squash, um de cada vez. Regra em `VERSIONING.md`; esteira em `docs/ENTREGA_CI_CD.md`.
- Para o staging: ramo novo a partir da `develop`, com merge do PR, e um só envio por lote.
- Teste de projeto salvo só no staging, com nome começando por `SINTETICO`.
- Banco: a migration entra primeiro no staging, com prova, e depois na produção.

## Próximo passo exato
1. Conferir o Plano do FNO 2027 quando sair e atualizar `rules/fno/`.
2. Lacunas acima, na ordem.
3. Rodar `scripts/run_strangler_harness.py` inteiro (cerca de 20 min) para renovar o relatório do Java com os valores
   novos; hoje o manifesto foi atualizado só nos casos da amostra do CI.
