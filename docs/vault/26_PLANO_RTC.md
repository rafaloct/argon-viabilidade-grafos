# 26 — PLANO RTC: Auditoria Tributária e Integração da Calculadora de Tributos da Receita Federal (CBS/IBS/IS)

> **Status:** PLANO APROVADO EM AUDITORIA (TRIB-1, fila `obsidian-vault/Fila-Auto-desenvolvimento.md`).
> Entregável deste ciclo: este documento. **Nenhuma linha de código de produção foi alterada** —
> implementação somente nos ciclos seguintes, nas fatias F1–F5 do §7.
> Spec de entrada: [`25_CALCULADORA_RTC_E_BASE_CNPJ.md`](./25_CALCULADORA_RTC_E_BASE_CNPJ.md).
> Data da auditoria: 2026-11-18.

---

## 1. Contexto e escopo

A Reforma Tributária do Consumo (EC 132/2023 + LC 214/2025, alterada pela LC 227/2026)
substitui ICMS/ISS/PIS/COFINS pelo IVA dual **CBS** (federal) + **IBS** (estadual/municipal) +
**Imposto Seletivo (IS)** em transição de 2026 a 2033. Contratos FNO projetados pela plataforma
têm horizonte de 6 anos — um projeto protocolado em 2027 atravessa **todas** as fases da
transição (ano-teste → CBS plena/PIS-COFINS extintos → rampa de substituição ICMS/ISS → regime pleno).
Alíquotas estáticas, portanto, caducam no meio do contrato.

Em 13/11/2026 a Receita Federal publicou (Portaria Cotec nº 342/2026, DOU Seção 1 Extra B),
sob licença MIT, o código-fonte das calculadoras oficiais de CBS/IBS/IS — o "mesmo motor do
Fisco" com as tabelas oficiais de classificação tributária (CST/cClassTrib), NCM/NBS,
fundamentações legais e alíquotas de referência por União/UF/município.

**Pergunta desta auditoria:** onde alíquotas e impostos entram hoje no fluxo de caixa
(ICSD/VPL/TIR) e qual a forma de integração correta — **(A)** sidecar da API oficial Java,
**(B)** port das tabelas `/dados-abertos/aliquota-*` para o engine Python, ou
**(C)** híbrida. Decisão no §6: **Opção C**.

---

## 2. Auditoria — onde os tributos entram hoje no fluxo de caixa

Motor: `src/engine.py` (`FinancialViabilityDAG` + `MinimumViableProjectInputs`).
Golden Master preservado em ambos os modos (legado VPL R$ 457.413,06 / corrigido
R$ 417.339,34). Paridade dual exigida com `backend-java/…/FcoCalculationEngineService.java`
(M67/M68 — blocos `analise_regime_tributario`, `icms_detalhado` e
`reforma_tributaria_consumo` já portados).

### 2.1 Entradas tributárias (campos MVPS)

