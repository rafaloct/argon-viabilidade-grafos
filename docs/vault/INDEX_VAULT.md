# Vault de Conhecimento — Plataforma Desenvolve TO (Tocantins 2045)
## Map of Content (MOC) e Arquitetura Cognitiva para Agentes e Desenvolvedores

Bem-vindo ao **Vault de Conhecimento do Desenvolve TO**. Este acervo centraliza todo o conhecimento técnico, matemático, legal, territorial e agentic da plataforma de viabilidade econômico-financeira governada por Grafos Direcionados Acíclicos (DAG).

O objetivo deste Vault é garantir **continuidade cognitiva de perda zero (Zero-Loss Cognition)** para desenvolvedores humanos e agentes autônomos de IA (Claude, Gemini, SWE-bench, Devin, Copilot) operando no **GitHub Codespaces**, servidores Dokploy ou pipelines CI/CD.

---

## 🗺️ Mapa de Conteúdo (MOC)

| Documento | Foco Temático | Público-Alvo |
| :--- | :--- | :--- |
| [`01_ENGENHARIA_REVERSA_PLANILHA.md`](./01_ENGENHARIA_REVERSA_PLANILHA.md) | Desmontagem topológica das 1.193 fórmulas da planilha legada `.xls`, 1.384 nós, 2.084 arestas e correção algorítmica das 7 anomalias matemáticas/contábeis. | Engenheiros de Dados, Auditores Contábeis, Agentes de Cálculo |
| [`02_PLANO_TOCANTINS_2045_E_TERRITORIO.md`](./02_PLANO_TOCANTINS_2045_E_TERRITORIO.md) | Integração do planejamento territorial: Plano Estratégico 1993–2010 (ASPLAN) vs Tocantins 2045 (SICS/Unitins/UFT/FAPTO), 6 vetores estratégicos e vocações regionais dos 139 municípios. | Planejadores Públicos, Economistas Regionais, Pesquisadores |
| [`03_GUIA_SISTEMATICO_PREENCHIMENTO.md`](./03_GUIA_SISTEMATICO_PREENCHIMENTO.md) | Manual sistemático de preenchimento: redução de 197 células manuais para 22 nós-raiz MVPS, validações de integridade e prevenção de recusa bancária. | Empreendedores, Consultores de Projetos, Agentes de UX |
| [`04_CARDS_DIDATICOS_E_CURIOSIDADES.md`](./04_CARDS_DIDATICOS_E_CURIOSIDADES.md) | Acervo pedagógico e didático com "Cards de Curiosidades", intuição matemática profunda sobre VPL, TIR (Newton-Raphson), PEO vs PEF e Usos e Fontes. | Usuários Finais, Estudantes, Gestores de Crédito |
| [`05_ENQUADRAMENTO_LEGAL_E_FOMENTO.md`](./05_ENQUADRAMENTO_LEGAL_E_FOMENTO.md) | Arcabouço regulatório: Lei nº 7.827/1989 (FNO/FCO/FNE), Programação FNO 2026, Porte BNDES, Pronampe (Lei nº 13.999/2020), FINEP Inovacred e Reforma Tributária (EC 132/2023). | Advogados, Analistas de Crédito Bancário, Compliance |
| [`06_GUIA_AGENTES_CODESPACES.md`](./06_GUIA_AGENTES_CODESPACES.md) | Contrato de operação para agentes autônomos no Codespaces: regras de Turn 0, CLI `--self-test`, preservação de invariantes e conectores MCP (PostgREST, n8n, Evolution WhatsApp). | Agentes Autônomos de IA, Arquitetos de Software |
| [`07_ROADMAP_PRODUTO_IMPACTO_SOCIAL.md`](./07_ROADMAP_PRODUTO_IMPACTO_SOCIAL.md) | Estratégia de produto público: expansão para prefeituras, cooperativas agropecuárias, integração com Unitins/UFT e governança aberta para o cidadão tocantinense. | Gestores de Políticas Públicas, Secretarias de Estado |
| [`08_MATRIZ_DEMANDAS_E_MILESTONES_AGENTIC.md`](./08_MATRIZ_DEMANDAS_E_MILESTONES_AGENTIC.md) | Central de demandas E2E, contratos de aceitação, fundamentação bibliográfica acadêmica/legal e Definition of Done (DoD) para agentes autônomos no Codespaces. | Agentes Autônomos de IA, Tech Leads, Arquitetos |
| [`09_REVISAO_SISTEMATICA_POLITICAS_DESENVOLVIMENTO_REGIONAL.md`](./09_REVISAO_SISTEMATICA_POLITICAS_DESENVOLVIMENTO_REGIONAL.md) | Revisão sistemática das políticas regionais: PNDR, FNO/BASA, PROSPERAR, PROINDÚSTRIA, ZEE-TO e matriz de score socioeconômico Tocantins 2045. | Gestores de Políticas Públicas, Analistas de Crédito, Agentes de Fomento |
| [`10_ARQUITETURA_KDENSE_E_PAINEL_VERTICAL_PLANILHA.md`](./10_ARQUITETURA_KDENSE_E_PAINEL_VERTICAL_PLANILHA.md) | Engenharia reversa do mega-painel vertical contínuo da folha 1, mapeamento das 14 seções em abas virtuais, células-âncora (D3, FC14, GV9, HU12) e arquitetura K-Dense AI. | Modeladores Financeiros, Arquitetos de IA, Consultores FNO |
| [`11_O_QUE_O_BANQUEIRO_E_MINISTERIOS_PENSAM.md`](./11_O_QUE_O_BANQUEIRO_E_MINISTERIOS_PENSAM.md) | Guia de credibilidade e segurança bancária: por que 80% dos projetos são recusados, os 5 Cs do Crédito no BASA/BNDES, exigências dos Ministérios (MIDR/Fazenda/SUDAM) e o que acontece "por baixo do capô". | Comitês de Crédito, Gerentes BASA, Analistas BNDES, Gestores Públicos |
| [`12_ESPECIFICACAO_PRODUTO_CRUD_DAG_STORAGE_ENVIOS.md`](./12_ESPECIFICACAO_PRODUTO_CRUD_DAG_STORAGE_ENVIOS.md) | Especificação ponta a ponta: 249 colunas em 12 tabelas relacionais, 9 módulos funcionais, contratos de API /api/v1/projects, snapshots imutáveis em JSONB e máquina de estados. | Engenheiros de Dados, Arquitetos de Software, Gestores de Produto |
| [`13_ARQUITETURA_EM_FUSAO_JAVA_CORE_E_PYTHON_SIDECAR.md`](./13_ARQUITETURA_EM_FUSAO_JAVA_CORE_E_PYTHON_SIDECAR.md) | Arquitetura em fusão (Java 21 Core + Python Sidecar): 12 entidades JPA, Flyway V1, motor DAG BigDecimal (< 30ms), paridade centavo a centavo Golden Master no JUnit 5 e múltiplos métodos de alimentação. | Arquitetos de Software, Engenheiros Financeiros, Líderes Técnicos |
| [`14_BIBLIOTECA_TELAS_CRITICA_MULTIUSUARIO_E_OPORTUNIDADES.md`](./14_BIBLIOTECA_TELAS_CRITICA_MULTIUSUARIO_E_OPORTUNIDADES.md) | Biblioteca de telas e mockups Flat UI, crítica analítica sob o espectro multiusuário (Gestão, Operadores, Produtores, Sistemas) e Radar de Oportunidades Municipais (Senado, Transferegov, DOE-TO, FNO 2026). | Gestão Pública, Analistas de Crédito BASA/BNDES, Produtores, Arquitetos |
| [`15_AUDITORIA_CIENTIFICA_MOTOR_FINANCEIRO.md`](./15_AUDITORIA_CIENTIFICA_MOTOR_FINANCEIRO.md) | Auditoria científica do motor: verificação empírica da TIR por bisseção, conformidade Fleuriet/UNIDO/DSCR, 4 correções aplicadas e 8 limitações documentadas com roadmap (regime tributário, TIR FCFF/FCFE, TMA/WACC). | Engenheiros Financeiros, Analistas de Crédito BASA/BNDES, Pesquisadores |
| [`16_ANALISE_GAPS_PDF_LEGADO_VS_PLATAFORMA.md`](./16_ANALISE_GAPS_PDF_LEGADO_VS_PLATAFORMA.md) | Auditoria estrutural do PDF legado (50 páginas): matriz de cobertura seção a seção, TIR multi-horizonte/descontada, PEO em volume físico, gaps de orçamento discriminado e roadmap de operacionalização do documento bancável. | Gestores de Produto, Engenheiros, Analistas de Crédito |
| [`17_REVISAO_SISTEMATICA_PRECOS_TO.md`](./17_REVISAO_SISTEMATICA_PRECOS_TO.md) | Revisão sistemática PRISMA da base de preços do Tocantins: 24 strings de busca, triagem por tier (gov/consultoria/mercado), 38 entradas em `src/precos_base_to.py` expostas em `GET /precos/to` e amarradas aos presets via `precos_refs`. | Analistas de Crédito, Engenheiros, Agentes autônomos |
| [`18_ADERENCIA_AO_PLANO_DE_TRABALHO_TO2045.md`](./18_ADERENCIA_AO_PLANO_DE_TRABALHO_TO2045.md) | Matriz de aderência da plataforma ao plano de trabalho do consórcio Tocantins 2045: mapeamento item a item (diagnóstica, BI/sala de situação, gestão de informações em nuvem, banco de dados para atração de investimentos) e tese do braço executivo-operacional dos itens 3.2/3.3. | Gestores Públicos, SICS/Consórcio, Gestores de Produto |
| [`19_AUDITORIA_FUSAO_JAVA.md`](./19_AUDITORIA_FUSAO_JAVA.md) | Auditoria Fase A da arquitetura em fusão Java Core + Python Sidecar: gap matrix campo a campo dos 22 blocos `calculated_kpis`, dual Golden Master (VPL 417.339,34 / 457.413,06), topologia Dokploy zero-downtime (Strangler Fig + shadow parity), schema `fco_core` já aplicado no Supabase e milestones M67–M72. | Arquitetos, Engenheiros Backend Java/Python, DevOps |
| [`20_BRAINSTORM_IA_COPILOTO_DO_PROCESSO.md`](./20_BRAINSTORM_IA_COPILOTO_DO_PROCESSO.md) | Auditoria de coerência da camada IA: por que o assistente de relato não ajuda no processo, matriz ator×jornada, extensão da Lei de Ferro para IA operacional e 5 fatias precisas (leitura documental de anexos, interpretação de retorno do gestor, intake contínuo, próxima ação do operador, memorial contextual). | Agentes Autônomos de IA, Arquitetos, Gestores de Produto |
| [`21_CICLO_AUTO_DESENVOLVIMENTO.md`](./21_CICLO_AUTO_DESENVOLVIMENTO.md) | Protocolo do ciclo de auto-desenvolvimento contínuo: OBSERVAR → DIAGNOSTICAR → PRIORIZAR → IMPLEMENTAR → VERIFICAR → ENTREGAR → DOCUMENTAR, guardrails inegociáveis (pytest, golden master, orçamento AWS, segredos, escopo humano) e regras de merge autônomo. | Agentes Autônomos de IA, Operadores do Ciclo |
| [`22_UX_REWORK_E_AGENTE_COMPANHEIRO.md`](./22_UX_REWORK_E_AGENTE_COMPANHEIRO.md) | Especificação do rework de UX/usabilidade e do agente companheiro: plain language, wizard progressivo, ajuda contextual, coach determinístico, entrada multimodal e tela de revisão — série de milestones UX/UXF. | Agentes Autônomos de IA, Designers, Gestores de Produto |
| [`23_AUDITORIA_UX_PRODUCAO.md`](./23_AUDITORIA_UX_PRODUCAO.md) | Auditoria UX de produção v1: inspeção da home, Modo Técnico com Duty Charque, manual e docs; achados priorizados que alimentaram as correções UXF-1 a UXF-6. | Agentes Autônomos de IA, Designers, QA |
| [`24_AUDITORIA_UX_PRODUCAO_V2.md`](./24_AUDITORIA_UX_PRODUCAO_V2.md) | Auditoria UX de produção v2: varredura das 4 etapas da Trilha, 11 abas do Modo Técnico, Manual e endpoints expostos; fila UXF-7 a UXF-11 derivada dos achados. | Agentes Autônomos de IA, Designers, QA |
| [`25_CALCULADORA_RTC_E_BASE_CNPJ.md`](./25_CALCULADORA_RTC_E_BASE_CNPJ.md) | Spec de oportunidade: calculadoras oficiais RTC da Receita Federal (MIT, Java 21, Portaria Cotec 342/2026) e base pública CNPJ — alternativas de integração (sidecar vs port de tabelas) e trilha TRIB-1 a TRIB-3. | Arquitetos, Engenheiros Fiscais, Agentes Autônomos |
| [`26_PLANO_RTC.md`](./26_PLANO_RTC.md) | Auditoria TRIB-1 + plano aprovado: mapa de onde tributos entram no fluxo de caixa (ICSD/VPL/TIR), lacunas G1–G8, avaliação dos repos oficiais RFB com hashes da Portaria 342/2026 e decisão **Opção C** (port versionado das tabelas agora + sidecar por gatilho), fatias F1–F5. | Arquitetos, Engenheiros Fiscais, Analistas de Crédito |
| [`../EBOOK_DESENVOLVETO.md`](../EBOOK_DESENVOLVETO.md) | Manual/ebook do produto: Trilha do Produtor, biblioteca de casos-base TO, artefatos de saída, glossário sem economês, caso real Duty Charque, FAQ — servido em produção via `GET /manual`. | Usuários finais, Gestores, Onboarding |

