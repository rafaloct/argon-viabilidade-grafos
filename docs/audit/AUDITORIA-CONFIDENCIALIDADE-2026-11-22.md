# Auditoria de Confidencialidade e Segurança — Desenvolve TO

> **Tarefa:** `AUD-CONF-1` · **Data:** 2026-11-22 · **Branch:** `develop`
> **Escopo:** (A) autenticação/sessão — `src/auth.py`; (B) persistência/RLS —
> `src/db.py` + `supabase/migrations/*.sql`; (C) cofre de documentos —
> `src/documents.py`, `src/documentos_guia.py`, `src/checklist_documental.py`,
> `src/importer.py`, `src/capex_extract.py`; (D) fluxos IA — `src/aws_bedrock.py`,
> `src/bot_brain.py`, `src/ai_flows.py`, `src/rag_context.py`; (E) exports —
> `src/gdocs_export.py`, `src/export_xlsx.py`, `src/export_pacote.py`; (F)
> frontend — `src/static_index.html`; (G) webhooks/endpoints —
> `src/mercadopago_checkout.py`, `src/api.py`, `src/api_fco.py`; (H) Google OAuth
> — `src/gdocs_export.py`.
> **Natureza:** auditoria **somente leitura** — nenhum código de produção foi
> alterado. Nenhuma chamada de rede real foi feita; Supabase/Google/Mercado
> Pago/Bedrock são mockados ou lidos como arquivo-fonte. Nenhum valor de
> segredo foi lido ou impresso — apenas a *presença*/formato de variáveis de
> ambiente foi testada, nunca o conteúdo real.

---

## 0. Situação em 2026-12-25

Os 16 testes de defeito desta auditoria passam sem `xfail`: o último marcador
saiu e o arquivo de evidência virou controle permanente. As seções 1 e 2 abaixo
descrevem o estado **de 2026-11-22** e ficam como registro histórico.

| Achado | Situação no código | Prova |
|:--|:--|:--|
| AUD-CONF-01 | Corrigido | `test_AUD_CONF_01_*` |
| AUD-CONF-02 | Corrigido; `/proposals*` (CNPJ/CPF) entrou na regra em 2026-12-25 | `test_AUD_CONF_02_*`, `tests/test_auth_projects_routes.py` |
| AUD-CONF-03 | Corrigido nas migrations 012, 013 e 014 | `test_AUD_CONF_03_*` |
| AUD-CONF-04 | Corrigido | `test_AUD_CONF_04_*` |
| AUD-CONF-05 | Corrigido nas migrations 006 e 015 | `test_AUD_CONF_05_*` |
| AUD-CONF-06 | Corrigido | `test_AUD_CONF_06_*` |
| AUD-CONF-07 e 08 | **Abertos** — dependem de ação humana no Supabase e no Dokploy | — |

Os testes de RLS leem os arquivos `.sql`. Eles **não** provam que as migrations
estão aplicadas no banco de produção; essa conferência fica na #112.

Rota nova que use `{project_id}`, `{processo_id}` ou `{proposal_id}` e não exija
papel quebra `test_toda_rota_com_registro_persistido_exige_papel`. A suíte
`tests/audit`, antes ignorada pelo CI do GitLab, agora roda nele.

---

## 1. Resumo executivo

A plataforma tem **controles de confidencialidade reais e documentados**:
RLS foi endurecido nas tabelas-core do grafo (migration 010 — `anon` perdeu
INSERT/UPDATE/DELETE em `projects`/`graph_nodes`/`graph_edges`), o webhook do
Mercado Pago valida HMAC-SHA256 em tempo constante e nunca confia no corpo da
notificação, `/config/public` tenta não vazar uma chave `service_role` em
formato JWT clássico, `rag_context.py` exclui deliberadamente CNPJ/CPF, razão
social e valores financeiros do contexto enviado ao RAG, e a fila de
atendimento (`/processos/*`) exige sessão Bearer + papel mínimo via
`auth.require_role`.