| Campo | Default | Papel no cálculo | Natureza |
| :--- | :--- | :--- | :--- |
| `aliquota_icms_vendas` | `0.17` | Débito de ICMS sobre a ROB | **Estático, não-jurisdicional** (ver G1) |
| `aliquota_pis_cofins_vendas` | `0.0265` | PIS/COFINS sobre a ROB | Estático |
| `aliquota_icms_energia` | `0.33` | Majoração do custo de energia (`kwh × tarifa × 1,33`) | Estático |
| `aliquota_icms_compras` | `None` → = vendas | Crédito de entradas (opt-in L7) | Estático |
| `capex_gera_credito_icms_pct` | `1.0` | Fração do ativo elegível ao CIAP (1/48 avos × 4 anos) | Opt-in L7 |
| `aliquota_icms_interestadual` | `0.04` | ICMS próprio da operação inter-UF (camada ST) | Consultivo |
| `aliquota_icms_interna_destino` | `None` → = vendas | Alíquota interna do UF destino (camada ST) | Consultivo |
| `aliquota_referencia_iva` | `0.265` | IVA dual pleno (cenário 2033; trava EC) | **Estático** (ver G2) |
| `aliquota_irpj_efetiva` | `0.34` | Escudo fiscal da dívida no WACC (`juros×(1−0,34)`) | Estático |
| `regime_tributario` | `"legado"` | Chave do IRPJ/CSLL: `legado` (9,09% CSLL + 25%/30% IRPJ — paridade planilha) · `lucro_real` (CSLL 9%; IRPJ 15% + adic. 10% > R$ 240 mil) · `lucro_presumido` (presunção 8%/12% ROB) · `simples_anexo_ii` (DAS unificado) | Modo efetivo (M28) |
| `regime_consumo` | `"legado"` | Tributo de consumo efetivo: `legado` (ICMS a recolher + PIS/COFINS) · `iva_dual` (IBS+CBS pleno) | Modo efetivo (M28) |
| `csll_em_caixa` | `False` | CSLL desembolsada em t+1 (opt-in L2) | Opt-in |
| `icms_credito_detalhado` | `False` | Apuração ICMS débito−crédito + CIAP + saldo credor | Opt-in L7 |
| `aplicar_icms_st` | `False` | ICMS-ST interestadual (PVPA; **não toca o caixa**) | Consultivo |
| `pct_vendas_interestaduais` / `mva_ajustada_pct` | `0.0` / `None`→40% | Parâmetros da camada ST | Consultivo |
| `produto_cesta_basica` | `None`→keywords | Override da detecção de Cesta Básica Nacional (Anexo I LC 214) | Heurística (ver G3) |
| `cnae_principal` | texto livre | Exibido na camada ST; não classifica tributo | Fraco (ver G3) |
| `municipio` / `uf` | `"Palmas"`/`"TO"` | Jurisdição do empreendimento; **sem código IBGE** | Ver G6 |

### 2.2 Cadeia DAG: impostos → caixa → solvência → valor

```
rob ──► icms_debito ──┐
        pis_cofins ───┤
        icms_credito ─┘         (ou das_simples | iva_dual — chave de regime)
              │
              ▼
      deducoes_vendas ──────┬──────────────────────────────┐
              │             │                              │
              ▼             ▼                              ▼
      rol ─► lucro_bruto   custos_variaveis ─► MC ─► PEO/PEF      impostos_giro (×15/360)
              │                                                          │
              ▼                                                          ▼
      lucro_op_liquido ─► csll/irpj (por regime) ─► lucro_liquido    recursos_giro ─► NCG
              │                                              │                │
              ▼                                              ▼                ▼
      ebitda = LB − desp_com − desp_adm            auto_geracao_caixa    var_cap_giro
              │                                    (LL + dep + irpj)        │
              ▼                                              │              │
      ICSD = (ebitda − ir_pago)/servico          ir_pago[t]=irpj[t−1]       │
              │                                    csll_pago (opt-in)       │
              ▼                                              ▼              ▼
      CFADS = ebitda − ir_pago − ΔNCG  ─►  ICSD-CFADS vs piso 1,30   pagamentos_fc
                                                                             │
                          saldo_caixa = recebimentos − pagamentos ◄──────────┘
                                   │
                                   ▼
              fluxo_descontado ─► VPL, TIR (6a + horizontes), payback, FCFF/FCFE
```

**Os 5 pontos de contato do tributo com o resultado bancário:**

1. **`deducoes_vendas` → ROL/DRE** (`engine.py` ~L582-592): `legado` = `icms_recolher + pis_cofins`; `simples_anexo_ii` = DAS efetivo (tabela Anexo II RBT12, `_simples_efetiva`); `iva_dual` = `rob × aliquota_referencia_iva` (0% se cesta básica).
2. **`deducoes_vendas` → `custos_variaveis` → margem de contribuição → PEO/PEF** (~L740): o tributo de consumo é custo variável — move o ponto de equilíbrio.
3. **`tributo_giro_base` → `impostos_giro` → NCG** (~L667-672): ICMS a recolher (ou `deducoes_vendas` nos regimes simples/IVA) financia 15 dias de giro — mexe no capital de giro próprio e na Usos×Fontes.
4. **`ir_pago`/`csll_pago` → `pagamentos_fc` → CFADS → ICSD** (~L697-714, ~L951-955): IRPJ sai de caixa diferido 1 ano; CSLL só com opt-in. CFADS = EBITDA − IR pago − ΔNCG é o numerador do DSCR (piso 1,30).
5. **`aliquota_irpj_efetiva` → WACC → TMA → VPL** (~L759): escudo fiscal da dívida `juros × (1 − 0,34)` quando `metodo_tma="wacc"`.

