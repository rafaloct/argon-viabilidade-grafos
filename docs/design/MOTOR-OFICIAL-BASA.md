# Motor de Cálculo Oficial BASA — Engenharia Reversa (VBA + Planilhas Oficiais)

> **Tarefa:** `DTO-RE-1` (Milestone `M168`)
> **Data da extração:** 2026-11-21
> **Escopo:** Mineração estática dos dumps VBA e fórmulas de planilha dos sistemas oficiais do **Banco da Amazônia S.A. (BASA)** em `obsidian-vault/fontes-oficiais/basa-amazonia/reversao/`.
> **Objetivo:** Documentar fórmulas, campos, limiares e módulos VBA de origem para **TIR/VPL/Payback/CET**, **Amortização (PRICE/SAC/SAM/TFC/TLP/Carências FNO)**, **CAPAG**, **Endividamento SCR** e **Regras de Aprovação / Críticas / Alçadas**, servindo de referência normativa para evolução do `FinancialViabilityDAG` (Python + Java 21 Core) do Desenvolve TO sem quebrar o Golden Master.

---

## 1. Inventário das Fontes Oficiais Mineradas

A lógica de cálculo oficial do BASA adota uma **arquitetura híbrida em 3 camadas**: (i) formulários e macros **VBA** que validam entradas, acionam integrações REST/Access e disparam solvers (`GoalSeek`); (ii) **fórmulas Excel e Named Ranges** concentrados nas abas `PRINCIP`, `FORMA_PAGTO`, `CET`, `CAPAG`, `ENDIV.CALC`, `ENDIV_1..20`, `CRÍTICA` e `FLUXO`; e (iii) bancos locais **Access (`.accdb`)** que armazenam cadastros, tabelas de programas e retornos JSON do SCR/Restritivos.

| Sistema Oficial | Dump VBA (Origem) | Workbook `.xlsm` Inspecionado | Papel no Motor BASA |
|---|---|---|---|
| **Amazônia Rural V6** *(Setup 30/06/2026)* | `reversao/vba/amazonia_vba.txt` (81.535 linhas · 192 módulos) | `payload/AmazoniaNew-out/.../1-AmazoniaRural.xlsm` (69 abas · 2.446 Named Ranges) | Motor vigente de **Custeio, Giro Rural, Renovação, TFC/TLP/FAM, SAC em dias úteis, CET (`GoalSeek`), CAPAG 7 anos, SCR 20 anos, Garantias, Críticas (52 checks) e Alçadas** |
| **Proj Rural** *(Projetos de Investimento)* | `reversao/vba/projrural_vba.txt` (44.377 linhas · 109 módulos) | `payload/Proj-out/.../1-ProjRural.xlsm` *(CDFV2 Encrypted — VBA 100% minerado; fórmulas paralelas auditadas via `FCR.xlsm`)* | Motor de **Projetos Rurais de Investimento**: `TIR.frm`, `PLAN_TIR.cls`, `INDICADORES.cls`, `RIA.cls`, `FLUXO.cls`, `Alcada_OpLim.frm` (inadimplência de agência), `Endividamento.frm` e `SCR_DETALHADO.cls` |
| **FCR — Limite de Crédito** *(referência cruzada)* | `reversao/vba/fcr_vba.txt` (32.453 linhas · 79 módulos) | `payload/FCR/FCR.xlsm` (31 abas) | Espelha a arquitetura `ProjRural` com fórmulas abertas: `FLUXO`, `PRINCIP` (amortização rural anual 7 carteiras, Ponto de Nivelamento, Custo/Receita, Serviço da Dívida/Fluxo Bruto ≤ 70%, Redutor de Risco AA–H, Limites RAS) |
| **PRONAF Consolidado** *(referência cruzada)* | `reversao/vba/pronaf_vba.txt` (72.731 linhas · 146 módulos) | `payload/Pronaf/PRONAFs_Consolidados_01.xlsm` (41 abas) | Motor de crédito familiar: `Fluxo` (PMT anual com capitalização), `Crítica` (Custo/Receita ≤ 60%, Serviço Dívida/Fluxo Bruto ≤ 80%, 4 módulos fiscais) e `M_CalculoGarantia.bas` (garantia escalonada 0%/50%/65%/100%) |
| **CheckList Externo V02** *(referência cruzada)* | `reversao/vba/checklist_vba.txt` (13.909 linhas · 63 módulos) | `payload/CheckList/Check_List_ExternoV02.xlsm` (27 abas) | Validação documental, declarações e ROV |

> **Nota metodológica:** Para indicadores de projetos empresariais não-rurais (`TIR ∈ [15%, 35%]`, `VPL`, `Payback`, `PN ∈ [5%, 40%]`), este documento complementa a mineração VBA com o cruzamento da planilha oficial `Planilha_projeto_economico_versao_projetista_agosto_20180.xls` já consolidada em `DTO-KB-1` (`obsidian-vault/Desenvolve TO/conhecimento/05-planilha-projeto-economico-e-roteiros-basa.md`).

---

## 2. TIR, VPL, Payback, CET e Ponto de Nivelamento

### 2.1 Escopo de TIR / VPL / Payback nos Sistemas VBA BASA

A mineração comprova uma separação estrutural importante entre os dois sistemas principais:

1. **`AmazoniaRural V6` (`amazonia_vba.txt`)** — voltado a custeio, giro rural, PRONAF custeio e renovação simplificada: **não calcula TIR, VPL ou Payback econômico de investimento**. Seu motor de taxa interna é o **CET (Custo Efetivo Total)** — matematicamente idêntico a uma **XIRR / TIR em dias corridos (base 365)** — resolvido numericamente por `GoalSeek` em `CET.cls`.
2. **`ProjRural` (`projrural_vba.txt`)** — voltado a projetos rurais de investimento e pecuária: possui a aba dedicada `PLAN_TIR` (`PLAN_TIR.cls`, L5197–L5201), o formulário de parametrização de ativos preexistentes `TIR.frm` (L4830–L4910) acionado por `CRÍTICA.cls::Btn_Tir_Click` (L5016–L5018), e navegação/impressão em `Funcoes_Antigas.bas` (L19499–L19500) e `basCallbacks.bas` (L11481, L11633).

### 2.2 Parametrização da Base de Investimento da TIR Rural (`projrural_vba.txt::TIR.frm`)

No `ProjRural` (e espelhado em `fcr_vba.txt::TIR.frm` L7707–L7764 + `FCR.xlsm::PRINCIP!I1:L8`), o analista escolhe no formulário `TIR.frm` (`UserForm_Initialize`, L4887–L4909) quais ativos **preexistentes** entram no investimento inicial $I_0$ do cálculo da TIR (evitando distorcer a TIR quando o produtor já detém terra ou rebanho):

| Ativo Preexistente | Checkbox (`ControlSource`) | Valor (`ControlSource`) | Fórmula de Inclusão (`FCR.xlsm::PRINCIP`) | Módulo VBA de Origem |
|---|---|---|---|---|
| Terra Nua | `PRINCIP!L3` (`C_TerraNua`) | `PRINCIP!I3` (`T_TerraNua`) | `I3 = IF(L3=FALSE, 0, G3)` | `projrural_vba.txt::TIR.frm` L4875–L4896 |
| Cobertura Vegetal | `PRINCIP!L4` (`C_CoberturaVegetal`) | `PRINCIP!I4` (`T_CoberturaVegetal`) | `I4 = IF(L4=FALSE, 0, G4)` | `projrural_vba.txt::TIR.frm` L4843–L4897 |
| Benfeitorias | `PRINCIP!L5` (`C_Benfeitorias`) | `PRINCIP!I5` (`T_Benfeitorias`) | `I5 = IF(L5=FALSE, 0, G5)` *(valor residual `K5 = G5 * 0.20`)* | `projrural_vba.txt::TIR.frm` L4835–L4898 |
| Máquinas e Equipamentos | `PRINCIP!L6` (`C_Maquinas`) | `PRINCIP!I6` (`T_Maquinas`) | `I6 = IF(L6=FALSE, 0, G6)` | `projrural_vba.txt::TIR.frm` L4851–L4899 |
| Matrizes Existentes | `PRINCIP!L7` (`C_Matrizes`) | `PRINCIP!J10` (`T_Matrizes`) | `J7 = IF(L7=FALSE, 0, SUM(F637*H637, G637*J637))` | `projrural_vba.txt::TIR.frm` L4859–L4900 |
| Reprodutores Existentes | `PRINCIP!L8` (`C_Reprodutores`) | `PRINCIP!J11` (`T_Reprodutores`) | `J8 = IF(L8=FALSE, 0, SUM(F636*H636, G636*J636))` | `projrural_vba.txt::TIR.frm` L4867–L4901 |

