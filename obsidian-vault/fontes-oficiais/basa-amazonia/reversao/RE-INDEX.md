# RE — Engenharia Reversa dos Sistemas Oficiais BASA

> Extração estática dos instaladores oficiais BASA (Inno Setup 6.5.0)
> realizada em 2026-11-21 na EC2 .212. Objetivo: minerar a lógica de
> negócio oficial (VBA + schemas Access) para reestruturar/otimizar o
> Desenvolve TO com paridade às regras do banco.

## O que foi extraído

```
reversao/
├── payload/                        # apps extraídos dos instaladores
│   ├── Proj-out/                   # Proj Rural (sistema de projetos)
│   │   └── C$/Excel/ProjRural/
│   │       ├── 1-ProjRural.xlsm    # ★ planilha-mãe (VBA completo)
│   │       └── Complementos/
│   │           └── ProjRural_bd.accdb   # banco Access (schema+tabelas)
│   ├── Amazonia-out/               # Amazonia Rural Banco V6
│   │   └── C$/Excel/AmazoniaRuralv6/
│   │       ├── 1-AmazoniaRural.xlsm     # ★ planilha-mãe (VBA completo)
│   │       └── Complementos/
│   │           ├── AmazoniaRural_bd.accdb        # BD principal
│   │           ├── ComplementosComuns_bd.accdb   # BD compartilhado
│   │           ├── AmazoniaRural_Integracao.accdb# BD integração
│   │           └── json_FIP_CONTROPER_modelo_0{2,3}.json  # modelos FIP
│   └── AmazoniaNew-out/            # Amazonia Rural V6 Setup 30/06/2026 (versão mais nova)
├── payload/Pronaf/                # PRONAF Consolidado (instalado via Windows)
│   ├── PRONAFs_Consolidados_01.xlsm    # 41 abas — sistema completo
│   ├── Pronaf_bd.accdb / Pronaf_Integracao.accdb
│   └── json_FIP_CONTROPER_modelo_04.json
├── payload/CheckList/             # CheckList Externo V02 (validacao de projetos)
│   ├── Check_List_ExternoV02.xlsm     # 27 abas — declaracoes e checklists
│   ├── 1-CheckList.xlsm
│   └── CheckList_bd.accdb / CheckList_Integracao.accdb
├── payload/FCR/                   # FCR — Limite de Credito
│   ├── FCR.xlsm                       # 31 abas — endividamento/SCR/indicadores
│   └── Limite_bd.accdb / Limite_Integracao.accdb
└── vba/                            # dumps VBA via olevba (245k linhas total)
    ├── amazonia_vba.txt            # 81.535 linhas · 1.695 Subs/Functions
    ├── projrural_vba.txt           # 44.377 linhas · 822 Subs/Functions
    ├── pronaf_vba.txt              # 72.731 linhas · 1.597 Subs/Functions
    ├── checklist_vba.txt           # 13.909 linhas · 444 Subs/Functions
    └── fcr_vba.txt                 # 32.453 linhas · 647 Subs/Functions
```

## Inventário de módulos-chave (VBA)

### Amazonia Rural V6 (`amazonia_vba.txt`)
| Módulo | Domínio |
|---|---|
| `SCR_DETALHADO*.cls` (4 versões) | Endividamento SCR/Bacen detalhado |
| `CAPAG.cls` | Capacidade de pagamento (CAPAG) |
| `FORMA_PAGTO.cls` | Formas de pagamento / amortização |
| `PROPOSTA.cls`, `APRESENTACAO.frm` | Geração de proposta/apresentação |
| `CRÍTICA.cls` | Críticas/análise do projeto |
| `ORÇA.cls` | Orçamento do projeto |
| `Frm_Imoveis.frm`, `Frm_ProgramaFinalidade.frm` | Formulários de imóveis/programa |
| `Integração04.bas`, `MENU_UPDATE.cls` | Integração com sistemas BASA |
| `Extenso.bas` | Extenso por extenso (valores) |

### Proj Rural (`projrural_vba.txt`)
| Módulo | Domínio |
|---|---|
| `INDICADORES.cls` | Indicadores econômico-financeiros |
| `RIA.cls` | RIA — relatório de indicadores?
| `TIR.frm` | Cálculo de TIR |
| `DADOS_V/DADOSa/DADOSp.cls` | Módulos de dados (versão/a/p?) |
| `ORÇA.cls`, `CRÍTICA.cls` | Orçamento e críticas |
| `Funcoes_Copiar*.bas` | Regras de porte/classificação |

## Como minerar

1. **Schemas Access (.accdb)**: mdbtools não lê ACE — usar Jackcess
   (Java, já há JDK 21 no repo) ou extrair strings do MSysObjects.
   Alternativa: abrir no Windows EC2 se for preciso DDL completo.
2. **VBA**: `vba/*.txt` já é texto puro — grep por `Function`, nomes
   de campos (`Range("..."`), regras de cálculo. Os `.xlsm` originais
   estão no payload para re-extração com `olevba -c`.
3. **Prioridade de mineração** (alinhado ao motor do Desenvolve TO):
   a. TIR/VPL/payback/amortização (PREC/PRICE/SAC + carências FNO)
   b. CAPAG e indicadores de capacidade de pagamento
   c. SCR/endividamento — limites e composição
   d. Críticas do projeto (o que o banco exige pra aprovar)
   e. Campos de formulários (Frm_*.frm) → modelo de dados do app

## Instalacoes resolvidas via Windows (2026-11-21)

Os 3 instaladores que falharam no innoextract (checksum mismatch) foram
instalados em modo silencioso no Windows do mantenedor (/VERYSILENT)
e o payload colhido em C:\Excel\ -> sincronizado para payload/:

- PRONAF Consolidado -> payload/Pronaf/ (41 abas, VBA 72k linhas)
- CheckList Externo -> payload/CheckList/ (27 abas, declaracoes oficiais)
- FCR/Limite de Credito -> payload/FCR/ (31 abas, SCR/endividamento)

Abas dos workbooks = modelo de dados dos formularios oficiais
(ex.: PRONAF: Dados_Gerais, Garantias, FIP_parametros, ENDIV.CALC,
Critica, Fluxo, ORCAMENTO, Cedula · FCR: ENDIVIDAMENTO,
PARTICIPACAO-PATRIMONIAL, INDICADORES, SCR_DETALHADO*,
ANALISE_LIMITE, REBANHO, QVENDAS, QCUSTOS).

Schemas .accdb: leitura completa pendente — Jackcess 4.x nao tem
CharsetCodecProvider no jar e mdbtools nao suporta ACE. Caminhos:
(a) minerar nomes de tabelas/campos dos proprios dumps VBA (o codigo
referencia tudo), (b) Access ODBC driver no Windows, (c) strings
com encoding correto. DTO-RE-2 deve priorizar (a).

## Device Farm — NÃO se aplica

AWS Device Farm só executa apps Android/iOS. Estes são instaladores
Windows (Inno Setup). Para execução dinâmica futura: Windows EC2 ou
Wine+Xvfb — decidir só se a análise estática não bastar.