O problema é que esse modelo de autorização **para no `/processos/*`**. Os
endpoints que efetivamente servem o **dossiê completo do projeto** — CNPJ/CPF,
razão social, KPIs financeiros, Carta Consulta/Projeto Definitivo em
HTML/PDF/XLSX/PPTX/ZIP, parecer de crédito — **não têm nenhuma dependência de
autenticação**; a única barreira é o visitante não conhecer o UUID do
projeto. Esse mesmo padrão de "segurança por UUID" se repete no banco: as
tabelas que guardam PII fina (CPF de sócio/cônjuge/avalista, telefone,
e-mail, dados bancários, SCR/endividamento prévio) concedem leitura a
**qualquer sessão `authenticated`**, sem nenhuma cláusula de posse/tenant —
ou seja, mesmo se a camada HTTP passasse a exigir login, qualquer operador
logado (papel "leitor" incluso) leria os dados de **todos** os projetos da
plataforma, não só os seus. Um terceiro grupo de achados é mais contido
(chave Supabase em formato novo mal reconhecida pelo guard de
`/config/public`; export para Google Docs editável por qualquer um por
padrão; tabela de operadores listável por `anon`; token de sessão em
`localStorage` sem nenhum helper de escape HTML na SPA).

| Severidade | Qtde | IDs |
|:--|:-:|:--|
| **Crítica** | 2 | AUD-CONF-01, 02 |
| **Alta** | 2 | AUD-CONF-03, 04 |
| **Média** | 2 | AUD-CONF-05, 06 |
| **Manual (ação humana)** | 2 | AUD-CONF-07, 08 |

**Evidência:** `tests/audit/test_aud_conf_1_confidencialidade.py` — 7
controles positivos (passam) + 16 testes de defeito `xfail(strict=True)` (um
achado tem 6 parametrizações de endpoint e outro 5 de tabela) que afirmam o
comportamento correto e falham hoje. Suíte completa permanece verde.

```bash
python -m pytest tests/audit -q                                   # verde
python -m pytest tests/audit --runxfail -q -k AUD_CONF --tb=line  # evidência crua de cada defeito
python -m pytest -q                                                # suíte completa: 1370 passed (1 falha pré-existente e não relacionada: test_ocr_local — pypdfium2 ausente no ambiente local)
python -m src.cli --self-test                                     # golden master intacto (exit code 0)
```

> **Como o `strict` fecha o ciclo:** ao corrigir um achado o teste vira
> `XPASS(strict)` e **quebra a suíte** até o marcador `xfail` ser removido —
> o fechamento fica provado, não declarado.

> [!IMPORTANT]
> AUD-CONF-02 e AUD-CONF-03 são a mesma causa-raiz vista de dois ângulos: o
> projeto tratou **autorização de fila de atendimento** (`/processos`,
> `operadores`) como o perímetro de segurança, mas o **dado sensível em si**
> (CNPJ/CPF, PII de sócios, dossiê financeiro) vive em `projects`/
> `project_participants`/`project_debts_scr`/etc., que não herdam esse
> perímetro nem na API nem no RLS.

---

## 2. Achados ordenados por severidade

Legenda de esforço: **S** ≤ 0,5 dia · **M** 1–2 dias · **L** > 2 dias.

### 🔴 Críticas

#### AUD-CONF-01 — `/config/public` pode vazar a chave `service_role` se ela vier em formato não-JWT

