# CODEVASF: fontes verificadas e camada de obras

Verificado em 26/12/2026, só em endereço oficial. “Não verificado” quer dizer que
não conseguimos ler a fonte daqui, e não que ela não exista.

Contratos no PNCP e Geoportal, em detalhe: `docs/CODEVASF_PNCP_GIS.md`.

## Resumo

- O **Geoportal** da CODEVASF responde com desafio antirrobô (HTTP 403). Nenhum
  serviço de obras, poços, cisternas ou pavimentação pôde ser confirmado. Não
  contornamos o bloqueio nem usamos endereço de terceiros.
- A CODEVASF **não publica** essas bases no dados.gov.br, segundo o inventário dela.
- O mesmo inventário diz que ela é obrigada a manter seus projetos no
  **Obrasgov.br**. Essa API é aberta, sem chave e com licença: é a fonte usada aqui.
- A CODEVASF diz [não estar no Decreto 8.777/2016](https://www.gov.br/codevasf/pt-br/acesso-a-informacao/dados-abertos)
  e não ter plano de dados abertos.
- O **Portal da Transparência** tem o valor liberado dos convênios. É a fonte
  indicada para a próxima fase.

## Matriz

| Fonte | Endereço observado | Tipo | Situação em 26/12/2026 |
|---|---|---|---|
| Geo Codevasf, página oficial | <https://www.gov.br/codevasf/pt-br/centrais-de-conteudo/geo-codevasf> | Página | Responde. Descreve “Dados” em shapefile e planilhas e leva ao Geoportal |
| Geoportal CODEVASF | <https://geoportal.codevasf.gov.br/portal/apps/experiencebuilder/experience/?id=83ca32c9ba314641b9cee37eef020624> | ArcGIS Experience Builder | **403, desafio antirrobô.** FeatureServer, campos, licença e data-base: não verificados |
| Inventário de bases da CODEVASF | <https://www.gov.br/codevasf/pt-br/acesso-a-informacao/dados-abertos/inventario-de-dados-codevasf.pdf/@@display-file/file> | PDF, 11 páginas, março de 2026 | Responde. Descreve as bases, sem endereço de acesso |
| dados.gov.br | <https://dados.gov.br/> | Catálogo | A API devolve 401 sem chave. Pelo inventário, nenhuma base da CODEVASF está lá |
| Obrasgov.br | <https://api-publica.obrasgov.gestao.gov.br/obras/docs> | API REST, JSON, sem chave | **Verificada e usada** |
| PNCP, pelo CNPJ 00.399.857/0001-26 | <https://pncp.gov.br/api/consulta/swagger-ui/index.html> | API REST, JSON, sem chave | **Verificada.** Em 27/12/2026: 42 compras abertas no país, 1 com unidade no Tocantins. Não é obra: é compra. Ver abaixo |
| Portal da Transparência, arquivo de convênios | <https://portaldatransparencia.gov.br/download-de-dados/convenios> | ZIP com CSV, sem chave | **Verificado, não usado ainda** |
| Portal da Transparência, API | <https://api.portaldatransparencia.gov.br/v3/api-docs> | API REST, exige chave | Contrato lido; sem chave, devolve 401. Dados não verificados |

### Bases que o inventário descreve

| Base | Conteúdo declarado | Atualização declarada | No dados.gov.br |
|---|---|---|---|
| Perfuração e instalação de poços | Quantidade por unidade, UF e ano; mapa de monitoramento desde 2019 | Mensal | Não |
| Aquisição e instalação de cisternas | Quantidade por unidade, UF e ano; mapa desde 2019 | Mensal | Não |
| Obras de pavimentação | Instrumentos, situação das obras e valores | Mensal | Não |
| SIGEC, contratos e convênios | Contratos firmados pela CODEVASF; a extração do orçamento fica na intranet | Diária | Não. Marcada como não aberta |
| Mapas georreferenciados | Pontos georreferenciados para uso da CODEVASF | Diária | Não |
| Portfólio de projetos no Obrasgov.br | Projetos que a CODEVASF é obrigada a cadastrar | Anual | Não |

A quebra por município não é citada em nenhuma das três primeiras. O site da
CODEVASF informa Creative Commons Atribuição-SemDerivações 3.0 para o conteúdo
dele; não achamos termo próprio para os dados do Geoportal.

A busca pública do ArcGIS Online mostra vários serviços com “CODEVASF” no nome.
Os que a busca listou são, na maioria, formulários de campo em contas de consultorias.
Nenhum foi identificado como publicação da CODEVASF, e nenhum foi usado.

### Compras da CODEVASF no PNCP

A camada de compras abertas ([#159](https://github.com/rafaloct/argon-viabilidade-grafos/pull/159))
já traz as compras da CODEVASF com unidade no Tocantins; não há camada própria. Compra
feita por unidade de outro estado para o Tocantins não aparece ali. O PNCP não substitui
as bases de poços, cisternas e pavimentação, e nenhuma das 42 compras tinha o campo que
liga ao Obrasgov.br: esse campo (`urlCipi`) só existe em contrato.

### O que não foi confirmado

- Camadas e limite de 2.000 registros do FeatureServer do Geoportal: três endereços
  testados em 27/12/2026, todos com o desafio antirrobô. Não contornamos.
- SAOP: a sigla não aparece no inventário de bases.

## Fonte usada: Obrasgov.br

| Ponto | O que a fonte informa |
|---|---|
| Endereço base | `https://api-publica.obrasgov.gestao.gov.br/obras` |
| Recursos lidos | `/data-atualizacao`, `/projeto-investimento`, `/geometria`, `/execucao-fisica`, `/empenho` |
| Campos usados | Nome, descrição, situação, responsável, repassador, executor, valor previsto, código IBGE do ponto, percentual físico, valor empenhado e pago |
| Licença | [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/): permite guardar, reexibir e adaptar, com crédito; base derivada publicada segue a mesma licença |
| Atualização | `/data-atualizacao` devolveu 26/12/2026. Cada órgão atualiza os seus registros |
| Limite | 200 itens por página. Limite de pedidos por minuto: não encontrado na documentação |

### O que há para o Tocantins

3.022 projetos no estado; **53** têm a CODEVASF como responsável ou executora (26)
ou como repassadora (27). Por situação: 42 cadastrados, 6 em execução, 5 concluídos.

| Tipo lido no texto | Obras ou ações |
|---|---|
| Pavimentação | 22 |
| Drenagem | 9 |
| Pontes | 7 |
| Poços | 4 |
| Estradas vicinais | 3 |
| Cisternas | 2 |
| Outras | 15 |

Uma obra pode ter mais de um tipo. **Poços e cisternas aparecem como ações para o
estado ou vários municípios.** A fonte não diz quantos há em cada município, e a
tela também não diz.

## Regras da camada

**Situação.** Registrada não é começada; empenhado não é pago.

| Palavra na tela | Regra |
|---|---|
| Só registrada | Situação “Cadastrada” |
| Em execução | Situação “Em execução”, com o último percentual informado e a data |
| Concluída, segundo a fonte | Situação “Concluída”. Uma obra concluída traz 90,19% de execução física: a tela mostra os dois |
| Empenhado | Soma dos empenhos, sem repetir o mesmo número |
| Pago | Só quando a fonte traz valor. Hoje ela traz zero ou vazio em **todos** os empenhos dessas obras, até nas concluídas: “sem registro na base” |
| Previsto | A fonte usa 0 e R$ 0,01 como preenchimento; viram “sem registro na base” |

**Local.** O ponto do cadastro erra, então ele é comparado com o texto:

| Caso | Regra | Obras |
|---|---|---|
| Texto e ponto concordam, ou o texto cita e não há ponto | Entra no município | 17 |
| Texto não cita município e há ponto | Entra no município do ponto | 4 |
| Texto e ponto discordam | Fica fora do mapa, com aviso “a conferir” e os dois lugares | 6 |
| Texto fala do estado, ou a obra é da CODEVASF com ponto na sede em Palmas | “Estado ou vários municípios”; fora da conta de Palmas | 26 |

Exemplo de discordância: o texto diz Xambioá e o ponto está em Buriti do Tocantins.

## Funcionamento

- `CODEVASF_OBRAS_ATIVA`: **desligada por padrão**. Só `true` liga. Desligada, a rota
  devolve `{"ativa": false}`, a tela não mostra nada e não há ida à fonte.
- `CODEVASF_OBRAS_CACHE_PATH`: onde fica a cópia. Sem ela, usa a pasta temporária,
  que se perde quando o contêiner é trocado.
- `GET /territorial/codevasf`: só lê a cópia. Nunca espera pela fonte.
- A coleta roda em segundo plano quando alguém abre a tela e a cópia tem mais de 7
  dias. São cerca de 180 pedidos, no máximo 3 ao mesmo tempo, em perto de 1 minuto.
- Página faltando ou total diferente cancela a coleta: a cópia anterior fica, com
  aviso de antiga, e a próxima tentativa espera 6 horas.
- Fornecedor e CNPJ não são guardados.

Código: `src/codevasf_obras.py` e `src/copia_local.py`. Testes, sem rede e com dados sintéticos:
`tests/test_codevasf_obras.py`.

## Próxima fase: valor liberado

O arquivo de convênios do Portal da Transparência (base de 11/12/2026, 68 MB) traz
14 convênios da CODEVASF, órgão 22203, no Tocantins: R$ 150.987.775,31 conveniados
e R$ 111.374.089,71 liberados, em 11 municípios. Campos: número, município, situação,
objeto, valor, valor liberado e datas.

Nenhum número desses convênios aparece no cadastro das 53 obras. Juntar pelo texto
criaria erro; por isso ele deve entrar como lista própria, e não somado às obras.

## Riscos

- Tipo e município são leitura automática do texto do cadastro.
- Obra fora do Obrasgov.br não aparece; a ausência não prova que não há obra.
- Usamos só a API nova. O [aviso oficial](https://www.gov.br/obrasgov/pt-br/ferramentas-de-gestao-e-transparencia/api-de-dados-abertos-obrasgov-br_novo)
  deu prazo até 31/08/2026 para a antiga, `api.obrasgov.gestao.gov.br`, que nos devolve 403.
- `/data-atualizacao` é a data da base inteira, não a de cada obra.
- Com vários processos do servidor, cada um pode coletar uma vez por semana.

## InovaCAR

Não há repositório do InovaCAR acessível, então nada foi feito lá. O que serve aos
dois é a rota `/territorial/codevasf`. Estes dados não têm limite de imóvel rural:
não servem para dizer que uma obra está dentro de um CAR.

## Para fechar o que não foi verificado

Pedir à CODEVASF, pela Lei de Acesso à Informação, as bases de poços, cisternas e
pavimentação do Tocantins **por município**, com licença e data-base; ou o endereço
oficial do serviço no Geoportal para uso por sistema.
