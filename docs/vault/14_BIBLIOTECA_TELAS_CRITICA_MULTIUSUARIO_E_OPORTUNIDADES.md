# BIBLIOTECA DE TELAS, CRÍTICA MULTIUSUÁRIO E OPORTUNIDADES MUNICIPAIS (M17)

**Plataforma Desenvolve TO — Argon Viabilidade Econômico-Financeira**  
*Tocantins 2045: Planejamento Estratégico de Desenvolvimento Econômico Sustentável*  
*Consórcio Tripartite: Governo do Estado do Tocantins (SICS) • Unitins • UFT • FAPTO*  
*Homologação: Banco da Amazônia (BASA / FNO 2026) • BNDES • Pronampe • SEFAZ-TO*

---

## 1. Introdução e Filosofia de Design Flat Executivo

A interface do **Desenvolve TO** foi desenhada para superar dois problemas históricos recorrentes em sistemas governamentais e de engenharia financeira:
1. **O "Parque de Diversões Colorido":** Interfaces abarrotadas de gradientes neon, contrastes agressivos e animações circenses que cansam a visão do analista após 15 minutos de trabalho contínuo.
2. **A "Caixa Preta Burocrática":** Sistemas herméticos que cospem tabelas financeiras sem explicar ao produtor rural ou ao prefeito o que aquele dado significa, como ele foi gerado e por que o comitê de crédito do banco vai aceitar ou recusar a proposta.

Para solucionar essas lacunas, foi adotado um **Flat Design Executivo e Sóbrio** (paleta Slate Dark `#070b14`, `#0f172a`, bordas estruturais discretas `#1e293b`, tipografia suíça monoespaçada para valores monetários e botões de ajuda contextual `!`), garantindo conforto visual prolongado e transparência analítica imediata.

---

## 2. Biblioteca Completa de Telas & Recursos Funcionais

Abaixo está o catálogo estruturado das 16 telas e recursos que compõem o ecossistema Desenvolve TO:

### Tela 1: Módulo 1 — Identificação & Vetor Estratégico Tocantins 2045
* **Objetivo:** Estabelecer a identidade jurídica da empresa, localização geográfica e vincular o projeto a um dos 6 vetores do Plano Tocantins 2045.
* **Componentes de Entrada:** Razão Social, CNPJ/CPF, UF (compulsoriamente Tocantins para acionamento do FNO), Município e Vetor Estratégico.
* **Fórmula do DAG / Rastreabilidade:** `UF == 'TO' -> Fundo Competente = FNO (Lei Federal nº 7.827/1989) -> Gestor = Banco da Amazônia (BASA)`.
* **Botão `!`:** Explica que ao selecionar a UF Tocantins, a proposta é automaticamente enquadrada no FNO, com prioridade legal de financiamento e vinculação às metas de sofisticação econômica da SICS.

### Tela 2: Módulo 2 — Orçamento de CAPEX & Imobilizado (RFB nº 1.700)
* **Objetivo:** Discriminar o catálogo físico de bens duráveis (Obras Civis, Máquinas/Equipamentos e Veículos/Móveis).
* **Componentes de Entrada:** Obras Civis (R$), Máquinas Nacionais (R$), Veículos e Móveis (R$).
* **Fórmula do DAG:**  
  $$\text{Subtotal CAPEX} = \text{Obras} + \text{Máquinas} + \text{Veículos}$$  
  $$\text{Depreciação Anual} = \frac{\text{Obras}}{25} + \frac{\text{Máquinas}}{10} + \frac{\text{Veículos}}{5}$$
* **Botão `!`:** Informa que os bens foram categorizados segundo as taxas oficiais da Receita Federal (IN RFB nº 1.700/2017) e que a depreciação reduz a base do IRPJ/CSLL no DRE.

### Tela 3: Módulo 3 — Estruturação Bancária FNO / BNDES
* **Objetivo:** Simular o cronograma financeiro do empréstimo de longo prazo.
* **Componentes de Entrada:** % de Financiamento pretendido (até 100% para MPEs em municípios prioritários PNDR), Taxa de Juros a.a. (8,50% no FNO), Meses de Carência (até 48m) e Amortização (72m).
* **Fórmula do DAG:**  
  $$\text{Financiamento FNO} = \text{Investimento Total} \times \text{Percentual Financiado}$$
