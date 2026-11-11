# 09. Revisão Sistemática das Políticas de Desenvolvimento Regional (PNDR, FNO, PROSPERAR e Tocantins 2045)

## 1. Visão Geral e Propósito

Este documento estabelece a revisão sistemática das políticas públicas de desenvolvimento regional aplicadas ao Estado do Tocantins. O objetivo central é fornecer aos agentes de IA e projetistas as diretrizes regulatórias e metodológicas para **otimizar a estrutura de capital, maximizar os benefícios fiscais e acelerar a aprovação de crédito** de projetos empresariais perante o Banco da Amazônia (BASA), BNDES e o Governo do Estado do Tocantins.

---

## 2. O Marco Federal: A Política Nacional de Desenvolvimento Regional (PNDR)

A Política Nacional de Desenvolvimento Regional, instituída pelo **Decreto Federal nº 9.810/2019**, orienta a alocação de recursos da União e dos Fundos Constitucionais para combater desigualdades territoriais.

### 2.1 Tipologia Municipal PNDR no Tocantins

A PNDR classifica os 139 municípios tocantinenses em 3 categorias centrais com base no cruzamento de **Renda Familiar Per Capita** e **Dinamismo Econômico**:

```mermaid
graph TD
    subgraph TipologiaPNDR["Tipologia PNDR no Tocantins"]
        T1["1. Baixa Renda / Baixo Dinamismo<br/>(116 municípios: Bico do Papagaio, Jalapão, Sudeste)<br/>• Araguatins, Mateiros, Dianópolis, Taguatinga"]
        T2["2. Média Renda / Dinamismo Intermediário<br/>(21 municípios: Eixo da FNS e Rodovia BR-153)<br/>• Porto Nacional, Paraíso, Colinas, Guaraí, Gurupi"]
        T3["3. Alta Renda / Alto Dinamismo<br/>(2 polos econômicos estaduais)<br/>• Palmas e Araguaína"]
    end

    subgraph BeneficiosBancarios["Reflexos Operacionais no FNO / BASA"]
        B1["• Financiamento de até 100% dos Investimentos Fixos<br/>• Giro Associado de até 35%<br/>• Bônus de Adimplência de 15% nos Juros<br/>• Carência estendida para até 48 a 60 meses"]
        B2["• Financiamento de até 90% a 100% dos Fixos<br/>• Giro Associado de até 30%<br/>• Carência de até 36 meses"]
        B3["• Financiamento de até 80% dos Fixos<br/>• Contrapartida própria obrigatória de no mínimo 20%<br/>• Giro Associado de até 25%"]
    end

    T1 --> B1
    T2 --> B2
    T3 --> B3
```

### 2.2 Regra de Ouro do Artigo 159 da Constituição Federal
O Fundo Constitucional de Financiamento do Norte (**FNO** / Lei nº 7.827/1989) tem **prioridade legal compulsória** para empreendimentos localizados em municípios de Baixa Renda da PNDR, garantindo dotação orçamentária reservada e taxas de juros protegidas de oscilações da política monetária.

---

## 3. As Políticas Estaduais de Incentivo Fiscal e Atração de Investimentos (Tocantins)

O Governo do Tocantins oferece um dos regimes de atração industrial e agroindustrial mais competitivos do Brasil Central e da Amazônia Legal:

### 3.1 Programa PROSPERAR (Lei Estadual nº 1.385/2003)
- **Objeto:** Financiamento com subsídio do ICMS incremental para instalação, modernização ou reativação de indústrias no estado.
- **Mecânica Operacional:** Financiamento de até **75% do ICMS apurado** pelo prazo de até 15 anos, com carência de até 5 anos e amortização com índice subsidiado.
- **Impacto no Grafo DAG do Projeto:**
  - Em vez de recolher a alíquota nominal de 17% ou 12% sobre as saídas tributadas, a empresa financia até 75% desse valor via Fundo PROSPERAR.
  - A alíquota efetiva de desembolso no caixa cai para **~3% a 4,25%**, liberando até centenas de milhares de reais em caixa livre operacional já no primeiro ano pós-partida.

