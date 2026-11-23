# Revisão Sistemática, Benchmark e Proposta de Evolução — Observatório Territorial do Tocantins

**Caminho alvo no repositório:** `docs/research/TERRITORIAL-OBSERVATORIO-REVIEW-2026-11-23.md`  
**Data da revisão:** 23/11/2026  
**Escopo:** Revisão diagnóstica, benchmark de plataformas geoespaciais, arquitetura de mapa, redesenho de KPIs, expansão de fontes de fomento (2025–2026) e fatiamento em tarefas de fila para a aba `div#tab-cidades` (*"Observatório Territorial & Radar de Oportunidades — 139 Municípios do Tocantins"*).  
**Restrição de execução:** Nenhuma alteração realizada em `src/`. Documento estritamente de pesquisa, evidência e decisão arquitetural.

---

## Sumário Executivo

O Observatório Territorial atual (`src/static_index.html` → `div#tab-cidades`, alimentado por `src/territorial.py`) já reúne uma base estrutural valiosa para os 139 municípios do Tocantins (`codigo_ibge`, 8 regiões, tipologia PNDR III, flag `prioritario_fno`, incentivos estaduais e integração inicial com IBGE e radar de oportunidades). Contudo, a ausência total de representação espacial, o uso de `vocacao_principal` em texto livre e a presença de apenas 4 cards de KPI genéricos impedem que gestores públicos e analistas de bancos de fomento respondam perguntas decisórias básicas de priorização territorial.

