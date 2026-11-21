# Modelo de Dados Oficial BASA — Engenharia Reversa (Formulários VBA, `.accdb` e JSONs `FIP_CONTROPER`)

> **Tarefa:** `DTO-RE-2` (Milestone `M169`)
> **Data da extração:** 2026-11-21
> **Escopo:** Extração estática do modelo de dados oficial dos sistemas de crédito do **Banco da Amazônia S.A. (BASA)** em `obsidian-vault/fontes-oficiais/basa-amazonia/reversao/`, cobrindo:
> 1. Campos, controles e validações de formulários (`Frm_*.frm` e UserForms de negócio nos 5 dumps VBA — 127 formulários no total);
> 2. Catálogo de tabelas, queries e colunas dos 10 bancos Access (`.accdb`), combinado via `MSysObjects`/`MSysQueries` (`mdbtools`) nos bancos `*_Integracao.accdb` + reconstrução de colunas via Recordsets ADO/SQL nos 5 dumps VBA;
> 3. Contrato JSON oficial `FIP_CONTROPER` (`modelo_02`, `modelo_03`, `modelo_04`);
> 4. Comparação estruturada 1-a-1 contra o modelo de dados atual do **Desenvolve TO** (`src/engine.py`, `src/domain_fco.py`, `backend-java`, `supabase/migrations/` e `src/documents.py::generate_efno_payload`).
>
> **Complementaridade:** As fórmulas de cálculo, limiares de aprovação, motores de amortização, CAPAG, SCR e alçadas estão documentados em [`MOTOR-OFICIAL-BASA.md`](./MOTOR-OFICIAL-BASA.md) (`DTO-RE-1` / `M168`).

---

## 1. Inventário das Fontes Oficiais Mineradas

| Sistema Oficial BASA | Dump VBA (Formulários / SQL) | Bancos `.accdb` Inspecionados | Modelos JSON `FIP_CONTROPER` |
|---|---|---|---|
| **Amazônia Rural V6** *(Setup 30/06/2026)* | `reversao/vba/amazonia_vba.txt` (81.535 L · 192 módulos · **47 `.frm`**) | `AmazoniaRural_Integracao.accdb` *(legível via `mdbtools`: 37 linked tables, 18 queries, 27 reports)* · `AmazoniaRural_bd.accdb` · `ComplementosComuns_bd.accdb` | `json_FIP_CONTROPER_modelo_02.json` (162 L) · `json_FIP_CONTROPER_modelo_03.json` (174 L) *(idênticos entre `Amazonia-out` e `AmazoniaNew-out`)* |
| **PRONAF Consolidado** | `reversao/vba/pronaf_vba.txt` (72.731 L · 146 módulos · **39 `.frm`**) | `Pronaf_Integracao.accdb` *(legível via `mdbtools`: 35 linked tables, 16 queries, 25 reports)* · `Pronaf_bd.accdb` | `json_FIP_CONTROPER_modelo_04.json` (183 L) |
| **Proj Rural** *(Investimento Rural)* | `reversao/vba/projrural_vba.txt` (44.377 L · 109 módulos · **20 `.frm`**) | `ProjRural_bd.accdb` | — *(gera projeto/súmula e integra via `Integração02.bas`)* |
| **FCR — Limite de Crédito** | `reversao/vba/fcr_vba.txt` (32.453 L · 79 módulos · **13 `.frm`**) | `Limite_Integracao.accdb` *(legível via `mdbtools`: 23 linked tables, 13 queries, 8 reports)* · `Limite_bd.accdb` | — *(análise de limite/SCR e participação patrimonial)* |
| **CheckList Externo V02** | `reversao/vba/checklist_vba.txt` (13.909 L · 63 módulos · **8 `.frm`**) | `CheckList_Integracao.accdb` *(legível via `mdbtools`: 22 linked tables → `PJOperacoes_bd.accdb`, 12 queries, 17 reports)* · `CheckList_bd.accdb` | — *(validação documental, declarações e conferência de bens/participantes)* |

> **Nota metodológica sobre os `.accdb`:** Os 4 bancos `*_Integracao.accdb` não possuem criptografia de página e foram inspecionados diretamente via `mdb-export` nas tabelas de catálogo `MSysObjects` e `MSysQueries`, expondo todas as **linked tables (`Type=6`)** que apontam para os respectivos `*_bd.accdb`, todas as **consultas salvas (`Type=5`)** com suas expressões SQL e colunas, e todos os **relatórios (`Type=-32764`)**. Os 6 arquivos `*_bd.accdb` utilizam criptografia ACE com proteção de acesso; respeitando estritamente a política de não contornar controles de acesso, suas tabelas e colunas completas (**109 tabelas/views distintas**) foram reconstruídas a partir do catálogo `MSysObjects` dos bancos de integração e das instruções SQL/ADO (`SELECT`, `INSERT`, `UPDATE`, `rs("...")`, `rs!...`) presentes nos 5 dumps VBA.

### 1.1 Visão Geral do Modelo Conceitual Oficial BASA

```mermaid
erDiagram
    PARTICIPANTE ||--o{ PROPOSTA_FIP : "titularPrincipal / demaisParticipantes"
    PARTICIPANTE ||--o{ BEM_PATRIMONIAL : "possui (BD_BENS / SISGARANTIAS)"
    PARTICIPANTE ||--o{ RESTRITIVO_SCR : "consulta (SCR / SERASA / CADIN / CIOB)"
    PARTICIPANTE ||--o{ DAP_CAF : "enquadramento familiar"
    PARTICIPANTE ||--o{ BALANCO_DRE : "demonstracoes contabeis PJ"
    PARTICIPANTE ||--o{ CONTRATO_CONTROPER : "endividamento ativo BASA"

    PROPOSTA_FIP ||--|{ DESTINACAO_SICOR : "destinacoes[]"
    PROPOSTA_FIP ||--o{ GARANTIA_VINCULADA : "garantias[] (modelo_04 / FIP04)"
    PROPOSTA_FIP ||--o{ PROPRIETARIO_IMOVEL : "proprietarios[].imoveis[]"
    PROPOSTA_FIP ||--o| ANALISE_SOCIOAMBIENTAL : "BD_TERRAS (Agrotools / BASA Ambiental)"

    DESTINACAO_SICOR ||--|{ GLEBA_GEO : "glebas[] (vertices WGS84 + CAR)"
    DESTINACAO_SICOR ||--|{ ORCAMENTO_GRUPO : "orcamentoAplicacao (3 niveis)"
    DESTINACAO_SICOR ||--|{ LIBERACAO_CRONO : "liberacoes[]"
    DESTINACAO_SICOR ||--|{ AMORTIZACAO_CRONO : "amortizacoes[]"
    ORCAMENTO_GRUPO ||--|{ ORCAMENTO_BDAGRO : "itensFilhos (regraComprovacao)"
    ORCAMENTO_BDAGRO ||--|{ ORCAMENTO_ITEM : "itensFilhos (ITEM)"
    BEM_PATRIMONIAL ||--o{ GARANTIA_VINCULADA : "idBem + margem disponivel"
```

---

## 2. Camada 1 — Campos dos Formulários Oficiais (`Frm_*.frm` e UserForms VBA)

Dos **127 formulários `.frm`** distribuídos pelos 5 dumps VBA (descontando diálogos utilitários como `ProgressBar.frm`, `Help.frm`, `Salvar.frm`, `Form_Aguarde.frm`, `Frm_Senha01.frm` e `For_ControleVersao*.frm`), emergem **9 domínios de coleta de dados** que definem a interface de entrada oficial do BASA.

### 2.1 Domínio A — Abertura, Agência/Município, Apresentação e Contratação

| Formulário (`.frm`) | Sistema / Linhas | Controles / Campos Principais | Ranges / Tabelas Alvo | Regra de Negócio / Validação |
|---|---|---|---|---|
| `Frm_Abertura.frm` | `amazonia_vba.txt` L20824–L22104 · `pronaf_vba.txt` L54311–L55310 | `List_Estado`, `List_Agencia`, `Combo_TipoOperacao`, `Combo_Fonte_Operacao`, `Combo_Finalidade_Operacao`, `Combo_TipoSistema`, `Combo_nome_Tipo_Plan`, `CusteioaRenovar`, `Chave_importacao`, `CodAutenticacao`, `Frame_CPF_PROJETISTA` | `Ag_Cod`, `CIC`, `ID_PESSOA`, `Nome`, `Analise_Finalidade`, `Analise_LimTotal`, `Analise_LimDisp`, `OPER_contrato`, `OPER_codPrograma`, `OPER_seqSubPrograma`, `Prog_CONTROPER`, `jsonDestSubPrograma` · `BD_PARTICIPANTES` | Define o modo da operação (nova proposta, renovação de custeio ou giro parcelado), vincula agência, projeta contexto de projetista externo (`UsuarioProjetista_FV`) e importa proposta prévia. |
| `Frm_AberturaLista.frm` | `pronaf_vba.txt` L56456–L56693 | `Btn_CriarProposta_Click`, `Btn_DowProposta`, `Btn_RestaurarBackup_Click` | `COD_MUN_IBGE`, `id_Proposta`, `nomePastaCliente`, `UsuarioProjetista_FV` | Gerencia ciclo de vida de propostas PRONAF na nuvem BASA (`api-pronaf`). |
| `Ag_Mun.frm` · `Frm_Ag_Mun.frm` · `Frm_Municip_Empreend.frm` | `amazonia_vba.txt` L13644–L13680, L29822–L30037 · `fcr_vba.txt` L5436–L5716 · `pronaf_vba.txt` L55311–L55448, L66934–L67045 | `List_Estado`, `List_Agencia`, `List_Estado2`, `List_Municipios` | `Ag_Cod`, `cAgencia`, `CGC_AGENCIA`, `AG_NIVEL`, `AGENCIA_MADRINHA_COD`, `AGENCIA_PAA`, `COD_CENTRAL`, `vSuper`, `UF`, `CMunic`, `COD_MUN`, `COD_MUN_BC`, `COD_MUN_IBGE`, `TIPOLOGIA_MUN`, `FAIXA_FRONTEIRA`, `BAIXA_RENDA`, `MOD_FISCAL`, `Inad_Ag`, `Inad_Ag_Data` · `BD_AGENCIAS`, `BD_CENTRAIS`, `BD_ESTADOS`, `BD_MUNICIPIOS` | **Chave dupla territorial:** distingue o código IBGE (`COD_MUN_IBGE`) do código Bacen (`COD_MUN_BC`) e carrega automaticamente tipologia PNDR, faixa de fronteira, módulo fiscal e taxa de inadimplência da agência (`Inad_Ag`, crítica para alçada). |
| `APRESENTACAO.frm` / `Apresentacao.frm` | `amazonia_vba.txt` L2930–L3335 · `projrural_vba.txt` | `CPF`, `NOME`, `ENDERECO`, `CONTA`, `DCont`, `NCont`, `FINALIDADE`, `FATURAMENTO`, `FATURAMENTO_DATA`, `Combo_MesComerc`, `MesComercAut`, `GIRO_AUT/MAN/PERC`, `INV_AUT/MAN/PERC`, `MEI_RECEITAS`, `MEI_CUSTOS`, `MEI_DAS`, `DataInadAgencia` | `AGENCIA_MADRINHA_COD`, `PROPOSTA_C_PLANONEG`, `ROBPJ`, `ReceitaBruta`, `Rec_Desc`, `Program` · `BD_PROG_GRUP_` | Captura síntese cadastral, conta corrente de débito, faturamento bruto de referência (`ROBPJ`/`ReceitaBruta`), percentual de capital de giro vs. investimento e bloco simplificado MEI. |
| `CONTRATACAO.frm` / `Contratacao.frm` | `amazonia_vba.txt` L58598–L58680 · `projrural_vba.txt` | `DCont` (data de contratação), `NCont` (número do contrato) | `DIA_VENCIMENTO`, `ConfigMenus` | Ancora o calendário de dias úteis (`FORMA_PAGTO`) e dias corridos (`CET`). |
| `frm_Login.frm` / `Frm_Login.frm` | `amazonia_vba.txt` L60044–L60090 · `pronaf_vba.txt` L63012–L63065 | `tx_user`, `tx_pwd` | `login_username` (OAuth2/OIDC `sso-basa` realm `projetistas` ou `basa-realm`) | Autenticação para consumo das APIs REST internas e externas do BASA. |

### 2.2 Domínio B — Participantes, Cadeia Societária, CNAE, DAP/CAF e INCRA

