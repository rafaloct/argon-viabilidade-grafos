---
name: financial-engineering
description: >-
  Use esta skill para modelagem financeira, cálculo de viabilidade econômica (VPL,
  TIR com Newton-Raphson, Payback Descontado, PEO, PEF), análise de sensibilidade
  (Tornado) e simulação estocástica de risco de crédito (Monte Carlo) no Desenvolve TO.
---

# Skill: Engenharia Financeira e Modelagem DAG (Desenvolve TO)

Esta skill define as regras matemáticas estritas, invariantes contábeis e algoritmos numéricos para modelagem de viabilidade econômico-financeira de projetos industriais e agroindustriais.

## 1. As Quatro Invariantes Numéricas Fundamentais

Qualquer cálculo ou extensão deste módulo deve preservar:

1. **Invariante de Equilíbrio de Usos e Fontes:**
   $$\sum \text{Usos} \equiv \sum \text{Fontes}$$
   $$\text{Investimento Fixo} + \text{Giro Associado} + \text{Taxa Projeto} \equiv \text{Financiamento FNO} + \text{Capital Próprio Residual} + \text{Terceiros}$$
2. **Determinismo Numérico e Paridade Histórica:**
   O modo legado (`corrigir_bugs_planilha_legada=False`) em `src/engine.py` deve reproduzir exatamente os valores históricos da planilha `anexo 3 planilhas para apoio de elaboração a projetos empresariais.xls`.
3. **Causalidade Temporal Estrita:**
   O serviço da dívida (juros e amortização) e o capital de giro devem indexar estritamente o ano corrente $t \in [1..n]$, eliminando deslocamentos de colunas.
4. **Precisão Centesimal em Moeda:**
   Valores monetários de fechamento não podem apresentar resíduos acima de R$ 0,01.

## 2. Equações e Algoritmos Padrão

### Valor Presente Líquido (VPL)
$$\text{VPL} = -I_0 + \sum_{t=1}^{n} \frac{\text{FC}_t}{(1 + \text{TMA})^t}$$
- Taxa Mínima de Atratividade ($\text{TMA}$) padrão: 12% ao ano (ajustável pelo usuário).

### Taxa Interna de Retorno (TIR) via Newton-Raphson
Pelo Teorema de Abel-Ruffini, polinômios de grau $n \ge 5$ exigem solução numérica iterativa:
$$\text{TIR}_{k+1} = \text{TIR}_k - \frac{f(\text{TIR}_k)}{f'(\text{TIR}_k)}$$
Onde a derivada analítica do fluxo descontado é:
$$f'(\text{TIR}) = -\sum_{t=1}^{n} \frac{t \cdot \text{FC}_t}{(1 + \text{TIR})^{t+1}}$$
- Convergência: tolerância $10^{-7}$ em $< 15$ iterações.
- Anualização: $\text{TIR}_{\text{anual}} = (1 + \text{TIR}_{\text{período}})^{1/n} - 1$.

### Pontos de Equilíbrio
- **Operacional (PEO):** $\text{PEO} = \frac{\text{Custos Fixos Totais}}{\text{Margem de Contribuição Relativa}}$
- **Financeiro (PEF):** $\text{PEF} = \frac{\text{Custos Fixos Totais} + \text{Amortização Principal da Dívida}}{\text{Margem de Contribuição Relativa}}$

### Análise de Sensibilidade & Tornado (Milestone M13)
- Variar parâmetros críticos em $\pm 10\%$ e $\pm 20\%$.
- Calcular elasticidade: $\varepsilon = \frac{\Delta \text{VPL} / \text{VPL}_{base}}{\Delta X / X_{base}}$.
- Classificar variáveis por amplitude decrescente de impacto no VPL.

### Simulação de Monte Carlo (Milestone M15)
- Executar $N \ge 300$ iterações com perturbações triangulares em preço de venda ($\pm 15\%$), matéria-prima ($\pm 15\%$) e ramp-up ($\pm 5\%$).
- Extrair: Média, Desvio Padrão, Percentis (P5 a P95), $\text{Prob}(VPL > 0)$ e $\text{VaR}_{95\%} = \max(0, \text{VPL}_{base} - P5)$.

## 3. Procedimento de Validação Rápida

Sempre que alterar regras financeiras, execute:
```bash
python -m src.cli --self-test
python3 -m pytest tests/test_engine.py tests/test_sensitivity.py tests/test_monte_carlo.py -v
```