### 2.3 Motor de CET / TIR em Dias Corridos (`amazonia_vba.txt::CET.cls` + `1-AmazoniaRural.xlsm::CET`)

Implementa a equação oficial do Banco Central (Res. CMN 3.517/2007 e 4.881/2020) para o Custo Efetivo Total, resolvendo a raiz $\text{CET}_{a.a.}$ onde o VPL das prestações descontadas em dias corridos iguala o valor líquido liberado:

- **Gatilho VBA (`amazonia_vba.txt::CET.cls::Worksheet_Activate`, L25746–L25758):**
  ```vb
  If CET.Range("Cet_TotAmort") > 0 And PRINCIP.Range("DCont") > 0 _
     And PRINCIP.Range("VENC_FINAL") > 0 And PROPOSTA2.Range("Prop_ValorFinanciado") > 0 Then
     If Abs(CET.Range("Cet_RefCalc")) * 10000000 > 1 Then   ' tolerância 1e-7
        ActiveSheet.Range("Cet_RefCalc").GoalSeek Goal:=0, ChangingCell:=ActiveSheet.Range("Cet_Resultado")
     End If
  End If
  ```
- **Equação de VPL / Raiz (`CET!M13`, `M14:M51`, `H55:H70`, `L69`):**
  $$\text{Cet\_RefCalc} = V_{\text{liq}} - \text{ROUND}\!\left(\sum_{t=0}^{N} \frac{H_t}{(1 + \text{CET}_{a.a.})^{d_t / 365}},\; 2\right) = 0$$
  onde:
  - $d_t = \text{Data}_t - \text{DCont}$ (dias corridos desde a contratação, `CET!N14:N50`, base $365$ dias em `CET!H55`);
  - **Tarifa FLAT (`CET!H65`):** `IF(MaiorPz > 12, FLAT_SegParte01, FLAT_PrimParte01) * Prop_ValorFinanciado`, com `FLAT_PrimParte01 = 0,5%` (`PRINCIP!C111`) e `FLAT_SegParte01 = 1,0%` (`PRINCIP!C112`);
  - **Tributos IOF (`CET!H66`):**
    $$\text{IOF} = P \cdot \text{IOF}_{\text{comp}} + \min(\text{VENC\_FINAL} - \text{DCont},\; 365) \cdot \text{IOF}_{\text{normal}} \cdot P$$
    com `IOF_Normal01 = 0,000082` ao dia (`PRINCIP!C109`, PF e PJ) e `IOF_Complementar01 = 0,0095` (`0,95%`, `PRINCIP!C110`);
  - **Valor Líquido Liberado (`CET!H67`):** `ROUND(Prop_ValorFinanciado - Tarifas - Tributos, 2)`;
  - **Taxa Diária de Acumulação (`CET!H60:H62`):** `i_ano = (1 + Analise_Taxa/100)^12 - 1` (para taxa mensal) e `Cet_TaxaDia = (1 + i_ano)^(1/365) - 1`;
  - **CET Mensal Equivalente (`CET!H70`):** `(1 + Cet_Resultado)^(1/12) - 1`.

### 2.4 Ponto de Nivelamento (PN) e Indicadores de Projeto Rural (`FCR.xlsm::PRINCIP` / `ProjRural`)

| Indicador | Fórmula Oficial Extraída | Célula / Named Range | Referência Normativa / Módulo |
|---|---|---|---|
| **Ponto de Nivelamento (Normal)** | $\text{PN}_{\text{norm}} = \dfrac{\text{Custos Fixos}}{\text{Receita Total} - \text{Custos Variáveis}}$ (`IF(OR(Final=2,Final=4,CL63=0), 0, CL63/(DB7-CL64))`) | `PRINCIP!DF31` (`FCR.xlsm`) | `ProjRural` / `FCR` (`CRÍTICA` + `PRINCIP`) |
| **Ponto de Nivelamento (c/ Redução Receita)** | $\text{PN}_{\text{red}} = \dfrac{\text{Custos Fixos}}{\text{Receita Reduzida} - \text{Custos Variáveis}}$ (`CL63/(DC7-CL64)`) | `PRINCIP!DF32` (`FCR.xlsm`) | Estresse padrão de redução de receita (`CRÍTICA!AB10 = 5%`) |
| **Relação Custo / Receita (FCR/ProjRural)** | $\dfrac{\text{Custo Total} - \text{Depreciação} - \text{Item CA57}}{\text{Receita Operacional}}$ (`(CP8-CA51-CA57)/CP7`) | `PRINCIP!DF14:DO14` → `CRÍTICA!H20:Q20` | Parâmetro de referência **`± 50%`** |
| **Relação Custo / Receita (PRONAF)** | $\text{ROUND}(\text{Custos} / \text{Receitas}, 2)$ (`Fluxo!F8 / Fluxo!F7`) | `Crítica!F19:I19` (`PRONAFs_Consolidados_01.xlsm`) | Parâmetro de referência **`≤ 60%`** |
| **Relação Reembolso / Financiamento** | `IF(CP35 = CP37, "100%")`, com `CP35 = Financiamento + Juros Capitalizados` | `PRINCIP!DF29:DG29` (`FCR.xlsm`), `Crítica!F22` (`PRONAF`) | Invariante contábil obrigatória **`= 100%`** (`"OK"` vs `"ALGO ESTÁ ERRADO"`) |
| **TIR / Payback / RBC (Não-Rural)** | Faixa de auditoria `Check_up`: `TIR ∈ [15%, 35%]`, `PN ∈ [5%, 40%]`, `Rédito/Receita ≥ 10%` | `Planilha_projeto_economico_2018.xls::Check_up` | Consolidado em `DTO-KB-1` (nota `05`) |

---

## 3. Motor de Amortização (PRICE, SAC, SAM, TFC/TLP/FAM e Carências FNO)

Os sistemas oficiais BASA implementam **3 motores distintos de amortização**, conforme o contexto da dívida:

### 3.1 Motor 1 — Operação Solicitada com TFC / TLP / FAM e SAC em Dias Úteis (`1-AmazoniaRural.xlsm::FORMA_PAGTO`)

Acionado por `amazonia_vba.txt::FORMA_PAGTO.cls` (L3494–L3518), `PROPOSTA2.cls` (`ChamarJurosNegociados` L24996, `AtualizaPrazosDefault` L25244, `AlteracoesPrazos` L25292) e `APRESENTACAO.frm` (L3235–L3239).

#### A) Formação da Taxa de Juros FNO (TFC) e BNDES (TLP)

- **TFC — Recursos FNO (`Rec = 1`, `FORMA_PAGTO!A18`, `FAM!G3`, `PRINCIP!C614:D617`, `PRINCIP!R529:U534`):**
  $$\text{TFC} = \left(\text{FAM} \times \left[1 + (\text{BA} \times \text{CDR} \times \text{FP} \times J_{\text{TLP-pré}})\right]^{\text{DU}/252}\right) - 1$$
  - **Fator de Atualização Monetária (`FAM!G3`):**
    $$\text{FAM} = \text{ROUND}\!\left(\left(1 + \frac{\pi_{m-1}}{100}\right)^{\text{ndus}/\text{ndms}},\; 6\right)$$
    onde $\pi_{m-1}$ é o IPCA do mês anterior (`FAM!E3`), `ndus` são os dias úteis decorridos (`FAM!C3`) e `ndms` os dias úteis do mês (`FAM!D3`), usando `IPCA_PROJECAO` para os próximos 12 meses.
  - **Componente Prefixado da TFC por Porte/Finalidade (`PRINCIP!C614:D617`):**
    - Investimento até R$ 90M (`Mini` a `Médio I`): `TFC_PRE_INV_ATE90 = ROUNDUP(TFC_PRE_MES_REF * 1.0, 6)`
    - Investimento acima de R$ 90M (`Grande`): `TFC_PRE_INV_ACIMA90 = ROUNDUP(TFC_PRE_MES_REF * 1.3, 6)`
    - Giro até R$ 90M: multiplicador `1.5` (`D616`)
    - Giro acima de R$ 90M: multiplicador `1.8` (`D617`)
  - **Bônus de Adimplência (`BA = 15%`, fator `0.85`):** aplicado diretamente em `PRINCIP!S529`, `U529`, `S534`, `U534`:
    $$\text{TFC\_PRE}_{\text{c/bônus}} = \text{ROUND}(0{,}85 \times \text{TFC\_PRE}_{\text{s/bônus}},\; 6)$$

