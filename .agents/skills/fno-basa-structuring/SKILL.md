---
name: fno-basa-structuring
description: >-
  Use esta skill para estruturação bancária e conformidade regulatória para o FNO
  (Fundo Constitucional do Norte) operado pelo Banco da Amazônia (BASA), BNDES e
  Pronampe, incluindo emissão de Carta Consulta, Projeto Definitivo e protocolo e-FNO.
---

# Skill: Estruturação Bancária e Protocolo Digital e-FNO (BASA)

Esta skill define as regras regulatórias, limites de financiamento por porte e geração de propostas oficiais de crédito perante o **Banco da Amazônia (BASA)** e instituições parceiras.

## 1. Geografia Constitucional e Competência do FNO

Por mandamento do Art. 159, I, 'c' da Constituição Federal de 1988 e da **Lei nº 7.827/1989**:
- O Estado do Tocantins integra privativamente a **Amazônia Legal**.
- Recursos constitucionais operados pelo **Banco da Amazônia S.A. (BASA)**.
- **Regra de Bloqueio:** É estritamente proibido cadastrar solicitações de FCO (Centro-Oeste) ou FNE (Nordeste) para proponentes com domicílio fiscal no Tocantins.

## 2. Enquadramento por Porte e Limites Financiáveis (Programação FNO 2026)

| Porte Empresarial | Receita Operacional Bruta (ROB) | Limite Itens Fixos | Giro Associado Financiável |
| :--- | :--- | :---: | :---: |
| **Microempresa (ME)** | Até R$ 360 mil | Até 100% | Até 35% dos itens fixos |
| **Empresa de Pequeno Porte (EPP)** | R$ 360 mil a R$ 4,8 milhões | Até 100% (PNDR) / 80% (Pólos) | Até 30% dos itens fixos |
| **Médio Porte** | R$ 4,8 milhões a R$ 90 milhões | Até 80% | Até 25% dos itens fixos |
| **Grande Empresa** | Acima de R$ 90 milhões | Até 70% | Até 20% dos itens fixos |

### Diferencial PNDR nos Municípios do Tocantins
- **Municípios Prioritários (Baixa / Média Renda):** Financiamento de até 100% dos investimentos fixos e carência de até 3 a 5 anos.
- **Bônus de Adimplência:** Redução de até 15% nas taxas nominais para pagamentos rigorosamente em dia.

## 3. Emissão de Documentos e Protocolo Digital

### Tipos de Saída Gerados
1. **Carta Consulta Executiva (HTML / PDF):** Resumo condensado de 2 a 4 páginas para abertura de limite e enquadramento inicial.
2. **Projeto Definitivo de Viabilidade (HTML / PDF):** Dossiê completo com memória descritiva, DRE anual, balanço de giro e projeção de 6 a 10 anos.
3. **Payload e-FNO (JSON Estruturado):** Espelho pronto para integração com o portal digital e-FNO do Banco da Amazônia via `generate_efno_payload()` em `src/documents.py`.

## 4. Prevenção de Recusa Bancária nos Comitês

Sempre verificar antes da emissão:
- [ ] $\text{Usos} \equiv \text{Fontes}$ com diferença absoluta $< \text{R\$} 0,01$.
- [ ] Índice de Cobertura do Serviço da Dívida ($\text{ICSD} = \frac{\text{Fluxo Livre}}{\text{Amortização + Juros}} \ge 1,20$).
- [ ] Faturamento Projetado superior ao $\text{PEF}$ no Ano 2 (pós-carência).
- [ ] Giro Associado Inicial incluso no pleito para evitar quebra por asfixia de tesouraria.

## 5. Validação Automatizada

```bash
python3 -m pytest tests/test_efno.py tests/test_documents.py -v
```
