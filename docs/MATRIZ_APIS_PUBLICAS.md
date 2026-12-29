# Fontes públicas para o Desenvolve TO e o InovaCAR

Conferido em 26/12/2026, só em endereço oficial. “Não verificado” quer dizer que
não conseguimos ler a fonte daqui, e não que ela não exista. A CODEVASF tem
documento próprio: [CODEVASF_FONTES.md](CODEVASF_FONTES.md). INCRA, FUNAI, INPE e outras nove bases foram conferidas de novo em
29/12/2026: ver [Bases antigas ou migradas](research/MATRIZ-FONTES-E-FILA-2026-12-26.md#bases-antigas-ou-migradas-29122026).

## Acesso, licença e atualização

| Fonte | Endereço oficial observado | Acesso | Licença ou termo lido | Atualização e data-base |
|---|---|---|---|---|
| **PNCP** | [API de consulta](https://pncp.gov.br/api/consulta/swagger-ui/index.html) | Aberto, sem chave. Página de 50 aceita; de 500 dá erro. Limite de pedidos não encontrado | A [página oficial](https://www.gov.br/pncp/pt-br/acesso-a-informacao/copy_of_dados-abertos) dispensa cadastro e diz que se pode baixar e usar os dados “da forma como quiser”. Licença com nome não encontrada | Contínua |
| **BCB SICOR** | [Matriz de Dados do Crédito Rural](https://dadosabertos.bcb.gov.br/dataset/matrizdadoscreditorural) | Aberto, OData, sem chave | ODbL | Mensal, desde 2013. **Já em uso** no Desenvolve |
| **Siconfi** | [API do Tesouro](https://apidatalake.tesouro.gov.br/docs/siconfi/) | Aberto, sem chave. **1 pedido por segundo** | A especificação da API declara Apache 2.0 | Conforme a entrega de cada prefeitura. Palmas tem o 5º bimestre de 2026 |
| **CAPAG** (Tesouro) | [CAPAG Municípios](https://www.tesourotransparente.gov.br/ckan/dataset/capag-municipios) | Aberto, planilha | ODbL | Quadrimestral. Última posição: 01/09/2026 |
| **BNDES** | `dadosabertos.bndes.gov.br` | **Não verificado:** a conexão caiu em todas as tentativas | Não verificado | Não verificado |
| **IBGE** | [Agregados](https://servicodados.ibge.gov.br/api/v3/agregados/5938/metadados), [localidades](https://servicodados.ibge.gov.br/api/v1/localidades/estados/17/municipios) | Aberto, sem chave | **Não verificado:** a página de termos responde 403 | Por pesquisa. **Já em uso** |
| **CONAB** | [Área Downloads do Portal de Informações](https://portaldeinformacoes.conab.gov.br/) | Aberto, arquivo de texto | **Indefinida para os arquivos.** O [site](https://www.gov.br/conab/pt-br/acesso-a-informacao/dados-abertos) usa CC BY-ND 3.0 e diz estar fora do Decreto 8.777/2016; o portal dos arquivos diz “Todos os Direitos Reservados”. Consulta formal pronta, sem envio, no [#160](https://github.com/rafaloct/argon-viabilidade-grafos/pull/160) | Mensal. Último mês lido: novembro de 2026 |
| **Embrapa AgroAPI** | [Portal](https://www.agroapi.cnptia.embrapa.br/store/) | Chave e quota: 1.000 pedidos ou 1 mês no gratuito | Cache e exibição a terceiros **não confirmados**. Ver [EMBRAPA_AGROAPI.md](EMBRAPA_AGROAPI.md) | **Já integrada**, desligada em produção |
| **RFB, CNPJ** | [Cadastros](https://www.gov.br/receitafederal/pt-br/acesso-a-informacao/dados-abertos/cadastros), que leva ao dados.gov.br | Arquivos: conteúdo **não verificado**. A [API do Conecta](https://www.gov.br/conecta/catalogo/apis/consulta-cnpj) é para órgão público | Não verificada | Não verificada |
| **MapBiomas Alerta** | [API GraphQL](https://plataforma.alerta.mapbiomas.org/api/docs) | **Conta e token.** Não há conta de serviço | **CC BY 4.0** nos dados (termo versão 13, item 3.1): uso comercial permitido, com crédito. Ver abaixo | Não verificada sem conta |
| **INPE Queimadas** | [Dados abertos](https://data.inpe.br/queimadas/dados-abertos/) | Aberto, CSV | **CC BY-SA 4.0**, com uso comercial. Base adaptada distribuída segue a mesma licença | De 10 minutos a anual |
| **INPE PRODES e DETER** | [TerraBrasilis](https://terrabrasilis.dpi.inpe.br/) (WFS) | Aberto, sem chave | [CC BY-SA 4.0](https://terrabrasilis.dpi.inpe.br/citacoes-e-licenca-de-uso/). A página diz que entes privados podem usar | PRODES Cerrado lido com publicação de 16/10/2026 |
| **INCRA** | [SIGEF](https://sigef.incra.gov.br/), [assentamentos](https://www.gov.br/incra/pt-br/assuntos/reforma-agraria/assentamentos) | Consulta ao SIGEF exige gov.br prata ou ouro. Acervo fundiário **não verificado:** sem conexão | O plano de dados abertos achado é de [2021 a 2023](https://www.gov.br/incra/pt-br/acesso-a-informacao/dados-abertos) | Não verificada |
| **IBAMA** | `dadosabertos.ibama.gov.br` | **Não verificado:** 403. A [página do plano 2024 a 2026](https://www.gov.br/ibama/pt-br/acesso-a-informacao/dados-abertos) responde | Não verificada | Não verificada |
| **ICMBio** | [Lista de conjuntos](https://www.gov.br/icmbio/pt-br/acesso-a-informacao/dados-abertos), no dados.gov.br | Conteúdo não verificado | Não verificada | Não verificada |
| **Unidades de conservação, MMA** | [CNUC](https://dados.mma.gov.br/dataset/unidadesdeconservacao) | Aberto, CSV | Creative Commons Atribuição | Última: julho de 2026. Cobre federais, estaduais e municipais |
| **FUNAI** | [Dados geoespaciais](https://www.gov.br/funai/pt-br/atuacao/terras-indigenas/geoprocessamento-e-mapas) | WFS listado na página; **serviço não verificado** (certificado incompleto; não desligamos a checagem) | Reprodução permitida com citação da fonte | Mensal, segundo a página |
| **ANA** | [Dados abertos](https://dadosabertos.ana.gov.br/) | Aberto. 341 conjuntos no catálogo | “[Sem restrição de licenças](https://www.gov.br/ana/pt-br/acesso-a-informacao/dados-abertos)”; vários pedem citação | Por conjunto |

## Uso, risco e prioridade

| Fonte | Tocantins | Campos úteis | Risco com pessoas ou grupos | Esforço | Impacto |
|---|---|---|---|---|---|
| PNCP | 523 registros, código IBGE | Objeto, prazo, valor, órgão, modalidade | Baixo: texto livre pode trazer nome ou CPF | Baixo | Alto |
| CAPAG e Siconfi | 139 municípios | Nota de crédito, entregas, receita e despesa | Nenhum: é a prefeitura | Baixo | Alto |
| SICOR | Por município e produto | Valor e contratos de custeio e investimento | Baixo: município com poucos contratos pode apontar alguém | Baixo | Alto |
| BNDES | Não verificado | Não verificado | Operação traz nome da empresa; usar só agregado | Médio | Médio |
| IBGE | 139 municípios | População, PIB, produção | Nenhum | Feito | Alto |
| CONAB | No arquivo lido, preço municipal só em 519 linhas do estado | Produto, mês, preço por kg | Nenhum | Baixo | Médio |
| Embrapa | Ponto ou município | Zoneamento e previsão | Nenhum | Feito | Alto |
| RFB, CNPJ | Não verificado | Situação, CNAE, porte | **Alto:** sócio e empresário individual são pessoas | Médio | Médio |
| MapBiomas Alerta | Não verificado sem conta | Alerta, data, área, cruzamento com CAR | **Alto:** liga desmate a um imóvel | Médio | Alto no InovaCAR |
| INPE Queimadas | Nome e código do município | Foco, data, satélite, risco de fogo | Médio: o ponto cai em imóvel; na tela, só total por município | Baixo | Médio |
| PRODES e DETER | Estado; município no DETER | Classe, ano, área | Médio: mesmo cuidado | Médio | Alto no InovaCAR |
| INCRA | Não verificado | Limite de imóvel, assentamento | **Alto:** família assentada; só total oficial | Alto | Alto no InovaCAR |
| IBAMA | Não verificado | Embargo | **Alto:** nome e CPF de autuado | Alto | Alto no InovaCAR |
| CNUC | Unidade e município | Nome, categoria, área | Nenhum | Baixo | Médio |
| FUNAI | Não verificado | Nome, fase, limite | **Alto:** ver regra abaixo | Médio | Médio |
| ANA | Por estação, bacia ou município | Disponibilidade, irrigação | Outorga traz usuário; usar agregado | Médio | Médio |

## Regras para dado sensível

- Terra indígena, quilombo e assentamento: só limite ou total publicado pelo órgão,
  com nome oficial e data. Nada de aldeia, família, contagem própria ou pontuação.
- Embargo, alerta e foco: nunca como acusação, e nunca com nome. A tela do município
  mostra total. O detalhe do imóvel só cabe a quem prova relação com ele.
- Empresário individual e sócio não entram em lista, mapa ou ranking.
- Sobreposição não é irregularidade. A palavra final é do órgão.

## MapBiomas Alerta: o que a licença permite

O termo vigente (versão 13) foi lido na própria API. O item 3.1 dá **CC BY 4.0** às
informações; o [site](https://alerta.mapbiomas.org/termos-de-uso/) repete a licença e
traz o formato do crédito. Então cabe uso em produto pago, com crédito e aviso de
alteração. Mas:

- O item 8.1 dá licença limitada e temporária para usar a **plataforma e o site**.
  Copiar tela, laudo ou imagem de satélite pede consulta antes.
- A API precisa da conta de uma pessoa ou instituição e registra o acesso. Aceitar o
  termo é ato do Rafael; não criamos conta.
- As camadas de outros órgãos seguem os termos deles.

## Ondas

| Onda | Entrega | Situação |
|---|---|---|
| **1. Prazo, crédito e município** | Compras públicas abertas (PNCP) | Pronta e desligada por padrão ([#159](https://github.com/rafaloct/argon-viabilidade-grafos/pull/159)) |
| 1 | CAPAG e entregas do Siconfi na ficha do município | Próximo; sem bloqueio |
| 1 | Preços, custos e safra da CONAB | **Em produção** desde 27/12/2026 ([#160](https://github.com/rafaloct/argon-viabilidade-grafos/pull/160)), por decisão do Rafael. Falta a resposta da CONAB sobre a licença |
| 1 | Valor liberado dos convênios da CODEVASF | Ver CODEVASF_FONTES.md |
| **2. Território e ambiente (InovaCAR)** | Unidades de conservação (CNUC) e PRODES por município | Sem bloqueio técnico; falta o repositório |
| 2 | MapBiomas Alerta | Falta a conta |
| 2 | Focos do INPE por município | Conferir a obrigação da CC BY-SA |
| 2 | FUNAI, INCRA e IBAMA | Falta acesso; regra sensível acima |
| **3. Demais** | ANA, BNDES, arquivos do CNPJ | Falta acesso ou desenho de privacidade |

SICOR, IBGE e Embrapa já estão no sistema e não precisam de PR novo.

## PNCP: como a tela funciona

- `PNCP_COMPRAS_ATIVA`: **desligada por padrão**. Desligada, a rota
  `GET /territorial/compras-abertas` devolve `{"ativa": false}`, a tela não muda e
  não há ida à fonte. `PNCP_COMPRAS_CACHE_PATH` guarda a cópia.
- Coleta em segundo plano, no máximo a cada 6 horas, um pedido por vez: 11 pedidos em
  50 segundos. Falha segura nova tentativa por 1 hora. Cópia com mais de 72 horas não
  aparece, porque prazo velho engana.
- Leitura de 26/12/2026: 509 compras em 109 municípios. Suspensa, anulada e revogada
  ficam fora; a de prazo encerrado some na hora.
- Valor zero vira “sem registro na base” (27 casos). A partir de R$ 1 bilhão aparece “a
  conferir no edital” (3 casos; um edital municipal traz R$ 26,9 bilhões). A tela
  **não soma** valores.
- O município é o de quem compra, não o da entrega.
- CPF no texto é trocado por “[documento omitido]”. Nome de usuário do sistema de
  origem não é guardado.

- Sem compra aberta, o PNCP responde **204, sem corpo** (testado em 27/12/2026). Na
  primeira página vira lista vazia; no meio da leitura, a coleta falha e a cópia
  anterior continua.
- `numeroControlePNCP` é a chave: a mesma compra em duas páginas entra uma vez.

### Por que não sincronizar por `/atualizacao`

A cada 6 horas a lista de propostas abertas é lida inteira e troca a cópia de uma vez.
Compra retificada, suspensa ou encerrada se acerta sozinha, sem janela de sobreposição.
A rota `/contratacoes/atualizacao` exige uma modalidade por pedido e traz também o que já
fechou: aqui daria mais pedidos e mais regra, sem ganho. Ela passa a valer a pena se
guardarmos **histórico** (contratos, resultados). Nesse caso: chave
`numeroControlePNCP`, `dataAtualizacaoGlobal` e releitura dos últimos dias.

### Outras rotas do PNCP

- Manual de [Consulta 2.0](https://pncp.gov.br/manual-consulta/pt-br/latest/index.html) e de
  [Integração 2.6](https://pncp.gov.br/manual/pt-br/latest/historico_de_versoes/index.html), de 31/08/2026.
- Itens, resultados, arquivos e termos de contrato ficam na API de integração
  (`/api/pncp`). Os GET responderam sem chave em 27/12/2026 (200, ou 204 sem registro).
  Não são usados: a tela leva ao edital oficial.
- `urlCipi`, a ligação com o Obrasgov.br, existe só em **contrato**, não em compra aberta.
- Desde a versão 2.5 o CNPJ pode ter letras. Aqui ele é tratado como texto.

## Decreto 13.201/2026: o que muda para nós

Lido no [Planalto](https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2026/decreto/d13201.htm).
Leitura técnica, não parecer jurídico.

| Ponto | O que o decreto diz | Para o Desenvolve TO |
|---|---|---|
| Quem segue | Administração federal direta, autárquica e fundacional (art. 1º, § 1º). Estatal que presta serviço público segue só o capítulo de compartilhamento (§ 2º) | A TrioVia e o governo do estado **não estão nessa lista**. CONAB e CODEVASF entram só pelo § 2º |
| Hospedagem externa | Dado gerido por órgão federal não vai para ambiente externo, salvo se: sem restrição de acesso, com decisão fundamentada do comitê do órgão e com cópia de segurança no território nacional (art. 44) | Não alcança o dado público que lemos e guardamos. **Pode alcançar** projeto em que hospedemos dado gerido por órgão ou universidade federal |
| Quando | Contratos firmados após 180 dias da publicação, 10/12/2026 (art. 47): **a partir de 09/06/2027**. O prazo pode ser prorrogado e as regras de transição ainda dependem de ato (art. 45) | Conferir antes de assinar contrato ou parceria federal |

**Regra para quem implementa:** fonte sem licença clara entra só como fato com crédito,
desligada em produção e com aviso na tela. Exceção registrada: CONAB, ligada por decisão do
Rafael em 27/12/2026. Se um projeto for **hospedar dado gerido por
órgão ou universidade federal**, pare e pergunte: o contrato firmado a partir de
09/06/2027 exige decisão do comitê do órgão e cópia de segurança no Brasil.

Dado aberto não ganhou licença nova: o decreto não muda o que se pode fazer com CONAB,
PNCP ou Obrasgov.br.

Código: `src/pncp_compras.py`, `src/copia_local.py`. Testes sem rede:
`tests/test_pncp_compras.py`.