- **TLP — Recursos BNDES (`Rec = 2`, `FORMA_PAGTO!A18`, `PRINCIP!C545:F553`):**
  $$\text{TLP} = (1+\text{ipca}_2)^{\text{ndup}/\text{ndmp}} \cdot (1+\text{ipca}_1)^{\text{ndus}/\text{ndms}} \cdot (1+J)^{(\text{ndup}+\text{ndus})/252} - 1$$
  - **Taxa Final BNDES (`PRINCIP!C548:D548`):**
    $$i_{\text{final}} = \left[(1 + \text{IPCA}_{\text{tend}}/100)(1 + \text{TLP\_PRE}/100)(1 + \text{Spread}_{\text{total}}/100) - 1\right] \times 100$$
  - **Composição multiplicativa de Spreads (`PRINCIP!F551:F553`):**
    $$\text{Spread}_{\text{total}} = \left[(1 + s_{\text{banco}}/100)(1 + s_{\text{BNDES}}/100) - 1\right] \times 100$$
    Valores embutidos: `Spread_Banco = 8,0%` (`PRINCIP!C203`, `D551:D553`), `Spread_BNDES = 1,5%` (`E551:E552`, `Spread_Total = 9,62%`); para `BK Ônibus e Caminhões` fora de MPE: `Spread_BNDES = 2,33%` (`Spread_Total = 10,5164%`, `E553:F553`).

#### B) Conversão de Taxas e Cronograma SAC por Dias Úteis (`FORMA_PAGTO!F15:M...`)

| Variável | Fórmula (`1-AmazoniaRural.xlsm::FORMA_PAGTO`) | Observação |
|---|---|---|
| Taxa Anual (s/ e c/ bônus) | `H15 = Analise_Taxa/100` · `F15 = Analise_Taxa_Bonus/100` | `PRINCIP!C197:C198` |
| Taxa Mensal Equivalente | `H16 = (1 + H15)^(1/12) - 1` · `F16 = (1 + F15)^(1/12) - 1` | Composta exponencial |
| Taxa por Dia Útil (Base 252) | `H17 = (1 + H15)^(1/252) - 1` · `F17 = (1 + F15)^(1/252) - 1` | Usada no fluxo real |
| Período `t = 0` (Pro-rata até 1º venc.) | `DU_0 = NETWORKDAYS(DCont, B24-1)` · `J_0 = ((1+i_du)^DU_0)*P - P` · `Saldo_0 = P + J_0` | Juros pro-rata **capitalizados** em `I24` |
| Dias Úteis do Período `t ≥ 1` | `C_t = NETWORKDAYS(B_{t-1}, B_t)` (`B_t = EDATE(B_{t-1}, 1)`) | Calendário útil (`FERIADOS.cls`) |
| Juros Calculados `D_t` | `D_t = ((1 + i_du)^DU_t) * Saldo_{t-1} - Saldo_{t-1}` *(+ `M_{t-1}` em `t=1`)* | Sem bônus |
| Bônus de Adimplência `E_t` | `E_t = D_t - (((1 + i_du_bonus)^DU_t) * Saldo_{t-1} - Saldo_{t-1})` | Economia de juros por pontualidade |
| Amortização de Principal `F_t` (**SAC**) | `IF(OR(t <= Carencia, t > PrazoTotal), 0, Saldo_{t-1} / (PrazoTotal - (t-1)))` | Principal `= 0` durante carência; constante sobre saldo remanescente após carência |
| Juros Pagos `G_t` | `G_t = D_t` | **Juros pagos mensalmente durante a carência** |
| Prestação Total `H_t` e Saldo `I_t` | `H_t = F_t + G_t` · `I_t = I_{t-1} + D_t - H_t` | Alimenta `CAPAG!D16:J16` (juros anuais) e `CAPAG!D29:J29` (principal anual) |

---

### 3.2 Motor 2 — Simulador 3-Sistemas (PRICE, SAC, SAM) para Contratos Existentes (`ENDIV_1..20`)

Compartilhado por `amazonia_vba.txt::ENDIVIDAMENTO.frm` (L31648–L31715, L32911–L32921) e `projrural_vba.txt::Endividamento.frm` (L13341–L15295), calculado nas 20 abas espelhadas `ENDIV_1` a `ENDIV_20` de `1-AmazoniaRural.xlsm`.

#### Parâmetros de Entrada por Contrato `k ∈ {1..20}` (`ENDIV_k!M1:M13`)

- **Sistema (`$M$1`):** `1 = PRICE` (Sistema Francês), `2 = SAC` (Sistema de Amortização Constante / Hamburguês), `3 = SAM` (Sistema de Amortização Mista).
- **Prazo Total (`$M$2`/`$M$8`):** `PzOp{k}` (em períodos); **Carência (`$M$5`):** `PzCar{k}`.
- **Regra de consistência VBA (`ENDIVIDAMENTO.frm::CorrigeErrosPreenchimento`, L32911–L32921; `projrural_vba.txt::Endividamento.frm`, L15260–L15270):**
  ```vb
  If Range("PzCar" & Counter).value > 0 Then
      If Range("PzOp" & Counter).value <= Range("PzCar" & Counter).value Then
          Range("PzOp" & Counter).value = Range("PzCar" & Counter).value + 1
      End If
  End If
  ```
- **Exigência de Juros na Carência (`$M$6`):** `JurCar_{k} / 100 ∈ [0, 1]` (fração dos juros paga na carência; o complemento `1 - $M$6` é **capitalizado** no saldo devedor!).
- **Conversão de Periodicidade da Taxa (`ENDIV_1!Z2:AC6`):**

| Código (`$M$7`) | Periodicidade (`TipoTx_k`) | Conversão para Taxa Mensal (`$M$11`) | Taxa Anual Equivalente (`$M$13`) |
|---|---|---|---|
| `1` | Mensal | $i_m = i_{\text{inf}}$ | $(1+i_m)^{12}-1$ |
| `2` | Bimestral | $i_m = (1+i_{\text{inf}})^{1/2}-1$ | $(1+i_m)^{12}-1$ |
| `3` | Trimestral | $i_m = (1+i_{\text{inf}})^{1/3}-1$ | $(1+i_m)^{12}-1$ |
| `4` | Semestral | $i_m = (1+i_{\text{inf}})^{1/6}-1$ | $(1+i_m)^{12}-1$ |
| `5` | Anual | $i_m = (1+i_{\text{inf}})^{1/12}-1$ | $(1+i_m)^{12}-1$ |

#### Fórmulas Exatas dos 3 Sistemas (`ENDIV_1!K19:X25`)

Sejam $n = \text{M8}$ (prazo total), $c = \text{M5}$ (carência), $i = \text{M11}$ (taxa mensal), $\alpha = \text{M6} \in [0,1]$ (fração de juros paga na carência) e $S_{\text{car}}$ o saldo devedor no período $t = c$ (obtido via `VLOOKUP($M$5, J21:N121, 2, FALSE)`):

1. **PRICE (`$M$1 = 1`, colunas `K:N`):**
   - Prestação fixa após carência (`N19`):
     $$\text{PMT}_{\text{PRICE}} = \text{PMT}(i,\; n - c,\; -S_{\text{car}})$$
   - Para cada mês $t = 1 \dots n$:
     - Juros pagos (`M_t`): $J_t = S_{t-1} \cdot i \cdot \begin{cases} \alpha & t \le c \\ 1 & t > c \end{cases}$
     - Prestação (`N_t`): $P_t = \begin{cases} J_t & t \le c \\ \text{PMT}_{\text{PRICE}} & t > c \end{cases}$
     - Amortização (`L_t`): $A_t = \begin{cases} 0 & t \le c \\ P_t - J_t & t > c \end{cases}$
     - Saldo Devedor (`K_t`): $S_t = S_{t-1} - A_t + S_{t-1} \cdot i \cdot (1 - \alpha)$ *(capitaliza juros não pagos na carência)*