| Formulário (`.frm`) | Sistema / Linhas | Controles / Campos Principais | Ranges / Tabelas Alvo | Regra de Negócio / Validação |
|---|---|---|---|---|
| `Frm_Participantes.frm` | `amazonia_vba.txt` L58985–L59430 · `fcr_vba.txt` L11715–L12308 · `projrural_vba.txt` · `pronaf_vba.txt` | `tx_CPF_CNPJ`, `Combo_PARTICIPACAO`, `Combo_ENDIV_AUT` (`SIM`/`NÃO`), `CodAutenticacao`, `Lista_Participantes`, `CheckBox_Cond`, `txt_NomeCond`, `Txt_Partic` (% participação), `Combo_Partic_Agregados`, `OptionButton1/2` | `PARTICIPANTE_SELECIOANDO`, `PARTICIPANTE_SELECIOANDO_ENDIV`, `CheckBox_Cond`, `NomeCond`, `QtdPartic` · `BD_PARTICIPANTES` | **Multi-participante obrigatório:** suporta Titular, Cônjuge, Coemitente, Avalista, Interveniente Garantidor, Condômino e Sócio/Controlador. Valida obrigatoriedade de `Participação` e `Endividamento Automático` e impede duplicidade de papel. |
| `Frm_Participantes_Outros.frm` | `pronaf_vba.txt` L49593–L50936 | `tx_CPF_CNPJ`, `CPFouCNPJ_manual`, `nome_Participante_manual`, `ComboTipoPessoa`, `ComboEstadoCivil`, `Combo_PARTICIPACAO`, `Combo_VinculoTitular`, `Txt_Proposta`, `ListBox_ParticipantesManuais` | `AssisTec_cpf_cnpj`, `UsuarioProjetista_FV` · `BD_PARTICIPANTES`, `DADOS_RURAL_PARTICIPANTES`, `DADOS_RURAL_PARTICIPANTES_ESTADOCIVIL`, `DADOS_RURAL_PARTICIPANTES_Manual` | Cadastro manual complementar para projetista externo quando o participante não está pré-carregado no cadastro bancário (`AMZCAD`), incluindo CPF/CNPJ da Assistência Técnica (`AssisTec_cpf_cnpj`). |
| `Frm_ListaPartipantes01.frm` | `checklist_vba.txt` L264–L384 | `CforListaDeParticipantes01`, `ListaBens` | `Lis_cpf_cnpj_Particip01` | Seleção de participantes para emissão de checklists e declarações individuais. |
| `Frm_PesquisaCnae.frm` | `amazonia_vba.txt` L17775–L17791 | `Txt_Cnae`, `Btn_PesquisaCnae_Click` | `BD_CNAE` (`COD_CNAE`, `DIVISAO`, `GRP_CLAS`, `Empreendimento`) | Enquadramento da atividade empresarial no catálogo CNAE do CONTROPER. |
| `Frm_PesquisaIncra.frm` | `amazonia_vba.txt` L33009–L33175 | `Label_CPFCNPJ`, `Label_Nome`, `Label_Captcha`, `txt_Captcha`, `Btn_Consultar` | `Data_Consulta_ASSENTADO`, `Qtd_Consulta_ASSENTADO`, `REGULARIDADE_ASSENTADO` · `PORTAL_CIDADANIA_ASSENTADO` | Consulta pública na Sala da Cidadania INCRA para verificar regularidade de assentado da reforma agrária. |
| `frm_CertidaoINCRA.frm` · `frm_CertidaoINCRA_antigo.frm` | `amazonia_vba.txt` L58681–L58984, L56667–L56787 | `OptBtn_Assentado`, `OptBtn_Titulado`, `nome_pronafiano`, `data_emissao`, `qtd_dias_validade`, `matricula_cartorio_Titulado`, `data_registro_cartorio_Titulado` | `data_Certidão_ASSENTADO`, `dias_validade_Certidão_ASSENTADO`, `matricula_cartorio_Titulado`, `data_registro_cartorio_Titulado` · `BD_PARTICIPANTES` | Registra certidão INCRA de assentado ou título definitivo registrado em cartório (matrícula + data de registro). |

### 2.3 Domínio C — Enquadramento, Programa, Subprograma, Empreendimentos SICOR e Taxas

| Formulário (`.frm`) | Sistema / Linhas | Controles / Campos Principais | Ranges / Tabelas Alvo | Regra de Negócio / Validação |
|---|---|---|---|---|
| `Frm_ProgramaFinalidade.frm` | `amazonia_vba.txt` L4185–L5956 | `Combo_Programa`, `Combo_SubPrograma`, `Combo_Atividade`, `Combo_ProgPLAN`, `FINALIDADE`, `PROGRAMA`, `Taxa_pre`, `Taxa_pos`, `TaxaNegociada_S_N`, `BtnTaxaNegociada` | `Analise_Finalidade`, `Area01`, `COD_MUN_BC`, `PROG_COD_FINALIDADE`, `ProgVerde`, `Prop_AtividadeControper`, `Prop_SubProgControper`, `Prop_TaxaControper`, `Prop_TaxaNegociada`, `JurosSubProgramaDst`, `ProdutoProvedorLC` · `BD_PROGRAMAS_02`, `CONSULTA_PROG_SUB_PROG_PLAN_CUSTEIO` | Hierarquia oficial em 5 níveis: **Fonte → Programa → Subprograma → Finalidade → Atividade**, derivando prazos máximos, taxa pré/pós-fixada e elegibilidade a Programa Verde (`ProgVerde`). |
| `ProgramaFinalidade02.frm` | `pronaf_vba.txt` L56694–L58461 | `Combo_Fonte_Operacao`, `Combo_ProgCONTROPER`, `Combo_SubPrograma`, `Combo_Finalidade`, `Combo_Area`, `Combo_Atividade`, `Combo_Porte`, `Combo_TipoRenda`, `Combo_Destinacao`, `List_DadosSubPrograma`, `List_DetalhesSubPrograma` | `Cod_Destinacao`, `Cod_PorteCONTROPER`, `TIPOLOGIA_CLASSIFICACAO`, `Prog_CONTROPER`, `jsonDestSubPrograma` | Equivalente PRONAF/FIP v2: cruza porte, tipo de renda, tipologia municipal e regras do subprograma CONTROPER. |
| `Frm_Empreendimentos.frm` · `Frm_Empreendimentos_Vinculados.frm` | `amazonia_vba.txt` L33849–L35086, L28424–L28486 · `pronaf_vba.txt` L60382–L61740 | `ComboAtividade`, `ComboFinalidade`, `ComboModalidade`, `TxtProduto`, `Lista_Empreendimento`, `Lista_Destinacoes`, `Btn_BuscarSistemas_Click`, `Btn_FiltrarCultivar_Click`, `Btn_LancaDadosSolo`, `tbox_orcamento_linha_i/f` (68 controles em Amazônia Rural) | `SP_CODIGO_SISTEMA`, `SP_PRODUTO`, `SP_ATIVIDADE`, `APLICACAO_CREDITO_DENTRO_IMOVEL`, `Prop_Prazo`, `Prop_PrazoDefault`, `Pz_Total`, `Fonte_CONTROPER_01`, `jsonDestSubPrograma` | Seleciona o código oficial **RECOR/SICOR** (14 dígitos) e o **Sistema de Produção BDAGRO** (cultivar, solo, manejo, clima, irrigação, integração), vinculando cada destinação às linhas de orçamento da planilha. |
| `NivelParticipacao.frm` · `NivelParticipacao_Proj.frm` | `amazonia_vba.txt` L19825–L20029 · `projrural_vba.txt` | `Combo_Programa`, `Fonte`, `Origem`, `PORTE`, `Txt_Nivel_ROB`, `Txt_Nivel_PBASA`, `Txt_Nivel_BNDES`, `NCieTec`, `NHitPagto`, `NIRel`, `NLimPart`, `NMeso`, `NProjF`, `NRCli` | `HistAtraso`, `OperBanco_SN`, `RatingRisco`, `Prop_FonteCod`, `Prop_ProgCod`, `Rec` · `BD_PROG_GRUP_` | Calcula o **teto de participação do financiamento** conforme porte, mesorregião, histórico de pagamentos, rating de risco e projeto de inovação/C&T. |
| `JurosBndes.frm` · `JurosNegociados.frm` | `amazonia_vba.txt` L23038–L23095, L68711–L68741 | `SpreadBanco`, `SpreadBNDES`, `txt_Taxa` | `Prop_Taxa`, `TAXA_SPREAD_BANCO_PROP`, `TAXA_SPREAD_BNDES_PROP` | Parametrização de spreads BNDES (TLP) e taxa negociada quando autorizada. |

### 2.4 Domínio D — Agronomia, Solo, Calendário Agrícola, Pecuária e Veículos

| Formulário (`.frm`) | Sistema / Linhas | Controles / Campos Principais | Ranges / Tabelas Alvo | Regra de Negócio / Validação |
|---|---|---|---|---|
| `Frm_Classificacao_Solo.frm` | `amazonia_vba.txt` L11146–L11302 | `Areia`, `Argila`, `Silte`, `Total_perc`, `Combo_AguaDisponivel`, `Combo_tipo_solo` | `Perc_AreiaTemp`, `Perc_ArgilaTemp`, `Perc_SilteTemp`, `TipoSolo_AD_Temp`, `TipoSolo_Tradicional` | Classificação granulométrica (Areia + Argila + Silte = 100%) e Água Disponível (AD1–AD6, ZARC/MAPA) para enquadramento SICOR/PROAGRO. |
| `Frm_CalendarioAgric.frm` · `Frm_Calendario.frm` | `amazonia_vba.txt` L53870–L54206, L53736–L53869 | `Frame_EmFoco`, `Tx_EmFoco` (seleção de janelas de plantio/colheita por decêndio/mês) | Alimenta `dataInicioPlantio`, `dataFimPlantio`, `dataInicioColheita`, `dataFimColheita` no JSON FIP | Validação do calendário agrícola ZARC. |
| `Pecuaria.frm` · `Evolucao.frm` | `projrural_vba.txt` L17018–L18038 · `fcr_vba.txt` L14904–L15126 | `ComboRecria`, `ComboTipoRecria`, `ComboEngorda`, `BtnDescarteNovilhas_Click` + parâmetros de taxa de natalidade, mortalidade, desfrute, lotação UA/ha e evolução do rebanho | `NRecria`, abas de evolução de rebanho e suporte forrageiro | Modela capacidade de suporte de pastagem e evolução plurianual do rebanho (cria/recria/engorda/leite). |
| `Veiculos.frm` | `projrural_vba.txt` L20862–L21148 | Cadastro de veículos/máquinas financiáveis em projeto rural | Orçamento de investimento `ORÇA` | Discriminação técnica de veículos e implementos. |

### 2.5 Domínio E — Imóveis, Glebas Georreferenciadas, CAR e Socioambiental (Terras/Agrotools)

