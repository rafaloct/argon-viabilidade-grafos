---
tipo: conhecimento
tema: basa-ambiental-socioambiental-fisa-asg-geodesia
projeto: Desenvolve TO
status: consolidado
atualizado_em: 2026-11-21
fontes:
  - obsidian-vault/fontes-oficiais/basa-amazonia/documentos/TUTORIAL_BASA_AMBIENTAL_WEB_CLIENTE_VERSAO_1_3_2_19e1aec109.pdf
  - obsidian-vault/fontes-oficiais/basa-amazonia/documentos/Orientacoes_e_Documentos_311e8493f6.zip#Apendice_G_Formulario_ASG.odt
  - obsidian-vault/fontes-oficiais/basa-amazonia/documentos/fisa_4bdb853a43.doc
  - obsidian-vault/fontes-oficiais/basa-amazonia/documentos/anexo_7_declarao_quanto_s_coordenadas_geodsicas_check_list_8ae15e285b.docx
  - obsidian-vault/fontes-oficiais/basa-amazonia/orientacao-formento-rural.md
  - obsidian-vault/fontes-oficiais/basa-amazonia/orientacoes-gerais.md
tags:
  - desenvolve-to
  - basa
  - socioambiental
  - basa-ambiental
  - fisa
  - asg
  - car
  - geodesia
---

# 03 — BASA Ambiental, Conformidade Socioambiental (FISA / ASG) e Coordenadas Geodésicas

> Parte de [[MOC-CONHECIMENTO-OFICIAL]]. Consolida a transição obrigatória para o **BASA Ambiental**, os critérios de análise socioambiental, a estrutura dos formulários **FISA** e **ASG (NP 415)** e as exigências geodésicas (**NP 440 / MCR 2-1-2**).

---

## 1. Portal BASA Ambiental (Substituição Obrigatória do TERRAS)

Extraído de `TUTORIAL_BASA_AMBIENTAL_WEB_CLIENTE_VERSAO_1_3_2_19e1aec109.pdf` (25 p.) e `orientacao-formento-rural.md`:

- **URL oficial**: `https://ambiental.bancoamazonia.com.br/` (também referenciada `https://basa-asg-externo.apps.ocp-prd.bancoamazonia.sa/login`).
- **Marco obrigatório**: disponível para todas as agências; **desde 06/07/2026** é a **única ferramenta aceita** nas agências piloto para análise socioambiental de Agronegócio e PRONAF, substituindo o TERRAS.
- **Validade da análise**: **90 dias** contados da emissão, com base nos dados registrados no **SICAR**. Vencido o prazo, exige nova análise.
- **Dispensa de papel**: com o BASA Ambiental torna-se **dispensável imprimir e assinar** a proposta socioambiental (o sistema gera o resumo em PDF; sem contestações pendentes, já sai com status *analisado e deferido*).
- **Restrições operacionais**:
  - Funciona **exclusivamente online** (não sincroniza offline);
  - Possui **timeout automático** por inatividade;
  - Upload de anexos exclusivamente em **PDF de até 3 MB** por arquivo;
  - Perfil criado pela agência (login/senha por e-mail); suporte via **Helpdesk** interno da ferramenta.

---

## 2. Regras de Elegibilidade Socioambiental e CAR

### 2.1 Critérios da Política Socioambiental
O BASA Ambiental avalia cada imóvel em **3 categorias**:
1. **Restritivos**: impedimentos bloqueantes (ex.: embargos, áreas protegidas/TI/UC sem autorização, desmatamento ilegal);
2. **Condicionais (Contestáveis)**: permitem contestação documental via upload de PDF (≤ 3 MB) conforme lista específica exibida pelo sistema;
3. **Informativos**: registro para análise de risco e medidas mitigadoras.

**Regra de Vegetação Densa (Desmatamento Zero)**:
- O Banco **não financia abertura de novas áreas**. As glebas desenhadas são cruzadas por satélite para detectar **agrupamentos arbóreos / vegetação densa > 0,5 hectare**. Se detectados acima dos percentuais admitidos, é obrigatório inativar e redesenhar a gleba ou protocolar contestação.

### 2.2 Obrigatoriedade, Dispensas e CAR Coletivo
Extraído de `orientacao-formento-rural.md`:
- **Regra geral**: **Recibo do CAR vigente** é o **único documento obrigatório por padrão** para todo imóvel rural na etapa inicial (PRA, TAC, Licença, Outorga são condicionais ao caso). **TODOS os proprietários listados no Recibo do CAR** devem ser incluídos como proprietários na plataforma (`TUTORIAL_BASA_AMBIENTAL_WEB_V1_3_2.pdf`, p. 12).
- **Dispensados de apresentar CAR**:
  1. Pescadores artesanais (com documento do órgão competente) sem propriedade rural, em projeto de pesca artesanal;
  2. Extrativistas sem propriedade rural e não ocupantes de Unidades de Conservação;
  3. Indígenas em Terras Indígenas indicadas pela Funai ao SICAR, desde que não proprietários de imóveis rurais.