- **Evidência:** `api._public_anon_key()` decodifica a 2ª parte de um JWT
  clássico (`<header>.<payload>.<sig>`) e só recusa expor a chave quando
  `payload.role != "anon"`. O formato **novo** do Supabase
  (`sb_publishable_...` / `sb_secret_...` — citado no próprio `AGENTS.md`
  como já em uso: *"a chave service_role (sb_secret_*) já estava configurada
  como SUPABASE_SERVICE_ROLE_KEY"*) não tem ponto nenhum: `key.split(".")[1]`
  levanta `IndexError`, cai no `except: pass` ("não-JWT: expõe como está
  (compat)") e a função **devolve a chave crua**. Se alguém configurar por
  engano a chave privilegiada `sb_secret_...` em `SUPABASE_KEY` (em vez de
  `SUPABASE_SERVICE_ROLE_KEY`), `GET /config/public` — endpoint público, sem
  autenticação — **devolve o secret para qualquer visitante do site**.
  Reproduzido em `test_AUD_CONF_01_config_public_nao_vaza_secret_key_formato_novo`
  (hoje falha: a chave `sb_secret_...` volta no corpo da resposta).
- **Impacto:** comprometimento total do banco (bypass de todo RLS) a partir
  de um único erro de configuração de ambiente, sem precisar de nenhum
  exploit — basta visitar `/config/public`.
- **Recomendação (S):** `_public_anon_key()` deve **negar por padrão**
  (fail-closed) para qualquer valor que não comprove ser `anon`: (i) se o
  valor começar com `sb_secret_` ou não começar com `sb_publishable_`/não for
  decodificável como JWT com `role == "anon"`, retornar `""` e logar erro;
  (ii) alternativa mais simples e robusta: a API nunca deveria ler
  `SUPABASE_KEY` para esse endpoint — exigir `SUPABASE_ANON_KEY` dedicada e
  nunca cair no fallback de `SUPABASE_KEY` aqui.
- **Teste:** `test_AUD_CONF_01_*`.

#### AUD-CONF-02 — Dossiê completo do projeto (CNPJ/CPF, financeiro, documentos) servido sem autenticação

- **Evidência:** Nenhuma das rotas abaixo tem
  `Depends(auth.require_role(...))` — ao contrário de todo o grupo
  `/processos/*` (controle ✔ `test_processos_exige_bearer_token_controle`,
  401 sem token):
  - `GET /projects/{id}/documents` (Carta Consulta/Projeto Definitivo HTML/PDF)
  - `GET /projects/{id}/documentacao` (status do dossiê de protocolo)
  - `GET /projects/{id}/export/xlsx`, `/export/e-fno`, `/export/pacote` (ZIP
    com xlsx+pptx+pdf+html)
  - `GET /projects/{id}/credit-review` (parecer de crédito)
  - `GET /projects/{id}/socioambiental-pre-check`
  - `POST/GET /projects/{id}/export/google-doc`, `/agency-dispatch`

  A única "proteção" é o visitante não conhecer o UUID do projeto na URL.
  UUIDs vazam com frequência (logs de acesso, compartilhamento por
  WhatsApp/e-mail do próprio fluxo de atendimento, `Referer` de terceiros,
  crawlers, `n8n`/Evolution). Reproduzido para 6 rotas em
  `test_AUD_CONF_02_endpoints_de_dossie_exigem_sessao_autenticada` (todas
  devolvem 200 hoje, sem `Authorization`).
- **Impacto:** vazamento de CNPJ/CPF, razão social, dados financeiros
  completos e parecer de crédito de qualquer projeto cujo UUID seja
  conhecido/adivinhado/vazado — exatamente o tipo de dado que a tarefa
  pede para proteger (sigilo bancário/LGPD).
- **Recomendação (M):** aplicar `Depends(auth.require_role("leitor"))` (ou
  um guard equivalente ligado à posse do projeto, não apenas ao papel) em
  todas as rotas `/projects/{id}/...` que leem dado persistido; avaliar se
  o fluxo "produtor acompanha o próprio projeto" precisa de um token de
  acesso de projeto separado (ex.: link assinado/expirável) em vez de
  reaproveitar a sessão de operador.
- **Teste:** `test_AUD_CONF_02_*` (6 parametrizações).

### 🟠 Altas

#### AUD-CONF-03 — RLS de `authenticated` nas tabelas de PII/financeiro não isola por projeto (leitura cross-tenant)

- **Evidência:** As policies `authenticated_read_project_participants`,
  `authenticated_read_project_debts_scr`, `authenticated_read_project_restrictives`,
  `authenticated_read_project_capital_structure` e
  `authenticated_read_project_economic_group` (migrations 012 e 013) são
  todas `FOR SELECT TO authenticated USING (true)` — **sem** nenhuma
  condição de posse (ex.: `project_id IN (SELECT ... WHERE operador = auth.uid())`).
  Essas tabelas guardam CPF/CNPJ, telefone, e-mail, CPF do cônjuge, código de
  agência/conta corrente, saldo devedor SCR, rating de risco BASA e
  participação societária — de **todos os projetos de todos os tenants**.
  Qualquer JWT `authenticated` válido (inclusive papel "leitor" da equipe de
  apoio, ou mesmo uma conta criada no Supabase Auth sem registro em
  `operadores`, já que a RLS não consulta `operadores`) lê tudo.
  Reproduzido em `test_AUD_CONF_03_leitura_authenticated_e_isolada_por_projeto`
  (5 parametrizações — todas `USING (true)` hoje).
- **Impacto:** o isolamento multi-tenant/por-operador inexiste no banco; ele
  depende inteiramente da camada FastAPI, que (AUD-CONF-02) nem exige sessão
  nestas rotas hoje.
- **Recomendação (L):** modelar posse explícita (ex.: tabela
  `project_operadores(project_id, operador_id)` ou `projects.operador_responsavel`)
  e trocar `USING (true)` por `USING (EXISTS (SELECT 1 FROM
  viabilidade_graph.operadores o WHERE o.user_id = auth.uid() AND o.ativo))`
  no mínimo (gate por papel da equipe), evoluindo depois para posse por
  projeto quando o modelo de atribuição existir.
- **Teste:** `test_AUD_CONF_03_*` (5 parametrizações).

#### AUD-CONF-04 — Export para Google Docs é **editável por qualquer um com o link** por padrão

- **Evidência:** `gdocs_export.export_html_to_google_doc(..., share="anyone_writer")`
  é o default da função, usado como default também nos dois endpoints que a
  chamam (`POST /projects/export/google-doc` e
  `POST /projects/{id}/export/google-doc`, `Query("anyone_writer")`). O
  próprio docstring do módulo já descreve: *"anyone_writer (padrão —
  qualquer pessoa com o link edita)"*. O documento exportado é a Carta
  Consulta/Projeto Definitivo completa — CNPJ/CPF, dados financeiros,
  parecer. Reproduzido em
  `test_AUD_CONF_04_export_google_doc_nao_deveria_ser_editavel_por_qualquer_um_por_padrao`.
- **Impacto:** vazamento de confidencialidade (qualquer um com o link lê) **e**
  integridade (qualquer um com o link também **edita** — pode adulterar o
  dossiê que será protocolado no banco).
- **Recomendação (S):** trocar o default para `"restricted"` (documento
  fica na conta de serviço; compartilhamento explícito posterior) ou, se o
  fluxo exigir link imediato, `"anyone_reader"`; manter `"anyone_writer"`
  como opção explícita documentada, nunca como default.
- **Teste:** `test_AUD_CONF_04_*`.

### 🟡 Médias

#### AUD-CONF-05 — Tabela `operadores` (nome/e-mail/papel da equipe) legível por `anon`

- **Evidência:** migration 006 cria `operadores_read_anon`:
  `FOR SELECT TO anon USING (true)`, comentada como
  *"leitura via anon permitida (o backend consulta o papel antes de
  liberar)"*. Na prática isso também permite que **qualquer cliente
  PostgREST com a chave anon pública** (exposta de propósito via
  `/config/public`) liste nome, e-mail e papel de toda a equipe de apoio,
  sem nenhuma sessão. Reproduzido em
  `test_AUD_CONF_05_operadores_nao_e_legivel_por_anon`.