| Formulário (`.frm`) | Sistema / Linhas | Controles / Campos Principais | Ranges / Tabelas Alvo | Regra de Negócio / Validação |
|---|---|---|---|---|
| `Frm_Imoveis.frm` | `amazonia_vba.txt` L832–L1101 | `ListBox_Imoveis`, `ListaBens`, `Txt_VlrComp`, `btn_VincularImovel`, `Btn_DesvincularImovel`, `btn_cadastrar_bens` | `Prop_Imo_I`, `A2:E41`, `TipoUsuario` | Vincula imóveis rurais de exploração (próprios ou arrendados) à proposta. |
| `ParticPatrimonio.frm` | `fcr_vba.txt` L15127–L15381 | `Combo_Imoveis`, `Lista_Participantes`, `Lista_ParticImoveis`, `Txt_ImovelNome`, `Txt_MatriculaImovel`, `Txt_AreaImovel` | `BD_PARTICIPANTES` | Associa percentuais de copropriedade entre múltiplos participantes e imóveis (valida soma de percentuais). |
| `Frm_Terras.frm` | `amazonia_vba.txt` L51736–L52433 · `pronaf_vba.txt` | `tipo_sistema` (`"BASA Ambiental"` ou `"Terras"`), `Txt_IDTerras`, `Txt_PropTerras`, `Txt_Proposta`, `Txt_Proponente`, `Txt_Cpf`, `Txt_DtCriacao`, `Txt_Finalidade`, `Txt_Status`, `Txt_Valor` | `origem_socioambiental`, `Terras_idProposta`, `Terras_numero_protocolo`, `Terras_status_processo`, `Terras_valor_proposta`, `Terras_Proponente_cpf_cnpj`, `Excecao_UsoTerras_FV` · `BD_TERRAS*` | Importa o dossiê socioambiental oficial do **BASA Ambiental / Terras (Agrotools)** — protocolo, CARs validados, sobreposições de embargo IBAMA, Unidade de Conservação, Terra Indígena e Floresta Pública Tipo B. |
| `Frm_VincularCAR.frm` | `amazonia_vba.txt` L28497–L28526 | `List_Car`, `Btn_VincularCAR_Click` | `Terras_numero_protocolo` · `BD_TERRAS_CAR` | Vincula recibos CAR retornados do dossiê socioambiental à destinação de crédito. |
| `Frm_ValidaGreba.frm` · `Frm_VincularGlebas.frm` · `Frm_ExigenciaGlebas.frm` | `amazonia_vba.txt` L35366–L36300, L28419–L28423, L33726–L33848 · `pronaf_vba.txt` | `ListBox_Sistema`, `ListBox_Glebas`, `ListBox_ImoveisAplicacao`, `TxtQuantidade`, `TxtProducao`, `Label_Area_Glebas`, `Label_Area_Imoveis`, `Label_Qtd_Glebas`, `List_Estado`, `List_Municipios` | `AreaValidadaPROD`, `Glebas_AreasPROD`, `Glebas_Vinculadas`, `StatusGrebaPROD`, `CARs_Analisados_FV`, `embargo_ibama_area_FV`, `APLICACAO_CREDITO_DENTRO_IMOVEL`, `TIPO_BENEFICIARIO_SICOR_DESCRICAO` · `BD_EMPREENDIMENTOS`, `CONS_GLEBAS_TERRAS_GROUP` | **Trava geoespacial crítica:** bloqueia se `"Área das Glebas Selecionadas é maior do que a área dos imóveis"`, valida área não cultivada (`areaNCultd`) e polígonos WGS84 exigidos pelo Bacen/SICOR. |

### 2.6 Domínio F — Patrimônio, Bens Manuais e Garantias / SISGARANTIAS

| Formulário (`.frm`) | Sistema / Linhas | Controles / Campos Principais | Ranges / Tabelas Alvo | Regra de Negócio / Validação |
|---|---|---|---|---|
| `Frm_Garantias.frm` · `VincGarantias.frm` | `amazonia_vba.txt` L17843–L18090, L20510–L20784 · `pronaf_vba.txt` L51012–L51718 | `ListaBens`, `ListBox_Garantias`, `Combo_TipoGarantia`, `Combo_Grau`, `Txt_VlrComp`, `GaHi`/`GaHVi`/`GaHi_GrSub` (hipoteca), `GaPi`/`GaPVi`/`GaPi_GrSub` (penhor), `GarFidej`/`GarFidejVal`/`GarFidej_Valor_Comp` (aval/fidejussória), `btn_VincularGarantia`, `btn_AdicionarNovoBem` | `Prop_Gar_I`, `Prop_Gar_F`, `LinhaCreditoSisgarantias`, `GarFidej`, `MEI_RENDA_AVALISTAS`, `Saldo_Devedor_Total` · `BD_SUB_TIPO_GARANTIA_BACEN`, `CONSULTA_BEN_SISGARANTIAS`, `Cons_BensDisponiveis` | Vincula bens reais (`idBem`) com controle de **margem livre** (`valorDisponivelBem` descontando ônus/contratos ativos), grau da garantia e classificação Bacen/SISGARANTIAS. |
| `Frm_SubTipoGarantias.frm` | `amazonia_vba.txt` L30038–L30092 · `pronaf_vba.txt` L50937–L51011 | `Txt_TipoBem`, `Txt_TipoGarantia`, `Combo_SubTipoGarantia` | `MsgPlan` · `BD_SUB_TIPO_GARANTIA_BACEN` | Mapeia tipo de bem + tipo de garantia ao `idSubtipoGarantia` exigido no `FIP_CONTROPER` `modelo_04`. |
| `Frm_BensManuais.frm` | `amazonia_vba.txt` L61124–L61702 · `pronaf_vba.txt` L5061+ | `ID_FISCAL`, `NOME`, `TipoBem` (`IMÓVEL`, `MÓVEL`, `PRODUÇÃO AGRÍCOLA`), `naturezaBem`, `descricaoBem`, `numeroRegistro`, `areaLegal`, `quantidadeAgricola`, `quantidadeSemovente`, `valorAtualAvaliacao`, `cep`, `cidade`, `uf` | `BD_BENS_Manuais`, `BD_BENS_ManuaisModelo`, `BD_MUNICIPIOS`, `BD_PARTICIPANTES` | Cadastro manual de bens para projetista externo ou bem ainda não avaliado no AMZCAD; valida CEP e valor numérico de avaliação. |
| `Frm_MargemHipot.frm` · `GarantiasLimite.frm` · `Frm_ListaBens01.frm` · `Frm_ListaTitularesGarantias.frm` | `amazonia_vba.txt` L22965–L22990, L20479–L20509 · `checklist_vba.txt` L2240–L2431 · `pronaf_vba.txt` L51724–L51896 | `Btn_Sim_Click`/`Btn_Nao_Click` (`Prop_SomenteAval`), `ListaBens`, `Lista_Participantes` | `Analise_SomenteAval`, `Prop_SomenteAval`, `Lis_ID_Bens01`, `Lis_É_Imóvel01` · `BD_PARTICIPANTES` | Controla dispensa de garantia real (`SomenteAval`), margem hipotecária e seleção de titulares de garantias. |

### 2.7 Domínio G — Endividamento SCR, Contratos CONTROPER e Limites

| Formulário (`.frm`) | Sistema / Linhas | Controles / Campos Principais | Ranges / Tabelas Alvo | Regra de Negócio / Validação |
|---|---|---|---|---|
| `ENDIVIDAMENTO.frm` · `Endividamento.frm` · `EndividamentoProjetista.frm` | `amazonia_vba.txt` L31219–L32975 · `fcr_vba.txt` L12960–L14355 · `projrural_vba.txt` | 20 slots de dívidas (`Basa1..20`, `Gar1..20`, `ApScr1..20`, sistemas PRICE/SAC/SAM, carência, capitalização, juros, saldo devedor) — **553 Named Ranges** | `BD_DESCONSIDERA`, `BD_SCR_DESCONSIDERA`, `ConSCR_Anual_Analise_Exibicao_Detalhe*` | Permite conciliar e desconsiderar duplicidades entre contratos BASA e modalidades do SCR Bacen, alimentando o fluxo anual de serviço da dívida (20 anos). |
| `Frm_Endividamento_Limite.frm` · `Frm_Endividamento_Limite_Sub.frm` | `amazonia_vba.txt` L6381–L6421, L32976–L33008 | `ListContratos`, `Txt_Contrato`, `Txt_Cpf`, `Txt_IdPessoa`, `Txt_Nome`, `Txt_Participacao`, `Txt_Fonte`, `Txt_ValorContratado`, `Txt_SaldoDevedor`, `Txt_Vencimento`, `Combo_Finalidade`, `Txt_AmparadaEmLC` | Contratos ativos em limite de crédito | Classifica contratos amparados ou não em Limite de Crédito (LC). |
| `For_ConsultaContrato.frm` · `For_ConsultaContrato_FNO.frm` · `For_ListaContratos.frm` · `Limite.frm` | `amazonia_vba.txt` L20790–L20823, L68747–L68769 · `fcr_vba.txt` L4310–L4416 | `cx_txt_Numero_Contrato`, `TxB_CA/CP/LT/MI/RC/VU`, `S1..S5`, `X1..X5` | `contratoFormatado_Associado`, `num_complementarFNO` | Consulta de contratos associados/complementares FNO e cálculo de limite de crédito por carteira. |

### 2.8 Domínio H — Indicadores, DRE, TIR e Alçadas

| Formulário (`.frm`) | Sistema / Linhas | Controles / Campos Principais | Ranges / Tabelas Alvo | Regra de Negócio / Validação |
|---|---|---|---|---|
| `Copiar_DRE.frm` | `amazonia_vba.txt` L13–L331 | `DRE1`, `Lista_DRE`, `Lista_DRE_Datas`, `Txt_Data`, `Txt_Empresa`, `Txt_LL` | `B2:H29` (importação de DREs históricas) | Importa histórico de DRE de exercícios anteriores para análise CAPAG PJ. |
| `TIR.frm` | `projrural_vba.txt` L4830–L4910 · `fcr_vba.txt` L7707–L7764 | 6 checkboxes `C_TerraNua`, `C_CoberturaVegetal`, `C_Benfeitorias`, `C_Maquinas`, `C_Matrizes`, `C_Reprodutores` + valores `T_*` | `PRINCIP!L3:L8` e `PRINCIP!I3:J11` | Seleciona ativos preexistentes que compõem o $I_0$ da TIR rural. |
| `Alcada_OpLim.frm` | `projrural_vba.txt` | Regras de alçada por valor, risco e inadimplência da agência (`InadAg > 5%`) | `CCOA`, `CCOS`, `CODG`, `DIREX`, `CONSAD` | Ver detalhe completo das matrizes em `MOTOR-OFICIAL-BASA.md` §6.4. |

### 2.9 Domínio I — Geração de Proposta e Protocolo FIP/CONTROPER

| Formulário (`.frm`) | Sistema / Linhas | Controles / Campos Principais | Ranges / Tabelas Alvo | Regra de Negócio / Validação |
|---|---|---|---|---|
| `Frm_GerarProposta.frm` | `amazonia_vba.txt` L28706–L29821 | `Txt_Nome`, `Txt_Fonte`, `Txt_Valor`, `Txt_VctFinal`, `Txt_DataGeracao`, `Combo_Programa`, `Combo_SubPrograma`, `Combo_Area`, `Combo_Atividade`, `Combo_Finalidade`, `Combo_Porte`, `Combo_TipoRenda`, `Btn_PesEmpCod_Click`, `Btn_GerarProposta_Click` | `GERA_FIP`, `ContratoGeradoFlag`, `Analise_Validacao`, `PORTE_CONTROPER`, `Qtd_Garantias`, `utilizarSaldoLimiteFNO_FV` · 8 views `CONSULTA_*_CUSTEIO` | **Gate final de emissão:** exige *"súmula de operação sem pendências"* (`ValidarDadosFip()`), monta JSON `FIP_CONTROPER` via `JsonFIP_02.bas` e envia ao CONTROPER/SISGARANTIAS. |
| `Frm_GerarFIP_Lote.frm` | `pronaf_vba.txt` L41189–L41886 | `ListBox_Participantes`, `Bt_ValidarDados`, `Bt_GerarFIP`, `Bt_GerarCCB`, `MarcarTodos01`, `DesmarcarTodos01` | `numeroContratoFIP`, `grupoValidado_FV`, `vCPF_CNPJ_Proponente` · `BD_PARTICIPANTES` | Emissão em lote de propostas FIP (`modelo_04`) e Cédulas de Crédito Bancário (CCB) para grupos PRONAF. |
| `Frm_Erros.frm` · `Form_LocalEnvio.frm` | `amazonia_vba.txt` L35247–L35287 · `checklist_vba.txt` L3450–L3472 | `ListBox1`, `Btn_Reportar_Click`, `BtnGravarIlha_Click`, `BtnGravarIlha2_Click` | Log de inconsistências de sistemas de produção e destino de gravação do pacote de checklist | Trilha de diagnóstico de erros e despacho de pacote documental. |

---

## 3. Camada 2 — Modelo Relacional dos Bancos Access (`.accdb`)

### 3.1 Catálogo Extraído via `MSysObjects` (`mdbtools` nos 4 `*_Integracao.accdb`)

Os 4 bancos de integração funcionam como camada de **visões analíticas (`Type=5`)**, **relatórios oficiais (`Type=-32764`)** e **tabelas vinculadas (`Type=6`)** apontando para os respectivos bancos de dados (`AmazoniaRural_bd.accdb`, `Pronaf_bd.accdb`, `Limite_bd.accdb` e `PJOperacoes_bd.accdb` no CheckList).