- **Autorizados a apresentar CAR Perímetro (CAR Coletivo)** — com desenho manual de perímetro/lote no portal para PRONAF:
  1. Povos e comunidades tradicionais regulares em Unidades de Conservação de Uso Sustentável (CAR da UC pelo órgão gestor);
  2. Quilombolas e povos/comunidades tradicionais em territórios coletivos (CAR pelo órgão gestor ou entidade representativa);
  3. Assentamentos da reforma agrária (desenho do lote/território no portal).

### 2.3 Conformidade LGPD no BASA Ambiental
- **Obrigatório** baixar, assinar, digitalizar e subir no portal a **Declaração LGPD** assinada por: **proponente**, **projetista**, **proprietário do CAR** e **proprietário do imóvel** (LC nº 105/2001 e Lei nº 13.709/2018), além de atualizar o Termo de Uso.

---

## 3. Fluxo Operacional: Glebas, Fotos (Agrotools) e Questionários

### 3.1 Campos de Cada Gleba
- Nome da Gleba · Descrição · Produto · Tipo de Gleba (`Existente` ou `Financiada`) · Tipo de Financiamento (`Custeio` ou `Investimento`).
- Desenho direto no mapa web **ou** upload de **`.shp` (Shapefile) / `.kml`**.
- Cada imóvel vinculado deve declarar seu papel na operação: **CRÉDITO** e/ou **GARANTIA**.

### 3.2 Coleta de Fotos Georreferenciadas (App Agrotools — Obrigatório no PRONAF)
1. No portal web, agendar a coleta vinculada ao CAR e ao responsável.
2. Instalar o app **Agrotools** (Play Store / smartphone ou tablet), cadastrar e-mail, autenticar com **CPF sem ponto nem traço** + mesma senha do portal web, habilitar notificações (*Coletas Agendadas*) e GPS/localização.
3. Em *Ferramentas → Agenda de Tarefas* (ou *Coletas* para coleta avulsa identificada por nome/CPF/imóvel), abrir o *Questionário*, descrever cada foto, capturar em campo e **sincronizar/finalizar**.
4. Retornar ao portal web para executar a análise de vegetação densa e enviar a proposta (todos os imóveis devem estar `CONFORME` ou `CONTESTADO`).

---

## 4. Formulários FISA vs ASG (NP 415 — Apêndice G)

Extraído de `Apendice_G_Formulario_ASG.odt` (NP 415) e `fisa_4bdb853a43.doc`. No BASA Ambiental, a seleção entre **FISA** e **ASG** para propostas de Agronegócio ocorre **automaticamente** conforme parametrização do porte/risco. Ambos cobrem empreendimentos **rurais e não-rurais**:

| Perspectiva / Bloco | Campos e Verificações Obrigatórias | Base Legal Citada no Formulário |
|---|---|---|
| **Identificação** | Nome/Razão Social, CPF/CNPJ, Nome Fantasia, Coordenadas georreferenciadas (se rural), Flag **Bioma Amazônia (Sim/Não)** | Res. CMN nº 3.545/2008 |
| **I. Ambiental — Regularidade Rural** | **CCIR** quitado e vigente (anexar); **CAR** vigente (anexar); **Reserva Legal** exigida por lei (ha de RL + ha utilizados no empreendimento): **80% floresta Amazônia Legal**, **35% cerrado Amazônia Legal**, **20% demais regiões/campos gerais** (sujeito a ZEE federal aprovado); **APP** preservada; necessidade e cumprimento de **TAC**; exploração florestal com **PMFS / AUTEX / AUTEF / Levantamento Circunstanciado** | Código Florestal (citado como Lei 4.771/65; atualizado pela Lei 12.651/2012) |
| **II. Ambiental — Impacto do Projeto** | Exigência e obtenção de **Licenciamento Ambiental** (anexar); **TCFA/IBAMA** atualizada; estudo ambiental exigido/aprovado (**RCA, EIA/RIMA, PCA, RAP**) e avaliação de risco climático (*novo no ASG*); **Outorga de Recursos Hídricos** (captação, lançamento efluentes, hidrelétrico — anexar); inviabilização de área produtiva/proteção; modificação geográfica (alagamento, desmatamento, terra) + mitigadoras; substâncias perigosas + mitigadoras; recursos não-renováveis em grande escala + mitigadoras | Res. CONAMA 237/97; Lei 10.165/2000 + IN IBAMA 010/01 (TCFA); Lei 9.433/97 (Águas) |
| **III. Ambiental — Gestão Ambiental** | Melhoria de desempenho ambiental (*ASG*), coleta seletiva/resíduos, ecoeficiência (3Rs), plano de redução de água/energia/insumos, inventário de agentes agressivos (amianto, CFC, galvanoplastia), **autuações/processos ambientais nos últimos 2 anos**, provisão financeira para passivo ambiental (*ASG*), certificações (ISO 14000, FSC) | Política Socioambiental BASA (NP 415) |
| **IV. Social — Empregados** | Direitos trabalhistas/previdenciários; **autuações trabalhistas nos últimos 2 anos** (+ se regularizado); combate ao **trabalho infantil e análogo ao escravo**; diversidade/não-discriminação (*ASG*); inclusão PcD (*ASG*); combate a assédio moral/sexual (*ASG*); fornecimento de **EPI/EPC**; PLR (*ASG*); treinamentos; saúde ocupacional/SST; educação socioambiental; certificações sociais (SA8000, OHSAS 18001, Global Compact) | Legislação trabalhista e previdenciária |
| **V. Social — Sociedade** | Benefícios diretos à comunidade; mapeamento de impactos na área de influência (*ASG*); diálogo comunitário (*ASG*); prevenção de riscos à comunidade (*ASG*); apoio a projetos socioambientais; voluntariado (*ASG*); canais de atendimento ao cliente; **conformidade tributária / não-sonegação** (*ASG*); ações educativas comunitárias | NP 415 |
| **VI. Social — Fornecedores e Terceirizados** | Priorização de fornecedores sustentáveis; **exigência de regularidade trabalhista e previdenciária de terceirizados**; programa de indução socioambiental na cadeia (*ASG*) | NP 415 |
| **VII. Governança — Estratégia** | Política Socioambiental documentada (interna e pública — anexar); área/responsável dedicado (*ASG*); **Código de Ética** com cláusula **anticorrupção e antissuborno** (anexar); publicação anual de Relatório de Sustentabilidade (*ASG*) | NP 415 |

