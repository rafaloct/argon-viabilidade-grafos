# 10. Arquitetura K-Dense AI e o Mega-Painel Vertical da Planilha

## 1. Contexto e Descoberta de Campo: O Mega-Painel Vertical Contínuo

Durante a investigação detalhada da planilha `anexo 3 planilhas para apoio de elaboração a projetos empresariais.xls`, foi inicialmente levantada a hipótese de que o arquivo estaria incompleto por apresentar abas secundárias sem conteúdo. No entanto, o retorno empírico dos consultores e a auditoria das 1.193 fórmulas demonstraram uma realidade diferente e comum na modelagem econômica brasileira:

> *"Essa planilha realmente tá vazia nas outras abas, mas se você pegar a primeira lá, você vai ver que é como se cada uma fosse uma aba (...) tem primeiro lá a parte de investimento, depois tem a parte de móveis e utensílios, D3, e tem 3, 4, 5, entendeu? Ela tá toda lincada."*

A planilha original foi concebida como um **Mega-Painel Vertical Contínuo** na folha 1, onde blocos modulares são empilhados no eixo $Y$ (linhas 1 a 310) e conectados por **células-âncora de referência cruzada**.

```mermaid
flowchart TD
    subgraph MegaPainel["Folha 1: Mega-Painel Vertical Contínuo"]
        S1["Seção 01: Identificação & Localização (B2:E6)"]
        S2["Seção 02: Mercado, Capacidade & Receitas (B8:H14) ➔ GR3"]
        S3["Seção 03: Investimento Fixo: Obras e Máquinas (B16:F60)"]
        S4["Seção 04: Móveis & Instalações Administrativas ➔ Link D3"]
        S5["Seção 05: Financiamento FNO & Amortização ➔ Links GV9 e GX9"]
        S6["Seção 06: Insumos, Matéria-Prima & Giro de Estoque ➔ Link FC14"]
        S7["Seção 07: Quadro de Pessoal & Encargos CLT (B112:G140)"]
        S8["Seção 08: DRE Projetada de 6 Anos (B142:H175)"]
        S9["Seção 09: Necessidade de Capital de Giro (NCG)"]
        S10["Seção 10: Fluxo de Caixa Livre Operacional (FCL)"]
        S11["Seção 11: Pontos de Equilíbrio (PEO / PEF) ➔ Link HU12"]
        S12["Seção 12: Indicadores de Retorno (VPL, TIR, Payback)"]
        S13["Seção 13: Matriz de Usos e Fontes (Invariante Contábil)"]
        S14["Seção 14: Enquadramento FNO, BNDES & Incentivos Estaduais"]
    end

    S4 -.->|"Consolida Móveis em D3"| S13
    S3 -.->|"Obras & Máquinas"| S13
    S6 -.->|"Estoque FC14 alimenta Giro"| S9
    S9 -.->|"Giro Próprio e Financiado"| S13
    S5 -.->|"Serviço da Dívida GV9/GX9"| S10
    S8 -.->|"EBITDA & Lucro Líquido"| S10
    S10 -.->|"Fluxo Descontado"| S12
    S8 -.->|"Margem de Contribuição"| S11
```

---

## 2. As Células-Âncora Fundamentais e a Topologia de Links

No modelo em painel vertical, determinadas células exercem o papel de "pontes inter-seções":