2. **SAC (`$M$1 = 2`, colunas `P:S`):**
   - Amortização constante (`S19`):
     $$A_{\text{SAC}} = \frac{S_{\text{car}}}{n - c}$$
   - Para cada mês $t = 1 \dots n$:
     - Amortização (`Q_t`): $0$ se $t \le c$, senão $A_{\text{SAC}}$;
     - Juros (`R_t`): $S_{t-1} \cdot i \cdot \text{IF}(t-1 \le c,\; \alpha,\; 1)$;
     - Prestação (`S_t`): $Q_t + R_t$; Saldo (`P_t`): $S_{t-1} - Q_t$.

3. **SAM — Sistema de Amortização Mista (`$M$1 = 3`, colunas `U:X`):**
   - Média aritmética exata de PRICE e SAC em todas as colunas:
     $$S_t^{\text{SAM}} = \frac{S_t^{\text{PRICE}} + S_t^{\text{SAC}}}{2},\quad A_t^{\text{SAM}} = \frac{A_t^{\text{PRICE}} + A_t^{\text{SAC}}}{2},\quad J_t^{\text{SAM}} = \frac{J_t^{\text{PRICE}} + J_t^{\text{SAC}}}{2},\quad P_t^{\text{SAM}} = \frac{P_t^{\text{PRICE}} + P_t^{\text{SAC}}}{2}$$

4. **Consolidação Anual (`ENDIV_1!Z22:AD...`):** soma janelas de 12 meses (`SUM(INDIRECT("C"&AA&":C"&AA+11))`) para Principal (`AB`), Juros (`AC`) e Total (`AD`), alimentando `ENDIV.CALC`.

---

### 3.3 Motor 3 — Amortização Rural Anual por Carteira com Capitalização na Carência (`FCR.xlsm` / `ProjRural` / `PRONAF`)

Nos projetos rurais de investimento (`FCR.xlsm::PRINCIP!CN57:CR120` e `PRONAFs_Consolidados_01.xlsm::Fluxo!F21:Y57`), cada finalidade tem prazo total, carência e taxa própria:

- **7 Carteiras no FCR / ProjRural (`PRINCIP!CN57:CN120`):** (1) Retenção de Cria (Custeio), (2) Máquinas Isoladas (até 10a; carência até 3a), (3) Recria e Engorda, (4) Engorda, (5) Custeio Pecuário (até 2a; carência até 1a), (6) Custeio Agrícola (até 2a; carência até 1a), (7) Reprodutores e Matrizes (até 10a; carência até 2a).
- **Dinâmica anual de capitalização e prestação (PRICE anual):**
  - **Saldo devedor capitalizado (`CP73:CQ79`):** $S_t = S_{t-1} + J^{\text{cap}}_{t-1} + \text{Liberação}_t - \text{Amort}_{t-1}$;
  - **Juros calculados (`CP81:CQ87`):** $J_t = S_t \cdot (i_a / 100)$;
  - **Separação carência (`CP98:CP112`):** se $\text{ano} \le \text{carência}$, $J_t$ entra em **Juros Capitalizados** (`CP106:CP112`) e `Juros Cobrados = 0`; se $\text{ano} > \text{carência}$, $J_t$ entra em **Juros Cobrados** (`CP98:CP104`) e `Juros Capitalizados = 0`;
  - **Prestação PRICE (`CP65:CQ71`, `PRONAF::Fluxo!F55:Y57`):**
    $$P_t = \text{IF}\!\left(\text{carência} < t,\; \text{PMT}\!\left(\frac{i_a}{100},\; n_{\text{amort}},\; -\!\left(\sum \text{Liberações} + \sum J^{\text{cap}}\right)\right),\; J^{\text{cobrado}}_t\right)$$
  - **Amortização (`CP114:CP120`):** $A_t = P_t - J_t$ após a carência;
  - **Periodicidades de reembolso (`PRONAF::Fluxo!E42`):** `1 = Bimestral`, `2 = Trimestral`, `3 = Quadrimestral`, `4 = Semestral`, `5 = Anual` (espelhado em `projrural_vba.txt::TransferirDadosAnalise.bas` L9394 `EndCel = "Amortiz"`).

---

## 4. CAPAG — Capacidade de Pagamento e Fluxo de Caixa

O BASA mantém **duas formulações complementares de CAPAG**: uma empresarial/rural simplificada de 7 anos no `AmazoniaRural V6`, e o Fluxo de Caixa Rural de 10 anos no `ProjRural` / `FCR` / `PRONAF`.

### 4.1 CAPAG 7 Anos — Amazônia Rural V6 (`1-AmazoniaRural.xlsm::CAPAG`, `CAPAG.cls` L593–L625)

A aba `CAPAG` projeta **7 anos** (`colunas D..J`) adaptando dinamicamente as origens segundo `PRINCIP!ConfigMenus` (`MEDIAGRANDE`, `MEI`, `MPE`):

| Linha (`CAPAG`) | Rubrica (`MEDIAGRANDE`) | Fórmula Exata (`Ano I`, col. `D`) | Adaptação `MEI` / `MPE` |
|---|---|---|---|
| `R13` | `01. (+) RECEITAS` | `ABS(DRE_ROB) + ABS(DRE!S29) + ABS(DRE!S25) - ABS(DRE!S13) - ABS(DRE!S14)` | `MEI_RECEITAS` / `MPE_RECEITAS` |
| `R14` | `02. (-) CUSTOS` | `ABS(DRE!S17 + DRE!S30 + DRE!S21 + DRE!S22)` | `MEI_CUSTOS` / `MPE_CUSTOS` |
| `R15` | `03. (=) LUCRO BRUTO` | `D13 - D14` | Idem |
| `R16` | `04. (-) ENCARGOS DO FINANC. SOLICITADO` | `FORMA_PAGTO!G37` *(Ano II `G50`, III `G63`, IV `G76`, V `D89`, VI `D102`, VII `D115`)* | Idem |
| `R17` | `05. (-) DESP. FINANC. (EMPRÉST. EXISTENTES)` | `ENDIV.CALC!CW59 + Max_Juros_Rot` | Idem (`CX59..DC59`) |
| `R18` | `06. (-) DESPESAS ADMINISTRATIVAS` | `ABS(SUM(DRE!S20, DRE!S19))` | `0` |
| `R19` | `07. (-) DESP. TRIBUTÁRIAS / DEVOLUÇÕES` | `ABS(SUM(DRE!S15))` | `0` |
| `R20` | `08. (=) LUCRO ANTES DO IR (LAIR)` | `D15 - D16 - D17 - D18 - D19` | Idem |
| `R21–R22` | `09. (-) IR / CSLL` | Alíquota efetiva `ABS(SUM(DRE!S32:S33)/LANTESIR) * D20` | `MEI_DAS` / `MPE_IMPOSTOS` |
| `R23` | `10. (=) LUCRO LÍQUIDO` | `D20 - D22` | Idem |
| `R24` | `11. (-) DIVIDENDOS / GRATIFICAÇÕES` | `ABS(DRE!S34)` | `0` |
| `R25` | `12. (=) SALDO DISPONÍVEL` | `D23 - D24` | Idem |
| `R26` | `13. (+) DEPRECIAÇÃO` | `ABS(DRE!S21)` | `0` |
| `R27` | `(+) Aporte / Ajustes` | `0` | `0` |
| `R28` | **`14. (=) DISPONIBILIDADE BRUTA`** | `D25 + D26 + D27` | Idem |
| `R29` | `15. (-) AMORTIZ. ATUAL FINANC. BASA` | `FORMA_PAGTO!F37` *(Ano II `F50` … VII `F115`)* | Idem |
| `R30` | `16. (-) OUTRAS AMORTIZAÇÕES (SCR - INV.)` | `IFERROR(ENDIV.CALC!CW58 + ENDIV.CALC!CW60 * MULT_INV, 0)` | Idem |
| `R31` | **`17. (=) DISPONIBILIDADE LÍQUIDA`** | `D28 - D29 - D30` | Idem |
| `R32` | **`18. (=) AMORTIZAÇÕES / DISPON. BRUTA`** | **`IF(D28=0, "", (D29 + D30) / D28)`** | **Alimentado em `CRÍTICA!Q10:V10`** |

> **Detalhe crítico descoberto na reversão (`ENDIV.CALC!CW67:CW69`):** `Max_Juros_Rot` é o pico de juros de rotativos nos primeiros anos do contrato, e `MULT_INV = IF((Max_Juros_Rot_Bal / Max_Juros_Rot) > 1, (Max_Juros_Rot_Bal / Max_Juros_Rot) - 1, 0)`. Ou seja, se o custo financeiro de rotativos registrado no último balanço superar o estimado no SCR atual, o excedente proporcional do principal rotativo (`CW60 * MULT_INV`) **é reclassificado como amortização exigível na CAPAG (`CAPAG!D30`)**, impedindo subestimação de dívida de curto prazo!

