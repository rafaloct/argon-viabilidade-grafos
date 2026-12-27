::: {custom-style="Title"}
Dados abertos para achar recursos públicos: o Radar de Oportunidades do Desenvolve TO nos 139 municípios do Tocantins
:::

::: {custom-style="Author"}
[confirmar autoria e ordem]

[confirmar afiliação institucional]

Rascunho de trabalho, 26 de dezembro de 2026. Não submetido.
:::

::: {custom-style="Author"}
**Nota do autor**

[confirmar vínculo com CVT e o significado da sigla neste projeto, por exemplo, Centro Vocacional Tecnológico]. [confirmar financiamento]. [confirmar conflito de interesses: o sistema descrito é mantido pela equipe que escreve]. [confirmar ORCID e correspondência].
:::

# Resumo

Informações sobre recursos públicos para municípios são abertas, mas estão espalhadas em sistemas diferentes, com termos técnicos e prazos difíceis de achar. Este artigo descreve o Radar de Oportunidades, módulo do sistema Desenvolve TO, que reúne fontes oficiais sobre os 139 municípios do Tocantins e separa o que ainda pode ser pedido do que já tem destino. O trabalho segue a pesquisa em ciência do design: identifica o problema, constrói um artefato e o verifica. Usamos a base publicada em 26 de dezembro de 2026, com 179 registros. Desses, 24 podiam ser procurados, e nenhum informava o dia final do prazo. As 112 emendas com um único município de destino somavam R$ 195,5 milhões e alcançavam 69 municípios; dez deles concentravam 64,6% do valor. Um protótipo ligado à interface pública do Transferegov acrescentou 17 programas com dia final. Também mostramos que o zoneamento agrícola aberto do Ministério da Agricultura cobre os 139 municípios para 12 culturas escolhidas. A verificação foi técnica; não houve teste com usuários, e os resultados não medem efeito sobre a captação de recursos. A principal contribuição é um conjunto de regras simples para não transformar ausência de dado em afirmação.

*Palavras-chave:* dados abertos, desenvolvimento regional, emendas parlamentares, Tocantins, apoio à decisão

# Abstract

Information on public funding for municipalities is open, but it is scattered across systems, written in technical terms, and often lacks clear deadlines. This article describes the Opportunities Radar, a module of the Desenvolve TO system that gathers official sources on the 139 municipalities of Tocantins, Brazil, and separates what can still be requested from what has already been allocated. The study follows design science research: it identifies a problem, builds an artifact, and verifies it. We used the database published on December 26, 2026, with 179 records. Of these, 24 could be pursued, and none stated a closing date. The 112 parliamentary amendments with a single recipient municipality totaled R$ 195.5 million and reached 69 municipalities; ten of them held 64.6% of the amount. A prototype connected to the public Transferegov interface added 17 programs with closing dates. We also show that the open agricultural zoning data of the Ministry of Agriculture cover all 139 municipalities for 12 selected crops. Verification was technical; there was no user testing, and the results do not measure effects on fundraising. The main contribution is a set of simple rules that keep missing data from becoming a claim.

*Keywords:* open data, regional development, parliamentary amendments, Tocantins, decision support

# Dados abertos para achar recursos públicos: o Radar de Oportunidades do Desenvolve TO nos 139 municípios do Tocantins

Uma prefeitura pequena que procura recurso para uma estrada rural precisa responder a quatro perguntas: existe um programa aberto, quem pode pedir, até quando e onde se pede. As respostas são públicas. Elas estão, porém, em sistemas distintos, cada um com seu vocabulário e seu ritmo de atualização.

No Brasil, a Lei de Acesso à Informação manda divulgar informações de interesse coletivo e prevê o acesso automatizado por sistemas externos, em formatos abertos e legíveis por máquina (Brasil, 2011). A Política de Dados Abertos do Poder Executivo federal define dados abertos e estabelece que os dados disponibilizados são de livre utilização (Brasil, 2016). A base legal para reunir essas informações, portanto, existe.

Publicar, no entanto, não basta. Janssen et al. (2012) discutem barreiras de adoção e mitos dos dados abertos, entre eles a ideia de que a simples publicação já produz benefícios. Attard et al. (2015) revisam iniciativas de dados abertos governamentais e os desafios de sua publicação e de seu uso. Na relação entre cidadão e Estado, Moynihan et al. (2015) chamam de carga administrativa os custos de aprender, de cumprir exigências e de lidar com o desgaste do processo. Procurar um programa, entender se a prefeitura se enquadra e descobrir o prazo são exemplos de custo de aprendizado.