| Banco de Integração | Linked Tables (`Type=6`) | Saved Queries (`Type=5`) | Relatórios (`Type=-32764`) |
|---|---:|---:|---:|
| `AmazoniaRural_Integracao.accdb` | **37** (`→ AmazoniaRural_bd.accdb`) | **18** (`ConSCR*`, `BENS_SALDOS`, `CONSULTA_MARGEM_SISGARANTIAS_*`, `Consulta_Glebas`, `RESTRITIVOS_CONSULTA`, `Cs_BD_SERASA_Atenuacao`) | **27** (`BD_SCR*`, `BD_SERASA`, `BD_CADIN`, `BD_CIOB`, `BD_DAP`, `BD_PORTALCIDADANIA_ASSENTADO`, `DECLARACAO_COORDENADAS`, `SALDO_BENS_GARANTIA`, `MARGEM_CALC_GIRO`, `PLANO*`, `MEI_*`, `RESTRITIVOS*`, `RISCO`) |
| `Pronaf_Integracao.accdb` | **35** (`→ Pronaf_bd.accdb`) | **16** (espelho de Amazônia Rural) | **25** (inclui `DECLARACAO_COORDENADAS`, `BD_DAP`, `BD_PORTALCIDADANIA_ASSENTADO`, `SALDO_BENS_GARANTIA`) |
| `Limite_Integracao.accdb` | **23** (`→ Limite_bd.accdb`) | **13** (inclui `CONTRATOS_LIQUIDADOS`, `CONTROPER_HISTORICO_CONTRATO`) | **8** (`BD_SCR*`, `BD_SERASA`, `BD_CADIN`, `BD_CIOB`, `RESTRITIVOS`, `RISCO`) |
| `CheckList_Integracao.accdb` | **22** (`→ PJOperacoes_bd.accdb`) | **12** (`ConSCR*`, `RESTRITIVOS_CONSULTA`) | **17** (`RESTRITIVOS`, `PLANO*`, `MEI_*`) |

### 3.2 Dicionário Completo de Tabelas `.accdb` e Colunas Reconstruídas (VBA + `MSysQueries`)

Ao todo foram mineradas **109 tabelas e consultas Access** nos 5 dumps VBA. Abaixo estão as **entidades físicas canônicas** agrupadas em 7 subdomínios, com suas colunas exatas:

#### Grupo 1 — Participantes, Relacionamento Bancário, DAP/CAF e INCRA

| Tabela Access | Sistemas | Colunas Mineradas (Origem: `MSysQueries` + VBA ADO/SQL) |
|---|---|---|
| `DADOS_RURAL_PARTICIPANTES` *(e `_Manual`, `_ESTADOCIVIL`)* | Todos os 5 sistemas (`Integração.bas`, `IntegraçõesAccess.bas`) | **Identificação:** `ID_PESSOA`, `ID_PESSOA_02`, `COD_PARTICIPANTE`, `PARTICIPANTE_COD`, `CPF_CNPJ`, `CPF`, `NOME`, `PF_PJ`, `SEXO`, `RG`, `PROFISSAO`, `REGIME`, `ENDERECO`, `ESTADO`, `CONTA_CORRENTE`, `DOCUMENTO_CONSTITUICAO`, `DT_CONST_EMPRESA`, `DT_INI_ATIV`, `NU_CAPITAL_SOC`, `CODIGO_CNAE`, `DESCRICAO_CNAE`, `ID_ATIV_CNAE` · **SICOR/DAP:** `BENEFICIARIO_SICOR`, `BENEFICIARIO_SICOR_COD`, `DAP`, `ENQUADRAMENTO`, `OUTORGA`, `validade` · **Rendimentos:** `RENDIMENTO_TOTAL_BRUTO`, `RENDIMENTO_TOTAL_LIQUIDO`, `RENDIMENTO_TOTAL_DAP`, `RENDIMENTO_TOTAL_RBIRE` · **Risco Pessoa:** `RISCOPESSOA_CLASSIFICACAO`, `RISCOPESSOA_CONCEITO`, `RISCOPESSOA_PONTUACAO`, `RISCOPESSOA_VIGENCIA`, `RISCOPESSOA_DTINICIO`, `RISCOPESSOA_DTFIM`, `RISCOPESSOA_EXP_CRED`, `RISCOPESSOA_HAB_PAGTO` · **Status Restritivo/Cadastral:** `CAD_SITUACAO`, `CAD_ATUALIZADO_EM`, `CAD_ORGANIZADO_EM`, `CAD_PEP`, `CAD_RFB`, `CAD_RFB_DATA`, `CAD_SCR`, `CAD_SCR_DATA`, `CAD_SERASA`, `CAD_SERASA_DATA`, `CAD_CADIN`, `CAD_CADIN_DATA`, `CAD_CIOB`, `CAD_CIOB_DATA`, `CAD_CEIS`, `CAD_CEIS_DATA`, `CAD_DAP`, `CAD_DAP_DATA` |
| `DADOS_RURAL_RELACIONAMENTO` | Amazônia Rural, FCR (`Integração.bas:L38513`) | `ID_FISCAL`, `ID_PESSOA`, `codigoCliente`, `cicCnpj`, `NOME`, `TipoPessoa`, `tipoRelacionamento`, `QtdRel`, `cicloCadastral`, `situacaoCadastral`, `vencimentoCadastro`, `porteEmpresa`, `ramoAtividadeCNAE`, `valorCapitalSocial`, `valorIntegralizado`, `dataCapitalSocial`, `valorFaturamento`, `dataInicioFaturamento`, `dataFimFaturamento`, `valorPatrimonioLiquido`, `dataPatrimonioLiquido`, `lucroLiquido`, `valorDepreciacao`, `valorPassivoCirculante`, `valorPassivoExigivelLongoPrazo` |
| `BD_CONSULTAS_TEMP` | Todos os 5 sistemas | `CPF_CNPJ`, `ID_FISCAL`, `ID_PESSOA_02`, `NOME`, `PF_PJ`, `PARTICIPACAO`, `PARTICIPANTE_COD`, `ENDIV_AUT`, `CAD_SITUACAO`, `CAD_PEP`, `CAD_SCR*`, `CAD_SERASA*`, `CAD_CADIN*`, `CAD_CIOB*`, `CAD_CEIS*`, `CAD_RFB*`, `CAD_DAP*` |
| `DAP` · `DAP_TITULARES` | Amazônia Rural, PRONAF (`Integração03.bas:L56048`, `Integracao_DAP_CAF.bas`) | **DAP (53+ cols):** `numeroControleExterno`, `DAPPrincipalVinculada`, `ENQUADRAMENTO`, `descricaoDAPCategoria`, `caracterizacaoDoBeneficiario`, `OrganizacaoSocial`, `FLGDAValida`, `FLGUltimaVersao`, `flgdaexpirada`, `dataEmissao`, `validade`, `versao`, `areaEstabelecimento`, `areaImovelPrincipal`, `usoDaTerra`, `municipioUF`, `cpfcnpjdoProprietarioPrincipal`, `nomeDoProprietarioDoImovelPrincipal`, `EmissorDAPCNPJ`, `EmissorDAPRazaoSocial`, `EmissorDAPCPFRepresentante`, `EmissorDAPNomeRepresentante`, `EmissorDAPLocalEmissao`, `Titular1DAP*` e `Titular2DAP*` (`CPF`, `Nome`, `NomeDaMae`, `RG`, `DataNasc`, `Sexo`, `EstadoCivil`, `Escolaridade`, `TipoEndereco`, `Endereco`, `NumeroDoEndereco`, `CEP`, `NomeMunicipio`) |
| `PORTAL_CIDADANIA_ASSENTADO` | Amazônia Rural, PRONAF (`AA_Integracao_Incra.bas:L33461`) | `CPF`, `CPF_CNPJ`, `NomeBeneficiario`, `CPFConjugue`, `NomeConjugue`, `SR` (Superintendência Regional), `PA` (Projeto de Assentamento), `NomePA`, `NumeroLote`, `municipio`, `SITUACAO`, `DataHomologacao`, `DataConsulta` |

#### Grupo 2 — Tabelas Territoriais, Agências e Referências Normativas

| Tabela Access | Sistemas | Colunas Mineradas |
|---|---|---|
| `BD_AGENCIAS` · `BD_CENTRAIS` · `BD_SUPER` | Amazônia, PRONAF, FCR, CheckList | `AGENCIA`, `AGENCIA_NUMERO`, `CNPJ`, `COD_MUN`, `MUNICIPIO`, `ESTADO`, `SUPER`, `INAD_AG` (taxa de inadimplência da agência), `INAD_AG_DATA` |
| `BD_MUNICIPIOS` · `BD_ESTADOS` | Todos os 5 sistemas | `COD_MUN`, `COD_MUNIC`, `codIbge`, `MUNICIPIO`, `ESTADO`, `TIPOLOGIA`, `TipologiaSubRegC01`, `DINAMISMO_C01`, `BAIXA_RENDA`, `FAIXA_FRONTEIRA`, `MOD_FISCAL` (tamanho do módulo fiscal em ha), `FATOR_LOC` (fator de localização PNDR) |
| `BD_CNAE` | Amazônia Rural (`Controper.bas:L17813`) | `COD_CNAE`, `DIVISAO`, `GRP_CLAS`, `Empreendimento` |
| `BD_FERIADOS` · `BD_INDICADORES` · `BD_SUBPROGRAMA_PRAZO` · `BD_FINALIDADE` · `BD_PUBLICO_PRONAF_01` | Amazônia Rural, Limite | `DATA_FERIADO` (calendário de dias úteis base 252); `DATA`, `valor` (séries IPCA/TLP/FAM); prazos máximos por subprograma; `CPF_01`, `LIMITE_APLICADO` |

#### Grupo 3 — Patrimônio, Imóveis e Garantias (AMZCAD / SISGARANTIAS)

| Tabela Access | Sistemas | Colunas Mineradas |
|---|---|---|
| `BD_BENS` · `BD_BENSCAD` | Amazônia, PRONAF, ProjRural (`Integração.bas:L38846`) | **44 cols:** `ID_FISCAL`, `ID_PESSOA`, `idBem`, `TipoBem`, `naturezaBem`, `descricaoBem`, `descricaoTipoUso`, `tipoUso`, `indRural`, `terraNua`, `areaReal`, `areaLegal`, `areaConst`, `quantidadeAgricola`, `quantidadeSemovente`, `valorInformado`, `valorAnteriorAvaliacao`, `valorAtualAvaliacao`, `dataAvaliacao`, `laudoAvaliacao`, `observacaoAvaliacao`, `percentualParticipacao`, `valorParticipacao`, `onusBem`, `emGarantiaBasa`, `bemComprovado`, `bemExploravel`, `bemFinanciado`, `possuiSeguro`, `logradouro`, `numero`, `complemento`, `bairro`, `cep`, `cidade`, `uf`, `nomeCarteira`, `comarcaCarteira`, `numeroRegistro`, `numeroLivro`, `numeroFolha`, `dataInfoFin` |
| `BD_BENS_Manuais` · `BD_BENS_ManuaisModelo` | Amazônia, PRONAF (`Frm_BensManuais.frm`) | `ID_BENS`, `ID_FISCAL`, `ID_PESSOA`, `idBem`, `TipoBem`, `naturezaBem`, `descricaoBem`, `numeroRegistro`, `areaLegal`, `cep`, `cidade`, `uf`, `valorInformado`, `valorAtualAvaliacao`, `valorDisponivelBem`, `chave_txt` |
| `BD_BENS_SISGARANTIAS` · `BD_SISGARANTIAS_LINHAS_PRODUTO` | Amazônia, PRONAF (`Integração.bas:L41912`) | `ID_FISCAL`, `ID_PESSOA`, `idBem`, `TipoBem`, `descricaoBem`, `idSubTipoGarantia`, `valorTotalBem`, `valorDisponivelBem`, `percentualMinimoExigido`, `percentualMaximoExigido` |
| `CONTROPER_CONTRATOS_GARANTIAS` · `_CALC` · `MARGEM_GARANTIA_CALC` | Amazônia, PRONAF (`IntegraçõesAccess.bas:L46712`) | `ID_FISCAL`, `ID_PESSOA`, `ID_BEM`, `Contrato`, `forcod`, `CTRCODSIT`, `CTRVLROFC`, `CTRDATVNC`, `dt_emissao`, `TIPO_GARANTIA`, `codTipoGarantia`, `codPosseGarantia`, `codSitGarantia`, `grauGarantia`, `VALOR_BEM`, `VALOR_AVALIADO`, `Garantia_Exig`, `Saldo`, `PercCalc`, `ValorAComp`, `ValorComprometido`, `SaldoDisponivelBem_Antes`, `SaldoDisponivelBem_Depois`, `ordem` |

#### Grupo 4 — Contratos Ativos e Propostas FIP / CONTROPER

