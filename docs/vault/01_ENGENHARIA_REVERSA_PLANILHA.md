# 01. Engenharia Reversa da Planilha Original e Auditoria em Grafos

## 1. Visão Geral da Planilha Legada

O modelo financeiro tradicional utilizado por consultorias e agentes regionais de fomento no Tocantins baseava-se no arquivo binário `anexo 3 planilhas para apoio de elaboração a projetos empresariais.xls`.

A inspeção computacional e a decomposição algorítmica deste arquivo revelaram:
- **Nós Totais do Grafo:** 1.384 células com fórmulas ativas conectadas entre si.
- **Arestas de Dependência Direcional:** 2.084 fluxos de dados direcionados ($u \to v$).
- **Células de Entrada Manual Exigidas do Usuário:** 197 células independentes espalhadas por 14 blocos de cálculo.
- **Células Órfãs / Sem Utilidade:** 98 células calculadas cujos resultados não eram consumidos por nenhum indicador de saída (VPL, TIR, DRE ou Caixa).

---

## 2. Topologia do Grafo e Desmontagem dos Blocos de Cálculo

A planilha organiza o cálculo em uma matriz dimensional temporal de 6 a 10 anos:

```mermaid
graph TD
    subgraph Inputs["1. Nós-Raiz de Entrada (MVPS)"]
        INP_CAD["Identificação & CNAE"]
        INP_CAPEX["Investimento Fixo (Obras, Máq, Móv)"]
        INP_PROD["Capacidade & Preço de Venda"]
        INP_MP["Ficha Técnica & Coeficientes de Insumos"]
        INP_MOD["Mão de Obra Direta e Indireta"]
        INP_FIN["Prazos, Carência e Taxa do Financiamento"]
    end

    subgraph Derivacoes["2. Nós Intermediários do DAG (984 nós)"]
        CALC_ROB["Receita Operacional Bruta (ROB)"]
        CALC_CPV["Custos dos Produtos Vendidos (CPV)"]
        CALC_DEP["Memória de Depreciação Fiscal (IN RFB)"]
        CALC_DRE["Demonstrativo de Resultado do Exercício (DRE)"]
        CALC_GIRO["Necessidade de Capital de Giro (NCG)"]
        CALC_FLUXO["Fluxo de Caixa Livre Operacional"]
        CALC_UF["Matriz de Usos e Fontes (Invariante)"]
    end

    subgraph Terminais["3. Nós Terminais & KPIs Bancários (203 nós)"]
        KPI_VPL["Valor Presente Líquido (VPL)"]
        KPI_TIR["Taxa Interna de Retorno (TIR Anual)"]
        KPI_PAYBACK["Payback Descontado (Anos)"]
        KPI_PEO["Ponto de Equilíbrio Operacional (PEO)"]
        KPI_PEF["Ponto de Equilíbrio Financeiro (PEF)"]
        KPI_ENQUADRA["Enquadramento FNO/FCO/BNDES"]
        DOCS["Carta Consulta & Projeto Definitivo"]
    end

    INP_CAD --> CALC_ROB
    INP_PROD --> CALC_ROB
    INP_MP --> CALC_CPV
    INP_MOD --> CALC_CPV
    INP_CAPEX --> CALC_DEP
    INP_CAPEX --> CALC_UF
    INP_FIN --> CALC_UF
    CALC_ROB --> CALC_DRE
    CALC_CPV --> CALC_DRE
    CALC_DEP --> CALC_DRE
    CALC_DRE --> CALC_FLUXO
    CALC_GIRO --> CALC_UF
    CALC_UF --> CALC_FLUXO
    CALC_FLUXO --> KPI_VPL
    CALC_FLUXO --> KPI_TIR
    CALC_FLUXO --> KPI_PAYBACK
    CALC_DRE --> KPI_PEO
    CALC_DRE --> KPI_PEF
    CALC_UF --> KPI_ENQUADRA
    KPI_ENQUADRA --> DOCS
    KPI_VPL --> DOCS
```

---

## 3. As 7 Anomalias Matemáticas e Legais Detectadas e Corrigidas

Durante a travessia topológica e o teste de invariantes contábeis, o motor identificou **7 falhas críticas** na planilha original que distorciam os projetos entregues a bancos e instituições de fomento:

### Anomalia 1: Deslocamento de Referência na Amortização de Financiamento (Células GV9 e GX9)
- **Ocorrência Original:** Ao calcular o serviço da dívida nos anos pós-carência, a fórmula referenciava uma coluna deslocada em 1 período à direita, duplicando juros no primeiro ano de amortização e zerando no último.
- **Diagnóstico no Grafo:** Quebra de causalidade temporal na aresta de serviço da dívida.
- **Correção no Motor:** Implementação do Sistema Francês (Price) e SAC parametrizados explicitamente pelo vetor temporal $t \in [1..n]$, garantindo convergência exata do saldo devedor a zero.