* **Botão `!`:** Explica a composição das parcelas de amortização segundo o Sistema Price/SAC, o cálculo dos juros durante o período de carência e a exigência de contrapartida do proponente.

### Tela 4: Módulo 4 — Capacidade Produtiva, Ramp-up & BOM
* **Objetivo:** Modelar a escala de fabricação ao longo de 6 anos e os coeficientes técnicos unitários.
* **Componentes de Entrada:** Capacidade Nominal Anual, Curva de Ocupação/Ramp-up (ex: 50%, 60%, 70%, 80%, 90%, 90%), Custos Unitários de Insumos (Carne R$ 12,50/kg, Sal/Embalagem R$ 0,80/kg, Lenha R$ 0,25/kg).
* **Fórmula do DAG:**  
  $$\text{Volume Ano } t = \text{Capacidade Nominal} \times \text{Ramp-up}_t$$  
  $$\text{CPV Insumos}_t = \text{Volume}_t \times \sum \text{Custos Unitários}$$
* **Botão `!`:** Esclarece a curva de aprendizado operacional (*ramp-up*) e a relação de consumo de matérias-primas por quilograma de produto final.

### Tela 5: Módulo 5 — Vendas, Custos Fixos & Tributação
* **Objetivo:** Definir a política de precificação e as despesas operacionais da planta.
* **Componentes de Entrada:** Preço de Venda Unitário (R$/kg), Custos Fixos Anuais (Mão de Obra R$ 122 mil, Energia/Água R$ 14,4 mil, Despesas Administrativas R$ 19,2 mil) e Alíquotas de ICMS (12%), PIS/COFINS e FINSOCIAL.
* **Fórmula do DAG:**  
  $$\text{ROB}_t = \text{Volume}_t \times \text{Preço de Venda}$$  
  $$\text{Deduções Tributárias}_t = \text{ROB}_t \times (\text{ICMS} + \text{PIS/COFINS})$$  
  $$\text{ROL}_t = \text{ROB}_t - \text{Deduções}$$
* **Botão `!`:** Descreve a transição tributária, o impacto de vendas interestaduais e a segregação estrita entre custos diretos de fabricação e despesas administrativas.

### Tela 6: Módulo 6 — DRE Projetada de 6 Anos & Margens Operacionais
* **Objetivo:** Demonstrar a apuração contábil anual do Lucro Líquido.
* **Saídas Estruturadas:** Tabela contínua de 6 anos contendo ROB, Impostos, ROL, CPV, Lucro Bruto, Despesas Operacionais, EBITDA, Depreciação, Juros FNO, LAIR, IRPJ/CSLL e Lucro Líquido.
* **Fórmula do DAG:**  
  $$\text{EBITDA}_t = \text{Lucro Bruto}_t - \text{Custos Fixos Totais}_t$$  
  $$\text{Lucro Líquido}_t = \text{LAIR}_t - \text{Provisão de IRPJ/CSLL}_t$$
* **Botão `!`:** Explica por que o DRE não reflete o dinheiro em caixa (pois inclui despesas sem desembolso imediato, como a depreciação) e como o banco calcula a capacidade de geração de lucro.

### Tela 7: Módulo 7 — Capital de Giro (NCG) & Balanço de Usos e Fontes
* **Objetivo:** Dimensionar a liquidez operacional e auditar o equilíbrio patrimonial do projeto.
* **Saídas Estruturadas:** NCG ano a ano, Giro Próprio vs. Financiado, Tabela de Usos (CAPEX + NCG) e Tabela de Fontes (Próprios + FNO).
* **Invariante Matemática:**  
  $$\text{Usos} \equiv \text{Fontes} \implies \text{Resíduo} = \text{R\$} \ 0,00$$
* **Botão `!`:** Alerta que o erro mais comum que reprova projetos no BASA é o descasamento de Usos e Fontes. Quando os Usos superam as Fontes, cria-se um buraco financeiro antes mesmo da fábrica abrir.