Os testes empíricos realizados nesta revisão comprovam que a [API de Malhas Geográficas do IBGE v3](https://servicodados.ibge.gov.br/api/docs/malhas?versao=3) entrega os 139 polígonos municipais do Tocantins (UF `17`) em **39,9 KB (gzip)** no formato TopoJSON (`qualidade=intermediaria`) ou **125,5 KB (gzip)** em GeoJSON (`qualidade=intermediaria`, 20.715 vértices), viabilizando um mapa interativo **MapLibre GL JS** 100% self-hosted, sem API key paga, compatível com CSP estático e custo adicional de infraestrutura igual a zero.

---

## 1. Revisão Sistemática da Página Atual (`div#tab-cidades`)

### 1.1 Diagnóstico Estrutural por Dimensão

| Dimensão | Estado Atual Observado / Verificado no Contexto | Impacto na Leitura Territorial |
| :--- | :--- | :--- |
| **Hierarquia de informação** | Topo com 4 KPI cards genéricos seguidos por filtros e listagem tabular/cards dos 139 municípios e painel de detalhe/oportunidades (`/territorial/municipalities`, `/{name}`, `/opportunities`). Não há ancoragem geográfica primária (mapa) que organize a visão macro → meso (8 regiões) → micro (município). | O usuário entra em modo de "busca por nome" em vez de "leitura espacial". Padrões de concentração regional (ex.: Bico do Papagaio vs. Sudeste vs. eixo BR-153) ficam invisíveis. |
| **Densidade e agregação** | 139 municípios exibidos como registros planos; `vocacao_principal` armazenado como texto livre não normalizado. | Impossibilita filtros por faceta produtiva (ex.: todos os municípios com vocação em piscicultura ou grãos) e impede agregação quantitativa por cadeia produtiva. |
| **Estados vazios (Empty states)** | Endpoints de radar (`/opportunities`, `/municipalities/{name}/opportunities`) dependem de fontes externas heterogêneas (Siga Brasil, Transferegov, DOE-TO, FNO 2026, FAPTO). Não há diferenciação visual explícita entre *"município sem oportunidade captada no ciclo"* e *"fonte externa indisponível/timeout"*. | Risco alto de falso negativo: o gestor interpreta ausência de registro ou falha de coleta como inexistência de recurso ou elegibilidade. |
| **Comportamento Mobile (375px)** | Auditoria prévia da plataforma (`2026-11-18`) já registrou overflow horizontal na barra de abas. Em 375px, 4 cards de KPI empilhados em 1–2 colunas + controles de busca/filtro consomem praticamente toda a primeira dobra (*above the fold*), empurrando a lista de municípios para baixo e gerando rolagem excessiva para comparar dois municípios. | Experiência degradada para prefeitos, secretários municipais e técnicos de campo que consultam o observatório no celular durante reuniões ou visitas técnicas. |
| **Acoplamento de execução** | Existe endpoint `/planos-acao/{id}/execucao`, porém sem leitura consolidada de gargalos de execução (ex.: impedimento técnico LC 210/2024 ou obras paralisadas) no nível municipal. | A tela mostra "intenção/oferta" de recurso, mas não o risco de execução efetiva no território. |

### 1.2 O que um Gestor Público ou Banco de Fomento NÃO Consegue Responder Hoje

Ao abrir `div#tab-cidades` hoje, um secretário estadual (SEPLAN/SEIC), prefeito ou analista de fomento (BASA, BNDES, CAIXA) **não consegue responder diretamente**:

1. **Onde estão os "desertos de captação"?** Quais municípios marcados como `prioritario_fno = true` ou de baixa renda/baixo dinamismo na PNDR III têm **zero** oportunidades ativas ou emendas registradas no radar?
2. **Qual é a distribuição espacial das 8 regiões do Tocantins?** Como os recursos mapeados e os incentivos estaduais (`PROSPERAR`/`PROINDÚSTRIA`) se concentram geograficamente em torno de Palmas, Araguaína e Gurupi versus municípios periféricos?
3. **Quais municípios vizinhos compartilham a mesma vocação produtiva?** Sem mapa nem taxonomia controlada em `vocacao_principal`, não é possível visualizar corredores produtivos (ex.: grãos no eixo Porto Nacional–Pedro Afonso–Campos Lindos ou piscicultura em Almas–Gurupi–Lagoa da Confusão) para estruturar projetos integrados ou consórcios.
4. **O que está elegível vs. o que já foi contratado?** Não há contraste entre a elegibilidade teórica (PNDR/FNO) e o volume de crédito rural ou transferências federais efetivamente desembolsados no município.
5. **Qual o ticket médio e a dispersão das emendas por município?** Os 4 KPIs genéricos não isolam o volume financeiro de emendas/transferências do número bruto de editais ou linhas de crédito.
6. **Os dados exibidos estão atualizados ou degradados?** Não existe carimbo de frescor (*freshness badge*) por fonte externa (IBGE, Siga Brasil, Transferegov, DOE-TO, FAPTO/FAPT-TO).

---

## 2. Benchmark — 10 Referências Reais e Atuais de Leitura Territorial

Todas as 10 referências abaixo foram verificadas em **23/11/2026** com retorno **HTTP 200**.

| # | Plataforma / Referência | URL Oficial (HTTP 200) | Padrão de Leitura que Vale Copiar | Por que se Aplica ao Tocantins |
| :-: | :--- | :--- | :--- | :--- |
| 1 | **ArcGIS Hub** | [hub.arcgis.com](https://hub.arcgis.com/) | Cards de KPI dinâmicos sincronizados com os filtros ativos; foco em dados abertos baixáveis (GeoJSON/CSV) diretamente do painel. | Permite ao gestor filtrar por 1 das 8 regiões ou por PNDR III e ver os KPIs recalcularem em tempo real, além de exportar a lista filtrada. |
| 2 | **kepler.gl** | [kepler.gl](https://kepler.gl/) | Gaveta lateral colapsável de camadas (toggle independente), paletas perceptualmente uniformes por indicador e tooltip rico em hover. | Evita poluição visual: o usuário liga/desliga camadas (PNDR, FNO, Oportunidades, Incentivos) sem recarregar a página. |
| 3 | **deck.gl + MapLibre GL JS** | [deck.gl](https://deck.gl/) / [maplibre.org](https://maplibre.org/maplibre-gl-js/docs/) | Arquitetura WebGL open-source para camadas coropléticas + círculos proporcionais (sobreposição de polígono + centroide com valor financeiro). | Permite combinar **cor do polígono** (ex.: tipologia PNDR III) com **círculo proporcional no centroide** (ex.: volume de oportunidades/emendas) em 60fps. |
| 4 | **Painel de Obras Paralisadas — TCU** | [paineis.tcu.gov.br/ObrasParalisadas](https://paineis.tcu.gov.br/ObrasParalisadas) | Drill-down rigoroso UF → Município → Lista de objetos; semáforo claro de criticidade e KPI financeiro + contagem física lado a lado. | Referência direta para o gestor público acompanhar execução (`/planos-acao/{id}/execucao`) e identificar gargalos municipais de obra/convênio. |
| 5 | **Transferegov.br (Obrasgov / Transferências Especiais)** | [gov.br/transferegov](https://www.gov.br/transferegov/pt-br) | Visão por ente recebedor vinculada a plano de ação, situação de execução e impedimentos técnicos. | O radar já consome Transferegov; espelhar o status do plano de ação no drawer municipal reduz ruído entre "emenda indicada" e "recurso apto". |
| 6 | **Siga Brasil Emendas — Senado Federal** | [www12.senado.leg.br/orcamento/sigabrasil](https://www12.senado.leg.br/orcamento/sigabrasil) | Separação explícita entre *autorizado*, *empenhado* e *pago*, com recorte de regionalização (Governo Municipal vs. Estadual) e tipo (RP6/RP7/RP8). | Evita distorção nos KPIs de emendas do Tocantins, onde valor autorizado difere significativamente do efetivamente pago. |
| 7 | **Painel das Emendas — Tesouro Transparente** | [tesourotransparente.gov.br](https://www.tesourotransparente.gov.br/consultas/painel-das-emendas-parlamentares-individuais-e-de-bancada) | Enquadramento fiscal limpo por ente federativo com comparação direta entre individuais e de bancada. | Útil para cruzar emendas de bancada estadual (projetos estruturantes) vs. emendas individuais pulverizadas nos 139 municípios. |
| 8 | **IBGE Cidades@ — Panorama Tocantins** | [cidades.ibge.gov.br/brasil/to/panorama](https://cidades.ibge.gov.br/brasil/to/panorama) | Ficha municipal padronizada por `codigo_ibge` exibindo valor absoluto + posição relativa (ranking no estado e na região). | A plataforma já usa IBGE (`ibge_snapshot`); mostrar *"3º de 139 no TO"* ou *"1º na região X"* dá contexto imediato ao número bruto. |
| 9 | **MapBiomas Brasil** | [brasil.mapbiomas.org](https://brasil.mapbiomas.org/) | Cruzamento multicamada por recorte municipal (agricultura, pastagem, vegetação nativa, água, fogo) com legenda limpa e download de estatísticas municipais. | Tocantins é fronteira Cerrado–Amazônia (MATOPIBA); cruzar uso do solo/pastagem/agricultura valida objetivamente a `vocacao_principal` do município. |
| 10 | **Matriz de Dados do Crédito Rural (MDCR/SICOR) — Banco Central** | [bcb.gov.br/estabilidadefinanceira/micrrural](https://www.bcb.gov.br/estabilidadefinanceira/micrrural) ([API OData](https://dadosabertos.bcb.gov.br/dataset/matrizdadoscreditorural)) | Dados abertos por município, programa (Pronaf, Pronamp, FNO), finalidade (custeio/investimento) e produto via API OData JSON. | Permite ao analista de fomento comparar *potencial territorial* com *crédito rural efetivamente contratado* por município tocantinense. |

*Referência complementar verificada (HTTP 200):* [Atlas do Desenvolvimento Humano no Brasil](https://www.atlasbrasil.org.br/acervo/atlas) — referência para legendas coropléticas em classes/quantis com contraste acessível (WCAG) e leitura rápida de desigualdade intermunicipal.

---

## 3. Proposta de Mapa — Arquitetura Baseada em Evidência

### 3.1 Escolha da Biblioteca: MapLibre GL JS (Self-Hosted)

A decisão arquitetural recai sobre **[MapLibre GL JS](https://maplibre.org/maplibre-gl-js/docs/)** (licença BSD-3-Clause, gratuita e open-source, sem API key) em detrimento de alternativas:

| Critério | MapLibre GL JS (Recomendado) | Leaflet (Canvas/SVG) | OpenLayers |
| :--- | :--- | :--- | :--- |
| **Custo / API Key** | R$ 0, sem API key | R$ 0, sem API key | R$ 0, sem API key |
| **Renderização (139 polígonos + camadas)** | WebGL nativo (60fps), `feature-state` em O(1) para recolorir sem re-parsear geometria | DOM/SVG ou Canvas 2D; re-estilização de polígonos e rótulos menos fluida em mobile | Canvas/WebGL robusto, porém bundle maior e API mais verbosa para estilização data-driven |
| **Compatibilidade CSP estático** | Documentada oficialmente: `worker-src 'self'`, `img-src data: blob: 'self'`, com suporte explícito a worker self-hosted (`setWorkerUrl`) e Trusted Types ([Docs MapLibre](https://maplibre.org/maplibre-gl-js/docs/)) | Alta (sem Web Worker), mas sem suporte nativo a estilos vetoriais PMTiles | Alta, mas maior complexidade de bundle |
| **Evolução futura (camadas 3D/heatmap/deck.gl)** | Integração nativa com `@deck.gl/maplibre` ([Docs deck.gl](https://deck.gl/docs/developer-guide/base-maps/using-with-maplibre)) e suporte nativo a PMTiles | Limitada | Intermediária |

**Configuração CSP recomendada (estática, zero `unsafe-eval`, zero CDN externa):**
- Servir `maplibre-gl.js`, `maplibre-gl.css` e `maplibre-gl-csp-worker.js` a partir do próprio origin (`/static/vendor/maplibre/`).
- Definir `maplibregl.setWorkerUrl('/static/vendor/maplibre/maplibre-gl-csp-worker.js')` antes de instanciar o mapa.
- Diretivas CSP mínimas necessárias (conforme [documentação oficial MapLibre GL JS](https://maplibre.org/maplibre-gl-js/docs/)):
  - `script-src 'self'`
  - `worker-src 'self'` (sem necessidade de `blob:` ao usar `maplibre-gl-csp-worker.js` no mesmo origin)
  - `img-src 'self' data: blob:`
  - `connect-src 'self'` (no modo coroplético puro ou com PMTiles self-hosted)

### 3.2 Estratégia de Tiles / Basemap (Sem API Key Paga e Sem Violação de Política OSM)

A [Tile Usage Policy da OpenStreetMap Foundation](https://operations.osmfoundation.org/policies/tiles/) (verificada HTTP 200) restringe expressamente o uso direto de `tile.openstreetmap.org` por aplicações de produção sem infraestrutura própria. Portanto, recomenda-se uma **estratégia em duas etapas**:

1. **Fase 1 (MVP imediato — Custo R$ 0, CSP 100% `'self'`):** **Mapa Coroplético Vetorial Puro** no MapLibre GL JS com `style` JSON local mínimo (fundo neutro claro/escuro compatível com o tema da plataforma + camada `fill` e `line` dos 139 municípios do Tocantins + camada `symbol` com rótulos das cidades-polo e rodovias/rios opcionais extraídos de base oficial IBGE). Para leitura de indicadores municipais, mapas coropléticos sem ruído de ruas urbanas aumentam a legibilidade e eliminam 100% da dependência de provedores externos de tiles.
2. **Fase 2 (Opcional — Basemap contextual self-hosted):** Se o usuário precisar de zoom urbano/rodoviário (ex.: localizar BR-153, TO-050, Ferrovia Norte-Sul), gerar um arquivo estático **PMTiles** recortado exclusivamente para o bounding box do Tocantins (tipicamente < 35 MB) a partir de dados OSM/Protomaps e servi-lo via Nginx/Dokploy com `HTTP Range Requests` e protocolo `pmtiles://` no MapLibre GL JS — custo R$ 0, zero API key, zero servidor de tiles dedicado.

### 3.3 Fonte Oficial de Malhas e Centroides via `codigo_ibge` (Medição Empírica)

**Regra estrita:** nenhuma coordenada ou polígono deve ser digitado manualmente ou sintetizado. Toda geometria deve originar-se da **[API de Malhas Geográficas do IBGE v3](https://servicodados.ibge.gov.br/api/docs/malhas?versao=3)** e da **[API de Localidades v1](https://servicodados.ibge.gov.br/api/docs/localidades)**, complementadas pela **[Malha Municipal Oficial do IBGE](https://www.ibge.gov.br/geociencias/organizacao-do-territorio/malhas-territoriais/15774-malhas.html)**.

A tabela abaixo apresenta a **medição empírica real** executada em **23/11/2026** contra os endpoints oficiais do IBGE para a UF `17` (Tocantins):

| Endpoint Oficial IBGE (UF 17 — Tocantins) | Status HTTP | Payload Gzip (Rede) | Payload Bruto | Estrutura Verificada |
| :--- | :-: | :-: | :-: | :--- |
| `.../v1/localidades/estados/17/municipios` | **200** | **2,5 KB** | 59,5 KB | **139 municípios** (`id` = `codigo_ibge` 7 dígitos) |
| `.../v3/malhas/estados/17?formato=application/vnd.geo+json&intrarregiao=municipio&qualidade=minima` | **200** | **30,1 KB** | 118,5 KB | **139 features**, 4.974 vértices (`properties.codarea`) |
| `.../v3/malhas/estados/17?formato=application/vnd.geo+json&intrarregiao=municipio&qualidade=intermediaria` | **200** | **125,5 KB** | 445,7 KB | **139 features**, 20.715 vértices (`properties.codarea`) |
| `.../v3/malhas/estados/17?formato=application/json&intrarregiao=municipio&qualidade=minima` *(TopoJSON)* | **200** | **12,9 KB** | 41,5 KB | Objeto `UF17MU`, 409 arcos compartilhados |
| `.../v3/malhas/estados/17?formato=application/json&intrarregiao=municipio&qualidade=intermediaria` *(TopoJSON)* | **200** | **39,9 KB** | 118,2 KB | Objeto `UF17MU`, 409 arcos compartilhados |

**Centroides oficiais (sem invenção de coordenadas):**
- Durante o job de enriquecimento geográfico (`geo-enrichment`), ler o GeoJSON oficial do IBGE (`qualidade=intermediaria`) e calcular deterministicamente para cada `codarea` (`codigo_ibge`): `bbox` (para `fitBounds` ao clicar no município ou filtrar uma região) e `label_point` via `shapely.geometry.shape(geom).representative_point()` (que garante ponto **estritamente interno** ao polígono, evitando rótulos fora de municípios com formato alongado ou côncavo) — registrando no metadado do arquivo a URL e data da extração IBGE.

### 3.4 Estratégia de Performance para 139 Polígonos

1. **Zero chamada live ao IBGE no carregamento do navegador:** baixar a malha `qualidade=intermediaria` em pipeline offline/agendado (anual, alinhado à malha IBGE) e servir como ativo estático versionado com `Cache-Control: public, max-age=31536000, immutable` e compressão Brotli/Gzip (~39,9 KB em TopoJSON ou ~125,5 KB em GeoJSON).
2. **Join em memória via `promoteId: 'codarea'` + `setFeatureState`:** o mapa baixa a geometria **uma única vez**; ao trocar a camada ativa (PNDR III, Prioritário FNO, Região, Densidade de Oportunidades) ou aplicar filtros, apenas o estado numérico/categórico de 139 chaves é atualizado em < 5 ms.
3. **Polígonos + Círculos Proporcionais desacoplados:** usar um segundo source leve (~8 KB) com os 139 `representative_point` para renderizar bolhas proporcionais (ex.: valor em R$ de emendas ou nº de oportunidades) sem duplicar geometria pesada.
4. **Proteção mobile (375px):** iniciar o mapa com altura responsiva (`42vh`, mínimo `260px`, máximo `380px`), `scrollZoom` desabilitado por padrão no touch (ativado por pinça de dois dedos) para não aprisionar a rolagem vertical da página, e bottom-sheet ao tocar em um município.

### 3.5 Camadas de Dados: Disponíveis HOJE vs. Faltantes

| Camada no Mapa | Disponibilidade | Fonte / Campo | Tipo Visual Recomendado |
| :--- | :--- | :--- | :--- |
| **Regiões do Tocantins (8 regiões)** | **Disponível HOJE** | `src/territorial.py` → `regiao` | Coroplético categórico (8 tons distintos) + borda regional agregada |
| **Tipologia PNDR III** | **Disponível HOJE** | `src/territorial.py` → `tipologia_pndr` ([Portaria MIDR nº 3.934/2025](https://www.gov.br/mdr/pt-br/assuntos/desenvolvimento-regional/politica-nacional-de-desenvolvimento-regional/tipologia-referencial-da-pndr/DOU_PORT_3934_E_RESOLUCAO.pdf)) | Coroplético ordinal (Alta/Média/Baixa renda × dinamismo) |
| **Prioritário FNO** | **Disponível HOJE** | `src/territorial.py` → `prioritario_fno` | Coroplético binário / hachura sobreposta |
| **Incentivos Estaduais (PROSPERAR/PROINDÚSTRIA)** | **Disponível HOJE** | `src/territorial.py` → `incentivos_estaduais` + DOE-TO | Coroplético / marcador de presença ativa |
| **Oportunidades e Emendas no Radar** | **Disponível HOJE** | `/territorial/opportunities` + `/municipalities/{name}/opportunities` | Círculos proporcionais nos centroides (contagem e R$ quando houver) |
| **Indicadores IBGE (População/PIB/etc.)** | **Disponível HOJE** | `ibge_snapshot` | Coroplético quantitativo (classes/quantis) + tooltip |
| **Geometria e Centroides IBGE** | **Falta (Bloco 1)** | IBGE Malhas v3 (`UF 17`) | Base obrigatória para renderizar qualquer camada acima |
| **Vocação Produtiva Estruturada** | **Falta (Bloco 2)** | Normalização de `vocacao_principal` em tags controladas | Filtro por faceta + destaque espacial de arranjos produtivos |
| **Crédito Rural Contratado (Realizado)** | **Falta (Fase 2)** | [BCB MDCR/SICOR API OData](https://dadosabertos.bcb.gov.br/dataset/matrizdadoscreditorural) | Coroplético R$/município (Pronaf, Pronamp, FNO) vs. elegibilidade |
| **Obras Federais / Paralisadas** | **Falta (Fase 2)** | [Transferegov / Obrasgov](https://www.gov.br/transferegov/pt-br) e [TCU Obras](https://paineis.tcu.gov.br/ObrasParalisadas) | Pontos/badges de alerta de execução por município |

### 3.6 Estimativa de Custo e Complexidade

| Componente | Custo Recorrente de Infraestrutura | Complexidade Técnica | Esforço Estimado |
| :--- | :--- | :--- | :--- |
| ETL Malha IBGE v3 + Centroides (`to_municipios.geojson`) | **R$ 0** (arquivo estático ~125 KB no repo/Nginx) | Baixa | 0,5 dia |
| Bundle MapLibre GL JS self-hosted + ajuste CSP + componente mapa | **R$ 0** (licença BSD-3-Clause) | Média | 2–3 dias |
| Sincronização Mapa ↔ Filtros ↔ KPIs ↔ Drawer Municipal | **R$ 0** | Média | 1,5–2 dias |
| PMTiles Basemap TO self-hosted *(opcional, Fase 2)* | **R$ 0** (~35 MB estático no Dokploy/Nginx) | Média | 1 dia |

---

## 4. KPIs Realistas — Crítica dos 4 Cards Atuais e Nova Proposta

### 4.1 Crítica aos 4 Cards Genéricos Atuais

1. **Baixa acionabilidade decisória:** contagens estáticas totais (ex.: *"139 municípios"*, *"8 regiões"*) não mudam nem orientam decisão após o primeiro segundo de uso.
2. **Ausência de denominador e taxa de cobertura:** exibir *"X oportunidades"* sem informar *quantos dos 139 municípios (ou dos municípios filtrados)* estão cobertos mascara concentração extrema em 3–5 polos.
3. **Mistura de grandezas incompatíveis:** somar linhas de crédito abertas (ex.: FNO estadual) com emendas individuais municipalizadas infla artificialmente a percepção de recurso disponível em municípios pequenos.
4. **Silêncio sobre ausência de dado financeiro:** quando emendas ou convênios não têm valor monetário preenchido ou a fonte falha, cards genéricos frequentemente mostram `R$ 0` (induzindo erro) em vez de explicitar a base de cálculo (`n` municípios com dado válido).

### 4.2 Novo Conjunto de 6 KPIs Ancorados Exclusivamente em Dados Reais/Oficiais

Todos os KPIs abaixo **recalculam dinamicamente** conforme o recorte ativo (Estado inteiro, Região, Tipologia PNDR, Prioritário FNO ou Vocação) e exibem sempre o denominador:

| # | KPI Proposto | Fórmula / Regra de Cálculo | Origem dos Dados | Comportamento em Estado Vazio | Pergunta que Responde |
| :-: | :--- | :--- | :--- | :--- | :--- |
| 1 | **Municípios no Recorte e Cobertura de Radar** | `N_filtrados / 139` + `% com ≥ 1 oportunidade ativa` (`N_com_oport / N_filtrados`) | `src/territorial.py` + `/territorial/municipalities` + `/opportunities` | `0 de N (0%)` com destaque de *"deserto de captação"* | Qual fatia do território selecionado tem oportunidades mapeadas? |
| 2 | **Prioritários FNO no Recorte** | `count(prioritario_fno == True) / N_filtrados` (`%`) | `src/territorial.py` (`prioritario_fno`) | `0 / N (0%)` | Quanto do recorte possui prioridade constitucional no FNO? |
| 3 | **Distribuição PNDR III (Alta Prioridade)** | `% em Baixa Renda ou Estagnado/Baixo Dinamismo` + mini-barra por classe PNDR | `src/territorial.py` (`tipologia_pndr`, [Portaria MIDR 3.934/2025](https://www.gov.br/mdr/pt-br/assuntos/desenvolvimento-regional/politica-nacional-de-desenvolvimento-regional/tipologia-referencial-da-pndr/DOU_PORT_3934_E_RESOLUCAO.pdf)) | `N/D` se campo ausente | Onde estão os municípios estruturalmente mais carentes de fomento? |
| 4 | **Média de Oportunidades por Município Coberto** | `total_oportunidades_municipalizadas / N_com_oport` (separando *programas estaduais/federais* de *oportunidades municipalizadas*) | `/territorial/opportunities` | `—` (sem oportunidades no recorte) | Os recursos estão pulverizados ou concentrados em poucos municípios? |
| 5 | **Ticket Médio de Emendas (Siga Brasil / Transferegov)** | `sum(valor_emendas_validas) / count(emendas_com_valor)` + badge `empenhado` vs. `autorizado` | Radar Siga Brasil + Transferegov (`/opportunities`) | `Sem emendas com valor no recorte` (nunca `R$ 0,00` enganoso) | Qual o porte médio das emendas captadas por município? |
| 6 | **Incentivos Estaduais Ativos / Vocação Dominante** | `count(incentivos_estaduais) / N_filtrados` + top 1 tag de vocação no recorte (após normalização) | `src/territorial.py` (`incentivos_estaduais`, `vocacao_tags`) + DOE-TO | `Vocação não categorizada` até conclusão do Bloco 2 | Onde há atração industrial ativa e qual cadeia lidera o recorte? |

*Evolução Fase 2 (após integração BCB/SICOR):* adicionar o indicador comparativo **Crédito Rural Contratado (BCB/SICOR — R$/município)** no painel lateral para cruzar oferta de fomento com contratação real.

---

## 5. Expansão de Programas e Financiamentos (2025–2026) Aplicáveis ao Tocantins

### 5.1 Taxonomia Proposta para Normalizar `vocacao_principal`

Para conectar programas de fomento automaticamente aos municípios sem depender de texto livre, propõe-se adicionar o campo estruturado `vocacao_tags: list[str]` (mantendo `vocacao_principal` como texto descritivo para leitura humana), com 10 tags controladas:

1. `graos_soja_milho` (Grãos e fibras — eixo MATOPIBA)
2. `pecuaria_corte_leite` (Pecuária bovina de corte, leite e avicultura)
3. `piscicultura_pesca` (Aquicultura — tambaqui/peixes nativos — e pesca)
4. `agroindustria_alimentos` (Frigoríficos, laticínios, beneficiamento de grãos/frutas)
5. `irrigacao_fruticultura` (Polos irrigados — ex.: Formoso do Araguaia, Lagoa da Confusão — e fruticultura)
6. `silvicultura_bioeconomia` (Florestas plantadas, extrativismo sustentável, iLPF, bioeconomia amazônica/cerrado)
7. `energia_solar_renovavel` (GD fotovoltaica, biomassa, bioenergia)
8. `logistica_armazenagem` (Silos, armazéns, terminais intermodais, transporte rodoviário/ferroviário/portuário)
9. `turismo_ecoturismo` (Jalapão, Cantão, Serras Gerais, Ilha do Bananal, praias fluviais)
10. `industria_servicos_urbanos` (Manufatura urbana, comércio, serviços, inovação e gestão pública municipal)

### 5.2 Matriz de Programas 2025–2026 (Com Auditoria de Status HTTP)

> **Convenção de transparência:** URLs testadas em 23/11/2026 constam com seu status HTTP exato. Itens cujo portal oficial retornou HTTP 503/WAF, redirecionamento ou timeout no ambiente de teste estão explicitamente sinalizados, e tetos/orçamentos não verificáveis em documento oficial HTTP 200 estão marcados como **`[NÃO CONFIRMADO EM FONTE OFICIAL HTTP 200]`**.

| Programa / Instrumento | Esfera / Operador | Fonte Oficial Verificada (Status HTTP em 23/11/2026) | Público-Alvo | Orçamento / Teto Público (2025–2026) | Conexão com `vocacao_tags` |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **FNO — Fundo Constitucional de Financiamento do Norte** *(Amazônia Rural, Empresarial, Empresarial Verde, Biodiversidade, Pronaf, Infraestrutura)* | Federal / **Banco da Amazônia (BASA)** e **SUDAM/MIDR** | [MIDR — FNO 2026](https://www.gov.br/mdr/pt-br/noticias/fno-destina-r-2-1-bilhoes-para-agricultura-familiar) **(HTTP 200)**; [SUDAM — FNO](https://www.gov.br/sudam/pt-br/fno/) **(HTTP 200)**; [MIDR — Programação FNO 2025 PDF](https://www.gov.br/mdr/pt-br/assuntos/fundos-regionais-e-incentivos-fiscais/fundos-constitucionais-de-financiamento-fno-fne-e-fco/fundo-constitucional-de-financiamento-do-norte-fno/Programao_Financeira_FNO_2025_24_V2.pdf) **(HTTP 200)**. *Obs.: `bancoamazonia.com.br` e o PDF FNO 2026 retornaram HTTP 503 / erro de rede no teste.* | Produtores rurais (mini, pequeno, médio, grande), agricultores familiares (Pronaf), MEIs, MPEs, médias/grandes empresas e cooperativas da Região Norte (139 municípios do TO). | **R$ 2,1 bilhões** confirmados para agricultura familiar no FNO 2026 ([MIDR](https://www.gov.br/mdr/pt-br/noticias/fno-destina-r-2-1-bilhoes-para-agricultura-familiar)). Programação total FNO 2026 reportada na imprensa em R$ 17,2 bi, porém o valor total oficial, a cota específica do TO e os tetos 2026 por sublinha (custeio, investimento, comercialização, industrial, florestal, pesca, irrigação) estão **`[NÃO CONFIRMADO EM FONTE OFICIAL HTTP 200]`** (pendente acesso direto ao PDF BASA). | `graos_soja_milho`, `pecuaria_corte_leite`, `piscicultura_pesca`, `agroindustria_alimentos`, `irrigacao_fruticultura`, `silvicultura_bioeconomia`, `energia_solar_renovavel`, `logistica_armazenagem`, `turismo_ecoturismo`, `industria_servicos_urbanos` |
| **FDA (Fundo de Desenvolvimento da Amazônia) e Incentivos Fiscais SUDAM** | Federal / **SUDAM** (operado por BASA/BB/CEF) | [SUDAM — FDA](https://www.gov.br/sudam/pt-br/assuntos/fda) **(HTTP 200)**; [SUDAM — Incentivos Fiscais](https://www.gov.br/sudam/pt-br/incentivos-fiscais/) **(HTTP 200)** | PJs com projetos estruturantes/infraestrutura (FDA) e empresas tributadas pelo Lucro Real em setores prioritários na Amazônia Legal (Decreto 4.212/2002; Res. Condel/Sudam 136/2025). | Incentivo fiscal: **redução fixa de 75% do IRPJ** e reinvestimento de 30% do IRPJ (confirmado no Relatório de Gestão SUDAM 2025). Orçamento FDA 2026: **`[NÃO CONFIRMADO EM FONTE OFICIAL HTTP 200]`** (imprensa cita R$ 1,27 bi). | `agroindustria_alimentos`, `logistica_armazenagem`, `energia_solar_renovavel`, `industria_servicos_urbanos` |
| **Pronaf — Plano Safra da Agricultura Familiar (2025/2026 e 2026/2027)** | Federal / **MDA** (via BASA, BB, CEF, cooperativas) | [MDA — Plano Safra 2025/2026](https://www.gov.br/mda/pt-br/noticias/2025/06/plano-safra-2025-2026) **(HTTP 200)**; [MDA — Plano Safra 2026/2027](https://www.gov.br/mda/pt-br/noticias/2026/07/plano-safra-da-agricultura-familiar-2026-2027) **(HTTP 200)** | Agricultores familiares (CAF ativo), assentados da reforma agrária, pescadores artesanais, aquicultores, extrativistas e quilombolas. | **R$ 85,2 bilhões** previstos para operações do Pronaf na safra **2026/2027** ([MDA](https://www.gov.br/mda/pt-br/noticias/2026/07/plano-safra-da-agricultura-familiar-2026-2027)); juros de 3% a.a. mantidos em linhas selecionadas de Pronaf Investimento no ciclo 2025/2026 ([MDA 2025/26](https://www.gov.br/mda/pt-br/noticias/2025/06/plano-safra-2025-2026)). Tetos por sublinha 2026/27: verificar MCR/BCB. | `pecuaria_corte_leite`, `piscicultura_pesca`, `irrigacao_fruticultura`, `silvicultura_bioeconomia`, `agroindustria_alimentos` |
| **Pronamp e Linhas Empresariais do Plano Safra (Proirriga, RenovAgro, PCA, Moderfrota, Inovagro)** | Federal / **MAPA** (via BB, BASA, BNDES, bancos privados) | [MAPA — Plano Safra 2025/2026](https://www.gov.br/agricultura/pt-br/assuntos/noticias/2025/governo-federal-lanca-plano-safra-2025-2026-com-r-516-2-bilhoes-para-impulsionar-o-agro-brasileiro) **(HTTP 200)**; [MAPA — Plano Safra 2026/2027](https://www.gov.br/agricultura/pt-br/assuntos/politica-agricola/plano-safra/2026-2027) **(HTTP 200)**; [MAPA — Crédito + Inovador 2026/2027](https://www.gov.br/agricultura/pt-br/assuntos/politica-agricola/plano-safra/2026-2027/credito-inovador) **(HTTP 200)** | Médios produtores rurais (**Pronamp**) e demais produtores/cooperativas (**Proirriga** irrigação, **PCA** armazenagem, **RenovAgro** baixo carbono, **Moderfrota** máquinas). | Safra 2025/2026: **R$ 516,2 bilhões** ([MAPA](https://www.gov.br/agricultura/pt-br/assuntos/noticias/2025/governo-federal-lanca-plano-safra-2025-2026-com-r-516-2-bilhoes-para-impulsionar-o-agro-brasileiro)). Safra **2026/2027**: **R$ 525,1 bilhões** (R$ 384,9 bi custeio/comercialização; R$ 140,2 bi investimento), sendo **R$ 72,6 bilhões** para o **Pronamp** (custeio a **9% a.a.**) e investimentos de **8,5% a 12,5% a.a.** ([MAPA 2026/27](https://www.gov.br/agricultura/pt-br/assuntos/politica-agricola/plano-safra/2026-2027/credito-inovador)). | `graos_soja_milho`, `pecuaria_corte_leite`, `irrigacao_fruticultura` (**Proirriga**), `logistica_armazenagem` (**PCA**), `silvicultura_bioeconomia` (**RenovAgro**) |
| **FAPTO vs. FAPT-TO (Distinção Crítica no Tocantins)** | Estadual / **FAPTO** (fundação de apoio) e **FAPT-TO** (FAP estadual) | [FAPTO — Editais Vigentes](https://fapto.org.br/site/edital/vigentes) **(HTTP 200)**. *Obs.: `https://www.to.gov.br/fapt` (FAPT-TO) retornou **Timeout** na verificação automatizada.* | **FAPTO**: projetos de pesquisa/extensão, bolsistas e incubação/aceleração (INOVAFAPTO) ligados a UFT/Unitins/IFTO. **FAPT-TO**: pesquisadores, ICTs e startups do TO via editais estaduais e parcerias federais (Centelha III, Rede Amazônia Legal). | Editais de seleção contínua na FAPTO (ex.: Editais 051–054/2026 verificados). Orçamento anual 2026 e teto por projeto da FAPT-TO (ex.: Centelha III): **`[NÃO CONFIRMADO EM FONTE OFICIAL HTTP 200]`** devido ao timeout de `to.gov.br/fapt`. | `industria_servicos_urbanos`, `agroindustria_alimentos`, `silvicultura_bioeconomia`, `energia_solar_renovavel` |
| **FINEP (Inovacred, Tecnova, Centelha, Pró Amazônia Empreende, Mais Inovação)** | Federal / **FINEP** (direto e via agentes regionais/FAPs) | [Finep — Crédito Operado por Agentes](https://www.finep.gov.br/credito-operado-por-agentes) **(HTTP 200)**; [Finep — Não Reembolsável por Agentes](https://www.finep.gov.br/financiamento-nao-reembolsavel-operado-por-agentes) **(HTTP 200)** | Micro, pequenas, médias e grandes empresas; produtores rurais e cooperativas (Inovacred); startups e MPEs inovadoras (Tecnova, Centelha, Pró Amazônia Empreende). | **Crédito operado por agentes (Inovacred)**: até **R$ 30 milhões**, taxa até **TR + 5,560% a.a.** (empresas) ou até **TR + 7,120% a.a.**, prazo até **60 meses** e participação até **100%** (produtor rural e cooperativas) ([Finep](https://www.finep.gov.br/credito-operado-por-agentes)). Teto por edital não reembolsável (Tecnova/Centelha): varia por chamada estadual. | `agroindustria_alimentos`, `industria_servicos_urbanos`, `silvicultura_bioeconomia`, `energia_solar_renovavel` |
| **BNDES (Finame, Finem, Mais Inovação / Máquinas 4.0)** | Federal / **BNDES** (direto e rede credenciada: BASA, BB, CEF) | [Portal BNDES](https://www.bndes.gov.br/wps/portal/site/home) **(HTTP 200)**; condições de repasse Finame corroboradas via [Banco do Brasil — BNDES Finame](https://www.bb.com.br/site/pro-seu-negocio/credito/financiar-um-investimento/bndes-finame/). | **Finame**: empresas e entes públicos para aquisição de máquinas, equipamentos, sistemas industriais, caminhões/ônibus cadastrados no CFI. **Finem**: projetos de investimento de maior porte (indústria, infraestrutura, meio ambiente). | **Finame (via agente)**: financia até **100%** do bem CFI, capital de giro associado até **30%**, prazo até **60 meses** (carência até 6m), IOF 0%, taxa TLP/TMS + spread; linha Mais Mobilidade até R$ 50 mi ([BB/BNDES](https://www.bb.com.br/site/pro-seu-negocio/credito/financiar-um-investimento/bndes-finame/)). Tetos diretos 2026 do **BNDES Finem** por sublinha: **`[NÃO CONFIRMADO EM FONTE OFICIAL HTTP 200]`** (verificar fichas no portal BNDES). | `agroindustria_alimentos`, `logistica_armazenagem`, `industria_servicos_urbanos`, `energia_solar_renovavel`, `graos_soja_milho` |
| **CEF — Caixa Econômica Federal (FINISA e Crédito Municipal/Empresarial)** | Federal / **CAIXA** | `https://www.caixa.gov.br/poder-publico/modernizacao-gestao/finisa/Paginas/default.aspx` *(retornou **HTTP 302** no teste automatizado — verificar destino final no navegador).* | **FINISA**: Prefeituras Municipais e Governos Estaduais para investimentos em infraestrutura urbana, viária, mobilidade, energia e saneamento. | **Sem teto fixo único:** o limite contratável por município depende da Capacidade de Pagamento (**CAPAG/STN**) e dos limites da Lei de Responsabilidade Fiscal (LRF). Condições diferenciadas para municípios com Selo CAIXA Gestão Sustentável. | `logistica_armazenagem`, `industria_servicos_urbanos`, `turismo_ecoturismo` (infraestrutura municipal) |
| **Sistema S no Tocantins (SENAR-TO, SENAI-TO, SENAC-TO)** | Paraestatal / **FAET-SENAR**, **FIETO-SENAI**, **Fecomércio-SENAC** | [Sistema FAET/SENAR-TO](https://sistemafaetsenar.org.br/) **(HTTP 200)**; [Senar Play](https://ead.senar.org.br/) **(HTTP 200)**; [SENAI-TO](http://senai-to.com.br/) **(HTTP 200)**; [SENAC-TO](https://www.to.senac.br/) **(HTTP 200)** | **SENAR-TO**: produtores e trabalhadores rurais (cursos técnicos, capacitação, ATeG). **SENAI-TO**: indústrias e trabalhadores industriais (educação técnica e inovação). **SENAC-TO**: comércio, serviços e turismo (inclui PSG — Programa Senac de Gratuidade). | **Fomento não financeiro** (capacitação, assistência técnica e inovação). SENAC-TO confirmou **+500 vagas gratuitas** em nov–dez/2026 ([SENAC-TO](https://www.to.senac.br/)). Orçamentos anuais 2026 e cotas municipais de ATeG (SENAR-TO) e Brasil Mais Produtivo (SENAI-TO): **`[NÃO CONFIRMADO EM FONTE OFICIAL HTTP 200]`**. *(Nota de governança: usar Sistema S como oferta de capacitação/assistência, não como base de preços de mercado).* | **SENAR-TO**: `graos_soja_milho`, `pecuaria_corte_leite`, `piscicultura_pesca`, `irrigacao_fruticultura`; **SENAI-TO**: `agroindustria_alimentos`, `industria_servicos_urbanos`; **SENAC-TO**: `turismo_ecoturismo`, `industria_servicos_urbanos` |
| **PROSPERAR-TO (Lei nº 1.355/2002), PROINDÚSTRIA-TO (Lei nº 1.385/2003) e PROLOGÍSTICA (Lei nº 2.679/2012)** | Estadual / **Governo do Tocantins (SICS / SEFAZ / Conselho PROSPERAR)** | `https://www.to.gov.br/sics/incentivos-fiscais/6b9wypu38j6p` *(**Timeout** no teste)*; `https://www.al.to.leg.br/arquivo/23244` *(**Erro de conexão** no teste)*. | **PROINDÚSTRIA**: indústrias e agroindústrias instaladas no TO. **PROSPERAR**: empreendimentos turísticos e de desenvolvimento. **PROLOGÍSTICA**: empresas de logística, distribuição, transporte aéreo e instalações portuárias nos rios Tocantins e Araguaia. | Benefícios fiscais de ICMS (isenção em ativo fixo/insumos/energia e crédito fiscal presumido — ex.: 75% no Prologística) mediante carta-consulta aprovada pelo Conselho Deliberativo do PROSPERAR. Valores consolidados de renúncia fiscal 2026 e alterações normativas recentes: **`[NÃO CONFIRMADO EM FONTE OFICIAL HTTP 200]`** (validar localmente nos portais `to.gov.br` e DOE-TO). | `agroindustria_alimentos`, `industria_servicos_urbanos` (**PROINDÚSTRIA**); `turismo_ecoturismo` (**PROSPERAR**); `logistica_armazenagem` (**PROLOGÍSTICA**) |
| **Emendas Parlamentares (RP6, RP7, RP8) e Transferências Especiais ("Emendas Pix")** | Federal / **Congresso Nacional, MGI (Transferegov) e Tesouro** | [Transferegov.br](https://www.gov.br/transferegov/pt-br) **(HTTP 200)**; [Siga Brasil](https://www12.senado.leg.br/orcamento/sigabrasil) **(HTTP 200)**; [Nota Informativa Senado — Decisões STF (ADPF 854, 05/11/2026)](https://www12.senado.leg.br/orcamento/documentos/estudos/tipos-de-estudos/notas-tecnicas-e-informativos/ni_decisoes_stf_emendas.pdf) **(HTTP 200)** | Prefeituras Municipais (139 municípios do TO), Governo do Estado do Tocantins e OSCs (observadas regras de chamamento/rastreabilidade). | **Regras vigentes 2025–2026 (LC 210/2024 + STF ADPF 854)**: execução condicionada a **plano de trabalho prévio aprovado**, conta específica no Transferegov, rastreabilidade ponta a ponta e registro prévio no Obrasgov.br para obras; decisões estendidas a Estados e Municípios ([Senado Federal, 11/2026](https://www12.senado.leg.br/orcamento/documentos/estudos/tipos-de-estudos/notas-tecnicas-e-informativos/ni_decisoes_stf_emendas.pdf)). Teto individual 2027 depende da LOA 2027. | Transversal a todas as `vocacao_tags` (infraestrutura municipal, saúde, educação, estradas vicinais, máquinas, obras estruturantes). |

---

## 6. Recomendação de Implementação Fatiada (Tarefas de FILA)

Para manter entregas incrementais, testáveis e reversíveis (sem big-bang em `src/static_index.html` ou `src/territorial.py`), recomenda-se fatiar a evolução em **6 tarefas de fila** sequenciadas:

| ID da Fila | Bloco / Escopo | Dependências | Entregáveis Técnicos e Critérios de Aceite | Riscos e Mitigação |
| :--- | :--- | :--- | :--- | :--- |
| **FILA-GEO-01** | **Enriquecimento Geográfico Oficial (IBGE)** | Nenhuma | Script ETL em `scripts/` consumindo IBGE Malhas v3 (`UF 17`, `qualidade=intermediaria`) e gerando ativo estático versionado (`to_municipios.geojson` + `to_centroides.json` via `representative_point()`). Teste automatizado validando exatamente **139 `codigo_ibge`** com 100% de match contra `src/territorial.py`. | **Risco:** instabilidade momentânea da API IBGE em runtime. **Mitigação:** artefato estático versionado no build, zero dependência live no carregamento. |
| **FILA-TAX-02** | **Normalização de `vocacao_principal` → `vocacao_tags`** | Nenhuma *(paralelizável com FILA-GEO-01)* | Adicionar `vocacao_tags: list[str]` (taxonomia fechada de 10 tags) em `src/territorial.py`, mantendo `vocacao_principal` original para retrocompatibilidade. Expor filtro `?vocacao_tag=` em `/territorial/municipalities`. Teste garantindo 100% dos 139 municípios com ≥ 1 tag válida. | **Risco:** regressão em consumidores existentes da API. **Mitigação:** campo estritamente aditivo; schema existente preservado. |
| **FILA-MAP-03** | **Camada de Mapa Self-Hosted (MapLibre GL JS)** | `FILA-GEO-01` | Vendorizar MapLibre GL JS + `maplibre-gl-csp-worker.js` no origin; configurar `setWorkerUrl` sem violar CSP; implementar seletor de camadas (Região, PNDR III, Prioritário FNO, Oportunidades) com `feature-state`, tooltip e clique abrindo detalhe municipal + `fitBounds`. | **Risco:** bloqueio por CSP (`worker-src`) ou travamento de scroll no mobile. **Mitigação:** teste E2E em viewport `375px` e auditoria de console zero violações CSP. |
| **FILA-KPI-04** | **Redesenho da Barra de KPIs + Estados Vazios + Freshness** | `FILA-TAX-02`, `FILA-MAP-03` | Substituir os 4 cards genéricos pelos **6 KPIs dinâmicos** sincronizados com os filtros e com a seleção no mapa; distinguir visualmente *"0 oportunidades"* de *"fonte indisponível"* com badge de data da última coleta por fonte. | **Risco:** confusão entre programas estaduais (aplicáveis a 139 municípios) e oportunidades municipalizadas. **Mitigação:** separar explicitamente contadores `municipalizados` vs. `estaduais/federais`. |
| **FILA-FOM-05** | **Expansão de Fontes de Fomento e Roteamento por Vocação** | `FILA-TAX-02` | Separar **FAPTO** de **FAPT-TO** no cadastro; adicionar tabela estática versionada + coletores para Plano Safra 2026/2027 (Pronaf/Pronamp/Proirriga), Finep (Inovacred/Centelha/Tecnova), BNDES Finame, CEF FINISA, SUDAM (FDA/IRPJ) e Sistema S (capacitação), roteados por `vocacao_tags`; integrar **BCB MDCR/SICOR (API OData)** como indicador de crédito rural realizado por município. | **Risco:** WAF/503 em `bancoamazonia.com.br` e timeouts em `to.gov.br` (confirmados nesta revisão). **Mitigação:** usar cache resiliente com fallback para fontes `gov.br` (MIDR/SUDAM/MAPA/MDA/BCB) e atualização manual assistida para PDFs bloqueados por WAF. |
| **FILA-MOB-06** | **Hardening Mobile (375px) e Ergonomia de Abas** | `FILA-MAP-03`, `FILA-KPI-04` | Corrigir overflow horizontal das abas, compactar KPIs em carrossel/grid 2×3 enxuto em 375px, transformar filtros em chips + drawer colapsável e garantir mapa com altura limitada (`42vh`) + bottom-sheet municipal. | **Risco:** degradação de densidade em desktop. **Mitigação:** breakpoints explícitos (`< 768px` mobile stack/drawer vs. `≥ 1024px` split-view mapa 60% + painel 40%). |

---

## 7. Registro de Pendências de Verificação (Auditoria de Fontes)

Conforme diretriz de evidência, os itens abaixo **não puderam ser confirmados diretamente via HTTP 200** no ambiente desta revisão e devem ser validados localmente (rede brasileira / navegador) antes de alimentar números fixos no código da `FILA-FOM-05`:

1. **Banco da Amazônia (`bancoamazonia.com.br` / `cdn.bancoamazonia.com.br`):** retornou `HTTP 503` / erro de conexão. Validar manualmente o PDF `Programacao_Financeira_FNO_2026` para confirmar o orçamento total FNO 2026, a cota estadual do Tocantins e os tetos/taxas específicos das sublinhas florestal, pesca/aquicultura e irrigação.
2. **Governo do Tocantins (`to.gov.br/fapt`, `to.gov.br/sics/...`) e Assembleia Legislativa (`al.to.leg.br`):** retornaram timeout/erro de conexão. Validar localmente editais vigentes da **FAPT-TO** (Centelha III, Tecnova, Rede Amazônia Legal) e textos consolidados/alterações recentes das Leis **1.355/2002 (PROSPERAR)**, **1.385/2003 (PROINDÚSTRIA)** e **2.679/2012 (PROLOGÍSTICA)**.
3. **CAIXA FINISA (`caixa.gov.br/.../finisa`):** retornou `HTTP 302`. Confirmar URL final ativa e condições vigentes do FINISA Verde / Selo Gestão Sustentável.
4. **BNDES Finem (linhas diretas 2026) e cotas estaduais do Sistema S (SENAR-TO ATeG / SENAI-TO Brasil Mais Produtivo):** confirmar tetos e chamadas estaduais vigentes no portal do BNDES e nas federações locais (FAET/FIETO).
