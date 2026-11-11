# 04. Cards Didáticos e Curiosidades sobre os Cálculos Financeiros

Este documento reúne o acervo pedagógico do **Desenvolve TO**. Ele foi formulado para desmistificar a matemática financeira e contábil tanto para o pequeno empreendedor do interior do Tocantins quanto para analistas bancários, pesquisadores universitários e agentes autônomos de IA.

---

## 💡 Card 1: VPL (Valor Presente Líquido) — A Máquina do Tempo do Dinheiro

> **"R$ 100.000 hoje valem muito mais do que R$ 100.000 daqui a cinco anos."**

### A Intuição Financeira
Se você tem R$ 100 mil hoje, você pode aplicá-los em títulos do Tesouro Selic, no Banco da Amazônia ou no seu próprio negócio, auferindo rendimentos ao longo dos meses. Receber R$ 100 mil no 5º ano significa que a inflação corroeu seu poder de compra e você perdeu o custo de oportunidade de investir esse dinheiro.

### A Equação Matemática
Para avaliar se um projeto realmente cria riqueza econômica acima de uma aplicação segura, o motor DAG calcula o **VPL**:

$$\text{VPL} = -I_0 + \sum_{t=1}^{n} \frac{\text{FC}_t}{(1 + \text{TMA})^t}$$

Onde:
- $I_0$: Investimento inicial no Ano 0 (saída de caixa para obras, máquinas e instalações).
- $\text{FC}_t$: Saldo de caixa livre operacional gerado no ano $t$.
- $\text{TMA}$: Taxa Mínima de Atratividade do empreendedor (adotamos 12% a.a. como padrão de mercado).
- $t$: Período no tempo ($t \in [1..n]$).

### O Veredito do Banco
- **$\text{VPL} > 0$:** O projeto remunera todo o capital investido, paga os empréstimos bancários, cobre a TMA e ainda gera riqueza excedente líquida. **Aprovado!**
- **$\text{VPL} = 0$:** O projeto empata com a melhor alternativa de mercado.
- **$\text{VPL} < 0$:** O projeto destrói capital. Seria financeiramente mais vantajoso deixar o dinheiro rendendo no banco.

---

## 💡 Card 2: TIR (Taxa Interna de Retorno) — A Raiz Oculta e o Algoritmo de Newton-Raphson

> **"Qual é a rentabilidade intrínseca máxima que o seu empreendimento entrega ao ano?"**

### A Intuição Financeira
A TIR é exatamente a taxa de juros que faz o $\text{VPL}$ do projeto ser igual a zero. Ela representa a rentabilidade percentual intrínseca do negócio: enquanto a taxa do empréstimo (ex.: FNO a 8% a.a.) for inferior à TIR (ex.: 35% a.a.), a alavancagem financeira joga a favor do empreendedor.

### A Curiosidade Matemática: Por que precisamos de um algoritmo numérico?
A equação da TIR é um polinômio de grau $n$:

$$-I_0 + \frac{\text{FC}_1}{(1 + \text{TIR})^1} + \frac{\text{FC}_2}{(1 + \text{TIR})^2} + \dots + \frac{\text{FC}_n}{(1 + \text{TIR})^n} = 0$$

Pelo famoso **Teorema de Abel-Ruffini** da álgebra moderna, equações polinomiais de grau 5 ou superior **não possuem fórmula analítica fechada** (como a fórmula de Bhaskara para o 2º grau).

Por isso, o motor `FinancialViabilityDAG` em `src/engine.py` implementa o **Método Numérico de Newton-Raphson**:

$$\text{TIR}_{k+1} = \text{TIR}_k - \frac{f(\text{TIR}_k)}{f'(\text{TIR}_k)}$$

Onde a derivada analítica do fluxo de caixa descontado em relação à taxa é:

$$f'(\text{TIR}) = -\sum_{t=1}^{n} \frac{t \cdot \text{FC}_t}{(1 + \text{TIR})^{t+1}}$$

O algoritmo converge para a taxa exata com precisão de $10^{-6}$ em menos de 10 iterações (milissegundos no servidor).

### A Armadilha da TIR do Período vs TIR Anualizada
Na planilha legada, a TIR era calculada sobre a soma de 6 anos acumulados, gerando números astronômicos (ex.: 340%). O **Desenvolve TO** calcula a **TIR Anual Equivalente**:

$$\text{TIR}_{\text{anual}} = (1 + \text{TIR}_{\text{período}})^{1/n} - 1$$

Isso fornece ao banco e ao empresário o rendimento anual real comparável à Taxa Selic e ao CDI.

---

## 💡 Card 3: PEO vs PEF — O "Termômetro de Sobrevivência" que o Analista Bancário Olha Primeiro

> **"Quanto eu preciso faturar no mínimo para não fechar as portas e não dar calote no banco?"**

### Ponto de Equilíbrio Operacional (PEO)
É o volume de receita necessário para cobrir todos os custos operacionais (matéria-prima, energia, salários, manutenção e impostos), sem sobrar nada para o lucro, mas sem gerar prejuízo contábil:

$$\text{PEO (R\$)} = \frac{\text{Custos Fixos Totais}}{\text{Margem de Contribuição Relativa}}$$

$$\text{Margem de Contribuição Relativa} = \frac{\text{Receita Operacional Bruta} - \text{Custos Variáveis}}{\text{Receita Operacional Bruta}}$$

### Ponto de Equilíbrio Financeiro (PEF)
Aqui entra o divisor de águas da aprovação de crédito: para a empresa continuar viva, ela não precisa apenas pagar custos operacionais; ela **precisa pagar as parcelas de amortização do empréstimo bancário**!

$$\text{PEF (R\$)} = \frac{\text{Custos Fixos Totais} + \text{Amortização Principal da Dívida}}{\text{Margem de Contribuição Relativa}}$$

### A Regra de Ouro da Análise Bancária
$$\text{Faturamento Projetado} > \text{PEF} > \text{PEO}$$

Se no 2º ano (quando termina a carência do FNO) a receita estimada for de R$ 2,5 milhões e o PEF calculado for de R$ 2,8 milhões, o analista do Banco da Amazônia sabe com certeza matemática que a empresa entrará em inadimplência. O motor do **Desenvolve TO** avisa isso na tela em tempo real, permitindo reescalonar o prazo antes de submeter a proposta!

---

## 💡 Card 4: Usos e Fontes — A Balança Sagrada da Contabilidade de Projetos

> **"Não existe geração espontânea de recursos: para cada Real investido em um equipamento, deve haver exatamente um Real oriundo do banco ou do bolso do sócio."**

### A Invariante Contábil
A matriz de Usos e Fontes de um projeto é regida pela identidade absoluta:

$$\sum \text{Usos} \equiv \sum \text{Fontes}$$

```
+----------------------------------------+   +----------------------------------------+
|               USOS (O QUE?)            |   |             FONTES (DE ONDE?)          |
+----------------------------------------+   +----------------------------------------+
| 1. Investimento Fixo (Obras/Máquinas)  |   | 1. Financiamento FNO (Banco da Amazônia|
| 2. Custo de Elaboração do Projeto (2%) | = | 2. Financiamento Pronampe / BNDES      |
| 3. Capital de Giro Associado Inicial   |   | 3. Capital Próprio dos Sócios          |
| 4. Terreno Já Realizado (Integralizado)|   | 4. Terreno Integralizado no Capital    |
+----------------------------------------+   +----------------------------------------+
```

Se houver uma diferença de R$ 0,01 entre Usos e Fontes, o sistema de auditoria dos bancos integrados ao BACEN rejeita o arquivo XML/PDF no ato do protocolo. O Desenvolve TO calcula a contrapartida de capital próprio de forma residual exata:

$$\text{Capital Próprio Residual} = \text{Usos Totais} - (\text{Financiamentos Aprovados} + \text{Terceiros})$$

---

## 💡 Card 5: Capital de Giro (NCG) — Por que Empresas com Lucro Alto Quebram?

> **"Vender muito a prazo e demorar para receber mata mais empresas no Tocantins do que a falta de clientes."**

### O Paradoxo do Crescimento
Quando uma indústria de charque ou laticínio do Tocantins cresce e fatura mais, ela precisa comprar mais gado ou leite à vista ou em prazo curto (ex.: 7 dias), mas vende para redes de supermercados em 30, 60 ou 90 dias. 

Durante esse intervalo, a empresa tem lucro contábil na DRE, mas **seu caixa está zerado** porque o dinheiro está preso nas prateleiras dos clientes e no estoque.

### O Cálculo do Ciclo Financeiro no Motor
$$\text{Necessidade de Capital de Giro (NCG)} = \text{Contas a Receber (Clientes)} + \text{Estoques de Insumos/Produtos} - \text{Fornecedores a Pagar}$$

$$\text{Contas a Receber} = \text{Receita Bruta} \times \frac{\text{Prazo Médio de Vendas (dias)}}{360}$$

$$\text{Estoque de MP} = \text{Consumo Anual de Insumos} \times \frac{\text{Prazo de Estocagem (dias)}}{360}$$

No Desenvolve TO, a variação anual de giro ($\Delta \text{NCG}$) entra descontando o fluxo de caixa, e o **Giro Associado Inicial** é incluído no limite de financiamento do FNO, impedindo que a empresa nasça sem fôlego de tesouraria.

---

## 💡 Card 6: FNO e a Geografia Constitucional — O Tocantins no Coração da Amazônia Legal

> **"Por que o Tocantins acessa o FNO e não o FCO?"**

Quando o Estado do Tocantins foi criado pela Constituição Federal de 1988 a partir do desmembramento do norte de Goiás, o legislador constituinte reconheceu sua identidade amazônica e o incluiu na **Amazônia Legal**.

Pelo artigo 159, inciso I, alínea "c" da Constituição Federal e pela **Lei nº 7.827/1989**:
- **3% da arrecadação do IPI e do IR** são destinados obrigatoriamente aos Fundos Constitucionais de Financiamento do Norte (**FNO** - 0,6%), Nordeste (**FNE** - 1,8%) e Centro-Oeste (**FCO** - 0,6%).
- O Tocantins é atendido privativamente pelo **FNO**, cuja gestão e operacionalização cabem ao **Banco da Amazônia S.A. (BASA)**.
- O FNO oferece taxas substancialmente mais baixas do que o crédito comercial tradicional, carência de até 3 a 5 anos e amortização em até 12 a 20 anos para investimentos agroindustriais prioritários no interior do estado.

