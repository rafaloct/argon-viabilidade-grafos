---
name: kdense-spreadsheet-modeling
description: >-
  Use esta skill para modelagem e auditoria de planilhas complexas com blocos verticais,
  decomposição em seções conceituais (K-Dense Knowledge-Dense Architecture),
  rastreamento de células-âncora (D3, FC14, GV9, HU12) e validação formal de grafos DAG.
---

# Skill: Modelagem e Auditoria K-Dense de Planilhas (K-Dense AI Standard)

Inspirada no ecossistema **K-Dense AI** (`https://github.com/K-Dense-AI`) e na biblioteca `scientific-agent-skills`, esta skill encapsula o método formal de alta densidade cognitiva (Knowledge Density) para transformar planilhas legadas contínuas em Grafos Acíclicos Direcionados (DAGs) estritamente auditáveis, sem alucinações.

---

## 1. O Paradigma do Mega-Painel Vertical Contínuo

Planilhas empresariais complexas de fomento regional (como as do Banco da Amazônia, BNDES e consultorias financeiras) frequentemente **não utilizam múltiplas abas físicas de arquivos**. Em vez disso, organizam-se em um **Mega-Painel Vertical Contínuo** na folha 1, onde cada seção empilhada funciona como uma **aba conceitual virtual**:

```
Folha 1 (Mega-Painel Contínuo)
├── [Seção 01] Identificação & Cadastro Territorial (B2:E6)
├── [Seção 02] Mercado, Produção & Receitas (B8:H14) ─── Link GR3
├── [Seção 03] Investimentos Fixos (Obras Civis & Máquinas)
├── [Seção 04] Móveis e Utensílios ──────────────────── Link D3
├── [Seção 05] Financiamento FNO & Dívida ───────────── Links GV9 e GX9
├── [Seção 06] Custos Diretos & Estoque de MP ───────── Link FC14
├── [Seção 07] Mão de Obra, Salários & Encargos CLT (B112:G140)
├── [Seção 08] DRE Projetada de 6 Anos (B142:H175)
├── [Seção 09] Necessidade de Capital de Giro (NCG)
├── [Seção 10] Fluxo de Caixa Livre do Projeto (FCL)
├── [Seção 11] Pontos de Equilíbrio (PEO / PEF) ──────── Link HU12
├── [Seção 12] Indicadores Terminais (VPL, TIR, Payback)
├── [Seção 13] Matriz Consolidada de Usos e Fontes (Invariante)
└── [Seção 14] Enquadramento FNO, BNDES & Incentivos Fiscais
```

---

## 2. Protocolo K-Dense de Densidade Cognitiva e Decomposição

Ao analisar, enriquecer ou auditar projetos nessa arquitetura, o agente deve seguir rigorosamente os 4 passos do protocolo K-Dense:

### Passo 1: Mapeamento de Células-Âncora e Identificação de Seções
Identificar seções por meio de suas células-âncora fundamentais em `src/sheet_sections.py`:
- **Célula D3:** Subtotal de móveis e utensílios consolidado, alimentando os Usos de Capital Fixo.
- **Célula FC14:** Estoque de matéria-prima no capital de giro (auditar calibração de dias de estocagem).
- **Célula GV9 / GX9:** Serviço da dívida FNO (amortização + juros) e saldo devedor convergente a zero.
- **Célula HU12:** Ponto de Equilíbrio Financeiro (PEF) parametrizado estritamente pelo ano corrente $t$.
- **Célula GR3:** Faturamento operacional bruto do Ano 1 como âncora de projeção.

### Passo 2: Isolamento de Nós-Raiz Humanos (MVPS) vs. Nós Derivados
- Isolar os 22 nós-raiz estritamente humanos (`MinimumViableProjectInputs`).
- Todos os outros 1.171 nós da planilha devem ser calculados deterministicamente pelo grafo DAG.
- **Proibição estrita:** Jamais solicitar ao usuário células calculadas ou intermediárias (alíquotas, taxas de depreciação, fórmulas de juros ou saldos acumulados).

### Passo 3: Verificação de Anomalias Formais (K-Dense Assertion Guard)
Antes de finalizar qualquer cálculo ou resposta, o agente deve verificar se nenhuma das 7 anomalias históricas da planilha legada está presente:
1. Deslocamento temporal em amortização (GV9/GX9).
2. Depreciação uniforme não segregada por vida útil fiscal (RFB 1.700/2017).
3. Superdimensionamento de estoque perecível (FC14: 15 dias vs 1 dia).
4. Referência cruzada de ano defasado no PEF (HU12).
5. Exclusão indevida de itens na taxa de projeto.
6. Inconsistência de caixa mínimo inicial.
7. Omissão de créditos fiscais de insumos.

### Passo 4: Fechamento Invariante de Usos e Fontes
Executar a verificação formal:
$$\text{abs}(\text{Total de Usos} - \text{Total de Fontes}) < 0.01$$
Se a diferença for superior a R$ 0,01, o projeto é matematicamente inconsistente e deve ser balanceado pelo capital próprio residual antes de ser submetido ao comitê de crédito.

---

## 3. Integração com o Código do Sistema

| Ação | Ferramenta / Módulo |
| :--- | :--- |
| Mapear seções do painel vertical | `from src.sheet_sections import list_sheet_sections, get_anchor_cells_map` |
| Executar motor corrigido | `from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs` |
| Validar regressão histórica | `python -m src.cli --self-test` |
| Inspecionar seções via API | `GET /sheet-sections` |
| Importar orçamentos e listas | `from src.importer import parse_csv_project, extract_equipment_list` |

---

## 4. Referências K-Dense AI
- **K-Dense AI Scientific Agents:** Arquiteturas densas em conhecimento formal com auto-verificação determinística.
- **K-Dense AI Scientific Agent Skills:** Padrão modular para skills de engenharia, finanças e ciências exatas.