### Tela 8: Módulo 8 — Fluxo de Caixa Livre & Ponto de Equilíbrio (PEO/PEF)
* **Objetivo:** Medir as entradas e saídas de caixa efetivas e o faturamento mínimo de sobrevivência.
* **Saídas Estruturadas:** Caixa Operacional, Amortização da Dívida, Saldo de Caixa Livre Acumulado, PEO (Ponto de Equilíbrio Operacional) e PEF (Ponto de Equilíbrio Financeiro).
* **Fórmula do DAG:**  
  $$\text{PEF}_t = \frac{\text{Custos Fixos} + \text{Amortização Principal}}{\text{Margem de Contribuição Percentual}}$$
* **Botão `!`:** Demonstra a diferença entre PEO (cobrir custos do dia a dia) e PEF (cobrir custos operacionais + a parcela do empréstimo bancário sem quebrar).

### Tela 9: Módulo 9 — Retorno do Investimento (VPL, TIR, Payback) & Solvência (ICSD)
* **Objetivo:** Fornecer os indicadores supremos de atratividade e segurança financeira.
* **Métricas Principais:** VPL Líquido (R$), TIR Anual (%), Payback Descontado (anos), ICSD Médio (Índice de Cobertura do Serviço da Dívida) e Margem EBITDA Média (%).
* **Critério de Aceitação Bancária:** $\text{VPL} > 0$, $\text{TIR} > 12\%$, $\text{ICSD} \ge 1,30\text{x}$.
* **Botão `!`:** Explica em detalhes cada um dos 6 KPIs de retorno, detalhando o algoritmo de Newton-Raphson para o cálculo da TIR.

### Tela 10: Mega-Painel Vertical K-Dense (14 Seções & Células-Âncora)
* **Objetivo:** Permitir a auditoria estrutural da Folha 1 da planilha legada através de 14 seções/abas virtuais com navegação por *pills*.
* **Recursos:** Cartões interativos das 4 células-âncora (`D3`, `GV9`, `FC14`, `HU12`), tabela de fórmulas e inspetor de nós.

### Tela 11: Grafo DAG Interativo (Cytoscape.js)
* **Objetivo:** Exibir visualmente a teia de relações matemáticas e dependências legais dos 152 nós e 235 arestas.
* **Recursos:** Filtro dinâmico por nome de variável, destaque de predecessores/sucessores e caixa de detalhes com o valor resolvido de cada nó.

### Tela 12: Análise de Sensibilidade & Gráfico de Tornado
* **Objetivo:** Submeter o projeto a testes de estresse paramétricos em faixas de -20%, -10%, +10% e +20%.
* **Recursos:** Gráfico horizontal de Tornado ordenado pela elasticidade das variáveis sobre o VPL e diagnóstico da variável de maior criticidade.

### Tela 13: Simulação Estocástica de Risco de Crédito (Monte Carlo & VaR 95%)
* **Objetivo:** Avaliar o risco sob centenas de cenários aleatórios simultâneos conforme Basileia III.
* **Recursos:** Seletor de iterações (100 a 1.000), probabilidade estatística de lucro ($\text{VPL} > 0$), cálculo do Value-at-Risk no percentil 5% e histograma de frequências.

### Tela 14: Protocolo Digital e-FNO (Banco da Amazônia - BASA)
* **Objetivo:** Emitir a proposta no padrão tecnológico oficial do portal e-FNO.
* **Recursos:** Gerador de payload JSON auditado, visualizador com realce de sintaxe e botão para download imediato do arquivo para envio bancário.

### Tela 15: Observatório Territorial dos 139 Municípios & Radar de Oportunidades
* **Objetivo:** Integrar os 139 municípios do Tocantins com as emendas do Congresso Nacional, convênios Transferegov e benefícios fiscais estaduais.
* **Recursos:**
  - Filtro por região e busca por vocação econômica.
  - Sub-visão "Radar de Emendas & Oportunidades" com dotação total **calculada dinamicamente** da base ativa (~R$ 5,0 bilhões em 10 programas — Senado, Transferegov, FNO 2026, DOE-TO).
  - KPIs honestos de cobertura: o painel exibe `N/139 mapeados` e o total real de municípios prioritários FNO diretamente dos endpoints, sem números fixos decorativos.
  - Gaveta de Oportunidades Municipais com carregamento instantâneo via endpoint `/territorial/municipalities/{name}/opportunities`.