O Tocantins é um caso útil para observar o problema. O estado tem 139 municípios e população estimada de 1.595.994 pessoas em 2026 (Instituto Brasileiro de Geografia e Estatística [IBGE], 2026a). A Política Nacional de Desenvolvimento Regional tem como finalidade reduzir desigualdades econômicas e sociais, dentro das regiões e entre elas (Brasil, 2024). Para que um instrumento chegue a quem precisa, é preciso que o município saiba que ele existe.

Este artigo apresenta o Radar de Oportunidades, módulo do Desenvolve TO, e responde a três perguntas:

1. Que parte do que as fontes oficiais listam para o Tocantins ainda pode ser pedida, e com que prazo?
2. Como se distribuem entre os municípios as emendas que já têm destino?
3. Que regras de projeto evitam que lacunas dos dados sejam lidas como fatos?

O objetivo não é avaliar a política de emendas nem o desempenho de prefeituras. É descrever um artefato, os números que ele permite calcular e os limites desses números.

# Referencial

## Dados abertos e qualidade para quem usa

Wang e Strong (1996) tratam a qualidade de dados do ponto de vista de quem os consome. Para esses autores, qualidade vai além de exatidão: inclui se o dado é relevante para a tarefa, se está representado de forma compreensível e se é acessível. Essa visão orienta uma distinção importante aqui. Um registro pode estar correto na origem e ainda assim ser ruim para a decisão, por exemplo, quando informa o ano do orçamento, mas não o dia em que o recebimento de propostas termina.

Wilkinson et al. (2016) propõem que dados sejam localizáveis, acessíveis, interoperáveis e reutilizáveis. Os princípios foram formulados para dados científicos. Eles ajudam, por analogia, a descrever o que falta em bases administrativas: identificador estável, licença explícita e proveniência.

## Instrumentos de transferência e de crédito

Três grupos de instrumentos aparecem no Radar.

O primeiro reúne emendas individuais. A Emenda Constitucional nº 105 autorizou que elas destinem recursos a estados, Distrito Federal e municípios por transferência especial ou por transferência com finalidade definida (Brasil, 2019a). Quando uma emenda já aponta o município, ela serve para acompanhamento. Outro município não pode se inscrever nela.

O segundo reúne programas que recebem propostas. Convênios e contratos de repasse com recursos da União são regidos pelo Decreto nº 11.531 (Brasil, 2023). Cada programa define quem pode propor e em que período.

O terceiro reúne linhas de crédito. O Fundo Constitucional de Financiamento do Norte foi criado pela Lei nº 7.827 e tem o Banco da Amazônia como administrador (Brasil, 1989). Crédito não é repasse: o valor precisa ser pago de volta, e a soma do que uma linha anuncia não é dinheiro reservado para o estado.

Misturar os três grupos em um único total produz um número grande e enganoso. Essa constatação deu origem a uma das regras do artefato.

## Zoneamento agrícola como informação territorial

O Programa Nacional de Zoneamento Agrícola de Risco Climático (ZARC) tem por finalidade melhorar a qualidade e a disponibilidade de dados sobre riscos agroclimáticos (Brasil, 2019b). O estudo considera clima, solo e ciclo das cultivares e é publicado em portarias por cultura e unidade da Federação (Ministério da Agricultura e Pecuária [MAPA], s.d.). As janelas de plantio aparecem por decêndio, com níveis de 20%, 30% e 40% de risco de perda da produção (Embrapa, s.d.).

A Embrapa oferece essas informações e outras por meio da plataforma AgroAPI (Romani et al., 2023). O MAPA publica a tábua de risco em arquivo aberto (MAPA, 2026). Para um sistema público e de baixo custo, a existência das duas vias é relevante: a interface responde a consultas pontuais, com cota; o arquivo permite cobrir todos os municípios de uma vez.

# Método

## Desenho do estudo

O trabalho segue a pesquisa em ciência do design, em que o conhecimento é produzido pela construção e avaliação de artefatos (Hevner et al., 2004). A organização das etapas se apoia em Peffers et al. (2007): identificar o problema, definir objetivos, projetar e desenvolver, demonstrar, avaliar e comunicar. A Tabela 1 mostra como cada etapa foi tratada e o que ficou de fora.