- **Impacto:** enumeração de e-mails institucionais da equipe (phishing
  direcionado) e exposição de papéis internos (quem é admin/supervisor).
- **Recomendação (S):** mover a consulta de papel do backend para usar
  `service_role` (já disponível e usado em outras rotas) em vez de
  depender de leitura `anon`; revogar `operadores_read_anon`.
- **Teste:** `test_AUD_CONF_05_*`.

#### AUD-CONF-06 — Token de sessão em `localStorage` sem nenhum helper de escape HTML na SPA

- **Evidência:** `static_index.html` guarda
  `{access_token, refresh_token, email}` em `localStorage.setItem('dto_auth', ...)`
  (sessão do Supabase Auth). Em todo o arquivo (~9.800 linhas) **não existe
  nenhuma função de escape HTML** (`escapeHtml`/`esc`/`sanitizeHtml`) —
  dezenas de pontos interpolam dados vindos do backend (nome do processo,
  responsável, observações, razão social) diretamente em template literals
  atribuídos a `innerHTML`. Qualquer XSS armazenado via um campo de texto
  livre do projeto (ex.: razão social, observação de processo) captura o
  `refresh_token` de longa duração de quem visualizar aquele registro.
  Reproduzido em `test_AUD_CONF_06_spa_possui_helper_de_escape_html` e
  `test_AUD_CONF_06_token_de_sessao_nao_deveria_ir_para_localstorage`.
