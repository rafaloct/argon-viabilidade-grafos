---
tipo: conhecimento
tema: sistemas-projetista-amazonia-rural-e-pronaf
projeto: Desenvolve TO
status: consolidado
atualizado_em: 2026-11-21
fontes:
  - obsidian-vault/fontes-oficiais/basa-amazonia/documentos/MANUAL_PARA_A_UTILIZACAO_DA_AMAZONIA_RURAL_PROJETISTA_V1_3_b0452af820.pdf
  - obsidian-vault/fontes-oficiais/basa-amazonia/documentos/Manual_de_uso_e_instalacao_da_planilha_PRONAF_CONSOLIDADO_V1_1_6aa38f2213.pdf
  - obsidian-vault/fontes-oficiais/basa-amazonia/documentos/Orientacoes_para_habilitacao_de_acesso_pronaf_consolidado_b4bb3cf874.pdf
  - obsidian-vault/fontes-oficiais/basa-amazonia/orientacoes-gerais.md
  - obsidian-vault/fontes-oficiais/basa-amazonia/orientacao-formento-rural.md
tags:
  - desenvolve-to
  - basa
  - amazonia-rural
  - pronaf
  - projetista
---

# 02 — Sistemas Oficiais do Projetista: Amazônia Rural (V1.3 / V6) e PRONAF Consolidado (V1.1)

> Parte de [[MOC-CONHECIMENTO-OFICIAL]]. Consolida os manuais oficiais das ferramentas desktop/web do BASA usadas por projetistas e assistência técnica (ATER) no protocolo de operações rurais e PRONAF.

---

## 1. Arquitetura das Ferramentas Oficiais do BASA (Exercício 2026/2027)

| Ferramenta | Versão / Vigência | Escopo Obrigatório | Integração / E-mail de Suporte | Fonte |
|---|---|---|---|---|
| **Amazônia Rural — Projetista** | Manual **V1.3** · Instalador **V6** (atualizado 18/11/2026) | Propostas de **custeio agrícola e pecuário não associado a investimento** (PRONAF e demais produtores rurais). Obrigatório para operações de custeio | Integrada ao **BASA Ambiental** (substitui TERRAS desde 06/07/2026). Avisa automaticamente se versão estiver desatualizada | `MANUAL_AMAZONIA_RURAL_PROJETISTA_V1_3.pdf`, `orientacoes-gerais.md` |
| **Planilha PRONAF Consolidado** | Manual **V1.1** (fev/2026) · Instalador 26/10/2026 (2026/2027) | **Planilha oficial única** para todas as operações de investimento do PRONAF (**Mais Alimentos**, **Floresta**, **Bioeconomia**), substituindo versões anteriores | Consultas web automatizadas (cadastro, bens, restrições, **CAF**, socioambiental, código empreendimento, programas/taxas). Suporte: `PRONAF-PlanilhaConsolidada@basa.com.br` / `planilhaconsolidada@basa.com.br` | `Manual_PRONAF_CONSOLIDADO_V1_1.pdf`, `orientacoes-gerais.md` |
| **FCR (Ficha Cadastral Rural)** | Setup `19/08/2026 v2` | Levantamento de dados para **definição do Limite de Crédito** com registro fotográfico da atividade e índices técnicos | Exige assinatura prévia do Termo de Responsabilidade Técnica na agência (`ged@bancoamazonia.com.br`) | `orientacao-formento-rural.md` |
| **Check List Externo (SPDOC)** | Setup `29/05/2026` (rural) / `25/03/2026` (não-rural) | Montagem do Dossiê Eletrônico: pastas padronizadas, codificação única, nomeação, compressão e triagem | Usado no protocolo físico + digital junto à agência | `orientacao-formento-rural.md`, `orientacoes-fomento.md` |

---

## 2. Habilitação de Acesso e Consentimento LGPD

Extraído de `Orientacoes_para_habilitacao_de_acesso_pronaf_consolidado_b4bb3cf874.pdf` (p. 1–2) e `MANUAL_AMAZONIA_RURAL_PROJETISTA_V1_3.pdf` (p. 5–6):

1. **Comparecimento à agência**: o profissional técnico/projetista comparece à agência de relacionamento para solicitar habilitação web.
2. **Assinatura do termo**: assina a *"Declaração de Ciência dos Termos de Tratamento de Dados Pessoais"*.
3. **Credenciais**: login = **CPF/CNPJ do projetista** + senha alfanumérica recebida automaticamente por e-mail.
4. **Requisitos cadastrais obrigatórios**:
   - **E-mails distintos** para a empresa de ATER e para os técnicos vinculados;
   - **Número de telefone celular** cadastrado (obrigatório para efetivação do consentimento);
   - Para a habilitação inicial do técnico no PRONAF Consolidado, **não** é necessário apresentar documentos de clientes.
5. **Regra para parceiros institucionais (EMATER, Ruraltins)**:
   - A agência detentora do cadastro do parceiro gera **uma única chave de login/senha da Empresa** (perfil compartilhado por todos os técnicos da instituição);
   - As demais agências do Estado geram os termos de consentimento dos seus clientes jurisdicionados diretamente vinculados à Empresa.
