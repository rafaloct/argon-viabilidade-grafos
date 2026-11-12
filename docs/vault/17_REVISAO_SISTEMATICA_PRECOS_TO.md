# 17 — Revisão Sistemática de Preços do Tocantins (PRECOS_BASE_TO)

Protocolo **PRISMA simplificado** (`prisma_precos_base_to_v1`) aplicado à construção
da base auditável de preços `src/precos_base_to.py` — 38 entradas que substituem
"palpites razoáveis" por evidência documentada com fonte, tier e data de observação.
Expõe o endpoint `GET /precos/to` e alimenta o campo `precos_refs` de cada preset
em `src/presets_to.py`.

## 1. Identificação — strings de busca executadas

Buscas sistemáticas em motor de busca web (dez/2025 – jan/2026), 24 consultas:

| # | String de busca | Resultado aproveitado |
| :--- | :--- | :--- |
| 1 | `preço arroba boi gordo Tocantins Scot Consultoria 2025` | Scot/DT/Portal Agronegócio — TO R$ 280,50–310/@ |
| 2 | `preço leite litro produtor Tocantins CONAB SIAGRO 2025` | Série CONAB TO R$ 1,70–2,48/L |
| 3 | `SINAPI insumos construção civil Tocantins 2025 preço m2` | Tabela SINAPI TO set/2026 (insumos) |
| 4 | `piso salarial frigorífico Tocantins convenção coletiva` | CCT TO000089/2025 — piso R$ 1.590 (SINDICARNES) |
| 5 | `preço mandioca raiz tonelada CONAB análise mensal 2025` | CONAB Análise Mensal set–nov/2025 |
| 6 | `preço bezerro desmama reposição Tocantins Scot 2025` | Scot Carta Boi — TO R$ 2.504/cab |
| 7 | `preço ração tilápia saco 40kg peletizada 2025` | CEPEA R$ 2,70/kg; SEPA-AM tabela saco 25 kg |
| 8 | `preço mel abelha granel exportação Brasil 2025 CONAB` | ABEMEL/DERAL — exportação 2025 |
| 9 | `preço carne seca charque atacado kg 2025` | 4 ofertas atacadistas R$ 40,30–55/kg |
| 10 | `preço tilápia CEPEA kg atacado dezembro 2025` | CEPEA semanal R$ 8,79–10,11/kg |
| 11 | `preço milheiro tijolo cerâmico furado 2025` | Varejo R$ 700–1.355/mil |
| 12 | `preço maracujá produtor kg CONAB 2025 manga acerola` | CONAB médias UF; CEAGESP maracujá |
| 13 | `salário mínimo 2026 valor janeiro decreto` | Decreto 12.797/2025 — R$ 1.621 |
| 14 | `piso salarial laticínio Tocantins 2025 convenção SINDILAT` | Sem CCT TO → referências PR/SP |
| 15 | `capim dourado artesanato preço peça Jalapão Tocantins` | Lojas TO R$ 25–295/peça |
| 16 | `custo construção galpão industrial m2 SINAPI 2025` | Custo médio m² TO R$ 1.913,67 (ago/2025) |
| 17 | `polpa de fruta congelada preço atacado kg maracujá acerola 2025` | Tabelas atacado + CATMAT 464484 (146 obs TO) |
| 18 | `preço energia solar fotovoltaica R$/Wp instalado rural 2025 Greener` | Greener GD 2025 — rural R$ 2,80–4,50/Wp |
| 19 | `queijo coalho preço atacado kg Compras.gov.br CATMAT` | CATMAT 447072 — mediana R$ 38,69/kg |
| 20 | `preço bezerro desmama cabeça 2025 CEPEA boi magro arroba` | Tabela reposição por UF (TO: boi magro R$ 3.925,94) |
| 21 | `mel pote 1kg preço varejo apicultor 2025` | 5 ofertas varejo R$ 30–58/kg |
| 22 | `mini laticínio preço equipamentos desnatadeira pasteurizador investimento` | Faixas CAPEX R$ 150–400 mil |
| 23 | `piso salarial indústria alimentação Tocantins 2025 SINDALIM convenção` | Pontotel Mediador TO; Fecomércio R$ 1.677 |
| 24 | `preço mel a granel apicultor reais quilo exportação 2025` | CBA R$ 10–12/kg; CE/PI exportador R$ 14–18,50 |

## 2. Triagem — fontes encontradas, aceitas e rejeitadas

**Aceitas (destaques):**

- **Scot Consultoria — série TO de bovinos** (tier 2): arroba boi gordo/vaca gorda
  por praça Sul/Norte do TO e Carta Reposição com bezerro, garrote e boi magro em
  R$/cabeça para o estado. Fonte TO-específica mais granular da pecuária.
- **CONAB/SIAGRO + CEPEA** (tier 1/2): leite ao produtor TO (série mensal),
  mandioca (raiz e farinha por UF), tilápia semanal por praça, manga/maracujá.
- **CAIXA/IBGE SINAPI — recorte Tocantins** (tier 1): preenche o gap real de
  `obras_civis_total_rs`: custo médio m² (R$ 1.913,67), cimento, aço CA-50, bloco,
  diesel, pedreiro e servente horistas em TO.
- **Compras.gov.br/CATMAT** (tier 1): medianas de homologações públicas — queijo
  coalho R$ 38,69/kg e **polpa de acerola R$ 11,61/kg filtrada por UF=TO** (146 obs).
- **MTE Mediador** (tier 1): CCT TO000089/2025 (SINDICARNES, piso R$ 1.590),
  certidão SEAC-TO (R$ 1.588,83), pré-acordo Fecomércio-TO (R$ 1.677).