---

## 🏛️ Invariantes Estruturais da Plataforma

Qualquer alteração em código, schemas de banco de dados ou documentação deve obrigatoriamente respeitar as **Quatro Invariantes Fundamentais**:

1. **Invariante Contábil de Fechamento:**
   $$\text{Total de Usos} \equiv \text{Total de Fontes}$$
   $$\text{Investimento Fixo} + \text{Giro Associado} + \text{Custo de Elaboração} \equiv \text{Financiamento de Fomento} + \text{Capital Próprio} + \text{Terceiros}$$
2. **Determinismo Numérico e Paridade Histórica:**
   O modo legado (`corrigir_bugs_planilha_legada=False`) em `src/engine.py` deve reproduzir exatamente os valores da planilha original `anexo 3 planilhas para apoio de elaboração a projetos empresariais.xls` (ex: VPL R$ 457.413,06; Investimento Total R$ 351.712,47).
3. **Autonomia com Zero Perguntas Redundantes:**
   O sistema e os agentes nunca devem solicitar ao usuário dados deriváveis via APIs ou tabelas de referência (alíquotas de ICMS, tabelas de depreciação da Receita Federal, CNAE, regras de fundos constitucionais por UF).
4. **Isolamento de Segurança e RLS:**
   Nenhuma chave com privilégios de gravação desprotegida deve trafegar no frontend público. Operações de persistência relacional utilizam PostgREST com schema explícito (`viabilidade_graph`).

---

## 🚀 Como Utilizar Este Vault no GitHub Codespaces

Quando uma nova sessão for iniciada no Codespaces:
1. O agente ou desenvolvedor lê `AGENTS.md` e este `INDEX_VAULT.md`.
2. Executa a validação de sanidade imediata:
   ```bash
   python -m src.cli --self-test
   pytest -q
   ```
3. Consulta o arquivo temático correspondente à sua tarefa antes de modificar qualquer código de cálculo financeiro ou enquadramento legal.