- **Impacto:** um único ponto de XSS (nem precisa ser no próprio código —
  basta um campo de texto livre nunca sanitizado na entrada) vira
  sequestro de sessão persistente de qualquer operador que abra o registro
  malicioso.
- **Recomendação (M):** (i) helper único `escapeHtml()` aplicado em toda
  interpolação de dado de origem externa em `innerHTML` (ou migrar os
  trechos mais sensíveis para `textContent`/criação de nó); (ii) mover a
  sessão para cookie `httpOnly`+`Secure`+`SameSite=Strict` (exige endpoint
  de login no backend em vez de chamar o Supabase Auth direto do browser)
  ou, como paliativo imediato, parar de persistir `refresh_token` em
  `localStorage` (usar `sessionStorage` só para o `access_token` e forçar
  novo login ao fechar a aba).
- **Teste:** `test_AUD_CONF_06_*` (2).

### ⚪ Achados que exigem ação humana (não executáveis por este agente)

#### AUD-CONF-07 — `#manual` Migration 002 concede DML padrão a `anon`/`authenticated` em "ALL TABLES" + `ALTER DEFAULT PRIVILEGES` (risco de regressão em tabelas novas)

- **Evidência:** `002_grant_api_roles_viabilidade_graph.sql` concede
  `SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA viabilidade_graph`
  a `anon, authenticated, service_role` **e** registra
  `ALTER DEFAULT PRIVILEGES ... GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES`
  para o mesmo conjunto de roles. Toda tabela nova herda esse GRANT
  automaticamente; a segurança real depende de cada migration subsequente
  lembrar de fazer `ENABLE ROW LEVEL SECURITY` + `REVOKE`/policy restritiva
  (como 010, 012, 013 fizeram corretamente). O próprio comentário de 010 já
  alerta: *"003_fco_crud_hybrid_storage.sql e 003_proposals_oficina.sql
  (ainda não aplicadas) concedem DML a anon sem ENABLE ROW LEVEL SECURITY —
  se forem aplicadas, revisar os GRANTs antes."*
- **Por que é `#manual`:** mudar `ALTER DEFAULT PRIVILEGES` no schema de
  produção é uma decisão de política de banco que deve ser revisada e
  aplicada por quem tem acesso ao dashboard do Supabase (ou via
  `supabase-mcp-server`), não por auto-correção silenciosa de um agente —
  e as duas migrations citadas (`003_fco_crud_hybrid_storage.sql`,
  `003_proposals_oficina.sql`) estão listadas como **ainda não aplicadas**;
  aplicá-las ou não é decisão de produto/dados, fora do escopo desta
  auditoria.
