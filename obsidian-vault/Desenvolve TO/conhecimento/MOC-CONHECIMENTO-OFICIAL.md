---
tipo: moc
tema: conhecimento-oficial
projeto: Desenvolve TO
status: consolidado
atualizado_em: 2026-11-21
origem: obsidian-vault/fontes-oficiais/
tarefa: DTO-KB-1
tags:
  - desenvolve-to
  - conhecimento
  - fontes-oficiais
  - moc
---

# MOC — Base de Conhecimento Oficial (BASA + TO SICS)

> Consolidação estruturada das fontes primárias raspadas em `obsidian-vault/fontes-oficiais/` (16 páginas institucionais e 24 documentos técnicos únicos do **Banco da Amazônia — BASA** e da **Secretaria da Indústria, Comércio e Serviços do Tocantins — SICS-TO**).
>
> **Regra de uso para agentes e analistas**: consulte a nota temática correspondente antes de implementar regras de enquadramento, campos de formulário, validações do motor DAG, checklists documentais ou memoriais bancários. As fontes brutas permanecem em [[MOC-FONTES-OFICIAIS]].

## Índice Temático

| # | Nota | Escopo Consolidado | Fontes Primárias Principais |
|---|---|---|---|
| 01 | [[01-linhas-fomento-basa-elegibilidade]] | 9 linhas BASA (FNO, PRONAF, Plano Safra 2026/2027, BNDES Rural/Urbano/Finame, FDA, FMM, FUNGETUR), porte rural (RABAP) e empresarial, prazos, encargos e limites | `basa-amazonia/linhas/*.md`, `roteiro_de_projeto_rural_17_11_2017.docx`, `Planilha_projeto_economico_2018.xls`, `cartilha_cofiv_2017.pdf` |
| 02 | [[02-sistemas-projetista-amazonia-rural-e-pronaf]] | Operação das ferramentas Amazônia Rural Projetista (V1.3/V6) e PRONAF Consolidado (V1.1), credenciamento de projetistas/ATER (EMATER/Ruraltins), índices zootécnicos/piscicultura e travas de fluxo | `MANUAL_AMAZONIA_RURAL_PROJETISTA_V1_3.pdf`, `Manual_PRONAF_CONSOLIDADO_V1_1.pdf`, `Orientacoes_habilitacao_pronaf.pdf`, `orientacoes-gerais.md` |
| 03 | [[03-basa-ambiental-socioambiental-fisa-asg-geodesia]] | Portal BASA Ambiental (obrigatório desde 06/07/2026), critérios restritivos/condicionais, vegetação densa > 0,5 ha, CAR e dispensas, app Agrotools, FISA vs ASG (NP 415) e Coordenadas Geodésicas SIRGAS2000 (NP 440) | `TUTORIAL_BASA_AMBIENTAL_WEB_V1_3_2.pdf`, `Apendice_G_Formulario_ASG.odt`, `fisa.doc`, `anexo_7_coordenadas_geodesicas.docx`, `orientacao-formento-rural.md` |
| 04 | [[04-diretrizes-engenharia-construcao-civil-maquinas-e-avaliacao]] | Crítica de orçamento (> R$ 1,5 mi em 2025 vs R$ 300 mil em 2017), hierarquia SINAPI/SICRO/SEINF-TO, BDI TCU 2.622/2013 (indireta vs direta 0%), 15 peças técnicas, nacionalização ≥ 60% de máquinas e limiares ROV/Laudo (R$ 500 mil / R$ 1 mi) | `CARTILHA_ENGENHARIA_JUL_2025.pdf`, `cartilha_cofiv_2017.pdf`, `relatorio_de_opiniao_de_valor_imovel_rural_externo.xlsx` |
| 05 | [[05-planilha-projeto-economico-e-roteiros-basa]] | Anatomia da Planilha de Projeto Econômico BASA (51 abas, **12 travas da aba `Check_up`**), Roteiro Carta Consulta 2021, Roteiro Projeto Rural 2017 (37 anexos não-rurais) e Quadro de Endividamento SCR | `Planilha_projeto_economico_2018.xls`, `ROTEIRO_CARTA_CONSULTA_2021.docx`, `roteiro_de_projeto_rural_17_11_2017.docx`, `Quadro_de_endividamento_SCR.xlsx` |
| 06 | [[06-declaracoes-termos-comprovacao-e-dossie-spdoc]] | Dossiê Eletrônico SPDOC (2 vias + extensões), Termo LGPD (Apêndice A), Termo de Responsabilidade Projetista (Anexo 2), Declarações NP 436/438, Carta de Anuência (Anexo 12) e Planilhas de Comprovação de Parcelas (Rural e Não-Rural) | `MODELO_TERMO_CONSENTIMENTO.pdf`, `Anexo_2_Termo_Responsabilidade_Projetista.docx`, `Declaracao_CVM.doc`, `declarao_socio_administrador.doc`, `dispensa_cnd_inss.doc`, `existencia_operacoes.doc`, `an_12_carta_anuncia.doc`, `ANEXO_5` / `comprovacao_rural.pdf` |
| 07 | [[07-incentivos-fiscais-distritos-industriais-to-sics]] | FINAM/SUDAM (18% IR + redução 75% IRPJ), 7 leis estaduais de ICMS no TO (PROINDÚSTRIA, Internet, Agroindústria, Farmacêutico, Confecção, PROLOGÍSTICA/Portos, PROSPERAR), Distritos Industriais (CDE-TO) e lacunas de 2ª passada | `to-sics/6b9wypu38j6p.md`, `4lw6pp60dk42.md`, `1adf1hvt5r2n.md`, `5itnvzcanl2p.md` |

