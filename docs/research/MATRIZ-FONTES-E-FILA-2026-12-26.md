# Fontes primárias e fila de PRs do Desenvolve TO

Acesso a todas as fontes: 26/12/2026. Só entram fontes oficiais ou o artigo original.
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