| Tabela Access | Sistemas | Colunas Mineradas |
|---|---|---|
| `BD_FIP01_CONTROPER` *(Cabeçalho do Contrato)* | Amazônia, PRONAF (`Integração.bas:L39624`) | **40 cols:** `ID_FISCAL`, `ID_PESSOA`, `Agencia`, `ano`, `Contrato`, `CtrSeq`, `digito`, `num_Proposta`, `Area`, `PORTE`, `SITUACAO`, `ativ_cliente`, `tipo_instrumento`, `cod_oper_banco_central`, `cod_unid_monetaria_oficial`, `dt_emissao`, `dt_calculo_contrato`, `dt_vencimento`, `dt_liq`, `dt_primeira_fiscalizacao`, `prazo_global_operacao`, `prazo_amortizacao`, `cod_forma_amortizacao`, `forma_amortizacao`, `esquema_amortizacao`, `freq_amortizacao`, `freq_amortizacao_carencia`, `esq_liberacao`, `valor_total_contrato`, `valor_total_contrato_paralela`, `tx_bonus_adimplencia`, `indicador_fampe`, `percentual_risco_f_aval`, `indicador_transferencia`, `indicador_valor_percentual`, `fonte_geracao_contrato`, `numero_convenio`, `cod_novo_contrato`, `num_contrato_ant`, `numero_man_contrato_anterior` |
| `BD_FIP02_CONTROPER` *(Destinações / Empreendimento)* | Amazônia, PRONAF (`Integração.bas:L39797`) | **44 cols:** `ID_FISCAL`, `ID_PESSOA`, `Agencia`, `ano`, `Contrato`, `CtrSeq`, `destSeq`, `codFonteRecursos`, `codPrograma`, `seqSubPrograma`, `codigoFinalidade`, `codAtivContrato`, `CodEmpreendimento`, `codDetEmpreendimen`, `tabelaEmpreendimento`, `CodMunicipio`, `codOperacaoBacen`, `codSituacaoDest`, `codProdutoFinanciado`, `unProdutoFinanciado`, `areaProdutiva`, `unAreaEmpreendimen`, `baseProdArea`, `unBaseProducao`, `previsaoProducao`, `unPrevisaoProducao`, `inicioSafra`, `fimSafra`, `valorContratadoDest`, `parcRecProp`, `indValorPer`, `PrazoCarencia`, `prazoAmortizacao`, `dtCarencia`, `dtVencPrimeiraParcela`, `dtInicioCapitalizacao`, `dtFinalCapitalizacao`, `esquemaDeAmortizacao`, `freqAmortizacao`, `formaCompParcelas`, `indicAssistTecnica`, `codTipoSeguro`, `qtdEmpregosGerados`, `nroExternoContrato` |
| `BD_FIP03_CONTROPER` *(Participantes da Operação)* | Amazônia, PRONAF (`Integração.bas:L40115`) | `ID_FISCAL`, `ID_PESSOA`, `Agencia`, `ano`, `Contrato`, `CtrSeq`, `codCliente`, `codTipoOperacao`, `codTipoParticipacao`, `codSituacaoParticipacao`, `codMotSubstituicao`, `dtSubstituicao` |
| `BD_FIP04_CONTROPER` *(Garantias da Operação)* | Amazônia, PRONAF (`Integração.bas:L39971`) | `ID_FISCAL`, `ID_PESSOA`, `Agencia`, `ano`, `Contrato`, `CtrSeq`, `codCliente`, `codTipoParticipacao`, `tipoOperacao`, `codBemAmzcad`, `tipoBemAmzcad`, `codTipoGarantia`, `codSitGarantia`, `codPosseGarantia`, `tipoPosse`, `grauGarantia`, `qtdItensGarantia`, `unRefItens`, `dtRefValorizacao`, `motivoSubstit`, `dtSubstituicao` |
| `BD_CONTRATOS` · `BD_CONTRATOS_CONTROPER` · `BD_CONTRATOS_CONTROPER_DESTINACAO` · `BD_CONTRATOS_CONTROPER_DESTINACAO_SALDO` · `BD_CONTRATOS_CONTROPER_LIMITE` · `BD_CONTRATOS_CONTROPER_PARCELAS_PAGAS` | Amazônia, Limite, PRONAF | `Contrato`, `DEST_SEQ`, `ID_FISCAL`, `ID_PESSOA`, `forcod`, `cod_Programa`, `cod_SubPrograma`, `COD_EMPREENDIMENTO`, `FINALIDADE`, `CTRCODSIT`, `CTRVLROFC`, `CTRDATVNC`, `VALOR_CONTRATADO`, `VALOR_CONTRATADO_DEST`, `SALDO_PRINCIPAL`, `saldo_juros`, `SALDO_CORRECAO`, `SALDO_TOTAL`, `SLDDEVEDOR`, `sldvencido`, `TIPO_SALDO`, `CODIGO_DESPESA`, `DT_REFERENCIA_SALDO`, `TAXA_JUROS`, `INDICE_CORRECAO`, `PZCARENCIA`, `PZTOTAL`, `FrequenciaAmtz`, `QtdParcelas`, `PROXIMAPARCELA`, `dtContratacao`, `vencimentoFinal`, `qtdparcdia`, `somaparcdia`, `qtdparcatr`, `somaparcatr`, `przmedio` |

#### Grupo 5 — Endividamento SCR (Bacen) e Restritivos

| Tabela Access | Sistemas | Colunas Mineradas (`MSysQueries::ConSCR*` + `M_IntegraçãoRestritiva.bas`) |
|---|---|---|
| `BD_SCR` · `BD_SCR_CONSOLIDADO` | Todos os 5 sistemas | **Cabeçalho (`BD_SCR_CONSOLIDADO`):** `Cpf_Cnpj_Cliente`, `DataBase`, `qtdInstituicoes`, `qtdOperacoes`, `qtdOperacoesSubJudice`, `responsabilidadeTotalSubJudice`, `percDocProcessados`, `percVolProcessado` · **Detalhe por modalidade (`BD_SCR`):** `codigoModalidade`, `descricaoDominio`, `descricaoSubDominio`, `variacaoCambial`, `somaAvencer` + **32 faixas oficiais de vencimento Bacen (DOC 3040)** extraídas de `MSysQueries`: limites/créditos a liberar (`20`, `40`, `60`, `80`), a vencer (`110`, `120`, `130`, `140`, `150`, `160`, `165`, `170`, `175`, `180`, `190`, `199`), vencidos (`205`, `210`, `220`, `230`, `240`, `245`, `250`, `255`, `260`, `270`, `280`, `290`) e prejuízo (`310`, `320`, `330`) |
| `BD_SCR_ANALISE` · `_CONSIDERADA` · `_CONSIDERADA_DOBRO` · `_DESCONSIDERA` | Todos os 5 sistemas | `CODIGO`, `DESCRICAODOMINIO`, `DESCRICAOSUBDOMINIO`, `TaxaMensal`, `codModalidadeConsiderada`, `codModalidadeDobro`, `Desconsidera_` — parametrizam o rateio multi-ano em `ConScr_IndicesCorrecao_Analise` (`(1+TaxaMensal)^k` para $k \in \{0.5, 1, 1.5, 3, 6, 12, 18, 42, 54\}$) |
| `BD_SERASA` · `BD_CADIN` · `BD_CIOB` · `BD_Restritivos_Atenuacao` | Todos os 5 sistemas | **SERASA:** `Cpf_Cnpj_Cliente`, `DataConsulta`, `tipoRegistro`, `CategoriaDebito`, `codigoNatureza`, `descricaoNatureza`, `dataOcorrencia`, `valorOcorrencia`, `principal`, `nomeInstituicao`, `cnpjCredor`, `Contrato`, `numeroCartorio`, `praca`, `cidade`, `uf`, `subJudice` · **CADIN:** `Codigo`, `NOME`, `dataHora` · **CIOB:** `Status`, `descricaoStatus`, `dataInclusao`, `dataExclusao`, `motivoInclusao`, `qtdOcor` · **Atenuação:** `categoriaRestritivo`, `tipoRestritivo`, `valorRestritivo`, `percentualRestritivo`, `totalRestritivo`, `criterioAtenuacao`, `atenuado_FV`, `Mensagem` |

#### Grupo 6 — Demonstrações Contábeis PJ e Plano Simplificado MEI

| Tabela Access | Sistemas | Colunas Mineradas |
|---|---|---|
| `BD_BALANCO` | Amazônia Rural (`Integração.bas:L37322`) | **49 cols:** `idFiscal`, `idPessoa`, `ClienteNome`, `DtReferencia`, `ativoCircDispon`, `ativoCircTitReceber`, `ativoCircEstoque`, `ativoCircOutros`, `ativoCircOutrosValores`, `ativoCircTotal`, `ativoRLPValoresaReceber`, `ativoRLPTotal`, `ativoPermImoveis`, `ativoPermMaquinas`, `ativoPermMoveis`, `ativoPermDiferido`, `ativoPermTotal`, `ativoTotal`, `passivoCirFornecedores`, `passivoCirEmprestimos`, `passivoCirTitulos`, `passivoCirOutros`, `passivoCirTotal`, `passivoELPFornec`, `passivoELPFinanc`, `passivoELPFinancSocio`, `passivoELPOutros`, `passivoELPTotal`, `passivoTotal`, `plCapitalSocial`, `plOutros`, `plTotal`, `distVendasAvista/Ate30/30a60/60a90/Mais90`, `distComprasAvista/Ate30/30a60/60a90/Mais90` |
| `BD_DRE` · `BD_FATURAMENTO` | Amazônia Rural (`Integração.bas:L37234, L37271`) | **DRE:** `idFiscal`, `idPessoa`, `ClienteNome`, `DtReferencia`, `ReceitaBruta`, `CustoMercadoriasInsumosServicos`, `ResultadoBruto`, `DespesasAdministrativas`, `DespesasTributarias`, `DespesasFinanceiras`, `ResultadoAntesProvisao`, `ProvisaoParaIR`, `ResultadoExerc` · **Faturamento:** `DtReferencia`, `FaturamentoAnual`, `BaseTributacao` |
| `MEI_PLANO` · `MEI_PLANO_APLICACAO` · `MEI_FLUXOCAIXA` · `MEI_GARANTIAS` | Amazônia Rural, PRONAF, CheckList (`Relatorios.bas:L18125`) | `PL_MEI_COD`, `Ag_Cod`, `AG_NOME`, `PROPONENTE`, `PROPONENTE_CPFCNPJ`, `PROPONENTE_ENDERECO`, `FINALIDADE`, `DESCRICAO_SUMARIA`, `OBJETIVO_PROJETO`, `ASPECTOS_AMBIENTAIS`, `OUTRAS_CONSIDERACOES`, `VLR_PROJETO`, `VLR_FINANCIADO`, `VLR_REC_PROP`, `Carencia`, `PRAZO`, `RECEITAS_PROJETADAS`, `CUSTOS_PROJETADOS` + itens de aplicação (`DESCRIMINA`, `TIPO`, `Unidade`, `QUANTIDADE`, `VALOR_UNITARIO`, `VALOR_TOTAL`), fluxo (`DESCRI`, `SIMBOLO`, `VALOR_I`, `VALOR_II`) e garantias (`TIPO_GARANTIA`, `Grau`, `VALOR_AVALIADO`, `VALOR_COMPROMETIDO`, `RENDA_MENSAL_AVAL`) |

#### Grupo 7 — Socioambiental (Terras / BASA Ambiental / Agrotools) e Georreferenciamento (Glebas)