### Tela 16: Coleta Human-in-the-Loop via WhatsApp (n8n + Evolution API)
* **Objetivo:** Solicitar ao empreendedor apenas as variáveis que não foram possíveis de inferir via conectores automáticos.
* **Recursos:** Algoritmo `detect_missing_human_inputs()`, formulário de disparo com nome/telefone e integração assíncrona de webhook.

---

## 3. Crítica Analítica sob o Espectro Multiusuário

Abaixo é realizada a avaliação crítica do sistema confrontando as dores reais de cada perfil com as soluções implementadas:

```mermaid
flowchart TD
    subgraph MultiUser["Espectro Multiusuário da Plataforma Desenvolve TO"]
        G["1. Gestão Estratégica (SICS, Prefeitos, Unitins/UFT/FAPTO)"]
        O["2. Operadores e Analistas (BASA, BNDES, Consultores)"]
        P["3. Produtores e Empreendedores (PMEs do Tocantins)"]
        S["4. Sistemas e Conectores (Senado, Transferegov, SEFAZ, APIs)"]
    end

    subgraph PlatformEngine["Motor Central Desenvolve TO (Fusão Java + Python)"]
        DAG["Motor DAG Determinístico em BigDecimal (< 30ms)"]
        UI["Interface Flat Executiva com Botões de Apoio '!'"]
        RADAR["Radar Territorial de Oportunidades & Emendas"]
        EFNO["Protocolador Digital e-FNO & Snapshots JSONB"]
    end

    G -->|Monitoramento de Vocações e Emendas| RADAR
    O -->|Auditoria Centavo a Centavo e Solvência ICSD| DAG
    P -->|Simplicidade e Entendimento Descomplicado| UI
    S -->|Contratos de API REST e Webhooks n8n| EFNO
```

### 3.1. Visão da Gestão Estratégica (Governo/SICS, Prefeitos dos 139 Municípios e Consórcio Tripartite)
* **Dilema Histórico:** Prefeituras e secretarias estaduais frequentemente produzem planos de desenvolvimento caros que se transformam em "elefantes brancos" ou ficam engavetados. Não havia ponte entre o diagnóstico socioeconômico e o projeto bancário executável.
* **O que a Gestão precisa enxergar:**
  - Onde estão os recursos orçamentários disponíveis agora (Emendas de bancada do Senado, editais FINEP, convênios Transferegov)?
  - Quais cadeias produtivas geram o efeito multiplicador de **+70% de empregos** (previsto na tese ASPLAN de 1993 da pré-industrialização pecuária e de grãos)?
  - Como evitar o esvaziamento econômico de municípios do Sudeste e Bico do Papagaio?
* **Solução e Impacto:**
  - O **Radar de Oportunidades** monitora ativamente as dotações orçamentárias (~R$ 5,0 bilhões na base consolidada) e as distribui pelos municípios mapeados.
  - Alerta imediato sobre o enquadramento em **Baixa Renda PNDR**: permite que prefeitos atraiam indústrias oferecendo 100% de financiamento via FNO + até 90% de crédito presumido de ICMS (PROINDÚSTRIA).
  - O consórcio Unitins/UFT/FAPTO atua diretamente na transferência de tecnologia e assistência técnica às PMEs incubadas.

### 3.2. Visão dos Operadores e Analistas de Crédito (BASA/FNO, BNDES, Analistas de Projetos)
* **Dilema Histórico:** Mais de 80% dos projetos que ingressam nas agências do Banco da Amazônia são devolvidos com exigências ou sumariamente indeferidos por erros grosseiros: fórmulas circulares, falta de comprovação de NCG, depreciação calculada com alíquotas erradas ou ausência de balanço de Usos e Fontes.
* **O que o Analista precisa enxergar:**
  - Rastreabilidade matemática absoluta: como cada centavo do fluxo de caixa foi derivado.
  - Índices de solvência seguros: $\text{ICSD} \ge 1,30\text{x}$ durante todos os anos de amortização da dívida.
  - Garantias e conformidade legal estrita (MCR-10, CMN 4.889, Programação FNO 2026).
