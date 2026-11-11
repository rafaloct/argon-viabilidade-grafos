# 08. Matriz de Demandas, Milestones e Contratos Agentic (E2E)

Este documento é a **Central de Comandos e Especificações E2E** para agentes autônomos de IA (Claude Code, Gemini CLI, Devin, SWE-bench, Copilot Workspace) e engenheiros de software operando no **GitHub Codespaces**.

Cada demanda aqui listada possui **fundamentação bibliográfica rigorosa (acadêmica, legal e bancária)**, delimitação exata de arquivos (`target_files`), critérios de aceite automatizados (`acceptance_criteria`) e definição estrita de conclusão (*Definition of Done* - DoD).

---

## 🗺️ Visão Geral do Roadmap de Milestones

| ID | Milestone | Área | Status | Fundamentação Central |
| :--- | :--- | :--- | :---: | :--- |
| **M1..M11** | Núcleo DAG, PostgREST, n8n, Portal Web & Vault | Core / Infra | **Concluído (v1.3.0)** | Teoria dos Grafos, Lei nº 7.827/89, ASPLAN 1993, Tocantins 2045 |
| **M12** | Visualizador Interativo do Grafo DAG (Cytoscape.js) | Frontend / UX | **Concluído (v1.4.0)** | Cormen et al. (2009), Euler (1736), Bertin (1983) |
| **M13** | Análise de Sensibilidade & Gráfico de Tornado | Engenharia Financeira | **Concluído (v1.4.0)** | Gitman & Zutter (2018), Copeland et al. (2000), SUDAM/BASA |
| **M14** | Exportador Digital e-FNO (Banco da Amazônia) | Regulação / Bancário | **Concluído (v1.4.0)** | Programação FNO 2026, Res. CMN nº 4.889/21, MCR |
| **M15** | Simulador Estocástico de Risco (Monte Carlo) | Ciência de Dados / Risco | **Concluído (v1.4.0)** | Hertz (1964) HBR, Metropolis & Ulam (1949), Basileia III |
| **M16** | Observatório Territorial dos 139 Municípios do Tocantins | Inteligência Regional | **Concluído (v1.4.0)** | PNDR (Dec. 9.810/19), IPEA, ASPLAN 1993 (T2D00003.pdf) |

---

## 🎯 Especificação Exaustiva dos Próximos Milestones

---

### Milestone M12: Visualizador Interativo do Grafo DAG na Interface Web

#### 1. Contexto e Fundamentação Bibliográfica
- **Cormen, T. H., Leiserson, C. E., Rivest, R. L., & Stein, C. (2009).** *Introduction to Algorithms* (3rd ed.). MIT Press. (Seção 22.4: *Topological Sort* e representação de dependências em grafos acíclicos).
- **Bertin, J. (1983).** *Semiology of Graphics: Diagrams, Networks, Maps.* University of Wisconsin Press. (Gramática visual para identificação imediata de gargalos em redes financeiras).
- **Problema a Resolver:** Atualmente, o motor calcula 152 nós e 235 arestas, mas o usuário final visualiza apenas cards e tabelas agregadas. A representação visual do DAG permite ao empreendedor, ao gerente do Banco da Amazônia e ao pesquisador acadêmico auditar a cadeia causal de cada centavo projetado.

#### 2. Escopo de Código e Arquivos Alvo
- **Arquivos:** `src/static_index.html`, `src/api.py`, `tests/test_api.py`.
- **Biblioteca Recomendada:** `cytoscape.js` (v3.30+, via CDN ESM leve) ou `d3-graphviz`.

#### 3. Especificação Funcional E2E
- Adicionar no modal/painel de resultados da aba do Simulador o botão **"🕸️ Ver Grafo Completo do Projeto"**.
- Renderização hierárquica (layout `dagre` ou `breadthfirst` da esquerda para a direita):
  - **Nós Azuis (`INPUT_ROOT`):** Células de entrada do empreendedor (ex: Preço de Venda, CAPEX Máquinas, Município).
  - **Nós Amarelos (`INTERMEDIATE`):** Memórias de cálculo da DRE, Depreciação e Capital de Giro.
  - **Nós Roxos (`LEGAL_RULE`):** Enquadramento FNO, BNDES, Porte e Fundo.
  - **Nós Verdes (`TERMINAL_KPI`):** VPL, TIR, Payback e PEF.
- Interatividade: Ao clicar em um nó, exibe tooltip/painel lateral com: `node_key`, rótulo em português, fórmula matemática (`formula_expr`) e valor numérico calculado (`node_value`).

#### 4. Critérios de Aceite Automatizados
- [ ] Rota `GET /` serve página HTML com carregamento dinâmico do grafo a partir do payload `data.graph` já retornado por `POST /projects/evaluate?persist_graph=true`.
- [ ] Teste unitário em `tests/test_api.py` validando que a resposta de `/projects/evaluate` contém os campos `nodes` e `edges` com integridade referencial.
- [ ] Testes do pytest passando com 100% de sucesso.

