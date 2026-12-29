# Changelog — Desenvolve TO

## Não lançado
- Etapa 1: folha, energia e ritmo de venda têm campo. Começam com os valores do modelo escolhido, ou os do exemplo; sem editar, o resultado é o mesmo de antes.
- FNO: quanto ele financia segue a regra oficial (Quadro 3 do Plano de 2026), por município e porte. Antes, 64 municípios de Média Renda e Palmas apareciam com 80%, sem fonte; o certo é 100% nos primeiros, e depende do porte em Palmas. No FCO, o giro é medido sobre o valor financiado, como na regra da Sudeco.
- TIR do projeto sem a dívida: agora desconta o imposto do regime em todos os anos. Também deixou de tirar os juros que diz não considerar e de contar duas vezes o giro do primeiro ano. O VPL e a TIR principal não mudaram.
- Giro associado: um limite só, o do Plano do FNO 2026, de 1/3 do financiamento total nas linhas empresariais, com a fonte. Antes, apareciam 25%, 35% e 50%, sem fonte. Quem passa do limite vê quanto passa e até quanto baixar o campo. Nenhum cálculo mudou.
- O imposto do último ano, que vence depois do prazo analisado, sai do VPL e da TIR. Antes, ele era só avisado. O valor aparece no "como foi calculado", no fluxo de caixa e na planilha. O índice de pagamento da dívida não mudou.
- Regime tributário: a pessoa escolhe antes de calcular, e nem o exemplo tem um padrão. Cada regime diz para quem costuma servir, sem recomendação. O resultado, o memorial e a Carta Consulta dizem qual foi escolhido. A frase de solvência olha o pior ano, e não só a média.
- Modelo de referência vai inteiro para o cálculo: folha, energia, prazos, imposto e juros do próprio modelo. Antes, valiam os do charque, e nove dos dez saíam de 1,5 a 5,4 vezes melhores do que são. Juros do 1º ano seguem a taxa do contrato, e ano de prejuízo não gera imposto a favor.
- Carta Consulta, investimento total e crédito pedido aparecem juntos, com o nome de cada um. A tabela da dívida explica por que os juros por ano e mês a mês somam valores diferentes. A prévia mostra a TMA usada e "indefinida" quando não há TIR. O campo com "1.540" diz que leu 1540 e como escrever o decimal. Nenhum cálculo mudou.
- Memorial com hash: o cabeçalho mostra o desenho da cadeia do projeto, com o produto e o VPL. O texto do memorial e o hash não mudaram.
- Número com ponto de milhar e sem centavos (18.000) é lido como dezoito mil. Antes, virava 18. Quando o número tem ponto e não tem vírgula, o campo mostra como ele foi lido ("Lido como 18.000.").
- Trocar o modelo de referência limpa o que era do projeto anterior: documento, garantias, ajustes, orçamento e equipe. O resultado mostra as premissas que não foram informadas, com o valor usado e onde se muda, e como a conta foi feita.
- Lucro Presumido em serviço usa a base de 32% da receita, como na lei. Antes, usava a de comércio e indústria, e o imposto saía menor.
- Memorial: botão que baixa a memória de cálculo em CSV, sem login. Traz só a simulação da tela, com a marca de pré-protocolo, o regime escolhido, resultado, dados, premissas, método e as séries ano a ano.
- Os passos (Dados, Análises, Memorial) ficam no topo da tela ao rolar, e o destaque acompanha a seção que está sendo lida.
- Abertura: aviso de carregamento no lugar da tela em branco, e o motor gráfico (2 MB) não é baixado de novo a cada publicação.
- Demonstrativos: em tela de 1280 px, a coluna do Ano 6 aparece inteira. Na ficha, os valores das emendas têm duas casas e somam o total; no contrato mês a mês, a sobra de centavos da amortização é explicada. O formulário e o resultado dizem quais números ainda são do exemplo, e a pergunta da quantidade avisa que a conta começa com 50% dela.
- Planilha Excel: com a opção "CSLL no caixa", o fluxo de caixa mostra a CSLL provisionada, e as linhas somam até o total.
- Radar e PDF não esperam mais a coleta diária das oportunidades: a lista anterior aparece na hora, e a nova entra quando fica pronta. Antes, a primeira visita depois do vencimento esperava mais de um minuto.
- PDF do Projeto Definitivo: nota explicando por que os juros do cronograma anual e do demonstrativo mensal somam valores diferentes. O cálculo não mudou.
- A situação pré-protocolo ("Não avançar ainda") aparece no alto do Resultado e do memorial, com o que impede. Antes, só na aba de leitura, e o resultado podia parecer aprovado.
- PDF do Projeto Definitivo: todos os totais em negrito, e o cabeçalho se repete quando a tabela continua na página seguinte.
- Tela inicial centralizada em telas largas. Antes, acima de 1200 px, a página ficava encostada à esquerda.
- PDF do Projeto Definitivo: dívida, solvência e TIR por horizonte em tabelas com cabeçalho. Antes, o "R$" ficava numa linha e o valor na de baixo.
- PDF do Projeto Definitivo: o fluxo de caixa mostra todas as linhas, e o imposto pago aparece antes do total. Antes, vinha depois e parecia descontado duas vezes. Na versão em tela, os anos vão de 1 a 6, como no resto do documento.
- PDF do Projeto Definitivo: a tabela de capital de giro mostra os anos e todas as parcelas, que agora somam até o total.
- Planilha Excel: as colunas têm a largura dos números. Antes, valores como a receita bruta da DRE apareciam como `###`.
- Tela da equipe: "Versões anteriores do projeto", no atendimento, mostra o VPL de cada versão, quem trocou, quando e o que mudou. O botão "Restaurar" volta aos números guardados e guarda antes os que estavam valendo.
- Tela da equipe: botão "Atualizar este projeto", que troca os números de um projeto salvo e guarda a versão anterior.
- Tela da equipe: calcular não salva mais. O botão "Salvar projeto", junto do resultado, guarda os números quando a pessoa decide; antes, cada cálculo criava um projeto novo.
- Documentos, validades e prazos usam a data de Brasília. Antes, o que era gerado depois das 21h saía com a data do dia seguinte.
- PDF da Carta Consulta e do Projeto Definitivo: números no padrão brasileiro (2.227.000,00) e textos com acento. Nenhum valor mudou.
- DRE da tela, da tela da equipe e dos documentos: as linhas agora somam até o lucro líquido. Depreciação e juros, que já estavam no custo e nas despesas, saíram da conta e foram para um quadro de conferência. O que era chamado de EBITDA era EBIT e passou a ter o nome certo; o EBITDA aparece à parte. Nenhum valor nem o ICSD mudou.
- Preços da CONAB: quando a busca falha, o sistema tenta de novo em 1, 5, 15 e 30 minutos. Antes, uma falha logo depois de uma publicação deixava a tela sem os preços por 6 horas.
- Ficha do município e preços da CONAB: desenho da cadeia ao lado do nome. O crédito rural mostra quanto cada cadeia da vocação representa do total; bovinos aparecem em uma linha só, porque o Banco Central não separa corte e leite. No simulador, a CONAB mostra insumo e produto lado a lado quando os dois são da mesma cadeia.
- Tela da equipe: a busca das compras do PNCP insiste quando uma página falha e, se desistir, tenta de novo em 10 minutos. Antes, uma página com erro deixava a lista vazia por uma hora.
- Tela da equipe: calcular continua aberto, mas só salva o projeto com o login da equipe. Sem login ou com a sessão vencida, o resultado aparece e um aviso diz que não foi salvo. Quem salva passa a ter acesso ao projeto.
- "Seu projeto fica de pé?": os três passos do alto viraram botões e levam à parte certa da tela. Depois de calcular, o passo atual é "Análises"; antes pulava direto para o memorial.
- Mapa: escolher "Valor" ou "Quantidade" em Procurar ou Diário pinta com todas as emendas da base, e a legenda diz isso. Antes o mapa ficava todo cinza.
- "De onde vêm os dados" agora agrupa as fontes pela pergunta que ajudam a responder e mostra também as que estão prontas e desligadas. Buscar o nome de uma fonte explica por que a lista está vazia.
- Ficha do município: abre com três respostas. A prefeitura pode tomar crédito com garantia da União, tem trava agora e o que está aberto. Fonte desligada é dita como tal e nunca vira sim, não ou zero.
- Linhas do FNO e do Plano Safra dizem de onde é o valor: Região Norte ou Brasil, sem parte do Tocantins publicada. Valor sem fonte que confirme aparece como "a confirmar" e sai da soma.
- Celular: a ficha do município e a da oportunidade abrem com a folha no alto, e a resposta aparece sem rolar. O mapa continua embaixo, ao baixar a folha.
- Mapa: os rostos e as iniciais dos autores saíram do território. O marcador agora é o número de emendas do município; quem indicou continua na lista e na ficha.
- Emenda impedida: o aviso, com motivo e próxima ação, vem antes de tudo na folha da emenda e na ficha do município, e a linha traz "Impedida" escrito.
- Ficha do município: a lista de emendas mostra a fonte e a data da leitura.
- Mapa: uma fonte oficial ligada pode ser a cor dos municípios, com faixas em número, total, origem e a mesma informação em lista. O link guarda a escolha. Sem fonte ligada, nada muda.
- Ficha do município: as fontes oficiais ligadas aparecem uma por linha, agrupadas por assunto, com número, origem e data. O detalhe abre ao toque e diz o que o dado não prova. Desligadas, nada muda.
- Radar, uso diário: título escrito pelo filtro, com parte da base e hora da leitura; filtros de quem, prazo, valor e situação sempre à vista; mapa que responde à pergunta, com rosto só de autor de emenda da lista; resumo do recorte em uma folha; emenda impedida com próxima ação, responsável e prazo; títulos salvos. Responsável, prazo e títulos ficam só no aparelho.
- Radar: a hora de leitura de cada fonte agora é a de Brasília, como no topo da tela. Antes saía três horas adiantada.
- Radar: programa vencido sai da lista na virada do dia; fonte que falha é relida em 30 minutos, sem esperar a leitura diária.
- Radar: Portal da Transparência fora do ar aparece como falha, não mais como "0 itens"; visitas ao mesmo tempo não disparam mais várias leituras das fontes.
- Ficha do município: saem os preços fixos antigos com o nome da CONAB. O que é da CONAB vem só do arquivo oficial, na seção dela.
- Preço pago ao produtor, custo de produção e safra da CONAB na ficha do município e, no simulador, como referência opcional: mostra praça, mês e unidade, só entra no campo quando a pessoa aceita e pode ser desfeito. A tela avisa que é uso interno e que falta a resposta da CONAB sobre a licença. Ligado em produção em 27/12/2026, por decisão do Rafael.
- Preço pago ao produtor, custo de produção e safra da CONAB na ficha do município e, no simulador, como referência opcional: mostra praça, mês e unidade, só entra no campo quando a pessoa aceita e pode ser desfeito. A tela avisa que é uso interno e que falta a resposta da CONAB sobre a licença. Desligado até decisão.
- Tela da equipe: ao abrir uma compra pública, aparecem os itens, os arquivos do edital e, se houver, resultados, contratos e termos. Nome de pessoa física não é mostrado. Desligado por padrão, junto com as compras.
- Tela da equipe: compras públicas do Tocantins que ainda recebem proposta, lidas do PNCP, no Radar e na ficha do município. Desligada por padrão.
- Tela da equipe: camada de obras ligadas à CODEVASF, lidas do Obrasgov.br, com lista e ficha. Desligada por padrão.
- Porto Nacional: código IBGE corrigido (1718204). As referências do PNCP passam a aparecer na ficha do município.
- Telas recriadas com a identidade TrioVia: fundo claro, painel branco plano, mapa em um só tom, Space Grotesk nos títulos. O Radar ganhou tela própria com o mapa à vista, e o projeto fica em "Seu projeto fica de pé?".
- Radar: camadas do mapa em um painel (cor, força da cor, autores ligados ou não) e tabela ordenável em telas largas.
- Radar: fonte, data de referência e data de leitura em cada seção; página "De onde vêm os dados" com o estado de cada fonte, inclusive as que ainda não existem no app.
- Ficha do município: crédito rural com ano, área, produtos e hora da leitura; preços do PNCP marcados como valor gravado. Uma fonte fora não derruba a ficha.
- Ficha e tabela de municípios: nota CAPAG do Tesouro para as contas da prefeitura, com data-base, definição e limite. Desligada por padrão.
- Ficha do município: crédito rural com ano, área, produtos e hora da leitura; preços da CONAB e do PNCP marcados como valor gravado. Uma fonte fora não derruba a ficha.
- "E se…?" mostra controles e resultado lado a lado em telas largas.
- Radar: programas do Transferegov que recebem propostas do Tocantins, com o dia final oficial; os prazos mais próximos aparecem primeiro.
- Ficha do município: convênios e contratos de repasse da prefeitura no Transferegov, com situação, valor e pagamento. Desligado por padrão.
- Radar: o endereço guarda a tela e pode ser compartilhado; busca única por município, programa, órgão e autor; ficha do município com trilha; prazos em 7, 30 e 60 dias; salvos só no aparelho; metodologia e limites.
- Radar: mapa de investimento por município (valor ou quantidade de emendas) com lista ordenável, e autoria da emenda com foto oficial da Câmara ou iniciais.
- Radar de Oportunidades começa pela conclusão: três números com definição e data-base, três passos, cartões com quem pode, valor, prazo e fonte, siglas traduzidas e lista de municípios com a mesma informação do mapa. O filtro de região passa a valer também para as oportunidades.
- Radar de oportunidades mais claro: situação, valor, prazo e lugar vêm antes do texto; programas, emendas e Diário Oficial ficam em grupos separados.
- Todas as análises da interface anterior (resultado, demonstrativos, sensibilidade, risco, "E se…?", avaliação do banco, dependências, planilha, e-FNO, documentos e municípios) agora calculam no motor do servidor, com os mesmos números do `/legado`; antes a tela usava uma conta local simplificada.
- Sensibilidade e Monte Carlo respondem em segundos: a busca das raízes da TIR foi vetorizada, sem mudar resultado.
- Tela inicial com a identidade da interface anterior (Capim Dourado /
  Jalapão): barra do governo, trançado, tipografia, passos e cartões.
- "Acesso da equipe" abre direto no login.
- Teste de paridade antigo × Flutter do mapa de dependências: blocos,
  tipos e linhagem ("Explique este número") de cada KPI terminal batem com
  o `upstream_subgraph` do motor antigo (`test/grafo_paridade_test.dart`,
  `tests/test_flutter_grafo_paridade.py`).
- Exportação do memorial de viabilidade em JSON estruturado e CSV
  ano a ano, determinística e testada, com o mesmo SHA-256 do memorial.
- Estado/retomada atualizado: PR #131 mesclado, release v0.1.0, repo
  errado arquivado e alerta de autodeploy da main.

## 0.1.0+1 — 2026-12-25
- Scaffold Flutter (web + Android `org.triovia.desenvolveto`) da migração.
- Motor FNO puro e testado: parcela Price com carência, ICSD, VPL, TIR,
  Monte Carlo determinístico 300 sims, memorial canônico + SHA-256.
- Trilha guiada mínima: premissas → indicadores → memorial com hash,
  exemplo sintético rotulado.
- CI GitLab tailnet: verify, build-web, build-aab-debug (Flutter 3.50.4).
- Docs de estado/retomada e pacote preparatório de registro UFT/INPI.