### 4.2 Fluxo de Caixa Rural e CAPAG 10 Anos (`FCR.xlsm` / `ProjRural` / `PRONAF`)

Extraído de `FCR.xlsm::FLUXO` + `PRINCIP!CN7:DF28` e `projrural_vba.txt::CRÍTICA.cls` (L5019–L5029 — oculta `Critica_ExibeCapag` somente se `Final_Tipo = "CUS"`):

1. **Cascata do Fluxo Rural (`PRINCIP!CN7:CP22`):**
   - `01. (+) Receita Operacional` (`BN46`)
   - `02. (-) Custos` (`CA62`)
   - `03. (=) Lucro Operacional` (`CP9 = CP7 - CP8`)
   - `04. (-) Encargos Financeiros — Limite Total` (`CP10`)
   - `05. (-) Encargos Financeiros — Outras Operações SCR` (`CP11 = ENDIV.CALC!DQ57 + DQ59`)
   - `06. (=) Lucro Tributável` (`CP12 = CP9 - CP10 - CP11`)
   - `07. (-) Imposto de Renda` (`CP13 = IF(B11=1, 0, IF(CP12>0, CP12 * aliquota_IR/100, 0))`, alíquota padrão `25%` em `INDICADORES!F5`)
   - `08. (=) Lucro Líquido` (`CP14 = CP12 - CP13`)
   - `09. (+) Depreciação` (`CP15 = CA22`)
   - `10. (+) Reinversão de Lucro do Ano Anterior` (`CP16 = IF(CO20>0, CO20 * %reinv/100, 0)`)
   - `11. (=) Disponibilidade Bruta` (`CP17 = CP14 + CP15 + CP16`)
   - `12. (-) Amortizações Limite Investimento` (`CP18 = CP115 + CP120`)
   - `13. (-) Amortizações Outras Operações SCR` (`CP19 = ENDIV.CALC!DQ56`)
   - `14. (=) Resultado Líquido` (`CP20 = CP17 - CP18 - CP19`)
   - `15. (-) Reinversão de Lucro` (`CP21`) → `16. (=) Disponibilidade Líquida` (`CP22`).

2. **Indicador Oficial de Comprometimento Rural (`PRINCIP!DF15`, `CRÍTICA!H21:Q21`, `CRÍTICA!AB13`):**
   $$\text{Comprometimento}_{\text{Rural}, t} = \frac{\text{Serviço da Dívida Total}_t}{\text{Lucro Operacional}_t + \text{Depreciação}_t + \text{Reinversão}_t} = \frac{\text{CP10}+\text{CP11}+\text{CP18}+\text{CP19}}{\text{CP9}+\text{CP15}+\text{CP16}}$$
   - **Trava de aprovação FCR / ProjRural (`CRÍTICA!AB13`):** `AND(MAX(H21:Q21) <= 70%, MIN(H21:Q21) >= 0)` → fora disso dispara `"Comprometimento do Lucro Operacional Acima do Permitido."` (`CRÍTICA!X16`). Note que `70%` equivale a um **DSCR/ICSD mínimo de `1 / 0,70 = 1,4286×`**!
   - **Trava de aprovação PRONAF (`PRONAFs_Consolidados_01.xlsm::Crítica!F20`):** `Serviço da Dívida / Fluxo Bruto ≤ 80%` (equivalente a **DSCR ≥ `1,25×`**), com **Reinversão de Lucro ≤ 60%** em no máximo **2 anos** (`CRÍTICA!AB11 = COUNTIF(>60)`, `AB12 = COUNTIF(>0)`, erro se `AB12 > 2` ou `AB11 > 0`).

---

## 5. Endividamento SCR (Bacen) e Integração Restritiva

### 5.1 Arquitetura da API Interna BASA de Restritivos e SCR

Extraída de `amazonia_vba.txt::M_IntegraçãoRestritiva.bas` (L56788–L58597) e espelhada em `projrural_vba.txt::M_IntegraçãoRestritiva.bas` (L33739–L34800) e `fcr_vba.txt::M_IntegraçãoRestritiva.bas` (L24230–L25291):

- **Autenticação OAuth2 (RHSSO/Keycloak):** `https://sso-basa.prd.bancoamazonia.sa/auth/realms/basa-realm/protocol/openid-connect/token` (`L56800`).
- **Gateway API Restritivos (`codSistema = 8`):** `https://api-restritivos.prd.bancoamazonia.sa/api/v1/` (`L56807`).
- **Endpoints e Rotinas VBA:**
  1. `configuracao/scr` → `M_DataBaseSCR` (L57020): obtém a `dataBase` vigente do Bacen.
  2. `scr/{cpf_cnpj}/periodo?dataBase=...` → `M_SCR_EmLote` (L57033): baixa a **série histórica dos últimos 13 meses** para `SCR_DETALHADO`.
  3. `scr/{cpf_cnpj}?tipoConsultaScr=TOTAL&dataBase=...` → `M_SCR_DoMes` (L57054): baixa posição detalhada da data-base atual.
  4. `M_Restritivo_Consolidado` (`PARTICIPANTES.bas` L18757–L18761, `M_IntegraçãoRestritiva.bas` L57090): consulta unificada **CADIN**, **CIOB**, **SERASA** e **SCR**.
  5. **Tabelas de índices de desconsideração (`ControleDeVersoes.bas` L1583–L1585):** `InidcesSCR.txt`, `IndicesSCR_Considera.txt` e `IndicesSCR_ConsideraDobro.txt` (definem quais modalidades SCR são consideradas, desconsideradas como rotativo ou dobradas no cálculo de exposição).

### 5.2 Estrutura de Gravação e Regra de Restrição SCR (`M_Salvar_SCR` & `M_ProcessarSCR_GravarParticipantes`)

Em `amazonia_vba.txt::M_IntegraçãoRestritiva.bas` (L57101–L57328):
- **Tabela `BD_SCR_CONSOLIDADO` (L57158–L57170):** `Cpf_Cnpj_Cliente`, `DataBase` (`mm/yyyy`), `percDocProcessados`, `percVolProcessado`, `qtdInstituicoes`, `qtdOperacoes`, `qtdOperacoesSubJudice`, `responsabilidadeTotalSubJudice`.
- **Tabela `BD_SCR` (L57176–L57230):** para cada item em `SCR_Dados("operacoes")`, grava `codigoModalidade` (fallback `1399` se sem dados), `descricaoDominio`, `descricaoSubDominio`, `variacaoCambial`, e mapeia dinamicamente cada par `vencimentos[codigoVencimento] → valorVencimento` (faixas Bacen de vencimento: 30d, 60d, 90d, 180d, 360d, 720d, 1080d, 1440d, 1800d, 5400d, vencidos e prejuízo).
- **Regra booleana de Restrição SCR (`M_ProcessarSCR_GravarParticipantes`, L57287–L57307):**
  ```vb
  If (vlr_Prejuizo + vlr_Vencido) > 0 Then
      SCR_SN = "Sim"   ' grava CAD_SCR = "Sim" e CAD_SCR_DATA = Date -> aciona restrição
  Else
      SCR_SN = "Não"
  End If
  ```
- **Saldos internos BASA (`amazonia_vba.txt::M_consultarSaldoOPeracoes.bas`, L66498–L66594; `projrural_vba.txt::Integração02.bas`, L33155–L33180):** extrai `numeroContrato`, `SaldoContrato`, `saldoVencido`, `dataContratacao`, `vencimentoFinal`, `prazo = DateDiff("m", ...)`, `fase_01 ∈ {"Carência", "Amortização"}`, `quantidadeParcelasPagas` e `fonte`.

### 5.3 Motor de Projeção e Reconciliação SCR em 20 Anos (`1-AmazoniaRural.xlsm::ENDIV.CALC`)

A aba `ENDIV.CALC` (acionada por `ENDIVIDAMENTO.frm` L32840–L32973) consolida o endividamento de todos os participantes marcados com `BD_PARTICIPANTES!AV = "SIM"` (titulares principal e secundário — avalistas não entram no endividamento automático, cf. `PRINCIP!D846:D848`):