| Tabela Access | Sistemas | Colunas Mineradas |
|---|---|---|
| `BD_TERRAS` · `BD_TERRAS_BUSCAR` · `BD_TERRAS_PARTICIPANTES` · `BD_TERRAS_PROPONENTES` | Amazônia Rural, PRONAF (`Integração.bas:L40416`, `M_integracao_agrotools.bas`) | `idProposta`, `numero_protocolo`, `numero_fip`, `proposta_tipo`, `status_processo`, `FINALIDADE`, `valor_proposta`, `CPF_CNPJ`, `NOME`, `data_nascimento`, `Email`, `telefone`, `principal`, `Ativo`, `data_envio`, `Created`, `Modified`, `Message` |
| `BD_TERRAS_CAR` · `BD_TERRAS_IMOVEIS` · `BD_TERRAS_GOV_RESTRICAO` | Amazônia Rural, PRONAF (`Integração.bas:L41184`) | **CAR:** `idProposta`, `numero_protocolo`, `Recibo`, `Status`, `AreaTotal`, `AreaReserva_App`, `area_uso_ecofin`, `json_lista_CPF_CNPJ_CAR` · **Imóveis:** `car`, `Codigo`, `NOME`, `Tipo`, `Area`, `Status`, `Fonte`, `descricao`, `url` · **Restrições Governamentais:** `ID`, `Fonte`, `Tipo`, `Codigo`, `slug`, `descricao`, `cpf_cnpj`, `NOME`, `data`, `Url`, `conteudo_Json` |
| `BD_GLEBAS` · `BD_GLEBAS_TERRAS` · `BD_GLEBAS_PONTOS_TERRAS` | Amazônia Rural, PRONAF (`Integração.bas:L40247, L40856`) | `propostaId`, `trackId`, `COD_GLEBAS`, `GlebaId`, `numCar`, `json_situacao_car`, `codMunicGleba`, `empreendCod`, `Empreendimento`, `areaGlebaCalc`, `areaNCultd`, `somaAreaEmpreendInf`, `somaAreaEmpreendCalc`, `seqPto` / `ordem`, `Latitude`, `Longitude`, `altitude`, `dataCriacao`, `ID_FISCAL`, `ID_PESSOA` |

### 3.3 Ecossistema de APIs BASA que Alimentam o Modelo `.accdb`

| Serviço / Endpoint Oficial (extraído dos dumps VBA) | Módulo VBA de Origem | Tabelas `.accdb` Alimentadas |
|---|---|---|
| `sso-basa.prd.bancoamazonia.sa/auth/realms/basa-realm/protocol/openid-connect/token` & `sso-basa.bancoamazonia.com.br/auth/realms/projetistas/...` | `Integracao_Login.bas`, `M_IntegraçãoRestritiva.bas` | Autenticação OIDC (funcionário interno vs. projetista externo) |
| `api-credito-fomento.apps.ocp-prd.bancoamazonia.sa` (`POST /api/v1/propostas/...`, `/programas/subprograma`) | `Integração02.bas`, `Integração03.bas`, `JsonFIP_02.bas` | Envio do JSON `FIP_CONTROPER` e leitura de subprogramas/parâmetros |
| `api-pronaf.apps.ocp-prd.bancoamazonia.sa` / `api-pronaf.bancoamazonia.com.br/fomento` | `Integração05.bas`, `M_Conexoes.bas` | Persistência/recuperação de propostas `JSON_PLANILHA_PRONAF` |
| `api-provedor-limite.prd.bancoamazonia.sa/api/v1/limite/listarProdutosFomento` | `Integração02.bas`, `Integração03.bas` | Saldos de limite de crédito e produtos elegíveis |
| `api-restritivos.prd.bancoamazonia.sa/api/v1` | `M_IntegraçãoRestritiva.bas` | `BD_SCR`, `BD_SCR_CONSOLIDADO`, `BD_SERASA`, `BD_CADIN`, `BD_CIOB`, `BD_Restritivos_Atenuacao` |
| `amzcad-core.*.bancoamazonia.sa/pessoa/{id}/relacionamento-terceiros` & `ws.infocreditows.bancoamazonia.com.br` | `Integração.bas`, `Integração03.bas` | `DADOS_RURAL_PARTICIPANTES`, `DADOS_RURAL_RELACIONAMENTO`, `BD_BALANCO`, `BD_DRE`, `BD_FATURAMENTO`, `BD_BENS` |
| `endpoint.garantiasws.bancoamazonia.com.br` | `Integração.bas` (Amazônia/PRONAF) | `BD_BENS_SISGARANTIAS`, `BD_SISGARANTIAS_LINHAS_PRODUTO` |
| `rws1-credito/api/v1/contrato/controper*` e `/patrimonio-referencia/obter-ativo` | `Integração.bas` (CheckList/ProjRural) | `BD_FIP01..04_CONTROPER`, `BD_CONTRATOS_CONTROPER*`, `BD_GLEBAS`, PR do banco (RAS) |
| `api-socioambiental.prd.bancoamazonia.sa` & `www.terras.agr.br/ttc/ttc_propostas/*` | `M_integracao_agrotools.bas`, `M_GerarFip.bas` | `BD_TERRAS*`, `BD_GLEBAS_TERRAS`, `BD_GLEBAS_PONTOS_TERRAS` |
| `saladacidadania.incra.gov.br/Beneficiario/ConsultaPublica` | `AA_Integracao_Incra.bas` | `PORTAL_CIDADANIA_ASSENTADO` |

---

## 4. Camada 3 — Contrato Oficial JSON `FIP_CONTROPER` (`modelo_02`, `modelo_03`, `modelo_04`)

Os arquivos `json_FIP_CONTROPER_modelo_02.json` (Amazônia Rural, base), `json_FIP_CONTROPER_modelo_03.json` (Amazônia Rural, vigente — referenciado em `amazonia_vba.txt::JsonFIP_02.bas`) e `json_FIP_CONTROPER_modelo_04.json` (PRONAF Consolidado — referenciado em `pronaf_vba.txt::JsonFIP_02.bas`) definem o **payload oficial de protocolo eletrônico de propostas rurais no CONTROPER**.

### 4.1 Matriz Evolutiva de Campos (`modelo_02` × `modelo_03` × `modelo_04`)

| Caminho JSON | Tipo | `m02` | `m03` | `m04` | Origem / Semântica Oficial BASA |
|---|---|:---:|:---:|:---:|---|
| `modelo_json` | `string` | — | — | ✓ | Identificador de versão do template no PRONAF Consolidado |
| `areaCredito` | `string` | ✓ | ✓ | ✓ | Área de crédito CONTROPER (ex.: `"RURAL"`) |
| `codigoAgencia` | `int` | ✓ | ✓ | ✓ | Código numérico da agência BASA (`Ag_Cod`) |
| `descricaoProposta` | `string` | ✓ | ✓ | ✓ | Descrição sintética da operação/empreendimento |
| `garantiaReal` | `bool` | ✓ | ✓ | ✓ | Flag se há garantia real vinculada (`False` = somente aval) |
| `proagro` | `bool` | ✓ | ✓ | ✓ | Adesão ao PROAGRO / PROAGRO Mais |
| `numeroDestinacoes` | `int` | ✓ | ✓ | ✓ | Quantidade de itens no array `destinacoes[]` |
| `porteCliente` | `int` | ✓ | ✓ | ✓ | Código numérico de porte CONTROPER (`PORTE_CONTROPER` / `Cod_PorteCONTROPER`) |
| `tipoInstrumentoFormalizacao` | `string` | ✓ | ✓ | ✓ | Instrumento jurídico (ex.: `"CB"` = Cédula de Crédito Bancário) |
| `valorFinanciado` | `number` | ✓ | ✓ | ✓ | Valor total financiado da proposta (R$) |
| `valorRecursoProprio` | `number` | ✓ | ✓ | ✓ | Contrapartida total em recursos próprios (R$) |
| `receitaBrutalAgropecuaria` *(sic)* | `number` | ✓ | ✓ | ✓ | Receita Bruta Agropecuária Anual (RBA) — **preserva o typo oficial `"Brutal"`** |
| `matricula` | `int` | ✓ | ✓ | ✓ | Matrícula funcional do operador/gerente ou código do projetista |
| `codigoPrograma` | `int` | ✓ | ✓ | ✓ | Código numérico do programa no CONTROPER (`prgcod`) |
| `siglaFonte` | `string` | ✓ | ✓ | ✓ | Sigla da fonte de recursos (ex.: `"FNO"`, `"PRONAF"`) |
| `numeroPropostaSocioAmbiental` / `anoPropostaSocioAmbiental` | `int` | ✓ | ✓ | ✓ | Número e ano do protocolo socioambiental (Terras / BASA Ambiental) |
| `numeroPropostaAmazoniaRural` / `anoPropostaAmazoniaRural` | `int` | ✓ | ✓ | ✓ | Número e ano da proposta no sistema Amazônia Rural / PRONAF |
| `prazoAmortizacaoGlobal` / `prazoCarenciaGlobal` | `int` | ✓ | ✓ | ✓ | Prazos globais de amortização e carência (em meses) |
| **`destinacoes[]`** | `array` | ✓ | ✓ | ✓ | Cada finalidade/empreendimento da operação |
| `destinacoes[].codigoSubPrograma` | `int` | ✓ | ✓ | ✓ | Sequencial do subprograma CONTROPER (`spgseq`) |
| `destinacoes[].siglaAtividade` | `string` | ✓ | ✓ | ✓ | Sigla da atividade (`"PEC"`, `"AGR"`, etc.) |
| `destinacoes[].siglaFinalidade` | `string` | ✓ | ✓ | ✓ | Sigla da finalidade (`"CUS"`, `"INV"`, `"COM"`, `"IND"`) |
| `destinacoes[].sequencialDestinacao` | `int` | ✓ | ✓ | ✓ | Índice sequencial da destinação (`1..N`) |
| `destinacoes[].receitaBrutaEmpreendimento` | `number` | ✓ | ✓ | ✓ | Receita bruta esperada do empreendimento (R$) |
| `destinacoes[].assistenciaTecnica` | `bool` | ✓ | ✓ | ✓ | Flag de assistência técnica vinculada |
| `destinacoes[].valorFinanciado` | `number` | ✓ | ✓ | ✓ | Valor financiado na destinação (R$) |
| `destinacoes[].valorRecursoProprio` | `number` | — | ✓ | ✓ | Contrapartida própria discriminada por destinação *(novo em `m03`)* |
| `destinacoes[].vinculaComCar` / `numeroCar[]` | `bool` / `string[]` | ✓ | ✓ | ✓ | Vínculo obrigatório com recibos CAR (formato `UF-IBGE-HASH`) |
| **`destinacoes[].recorSicor`** | `object` | ✓ | ✓ | ✓ | Bloco regulatório **Bacen/SICOR** (MCR): `codigoEmpreendimentoRecor` (6d), `codigoEmpreendimentoSicor` (14d), `codigoSistemaProducao`, `quantidadeUnidadeProducaoFinanciadaBdAgro`, `dataInicioPlantio`, `dataFimPlantio`, `dataInicioColheita`, `dataFimColheita`, `anoSafraInicio`, `anoSafraFim`, `areaProducao`, `quantidadeUnidadeProducaoFinanciada`, `previsaoProducao`, `codigoMunicipioBacen` (código Bacen, ≠ IBGE) |
| `destinacoes[].recorSicor.sistemaProducaoSicor` | `object` | ✓ | ✓ | ✓ | `codigofaseCiclo` *(sic lowercase f)*, `graoSemente`, `tipoAgricultura`, `tipoCultivo`, `tipoIntegracao`, `tipoIrrigacao`. Em `m02`, `codigoCicloCultivar`, `codigoTipoSolo`, `codigoTipoManejo` ficavam no nível pai `recorSicor`; em `m03`/`m04` migraram para dentro de `sistemaProducaoSicor` junto com `codigoTipoClima`, `outrasPraticasManejo` e o sentinel `"naoUsar": "naoUsar"` |
| `destinacoes[].recorSicor.contestacaoSocioAmbiental` | `object` | — | ✓ | ✓ | Flags de contestação formal *(novo em `m03`)*: `contestacaoEmbargoIbamaCar`, `contestacaoUCCar`, `contestacaoFlorestaPublicaCar` |
| `destinacoes[].recorSicor.percentualBonusCAR` | `number` | — | ✓ | ✓ | Percentual de bônus/redutor de taxa por regularidade ambiental CAR *(novo em `m03`)* |
| `destinacoes[].recorSicor.proagro` | `object` | ✓ | ✓ | ✓ | `percentualProagro`, `valorParcelaCredito`, `percentualCoberturaRendaMinimaProagro`, `valorAdicionalFinanciado`, `valorCoberturaParcelaInvestimento`, `numeroSicorOperacaoInvestimento`; `m03`/`m04` adicionam `valorGarantiaRendaMinima` e `valorAdicionalTotal` |
| **`destinacoes[].glebas[]`** | `array` | ✓ | ✓ | ✓ | `areaGleba`, `areaNaoCultivadaGleba`, `vertices[]` (`sequencialVertice`, `longitude`, `latitude`, `altitude` — coordenadas geodésicas WGS84 extraídas de `BD_GLEBAS_PONTOS_TERRAS`) |
| **`destinacoes[].liberacoes[]`** | `array` | ✓ | ✓ | ✓ | Cronograma de desembolso datado: `dataLiberacao` (`YYYY-MM-DD`), `valorPrevisto` |
| **`destinacoes[].amortizacoes[]`** | `array` | ✓ | ✓ | ✓ | Cronograma de pagamento/capitalização: `dataAmortizacao`, `percentualAmortizacaoPrincipal`, `percentualAmortizacaoJuros`, `percentualAmortizacaoCorrecao`, `percentualCapitalizacaoJuros`, `valorPrincipal` (`JsonFIP_02.bas::M_ob_Padrao_Amortizacao`) |
| **`destinacoes[].orcamentoAplicacao[]`** | `array` (3 níveis) | ✓ | ✓ | ✓ | Árvore hierárquica: **Nível 1** `tipoItemOrcamento="GRUPO"` (grupo da planilha) → **Nível 2** `tipoItemOrcamento="GRUPO"` (grupo BDAGRO com `valorTotal`, `valorRecursoProprio`, `valorFinanciado`, `regraComprovacao.id`, `regraAutoComprovacao`, `liberacaoAutomatica`, `dataPrevista` ISO-8601) → **Nível 3** `tipoItemOrcamento="ITEM"` (`descricao`, `unidade`, `quantidade`, `valorUnitario`, `valorTotal`, `valorRecursoProprio`, `valorFinanciado`, `seguro`) |
| **`titularPrincipal`** | `object` | ✓ | ✓ | ✓ | `idPessoa` (ID interno AMZCAD), `codigoTipoBeneficiarioSicor`, `numeroDap` (DAP/CAF), `debitoAutomatico`, `codigoAgenciaConta`, `numeroContaCorrente` |
| **`proprietarios[]`** | `array` | ✓ | ✓ | ✓ | `idPessoa`, `imoveis[]` (`numeroCar`, `numeroCib` — antigo NIRF, `numeroSncr` — CCIR/INCRA, `outorgaAgua`, `percPreservacao`) |
| **`demaisParticipantes[]`** | `array` | ✓ | ✓ | ✓ | `idPessoa`, `codigoTipoParticipacao` (mapeado em `PesquisaCodParticControper`) |
| **`garantias[]`** | `array` | — | — | ✓ | *(Novo em `m04` / PRONAF)* `idPessoa`, `idBem` (AMZCAD/SISGARANTIAS), `idExigenciaClassificacao`, `idSubtipoGarantia` |