## Resumo de Travas Críticas (Atalho Rápido para Motor & Revisão)

| Tema | Regra / Limiar Oficial | Fonte |
|---|---|---|
| **Comprometimento máximo de caixa (Não-Rural)** | Amortizações / Disponibilidade Bruta **≤ 70%** (cobertura ≥ 1,43× pós-juros/IR) | `Planilha_projeto_economico_2018.xls` (`Cap_Pag`, `Check_up`) |
| **Comprometimento máximo PRONAF** | Custo/Receita **≤ 60%**; Saldo Devedor/Fluxo Bruto **≤ 80%** | `Manual_PRONAF_CONSOLIDADO_V1_1.pdf` (p. 26) |
| **Garantias (Não-Rural)** | Prévias (c/ máq. a adquirir) e Finais **≥ 130%** (1,3×), descontando 1,3× dívidas em ser no BASA | `Planilha_projeto_economico_2018.xls` (`Garant`, `Check_up`) |
| **Capital de Giro / Financiamento** | FNO empresarial: **≤ 50%** (alerta `Acima Limite FNO`); BNDES Finame: **≤ 30%** | `Planilha_projeto_economico_2018.xls` (`Check_up`); `bndes-finame.md` |
| **Capital Social / Endividamento** | **≥ 30%** (abaixo gera `Insuficiente`) | `Planilha_projeto_economico_2018.xls` (`Check_up`) |
| **Rédito / Receita & TIR & PN** | Rédito/Receita **≥ 10%**; TIR fora de **15%–35%** = ALERTA; PN fora de **5%–40%** = ALERTA | `Planilha_projeto_economico_2018.xls` (`Check_up`) |
| **Crítica de Orçamento de Obras** | Obrigatória para Construção Civil **> R$ 1.500.000,00** (silos CFI e máquinas ficam fora) | `CARTILHA_ENGENHARIA_JUL_2025.pdf` (item 2.2–2.4) |
| **Avaliação de Imóvel Rural** | **ROV** aceito até **R$ 500.000,00**; acima exige Laudo NBR 14.653; **> R$ 1.000.000,00** exige validação técnica interna do BASA | `relatorio_de_opiniao_de_valor_imovel_rural_externo.xlsx`; `cartilha_cofiv_2017.pdf` (p. 26) |
| **Máquinas Importadas / Nacionalização** | Nacionalização **< 60%** vedada para faturamento **> R$ 16.000.000,00** (salvo Ex-tarifário CAMEX, PPB ou II 0%) | `cartilha_cofiv_2017.pdf` (p. 24–25) |
| **Contrapartida Já Realizada** | Apenas gastos dos **últimos 6 meses**; aquisição de terreno/benfeitorias não entra na base financiável | `ROTEIRO_CARTA_CONSULTA_2021.docx` |
| **Análise Socioambiental (BASA Ambiental)** | Obrigatória (substitui TERRAS desde 06/07/2026); validade **90 dias** (SICAR); vedado abrir áreas com vegetação densa **> 0,5 ha** | `orientacao-formento-rural.md`; `TUTORIAL_BASA_AMBIENTAL_WEB_V1_3_2.pdf` |
| **Coordenadas Geodésicas** | **SIRGAS2000**, Grau Decimal com **≥ 6 casas decimais**, Altitude Ortométrica + shapefile (`.shp`) | `anexo_7_coordenadas_geodesicas.docx` (NP 440) |

## Pendências de 2ª Passada de Raspagem (Conhecimento Ainda Não Baixado)

1. **SICS-TO (`central.to.gov.br/download/*`)**: 10 arquivos linkados nas páginas raspadas não foram baixados na 1ª passada por não terem extensão na URL (`EBOOK - LEIS DE INCENTIVOS FISCAIS completo.pdf`, `ROTEIRO DE PROJETO DE VIABILIDADE ECONOMICO E FINANCEIRO.docx`, `CARTA CONSULTA.docx`, `RESOLUÇÃO CDE-TO 01.2026`, `Lei 1.799/2007`, `Decreto 3.076/2007`, `RELAÇÃO DOCUMENTOS FASE HABILITATÓRIA.pdf`, `REQUERIMENTO SOLICITAÇÃO DE AREA INDUSTRIAL.xls`, `ROTEIRO DISTRITOS INDUSTRIAIS.docx`, `Carta-SICS-FINAL.pdf`).
2. **BASA (`.odt` e subpáginas)**: `ROTEIRO_CARTA_CONSULTA_2026_899d391096.odt` (citado em `orientacoes-fomento.md`) e subpáginas individuais das 8 linhas FNO (`/linhas-de-fomento/fno/*`) e 13 linhas PRONAF (`/pronaf/*`).
3. **Instaladores Windows BASA (`*Setup*.zip`)**: binários `.exe` não executáveis em Linux (`AmazoniaRuralBancoV6_Setup.exe`, `CheckList_Externo_Setup.exe`, `PronafConsolidado_Setup.exe`, `FCR_Setup.exe`, `ProjRural_Setup.exe`).

## Próximo Passo

- **DTO-KB-2**: Comparar estas 7 notas estruturadas com a implementação atual do Desenvolve TO (`src/engine.py`, `src/legal.py`, `src/checklist_documental.py`, `src/documents.py`, `src/export_xlsx.py`, `src/regional_policies.py`) para gerar `docs/design/GAP-ANALYSIS-FONTES-2026.md`.