### 2.3 Blocos consultivos (não alimentam caixa — memória de auditoria)

- **`analise_regime_tributario`** (~L1007): comparativo LR/LP/Simples/legado lado a lado + memória `icms_detalhado` (convenção, alíquotas, CIAP, saldo credor).
- **`reforma_tributaria_consumo`** (~L1130): cronograma 2026→2033 (4 linhas estáticas), detecção de cesta básica por keywords, `carga_consumo_atual_pct_rob` × `carga_iva_dual_estimada_pct` (26,5% ou 0%), notas de não-cumulatividade e IS; fontes primárias (EC 132, LC 214, LC 227, NT SERT/MF, Senado 158930/164914).
- **`icms_st`** (~L1056): opt-in — PVPA = receita inter × (1+MVA), ST = base × alíquota destino − ICMS próprio; explicitamente **fora** de deduções/DRE/fluxo.
- **`regional_policies.incentivos_estaduais_to`**: PROSPERAR (−75% do desembolso de ICMS) e PROINDÚSTRIA (~2% efetivo) só no parecer/despacho — nunca no caixa.

---

## 3. Lacunas identificadas (G1–G8)

| # | Lacuna | Evidência | Impacto |
| :--- | :--- | :--- | :--- |
| **G1** | Alíquota ICMS **estática e defasada**: `aliquota_icms_vendas=0.17`, hardcoded do legado. A alíquota interna modal do TO é **20%** desde 01/04/2023 (Lei nº 4.141/2023, art. 27, II da Lei nº 1.287/2001). Não deriva de UF/município — viola o espírito da Invariante 3 (zero perguntas redundantes). | `engine.py` ~L155; SEFAZ-TO Lei 1.287/2001 consolidada | Carga ICMS subestimada ~15% para operação interna TO; decisão por UF impossível |
| **G2** | IVA dual **binário e estático**: `regime_consumo` aplica `0,265 × ROB` (ou 0% cesta) a **todos** os 6 anos. Sem transição ano a ano, sem split CBS vs IBS-UF vs IBS-município, sem reduções setoriais além da cesta (Anexo VII −60% só em nota). | `engine.py` ~L535-536, ~L588-589 | Projeção irreal: contrato 2027-2032 não é nem 100% legado nem 100% IVA |
| **G3** | Classificação tributária por **keywords em português** (`"carne", "charque", "farinha"…`) — sem NCM/cClassTrib. Erro silencioso possível (ex.: produto novo fora da lista cai no tratamento errado sem aviso). CNAE é texto livre. | `engine.py` ~L512-522 (`CESTA_BASICA_KW`) | Risco de enquadramento errado sem sinalização |
| **G4** | **Créditos de IVA não modelados**: `iva_dual` aplica a alíquota bruta sobre a ROB; o IVA real credita insumos e ativo (não-cumulatividade plena — citada só como texto). Inconsistente com o ICMS, que já modela crédito. | `engine.py` ~L536 vs ~L553-579 | Carga IVA superestimada; comparação de regimes enviesada |
| **G5** | Simples: alíquota efetiva DAS ok internamente (RBT12 Anexo II), mas **sem split IBS/CBS "por dentro" do DAS** (relevante só p/ crédito do adquirente — baixa prioridade para o mutuário). | `_simples_efetiva` ~L529-534 | Cosmético p/ viabilidade |
| **G6** | `municipio`/`uf` são strings sem `codigo_ibge` nos inputs MVPS (o observatório já tem `codigo_ibge` via conector IBGE `fetch_municipios_ibge`). | `engine.py` L117-118; `territorial.py` L256+ | Pré-requisito para `aliquota-municipio` (RF usa código IBGE) |
| **G7** | **Transição inexistente no fluxo**: `regime_consumo` é chave única para os 6 anos; `cronograma_rt` é array consultivo estático. Sem `ano_base` civil nos inputs — os anos são relativos (Ano 1..6). | `engine.py` ~L1121-1126 | Um projeto FNO 2027-2032 não tem como representar a transição real |
| **G8** | Imposto Seletivo ausente — aceitável: IS incide sobre fumo/bebidas/veículos/minérios (art. 409 LC 214), fora da agroindústria-alvo TO. Documentar como limitação, não implementar agora. | Bloco `reforma_tributaria_consumo` ~L1169 | Edge case (cerveja artesanal) |