1. **Duas Metodologias (`Metod_Analise = ENDIV.CALC!CV24`):**
   - `Metod_Analise = 1` (**Manual por Contratos**): usa diretamente a soma dos 20 simuladores `ENDIV_1..20` (`CW51:CW54`).
   - `Metod_Analise = 2` (**Automática SCR + Contratos Internos — padrão**): soma o SCR líquido de operações desconsideradas com contratos internos não capturados ou ajustados (`CW58 = CW42 + SUMIF(Z7:Z26, "NÃOSIM", AT7:AT26)`).
2. **Desdobramento das faixas longas do SCR (`ENDIV.CALC!DB28:DF31`):**
   - Anos `1..5` (`CW..DA`): lidos diretamente das faixas anuais do SCR (`BD_PARTICIPANTES!AX..BB` sem juros e `BG..BK` com juros).
   - Anos `6..10` (`DB..DF`) e `11+`: o saldo agregado da faixa longa (`DB5`) é rateado em parcelas uniformes de tamanho `Valor_Max_Parc` (`CX22`), com resto proporcional `MOD(CX21, CX20-1)` no último ano da faixa, garantindo integridade exata (`SUM(DB29:DF29) = DK5` em `CX24`).
3. **Separação Investimento vs Rotativo / Custeio (`ENDIV.CALC!CV34:CV43, CV81:CV86`):**
   - `SCR_Principal_Exceto_Giro = MAX(0, SCR_Total_SemJuros - Giro_Interno_Principal)` (`CW36`)
   - `SCR_Juros_Exceto_Giro = MAX(0, SCR_Total_ComJuros - SCR_Total_SemJuros - Giro_Interno_Juros)` (`CW37`)
   - `SCR_Principal_Analise = MAX(0, SCR_Principal_Exceto_Giro - Op_Desconsideradas_Principal)` (`CW42`)
   - **Travas de integridade (`ENDIV.CALC!CW87:CW88`):**
     - `CW87`: `CW85 + CW83 = CW77 + CW75` (verifica se o endividamento interno FNO fecha sem distorção);
     - `CW88`: `CW83 <= CW58` (impede que ajuste manual reduza o endividamento abaixo do SCR rural).
4. **Análise Comportamental de 13 Meses (`SCR_DETALHADO.cls` L3336–L3478, `SCR_DETALHADO_BASE1..3`):** apresenta evolução mensal de `A Vencer`, `Coobrigações` e `Vencido e Prejuízo`, mais abertura por modalidade (`Empréstimos`, `Limite`, `Outros créditos`, `cartão de crédito`, `cheque especial`, `Limite contratado e não utilizado`).

---

## 6. Regras de Aprovação, Críticas, Garantias, Risco, Porte e Alçadas

### 6.1 Catálogo Oficial de Travas de Crítica (`1-AmazoniaRural.xlsm::PRINCIP!C629:C681` = `MSG_ALERTA_ANALISE`)

Todas as mensagens de impedimento/alerta da aba `CRÍTICA!B31` são concatenadas em `PRINCIP!C681` a partir das 52 linhas `C629:C680`. Abaixo estão todas as regras de negócio executáveis extraídas diretamente das fórmulas:

| # (`PRINCIP`) | Regra / Trava | Fórmula / Condição de Bloqueio | Mensagem / Efeito |
|---|---|---|---|
| `01` (`C629`) | **Margem mínima da atividade** | `ROUND(Prop_ValorFinanciado / Prop_TotalReceita, 2) > 0.95` (exceto `GIRO_RURAL`) | `"ATIVIDADE SEM MARGEM MÍNIMA DE LUCRO ESTIMADO."` |
| `02` (`C630`) | **Cobertura mínima de garantias** | `Critica_GarInicial < Analise_GarInicial` **OU** `Critica_GarFinal < Analise_GarFinal` | `"APRESENTAR OUTRAS GARANTIAS - VALORES MÍNIMOS INICIAL=X% FINAL=Y%"` |
| `03` (`C631`) | **Elegibilidade PRONAMP / Versão homologada** | `Program<>4 AND PRONAMP_contrato_safra_FV AND Rec_Desc<>"FNO" AND Recursos_Controlados AND Cat="CUS"` ou `versao_HomologadaFV=FALSE` | Bloqueio por NC 474 (RO-PRONAMP) ou planilha não homologada |
| `04` (`C632`) | **Contrapartida mínima de Recursos Próprios** | `ExigeRecProp=TRUE AND Orça_LimPartMin > Orça_LimPartUtilizado` | `"LIMITE DE PARTICIPAÇÃO INFERIOR AO MÍNIMO PERMITIDO PARA O PORTE DO CLIENTE."` |
| `05` (`C633`) | **Prazo e Taxa obrigatórios** | `MaiorPz = 0` ou `(Prop_Taxa <= 0 AND ConfigMenus <> "GIRO_RURAL")` | `"SEM PRAZO INFORMADO"` / `"TAXA NÃO INFORMADA"` |
| `06` (`C634`) | **Análise Socioambiental obrigatória** | `ConfigMenus<>"GIRO_RURAL" AND Dispensa<>"S" AND LEN(Prop_Terras) <> 11` | `"NÚMERO DA ANÁLISE SÓCIO AMBIENTAL É OBRIGATÓRIO."` |
| `07` (`C635`) | **Instrumento de Formalização (`CCB` vs `CCR`) e Prazo Cartorário** | (a) `tipo_cedula="CCR"` com `Total_Garantias_Alienacao > 0` → exige **`CCB`**; (b) `OperLCGA_SN="SIM"` → exige **`CCB`**; (c) Giro parcelado sem garantia: `(DCont + 10) > OPER_dt_vencimento` (prazo mínimo 10 dias) | Bloqueia formalização em instrumento incompatível ou sem janela operacional |
| `09`/`25` (`C637`, `C653`) | **Teto de Risco de Crédito** | **`PIOR_RISCO > 4`** (pior que rating **`C`**, i.e., `D, E, F, G, H`) ou titular/avalista sem risco calculado | `"PARTICIPANTE POSSUI RISCO MAIOR QUE C."` |
| `10` (`C638`) | **Prazos acima do normativo** | `Pz_Total > Pz_Defaut` **OU** `Pz_Carencia > Pz_Car_Defaut` | `"PRAZOS PROPOSTOS ESTÃO MAIORES QUE O PERMITIDO."` |
| `11` (`C639`) | **Inadimplência interna** | `QTD_OP_VENCIDAS <> 0` | `"CLIENTE COM OPERAÇÕES VENCIDAS"` |
| `16` (`C644`) | **Área financiada × CAR × Glebas × Lotação** | (a) `AreaUsada > AreaTotalImoveis`; (b) `AreaUsada > AreaUsoTotalCAR`; (c) variação área financiada × glebas **`> 10%`** (`GrebaEnquadPROD=FALSE`); (d) rebanho incompatível com área necessária; (e) `TxLot` fora `[DE, ATE]` do sistema produtivo | Bloqueia divergência fundiária/zootécnica (validada também em `Frm_ValidaGreba.frm`) |
| `17` (`C645`) | **Variação Orçamentária vs Referência BDAgro** | `Prop_VarOrcaAgr{1..3} < 0.70` **OU** `> 1.15` (`-30%` a `+15%`); idem `Prop_VarOrcaPec1` | `"VARIAÇÃO ORÇAMENTÁRIA ACIMA DO PERMITIDO PARA SISTEMA..."` |
| `18` (`C646`) | **Renovação Simplificada, PROAGRO e Alçada** | (a) `Prop_TotalOrcamento > valor_total_Renovacao` (ou `> 80%` no mix de recursos `D646`); (b) `ALCADA_REL <> ALCADA_SUGESTAO` (para FNO); (c) `ALCADA_REL <> "AUTOMÁTICA"` em súmula aprovada; (d) `Regional` ou `Segmento` vazio | Impede renovação simplificada acima do teto anterior ou erro de alçada |
| `19` (`C647`) | **Restritivos na Data de Hoje** | (a) `INDICADOR_RESTRICAO=TRUE` sem `Analise_TratamentoRestricao="ATENDIDO"`; (b) **`HOJE > data_consulta_mais_antiga`** (também bloqueado em `Frm_GerarProposta.frm` L28856) | Obriga reconsulta SERASA/CADIN/CIOB/SCR no próprio dia da geração |
| `20` (`C648`) | **Penhor obrigatório dos bens financiados** | `CON_CUSTEIO` ou (`CUST_PRONAF` com `ValorFin + SaldoSer > R$ 30.000`) nas finalidades `2,4,5,7` se `GaPi < ValorFin_Liq` *(salvo dispensa PRONAF risco ≤ C + seguro prestamista + exp. > 2 anos)* | `"É OBRIGATÓRIO A VINCULAÇÃO DE PENHOR DOS BENS FINANCIADOS."` |
| `23` (`C651`) | **Teto Custeio Pecuário** | `ValorFin_Liq > Prop_LimiteCusteioPecuario` (finalidades 3 e 4) | Excede limite técnico do sistema produtivo |
| `26` (`C654`) | **Limite de Crédito Disponível e Tetos Legais** | (a) `Analise_LimDisp - Prop_ValorFinanciado < 0`; (b) `Analise_LimSituacao <> "VIGENTE"`; (c) **PRONAF custeio `> R$ 250.000`** (ou **`> R$ 20.000`** finalidade 9); (d) **PRONAMP RBA `> R$ 3.500.000`** (NC 474) | `"LIMITE DE CRÉDITO INSUFICIENTE"` / bloqueio de teto |
| `29` (`C657`) | **Prazo máximo giro não parcelado** | `giroParcelado_FV=FALSE AND DATEDIF(DT_INICIO_CONTAGEM, VENC_FINAL, "M") > 24` | `"PRAZO SUPERIOR A 24 MESES."` |
| `32` (`C660`) | **Elegibilidade PRONAF e Avalista** | Titular não PRONAFIANO (`BD_PARTICIPANTES!EX2 <> "SIM"`) ou `QTD_AVALISTAS = 0` (sem dispensa) | Bloqueio PRONAF |
| `35` (`C663`) | **Paridade Taxa/Prazo CONTROPER** | Taxa da proposta ≠ `JurosSubProgramaDst` ou prazo fora de `[PrzMaxOper_i, PrzMaxOper_f]` (`AA_Controper.bas::M_enquadramento_subpro`, L22876–L22964: faixas `6/12/18/24/30/36/48M` e valores `ATE500K / ATE1.5M / ...`) | Impede divergência frente ao catálogo CONTROPER |
| `36`/`37` (`C664`–`C665`) | **Socioambiental, CAR Cancelado e Embargos IBAMA** | `Terras_Valido_FV=FALSE` ou `QTD_CAR_CANCELADO > 0` ou gleba obrigatória zerada; embargos IBAMA/UC/Floresta Tipo B checados em `Frm_ValidaGreba.frm` (L35635) e `IntegraçõesAccess.bas` (L47467–L47782) | Bloqueio socioambiental e fundiário |
| `45` (`C673`) | **Zoneamento Agrícola (ZARC)** | `SISTEMA_PROD_{1..3}!VerificacaoZoneamento` | Alerta/bloqueio de janela de plantio |
| `50`/`52` (`C678`, `C680`) | **Pendências abertas** | `LEN(MSG_ALERTA_PROPOSTA) > 5` ou `Analise_QtdPendencias + Analise_QtdNaoRespondidas > 0` | Bloqueia emissão final |