### 3.2 Programa PROINDÚSTRIA (Lei Estadual nº 1.201/2000)
- **Objeto:** Concessão de crédito presumido de ICMS para indústrias de transformação agropecuária (frigoríficos, charqueadas, laticínios, beneficiamento de grãos e derivados de mandioca).
- **Mecânica Operacional:** Redução da carga tributária líquida efetiva para **até 1% ou 2%** sobre o faturamento, premiando a verticalização dentro do território tocantinense.

### 3.3 Zoneamento Ecológico-Econômico (ZEE-TO / Lei Estadual nº 1.396/2003)
O ZEE-TO orienta a ocupação do solo em consonância com as bacias hidrográficas dos rios Tocantins e Araguaia:
- **Zona de Consolidação Agropecuária (ZCA):** Áreas antropizadas ao longo do corredor da BR-153 e da FNS, onde a conversão para lavoura de grãos e agroindústria conta com licenciamento ambiental prioritário e dispensas de compensações gravosas.
- **Bacia Arrozeira do Rio Formoso:** Modelo de irrigação por inundação controlada e terraceamento.
- **Projeto Manuel Alves (Dianópolis/Porto Alegre):** Fruticultura irrigada de alta eficiência hídrica (microaspersão e gotejamento).

---

## 4. Oportunidades Integradas ao Motor do Desenvolve TO

O módulo algorítmico `src/regional_policies.py` traduz essas políticas em **vantagens competitivas automáticas** durante a modelagem do projeto:

| Política Regional | Parâmetro no Projeto | Impacto Algorítmico no Grafo DAG |
| :--- | :--- | :--- |
| **PNDR Baixa Renda** | `municipio` classificado como prioritário | Alavanca `pct_financiamento_fomento` para **100%** e `pct_capital_giro_associado` para **35%**, eliminando necessidade de caixa próprio para itens fixos. |
| **Bônus de Adimplência FNO** | Pagamento pontual de parcelas | Aplica desconto de **15% na taxa de juros anual** pós-carência, recalculando o serviço da dívida e elevando o VPL. |
| **PROSPERAR / PROINDÚSTRIA** | Seleção de incentivo estadual | Reduz `aliquota_icms_vendas` efetiva de 17% para **3%**, gerando impacto positivo imediato na Margem de Contribuição e no PEF. |
| **Score Regional Tocantins 2045** | Indicadores de emprego, ZEE e vetor | Calcula o **Score de Prioridade de Crédito (0 a 100)** e emite a **Justificativa Socioeconômica Formal** exigida pelo comitê do BASA. |

---

## 5. O Score de Impacto Regional e Alinhamento Estratégico

O algoritmo de pontuação avalia 4 dimensões ponderadas:

$$\text{Score Regional} = 0.30 \cdot S_{\text{Emprego}} + 0.30 \cdot S_{\text{PNDR}} + 0.20 \cdot S_{\text{Verticalizacao}} + 0.20 \cdot S_{\text{Sustentabilidade}}$$

1. **$S_{\text{Emprego}}$ (Geração de Emprego / Custo por Vaga):**
   - R$ investido por emprego gerado comparado à meta histórica do PROGER-TO (US$ 1.000 / R$ 5.500 por vaga). Projetos com alta intensidade de mão de obra direta (frigoríficos, confecções) pontuam no topo.
2. **$S_{\text{PNDR}}$ (Vulnerabilidade Territorial):**
   - Baixa Renda: 100 pontos; Média Renda: 75 pontos; Alta Renda: 50 pontos.
3. **$S_{\text{Verticalizacao}}$ (Agregação de Valor Industrial):**
   - Transformação primária e secundária (beneficiamento local de gado, peixe ou soja): 100 pontos; comércio/serviços: 60 pontos.
4. **$S_{\text{Sustentabilidade}}$ (ABC+ e Energia Limpa):**
   - Presença de energia solar, biogás ou certificação de baixo carbono: 100 pontos; padrão: 70 pontos.

Projetos com **Score $\ge 80$** recebem a chancela de **"Prioridade Alta / Fomento Estratégico Tocantins 2045"**, gerando parecer socioeconômico favorável anexado automaticamente à Carta Consulta e ao Projeto Definitivo.