---

## 4. Avaliação dos repositórios oficiais (Receita Federal)

### 4.1 `ReceitaFederal/calculadora-rtc-regime-regular` — v1.6.1 (Release 15, out/2026)

| Atributo | Detalhe |
| :--- | :--- |
| Licença / stack | MIT · Java 21 · Spring Boot 3.5.16 · SQLite read-only via Flyway (`B0001__sistema_tributario_completo.sql`, 2,26 MB + migrações `V00xx` até `V0058`) · `mvnw` incluído · distribuição JAR e **Docker** |
| Cálculo | `POST /api/calculadora/regime-geral` (falha inteira no 1º erro) e `POST /api/calculadora/observabilidade/regime-geral` (por item: `CALCULADO`, `CALCULO_SIMULADO`, `INCONSISTENCIA_ENTRADA`, `NAO_IMPLEMENTADO`, `FALHA_TECNICA`) + `memoriaCalculo` textual por item |
| Base unificada | `POST /api/calculadora/base-calculo/base-calculo-unificada` (NF-e/NFC-e) e `…-nfse` — aplica vigência por ano (2026: ICMS deduz/PIS-COFINS compõem; 2027: PIS/COFINS ignorados c/ aviso) |
| DF-e | `POST /xml/generate?tipo=nfe`, `POST /xml/validate` (fora do nosso escopo — útil p/ TRIB-3) |
| Dados abertos | `situacoes-tributarias/cbs-ibs`, `classificacoes-tributarias/...`, `fundamentacoes-legais`, `ncm` (+`/vigentes`), `nbs`, `ator/grupos` — e **`aliquota-uniao`, `aliquota-uf`, `aliquota-municipio`** |
| Alíquotas nominais | Input `aliquotasNominais {cbs, ibsEstadual, ibsMunicipal, impostoSeletivo{adValorem, adRem}}` por item: **obrigatório ≥ 2027, proibido antes**; resultado sai `CALCULO_SIMULADO` + header `x-warning-dados-simulados` |
| **Limitação-chave** | Tabelas `aliquota-*` cadastradas **apenas para 2026** (ano-teste); consulta ≥ 2027 → 404. Ou seja: o motor oficial também não resolve a alíquota de projeção — os números 2027+ continuarão sendo **cenários** informados por nós |

Contrato da operação (orientado a DF-e):
`{id, versao, dhFatoGerador, municipio: <IBGE>, uf, itens: [{ncm|nbs, cst, cClassTrib, baseCalculo, quantidade, unidade, impostoSeletivo?, aliquotasNominais?}]}` → por item `tribCalc.IBSCBS.gIBSCBS{gIBSUF, gIBSMun, gCBS, gRed}` + totais `IBSCBSTot`/`ISTot`. O tratamento tributário (alíquota zero cesta, redução setorial, monofásico) é resolvido por **NCM + cClassTrib** nas tabelas oficiais — não por heurística textual.

### 4.2 `ReceitaFederal/calculadora-rtc-simples-nacional` — v0.0.6

