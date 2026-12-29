# Fontes primárias e fila de PRs do Desenvolve TO

Acesso a todas as fontes: 26/12/2026, salvo a seção "Bases antigas ou migradas", de 29/12/2026.
Só entram fontes oficiais ou o artigo original.
"Não verificado" quer dizer que a página não abriu ou não trouxe a informação; não usar como prova.

## 1. Matriz de fontes

### Oportunidades e transferências

| Fonte oficial | Licença ou termos | O que sustenta | Limite |
|---|---|---|---|
| [API pública do Transferegov](https://api-publica.transferegov.gestao.gov.br/) | A página da API cita [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/) | Programas que recebem propostas, com início, fim, UF e tipo de proponente. No dia: 17 disponíveis para o Tocantins | Não traz valor. Lenta (3 a 36 s) e com erro 502 ocasional. O órgão pode encerrar antes |
| [Transferegov: dados abertos](https://www.gov.br/transferegov/pt-br/ferramentas-gestao/dados-abertos) | Rodapé do site: CC BY-ND 3.0; não diz que vale para os dados | Que os serviços migraram para a API acima | Não informa a frequência de atualização |
| [Emenda Constitucional 105/2019](https://www.planalto.gov.br/ccivil_03/constituicao/emendas/emc/emc105.htm) | Texto legal | Transferência especial e com finalidade definida (art. 166-A) | Não diz quanto foi pago |
| [Decreto 11.531/2023](https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2023/decreto/D11531.htm) | Texto legal | O que é convênio e contrato de repasse | Regras específicas ficam no edital de cada programa |
| [Lei 7.827/1989](https://www.planalto.gov.br/ccivil_03/leis/l7827.htm) | Texto legal | Criação do FNO; Banco da Amazônia como administrador (art. 16) | Não traz taxa nem limite do ano |
| [Decreto 11.962/2024](https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2024/decreto/D11962.htm) | Texto legal | Finalidade da política de desenvolvimento regional (PNDR) | Não classifica município por município |

### Agricultura do Tocantins

| Fonte oficial | Licença ou termos | O que sustenta | Limite |
|---|---|---|---|
| [MAPA: Tábua de Risco do ZARC](https://dados.agricultura.gov.br/dataset/tabua-de-risco-zoneamento-agricola-de-risco-climatico) | Creative Commons Atribuição | Época de plantio por município, cultura, solo e ciclo, com a portaria. 78.483 linhas do Tocantins; 139 municípios | Portarias mudam; conferir a vigente. Arquivo nacional grande |
| [MAPA: o que é o ZARC](https://www.gov.br/agricultura/pt-br/assuntos/riscos-seguro/programa-nacional-de-zoneamento-agricola-de-risco-climatico/zoneamento-agricola) | Página gov.br | Como o estudo é feito e publicado | Não explica as faixas de 20, 30 e 40% |
| [Decreto 9.841/2019](https://www.planalto.gov.br/ccivil_03/_ato2019-2022/2019/decreto/D9841.htm) | Texto legal | Finalidade do programa do ZARC | Não traz janelas |
| [Embrapa: ficha Agritec](https://www.agroapi.cnptia.embrapa.br/portal/assets/docs/agritec.pdf) | 1.000 requisições ou um mês grátis; plano de 10 mil por R$ 250 ao mês | Faixas de risco de perda (20, 30 e 40%) por decêndio; cultivares; adubação | Regra de cache e de exibição a terceiros: não verificado |
| [Embrapa: ficha ClimAPI](https://www.agroapi.cnptia.embrapa.br/portal/assets/docs/climapi.pdf) | 1.000 requisições ou um mês grátis; plano de 60 mil por R$ 400 ao mês | Previsão do tempo para uso agrícola | Mesma dúvida de termos |
| [Romani et al. (2023)](https://doi.org/10.1016/j.atech.2023.100247) | Artigo da própria Embrapa | O que é a plataforma AgroAPI | Descreve a plataforma em 2023 |
| [IBGE: PAM, tabela 5457](https://sidra.ibge.gov.br/tabela/5457) | Não verificado | Área, produção e valor por cultura; anual, 1974 a 2025; desce a município | Um ano de atraso; valor em preço corrente |
| [Conab: 12º levantamento 2025/26](https://www.gov.br/conab/pt-br/atuacao/informacoes-agropecuarias/safras/safra-de-graos/boletim-da-safra-de-graos) | Não verificado | Grãos no Tocantins: 2.505,5 mil ha e 9.729,5 mil t | Só grãos e só por estado; não se soma com a PAM |

**Culturas prioritárias (critério: área colhida ou destinada à colheita, PAM 2025).** Soja 1.436.506 ha
(59,3% do total), milho 556.356, arroz 134.050, feijão 93.233, gergelim 60.093, cana 53.833, sorgo 37.107.
Por valor, mandioca (R$ 494,2 milhões) e abacaxi (R$ 258,8 milhões) entram na lista mesmo com pouca área.

### Território, dados abertos e estudo

| Fonte oficial | Licença ou termos | O que sustenta | Limite |
|---|---|---|---|
| [IBGE: API de localidades](https://servicodados.ibge.gov.br/api/v1/localidades/estados/17) | Não verificado | Municípios e códigos | Não traz as 8 regiões usadas no sistema |
| [IBGE: população estimada](https://servicodados.ibge.gov.br/api/v3/agregados/6579/periodos/-1/variaveis/9324?localidades=N3%5B17%5D) | Não verificado | 1.595.994 habitantes no Tocantins em 2026 | Estimativa, não censo |
| [Decreto 8.777/2016](https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2016/decreto/d8777.htm) | Texto legal | Dados do Executivo federal são de livre utilização (art. 4º) | Não cobre estado, município nem Câmara |
| [Lei 12.527/2011](https://www.planalto.gov.br/ccivil_03/_ato2011-2014/2011/lei/l12527.htm) | Texto legal | Formato aberto e acesso por máquina (art. 8º) | Não garante qualidade do dado |
| [Câmara: termos de uso](https://www2.camara.leg.br/termo-de-uso-e-politica-de-privacidade/termos-gerais) | O próprio termo | Uso das fotos oficiais com crédito | Fotos do Senado ainda dependem de decisão |
| [Ajuda do NotebookLM](https://support.google.com/notebooklm/answer/16179559?hl=pt-br) (hoje "Gemini Notebook") | Termos do Google | Que as respostas citam trechos das fontes e que a ferramenta "pode cometer erros" | **Não é fonte citável** |

**Como usar o NotebookLM aqui:** só para organizar perguntas sobre documentos já baixados. Toda resposta
volta ao documento original, e é ele que se cita. Não subir dado pessoal, de cliente nem segredo.

### Bases antigas ou migradas (29/12/2026)

Ponto de partida: relatório do Gemini trazido pelo Rafael em 29/12/2026. Conferimos cada item na fonte, quando ela abriu.
**[CONFIRMAR]** marca o que o relatório deixou em aberto ou o que não conseguimos ler daqui. Nada mudou no sistema.

#### Três armadilhas

**1. INCRA: endereços antigos fora do ar**
- **Conferido:** `acervofundiario.incra.gov.br` e `certificacao.incra.gov.br` não existem no DNS público. O
  [Geoportal](https://geoportal.incra.gov.br/) responde, com dados do SIGEF. O serviço de mapas dele (WFS) publica **uma** camada,
  `geonode:sigef_geo`: sem SNCI, assentamento ou quilombola. O INCRA encerrou o Sipra em 18/08/2026 e
  [passou os processos à PGT](https://www.gov.br/incra/pt-br/assuntos/noticias/plataforma-de-governanca-territorial-passa-a-reunir-servicos-da-reforma-agraria).
- **Caminho seguro:** parcela certificada no SIGEF, pelo Geoportal; assentamento e processo quilombola, pela PGT. Ausência em
  `sigef_geo` não prova falta de certificação, porque o SNCI (anterior a novembro de 2013) não está lá. Não usar arquivo de 2013.
- **No sistema:** os assentamentos vêm da cópia do IBAMA, cujo registro mais novo é de 08/2013. A tela já avisa que a base é antiga.
- **[CONFIRMAR]:** se e quando SNCI, assentamentos e quilombolas voltam ao WFS. O INCRA não diz que o Geoportal substitui o acervo
  inteiro; "substituído" é leitura do relatório.

**2. FUNAI: serviço de mapas instável**
- **Conferido:** a [página da CGGEO](https://www.gov.br/funai/pt-br/atuacao/terras-indigenas/geoprocessamento-e-mapas) foi modificada em
  16/12/2026. Dos 61 downloads dela, **54 apontam para o mesmo `geoserver.funai.gov.br`**: baixar "pela página" falha junto com ele.
  Os outros 7 são planilhas ODS em `mapas2.funai.gov.br`. **Abrem e estão em dia:** três testadas, geradas em 29/12/2026.
- **Caminho seguro:** as planilhas ODS, com nome, fase, município e data de cada terra. Para o contorno no mapa, esperar o serviço voltar.
  O IBGE serve de complemento, não de troca: localidade indígena não é terra indígena.
- **No sistema:** as terras indígenas vêm da cópia do IBAMA, com registros de 12/2018 a 04/2022. A tela já avisa que a base é antiga. Ela tem
  11 das 12 terras do Tocantins na planilha da FUNAI: **falta Crim Patehi** (fase "Encaminhada RI"). Também não traz as 2 em estudo.
  Trocar a fonte muda dado na tela: PR próprio, com aprovação do Rafael.
- **[CONFIRMAR]:** o erro 503 de 29/12/2026 é do relatório. Daqui a conexão nem se completou; em 27/12 a resposta foi 403.

**3. INPE: o Tocantins está em dois biomas, e as camadas têm nomes parecidos**

| PRODES no Tocantins, área publicada | 2024 | 2025 |
|---|---|---|
| Cerrado (`prodes-cerrado-nb`) | 2.019,3 km² | 1.488,7 km² |
| Bioma Amazônia (`prodes-amazon-nb`) | 7,2 km² | 3,5 km² |
| Amazônia Legal (`prodes-legal-amz`) | 33,7 km² | 27,6 km² |
| Repetido entre Cerrado e **Amazônia Legal** | **26,1 km²** | **24,2 km²** |
| Repetido entre Cerrado e **bioma Amazônia** | 0 | 0 |

- **Caminho seguro no PRODES:** somar Cerrado e **bioma** Amazônia. Somar a camada Amazônia Legal conta a mesma área duas vezes.
- **Outra pegadinha:** no PRODES Cerrado, o campo `state` mistura `TOCANTINS` e `TO`. Filtrar só `TO` perde quase tudo.
- **DETER:** `deter_cerrado` e `deter_amz` não se repetem no estado. De 12/2025 a 11/2026: 1.127,8 e 9,4 km², zero de sobreposição.
- **No sistema:** só o DETER é usado, com essas duas camadas. O total na tela está certo. O PRODES não é usado.
- **[CONFIRMAR]:** se a consulta ao WFS tem limite para baixar a base inteira.

#### Fontes acrescentadas

| Fonte | O que foi conferido na fonte | Limite e pendência |
|---|---|---|
| [FCP: SNIQPT](https://sniqpt.palmares.gov.br/) | [Lançado em 20/11/2026](https://www.gov.br/palmares/pt-br/assuntos/noticias/fundacao-cultural-palmares-lanca-sistema-nacional-de-informacoes-quilombolas-na-serra-da-barriga), aberto ao público, começando pelas comunidades quilombolas | **[CONFIRMAR]:** exportação ou API sem login e total do Tocantins |
| [IBGE: localidades quilombolas, Censo 2022](https://geoftp.ibge.gov.br/organizacao_do_territorio/estrutura_territorial/localidades/localidades_quilombolas_2022/) | **88 localidades** e 79 comunidades declaradas no Tocantins, na tabela 1 e no arquivo do estado | **O relatório diz 80; não achamos esse número. [CONFIRMAR]** a origem. Não é certificação da FCP nem título do INCRA |
| [IBGE: localidades indígenas, Censo 2022](https://geoftp.ibge.gov.br/organizacao_do_territorio/estrutura_territorial/localidades/localidades_indigenas_2022/) | No arquivo da errata, de 19/09/2025: **248 localidades** no Tocantins, em 269 ocorrências. O IBGE conta só a primeira ocorrência. A tabela 1, de 19/12/2024, ainda diz 240 | **O relatório diz 254; não achamos esse número. [CONFIRMAR]** a origem. Usar o arquivo da errata, não a tabela |
| [ICMBio: unidades federais](https://www.gov.br/icmbio/pt-br/dados-icmbio/dados_geoespaciais/mapa-tematico-e-dados-geoestatisticos-das-unidades-de-conservacao-federais) | Arquivo de limites de 22/12/2026 | RPPN em camada separada **[CONFIRMAR]**. A planilha de embargos pode ter nome e CPF: não ler. O sistema usa a camada "Dez/2026" da INDE |
| [MMA: CNUC](https://dados.mma.gov.br/dataset/unidadesdeconservacao) | `CNUC_2026_07`, publicado em 21/08/2026, Creative Commons Atribuição. Federais, estaduais e municipais | Meses atrás do ICMBio: para as federais, vale o ICMBio |
| IBAMA: embargos | O serviço PAMGIA, que o sistema usa, tinha alteração até 24/12/2026: é mais novo que o arquivo de polígonos | **[CONFIRMAR]:** tabela diária e polígonos com metadado de 28/03/2024 são do relatório; `dadosabertos.ibama.gov.br` recusou a leitura (403). A base tem nome e CPF: só totais |
| [BCB: SICOR, API OData](https://dadosabertos.bcb.gov.br/dataset/matrizdadoscreditorural) | Responde sem chave; atualização mensal; último mês com dado: 11/2026 | Município sem linha não teve contrato no recorte. Não é erro nem falta de dado |
| IBGE: [PAM 5457](https://sidra.ibge.gov.br/tabela/5457) e [PPM 3939](https://sidra.ibge.gov.br/tabela/3939) | As duas vão até 2025 e descem a município | Licença exata **[CONFIRMAR]** |
| MAPA: ZARC | Não abriu daqui em 29/12/2026 | **[CONFIRMAR]:** atualização semanal e data de 26/12/2026 são do relatório e valem para as cultivares, não para as janelas de plantio |
| [MIDR: tipologia da PNDR](https://www.gov.br/mdr/pt-br/assuntos/desenvolvimento-regional/politica-nacional-de-desenvolvimento-regional/tipologia-referencial-da-pndr/terceira-tipologia-referencial) | [Portaria 3.934, de 30/12/2025](https://www.gov.br/mdr/pt-br/assuntos/desenvolvimento-regional/politica-nacional-de-desenvolvimento-regional/tipologia-referencial-da-pndr/DOU_PORT_3934_E_RESOLUCAO.pdf): vale desde 01/01/2026 e revoga a Portaria 34/2018. **Os 139 municípios do sistema batem com a lista oficial** | A portaria se apoia no Decreto 11.962/2024, que [revogou o 9.810/2019](https://www2.camara.leg.br/legin/fed/decret/2024/decreto-11962-22-marco-2024-795421-publicacaooriginal-171338-pe.html) (art. 21). O sistema cita o decreto em vigor |

### Não verificado

- Plano estadual "Tocantins 2045": nenhuma página oficial encontrada. Não citar.
- Documentos do MCTI sobre Centros Vocacionais Tecnológicos: os sites recusaram o acesso (403).
- Termos da AgroAPI sobre redistribuição: a página abre vazia. Perguntar à Embrapa.
- Regras do ano-safra no Manual de Crédito Rural: não pesquisado nesta rodada.

## 2. Fila de PRs

| Ordem | PR | Impacto | Esforço | Por que nesta ordem |
|---|---|---|---|---|
| 1 | Prazos oficiais do Transferegov | Alto | Baixo | **Aberto:** [#154](https://github.com/rafaloct/argon-viabilidade-grafos/pull/154) |
| 2 | Época de plantio por município, com o dado aberto do MAPA | Alto | Médio | Cobre os 139 municípios sem gastar a cota da Embrapa |
| 3 | Data da última conferência em cada linha do cadastro | Alto | Baixo | 24 itens "para procurar" não têm dia final; hoje não se vê quando foram conferidos |
| 4 | Reler a fonte que falhou antes de 24 h | Médio | Baixo | Uma queda da API hoje some com os prazos por um dia |
| 5 | Retrato diário da base, para mostrar "o que mudou" | Alto | Médio | Precisa guardar histórico; migração em produção é decisão do Rafael |
| 6 | Perfil agrícola do município (PAM) | Médio | Baixo | Dá contexto ao item 2 |
| 7 | Fundo a fundo e parcerias do Transferegov | Médio | Médio | Mesma API do item 1, outros módulos |

Critérios para todos: dado sintético nos testes, data-base e fonte na tela, falha declarada, nenhuma chamada
nova à Embrapa e CI 4/4. Item 2: gerar um arquivo só do Tocantins com um script, guardar a portaria de cada
linha e avisar que a janela não substitui a portaria vigente nem o técnico.