| Célula-Âncora | Seção de Origem | Seção de Destino | Papel no Modelo Financeiro | Status da Auditoria / Correção |
| :--- | :--- | :--- | :--- | :--- |
| **`D3`** | Seção 04 (Móveis) | Seção 13 (Usos & Fontes) | Totaliza os investimentos em mobiliário e informática, alimentando o subtotal de CAPEX administrativo. | Mapeado diretamente no schema MVPS `moveis_utensilios_total_rs`. |
| **`GR3`** | Seção 02 (Mercado) | Seção 08 (DRE) / Seção 11 (PEF) | Receita Operacional Bruta (ROB) do Ano 1 de partida do projeto. | Base da projeção com curvas de maturação industrial (60% a 100%). |
| **`FC14`** | Seção 06 (Insumos) | Seção 09 (NCG) | Dimensionamento do estoque de matéria-prima no capital de giro inicial. | **Anomalia 3 corrigida:** reduziu 15 dias para 1 dia calibrado conforme perecibilidade da carne. |
| **`GV9`** | Seção 05 (Financiamento) | Seção 10 (Fluxo de Caixa) | Parcela de amortização anual e juros devidos ao Banco da Amazônia. | **Anomalia 1 corrigida:** eliminou o deslocamento de coluna que duplicava juros no Ano 1 de amortização. |
| **`GX9`** | Seção 05 (Financiamento) | Seção 10 (Fluxo de Caixa) | Saldo devedor residual do financiamento ao longo dos anos de vigência. | Saldo converge exatamente a zero no ano terminal do financiamento. |
| **`HU12`** | Seção 11 (Ponto de Equilíbrio) | Terminais & Relatórios | Ponto de Equilíbrio Financeiro (PEF) do Ano 2 pós-carência. | **Anomalia 4 corrigida:** recuperada referência ao ano corrente, evitando distorção de solvência. |

---

## 3. O Paradigma K-Dense AI (Knowledge-Dense Cognitive Architecture)

Para operar de forma autônoma sobre modelos financeiros e de engenharia sem incorrer em alucinações de LLMs, o projeto Desenvolve TO adotou o padrão **K-Dense AI** (`https://github.com/K-Dense-AI`):

### 3.1. O que é Knowledge Density (Densidade de Conhecimento)?
Em vez de depender de prompts conversacionais genéricos, a arquitetura K-Dense encapsula todo o conhecimento técnico em componentes com:
1. **Tipagem e Schemas Rígidos:** Dataclasses e Pydantic para validar entradas e saídas.
2. **Determinismo Algorítmico:** Fórmulas financeiras executadas via Python puro (sem chamadas cegas a LLMs para fazer contas).
3. **Invariantes e Assertion Guards:** Condições de contorno matemáticas que quebram o fluxo imediatamente se violadas (ex: $\text{Usos} \neq \text{Fontes}$ ou resíduo centesimal $> 0,01$).
4. **Desacoplamento em DAGs (Grafos Acíclicos Direcionados):** As dependências entre variáveis são resolvidas em ordem topológica garantida.

### 3.2. Decomposição das 14 Seções em "Abas Virtuais"
No módulo `src/sheet_sections.py`, cada seção da planilha original é tratada como uma unidade modular contendo:
- Metadados formais (`id`, `numero`, `titulo`, `nome_aba_virtual`).
- Células-âncora reais e coordenadas de bounding box.
- Nós-raiz humanos requeridos (apenas os 22 nós MVPS).
- KPIs e variáveis intermediárias produzidas.
- Alertas de anomalias da planilha legada.
- Explicação didática para visualização pelo proponente e analistas bancários.

---

## 4. Benefícios para a Experiência do Usuário e Agentes de IA

1. **Para os Agentes Autônomos (Devin, Claude, Gemini, SWE):**
   - Sabem exatamente a qual seção uma determinada célula pertence através de `get_section_by_cell("D3")`.
   - Não precisam recalcular dependências circulares nem perguntar ao usuário dados que pertencem a seções intermediárias.
2. **Para os Empreendedores Tocantinenses e Consultores de Crédito:**
   - Navegam no sistema visualizando as seções como abas familiares de um software bancário moderno.
   - Compreendem a função de cada número através dos cards didáticos integrados em cada bloco virtual.
3. **Para os Bancos Operadores (BASA, BNDES):**
   - Transparência absoluta na rastreabilidade dos números, com memória de cálculo célula a célula e conformidade estrita aos regulamentos do FNO 2026.