### 6.2 Fórmulas Oficiais de Garantias (`PRINCIP!C402:D418, D836:G842`, `FCR.xlsm`, `PRONAF`)

- **Base de cálculo (`PRINCIP!C402:D402`):**
  $$V_{\text{base}} = \text{Prop\_ValorFinanciado} - \text{SeguroPrestamista} - \text{SeguroOutros}$$
- **Parcelas de garantia (`PRINCIP!C404:C412`):**
  - $G_{\text{novas}} = \text{GaHi} + \text{GaPi}$ (Hipoteca + Penhor novos);
  - $G_{\text{ser}} = \text{GaHVi} + \text{GaPVi}$ (vinculadas a operações em ser);
  - $G_{\text{incorp}} = \text{GaIncorp}$ (bens incorporados com o crédito);
  - $G_{\text{disp}} = (\text{GaHi\_GrSub} + \text{GaPi\_GrSub}) - \text{GaComp}$ (saldo livre de bens em grau subsequente);
  - $G_{\text{fid}} = \text{Patrimônio/Renda Avalistas} - \text{Patrimônio Comprometido}$ (`C411 - C412`).
- **Índices de Cobertura (`PRINCIP!C415:C418`):**
  - **Garantia da Operação — Inicial (Real):** $(G_{\text{novas}} + G_{\text{disp}}) / V_{\text{base}}$
  - **Garantia da Operação — Final (Real):** $(G_{\text{novas}} + G_{\text{disp}} + G_{\text{incorp}}) / V_{\text{base}}$
  - **Garantia Total (Operação + Saldo em Ser) — Inicial / Final:** $(G_{\text{ser}} + G_{\text{novas}} + G_{\text{disp}} [+ G_{\text{incorp}}]) / (V_{\text{base}} + \text{SaldoDevedor})$
  - **Se Fidejussória (`GarFidej = TRUE`):** soma $G_{\text{fid}}$ no numerador e deduz `SaldoDevedor` na análise (`C415:C416`).
- **Pisos Normativos Mínimos:**
  - **FNO Geral (`PRINCIP!D841:E841` e `FCR.xlsm::PRINCIP!DF24`):** **`130%` (`1,30×`)**; para **outras fontes não-FNO** no `FCR.xlsm::PRINCIP!DF24`: **`167%` (`1,67×`)** (`IF(Rec=1, DF23*1.3, DF23*1.67)`).
  - **Custeio FNO com Hipoteca (`PRINCIP!E842`):** **`100%`** se hipoteca cobre integralmente o financiamento (`Prop_ValorFinanciado <= GaHiNovo + GaHiComp`), senão **`130%`**.
  - **PRONAF (`pronaf_vba.txt::M_CalculoGarantia.bas::M_CalcularParametrosGarantias`, L33306–L33385; `1-AmazoniaRural.xlsm::PRINCIP!D839`):**
    - `ValorTotal = VlrOperacaoAtual + fomentoSaldoOperEmSer`
    - `≤ R$ 30.000` (ou `ExigeGarant_FV=FALSE`): **`0%`**;
    - `R$ 30.000,01 a R$ 60.000`: **`50%`**;
    - `> R$ 60.000`: **`65%`** (ou **`100%`** quando alienação fiduciária — NP 423 item 2.17.2-c — ou quando inadimplência do município `≥ 8%` em `PRINCIP!D839`).

### 6.3 Classificação de Porte, Redutor por Risco e Limites de Exposição RAS

#### A) Portes Oficiais (`1-AmazoniaRural.xlsm::PRINCIP!B528:I560`, `C194`)

O porte usa `MAX(ROBPJ, Analise_ReceitaGrupo)` (`PRINCIP!C194`):

| Porte | Faixa FNO (`PRINCIP!D529:E534`) | Limite Giro FNO Baixa Renda (`H`) | Limite Giro FNO Outras Loc. (`I`) | Faixa BNDES (`D538:E542`) | Faixa Outras Fontes NP-411 (`D558:E560`) |
|---|---|---:|---:|---|---|
| **Mini / Micro** | Até R$ 360.000 | R$ 235.000 | R$ 175.000 | Até R$ 360.000 | — |
| **Pequeno** | R$ 360.000,01 a R$ 4.800.000 | R$ 2.000.000 | R$ 1.500.000 | R$ 360.000,01 a R$ 4.800.000 | Até R$ 500.000 *(0 se PRONAMP)* |
| **Pequeno-Médio** | R$ 4.800.000,01 a R$ 16.000.000 | R$ 9.000.000 | R$ 7.000.000 | — | — |
| **Médio / Médio I** | R$ 16.000.000,01 a R$ 90.000.000 | R$ 13.500.000 | R$ 10.500.000 | R$ 4.800.000,01 a R$ 90.000.000 | R$ 500.000,01 a R$ 3.000.000 |
| **Médio II** | R$ 90.000.000,01 a R$ 300.000.000 | R$ 13.500.000 | R$ 10.500.000 | R$ 90.000.000,01 a R$ 300.000.000 | — |
| **Grande** | Acima de R$ 300.000.000 | R$ 13.500.000 | R$ 10.500.000 | Acima de R$ 300.000.000 | Acima de R$ 3.000.000 |

#### B) Redutor Permissível por Rating de Risco (`FCR.xlsm::PRINCIP!A436:D446`) e Limite de Exposição RAS (`A417:D420`)

