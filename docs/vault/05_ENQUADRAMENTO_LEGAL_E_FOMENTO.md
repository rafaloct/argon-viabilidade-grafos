# 05. Matriz de Enquadramento Legal e Linhas de Fomento

## 1. Visão Geral do Módulo `src/legal.py`

O motor de viabilidade do **Desenvolve TO** automatiza o enquadramento societário, tributário e bancário das empresas, garantindo que o plano de negócios chegue ao comitê de crédito perfeitamente fundamentado nas leis federais e estaduais vigentes:

```
+---------------------------------------------------------------------------------------------------+
|                                 INPUTS EMPRESARIAIS (ROB + UF + SETOR)                           |
+---------------------------------------------------------------------------------------------------+
                                                  │
                  ┌───────────────────────────────┴───────────────────────────────┐
                  ▼                                                               ▼
+-----------------------------------+                           +-----------------------------------+
|  ENQUADRAMENTO POR PORTE          |                           |  ENQUADRAMENTO POR LINHA/FUNDO    |
|  • LC nº 123/2006 (ME / EPP)      |                           |  • Lei nº 7.827/1989 (FNO / FCO)  |
|  • Porte BNDES (Pequena a Grande) |                           |  • Lei nº 13.999/2020 (Pronampe)  |
|  • Regime Tributário Ótimo        |                           |  • FINEP Inovacred (CT&I)         |
+-----------------------------------+                           +-----------------------------------+
```

---

## 2. As Linhas de Financiamento Analisadas

### 1. FNO — Fundo Constitucional de Financiamento do Norte (Lei nº 7.827/1989)
- **Área Geográfica:** Privativo dos 7 estados da Região Norte (Tocantins, Pará, Amazonas, Rondônia, Acre, Amapá, Roraima).
- **Instituição Administradora:** Banco da Amazônia S.A. (BASA) e repassadores credenciados (Sicredi, Sicoob, Bradesco, Banco do Brasil).
- **Principais Modalidades:**
  - *FNO Amazônia Empresarial:* Construção civil industrial, aquisição de máquinas pesadas, tecnologia e veículos utilitários.
  - *FNO Agroindústria:* Beneficiamento de carnes, leite, grãos, pescados, frutas e sementes.
  - *FNO Energia Verde:* Usinas solares fotovoltaicas, biogás e eficiência energética.
- **Condições Operacionais (Programação FNO 2026):**
  - Financiamento de até **100% dos investimentos fixos** em municípios prioritários da PNDR (ou 80% nos pólos).
  - Financiamento de **Giro Associado** de até 30% do total investido.
  - Carência de até **3 a 5 anos** e amortização em até **12 a 20 anos**.
  - **Bônus de Adimplência:** Redução contratual de até 15% nos juros para parcelas quitadas estritamente na data de vencimento.

### 2. Pronampe — Programa Nacional de Apoio às Micro e Pequenas Empresas (Lei nº 13.999/2020)
- **Público-Alvo:** Microempresas (ME) com faturamento até R$ 360 mil e Empresas de Pequeno Porte (EPP) até R$ 4,8 milhões.
- **Mecanismo de Garantia:** Aval do **FGO (Fundo Garantidor de Operações)**, cobrindo até 85% a 100% do risco de crédito perante as instituições financeiras.
- **Aplicação Típica:** Giro puro ou pequenos investimentos em modernização de processos, ideal para empresas que não possuem garantias reais hipotecárias suficientes para o FNO.

### 3. BNDES — Banco Nacional de Desenvolvimento Econômico e Social
- **BNDES Finame:** Financiamento de máquinas e equipamentos novos de fabricação nacional com Código Finame (CFI) cadastrado no BNDES.
- **BNDES Crédito Pequenas Empresas:** Linha rápida para capital de giro e suporte ao crescimento de micro, pequenas e médias empresas.
- **BNDES Automático:** Projetos de implantação, expansão e modernização de empresas industriais de médio e grande porte.

### 4. FINEP — Financiadora de Estudos e Projetos (Inovacred e Finep Mais Inovação)
- **Critério de Elegibilidade:** O projeto deve conter componente explícito de Pesquisa, Desenvolvimento e Inovação (PD&I), como digitalização de processos industriais, formulações biológicas inovadoras ou patentes.
- **Condições:** Taxas altamente subsidiadas (TR + spread reduzido ou subvenção econômica a fundo perdido para parcerias com universidades).

---

## 3. Classificação de Portes Empresariais

A tabela a seguir consolida as réguas de enquadramento implementadas em `src/legal.py`:

| Porte da Empresa | Teto de Faturamento Anual (ROB) | Linhas de Fomento Preferenciais | Exigência Mínima de Contrapartida Própria |
| :--- | :--- | :--- | :--- |
| **Microempresa (ME)** | Até R$ 360.000,00 | Pronampe, FNO Amazônia MPE, BNDES Giro | 0% a 10% (PNDR) / 20% (Padrão) |
| **Empresa de Pequeno Porte (EPP)** | R$ 360.000,01 a R$ 4.800.000,00 | FNO Amazônia Empresarial, Pronampe, Finame | 10% a 20% |
| **Média Empresa (Pequeno-Médio BNDES)** | R$ 4.800.000,01 a R$ 16.000.000,00 | FNO Empresarial, BNDES Automático, FINEP | 20% a 30% |
| **Média Empresa (Médio BNDES)** | R$ 16.000.000,01 a R$ 90.000.000,00 | FNO Corporativo, BNDES Finame | 20% a 35% |
| **Média-Grande Empresa** | R$ 90.000.000,01 a R$ 300.000.000,00 | FNO Grandes Empresas, Consórcios BNDES | 30% a 40% |
| **Grande Empresa** | Acima de R$ 300.000.000,00 | BNDES Direto, Debêntures Incentivadas, FNO | 40% a 50% |

---

## 4. Legislação Tributária e Incentivos Fiscais no Tocantins

### Incentivos Estaduais do Governo do Tocantins
1. **PROSPERAR (Lei Estadual nº 1.385/2003):**
   - Concede crédito presumido de até **75% do ICMS a recolher** para novas plantas industriais ou expansões no estado.
   - O projeto elaborado pelo Desenvolve TO inclui este benefício na linha de deduções de vendas da DRE, reduzindo drasticamente o desembolso fiscal no período de carência.
2. **PROINDÚSTRIA (Lei Estadual nº 1.201/2000):**
   - Isenção ou diferimento de ICMS na aquisição de máquinas e matérias-primas agropecuárias destinadas à industrialização interna no Tocantins.

### Transição para a Reforma Tributária (IBS / CBS — EC nº 132/2023)
O motor já projeta a substituição dos tributos sobre o consumo:
- Extinção gradual de PIS/COFINS e ICMS.
- Introdução da **CBS (Contribuição sobre Bens e Serviços - Federal)** e do **IBS (Imposto sobre Bens e Serviços - Estadual/Municipal)** sob o princípio da não-cumulatividade plena no destino da mercadoria.