| Atributo | Detalhe |
| :--- | :--- |
| Licença / stack | MIT · Java 21 · Spring Boot 3.5.16 · SQLite/Flyway · JAR e Docker |
| Endpoints | `POST /api/calculadora/observabilidade/simples-nacional`; `GET /calculadora/simples-nacional/atividades?data=` (anexo × cClassTrib); `GET /versao[/status]` |
| **Limitação-chave** | **Não calcula a alíquota efetiva do DAS** — o cálculo RBT12 é responsabilidade exclusiva do PGDAS-D. O fluxo previsto é PGDAS-D → TAB Mestre → MDD → banco centralizado; consulta autenticada via **Receita Integra somente na Release 16** (não entregue). Percentuais IBS/CBS pré-carregados cobrem apenas a 1ª faixa |
| **Veredito** | Baixa utilidade marginal agora: nossa `_simples_efetiva` (tabela LC 123 Anexo II sobre RBT12) já produz o DAS efetivo — que é o driver de caixa da viabilidade. A calculadora RF do Simples resolve a parcela IBS/CBS **dentro** do DAS para a NF-e — crédito do adquirente, não o desembolso do mutuário |

### 4.3 `ReceitaFederal/calculadora-rtc-gerador-danfse` — v1.0.0 (Go): **fora de escopo** (fiscal/faturamento, não viabilidade).

### 4.4 Portaria Cotec nº 342/2026 — verificação e disclaimer

DOU 13/11/2026 (Seção 1, Extra B). Art. 1º publica os 3 repos sob MIT. Art. 2º, §1º registra os hashes de verificação das versões iniciais:

| Componente | Pacote | SHA-512 (zip) | SHA-1 (commit Git) |
| :--- | :--- | :--- | :--- |
| Regime Regular | `calculadora-rtc-regime-regular-1.6.1.zip` | `bdd0c8501b59718cca5c52778fc7607aa262b746dff6815eef9b4d2271b86d9e45feb04e8add7efcda1fd3f3d3dbf4201023f67fce73c470c29e757be4f32143` | `150cccbe414d4a5edea703e4f7a424af5aa222c7` |
| Simples Nacional | `calculadora-rtc-simples-nacional-0.0.6.zip` | `6fba4ee5419482e20015e6051d47a3df2b1e28de2a09cb5ced700e640534a687084d991245a1b3c0a9b892cded0b6cdfc984b006654015f6068b324d8cc10489` | `c5b0f01c8351c3f0d0795cc617b29d233e9f98df` |
| DANFSe | `calculadora-rtc-gerador-danfse-1.0.0.zip` | `2f0874d9b057b347d0196c97f18f0ee0251dc44630ba7aaa71578430be60ceec08fa476d11ed1ad8911a17857c1d3537e78dc5166507bdc1d87be6c8aa9abdfb` | `8d79e6b2f7fad6375340afcb51c85ed370c64a14` |

**Art. 6º (disclaimer):** a publicação não implica garantia de suporte/manutenção evolutiva nem **efeito vinculante ou normativo** do código — a fonte normativa continua sendo a LC 214/2025 e regulamentos; o código é a implementação de referência. Consequência: pin de commit + snapshot versionado, nunca fetch em runtime.

---

## 5. Matriz de decisão

| Critério | A — Sidecar API Java | B — Port das tabelas | C — Híbrida |
| :--- | :--- | :--- | :--- |
| Fidelidade ao motor oficial | **Alta** (CST/cClassTrib, tratamentos, memória de cálculo) | Média (mesmas tabelas, motor nosso) | Média → Alta por gatilho |
| Alíquota por UF/município | Sim via `dados-abertos` — **só 2026** | Sim — mesmas tabelas extraídas | Sim |
| Projeção 2027+ | Depende de `aliquotasNominais` (nossos cenários) | Idem | Idem — **empate** |
| Granularidade NCM/cClassTrib | Nativa | Portável (tabelas estão no `B0001` + migrações) | Fase posterior |
| Custo operacional | **+1 serviço Java Spring** no VPS (já sob carga alta; `desenvolveto-core-java` em crash-loop por conectividade Postgres) | Zero | Zero agora |
| Latência/robustez | Rede + cold start + fail-open | Local, determinístico | Local |
| Paridade dual Java (doc 13/19) | Core Java chamaria o mesmo sidecar | JSONs compartilhados → port barato | Idem B |
| Manutenção | Pull release + `flyway:migrate` + JAR | ETL re-executado por release (pin de commit) | Idem B |
| Lastro no memorial | "Mesmo motor do Fisco" + hash | "Mesmas tabelas oficiais" + hash | B → A |
| Tempo p/ valor | Dias (serviço + adaptador DF-e↔anual) | 1–2 ciclos | B primeiro |
| Adequação do contrato | NF-e-oriented (item/nota) ≠ fluxo anual agregado — adaptador não-trivial | Contrato nativo do DAG | — |