- **Pior Risco do Grupo (`PIOR_RISCO = MAX(risco_participantes)`):**
  - `AA (1)` → **`100%`** (`1,00`) · `A (2)` → **`95%`** (`0,95`) · `B (3)` → **`90%`** (`0,90`) · `C (4)` → **`85%`** (`0,85`) · **`D..H (5..9)` → `0%` (inelegível / bloqueado)**.
  - Esse fator `PIOR_RISCO_RED` multiplica diretamente os tetos financiáveis de cada carteira rural em `FCR.xlsm::PRINCIP!CP60:CP63`.
- **Limites Máximos de Exposição ao Patrimônio de Referência — RAS (`PRINCIP!A417:D420`):**
  - PF Individual / PF Grupo: **`4%`** do PR;
  - PJ Individual: **`12%`** do PR;
  - PJ Integrante de Grupo Econômico: **`12%`** individual / **`20%`** grupo.
- **Fator de Reserva Legal por Bioma (`FCR.xlsm::PRINCIP!A426:B430`):** Amazônia 80% → área útil `20%`; Amazônia 50% → `50%`; Cerrado 35% → `65%`; Campos Limpos 20% → `80%`; Dispensa 0% → `100%`.

### 6.4 Matriz de Alçadas Decisórias (`1-AmazoniaRural.xlsm::PRINCIP!B915:I960` e `projrural_vba.txt::Alcada_OpLim.frm`)

#### A) Alçadas no Amazônia Rural V6 (`PRINCIP!B915:I960`, `SUMULA.cls::CalculoAlcadaSumula` L11419)

| Modalidade | Comitê / Alçada | Faixa de Valor / Responsabilidade | Observação (`PRINCIP`) |
|---|---|---|---|
| **Projetos de Fomento e Limite de Crédito** (`R921:R926`) | `CLCC1` → `CLCC2` → `CCDG` → `DIREX` → `CONSAD` | Até R$ 3M · R$ 7,5M · R$ 15M · `8% PR` (~R$ 217M) · `25% PR` | Análise técnica: `COANC` ≤ R$ 7,5M, `GERAN` > R$ 7,5M (`R915:R916`) |
| **Operações Lastreadas em Limite** (`R937:R941`) | `CCOA` → `CCOS` → `CODG` → `DIREX` | Até R$ 2M · R$ 20M · R$ 30M · > R$ 30M | `ALCADA_SUGESTAO = "AUTOMÁTICA"` se `Program=14`, renovação simplificada ou complementar (`C953`) |
| **Giro Produtor Rural** (`R945:R949`) | `CCOA` → `CCOS` → `CODG` → `DIREX` | Até R$ 500k · R$ 2M · R$ 5M · > R$ 5M | Se mix com FNO, soma `valor_operacaoFNO + Prop_ValorFinanciado` (`AlcadaFnoMix`, `C960`) |
| **Comitê de Agência por Nível** (`R930:R933`) | `CCOA PAA` · `Nível III` · `Nível II` · `Nível I` | R$ 23.100 · R$ 66.000 · R$ 126.500 · R$ 200.000 | Sem suporte de limite pré-aprovado |

#### B) Alçada Condicionada à Inadimplência da Agência (`projrural_vba.txt::Alcada_OpLim.frm::CalcAlcada_Click`, L28255–L28391)

1. **Com Custeio Prorrogado (`CUSTEIO_PRORROGADO = "SIM"`):** até R$ 40M → **`CODG`** (`2.2.2 - Cust. Reneg.`); acima de R$ 40M → `DIREX` (se ≤ `LimiteExp`) ou `CONSAD` (se > `LimiteExp`).
2. **Alçada Especial de Renovação Rotativa (`L28279–L28284`):** se cumulativamente `RENOVACAO_ROTATIVA = "SIM"`, `RISCO_MOD_NOVO_A_AA = "SIM"`, sem restritivos, sem desvio/defraudação e mesma garantia anterior → **`CCOA`** (`2.2.2 - 2)`).
3. **Alçada Normal com Inadimplência da Agência `≤ 5%` (`InadAg * 100 <= 5`, L28286–L28310):** até R$ 1M → `CCOA`; R$ 1M–30M → `CCOS`; R$ 30M–40M → `CODG`; > R$ 40M → `DIREX` / `CONSAD`.
4. **Alçada Normal com Inadimplência da Agência `> 5%` (`L28312–L28377`):** perde a alçada `CCOA` (sobe direto para `CCOS` até R$ 30M em `SemAlcadaEspecialAg`, L28357), **exceto** se cumprir simultaneamente os requisitos especiais (`MAIS_1ANO_ATUACAO_BANCO`, `RISCO_A_AA`, `LC_DEFERIDO_CCDG_DIREX`, `APORTE_GARANTIAS`, `SIT_FINANCEIRA` e `NORMALIDADE_OP` quando houver operação em ser).

---

## 7. Mapa de Paridade: Motor Oficial BASA vs. Desenvolve TO (`FinancialViabilityDAG`)

Tabela de transição direta para `DTO-KB-2` (Gap Analysis) e evoluções futuras opt-in (preservando o Golden Master):

| Capacidade | Motor Oficial BASA (Minerado) | Desenvolve TO Atual (`src/engine.py` + `despacho_agencia.py`) | Delta / Ação Recomendada (Opt-in) |
|---|---|---|---|
| **TIR / VPL / Payback** | `ProjRural` (`TIR.frm` c/ exclusão seletiva de 6 ativos preexistentes) + `Check_up` (`TIR ∈ [15%, 35%]`) | Newton-Raphson + bisseção sobre FCFF/FCFE + Payback descontado + Golden Master (`42,42%`) | Adicionar **alerta de auditoria BASA** quando `TIR > 35%` ou `< 15%` e toggle de ativos preexistentes no modo rural |
| **CET (dias corridos 365)** | `CET.cls::GoalSeek` (IOF `0,0082%/d` + `0,95%` + FLAT `0,5%/1,0%`) | Não modelado | Implementar cálculo determinístico de **CET** (Newton/bisseção) na saída bancária |
| **Taxa FNO (TFC) e BNDES (TLP)** | `TFC = FAM × [1 + BA×CDR×FP×TFC_PRE]^(DU/252) - 1`; bônus `15%` (`0,85`); SAC em dias úteis (`252`) | Taxa fixa anual convertida a `(1+i)^(1/12)-1`, SAC fixo mensal 72m | Adicionar modo opt-in **TFC/TLP + bônus de adimplência 15%** + cronograma `PRICE / SAC / SAM` com `% juros pagos na carência` (`JurCar`) |
| **CAPAG & DSCR** | `CAPAG` 7 anos (`Amort / Disp. Bruta ≤ 70%` → DSCR ≥ `1,43×`) + `MULT_INV` de rotativos; PRONAF `≤ 80%` | `ICSD-CFADS` com política `≥ 1,30×` (`folga_caixa_toleravel_bodmer_pct`) | Expor também **Comprometimento BASA (`Amort / Disp. Bruta`)** com faixa `≤ 70%` (FNO/FCR) e `≤ 80%` (PRONAF) |
| **SCR & Restritivos** | 13 meses + rateio 20 anos (`ENDIV.CALC`), `Vencido + Prejuízo > 0`, `SERASA/CADIN/CIOB` na data de hoje | Sem ingestão estruturada de SCR/dívidas existentes na CAPAG | Modelar bloco opt-in `dividas_existentes_scr[]` (usando `ENDIV_1` PRICE/SAC/SAM) deduzido na CAPAG |
| **Garantias & Risco** | `130%` FNO / `167%` outros / `0–65%` PRONAF; dedução de `1,3×` dívidas em ser; `PIOR_RISCO_RED` (`AA..C`, bloqueio `D..H`) | `avaliar_cobertura_garantias_bancarias` cobre piso `130%` FNO | Incorporar dedução de garantias comprometidas (`1,3× saldo em ser`), `GaIncorp` (inicial vs final) e redutor por rating `AA..H` |
| **Alçadas & Críticas (52 checks)** | `CCOA/CCOS/CODG/DIREX/CONSAD` + `InadAg > 5%` + trava `CCB` para alienação/LCGA + variação orçamentária `[-30%, +15%]` + área gleba `≤ 10%` | `credit_review.py` + `despacho_agencia.py` (5 Cs, score 0–100, certidões) | Integrar estimador determinístico de **Alçada BASA** e checklist das travas críticas (`C629:C680`) na Revisão Preventiva |