> **Alerta de interoperabilidade (typos preservados no contrato oficial):** Qualquer cliente que produza JSON para a API `FIP_CONTROPER` precisa respeitar literalmente as grafias `receitaBrutalAgropecuaria` (com `"l"`) e `codigofaseCiclo` (com `"f"` minúsculo), pois os desserializadores Java/Spring do CONTROPER esperam exatamente essas chaves.

---

## 5. Camada 4 — Comparação com o Modelo de Dados Atual do Desenvolve TO

### 5.1 Inventário do Modelo Atual do App

| Camada do Desenvolve TO | Arquivo / Origem | Dimensão Atual | Foco Modelado |
|---|---|---|---|
| **Motor MVPS Python** | `src/engine.py::MinimumViableProjectInputs` | **84 campos** (22 nós-raiz humanos + parâmetros tributários/RTC/WACC/ICMS-ST/estresse) | Viabilidade econômico-financeira industrial/empresarial (6 anos, 1 produto + 1 subproduto, CAPEX, folha, NCG, DRE, Fluxo, VPL/TIR/Payback/ICSD/PEO/PEF) |
| **Motor Java 21 Core** | `backend-java/.../dto/FcoProjectInputs.java` | **80 campos** (`@JsonAlias` snake_case) | Paridade dual centavo-a-centavo com o MVPS Python (`FinancialViabilityDAG`) |
| **Modelo Relacional FCO** | `src/domain_fco.py` + `supabase/migrations/003_fco_crud_hybrid_storage.sql` | **12 entidades** (`projects_fco`, `fixed_asset_items`, `financing_rules`, `financing_schedule`, `project_guarantees`, `products_and_bom`, `capacity_ramp`, `packaging_specs`, `labor_positions`, `indirect_tax_params`, `working_cap_params`, `project_submissions`) | Decomposição relacional da planilha empresarial legada (`anexo 3`, 249 colunas) + snapshots JSONB |
| **Grafo & Processos** | `supabase/migrations/001`, `005`, `008`, `011` (`viabilidade_graph`) | `projects`, `graph_nodes`, `graph_edges`, `strategic_vectors`, `processos`, `processo_movimentacoes`, `processo_anexos`, `cost_reference` | Persistência em grafo DAG, esteira de atendimento/anexos com análise IA e base oficial de custos (SIDRA/ANEEL/CONAB/PNCP/SINAPI) |
| **Exportador Digital e-FNO** | `src/documents.py::generate_efno_payload()` (v2.0) | 15 blocos JSON (`cabecalho_sistema`, `identificacao_proponente`, `enquadramento_fno_basa`, `discriminacao_usos_e_inversoes`, `discriminacao_fontes_recursos`, `indicadores_viabilidade_basa`, `cronograma_operacional`, `itens_financiaveis`, `quadro_emprego`, `garantias`, `condicoes_financiamento`, `indicadores_bancarios`, `usos_fontes_split_realizado`, `embalagem_detalhada`, `parecer_politica_regional`, `validacao_cadastral`) | Espelho legível do projeto empresarial para preenchimento assistido do portal e-FNO (com gate de CNPJ real `UXF-9`) |

### 5.2 Matriz Comparativa Domínio a Domínio (Oficial BASA vs. Desenvolve TO)