---

### Milestone M13: Módulo de Análise de Sensibilidade e Diagrama de Tornado

#### 1. Contexto e Fundamentação Bibliográfica
- **Gitman, L. J., & Zutter, C. J. (2018).** *Principles of Managerial Finance* (15th ed.). Pearson. (Capítulo sobre Risco e Sensibilidade de Orçamento de Capital).
- **Copeland, T., Koller, T., & Murrin, J. (2000).** *Valuation: Measuring and Managing the Value of Companies.* McKinsey & Company / Wiley.
- **Banco da Amazônia / SUDAM:** *Diretrizes de Análise de Risco Operacional e Resiliência Financeira de Mutuários dos Fundos Constitucionais.*
- **Problema a Resolver:** Empreendimentos agropecuários e industriais no Tocantins enfrentam alta volatilidade de preços de commodities (boi gordo, soja, milho, energia). O banco exige saber qual é a margem de segurança antes que o VPL fique negativo.

#### 2. Escopo de Código e Arquivos Alvo
- **Arquivos:** `src/engine.py` (método `FinancialViabilityDAG.sensitivity_analysis()`), `src/api.py` (endpoint `POST /projects/sensitivity`), `tests/test_engine.py`, `src/static_index.html`.

#### 3. Especificação Funcional E2E
- Implementar análise paramétrica variando simultaneamente e isoladamente:
  1. **Preço de Venda Unitário:** $[-20\%, -10\%, 0\%, +10\%, +20\%]$
  2. **Custo da Matéria-Prima:** $[-20\%, -10\%, 0\%, +10\%, +20\%]$
  3. **Taxa de Juros do FNO:** $[-20\%, -10\%, 0\%, +10\%, +20\%]$
  4. **Volume Produzido (Ramp-up):** $[-20\%, -10\%, 0\%, +10\%, +20\%]$
- Para cada variação, o DAG recalcula em milissegundos o impacto no $\text{VPL}$, na $\text{TIR}$ e no $\text{Payback}$.
- Identificar as variáveis de maior elasticidade ($\varepsilon = \frac{\Delta \text{VPL} / \text{VPL}}{\Delta X / X}$) e renderizar o clássico **Diagrama de Tornado**.

#### 4. Critérios de Aceite Automatizados
- [ ] Endpoint `POST /projects/sensitivity` recebendo `MinimumViableProjectInputs` e retornando matriz de elasticidade e limites de quebra de viabilidade ($VPL = 0$).
- [ ] Testes em `tests/test_engine.py` validando que aumento de 20% no custo de matéria-prima reduz previsivelmente o VPL, sem alterar o modo legado da planilha original.

---

### Milestone M14: Exportador Digital e-FNO (Banco da Amazônia)

#### 1. Contexto e Fundamentação Bibliográfica
- **Banco da Amazônia S.A. (2026).** *Programação Operacional e Financeira do FNO 2026.* Belém/PA: BASA.
- **Conselho Monetário Nacional (CMN).** *Resolução nº 4.889/2021* e atualizações do Manual de Crédito Rural (MCR - Capítulo 10: Fundos Constitucionais).
- **Portaria Interministerial MP/MF/CGU nº 424/2016:** Padrões de rastreabilidade de aplicação de recursos públicos federais de fomento.
- **Problema a Resolver:** Atualmente, a Carta Consulta sai em HTML e o Projeto em PDF genérico. O Banco da Amazônia opera através do portal **e-FNO**, que exige campos tabulados e justificativas socioeconômicas em formatos padronizados de planilha/JSON para protocolo.

#### 2. Escopo de Código e Arquivos Alvo
- **Arquivos:** `src/documents.py`, `src/api.py`, `tests/test_documents.py`.

#### 3. Especificação Funcional E2E
- Implementar endpoint `GET /projects/{id}/export/e-fno` gerando:
  - Espelho exato da **Ficha Cadastral e Proposta Simplificada de Financiamento FNO**.
  - Relação discriminada de máquinas com código NCM e previsão de compra nacional.
  - Justificativa técnica formal de adequação aos objetivos da SUDAM e da PNDR.
  - Tabela de amortização Price/SAC formatada para importação nos sistemas bancários.

#### 4. Critérios de Aceite Automatizados
- [ ] Rota `GET /projects/{id}/export/e-fno` responde `200 OK` com payload contendo os clusters `identificacao_basa`, `itens_financiados_fno`, `contrapartida_comprovada` e `cronograma_fisico_financeiro`.
- [ ] Cobertura de testes unitários em `test_documents.py`.

---

### Milestone M15: Simulador Estocástico de Risco de Crédito (Monte Carlo)

#### 1. Contexto e Fundamentação Bibliográfica
- **Hertz, D. B. (1964).** *Risk Analysis in Capital Investment.* Harvard Business Review, 42(1), 95-106. (Artigo seminal sobre simulação probabilística em orçamento de capital).
- **Metropolis, N., & Ulam, S. (1949).** *The Monte Carlo Method.* Journal of the American Statistical Association, 44(247), 335-341.
- **Comitê de Basileia para Supervisão Bancária (BCBS):** *Princípios para a Gestão do Risco de Crédito (Basileia III).*
- **Problema a Resolver:** Projeções estáticas em cenários pontuais (ano 1 a 6) não revelam a probabilidade de inadimplência sob choques de mercado.