**Achado que muda a decisão:** as alíquotas de referência 2027+ **não estão na base oficial**
(404 a partir de 2027) — a trava legal é 26,5% e a fixação aguarda resolução (previsão até
15/12/2026). Logo, mesmo no sidecar, **nós** continuaríamos alimentando `aliquotasNominais`
com cenários. O "motor oficial" adiciona fidelidade na *estrutura* do cálculo (tratamento por
cClassTrib/NCM), não no *número* projetado — e essa fidelidade estrutural também é alcançável
portando as tabelas (CST/cClassTrib/NCM/alíquotas estão no SQL de migração, licença MIT).

---

## 6. Decisão: **Opção C — híbrida (B agora, A por gatilho)**

1. **Agora (B):** portar as tabelas `/dados-abertos/aliquota-*` (+ subset mínimo
   cClassTrib/CST/NCM necessário à classificação) como **dados versionados** extraídos do
   repositório oficial pinado no commit hasheado da Portaria — e construir no engine o
   **modo de transição ano a ano** (G2/G7) com créditos de IVA (G4) e alíquotas
   jurisdicionais (G1/G6), tudo opt-in preservando o Golden Master.
2. **Depois (A), por gatilho:** subir `desenvolveto-rtc` (Docker oficial) quando
   **(i)** as alíquotas oficiais 2027+ estiverem fixadas e presentes na base, **(ii)** for
   exigido o veredito cClassTrib do motor oficial em produção, ou **(iii)** TRIB-3 demandar
   o cálculo assinado pela engine RFB no memorial. Até lá, o lastro documental se dá pelas
   tabelas + hash da Portaria.
3. **Simples Nacional:** **não integrar** a calculadora RF agora — ela não computa a alíquota
   efetiva do DAS (PGDAS-D/Receita Integra, autenticado, Release 16). Manter `_simples_efetiva`
   interno (RBT12 Anexo II) e reavaliar quando a integração PGDAS-D sair.

---

## 7. Plano de implementação — fatias (executar em ciclos futuros; nada implementado neste)

| Fatia | Conteúdo | Aceite |
| :--- | :--- | :--- |
| **F1 — ETL dados-abertos → snapshot versionado** | `scripts/extract_rtc_tables.py`: clona o repo RFB pinado no commit `150cccbe…`, verifica SHA-512 do zip e SHA-1 do commit vs Portaria 342/2026, gera o SQLite (`mvnw flyway:migrate`) **ou** faz parse dos INSERTs das tabelas `ALIQUOTA_*`/`SITUACAO_TRIBUTARIA`/`CLASSIF_TRIBUTARIA`/`NCM` do `B0001`/migrações; exporta `src/rtc_data/*.json` com `_meta {fonte, repo, commit, sha512_zip, portaria, gerado_em}` | JSONs versionados no repo; teste de schema/integridade; zero dependência de runtime no GitHub |
| **F2 — Modo de transição + jurisdição (opt-in)** | `src/rtc_tables.py` (cache no padrão `connectors_bcb`); novos inputs opcionais `ano_inicio_operacao` (default = ano corrente), `ncm_produto` (8 dígitos) e `codigo_ibge_municipio` (resolvido por `municipio` via `territorial`); `regime_consumo="iva_dual_transicao"`: por ano t → ano civil; blend oficial LC 214 arts. 343-348 (2026 teste compensável · 2027-28 CBS plena−0,1pp + IBS 0,1% · 2029-32 ICMS/ISS 90%→60% e IBS inverso · 2033 pleno); crédito de IVA sobre entradas/ativo espelhando `icms_credito` (G4); alíquota ICMS por UF via tabela jurisdicional (G1); cenários de alíquota de referência (trava 26,5% / oficial / estresse 28%) | Defaults → Golden intacto; opt-in produz `deducoes_vendas` distintas ano a ano; `reforma_tributaria_consumo` ganha `serie_anual` + `rtc_fonte`; ICMS-TO corrige para 20% quando derivado |
| **F3 — Simples** | Nenhuma ação de código; documentar no bloco que a alíquota efetiva interna (RBT12) cobre o desembolso do mutuário e que o split IBS/CBS no DAS aguarda PGDAS-D/Receita Integra (R16) | Nota metodológica no resultado |
| **F4 — Lastro no memorial (prepara TRIB-3)** | Bloco `rtc_fonte` em `reforma_tributaria_consumo` citando repo + commit + Portaria + hash verificado; mapa `presets_to → ncm` para os ~10 casos-base TO (curadoria) | Memorial referencia a fonte oficial com hash; `ncm_produto` aceito como override |
| **F5 — Sidecar (gatilho)** | `desenvolveto-rtc`: imagem `eclipse-temurin:21` + clone pinado + `flyway:migrate` + `api-regime-geral.jar` (perfil `offline`); `src/rtc_client.py` com timeout + fail-open p/ tabelas F1; adaptador projeto→"operação anual" (1 item por produto, NCM+cClassTrib do F2, `aliquotasNominais` = cenário); Dokploy staging; paridade consumida pelo core Java | Endpoint interno `POST /rtc/regime-geral` respondendo `CALCULO_SIMULADO` com memória; sem tráfego externo em runtime |