| # | Domínio / Entidade Oficial BASA | Modelo Oficial BASA (`.frm` / `.accdb` / `FIP_CONTROPER`) | Modelo Atual do Desenvolve TO | Status | Gap Principal & Impacto Bancário |
|---|---|---|---|---|---|
| 1 | **Proponente & Multi-Participantes** | `Frm_Participantes.frm`, `DADOS_RURAL_PARTICIPANTES` (60+ cols), `DADOS_RURAL_RELACIONAMENTO`, `titularPrincipal` + `demaisParticipantes[]` (`idPessoa`, `codigoTipoParticipacao`, estado civil, cônjuge, avalista, coemitente, sócios, conta corrente, débito automático) | `cnpj_ou_cpf`, `razao_social` (único proponente em `MinimumViableProjectInputs` e `ProjectFCOModel`; sem tabela de participantes nem dados bancários) | **PARCIAL** | **P0:** Falta modelar múltiplos participantes (cônjuge, avalistas, sócios, garantidores, assistência técnica), conta corrente e `idPessoa`/tipo de participação — sem isso não há análise SCR conjunta nem geração de CCB/FIP. |
| 2 | **Agência, Município (IBGE × Bacen) & PNDR** | `Ag_Mun.frm`, `BD_AGENCIAS` (`Ag_Cod`, `INAD_AG`, `SUPER`), `BD_MUNICIPIOS` (`codIbge`, `COD_MUN_BC`, `TIPOLOGIA`, `FAIXA_FRONTEIRA`, `BAIXA_RENDA`, `MOD_FISCAL`, `FATOR_LOC`) | `municipio`, `uf`, `codigo_ibge_municipio` + base 139 municípios TO (`src/territorial.py`, `src/regional_policies.py`, `src/despacho_agencia.py`) | **COBERTO (80%)** | **P2:** Já cobrimos 139 municípios TO, PNDR e roteiro de agências; faltam `codigoMunicipioBacen` (≠ IBGE), `MOD_FISCAL` (módulo fiscal em ha por município), `codigoAgencia` como campo estruturado no projeto e `INAD_AG` (taxa de inadimplência da agência para alçada). |
| 3 | **Enquadramento Hierárquico (Programa / Subprograma / Finalidade / Atividade)** | `Frm_ProgramaFinalidade.frm`, `ProgramaFinalidade02.frm`, `BD_FIP01/02_CONTROPER` (`siglaFonte`, `codigoPrograma`, `codigoSubPrograma`, `siglaFinalidade`, `siglaAtividade`, `porteCliente`, `tipoInstrumentoFormalizacao`, `ProgVerde`) | `programa_fomento` (`"FNO"`), `setor` (`INDUSTRIA`/`AGROPECUARIA`/...), `src/legal.py` (porte LC 123 / BNDES / FNO) | **PARCIAL** | **P1:** O app enquadra o fundo e o porte em texto livre, mas não modela os códigos estruturados CONTROPER (`codigoPrograma`, `codigoSubPrograma`, `siglaFinalidade`, `siglaAtividade`, `porteCliente`, `tipoInstrumentoFormalizacao`). |
| 4 | **Multi-Destinações & Bloco RECOR/SICOR** | `Frm_Empreendimentos.frm`, `destinacoes[]`, `recorSicor` (`codigoEmpreendimentoRecor`, `codigoEmpreendimentoSicor` 14d, `sistemaProducaoSicor`, safra, plantio/colheita, `Frm_Classificacao_Solo.frm`, `proagro`) | 1 produto principal + 1 subproduto (`produto_principal`, `capacidade_instalada_anual_kg`, `ProductBOMModel`) | **AUSENTE** | **P0 (Rural):** Para crédito rural (FNO Rural / PRONAF / ABC), o BASA exige **N destinações** com códigos SICOR/RECOR, safra, solo (ZARC/AD) e PROAGRO. Hoje o app atende bem projetos industriais/empresariais, mas não o contrato rural SICOR. |
| 5 | **Imóveis Rurais, CAR, Glebas & Socioambiental** | `Frm_Imoveis.frm`, `Frm_Terras.frm`, `Frm_ValidaGreba.frm`, `BD_TERRAS*`, `BD_GLEBAS_PONTOS_TERRAS`, `proprietarios[].imoveis[]` (`numeroCar`, `numeroCib`, `numeroSncr`, `outorgaAgua`, `percPreservacao`), `glebas[].vertices[]` (WGS84), `contestacaoSocioAmbiental`, `percentualBonusCAR` | `src/socioambiental.py` (pré-check documental/flags qualitativos); `terreno_realizado_rs` (valor único em R$) | **PARCIAL (15%)** | **P0 (Rural):** Faltam entidades `imoveis` (CAR, CIB/NIRF, SNCR/CCIR, matrícula, área total/APP/reserva, outorga d'água), `glebas` com polígonos/vértices WGS84 + trava `área glebas ≤ área imóvel`, e protocolo/contestações socioambientais (`BASA Ambiental` / `Terras`). |
| 6 | **Orçamento de Aplicação (CAPEX / Custeio)** | `orcamentoAplicacao[]` em **3 níveis** (`GRUPO planilha → GRUPO BDAGRO` c/ `regraComprovacao`/`liberacaoAutomatica`/`dataPrevista` → `ITEM` c/ `unidade`, `quantidade`, `valorUnitario`, `valorFinanciado`, `valorRecursoProprio`, `seguro`) | `itens_investimento[]` + `FixedAssetItemModel` (1 nível: `categoria`, `descricao`, `qty`, `unit`, `unit_price`, `quote_file_url`) | **PARCIAL (60%)** | **P1:** Já existe itemização de CAPEX; faltam hierarquia de grupo BDAGRO, split `valorFinanciado` × `valorRecursoProprio` **por item**, `dataPrevista`, flag `seguro` e `regraComprovacao`. |
| 7 | **Cronograma de Liberações & Amortizações** | `destinacoes[].liberacoes[]` (`dataLiberacao`, `valorPrevisto`) + `destinacoes[].amortizacoes[]` (`dataAmortizacao`, `percentualAmortizacaoPrincipal/Juros/Correcao`, `percentualCapitalizacaoJuros`, `valorPrincipal`) + `FORMA_PAGTO` (TFC/TLP/FAM em dias úteis 252, bônus adimplência 15%) | `cronograma_mensal_divida` (72 meses sintéticos relativos M1..M72, taxa fixa) + `FinancingSchedulePeriod` + `FinancingRulesModel` | **PARCIAL (50%)** | **P1:** Faltam datas civis reais (`DCont`, `dataLiberacao`, `dataAmortizacao`), suporte a **TFC/TLP/FAM** + bônus de adimplência 15%, sistemas selecionáveis (`SAC`/`PRICE`/`SAM`), percentual de capitalização de juros na carência e cálculo de **CET (base 365)** com IOF/FLAT. |
| 8 | **Patrimônio, Garantias & Margem SISGARANTIAS** | `Frm_Garantias.frm`, `VincGarantias.frm`, `Frm_SubTipoGarantias.frm`, `Frm_BensManuais.frm`, `BD_BENS` (44 cols), `BD_BENS_SISGARANTIAS`, `MARGEM_GARANTIA_CALC`, `garantias[]` (`idPessoa`, `idBem`, `idExigenciaClassificacao`, `idSubtipoGarantia`) | `garantias_oferecidas: List[str]` (texto livre no MVPS) e `ProjectGuaranteeModel` (`guarantee_type` 4 enums, `description`, `appraised_value`, `deed_file_url`) | **PARCIAL (30%)** | **P0:** Falta cobertura quantitativa de garantias no motor (regra 130% FNO / 167% outras / 0–50–65–100% PRONAF), controle de `grauGarantia`, `valorDisponivelBem` (margem após ônus prévios), `idSubtipoGarantia` Bacen e vínculo ao proprietário do bem (`idPessoa`). |
| 9 | **Endividamento SCR (Bacen) & Restritivos** | `ENDIVIDAMENTO.frm` (20 contratos), `BD_SCR` (32 faixas DOC 3040), `BD_SCR_CONSOLIDADO`, `BD_SCR_DESCONSIDERA`, `BD_SERASA`, `BD_CADIN`, `BD_CIOB`, `BD_Restritivos_Atenuacao` | Não modelado no DAG/entidades (apenas menção em checklist documental / `credit_review.py`) | **AUSENTE** | **P0:** **Maior gap de aprovação bancária.** Sem a entidade de endividamento existente (contratos atuais + resumo SCR vencido/a vencer/prejuízo + status SERASA/CADIN/CIOB), o ICSD/CAPAG ignora o serviço da dívida prévia do mutuário. |
| 10 | **DAP / CAF & Regularidade INCRA** | `DAP` (53+ cols), `DAP_TITULARES`, `PORTAL_CIDADANIA_ASSENTADO`, `Frm_PesquisaIncra.frm`, `frm_CertidaoINCRA.frm`, `titularPrincipal.numeroDap` | Não modelado (apenas item de checklist documental) | **AUSENTE** | **P1 (PRONAF / Agricultura Familiar):** Necessário para qualquer operação PRONAF/FNO-PRONAF e assentados do TO (DAP/CAF válida, enquadramento, titular 1/2, matrícula/certidão INCRA). |
| 11 | **Demonstrações Contábeis Históricas (PJ)** | `BD_BALANCO` (49 cols + prazos de vendas/compras), `BD_DRE` (13 cols), `BD_FATURAMENTO` (6 cols), `Copiar_DRE.frm` | Apenas projeção futura (DRE/NCG/Fluxo de Caixa anos 1–6); não armazena histórico contábil dos últimos 3 exercícios | **PARCIAL (40%)** | **P1 (Empresarial/CAPAG):** Para empresas já existentes (expansão/modernização/giro), o BASA exige histórico de Balanço, DRE e Faturamento (12–36 meses) para validar CAPAG e `ROBPJ`. |
| 12 | **Viabilidade Econômica Industrial, Reforma Tributária, Custos Oficiais & Dossiê/Esteira** | Planilha empresarial 2018 (estática), `MEI_PLANO`, `TIR.frm` (6 ativos preexistentes) | **Diferencial do Desenvolve TO:** DAG completo (106+ nós), VPL/TIR/Payback/ICSD-CFADS/Fleuriet/PEO/PEF, Tornado, Monte Carlo, Reforma Tributária EC 132/LC 214 (snapshots RFB), `cost_reference` (SIDRA/ANEEL/CONAB/PNCP/SINAPI), esteira `processos` + análise IA de anexos + geração multi-formato (PDF/HTML/XLSX/PPTX/Google Docs/ZIP) | **SUPERIOR NO APP** | O Desenvolve TO já supera amplamente as planilhas oficiais em modelagem econômico-financeira empresarial, auditoria tributária, base de custos oficiais e gestão do processo de atendimento — o foco é incorporar os blocos oficiais de **protocolo e crédito bancário** (itens 1, 4, 5, 8, 9) de forma aditiva. |

### 5.3 Diagnóstico Específico: `generate_efno_payload()` v2.0 vs. `FIP_CONTROPER` v03/v04

| Dimensão | `src/documents.py::generate_efno_payload()` (v2.0 atual) | `json_FIP_CONTROPER_modelo_03/04.json` (oficial BASA) |
|---|---|---|
| **Finalidade real** | Espelho estruturado em português (`snake_case`) para consulta e preenchimento assistido do portal web e-FNO empresarial | Contrato wire-level em `camelCase` consumido pela API `api-credito-fomento` / CONTROPER para abertura automática de proposta rural/PRONAF |
| **Granularidade da operação** | Projeto único (`identificacao_proponente` + totais de usos/fontes) | Proposta → `destinacoes[]` (1..N) → `recorSicor` + `glebas[]` + `orcamentoAplicacao` (3 níveis) + `liberacoes[]` + `amortizacoes[]` |
| **Identificadores bancários** | Apenas `cnpj_ou_cpf` (validado pelo gate `UXF-9`), `uf`, `municipio` | `codigoAgencia`, `matricula`, `idPessoa`, `codigoMunicipioBacen`, `codigoPrograma`, `codigoSubPrograma`, `codigoEmpreendimentoSicor`, `numeroPropostaSocioAmbiental`, `idBem`, `idSubtipoGarantia` |
| **Garantias** | Lista de strings (`["Aval dos sócios", ...]`) | Flag `garantiaReal` + array `garantias[]` (`idPessoa`, `idBem`, `idExigenciaClassificacao`, `idSubtipoGarantia` no `m04`) |
| **Conformidade socioambiental/geoespacial** | Ausente no JSON (apenas pré-check no dossiê) | `vinculaComCar`, `numeroCar[]`, `proprietarios[].imoveis[]` (CAR/CIB/SNCR/Outorga/%Preservação), `glebas[].vertices[]` (WGS84), `contestacaoSocioAmbiental`, `percentualBonusCAR` |
| **Recomendação** | **Manter** `generate_efno_payload()` v2.0 como espelho empresarial retrocompatível (não quebrar consumidores/testes existentes) e criar um **novo adaptador dedicado** `generate_fip_controper_payload(version="03"|"04")` alimentado pelos blocos aditivos da Seção 6. |

---

## 6. Camada 5 — Proposta de Evolução Aditiva do Modelo de Dados (Preservando o Golden Master)

Toda extensão abaixo deve ser **estritamente opcional/aditiva** (defaults vazios em `MinimumViableProjectInputs` e novas tabelas em `supabase/migrations/`), garantindo **0,00 de impacto** no Golden Master (`Usos == Fontes`, VPL legado R$ 457.413,06, VPL corrigido R$ 417.339,34, TIR 42,42%).

### Onda 1 (P0 — Crítico para Aprovação Bancária & Protocolo)
1. **Participantes (`project_participants` / `participantes: List[Dict]`):** `cpf_cnpj`, `nome`, `tipo_pessoa` (`PF`/`PJ`), `papel` (`TITULAR`/`CONJUGE`/`AVALISTA`/`COEMITENTE`/`GARANTIDOR`/`SOCIO`/`ASSISTENCIA_TECNICA`), `percentual_participacao`, `estado_civil`, `regime_bens`, `codigo_agencia_conta`, `numero_conta_corrente`, `debito_automatico`, `numero_dap_caf`, `id_pessoa_basa`.
2. **Endividamento Prévio & Restritivos (`project_existing_debts` + `project_credit_checks`):** lista de contratos ativos (`instituicao`, `basa_sn`, `modalidade_scr`, `finalidade`, `valor_contratado`, `saldo_devedor`, `taxa_juros`, `prazo_restante`, `sistema_amortizacao`, `vencido_rs`, `prejuizo_rs`) + snapshot de certidões restritivas (`scr_data_base`, `serasa_ok`, `cadin_ok`, `ciob_ok`, `rating_risco` `AA..H`) — integra diretamente com o cálculo de ICSD/CAPAG e trava `vencido + prejuizo > 0`.
3. **Garantias Estruturadas (`project_guarantees` expandida):** adicionar `titular_cpf_cnpj`, `tipo_bem` (`IMOVEL`/`MOVEL`/`PRODUCAO_AGRICOLA`/`AVAL`), `id_subtipo_garantia_bacen`, `grau_garantia`, `valor_avaliado`, `valor_onus_previo`, `valor_disponivel_margem`, `valor_comprometido`, `numero_registro_matricula` — habilitando cálculo automático da cobertura mínima (130% FNO / 167% outras / escalonada PRONAF).

### Onda 2 (P1 — Crédito Rural, Georreferenciamento e Contrato `FIP_CONTROPER`)
4. **Imóveis & Glebas Georreferenciadas (`project_rural_properties` + `project_glebas`):** `numero_car`, `numero_cib`, `numero_sncr`, `area_total_ha`, `area_reserva_app_ha`, `perc_preservacao`, `outorga_agua`, `protocolo_basa_ambiental`, flags `contestacao_embargo_ibama/uc/floresta_publica`, `glebas[]` com `area_gleba`, `area_nao_cultivada` e `vertices[]` (`latitude`, `longitude`, `altitude`) + regra de validação `sum(area_gleba) <= area_imovel`.
5. **Destinações SICOR & Adaptador `FIP_CONTROPER`:** campos opcionais de enquadramento CONTROPER (`codigo_agencia`, `codigo_programa`, `codigo_subprograma`, `sigla_finalidade`, `sigla_atividade`, `codigo_municipio_bacen`, `codigo_empreendimento_sicor`, `sistema_producao_sicor`, `safra_inicio/fim`, `proagro`) e função `generate_fip_controper_payload()` compatível com `modelo_03` e `modelo_04`.
6. **Orçamento Hierárquico & Cronograma Real:** estender `itens_investimento` com `grupo_bdagro`, `valor_financiado`, `valor_recurso_proprio`, `data_prevista`, `seguro` e `regra_comprovacao_id`; estender financiamento com `data_contratacao`, `sistema_amortizacao` (`SAC`/`PRICE`/`SAM`), `bonus_adimplencia_pct` e cálculo de **CET (base 365)**.

### Onda 3 (P2 — Histórico Contábil PJ, Módulo Fiscal e Governança de Alçada)
7. **Histórico Contábil PJ (`project_financial_history`):** Balanço sintético (`ativo_circ`, `passivo_circ`, `pl_total`) e DRE/Faturamento dos últimos 3 exercícios (`BD_BALANCO`/`BD_DRE`/`BD_FATURAMENTO`) para alimentar a matriz CAPAG de empresas em operação.
8. **Enriquecimento Territorial (`src/territorial.py`):** adicionar `codigo_municipio_bacen` e `modulo_fiscal_ha` aos 139 municípios do Tocantins (cruzando `BD_MUNICIPIOS` com base oficial INCRA/Bacen), destravando a validação automática de 4 módulos fiscais no PRONAF.

---

## 7. Referências Diretas nos Artefatos Minerados

- **Formulários VBA:** `obsidian-vault/fontes-oficiais/basa-amazonia/reversao/vba/{amazonia_vba.txt, pronaf_vba.txt, projrural_vba.txt, fcr_vba.txt, checklist_vba.txt}`
- **Catálogos `.accdb` (MSysObjects / MSysQueries):** `obsidian-vault/fontes-oficiais/basa-amazonia/reversao/payload/{AmazoniaNew-out/.../AmazoniaRural_Integracao.accdb, Pronaf/Pronaf_Integracao.accdb, FCR/Limite_Integracao.accdb, CheckList/CheckList_Integracao.accdb}`
- **Modelos JSON `FIP_CONTROPER`:**
  - `reversao/payload/AmazoniaNew-out/C$/Excel/AmazoniaRuralv6/Complementos/json_FIP_CONTROPER_modelo_02.json`
  - `reversao/payload/AmazoniaNew-out/C$/Excel/AmazoniaRuralv6/Complementos/json_FIP_CONTROPER_modelo_03.json`
  - `reversao/payload/Pronaf/json_FIP_CONTROPER_modelo_04.json`
- **Modelo Atual do App:** `src/engine.py`, `src/domain_fco.py`, `src/documents.py`, `supabase/migrations/001_viabilidade_graph.sql`, `003_fco_crud_hybrid_storage.sql`, `005_processos.sql`, `backend-java/src/main/java/br/gov/to/desenvolve/fco/dto/FcoProjectInputs.java`
- **Documento Irmão (Fórmulas e Regras de Cálculo):** [`docs/design/MOTOR-OFICIAL-BASA.md`](./MOTOR-OFICIAL-BASA.md)