**Tabela 1**

*Etapas do estudo e situação em 26 de dezembro de 2026*

| Etapa | O que foi feito | O que falta |
|:------------------|:------------------------------|:------------------------|
| Problema | Leitura das fontes e da tela anterior do sistema | Entrevistas com prefeituras |
| Objetivos | Separar o que se pode pedir; mostrar prazo, fonte e quem pode | Priorização com usuários |
| Desenvolvimento | Radar em produção; prazos em protótipo | Revisão e publicação do protótipo |
| Demonstração | Base publicada, 139 municípios | Uso real acompanhado |
| Avaliação | Testes automáticos e conferência entre tela e base | Teste de uso e medida de efeito |

*Nota.* Elaborada a partir dos registros do projeto.

## Fontes e data-base

O Radar lê automaticamente três fontes: Transferegov, Portal da Transparência e Diário Oficial do Estado. A elas se soma um cadastro de linhas de crédito e programas mantido pela equipe. A leitura usada neste artigo ocorreu em 26 de dezembro de 2026, às 14h07, horário de Brasília. Todos os números do Radar se referem a esse momento.

Para o contexto agrícola, usamos a Produção Agrícola Municipal de 2025 (IBGE, 2026b), o 12º levantamento da safra de grãos 2025/26 (Companhia Nacional de Abastecimento [Conab], 2026) e a tábua de risco do ZARC (MAPA, 2026). As duas primeiras têm escopos diferentes e não foram somadas.

## Classificação dos registros

Cada registro recebeu uma situação, por regras fixas aplicadas ao texto da fonte:

- **para procurar:** linha ou programa que ainda pode receber um pedido;
- **já tem destino:** emenda ou transferência indicada para um lugar;
- **impedida:** a fonte registra impedimento;
- **Diário Oficial:** publicação para consulta, que não recebe inscrição.

A data de fim só foi aceita quando a fonte informava dia, mês e ano. Expressões como "Exercício 2026" ou "Contínuo" ficaram como "sem dia final".

## Cálculo da distribuição municipal

A análise por município incluiu apenas emendas com autoria registrada, um único município de destino e sem impedimento. Emendas para vários municípios ou para o estado não foram divididas, porque a fonte não informa a parte de cada um. O valor é o informado na fonte. Ele não equivale a valor pago.

Calculamos total, mediana, participação dos cinco e dos dez maiores e soma por região. As oito regiões são as usadas no sistema [confirmar a norma estadual que define essa divisão]. Os valores são nominais, sem correção pela inflação, e reúnem os exercícios de 2020 a 2026.

## Protótipo de prazos

O protótipo consulta o módulo de transferências discricionárias da interface pública do Transferegov (Ministério da Gestão e da Inovação em Serviços Públicos [MGI], 2026). Um programa entra na lista se atende às quatro condições: está disponível, vale para o Tocantins, já começou a receber propostas e ainda não terminou. Linhas repetidas do mesmo programa são unidas pelo identificador, e os tipos de proponente são somados.

## Leitura do zoneamento agrícola

Filtramos as linhas do Tocantins em dois arquivos do MAPA: safra 2026/27 e culturas perenes, olerícolas e sem safra. São 78.483 linhas. Para cada cultura e município, unimos os decêndios com risco de 20% em qualquer solo e ciclo. O resultado indica a maior janela possível. A janela de um produtor pode ser menor, porque depende do solo e da cultivar.

## Verificação

A verificação teve três partes: testes automáticos com dados sintéticos; comparação da lista exibida na tela com a base, município por município; e inspeção em duas larguras, 1280 e 360 pixels. Nenhum dado pessoal de cidadão ou empresa foi usado. Os nomes de autores de emendas são públicos e não são analisados aqui.

## Uso de inteligência artificial

Ferramentas de inteligência artificial apoiaram a programação, a consulta às fontes e a redação deste rascunho. [confirmar a declaração exigida pelo periódico]. Ferramentas que resumem documentos podem servir para organizar perguntas, mas não foram usadas como fonte: cada afirmação remete ao documento original.

# Resultados

## O que ainda pode ser pedido