#### 2. Escopo de Código e Arquivos Alvo
- **Arquivos:** `src/engine.py` (módulo `MonteCarloEngine`), `src/api.py`, `tests/test_engine.py`.

#### 3. Especificação Funcional E2E
- O motor sorteia distribuições estatísticas contínuas (Triangular ou Beta-PERT) para:
  - Preço de venda ($P_{\min}, P_{\text{mais provável}}, P_{\max}$)
  - Custo de matéria-prima ($C_{\min}, C_{\text{mais provável}}, C_{\max}$)
  - Quebra de safra / ociosidade da capacidade industrial
- Executa $N = 1.000$ a $5.000$ iterações no DAG em menos de 1 segundo.
- Saída:
  - **Probabilidade de Sucesso:** $P(\text{VPL} > 0)$
  - **Valor em Risco (VaR 95%):** Pior perda esperada no 5º percentil.
  - Histograma de densidade de probabilidade da TIR e do VPL.

#### 4. Critérios de Aceite Automatizados
- [ ] Endpoint `POST /projects/monte-carlo` funcional e testado com semente fixa (`random.seed`) para garantia de determinismo nos testes de CI.
- [ ] Assertiva de tempo de execução: $1.000$ iterações concluídas em $< 1,5$ segundos.

---

### Milestone M16: Observatório Territorial dos 139 Municípios do Tocantins

#### 1. Contexto e Fundamentação Bibliográfica
- **Governo do Estado do Tocantins / ASPLAN (1993).** *Plano Estratégico de Desenvolvimento do Estado do Tocantins (1993–2010).* Palmas/TO: ASPLAN (`T2D00003.pdf`).
- **Ministério da Integração e do Desenvolvimento Regional (MIDR).** *Política Nacional de Desenvolvimento Regional - PNDR (Decreto Federal nº 9.810/2019).*
- **Hidalgo, C. A., & Hausmann, R. (2009).** *The Building Blocks of Economic Complexity.* PNAS, 106(26), 10570-10575.
- **Problema a Resolver:** Atualmente o arquivo `src/territorial.py` possui apenas os 3 vetores consolidados de fallback. Para ser um instrumento completo para as secretarias municipais e a SICS, o sistema deve conter a inteligência espacial dos 139 municípios tocantinenses.

#### 2. Escopo de Código e Arquivos Alvo
- **Arquivos:** `src/territorial.py`, `supabase/migrations/004_municipalities_tocantins.sql`, `tests/test_territorial.py`.

#### 3. Especificação Funcional E2E
- Criar a base territorial completa dos 139 municípios contendo:
  - Código IBGE (7 dígitos).
  - Microrregião geográfica (Bico do Papagaio, Araguaína, Jalapão, Gurupi, Porto Nacional, Dianópolis, Miracema, Rio Formoso).
  - Tipologia PNDR (Baixa Renda, Média Renda, Alta Renda, Dinâmica).
  - Vocações produtivas mapeadas (Pecuária de corte, Soja/Milho, Piscicultura, Fruticultura, Calcário/Mineração, Ecoturismo, Silvicultura).
  - Legislação de incentivos municipais aplicável (isenção de IPTU/ISS para indústrias).
- Quando o usuário seleciona qualquer município do Tocantins, o sistema auto-ajusta a taxa de fomento, a contrapartida mínima do FNO e sugere a cadeia produtiva típica.

#### 4. Critérios de Aceite Automatizados
- [ ] Endpoint `GET /territorial/municipalities` retornando a lista dos 139 municípios com tipologia PNDR e vocações.
- [ ] Endpoint `GET /territorial/municipalities/{ibge_or_name}` retornando a ficha territorial completa.
- [ ] Testes em `test_territorial.py` cobrindo polos de cada macrorregião (Palmas, Araguaína, Dianópolis, Augustinópolis, Mateiros).

---

## 🛠️ Contrato de Trabalho para Agentes no Codespaces (Definition of Done)

Para qualquer agente declarar um milestone como concluído:
1. **Branch isolada:** Trabalhar em `feature/<milestone_id>` a partir de `develop`.
2. **Pytest Verde:** Todos os testes unitários e de integração novos e existentes devem passar sem alertas ou quebras de invariantes contábeis.
3. **CLI Sanity Check:** `python -m src.cli --self-test` deve comprovar paridade do modo legado da planilha original.
4. **Atualização de Estado:** Registrar a conclusão em `completed_milestones` de `CONTEXT_STATE.json` e incrementar versão se houver quebra ou nova feature pública.
5. **PR para `develop`:** Abrir Pull Request com descrição detalhada citando a fundamentação bibliográfica do marco.
