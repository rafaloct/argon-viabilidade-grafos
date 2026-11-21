# MOC — Fontes Oficiais Desenvolve TO

> Knowledge base de fontes primárias para o motor de viabilidade do
> Desenvolve TO (Tocantins 2045). Scraping executado em 2026-11-21 a
> partir dos portais oficiais. O agente DEVE consultar estas fontes antes
> de modelar regras de fomento, documentos obrigatórios ou memorials.

## Estrutura

```
fontes-oficiais/
├── manifest.json              # inventário completo (url → arquivo)
├── basa-amazonia/
│   ├── orientacoes-fomento.md       # página índice de linhas de fomento
│   ├── orientacoes-gerais.md        # orientações gerais BASA
│   ├── orientacao-formento-rural.md # ★ página-mãe dos documentos (rural+urbano)
│   ├── linhas/                      # páginas por linha: pronaf, fno,
│   │                                #   plano-safra, bndes-*, fda, fmm, fungetur
│   └── documentos/                  # 48 arquivos oficiais (PDF/DOC/XLS/ZIP)
└── to-sics/
    ├── 6b9wypu38j6p.md              # incentivos fiscais TO (Finam/IR)
    ├── 4lw6pp60dk42.md              # documentação distritos industriais
    ├── 1adf1hvt5r2n.md              # potencialidades do Tocantins
    ├── 5itnvzcanl2p.md              # carta de serviços SICS
    └── documentos/                  # anexos TO (se houver)
```

## BASA Amazônia — documentos críticos

| Arquivo | Por que importa pro Desenvolve TO |
|---|---|
| `MANUAL_PARA_A_UTILIZACAO_DA_AMAZONIA_RURAL_PROJETISTA_V1_3_*.pdf` | **Manual do projetista** — regras de preenchimento do projeto rural que o app gera |
| `CARTILHA_DE_DIRETRIZES_TECNICAS_DE_ENGENHARIA_JUL_2025_*.pdf` | Diretrizes de engenharia vigentes (2025) — valida projetos |
| `Pronaf_Consolidado_Setup*.zip` | Sistema oficial PRONAF consolidado (instalador Windows) |
| `Amazonia_Rural_Banco_V6_Setup*.zip` / `Amazonia_Rural_V6_Setup_30_06_2026*.zip` | Sistema Amazonia Rural (duas versões — comparar) |
| `Proj_Rural_Setup*.zip` / `FCR_Setup*.zip` / `Check_List_Externo_Setup*.zip` | Sistemas auxiliares BASA |
| `Orientacoes_e_Documentos_*.zip` | Pacote consolidado de orientações |
| `Manual_de_uso_e_instalacao_da_planilha_PRONAF_CONSOLIDADO_V1_1_*.pdf` | Manual da planilha PRONAF |
| `Planilha_projeto_economico_versao_projetista_*.xls` | Planilha oficial de projeto econômico |
| `Quadro_de_endividamento_SCR_*.xlsx` / `quadro_de_endividamento_scr_*.xlsx` | SCR/Bacen — endividamento |
| `cartilha_publico_externo_cofiv_orientacoes_tecnicas_2017_*.pdf` | COFIV — orientações técnicas |
| `TUTORIAL_BASA_AMBIENTAL_WEB_CLIENTE_*.pdf` | Tutorial ambiental BASA |
| `roteiro_de_projeto_rural_*.docx`, `ROTEIRO_CARTA_CONSULTA_*.docx`, `an_12_carta_anuncia_*.doc` | Roteiros de proposta |
| `anexo_7_declaração_quanto_s_coordenadas_geodésicas_check_list_*.docx` | Check-list geodésico |
| Declarações (`declaração_de_sócio`, `dispensa_cnd_inss`, `existência_de_operações`, `CVM`, `FISA`) | Modelos de declarações obrigatórias |

## Linhas de fomento BASA cobertas

`pronaf` · `fno` (Fundo Constitucional) · `plano-safra` · `bndes-automatico-rural` ·
`bndes-automatico-urbano` · `bndes-finame` · `fda` · `fmm` · `fungetur`