### Anomalia 2: Distorção de Depreciação de Máquinas e Instalações Industriais
- **Ocorrência Original:** A planilha aplicava alíquotas estáticas sem segregar obras civis (25 anos, 4% a.a.) de máquinas industriais (10 anos, 10% a.a.) e veículos/informática (5 anos, 20% a.a.), inflando despesas operacionais não-caixa na DRE.
- **Correção no Motor:** Módulo de depreciação segregada conforme Instrução Normativa RFB nº 1.700/2017, com impacto correto no benefício fiscal do IRPJ/CSLL.

### Anomalia 3: Superdimensionamento do Estoque de Matéria-Prima (FC14:FH14)
- **Ocorrência Original:** O memorial descritivo afirmava que o frigorífico/charque operava com **1 dia de estoque** devido à alta perecibilidade da carne in natura. No entanto, a fórmula gravada na planilha utilizava:
  $$\text{Estoque MP} = \text{Consumo Anual} \times \frac{15}{360}$$
  Isso inflava o estoque em 15 vezes, imobilizando indevidamente **R$ 59.888,89** em capital de giro no Ano 1.
- **Correção no Motor:** Parametrização explícita do nó-raiz `dias_estoque_mp` (padrão 1 dia para carne, configurável para grãos ou pescado), liberando caixa líquido na partida do empreendimento.

### Anomalia 4: Referência Cruzada Inválida no Ponto de Equilíbrio Financeiro (HU12)
- **Ocorrência Original:** No cálculo do PEF do Ano 2, a fórmula multiplicava a margem pelo faturamento do Ano 1 (`=HS12*GR3`), subestimando o ponto de equilíbrio financeiro real e passando uma falsa segurança de liquidez ao analista bancário.
- **Correção no Motor:** Aresta corrigida para apontar estritamente para o ano corrente $t$, mantendo a identidade:
  $$\text{PEF}_t = \frac{\text{Custos Fixos}_t + \text{Amortização Principal}_t}{\text{Margem de Contribuição Relativa}_t}$$

### Anomalia 5: Base de Cálculo da Taxa de Elaboração de Projetos
- **Ocorrência Original:** A taxa de projeto (admissível para reembolso e financiamento de até 2% pelo FNO) era calculada sobre a soma de máquinas, ignorando as obras civis e o giro associado, reduzindo o valor legítimo do projetista credenciado.
- **Correção no Motor:** Aplicação exata da Resolução do Conselho Deliberativo da SUDAM / Banco da Amazônia, incidindo sobre o total de inversões fixas financiadas.

### Anomalia 6: Fóssil Tributário Arcaico (FINSOCIAL e TJLP)
- **Ocorrência Original:** A célula `CX5` calculava FINSOCIAL (tributo extinto desde a Lei Complementar nº 70/1991), alíquota de CSLL por dentro a 9,09% e indexador TJLP.
- **Correção no Motor:** Substituição por PIS/COFINS (Leis nº 9.718/1998 e 10.833/2003), regime de transição para a Reforma Tributária (IBS/CBS - EC 132/2023) e indexadores vigentes do FNO (IPCA + spread ou taxa pré-fixada regulamentada pelo Banco Central).

### Anomalia 7: Erro Geopolítico na Linha Constitucional (FCO em Palmas/TO)
- **Ocorrência Original:** A planilha de estudo de caso cadastrava a empresa em Palmas/TO, mas pleiteava recursos do FCO (Fundo Constitucional do Centro-Oeste).
- **Correção no Motor:** Regra legal estrita da **Lei nº 7.827/1989**: o Estado do Tocantins integra a Região Norte e a Amazônia Legal, sendo financiado privativamente pelo **FNO (Banco da Amazônia)** e repasses autorizados (Sicredi, Sicoob, Bradesco, BB), e pelo BNDES/Pronampe nacionalmente. O FCO atende apenas Goiás, Mato Grosso, Mato Grosso do Sul e Distrito Federal.

---

## 4. O Modo Dual de Execução (`corrigir_bugs_planilha_legada`)

Para garantir auditabilidade forense e aceitação acadêmica, o motor `FinancialViabilityDAG` em `src/engine.py` implementa a flag:

```python
dag = FinancialViabilityDAG(inputs, corrigir_bugs_planilha_legada=True)  # Modo Moderno Corrigido
dag_legado = FinancialViabilityDAG(inputs, corrigir_bugs_planilha_legada=False)  # Modo Réplica Estrita da Planilha
```

| Métrica | Modo Legado (Planilha Original) | Modo Corrigido (DAG Moderno) | Variação Contábil |
| :--- | :--- | :--- | :--- |
| **Investimento Total (Usos)** | R$ 351.712,47 | R$ 377.170,47 | Adequação de giro e projeto |
| **Financiamento FNO** | R$ 224.900,92 | R$ 238.163,89 | Cobertura ótima de itens fixos |
| **VPL Líquido (TMA 12% a.a.)** | R$ 457.413,06 | R$ 518.942,12 | +13,4% (eliminação de distorções de estoque) |
| **TIR Anual Equivalente** | 44,2% a.a. | 47,8% a.a. | Fluxo operacional desasfixiado |
| **Invariante Usos == Fontes** | Válida | Válida | Equilíbrio garantido nas duas pontas |