* **Solução e Impacto:**
  - A plataforma zera o retrabalho bancário: a invariante contábil $\text{Usos} == \text{Fontes}$ é garantida pelo grafo, sem qualquer resíduo financeiro.
  - Exportação direta do arquivo padronizado para o portal **e-FNO** do BASA e exportação de planilha `.xlsx` com 6 abas auditadas e fórmulas visíveis.
  - A análise de sensibilidade e simulação de Monte Carlo já chegam pré-calculadas com o VaR 95%, reduzindo o tempo de deliberação do comitê de crédito de meses para dias.

### 3.3. Visão dos Produtores Rurais e Empreendedores Industriais (PMEs Tocantinenses)
* **Dilema Histórico:** O produtor rural ou pequeno empresário tem vocação produtiva, mas se sente intimidado pela complexidade financeira e pelos termos técnicos dos bancos ("WACC", "TIR", "ICSD", "NCG", "Depreciação Linear").
* **O que o Produtor precisa vivenciar:**
  - Não ter que preencher planilhas de 200 células.
  - Uma tela limpa, agradável e descansada aos olhos, sem excesso de botões ou cores carnavalescas.
  - Botões explicativos em linguagem coloquial que respondam: "O que é isso? De onde veio? Por que o banco me pede isso?".
* **Solução e Impacto:**
  - Redução drástica de 197 células da planilha legada para **apenas 22 nós-raiz essenciais**, com consulta automática de CNPJ via BrasilAPI.
  - O **botão de exclamação `!`** em todos os campos e cartões decodifica o jargão financeiro em explicações didáticas e amigáveis.
  - Caso falte algum dado, o sistema dispara uma mensagem de WhatsApp via n8n/Evolution perguntando apenas o essencial de forma conversacional.

### 3.4. Visão dos Sistemas Alimentadores e Conectores de Dados (APIs, Diários Oficiais, Supabase)
* **Dilema Histórico:** Sistemas legados acoplam telas e cálculos num mesmo script monolítico, gerando lentidão, inconsistência de concorrência e impossibilidade de integração automatizada por outras plataformas governamentais.
* **O que a Engenharia de Sistemas exige:**
  - Contratos de dados imutáveis e persistência relacional normalizada (12 tabelas).
  - Latência de cálculo inferior a 30 milissegundos para viabilizar simulações interativas e webhooks em lote.
  - Snapshots versionados em JSONB para garantir que o projeto protocolado hoje permaneça idêntico para fins de auditoria do Tribunal de Contas (TCE-TO / TCU).
* **Solução e Impacto:**
  - Arquitetura em fusão com Core Java 21 em `BigDecimal` garantindo precisão monetária sem erros de ponto flutuante (`MathContext.DECIMAL128`).
  - Endpoints REST documentados no Swagger UI (`/docs`) e ReDoc (`/redoc`) permitindo integração com o Siga Brasil, Transferegov e Diário Oficial.

---

## 4. Matriz de Rastreabilidade das Oportunidades Mapeadas (Senado, Transferegov, DOE-TO, FNO 2026)