A base tinha 179 registros. A Tabela 2 mostra que a maior parte não recebe pedido. Só 24, ou 13,4%, estavam na situação "para procurar". Nenhum dos 24 informava o dia final.

**Tabela 2**

*Registros do Radar por situação, 26 de dezembro de 2026*

| Situação | Base publicada | % | Com o protótipo de prazos | % |
|:------------------|-----------:|-----:|-----------:|-----:|
| Para procurar | 24 | 13,4 | 41 | 20,9 |
| Já tem destino | 133 | 74,3 | 133 | 67,9 |
| Impedida | 9 | 5,0 | 9 | 4,6 |
| Diário Oficial | 13 | 7,3 | 13 | 6,6 |
| Total | 179 | 100,0 | 196 | 100,0 |

*Nota.* O protótipo ainda não estava em produção na data-base.

## Prazos oficiais

A consulta à interface pública retornou 52 linhas, que correspondiam a 17 programas. Dois terminavam em 30 de dezembro de 2026 e 15 em 31 de dezembro. Com eles, 17 dos 41 registros para procurar, ou 41,5%, passaram a ter dia final.

Quem pode propor varia. Sete programas eram para o governo do estado, quatro para organizações da sociedade civil, três para empresas públicas ou de economia mista, dois para prefeituras e um para consórcios públicos. Apenas dois dos 17, portanto, podiam ser pedidos diretamente por uma prefeitura. Um mesmo título, "Ação 00SX", aparecia em dois programas distintos, um para prefeituras e outro para consórcios. Sem a informação de quem pode, os dois pareceriam repetidos.

Nenhum programa trazia valor. A interface também se mostrou instável: os tempos de resposta medidos foram de cerca de 3 a 36 segundos, com respostas de erro ocasionais.

O fato de todos os prazos caírem nos dois últimos dias do ano merece cautela. Pode refletir o encerramento do exercício e não um calendário real de seleção. A fonte não permite distinguir os dois casos.

## Distribuição das emendas com destino municipal

As 112 emendas somavam R$ 195.511.649,87 e alcançavam 69 dos 139 municípios (49,6%). Setenta não tinham nenhuma emenda com destino municipal único na base. Isso não significa que não receberam recursos: podem ter sido atendidos por emendas para vários municípios, por outros instrumentos ou por registros fora do recorte.

A mediana por município, entre os 69, foi de R$ 1,0 milhão. A mediana por emenda foi de R$ 895,5 mil, com mínimo de R$ 150 mil e máximo de R$ 17,1 milhões. Quarenta e sete municípios tinham uma única emenda. Os cinco municípios com maior valor concentravam 50,6% do total, e os dez maiores, 64,6%. Araguaína, sozinha, somava R$ 41,6 milhões, ou 21,3%.

**Tabela 3**

*Emendas com um único município de destino, por região*

| Região | Municípios | Com emenda | Emendas | Valor (R$ milhões) | % do valor |
|:-----------------|-------------:|----------:|-----------:|------------:|----------:|
| Norte | 15 | 7 | 14 | 53,2 | 27,2 |
| Bico do Papagaio | 25 | 18 | 31 | 40,0 | 20,5 |
| Central | 14 | 4 | 14 | 33,7 | 17,2 |
| Sul | 17 | 9 | 14 | 25,3 | 12,9 |
| Meio Norte | 25 | 9 | 12 | 13,5 | 6,9 |
| Vale do Araguaia | 15 | 9 | 13 | 12,3 | 6,3 |
| Jalapão | 9 | 4 | 4 | 10,2 | 5,2 |
| Sudeste | 19 | 9 | 10 | 7,3 | 3,7 |
| Total | 139 | 69 | 112 | 195,5 | 100,0 |

*Nota.* Valores nominais informados na fonte, exercícios de 2020 a 2026. A soma das parcelas pode diferir do total por arredondamento.

A leitura por região muda conforme a medida. O Bico do Papagaio tem o maior número de emendas (31) e a maior proporção de municípios alcançados (18 de 25), mas fica em segundo lugar em valor. O Norte lidera em valor por causa de Araguaína. Por isso a tela permite trocar entre valor e quantidade.

Por exercício, 2023 concentra 47 emendas e R$ 83,7 milhões. Não interpretamos essa diferença como tendência, porque a base não garante a mesma cobertura em todos os anos.