> **Diferença prática**: o **Formulário ASG (Apêndice G)** é a evolução expandida do **FISA** — adiciona avaliação de risco climático no estudo ambiental, provisão contábil para passivo ambiental, diversidade/PcD/assédio/PLR, conformidade tributária explícita, indução de fornecedores e relatório de sustentabilidade.

---

## 5. Declaração de Coordenadas Geodésicas (NP 440 — Anexo 7)

Extraído de `anexo_7_declarao_quanto_s_coordenadas_geodsicas_check_list_8ae15e285b.docx`:

- **Base legal**: **MCR 2-1-2** (Resolução CMN/Bacen nº 4.427/2015, Cartas Circulares nº 3.720/2015 e 3.734/2015).
- **Quando é obrigatória**: operações de crédito rural de **custeio e investimento vinculadas a área delimitada** do imóvel rural; especialmente **plantio, reforma de pasto, custeio agrícola e florestal**.
- **Especificações técnicas inegociáveis**:
  1. **Sistema de referência**: **SIRGAS2000** (IBGE);
  2. **Formato numérico**: Latitude e Longitude em **Grau Decimal com no mínimo 6 casas decimais** (ex.: `Lat: -8,675342`, `Long: -49,567345`);
  3. **Altitude**: **Altitude Ortométrica** (nível médio dos mares — Geoide, ex.: `+/- 157 m`);
  4. **Trechos internos não cultivados**: declarar expressamente a soma das áreas internas não cultivadas (em hectares) dentro de cada polígono;
  5. **Áreas descontínuas**: preencher tabela/polígono separado para cada gleba (`Gleba 01`, `Gleba 02`, ...);
  6. **Arquivo vetorial obrigatório**: enviar arquivo em formato **Shapefile** (`.shp` + acompanhantes `.shx`, `.dbf`, `.prj`) para plantio, reforma de pasto, custeio agrícola e florestal.
- **Consequência de falsidade**: **vencimento antecipado do contrato** de financiamento, além de sanções civis e penais.

---

## 6. Armadilhas Críticas

1. **Validade curta de 90 dias**: se a análise de crédito demorar mais de 90 dias após a emissão da análise socioambiental, todo o fluxo no BASA Ambiental precisa ser refeito.
2. **Esquecer coproprietários do CAR**: se o Recibo do CAR listar cônjuge ou condôminos e apenas o proponente for cadastrado no BASA Ambiental (ou faltar a Declaração LGPD de qualquer proprietário do imóvel/CAR), a análise trava.
3. **Upload > 3 MB**: PDFs de licenças, outorgas ou matrículas acima de 3 MB são rejeitados no portal — comprimir antes.
4. **Vegetação densa > 0,5 ha no croqui**: desenhar a gleba pegando capão de mata ou APP/borda arbórea > 0,5 ha dispara bloqueio automático de "abertura de nova área".
5. **Coordenadas em GMS (graus/minutos/segundos) ou com < 6 casas decimais / WGS84**: fora do padrão NP 440 (exige **SIRGAS2000** + **Grau Decimal ≥ 6 casas** + **Altitude Ortométrica**).
6. **Passivo ambiental e autuações (2 anos)**: autuações ambientais ou trabalhistas nos últimos 2 anos sem comprovação de regularização (ou sem TAC cumprido) bloqueiam o enquadramento socioambiental.
