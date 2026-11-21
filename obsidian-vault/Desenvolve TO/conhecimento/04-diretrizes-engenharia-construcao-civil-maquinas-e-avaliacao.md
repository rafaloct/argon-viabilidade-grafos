---
tipo: conhecimento
tema: diretrizes-engenharia-construcao-civil-maquinas-e-avaliacao
projeto: Desenvolve TO
status: consolidado
atualizado_em: 2026-11-21
fontes:
  - obsidian-vault/fontes-oficiais/basa-amazonia/documentos/CARTILHA_DE_DIRETRIZES_TECNICAS_DE_ENGENHARIA_JUL_2025_a59831a17b.pdf
  - obsidian-vault/fontes-oficiais/basa-amazonia/documentos/cartilha_publico_externo_cofiv_orientacoes_tecnicas_2017_c9ef5e1afd.pdf
  - obsidian-vault/fontes-oficiais/basa-amazonia/documentos/relatorio_de_opiniao_de_valor_imovel_rural_externo_a46fb3a6c6.xlsx
  - obsidian-vault/fontes-oficiais/basa-amazonia/documentos/Planilha_projeto_economico_versao_projetista_agosto_20180_0f4861e09a.xls
tags:
  - desenvolve-to
  - basa
  - engenharia
  - sinapi
  - bdi
  - capex
  - avaliacao
---

# 04 — Diretrizes Técnicas de Engenharia (Jul/2025 + COFIV), Máquinas e Avaliação de Garantias

> Parte de [[MOC-CONHECIMENTO-OFICIAL]]. Consolida a **2ª Edição do Caderno de Diretrizes Técnicas de Engenharia — Módulo Construção Civil (Julho/2025, DICRE/GESET/COSAN)**, as regras complementares de máquinas/veículos/laudos da **Cartilha COFIV (2017)** e a planilha oficial de **Relatório de Opinião de Valor (ROV)**.

---

## 1. Gatilho da Análise Crítica de Orçamento (Construção Civil)

- **Limiar vigente (Jul/2025, item 2.2)**: o BASA realiza **Crítica de Orçamento** somente quando o somatório **exclusivo dos itens de CONSTRUÇÕES CIVIS** for **superior a R$ 1.500.000,00** *(nota: na edição COFIV 2017 o limiar era R$ 300.000,00; o PDF 2025 traz um erro tipográfico "R$ 1.500.00,00" seguido do extenso "Um milhão e quinhentos mil reais")*.
- **Regra de segregação (itens 2.3–2.4)**:
  - **NÃO entram** no orçamento analítico de construção civil: máquinas, equipamentos, móveis, utensílios, veículos e outros fixos;
  - **Silos com código CFI (BNDES/FINAME)**: alocar na rubrica **"Máquinas e Equipamentos"** (exceto as bases civis de instalação);
  - **Obras civis em projetos rurais** (bases de silos/máquinas, galpões, currais de alvenaria, etc.): **ENTRAM** na rubrica **"Construção Civil"** e seguem integralmente o Caderno 2025.

---

## 2. Hierarquia Obrigatória de Bases de Preços (Item 3.1.1-l)

Os custos unitários do orçamento analítico devem respeitar estritamente esta **ordem decrescente de prioridade**:

| Prioridade | Base Oficial | Escopo / Observação |
|---|---|---|
| **1º** | **SINAPI DESONERADO** do Estado da obra | Regra geral de edificações e obras civis (sempre indicar data-base) |
| **1º (Infraestrutura específica)** | **INFRAERO / SINAPI Aeroportuário Desonerado** · **Banco de Preços ANEEL** · **SICRO (DNIT)** | Aeroportos (INFRAERO); Linhas de transmissão e subestações elétricas (ANEEL); Rodovias, pavimentação e terraplenagem em larga escala (SICRO) |
| **2º** | **Sistemas referenciais estaduais/municipais** | Para o Tocantins: **SEINF/TO** (Secretaria de Infraestrutura do Estado do Tocantins). Demais citados: SINFRA/MT, SEOP/PA, SEOP/AC, SEINF/AM |
| **3º** | **Composições Próprias de Custos Unitários (CPU)** | Permitidas só quando ausentes nas bases 1º e 2º; os **insumos** internos da CPU devem usar códigos oficiais (SINAPI Desonerado/SICRO/SEINF-TO) e apresentar produtividade |
| **4º (Excepcional)** | **Cotação de Preços (Proposta Comercial)** | Somente itens muito específicos sem referência oficial; exige **proposta comercial + memória de cálculo**; se o valor proposto for menor que a base oficial, prevalece o **menor valor**; aceitação fica a critério do Banco |

> **Regra de alteração de composições**: orçamentos 100% referenciados em fontes oficiais dispensam entrega das composições de custo unitário; porém, **qualquer inclusão, exclusão ou alteração de insumo, coeficiente ou custo unitário** (ex.: transporte horizontal > 30 m no canteiro) obriga apresentar a CPU completa.

---

## 3. Regras de BDI — Administração Indireta vs Direta (Itens 3.1.1-f a j)

### 3.1 Regimes de Execução
- **Administração Indireta** (terceirização total ou compartilhada com construtora): aplica-se BDI até os limites do **Acórdão TCU nº 2.622/2013** (Decreto 7.983/2013).
- **Administração Direta** (cliente contrata toda a mão de obra e compra todos os materiais, admitindo terceiros apenas para administração da obra): **BDI = 0% (obrigatório)**. A taxa da administradora e despesas administrativas da obra entram no **custo direto** (com justificativa).

### 3.2 Limites Oficiais de BDI (Acórdão TCU nº 2.622/2013)

| Tipo de Obra | 1º Quartil | Médio | 3º Quartil (Teto) |
|---|---|---|---|
| Construção de Edifícios | 20,34% | 22,12% | **25,00%** |
| Construção de Rodovias e Ferrovias | 19,60% | 20,97% | **24,23%** |
| Redes de Abastecimento de Água, Coleta de Esgoto e Correlatas | 20,76% | 24,18% | **26,44%** |
| Estações e Redes de Distribuição de Energia Elétrica | 24,00% | 25,84% | **27,86%** |
| Obras Portuárias, Marítimas e Fluviais | 22,80% | 27,48% | **30,95%** |
| **Mero Fornecimento de Materiais e Equipamentos** | 11,10% | 14,02% | **16,80%** |

### 3.3 Fórmula e Composição Mínima do BDI
Extraído de `Planilha_projeto_economico_2018.xls` (aba `BDI`) e `CARTILHA_ENGENHARIA_JUL_2025.pdf` (p. 9):
$$\text{BDI (\%)} = \left(\frac{(1 + A) \times (1 + D) \times (1 + B)}{1 - C} - 1\right) \times 100$$
- **Grupo A (Despesas Indiretas)**: Administração central + Seguro/Garantia + Riscos;
- **Grupo B (Bonificação)**: Lucro bruto;
- **Grupo C (Impostos sobre faturamento)**: PIS + COFINS + ISSQN local (**vedado incluir tributos diretos/personalísticos como IRPJ e CSLL**);
- **Grupo D**: Despesas financeiras.
- **Apresentação obrigatória**: destacar o BDI em linha própria ao final do orçamento sem BDI **E** apresentar versão com preços unitários com BDI embutido.

---

## 4. Checklist de Peças Técnicas e Formatos Digitais (Anexo I — Jul/2025)

### 4.1 Formatos Obrigatórios