## Contexto agrícola e janelas de plantio

Em 2025, o Tocantins teve 2.421.258 hectares plantados ou destinados à colheita. A soja ocupou 59,3% e o milho, 23,0%. Em seguida vieram arroz (5,5%), feijão (3,9%) e gergelim (2,5%). Em valor, a mandioca ficou em quarto lugar, com R$ 494,2 milhões, embora ocupasse 0,6% da área (IBGE, 2026b). Só para grãos, a Conab (2026) estimou 2.505,5 mil hectares e 9.729,5 mil toneladas na safra 2025/26.

A tábua de risco tinha linhas para os 139 municípios em todas as 12 culturas analisadas. A Tabela 4 apresenta oito delas, em sequeiro.

**Tabela 4**

*Decêndios com risco de 20% por município, cultivo de sequeiro no Tocantins*

| Cultura | Municípios | Mínimo | Mediana | Máximo | Combinações diferentes |
|:-----------------|--------------:|----------:|----------:|----------:|---------------:|
| Soja | 139 | 7 | 10 | 11 | 5 |
| Milho 1ª safra | 139 | 5 | 7 | 8 | 4 |
| Milho 2ª safra | 139 | 5 | 8 | 9 | 5 |
| Arroz | 139 | 5 | 11 | 13 | 14 |
| Feijão-caupi | 139 | 4 | 5 | 6 | 9 |
| Gergelim | 139 | 9 | 9 | 10 | 8 |
| Mandioca | 139 | 10 | 12 | 14 | 10 |
| Abacaxi | 139 | 13 | 16 | 18 | 10 |

*Nota.* União de todos os solos e ciclos. "Combinações diferentes" conta quantos conjuntos distintos de decêndios aparecem entre os municípios. Elaborada com dados do MAPA (2026).

Para a soja, a primeira janela de 20% começa entre o primeiro decêndio de outubro e o segundo de novembro, conforme o município, e a última termina no segundo decêndio de janeiro. A diferença de até quatro decêndios no início mostra que uma data única para o estado seria inadequada. No feijão de primeira safra em sequeiro, seis municípios não tinham nenhum decêndio com risco de 20%.

## Verificação do artefato

A lista exibida na tela coincidiu com a base nos 139 municípios. Na versão do protótipo, 2.596 testes do servidor e 453 testes da interface passaram; 148 testes do servidor foram pulados porque o ambiente não tinha programas ou serviços auxiliares, como um banco de dados descartável. Nas telas inspecionadas não houve rolagem lateral nem erro de execução.

Esses resultados indicam que o artefato mostra o que a base contém. Eles não indicam que as pessoas entendem a tela nem que captam mais recursos.

# Discussão

## Regras de projeto

O trabalho resultou em sete regras. Elas respondem à terceira pergunta e podem ser reaproveitadas em outros sistemas.

1. **Separar o que se pode pedir do que já tem dono.** Na base, três em cada quatro registros já tinham destino. Uma lista única levaria a pessoa a tentar o impossível.
2. **Só mostrar dia quando a fonte informa dia.** Ano de orçamento não vira data.
3. **Dizer quem pode.** O título não basta, e a fonte repete títulos.
4. **Não somar instrumentos diferentes sem avisar.** Uma linha nacional de crédito domina o total e não é dinheiro reservado para o município.
5. **Tratar ausência como ausência.** "Nenhuma emenda na base" é diferente de "não recebeu recurso".
6. **Mostrar a data-base e a fonte junto do número.** O leitor precisa saber de quando é e onde conferir.
7. **Declarar a falha.** Se a fonte não responde, a tela informa a falha em vez de repetir silêncio como zero.

As regras 2, 3 e 5 tratam de completude e de representação, dimensões que Wang e Strong (1996) associam à qualidade percebida por quem usa. As regras 6 e 7 tratam de proveniência, próxima do que Wilkinson et al. (2016) pedem para dados reutilizáveis.

## Do dado aberto ao dado utilizável

O caso reforça a cautela de Janssen et al. (2012) com a ideia de que publicar é suficiente. O dia final dos programas já era público. Faltava ligá-lo à pergunta de quem procura. O esforço necessário foi modesto em código, mas exigiu decisões que a fonte não resolve: o que conta como aberto, como tratar linhas repetidas e como traduzir a natureza jurídica do proponente.