6. **Consentimento prévio dos participantes**: nenhum cliente ou terceiro (ex.: proprietário do imóvel arrendado) aparece nas consultas da ferramenta sem consentimento de compartilhamento de dados previamente cadastrado pela agência.

---

## 3. Fluxo e Campos Obrigatórios — Amazônia Rural Projetista (Custeio)

Extraído de `MANUAL_PARA_A_UTILIZACAO_DA_AMAZONIA_RURAL_PROJETISTA_V1_3.pdf` (p. 6–21):

1. **Tela Inicial**: Estado, Agência, Tipo de Operação (`CONCESSÃO DE CUSTEIO PRONAF` ou `CONCESSÃO DE CUSTEIO RURAL`), Tipo de Pessoa (PF/PJ), CPF/CNPJ do cliente → dispara consultas cadastrais e restritivas automáticas.
2. **Aba Participantes** *(obrigatória antes de avançar)*: incluir **TODOS** os envolvidos (CPF/CNPJ + tipo de participação): proprietário do imóvel (quando de terceiros), responsável técnico, avalista, interveniente → gera **Relatório de Consultas Restritivas**.
3. **Fluxo da Proposta (ordem obrigatória)**:
   - **Etapa 1 — Programa e Finalidade**: ex. `CUSTEIO ISOLADO PRONAF` ou `CUSTEIO A/C PRONAF` + Finalidade → salvar.
   - **Etapa 2 — Proposta Operação**: exibe limite de crédito, situação e valor disponível.
     - **Vincular Imóveis**: selecionar imóvel já cadastrado ou cadastrar novo (CPF/CNPJ proprietário, Modelo=IMÓVEL, Natureza=IMÓVEL, Tipo do Bem, UF, Município, CEP, Matrícula, Descrição, quantitativos de semoventes ou produção agrícola com área plantada e valor de avaliação). *Imóveis de terceiros só podem ser inseridos se o proprietário já constar na aba Participantes.*
     - **Vincular Sistema de Produção (`+SistProd`)**: seleciona imóvel → produto (base interna por município) → sistema produtivo (tecnologia, fase, mão de obra) → subprograma e prazo → calcula **custo máximo por cabeça (pecuária) ou por hectare (agricultura)**.
     - **Definição do Custeio**: informar quantidade a custear (animais ou ha) e **área a ser utilizada** (pasto ou lavoura) — **deve ser estritamente condizente com as glebas da proposta socioambiental** enviadas ao Bacen (SICOR).
     - **Seguro Prestamista & Garantias**: informar existência de seguro prestamista (não financiável, mas pesa na exigência de garantia complementar); vincular garantias com Tipo e Subtipo (atentar para diferença entre **valor avaliado** e **valor disponível**, se o bem já estiver gravado em outra operação).
     - **Proposta Socioambiental & Glebas**: informar nº da proposta socioambiental (deve estar com status **CONCLUÍDA** ou **CONTESTADO**), baixar análise e registrar as glebas vinculadas a cada sistema.
     - **PROAGRO**: a ferramenta indica automaticamente a obrigatoriedade com base na finalidade e zoneamento agrícola (ZARC); projetista e cliente definem se a alíquota será financiada ou paga com recursos próprios.
     - **Validações**: só libera envio com zero mensagens bloqueantes de validação/garantia/admissão.
4. **Fluxo de Contratação**: `ENCAMINHAR PARA O BASA` → gera **nº de protocolo** → imprimir, assinar e entregar na agência com o checklist **SPDOC**.

---

## 4. Fluxo, Campos e Regras Técnicas — PRONAF Consolidado (Investimento)

Extraído de `Manual_de_uso_e_instalacao_da_planilha_PRONAF_CONSOLIDADO_V1_1.pdf` (p. 6–27):

### 4.1 Estrutura de Abas e Campos Obrigatórios
- **Tela Inicial**: Estado, Agência, Tipo de Planilha (`MAIS ALIMENTOS`, `FLORESTA`, `BIOECONOMIA`), Finalidade, Fonte de Crédito, Tipo de Sistema Florestal (habilitado só em Floresta).
- **Dados Gerais**: dados do projetista, Assentamento/Cooperativa/Associação, município, dados do projeto, mercado de insumos e comercialização (produtos e época), melhor mês de reembolso, receitas de custeios financiados, inversões semifixas/fixas não comuns, índices zootécnicos + suporte forrageiro + animal comercializado (`NOVILHO`, `GARROTE`, `BEZERRO`), considerações técnicas.
- **Individuais**: nome, endereço, CPF, RG, data de nascimento, **CAF**, animais existentes (rebanho atual), itens comuns de orçamento, área total e condição de uso do imóvel, nº da proposta socioambiental, cobertura vegetal existente.
- **Orçamento**: itens financiados para **1 unidade**, vinculação a Empreendimento (`ATIVIDADE` + `MODALIDADE` + produto), Enquadramento CONTROPER (Programa/Finalidade), ordenação de parcelas (`Ordenar Parcelas`), data de liberação.
- **Crítica**: prazo, carência e parâmetros de análise → aba **Anotações** lista automaticamente inconsistências, localização exata e correção.
- **Fluxo Operação**: vincular glebas (consulta socioambiental → proponente/destinação/empreendimento) + vincular garantias.

