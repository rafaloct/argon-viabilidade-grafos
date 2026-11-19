# Bases de dados oficiais para calibração de custos (casos-base Desenvolve TO)

Catálogo consolidado via Deep Research (2026-11-19) — apenas fontes validadas:
órgão governamental, autarquia, empresa pública, universidade pública, programa
oficial ou prefeitura. NUNCA: consultorias, blogs, imprensa, FGV/FIPE/DIEESE,
CNA/SENAR, associações setoriais (ABPA, ABIEC, ABIOVE, ABSOLAR, Peixe BR),
Greener, Scot, Agrolink.

## Top 5 fontes programáticas (prioridade de ingestão)

1. **API SIDRA v3 / IBGE** — JSON/CSV automatizável.
   Docs: https://servicodados.ibge.gov.br/api/docs/agregados?versao=3
   Tabelas-chave:
   - PAM 5457: valor e quantidade produzida por município → preço implícito
   - PPM 3939 (rebanho municipal) e 3940 (aquicultura — tambaqui/alevinos)
   - Abate 1092: SIF/SIE/SIM por UF (rendimento de carcaça)
   - Deflatores: IPCA 1737, IPP 6903, INPC 1736, CEMPRE

2. **ANEEL Dados Abertos (CKAN/CSV)** — tarifas homologadas Energisa TO.
   https://dadosabertos.aneel.gov.br/pt_BR/dataset/tarifas-distribuidoras-energia-eletrica
   Subgrupos A4/A3a/B3 industrial, B2 Rural/Aquicultura; TE+TUSD.
   ATENÇÃO: vem SEM ICMS-TO/PIS/COFINS — gross-up pelo Quadro ETO homologado.
   TUSD Fio B exige leitura da REH anual. Dataset de empreendimentos GD por
   município: .../dataset/relacao-de-empreendimentos-de-geracao-distribuida

3. **SINAPI-TO (Caixa/IBGE)** — padrão bancário de obra civil (coleta em Palmas).
   https://www.caixa.gov.br/poder-publico/modernizacao-gestao/sinapi/Paginas/default.aspx
   Mensal, insumos+composições; cobre frigorífico, galpões/silos, solar
   (Caderno CT-ENERGIA-SOLAR), terraplenagem de viveiros.
   Complemento: SICRO/DNIT-TO para terraplenagem rodoviária.

4. **PNCP + API Compras.gov.br + Pesquisa de Preços Lite (MGI)** — preços
   homologados de mercado (equipamentos, insumos, kits FV, O&M, alevinos).
   https://pncp.gov.br/api/consulta/swagger-ui/index.html
   https://dadosabertos.compras.gov.br/swagger-ui/index.html
   ATENÇÃO: antigo Painel de Preços congelado em jul/2025 — usar PNCP/Pesquisa Lite.

5. **CONAB + Novo CAGED/RAIS (MTE)** —
   CONAB: https://portaldeinformacoes.conab.gov.br/ e
   https://consultaprecosdemercado.conab.gov.br/ (preços agropecuários semanal/mensal,
   tarifas de armazenagem/secagem, custos de produção, boletim logístico fretes)
   MTE: microdados Novo CAGED/RAIS por município+CBO 6 dígitos (salários formais).
   Sistema Mediador: pisos/ACTs vigentes TO — https://mediador.trabalho.gov.br/sistemas/mediador

## Por caso-base

### Caso 1 — Frigorífico/charque (Palmas, ~R$ 377 mil)
- Boi em pé: SEAGRO-TO cotações (PDF 2012-26), CONAB SIAGRO semanal/mensal.
- Carcaça/oferta: IBGE 1092 (abate SIF/SIE/SIM) + 3939 (rebanho Palmas).
- Inspeção: taxas ADAPEC-TO + Lei SIM Palmas 3.201/2025 + MAPA SIF.
- Equipamentos: PNCP/Compras CATMAT + CFI/FINAME (só elegibilidade, sem preço).
- Mão de obra: CAGED CBO 8485-05 (açougueiro) / 8485-15 (desossador).
- Energia: ANEEL A4/B3 Energisa TO. Frete: piso ANTT Res. 5867/2020.
- Obra: SINAPI-TO + SICRO-TO (sem projeto-padrão R$/m² → orçamento analítico).

### Caso 2 — Beneficiamento de grãos (Porto Nacional, ~R$ 850 mil)
- Preços grãos: CONAB semanal/mensal + IBGE PAM 5457 anual (preço implícito
  municipal) + SEAGRO-TO. Milheto/girassol: série esparsa → paridade milho.
- Beneficiamento: tarifas CONAB de armazenagem (secagem/limpeza) + Ageitec Embrapa.
- CAPEX: CFI/FINAME (sem preço) + PNCP + SINAPI-TO para obra civil.
- Frete/armazenagem: SICARM (oferta Porto Nacional), boletim logístico CONAB,
  piso ANTT granel, SIFRECA/USP.
- Mão de obra: CAGED/RAIS por CNAE/CBO (fallback UF TO se amostra pequena).

