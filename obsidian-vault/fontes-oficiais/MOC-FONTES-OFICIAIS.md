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

## Limitações conhecidas

- PDFs não têm texto extraído — ler com ferramenta de PDF ou extrair
  com `pdftotext`/`pypdf` quando necessário
- Instalações `.zip` são binários Windows (sistemas legados BASA) —
  úteis como referência de campos/lógica, não executáveis em Linux
- TO SICS é portal institucional — incentivos estaduais detalhados
  (PRODEIC etc.) podem estar em subpáginas a raspar numa 2ª passada
