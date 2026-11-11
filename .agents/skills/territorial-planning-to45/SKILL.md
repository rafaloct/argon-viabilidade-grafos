---
name: territorial-planning-to45
description: >-
  Use esta skill para alinhamento territorial e estratégico aos 6 vetores do
  Planejamento Tocantins 2045 e aos 139 municípios do estado, prioridades PNDR,
  vocações produtivas e incentivos fiscais estaduais (PROSPERAR e PROINDÚSTRIA).
---

# Skill: Planejamento Territorial e Estratégico (Tocantins 2045)

Esta skill conecta projetos empresariais às vocações regionais dos 139 municípios do Tocantins e à matriz histórica de desenvolvimento iniciada em 1993.

## 1. Linhagem Histórica (1993 → 2026 → 2045)

- **Plano Estratégico do Tocantins (1993–2010, ASPLAN / T2D00003.pdf):**
  - **Eixo Vertical:** Agricultura moderna de exportação integrada à Ferrovia Norte-Sul (FNS), Hidrovia Tocantins-Araguaia e rodovias transversais (BR-235/BR-242), gerando economia de frete de até US$ 30/t rumo ao Porto de Itaqui.
  - **Eixo Horizontal:** Verticalização da produção agropecuária interna (+70% de empregos diretos/indiretos em comparação à exportação bruta).
  - **PROGER-TO:** Metodologia FAO para gerar empregos a US$ 1.000 por posto de trabalho.
  - **UNITINS:** Estabelecida como braço de pesquisa aplicada e apoio tecnológico para pequenos e médios produtores.
- **Tocantins 2045 (SICS + Unitins + UFT + FAPTO):**
  - Governança tripartite para complexidade econômica, bioeconomia, transição ecológica e inovação.

## 2. Os 6 Vetores Estratégicos no Grafo

| Código do Vetor | Título | Abrangência |
| :--- | :--- | :--- |
| `TO1993_EIXO_VERTICAL_LOGISTICA` | Corredor Logístico Intermodal FNS / Hidrovia | Terminais ferroviários (Porto Nacional, Palmeirante, Gurupi), silos e entrepostos. |
| `TO1993_EIXO_HORIZONTAL_AGROINDUSTRIA` | Verticalização Agropecuária e Emprego | Frigoríficos, laticínios, beneficiamento de couro e rações. |
| `TO1993_DESCENTRALIZACAO_REGIONAL` | Interiorização e Cidades Médias | Polos secundários (Dianópolis, Guaraí, Araguatins). |
| `TO2045_DIVERSIFICACAO_SOFISTICACAO` | Diversificação e Sofisticação Econômica | Biotecnologia, química verde, insumos biológicos e serviços digitais. |
| `TO2045_AGREGACAO_VALOR_REGIONAL` | Agroindústria 4.0 e APLs | Rastreabilidade animal, carnes especiais e piscicultura em tanques-rede. |
| `TO2045_SUSTENTABILIDADE_TRANSICAO` | Sustentabilidade, Bioeconomia e Solar | Geração distribuída fotovoltaica, bioenergia e créditos de carbono. |

## 3. Microrregiões e Observatório dos 139 Municípios

1. **Central & Metropolitana (Palmas / Porto Nacional / Paraíso):** Hub de serviços avançados, esmagamento de grãos, calcário e logística intermodal FNS.
2. **Centro-Norte & Ferrovia (Araguaína / Colinas / Guaraí / Palmeirante):** Frigoríficos exportadores, ZPE de Araguaína, pátios de transbordo da VLI.
3. **Bico do Papagaio (Araguatins / Augustinópolis / Tocantinópolis):** Pecuária de leite, fruticultura tropical, campus universitários Unitins/IFTO/UFT, babaçu.
4. **Sul (Gurupi / Formoso do Araguaia / Alvorada):** Bacia arrozeira irrigada (Projeto Rio Formoso), soja, frigoríficos e calcário.
5. **Sudeste & Serras Gerais (Dianópolis / Taguatinga / Natividade / Almas):** Fruticultura irrigada (Projeto Manuel Alves), ecoturismo, mineração de ouro/calcário/fosfato.
6. **Jalapão & Nordeste (Mateiros / Ponte Alta / Pedro Afonso / São Félix):** Ecoturismo de fervedouros/dunas, biojoias de capim dourado, pólo sucroalcooleiro de Pedro Afonso.

## 4. Incentivos Fiscais Estaduais

- **PROSPERAR:** Financiamento de até 75% do ICMS incremental devido em investimentos industriais.
- **PROINDÚSTRIA:** Crédito presumido com alíquota efetiva reduzida para fomento à agregação de valor local.

## 5. Validação Automatizada

```bash
python3 -m pytest tests/test_territorial.py tests/test_municipalities.py -v
```