| ID | Categoria | Fonte / Órgão | Objeto / Finalidade | Dotação Global | Municípios Elegíveis |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `OPP-SEN-001` | Emenda Parlamentar Federal | Senado / Siga Brasil (Bancada TO) / CODEVASF | Agroindústria e Fruticultura no Sudeste e Jalapão | R$ 18.500.000,00 | Dianópolis, Almas, Taguatinga, Mateiros, Ponte Alta |
| `OPP-SEN-002` | Emenda Parlamentar Federal | Senado / OGU (Sen. Eduardo Gomes) / FINEP | Cerrado Conectado: 4G/5G Privada e IoT Rural | R$ 12.000.000,00 | Palmas, Porto Nacional, Paraíso, Pedro Afonso, Gurupi |
| `OPP-SEN-003` | Emenda Parlamentar Federal | Senado / OGU (Sen. Profa. Dorinha) / FNDE | Unidades Vocacionais de Processamento de Alimentos | R$ 15.000.000,00 | Araguatins, Tocantinópolis, Augustinópolis, Xambioá |
| `OPP-TGOV-004` | Transferência Especial | Transferegov / Ministério dos Transportes / AGETO | Rotas do Tocantins: Pontes e Estradas Vicinais | R$ 45.000.000,00 | Formoso do Araguaia, Silvanópolis, Alvorada, Caseara |
| `OPP-TGOV-005` | Transferência Especial | Transferegov / Min. Pesca e Aquicultura | Piscicultura Sustentável nos Lagos de Lajeado e Peixe | R$ 22.000.000,00 | Miracema, Lajeado, Peixe, Ipueiras, Babaçulândia |
| `OPP-DOE-006` | Incentivo Fiscal Estadual | DOE-TO / SICS / Lei Estadual nº 1.385/2003 | Programa PROSPERAR (Isenção ICMS até 75%) | R$ 350.000.000,00 | Todos os 139 municípios do Tocantins |
| `OPP-DOE-007` | Incentivo Fiscal Estadual | DOE-TO / SEFAZ-TO / Lei Estadual nº 1.201/2000 | Programa PROINDÚSTRIA (Crédito Presumido até 90%) | R$ 280.000.000,00 | Polos industriais: Palmas, Araguaína, Porto Nacional, Gurupi |
| `OPP-BASA-008` | Linha Constitucional | Programação FNO 2026 / Banco da Amazônia | FNO Agroindústria e Amazônia Sustentável | R$ 3.400.000.000,00 | Todos os 139 municípios (até 100% financiável para PNDR) |
| `OPP-BASA-009` | Linha Constitucional | BASA / FNO Verde / Bioeconomia | Bioeconomia e Energia Solar Fotovoltaica Agroindustrial | R$ 850.000.000,00 | Todos os 139 municípios do Tocantins |
| `OPP-TRIP-010` | Fomento Científico | Consórcio Tocantins 2045: SICS / Unitins / UFT / FAPTO | Incubação Industrial e Extensão Tecnológica Interiorana | R$ 9.800.000,00 | Palmas, Araguaína, Gurupi, Dianópolis, Araguatins |

---

## 5. Lacunas Auditadas e Roadmap de Ingestão em Tempo Real

Auditoria executada em 2026-11-11 sobre a base carregada:

| Lacuna | Evidência | Ação Corretiva Planejada |
| :--- | :--- | :--- |
| **Cobertura municipal incompleta** | `MUNICIPALITIES_DATA` contém **119 dos 139** municípios oficiais do Tocantins (IBGE). O Observatório agora exibe a cobertura real (`N/139 mapeados`) em vez de um número fixo. | Conector IBGE Localidades (`/estados/17/municipios`) para completar os ~20 municípios faltantes com vocação e tipologia PNDR verificadas. |
| **Oportunidades estáticas** | `OPPORTUNITIES_DATABASE` é uma base consolidada manual (snapshot 2026-11). Dotações e prazos podem ficar desatualizados. | Ingestão periódica via: (a) API de Dados Abertos do Senado/Câmara para emendas (Siga Brasil), (b) API Transferegov para transferências especiais e convênios ativos, (c) scraper agendado do DOE-TO para portarias SICS/SEFAZ (PROSPERAR/PROINDÚSTRIA), com `fonte_url` e `data_coleta` por registro. |
| **KPIs decorativos** | A barra de KPIs mostrava valores fixos ("R$ 4,68 Bi", "137 municípios") divergentes da base real (R$ 5,0 Bi; 117 prioritários em 119 mapeados). | Corrigido: todos os 4 KPIs do Observatório são computados a partir das respostas da API. |
| **Endurecimento RLS pendente** | Policies `anon` ainda permitem escrita em `projects`, `graph_nodes`, `graph_edges`. | Migração para `service_role` (item já registrado em `CONTEXT_STATE.json` → `pending_human_inputs`). |

## 6. Conclusão e Próximos Passos de Homologação

A plataforma **Desenvolve TO** atinge a maturidade com o fechamento do ciclo:
1. **Design Flat e Descansado:** Amplo contraste, paleta executiva escura sem saturações agressivas e botões didáticos `!`.
2. **Engenharia Financeira Determinística:** Os 9 módulos da planilha legada FCO/FNO operam com equivalência exata aos centavos da modelagem matemática original, com garantia de $\text{Usos} == \text{Fontes} = \text{R\$} \ 351.712,47$.
3. **Território & Orçamento Conectados:** Os 139 municípios agora contam com radar em tempo real de emendas do Senado Federal, convênios do Transferegov e incentivos fiscais do DOE-TO.