### Caso 3 — Usina solar GD (Araguaína, ~R$ 600 mil)
- CAPEX/kWp: SINAPI-TO (caderno solar) + EPE PDE 2035/2036 (utility-scale,
  não GD 150-200kWp) + mediana licitações PNCP 100-300kWp + 3 orçamentos.
- Homologação: Lei 14.300/22 + REN 1000/2021 (dispensa de estudo só ≤7,5kW —
  este porte exige Orçamento de Conexão Energisa TO individual) + ART CREA-TO.
- OPEX: O&M do PDE 2035 + contratos PNCP (normalizar por kWp).
- Irradiação: Atlas INPE/LABREN (grade ~10km, Araguaína) + SunData/CRESESB.
- Tarifas: ANEEL Energisa TO + TUSD Fio B via REH anual.
- Equipamentos: Compras.gov/PNCP/Pesquisa Lite.

### Caso 4 — Piscicultura tambaqui (Gurupi, ~R$ 450 mil)
- Alevinos: IBGE PPM 3940 (preço implícito municipal) + Embrapa Pesca Palmas
  + atas PNCP (milheiro). Coeficientes Embrapa: sobrevivência 80-88%.
- Ração: BPD 29/2023 Embrapa (28-32% PB, CA 1,76-1,80) + milho/soja CONAB + CATMAT.
- Tanques: SINAPI-TO (escavação/taludes/drenagem — sem composição fechada/m²)
  + manuais Embrapa/Codevasf + PNCP para tanque-rede.
- Aeradores/energia: ANEEL B2 Rural/Aquicultura (desconto noturno) + SINAPI bombas
  + estudo UFT kWh/ciclo; aeradores via Compras/PNCP.
- Sanidade: taxas ADAPEC-TO (e-GTA), cal via SINAPI/CONAB — sem base oficial de
  preço p/ medicamentos/vacinas → 3 cotações.
- Processamento: UBP Doc.43 Embrapa (~1.000 kg/dia, 1kg gelo/kg peixe) + Manual CCP
  + SIE-TO/ADAPEC + SINAPI obra + PNCP equipamentos (deflar 2021 via IPCA).
- Venda tambaqui: PPM 3940 (R$/kg vivo ao produtor) + Ruraltins Gurupi (2022)
  + CONAB; eviscerado = rendimento Embrapa + NF/carta de intenção local.

## Transversal

- Salários: CAGED/RAIS por município+CBO; pisos via Mediador; CEMPRE por CNAE.
- Deflatores ACEITOS por BNDES/BASA: IPCA (geral/TLP), SINAPI (obras), IPP
  (custos industriais). Séries: SIDRA + BCB/SGS API (Selic 11, 433/432).
- Normas fomento: Res. CONDEL/SUDAM 133/2025 (diretrizes FNO 2026), PRDA 2024-27,
  Programação FNO 2026 (PDF BASA), normas BNDES, MCR/BCB, Pronampe MEMP,
  linhas Fomento TO. Manuais e-FNO internos não são públicos.
- PNDR III: Portaria MIDR 3.934/2025 vigente desde 01/01/2026 — 7 classes
  (Alta Renda; Média/Baixa Renda × Alto/Médio/Baixo Dinamismo). Revogou as 4
  classes antigas. Porto Nacional = Média Renda+Alto Dinamismo. Já coberto no
  código (test_regional_policies.py referencia PNDR III).

## Lacunas → alternativa válida

- CAPEX máquinas agroindustriais/frigoríficas: sem tabela gov → SINAPI obra civil
  + 3 orçamentos formais (código FINAME) vs mediana atas PNCP (rito art.23 L14.133).
- Solar GD turn-key + OPEX desagregado: PNCP mediana 100-300kWp + SINAPI + PDE 2035
  O&M como piso + Orçamento de Conexão Energisa como gate do FNO.
- Custo industrial interno (abate/beneficiamento fino/processamento peixe) e
  insumos específicos (ração extrusada, embalagem vácuo, fármacos aquícolas):
  modelagem bottom-up = coeficientes Embrapa + teto serviços CONAB + ANEEL +
  CAGED + 3 cotações, stress por IPP + milho/soja CONAB.
- Milheto/girassol/alevinos/peixe processado SIE: PAM 5457/PPM 3940 implícito
  anual como piso + paridade milho + fator rendimento Embrapa + carta de intenção.
- TUSD Fio B e frete fracionado: REH Energisa TO + fórmula ANTT como piso +
  sensibilidade sazonal via boletim logístico CONAB.

## Alerta — fontes que PARECEM oficiais e NÃO são

FGV/IBRE (IGP-M/DI, INCC) — privada; FIPE — privada; CEPEA é ESALQ/USP mas
operado via FEALQ (privada) — aceito só como benchmark complementar, nunca como
série oficial; CNA/SENAR, IMEA — privados; DIEESE — sindical privada;
Peixe BR/ABPA/ABIEC/ABIOVE/ABSOLAR — associações privadas; Greener/Scot/Agrolink —
consultorias (ATENÇÃO: a aba Investimentos do painel público PDGD/EPE usa dados
Greener — não replicar como se fosse tabela oficial).