| Grupo | Formatos | Peças Exigidas |
|---|---|---|
| **I — Orçamentárias** | **`.xls`** (editável) **+ `.pdf`** (assinado) | 1. Orçamento Analítico **por edificação** (mesma planilha); 2. **Curva ABC**; 3. **Composição do BDI**; 4. **Cronograma Físico-Financeiro MENSAL** |
| **II — Projetos Executivos** | **`.dwg` + `.pdf`** (pranchas A0, A1, A2 ou A3) | 1. Planta Layout/Implantação; 2. Planta Localização/Situação; 3. **Arquitetônico** aprovado/carimbado (plantas baixas, fachadas, elevações, cortes c/ pé-direito, cobertura c/ caimento %, telhas e estrutura; reforma/ampliação exige legenda **A Demolir / A Construir / A Manter** com áreas em m²); 4. **Fundações** (armadura kg por bitola, concreto m³ + fck, forma m², escavação m³); 5. **Estrutural + Cobertura** (concreto armado ou metálica com peças/perfis/soldas/parafusos e aço kg); 6. **Hidrossanitário** (incl. drenagem pluvial, ETE, ETA); 7. **Elétrico** (incl. climatização, telefonia, CFTV, lógica, automação; média/alta tensão exige aprovação da concessionária); 8. **Climatização/Refrigeração**; 9. **Combate a Incêndio** aprovado pelos Bombeiros (ou dispensa legal); 10. **SPDA** com protocolo Bombeiros (ou dispensa legal; AVCB admitido até **60 dias pós-obra**); 11. **Terraplenagem** (com memorial de corte/aterro); 12. **Instalações Especiais** (ex.: gases medicinais) |
| **III — Documentos Regulatórios** | **`.pdf`** legível | 1. **Memorial Descritivo** (na **mesma ordem sequencial** da planilha orçamentária, com área do terreno e construída); 2. **ARTs/RRTs quitadas e assinadas** (orçamento, memorial, cronograma, projetos arquitetônico/complementares e execução se obra iniciada); 3. **Alvará de Construção** (ou dispensa); 4. **CNO** (somente se obra já iniciada — dispensas IN MPS/SRP 971/2009); 5. **Outorga de Recursos Hídricos** (ou dispensa); 6. **Declaração de Disponibilidade de Energia Elétrica** (concessionária); 7. **Autorização IPHAN** / patrimônio histórico; 8. **Aprovação DNPM/ANM** (mineração); 9. **Sanitário — MAPA / ANVISA / SIF / SIE / SIM** |

### 4.2 Regras Especiais de Prazo para Licenças Sanitárias e Bombeiros (Itens 3.1.12 e 3.2.8)
- **Implantação (obra nova)**: MAPA/ANVISA/SIF/SIE/SIM e **AVCB (SPDA)** podem ser entregues na fase de acompanhamento (**pós-contratação**) em **até 60 dias após a conclusão das obras**.
- **Empreendimento em operação**: na ausência da licença sanitária vigente, aceita-se **protocolo de renovação** emitido **antes do vencimento**, válido por **até 6 meses** após o vencimento.
- **Selo de origem animal**: **SIF** (mercado interestadual), **SIE** (somente estadual) ou **SIM** (somente municipal).

### 4.3 Os 7 Cruzamentos de Consistência Auditados pelo BASA (Item 2.5.3)
1. Custos unitários orçados × bases oficiais locais (SINAPI/SEINF-TO/SICRO);
2. Quantidades no orçamento × quadros-resumos de materiais/serviços nas pranchas;
3. Descrição dos itens do orçamento × Memorial Descritivo (mesma ordem sequencial);
4. Orçamento analítico × ARTs/RRTs;
5. Projetos de engenharia/arquitetura × ARTs/RRTs;
6. Valores do orçamento analítico × Cronograma Físico-Financeiro;
7. Alvará de Construção × Projetos e ARTs/RRTs (endereço, área construída).

---

## 5. Máquinas, Equipamentos, Veículos, Móveis e Avaliação de Garantias

Extraído de `cartilha_publico_externo_cofiv_orientacoes_tecnicas_2017_c9ef5e1afd.pdf` (itens 2.4.4–2.4.7 e 3.3.2–3.3.5) e `relatorio_de_opiniao_de_valor_imovel_rural_externo_a46fb3a6c6.xlsx`:

- **Máquinas e Equipamentos** (impresso + digital `pdf`/`dwg`/`xls`):
  - Propostas atualizadas dos fornecedores + catálogos/folders do fabricante (dimensões, características construtivas, produtividade);
  - **Alocação obrigatória no Plano de Aplicação**: **Fretes → rubrica "Outros Fixos"**; **Instalações e montagens → rubrica "Instalações"**;
  - Indústria e Agroindústria: **Layout de máquinas com ART** + **Fluxo de produção** aderente aos equipamentos do plano + projetos mecânicos (HVAC, ar comprimido, vapor/caldeiraria) com memorial, orçamento, cronograma e ART.
- **Veículos e Móveis/Utensílios** (`pdf`): propostas atualizadas dos fornecedores + catálogos/folders (para veículos).
- **Avaliação de Imóveis e Garantias — Escada de Limiares**:
  1. **Até R$ 500.000,00 (Imóvel Rural)**: aceita **Relatório de Opinião de Valor (ROV)** (`relatorio_de_opiniao_de_valor_imovel_rural_externo.xlsx`), assinado por profissional com CREA, contendo 9 blocos (proprietário, imóvel/ônus, distribuição de áreas Terra Nua/RL/APP, benfeitorias reprodutivas e não-reprodutivas, liquidez, parecer conclusivo + anexos: matrícula, fotos, mapas, croqui de acesso + visto do comitê da agência).
  2. **Acima de R$ 500.000,00**: trava explícita na fórmula do ROV (`=IF(W55>500000,"Acima de R$ 500.000,00 a avaliação deve ser feita através de Laudo de Avaliação","")`) → obrigatório **Laudo de Avaliação** conforme **ABNT NBR 14.653** + **ART quitada**.
  3. **Acima de R$ 1.000.000,00**: todo Laudo emitido por profissional autônomo ou empresa contratada **deve ser validado por empregado do corpo técnico-científico do BASA** (`cartilha_cofiv_2017.pdf`, p. 26).

---

## 6. Armadilhas Críticas

1. **Planilha de orçamento com subtotais ou células mescladas**: expressamente **PROIBIDO** (`item 3.1.1-b`) — dificulta importação na crítica de orçamento e gera diligência imediata.
2. **Unidades genéricas proibidas**: usar `verba`, `vb`, `conjunto`, `cj`, `diversos` ou `und` genérico viola o sistema métrico exigido (`item 3.1.1-k` e Anexo I obs. `h`).
3. **Aço não discriminado por bitola**: orçamento e quadros-resumos de fundação/estrutura precisam quantificar o aço **por bitola (kg)** (`itens 3.1.1-e, 3.1.7, 3.1.8`).
4. **Confundir Cronograma Físico-Financeiro com Cronograma de Desembolso**: a cartilha alerta explicitamente (`p. 15`) que são peças distintas; o físico-financeiro da obra deve ser **mensal** e refletir a execução física.
5. **Jogar atividade codificada no campo "Observações" da ART/RRT**: proibido para atividades que possuem código próprio no CREA/CAU; "Observações" só é aceito para Memorial Descritivo e Cronograma quando inexistir código (`p. 21–22`).
6. **Misturar máquinas/silos CFI na planilha de obra civil**: infla artificialmente a rubrica Construção Civil e pode disparar indevidamente a exigência de Crítica de Orçamento (> R$ 1,5 milhão).
7. **BDI em obra por Administração Direta**: lançar BDI > 0% sob administração direta gera glosa integral do BDI.
8. **Protocolo no Corpo de Bombeiros do Pará (CBMPA)**: para jurisdição PA, o CBMPA não aceita protocolo em CPF — exige CNPJ (ex.: construtora sediada no PA). *(Nota: no Tocantins aplica-se a norma do CBMTO, mas a cartilha alerta a regra PA para projetos interestaduais.)*