## TO SICS — incentivos fiscais

- **Finam** (Lei 9.532/97): 18% do IR destinado ao Fundo + devolução de
  rentabilidade; redução de 75% do IRPJ para lucro real/estimado
- Região Amazônia Legal → Tocantins habilitado
- Página também referencia PRODEIC e programas correlatos (verificar
  conteúdo completo em `6b9wypu38j6p.md`)

## Como o agente usa

1. **Antes de modelar regra de fomento**: ler a página `.md` da linha
   correspondente + `orientacao-formento-rural.md`
2. **Antes de gerar documento/memorial**: abrir o modelo oficial em
   `documentos/` como referência de formato e campos obrigatórios
3. **Validar cálculo/projeto**: confrontar com cartilhas e planilhas
   oficiais (SCR, projeto econômico, comprovação fiscal)
4. **Registrar conhecimento extraído**: criar notas em
   `obsidian-vault/Desenvolve TO/conhecimento/` resumindo regras,
   campos e armadilhas encontradas — consolidar, não duplicar os PDFs

## Conhecimento Consolidado (`Desenvolve TO/conhecimento/`)

> **Consolidado em 2026-11-21 (DTO-KB-1)**: todos os PDFs, DOCXs, DOCs, ODTs, XLS/XLSXs e páginas oficiais relevantes acima foram lidos e destilados em 7 notas temáticas estruturadas (regras de elegibilidade, campos obrigatórios, documentos exigidos e armadilhas, com fonte citada).

- **Índice mestre**: [[MOC-CONHECIMENTO-OFICIAL]] (`obsidian-vault/Desenvolve TO/conhecimento/MOC-CONHECIMENTO-OFICIAL.md`)
- [[01-linhas-fomento-basa-elegibilidade]] — 9 linhas BASA, RABAP/porte rural e empresarial, regra de nacionalização ≥ 60%
- [[02-sistemas-projetista-amazonia-rural-e-pronaf]] — Amazônia Rural Projetista V1.3/V6, PRONAF Consolidado V1.1, credenciamento EMATER/Ruraltins
- [[03-basa-ambiental-socioambiental-fisa-asg-geodesia]] — BASA Ambiental (obrigatório 06/07/2026), CAR e dispensas, Agrotools, FISA vs ASG (NP 415), SIRGAS2000 (NP 440)
- [[04-diretrizes-engenharia-construcao-civil-maquinas-e-avaliacao]] — Cartilha Engenharia Jul/2025 (> R$ 1,5 mi), COFIV 2017, SINAPI/SICRO/SEINF-TO, BDI TCU 2.622/2013, ROV/Laudos (R$ 500 mil / R$ 1 mi)
- [[05-planilha-projeto-economico-e-roteiros-basa]] — Planilha Projeto Econômico 2018 (51 abas + 12 travas `Check_up`), Carta Consulta 2021, Projeto Rural 2017, SCR
- [[06-declaracoes-termos-comprovacao-e-dossie-spdoc]] — SPDOC, LGPD Apêndice A, TRT Projetista Anexo 2, Declarações NP 436/438, Carta de Anuência, Comprovação de Parcelas
- [[07-incentivos-fiscais-distritos-industriais-to-sics]] — FINAM/SUDAM, 7 leis de incentivos ICMS do Tocantins (PROINDÚSTRIA, PROLOGÍSTICA, PROSPERAR etc.) e Distritos Industriais CDE-TO

## Limitações conhecidas

- PDFs originais continuam binários na pasta `documentos/`, mas seu conteúdo técnico já está consolidado nas notas de `Desenvolve TO/conhecimento/`
- Instalações `.zip` são binários Windows (sistemas legados BASA: `.exe` instaladores) — não executáveis em Linux
- 10 anexos da SICS-TO hospedados em `central.to.gov.br/download/<id>` (sem extensão na URL), `ROTEIRO_CARTA_CONSULTA_2026_*.odt` do BASA e subpáginas individuais de FNO/PRONAF ficam mapeados para uma 2ª passada de raspagem