Na linguagem de Moynihan et al. (2015), o Radar atua sobre o custo de aprendizado. Ele não reduz o custo de cumprir exigências, como montar projeto, apresentar certidões e prestar contas. Um município com equipe pequena pode encontrar o programa e ainda assim não conseguir pedi-lo. Dois dos 17 programas eram para prefeituras; os demais dependem de articulação com o estado, consórcios ou organizações.

## Concentração sem explicação causal

Os dados mostram concentração de valor em poucos municípios. Não mostram a causa. População, capacidade técnica, obras de porte regional e escolhas políticas são hipóteses que esta base não testa. A comparação por habitante também não foi feita e é um próximo passo necessário antes de qualquer juízo sobre equidade.

## Agricultura e oportunidade no mesmo lugar

Unir zoneamento e oportunidades abre um uso prático: ao olhar um município, ver o que pode ser pedido e que culturas têm janela de menor risco. O arquivo aberto do MAPA torna isso viável sem custo por consulta. A combinação, porém, não é recomendação de plantio nem garantia de crédito. A portaria vigente e a orientação técnica prevalecem.

# Limites

- **Uma única data-base.** O retrato é de 26 de dezembro de 2026, fim de exercício. Outra data daria outros números.
- **Cobertura desconhecida.** Não estimamos quanto das emendas e dos programas existentes está na base.
- **Valor informado não é valor pago.** A execução não foi analisada.
- **Emendas para vários municípios ficaram fora** da análise municipal.
- **Cadastro manual.** Linhas de crédito dependem de conferência humana, e a data dessa conferência ainda não aparece na tela.
- **Sem usuários.** Não houve entrevista, teste de uso nem teste com leitor de tela.
- **Proximidade.** O artefato é avaliado por quem o mantém [confirmar]. Uma avaliação externa é desejável.
- **Zoneamento agregado.** A união de solos e ciclos mostra a janela máxima, não a de cada produtor.

# Conclusão

Na base publicada, 24 de 179 registros podiam ser procurados, e nenhum dizia até quando. A ligação com a interface pública do Transferegov trouxe o dia final de 17 programas, dos quais dois eram para prefeituras. Entre as emendas já destinadas, metade dos municípios aparecia e dez concentravam quase dois terços do valor.

O resultado mais geral é de método. Um sistema que reúne dados públicos precisa dizer, com o mesmo destaque, o que sabe e o que não sabe. As sete regras propostas são uma forma de fazer isso.

Os próximos passos são testar a tela com prefeituras [confirmar participantes e avaliação ética], guardar retratos diários para mostrar o que mudou, calcular valores por habitante e incluir a época de plantio por município.

# Disponibilidade de dados

As fontes são públicas e estão nas referências. O código do sistema está em repositório privado [confirmar se será aberto]. A base do dia e o roteiro de cálculo da distribuição municipal estão guardados com este rascunho e podem acompanhar a submissão [confirmar].

# Referências

::: {custom-style="Bibliography"}
Attard, J., Orlandi, F., Scerri, S., & Auer, S. (2015). A systematic review of open government data initiatives. *Government Information Quarterly*, *32*(4), 399–418. https://doi.org/10.1016/j.giq.2015.07.006

Brasil. (1989). *Lei nº 7.827, de 27 de setembro de 1989*. Presidência da República. https://www.planalto.gov.br/ccivil_03/leis/l7827.htm

Brasil. (2011). *Lei nº 12.527, de 18 de novembro de 2011*. Presidência da República. https://www.planalto.gov.br/ccivil_03/_ato2011-2014/2011/lei/l12527.htm

Brasil. (2016). *Decreto nº 8.777, de 11 de maio de 2016*. Presidência da República. https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2016/decreto/d8777.htm

Brasil. (2019a). *Emenda Constitucional nº 105, de 12 de dezembro de 2019*. Presidência da República. https://www.planalto.gov.br/ccivil_03/constituicao/emendas/emc/emc105.htm

Brasil. (2019b). *Decreto nº 9.841, de 18 de junho de 2019*. Presidência da República. https://www.planalto.gov.br/ccivil_03/_ato2019-2022/2019/decreto/D9841.htm

Brasil. (2023). *Decreto nº 11.531, de 16 de maio de 2023*. Presidência da República. https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2023/decreto/D11531.htm