### 4.2 Regras Técnicas e Parâmetros Quantitativos Oficiais (PRONAF)

| Regra / Domínio | Parâmetro Oficial Exigido | Fonte (Página) |
|---|---|---|
| **Relação Custo / Receita** | Máximo **~60%** (para cada R$ 1,00 de receita, custo ≤ R$ 0,60) | Manual PRONAF V1.1, p. 26 |
| **Relação Saldo Devedor / Fluxo Bruto** | Máximo **~80%** (dos R$ 0,40 líquidos restantes, no máximo R$ 0,32 comprometidos com a dívida) | Manual PRONAF V1.1, p. 26 |
| **Reinversão de Lucro** | **Não permitida** na planilha PRONAF (diferente do sistema AGRIPEC) | Manual PRONAF V1.1, p. 26 |
| **Piscicultura (Agricultura Familiar)** | Conversão média **1 kg carne : 2 kg ração**. Distribuição da ração: **25% inicial / 50% crescimento / 25% terminação** | Manual PRONAF V1.1, p. 25 |
| **Suporte Forrageiro vs Bioma** | Área de suporte forrageiro **≤ área legal** (excluídas RL e APP): na Amazônia, **20%** em área de floresta (RL 80%) e **65%** em área de cerrado (RL 35%), conforme CAR. Pastagem acima do limite legal **não conta** como suporte (declarada apenas como situação real). Áreas de **sistema agrossilvipastoril** não contam como área legal pois recuperam passivo | Manual PRONAF V1.1, p. 23–24 |
| **Culturas Permanentes / Semipermanentes** | Ao preencher rendimento por pé, **ANO 1 corresponde ao ano 2**. Custeio/ha = custo do último ano; durante a carência o custo é **zero** (despesas já financiadas no projeto) | Manual PRONAF V1.1, p. 25 |
| **Receitas de Culturas Não Financiadas** | Se lançadas apenas como receita na aba Individuais sem cadastrar o sistema na aba Suplemento, a planilha assume automaticamente **30% como custo** | Manual PRONAF V1.1, p. 25 |
| **Índices Referenciais** | Obrigatório observar os índices e valores dos **RIS** (Referenciais de Índices de Sistemas) e **BDAGRO** disponibilizados pela **GESET-COINT** | Manual PRONAF V1.1, p. 26 |
| **Liberação de Parcelas** | Preferencialmente em **parcela única anual** para evitar deslocamento do produtor e carga operacional na agência | Manual PRONAF V1.1, p. 16 |
| **Defensivos Agrícolas** | **Não devem ser especificados nem liberados inicialmente** — o valor fica em crédito; havendo praga/doença, técnico emite receituário → produtor emite NF na loja → Banco paga | Manual PRONAF V1.1, p. 27 |

---

## 5. Armadilhas Críticas

1. **Ordem de preenchimento quebra a Evolução do Rebanho**:
   - Em semoventes no Orçamento, digitar **SEMPRE matrizes primeiro e reprodutores depois** (só colocar reprodutor na 1ª linha se não houver financiamento de matrizes) — p. 16;
   - **Nunca** incluir animais em *"Outras Inversões Fixas Não Comuns"* (não há resgate para cálculo da evolução) — p. 10;
   - **Sempre** selecionar o animal comercializado (`NOVILHO`/`GARROTE`/`BEZERRO`) e preencher o rebanho existente antes de rodar a Evolução — p. 23;
   - Lançar **vacinas, medicamentos e sal mineral** (em *Inversões Semifixas* quando custeio associado) **SOMENTE após** rodar a Evolução do Rebanho; se houver financiamento de capineira/pastagem, **refazer a Evolução** — p. 16, 23.
2. **Limite de 8 itens fixos/semifixos**: havendo mais de 8 itens comuns no PRONAF, o excedente deve ir para *"Outras Inversões Semifixas/Fixas Projetadas Não Comuns"* em `DADOS_GERAIS` — p. 24.
3. **Custeio no sistema errado**: operações de custeio puro **não** devem usar PRONAF Consolidado — são obrigatórias na planilha **Amazônia Rural V6** — p. 27.
4. **Seguro prestamista não entra no valor financiado**: no Amazônia Rural, tentar financiar o seguro prestamista gera erro/recusa; ele é informativo para o comitê avaliar necessidade de garantia complementar (`MANUAL_AMAZONIA_RURAL_PROJETISTA_V1_3.pdf`, p. 16).
5. **Divergência de área com SICOR/BASA Ambiental**: a área informada no custeio precisa coincidir com as glebas desenhadas na proposta socioambiental; divergência trava a vinculação da gleba e o envio ao Bacen.
6. **Imóvel/garantia de terceiro sem cadastro prévio em Participantes**: bloqueia a vinculação no sistema até que o proprietário esteja cadastrado com consentimento LGPD ativo.