- **Recomendação:** antes de aplicar qualquer migration nova em
  `viabilidade_graph`, checklist manual: toda tabela nova tem
  `ENABLE ROW LEVEL SECURITY` + policy explícita antes de ir para produção;
  revisar se `ALTER DEFAULT PRIVILEGES` ainda deveria incluir `anon` para
  escrita (hoje seu propósito original é o PostgREST funcionar — mas
  qualquer tabela esquecida sem RLS fica com DML aberto a `anon`).

#### AUD-CONF-08 — `#manual` Dokploy/Codespaces usam a chave `anon` como `SUPABASE_KEY`, não `service_role`

- **Evidência:** o próprio `AGENTS.md` deste repositório documenta:
  *"Dokploy e Codespaces usam hoje a chave anon; as policies RLS permitem
  escrita por anon em projects/graph_nodes/graph_edges — endurecer e migrar
  para service_role."* A migration 010 já revogou escrita de `anon` nas
  tabelas-core (o que mitiga o pior caso), mas a **intenção declarada** do
  projeto é migrar o ambiente de execução para `service_role` dedicado.
- **Por que é `#manual`:** rotação/atribuição de credencial de produção
  (Dokploy env vars, GitHub/Codespaces secrets) é ação em dashboards
  externos fora do alcance deste agente — e trocar a chave em produção sem
  coordenação pode quebrar o backend se algum caminho de código ainda
  depender implicitamente do comportamento de `anon`.
- **Recomendação:** confirmar, com o operador do Dokploy, a troca de
  `SUPABASE_KEY` para o valor de `SUPABASE_SERVICE_ROLE_KEY` nos dois
  ambientes (produção e staging), validar que todas as rotas que hoje leem
  `SUPABASE_KEY` com fallback (`src/db.py:get_client`) continuam
  funcionando, e então considerar remover de vez a dependência do app em
  `anon` para escrita.

---

## 3. O que já está bem (não re-abrir sem evidência nova)

- **RLS das tabelas-core do grafo** (`projects`/`graph_nodes`/`graph_edges`):
  endurecido na migration 010, com `REVOKE` explícito de escrita `anon`.
- **Webhook Mercado Pago:** HMAC-SHA256 em tempo constante
  (`hmac.compare_digest`), falha fechada quando o segredo está configurado,
  e o status do pagamento é **sempre** reconsultado na API do MP (nunca
  confia no corpo da notificação) — defesa contra notificação forjada.
- **`rag_context.py`:** exclui deliberadamente CNPJ/CPF, razão social e
  valores monetários do contexto textual enviado ao RAG/LLM — a única
  camada deste levantamento que já implementa minimização de dados por
  desenho, com comentário explícito de LGPD.
- **`/config/public`:** já tem um guard (ainda que incompleto — AUD-CONF-01)
  contra vazar `service_role` quando a chave está no formato JWT clássico;
  a chave pública do Mercado Pago é exposta por desenho (SDK do checkout) e
  o access token nunca sai do servidor.
- **Achados de PII em prompts de IA (contexto do bot, extração de voz,
  retorno do gestor, allowlist de guardrails) já estão catalogados em
  `docs/audit/AUDITORIA-METODOLOGIA-2026-11-22.md` (AUD-MET-13, 17) — não
  duplicados aqui; esta auditoria foca em autenticação/RLS/exports/frontend.**

---

## 4. Como reproduzir

```bash
# suíte de confidencialidade isolada
python -m pytest tests/audit/test_aud_conf_1_confidencialidade.py -v

# evidência crua de cada achado (ignora os marcadores xfail)
python -m pytest tests/audit/test_aud_conf_1_confidencialidade.py --runxfail -q -k AUD_CONF --tb=line

# suíte completa do repositório (gate de regressão)
python -m pytest -q

# golden master do motor financeiro (não tocado por esta auditoria)
python -m src.cli --self-test
```