Brasil. (2024). *Decreto nº 11.962, de 22 de março de 2024*. Presidência da República. https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2024/decreto/D11962.htm

Companhia Nacional de Abastecimento. (2026). *Acompanhamento da safra brasileira: Grãos, safra 2025/26, 12º levantamento* (Vol. 13, No. 12). https://www.gov.br/conab/pt-br/atuacao/informacoes-agropecuarias/safras/safra-de-graos/boletim-da-safra-de-graos

Embrapa. (s.d.). *API Agritec* [Ficha técnica]. Recuperado em 26 de dezembro de 2026, de https://www.agroapi.cnptia.embrapa.br/portal/assets/docs/agritec.pdf

Hevner, A. R., March, S. T., Park, J., & Ram, S. (2004). Design science in information systems research. *MIS Quarterly*, *28*(1), 75–105. https://doi.org/10.2307/25148625

Instituto Brasileiro de Geografia e Estatística. (2026a). *População residente estimada: Tabela 6579* [Conjunto de dados]. Recuperado em 26 de dezembro de 2026, de https://sidra.ibge.gov.br/tabela/6579

Instituto Brasileiro de Geografia e Estatística. (2026b). *Produção Agrícola Municipal: Tabela 5457* [Conjunto de dados]. Recuperado em 26 de dezembro de 2026, de https://sidra.ibge.gov.br/tabela/5457

Janssen, M., Charalabidis, Y., & Zuiderwijk, A. (2012). Benefits, adoption barriers and myths of open data and open government. *Information Systems Management*, *29*(4), 258–268. https://doi.org/10.1080/10580530.2012.716740

Ministério da Agricultura e Pecuária. (s.d.). *Zoneamento Agrícola de Risco Climático*. Recuperado em 26 de dezembro de 2026, de https://www.gov.br/agricultura/pt-br/assuntos/riscos-seguro/programa-nacional-de-zoneamento-agricola-de-risco-climatico/zoneamento-agricola

Ministério da Agricultura e Pecuária. (2026). *Zoneamento Agrícola de Risco Climático (Zarc): Tábua de risco* [Conjunto de dados]. Recuperado em 26 de dezembro de 2026, de https://dados.agricultura.gov.br/dataset/tabua-de-risco-zoneamento-agricola-de-risco-climatico

Ministério da Gestão e da Inovação em Serviços Públicos. (2026). *API pública do Transferegov* [Conjunto de dados]. Recuperado em 26 de dezembro de 2026, de https://api-publica.transferegov.gestao.gov.br/

Moynihan, D., Herd, P., & Harvey, H. (2015). Administrative burden: Learning, psychological, and compliance costs in citizen-state interactions. *Journal of Public Administration Research and Theory*, *25*(1), 43–69. https://doi.org/10.1093/jopart/muu009

Peffers, K., Tuunanen, T., Rothenberger, M. A., & Chatterjee, S. (2007). A design science research methodology for information systems research. *Journal of Management Information Systems*, *24*(3), 45–77. https://doi.org/10.2753/MIS0742-1222240302

Romani, L. A. S., Evangelista, S. R. M., Vacari, I., Apolinário, D. R. F., Vaz, G. J., Speranza, E. A., Barbosa, L. A. F., Drucker, D. P., & Massruhá, S. M. F. S. (2023). AgroAPI platform: An initiative to support digital solutions for agribusiness ecosystems. *Smart Agricultural Technology*, *5*, Artigo 100247. https://doi.org/10.1016/j.atech.2023.100247

Wang, R. Y., & Strong, D. M. (1996). Beyond accuracy: What data quality means to data consumers. *Journal of Management Information Systems*, *12*(4), 5–33. https://doi.org/10.1080/07421222.1996.11518099

Wilkinson, M. D., Dumontier, M., Aalbersberg, I. J., Appleton, G., Axton, M., Baak, A., Blomberg, N., Boiten, J.-W., da Silva Santos, L. B., Bourne, P. E., Bouwman, J., Brookes, A. J., Clark, T., Crosas, M., Dillo, I., Dumon, O., Edmunds, S., Evelo, C. T., Finkers, R., … Mons, B. (2016). The FAIR Guiding Principles for scientific data management and stewardship. *Scientific Data*, *3*, Artigo 160018. https://doi.org/10.1038/sdata.2016.18
:::