### Guardrails específicos

- **Golden Master:** todas as fatias opt-in; defaults `legado`/`"legado"` intocados. F2 só entra
  em produção com port equivalente no `FcoCalculationEngineService` (paridade dual, doc 13/19).
- **Segredos:** nenhum (repos públicos MIT).
- **AWS:** US$ 0 (sem Bedrock/Textract).
- **Determinismo:** dados como snapshot versionado + hash da Portaria — nunca fetch em runtime
  (art. 6º: sem garantia de manutenção).

---

## 8. Riscos e mitigações

| Risco | Mitigação |
| :--- | :--- |
| Alíquotas 2027+ não fixadas (trava 26,5%; resolução prevista até 15/12/2026) | Cenários nomeados (trava/oficial/estresse) + `aliquotasNominais` quando o oficial sair — limitação externa, não do projeto |
| MIT sem garantia de manutenção (art. 6º Portaria) | Pin no commit hasheado; ETL re-executável por release; snapshot no nosso repo |
| NCM incorreto → cClassTrib/tratamento errado | Curadoria preset→NCM + override manual + aviso quando `ncm_produto` ausente (fallback heurístico atual explicitado) |
| VPS sobrecarregado (load alto; core-java em crash-loop) | B primeiro (zero infra); sidecar só por gatilho com capacity check |
| Divergência Python×Java | Mesmos JSONs alimentando os dois motores + golden dual nos gates |
| ICMS-ST/incentivos TO fora do IVA | Manter camada consultiva atual; PROSPERAR/PROINDÚSTRIA seguem no parecer até definição de compatibilidade IVA×incentivos |

---

## 9. Referências

- Repositórios: `github.com/ReceitaFederal/calculadora-rtc-regime-regular` (v1.6.1) · `…/calculadora-rtc-simples-nacional` (v0.0.6) · `…/calculadora-rtc-gerador-danfse` (v1.0.0)
- Portaria Cotec nº 342/2026 — DOU 13/11/2026, Seção 1, Extra B (hashes no §4.4)
- LC nº 214/2025 (IBS/CBS/IS; Anexo I cesta básica; Anexo VII reduções; arts. 343-348 transição) · EC nº 132/2023 · LC nº 227/2026 (CGIBS)
- ICMS-TO: Lei nº 1.287/2001 art. 27, II c/ Lei nº 4.141/2023 → **20% interna** (consolidado SEFAZ-TO até Lei nº 5.039/2026); faixa alta 27% + Fecoep 2pp
- Internos: docs `15` (limitações L1–L8, M27/M28), `19` (fusão Java), `13` (paridade dual), `25` (spec desta auditoria), `05` (marco legal) · `src/engine.py`, `src/territorial.py`, `src/regional_policies.py`, `backend-java/…/FcoCalculationEngineService.java`