**Rejeitadas ou rebaixadas:**

- Agregadores sem metodologia declarada (portais de classificados, comparadores de
  preço genéricos) — usados só como tier 3 em triangulação de varejo.
- CCTs de outras UFs para pisos de laticínio — não existe CCT específica de
  laticínios no TO localizada; mantida como referência `uf='PR-SP'` honesta.
- Matérias antigas de "como montar" (Folha/Sebrae 1999, Estadão 2006) — descartadas
  por defasagem monetária.
- Anúncios OLX/marketplace avulsos — rejeitados por amostra única não auditável.

## 3. Elegibilidade — critérios de tier

| Tier | Definição | Exemplos na base |
| :--- | :--- | :--- |
| **1** | Governo/órgão oficial (CONAB, SINAPI/CAIXA-IBGE, Compras.gov.br, MTE Mediador, SEFAZ, Planalto) | leite, mandioca, farinha, CATMAT, SINAPI TO, CCTs, salário mínimo, pauta ICMS |
| **2** | Consultoria/boletim setorial reconhecido (Scot, CEPEA, Greener, ABEMEL/CBA) | arroba e reposição TO, tilápia, mel bruto, ração, FV |
| **3** | Comércio/mercado ou estimativa sem fonte primária | charque, mel envasado, capim dourado, mini-laticínio, **estimativas honestas** (acerola, argila/milheiro, capim-trança) |

Regra de honestidade: onde nenhuma fonte primária foi localizada, a entrada
permanece com `tier=3`, `url=""` e `metodo_extracao` iniciando em "estimativa sem
fonte primária" — nunca é apresentada como cotação auditada (verificado em teste).

## 4. Inclusão — 38 entradas finais

| Categoria | N | Entradas |
| :--- | :--- | :--- |
| materia_prima | 13 | boi gordo, vaca gorda, bezerro, boi magro, leite, mandioca, manga, maracujá, acerola*, ração tilápia, mel bruto, argila*, capim trança* |
| produto_final | 10 | charque, queijo coalho, polpa acerola (TO), polpa mix, farinha saca, mel envasado, tilápia, tijolo milheiro, capim dourado peça, sistema FV rural |
| capex_obras | 5 | m² SINAPI TO, cimento, aço CA-50, bloco concreto, mini-laticínio* |
| mao_de_obra | 8 | SM 2025/2026, pisos frigorífico/laticínio/comércio/limpeza, pedreiro, servente |
| insumo | 2 | diesel S-10, kit fotovoltaico |

\* tier 3 — estimativa sem fonte primária localizada. Distribuição de tiers:
**tier 1 = 21**, tier 2 = 9, tier 3 = 8. Cobertura TO-específica (`uf='TO'`): 15 entradas.

## 5. Tabela de extração (resumo)

Ver `src/precos_base_to.py` — cada entrada carrega `faixa_min_rs / mediana_rs /
faixa_max_rs`, `data_observacao`, `fonte{orgao,titulo,url,tier}`, `categoria` e
`metodo_extracao`. Amarras aos presets via `precos_refs`:

| Preset | Refs principais |
| :--- | :--- |
| charque_bovino | boi_gordo_arroba_to, charque_kg, piso_frigorifico_to, construcao_m2_sinapi_to |
| queijo_coalho | leite_litro_to, queijo_coalho_kg, piso_laticinio_br, miniusina_laticinio_capex |
| polpa_frutas | manga/maracujá/acerola_kg, polpa_acerola_kg_to, polpa_fruta_mix_kg |
| farinha_mandioca | mandioca_raiz_kg, farinha_mandioca_saca_50kg |
| mel_abelhas | mel_bruto_kg, mel_envasado_kg |
| piscicultura_tilapia | racao_tilapia_kg, tilapia_viva_kg |
| ceramica_tijolo | argila_combustivel_milheiro, tijolo_furado_milheiro, pedreiro/servente_sinapi |
| capim_dourado_artesanato | capim_dourado_tranca_peca, capim_dourado_peca_varejo_to |
| bovinocultura_corte | boi/vaca arroba, bezerro, boi_magro |
| energia_solar_rural | kit_fotovoltaico_wp, sistema_fv_rural_wp |

## 6. Limitações

1. **Não existe estatística oficial de preços para o Tocantins na maioria das
   cadeias** — CONAB/SIAGRO cobre sistematicamente apenas leite no estado; Scot
   cobre pecuária; o restante depende de praças vizinhas (PA/BA/GO) ou referência
   nacional. Nunca confundir `uf='BR'`/`PA-BA'` com cotação TO.
2. **CATMAT ≠ mercado regional** — medianas de licitação pública tendem a ser
   teto, não preço ex-fábrica; usadas como banda defensável.
3. **SINAPI projetos-tipo ≠ galpão industrial** — o custo médio m² residencial foi
   aplicado com faixa ±10%; orçamento executivo segue insubstituível.
4. **Volatilidade pecuária** — a série Scot TO oscilou R$ 280–310/@ em 6 meses;
   `data_observacao` deve ser lida junto do número.
5. **Estimativas tier 3** são honestamente sinalizadas e devem ser substituídas
   por cotação primária (cotação de fornecedor/contrato) antes de envio bancário —
   ver vault 11 (o que o banqueiro pensa): o analista rejeita número sem lastro.
6. **Janela temporal** — buscas de dez/2025–jan/2026; algumas séries publicadas já
   referenciam meses posteriores (SINAPI set/2026); a `data_observacao` registra o
   período da *observação*, não da coleta.
