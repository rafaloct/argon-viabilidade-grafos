---
tipo: conhecimento
tema: planilha-projeto-economico-e-roteiros-basa
projeto: Desenvolve TO
status: consolidado
atualizado_em: 2026-11-21
fontes:
  - obsidian-vault/fontes-oficiais/basa-amazonia/documentos/Planilha_projeto_economico_versao_projetista_agosto_20180_0f4861e09a.xls
  - obsidian-vault/fontes-oficiais/basa-amazonia/documentos/ROTEIRO_CARTA_CONSULTA_2021_a359e200f8.docx
  - obsidian-vault/fontes-oficiais/basa-amazonia/documentos/roteiro_de_projeto_rural_17_11_2017_doc_430bab37db.docx
  - obsidian-vault/fontes-oficiais/basa-amazonia/documentos/Quadro_de_endividamento_SCR_9414dd99c1.xlsx
tags:
  - desenvolve-to
  - basa
  - projeto-economico
  - carta-consulta
  - scr
  - viabilidade
  - check-up
---

# 05 — Planilha de Projeto Econômico (Não-Rural), Roteiros BASA e Quadro SCR

> Parte de [[MOC-CONHECIMENTO-OFICIAL]]. Consolida a arquitetura financeira e as **12 travas de validação (`Check_up`)** da planilha oficial do BASA (`Planilha_projeto_economico_versao_projetista_agosto_20180.xls`), o **Roteiro de Carta Consulta (2021)**, o **Roteiro de Projeto de Investimento Agropecuário (2017)** e o **Quadro de Endividamento SCR**.

---

## 1. Quando Apresentar Carta Consulta (Roteiro 2021)

Extraído de `ROTEIRO_CARTA_CONSULTA_2021_a359e200f8.docx`:

- **Gatilho**: obrigatória quando a solicitação de financiamento possuir beneficiários, garantias, itens, atividades ou elementos técnicos que gerem **dúvida quanto ao enquadramento** nas Políticas Operacionais do BASA. A área técnica do Banco pode **reenquadrar** a modalidade solicitada para a forma de apoio mais apropriada.
- **14 Blocos Obrigatórios da Carta Consulta**:
  1. **Identificação da Empresa**: Razão Social, CNPJ, sede, telefones, atividade econômica, data de constituição, porte, faturamento anual, lucro líquido, patrimônio, **Capital Social** (autorizado, subscrito, integralizado — quotas ou ações ON/PN + valor unitário);
  2. **Direção e Controle Societário**: nome, cargo/função, CPF, telefone, participação (R$ e %);
  3. **Árvore Societária do Grupo Econômico**: obrigatório listar todas as empresas ligadas direta ou indiretamente onde o cliente (ou dirigentes/sócios, conjunta ou isoladamente) detenha **≥ 10% do capital** **OU** exerça **função de ingerência**;
  4. **Objetivos da Consulta**: valor do financiamento (Ativo Fixo + Capital de Giro + Elaboração do Projeto), prazo solicitado (carência + amortização em meses);
  5. **Finalidade / Caracterização**: justificativas, localização, metas, ganhos de produtividade, inovações, prazo de implantação, empregos diretos/indiretos, insumos, impactos sociais;
  6. **Localização**: local, matéria-prima, transporte, incentivos fiscais, terreno;
  7. **Quadro de Usos e Fontes**: Ativo Fixo (Terreno, Obras Civis, Máquinas, Veículos, Embarcações, Móveis/Utensílios, Outros Fixos) + Capital de Giro × Fontes (Recursos Próprios + Terceiros FNO/BNDES/FDA/Outros);
  8. **Disponibilidade de Aporte de Recursos Próprios**: capacidade de geração/aporte e origem dos recursos;
  9. **Produção e Receita** (Atual vs Projetada) + **% de Utilização da Capacidade Instalada**;
  10. **Projeções Financeiras**: DRE, Fluxo de Caixa e Fluxo de Amortização;
  11. **Indicadores**: Utilização da Capacidade após estabilização, **Relação Rédito/Receita** e **TIR**;
  12. **Garantias Oferecidas**: descrição e estimativa de valores (**dispensado anexar Laudos de Avaliação** nesta fase);
  13. **Avaliação de Risco Externa**: informar rating Fitch, Moody's ou S&P, se houver;
  14. **Mercado**: destinação atual/projetada (% Estado, Outros Estados, Exterior) e principais concorrentes (local/regional/externo).
- **4 Anexos Obrigatórios da Carta Consulta**:
  1. **3 últimos Balanços Patrimoniais + DRE** da proponente e controladora (com balancete e quadro detalhado de financiamentos: credor, recurso, finalidade, carência/amortização, saldo devedor, situação + cópia dos contratos);
  2. Atos Constitutivos e alterações;
  3. Fluxo de Caixa projetado considerando premissas do financiamento;
  4. **Autorização para Consulta ao SCR** assinada (cita Res. CMN 3.920/2010 — Comércio Exterior, Res. CMN 4.571/2017 art. 10 — atualizada pela Res. CMN 5.037/2022, Lei 8.078/90 e Res. CMN 3.694/2009).

### Regras Críticas de Usos e Fontes na Carta Consulta
- **Exclusão da base de participação do Banco**: o BASA **NÃO considera**, para fins de cálculo da sua participação financiável, a **aquisição de terrenos e benfeitorias**;
- **Regra dos 6 meses (contrapartida já realizada)**: somente gastos realizados nos **6 meses anteriores** à apresentação do projeto podem ser computados como contrapartida no Quadro de Usos e Fontes.

---

## 2. Planilha Oficial de Projeto Econômico — Não-Rural (51 Abas)

Extraído de `Planilha_projeto_economico_versao_projetista_agosto_20180_0f4861e09a.xls` (aplicável a Empreendimentos Industriais, Agroindustriais, Infraestruturais, Turismo, Comércio e Serviços):

### 2.1 Estrutura de Seções e Blocos de Cálculo
- **I. Apresentação** (`I-Apres`) e **II. Caracterização da Empresa** (`II-Car-Emp`, `Porte`, `Organog`, `Reg-Trib`): 15 subitens, incluindo incentivos fiscais e matriz tributária (Simples, PIS 0,65%, COFINS 3%, IPI, ISS, ICMS vendas no Estado/outros estados/exterior menos crédito de compras, IR/CSLL 25% sobre lucro tributável).
- **III. O Financiamento** (`III-Finan`, `Plan-Apl-1` BK, `Plan-Apl` Terreno+Obras sem BDI em 3 quadrimestres, `BDI`, `Plan-Apl-Const. Civil com BDI`, `Plan-Apl-3` Móveis/Máquinas/Veículos/Embarcações/Outros Fixos, `Plan-Apl-4` Capital de Giro + Elaboração 1,5% + Período Implantação, `Garant`):
  - **Garantias (`Garant`)**: separa *Preexistentes* (Terreno, Edificações, Máquinas) + *A adquirir com financiamento* + *Garantia Progressiva* (obras a construir) + *Garantia Suplementar* (aval dos dirigentes com IRPF + recibo). Deduz **Garantias Comprometidas com Responsabilidades em Ser = `1,3 × Responsabilidades em Ser no BASA`** para apurar o saldo líquido de garantias.
- **IV. Aspectos Técnicos, Econômicos e Financeiros**:
  - Capacidade instalada (`IV-Asp-Tec`), Vendas dos últimos 12 meses (`Vendas`), Programa de Produção e Receita (`Prod`, `Prod2` com rampa Ano 1 = 50%, Ano 2 = 60%, Ano 3+ = 70% em `Plan-Aux`), Processo/Fluxograma/Coeficientes técnicos/Regime de trabalho (`Proc-Pro`, `Flu-Pro`, `Reg-Prod` — padrão 300 dias/ano), Insumos (`Insumos`), Mão de Obra fixa/variável + Encargos (`mao-o`);
  - **Depreciação, Manutenção e Seguro (`D-M-S`) — taxas padrão da planilha**:

| Classe do Imobilizado | Depreciação (% a.a.) | Manutenção (% a.a.) | Seguro (% a.a.) |
|---|---:|---:|---:|
| Construções Civis | **2,5%** | 0,5% | 0,5% |
| Máquinas e Equipamentos | **10,0%** | 1,5% | 1,0% |
| Móveis e Utensílios | **10,0%** | 1,5% | 2,0% |
| Veículos | **20,0%** | 10,0% | 4,0% |
| Embarcações | **4,0%** | 10,0% | 2,0% |

  - **Capital de Giro (`Ind-C-G`, `Cap-Giro`, `Mem-Cal2`)**: base **360 dias/ano** (exceto Produtos em Processo, que usa **300 dias úteis/ano**).
    - *Usos*: Caixa Mínimo = `(Custo Total − Depreciação) × dias / 360`; Financiamento de Vendas = `(Custo Total − Depreciação) × %prazo × prazo_dias / 360`; Estoques (MP, Mercadorias, Mat. Secundário, Embalagem, Combustível, Prod. em Processo, Prod. Acabado, Peças Reposição = `% × (Máq+Veíc+Emb)`);
    - *Fontes*: Crédito de Fornecedores (`Insumos × %prazo × dias / 360`), Desconto de Duplicatas, Impostos (`% × Usos Giro`), Giro existente (Ativo Circulante do último balancete);
    - **Dupla Limitação do Giro Financiável (`Mem-Cal2`)**: `Financ_Giro = min(1ª Limitação = % financiável × A Complementar ; 2ª Limitação = % sobre Financ. Ativo Fixo)`.
  - **Esquemas de Amortização (`Esq-Pag` BK, `Esq-Pag2` Sustentável, `Outr_Amort`)**: mensais até **216 meses (18 anos)** com coluna de **Bônus de Adimplência** sobre juros e `% de encargos capitalizados na carência`.
  - **Capacidade de Pagamento / Fluxo de Caixa (`Cap_Pag`)**: horizonte de **20 anos**:
    `Receitas − Custos = Lucro Operacional − Encargos Atual − Encargos Outros = Lucro Tributável − IR = Lucro Líquido − Dividendos = Saldo Disponível + Depreciação + Aumento Capital = DISPONIBILIDADE BRUTA − Amortiz. Atual − Outras Amortizações = Disponibilidade Líquida`.
    Indicador-chave: **`Amortizações / Disponibilidade Bruta ≤ 70%`** (célula `Cap_Pag!V27 = 0.7`, equivalente a cobertura ≥ **1,43×** após juros e IR).
  - **Balanços, DRE e Análise Financeira (`Esq-Bal`, `DRE`, `An_Fin`)**: 3 balanços anuais + balancete recente (**máximo 60 dias**); índices de Endividamento (Geral/PL, LP/Geral, CP/Geral, Bancário CP/PL), Crescimento ROB, Variação PL e Liquidez (Geral, Corrente, Seca, Solvência).
  - **Aspectos Socioambientais (`Aspectos` 20.7)**: SST, resíduos/efluentes, planta ETE/tratamento, extrato de passivo ambiental + autos de infração, **contas de provisão para passivo ambiental no Balanço Patrimonial**, PPRA interno e externo.

### 2.2 As 12 Travas Oficiais da Aba `Check_up` (Folha de Checagem BASA)

Extraídas diretamente das fórmulas da aba `Check_up` de `Planilha_projeto_economico_versao_projetista_agosto_20180_0f4861e09a.xls`:

| # | Indicador Auditado (`Check_up`) | Faixa / Critério Oficial | Veredito Fora da Faixa |
|---|---|---|---|
| 1 | **Porte** | Classificação automática pela ROB do grupo (Micro / Pequena / Média / Grande) | Classificação |
| 2 | **Valor do Crédito** | Soma Ativo Fixo + Giro + Elaboração | Informativo |
| 3 | **Capital de Giro / Financiamento** | `≤ 50%` (e `> 0`) | **`Acima Limite FNO`** |
| 4 | **Capital Social / Endividamento** | `≥ 30%` (`0,30`) | **`Insuficiente`** |
| 5 | **Relação Rédito / Receita** | `≥ 10%` | **`Insatisfatório`** |
| 6 | **T.I.R. (Taxa Interna de Retorno)** | Entre **`15%` e `35%`** a.a. | **`ALERTA`** (abaixo de 15% ou acima de 35% exige revisão crítica) |
| 7 | **Ponto de Nivelamento (PN)** | Entre **`5%` e `40%`** da capacidade instalada | **`ALERTA`** |
| 8 | **Receita Atual / Receita Média 12m** | Entre **`1,0` e `1,2`** (`0` = Prejudicado) | **`Verificar`** / **`Prejudicado`** |
| 9 | **Rédito Atual / LAIR DRE Anualizada** | Entre **`0,8` e `1,2`** (`0` = Prejudicado) | **`Verificar`** / **`Prejudicado`** |
| 10 | **Relação Inicial Garantias / Financiamento** *(incl. máq./equip. a adquirir)* | **`≥ 1,30`** (`130%`) | **`Ver Normativo`** |
| 11 | **Relação Garantias Totais / Financiamento** *(após o financiamento)* | **`≥ 1,30`** (`130%`) | **`Insuficiente`** |
| 12 | **Comprometimento Máximo da Disponibilidade Bruta** | **`≤ 70%`** (`Amortizações / Disp. Bruta`) | **`Insatisfatório`** |

### 2.3 Os 37 Anexos Complementares do Projeto Empresarial (Aba `Indice`)
- **Da Empresa (itens 1–33)**: TRT elaboração; Contrato elaboração/acompanhamento; Estatuto/Contrato Social + alterações; Ata eleição diretoria (S/A); **3 últimos Balanços + DRE**; **Balancete ≤ 60 dias + DRE**; Contratos e extratos de financiamentos vigentes; Comprovantes de isenções fiscais; CV dos dirigentes/gerente produção; IRPF dos sócios/avalistas; Escritura/matrícula + **Certidão de Cadeia Dominial** + **Averbação de Benfeitorias**; Contrato de arrendamento/aluguel; Relatórios ADA/SUFRAMA e Declaração CVM/FINAM; Alvará de Funcionamento; LP/LI/LO ambiental; Setoriais (Madeira: IBAMA; Mineração: Portaria Lavra DNPM, cubagem, estudos geológicos, testes laboratoriais — dispensa parcial Classe II; Alimentos: MAPA/SIF/SIE/SIM); Comprovação de recursos próprios; Propostas/catálogos de bens; Peças de engenharia (orçamento analítico, especificações, cronograma obra, cronograma geral, layout máquinas, projeto arquitetônico, layout construções); Laudo de Avaliação das garantias.
- **Das Demais Empresas do Grupo (itens 34–37)**: Estatuto/Contrato Social da controladora; Quadro de composição de capital de todas as empresas com participação **> 10%**; **3 últimos Balanços completos** de todas as empresas do grupo/coligadas (> 10%); **Balancete ≤ 60 dias + DRE** da controladora.

---

## 3. Roteiro de Projeto de Investimento Agropecuário (Rural — 2017)

Extraído de `roteiro_de_projeto_rural_17_11_2017_doc_430bab37db.docx`:

- **Pré-requisitos**: cadastro atualizado, limite de crédito aprovado, apresentação em **2 vias físicas + arquivos eletrônicos** (coerentes com a planilha `Projnormal` / atual `Proj_Rural` / `Amazonia_Rural`).
- **Regra contábil para PF Médio/Grande com participação societária > 50% em empresas**: exige Balanço Analítico + DRE dos 3 últimos exercícios e **Balancete de até 90 dias** (ou levantamentos extracontábeis ≤ 90 dias validados pela agência).
- **Regra de arrendamento**: contrato com **prazo ≥ vigência do financiamento**, **registrado em cartório** (anexar cópia).
- **Imóveis com múltiplas matrículas**: tratar como **imóvel único** no levantamento patrimonial.
- **Dimensionamentos técnicos setoriais obrigatórios**:
  - **Máquinas e Veículos**: quadros de horas-máquina (`h/ha × área / (dias viáveis × h/dia)`) e transporte (`km × viagens/dia × carga t`) comprovando déficit a adquirir;
  - **Solo**: anexar **boletins de análise de solo** + memória de cálculo de adubação e calagem;
  - **Pecuária**: evolução de rebanho (**venda de novilhas excedentes só para estabilizar suporte forrageiro — proibido projetar involução do rebanho**); manutenção da adubação de pastagens rotacionadas e custos de inseminação artificial;
  - **Irrigação/Drenagem**: planialtimetria, física do solo, vento/evapotranspiração, regime hidrológico + qualidade da água, consumo fenológico, drenagem (ABNT NBR 14.143/144/145);
  - **Cana-de-açúcar**: evolução cana-de-ano/ano-e-meio/soca, distância à usina, colheita;
  - **Armazenagem**: capacidade estática e dinâmica mensal;
  - **Florestas/Reflorestamento**: manejo, épocas/percentuais de corte, destino, Créditos de Reposição Florestal;
  - **Piscicultura/Aquicultura**: vazão/abastecimento, laudo qualidade da água, outorga, planialtimetria/plantas, fase de cultivo (reprodução/larvicultura/recria/engorda/ciclo completo).
- **Particularidades do Fluxo Financeiro Rural**:
  - **Reserva Técnica obrigatória de 3%** na estrutura de custos operacionais (`item 4.5.2-C`);
  - **Manutenção familiar** entra explicitamente como uso de caixa;
  - **Juros sobre déficit de caixa**: quando o saldo de caixa acumulado do exercício anterior for negativo, lançar juros de mercado sobre o déficit;
  - **Gastos já realizados (MCR 2.5)**: atentar ao MCR 2.5 para não configurar recuperação de capital investido;
  - **Indicadores obrigatórios (`item 4.5.4`)**: Payback, VPL, TIR, **Relação Benefício-Custo (RBC)**, **Ponto de Nivelamento (PN)** e **Análise de Sensibilidade**.

---

## 4. Quadro de Endividamento — SCR

Extraído de `Quadro_de_endividamento_SCR_9414dd99c1.xlsx`:

- **Regra**: deve listar **todas as operações de crédito ativas no SFN, INCLUINDO os contratos no próprio Banco da Amazônia**, informando a **Data-Base** (se PJ, coincidir com a data do balancete; se grupo econômico/familiar, incluir todos os integrantes/sócios/empresas).
- **12 Colunas Obrigatórias**:
  1. `BANCO`
  2. `Nº CONTRATO`
  3. `VALOR (R$)` *(contratado)*
  4. `TAXA DE JUROS`
  5. `FINALIDADE`
  6. `IMÓVEL OBJETO DO CRÉDITO`
  7. `GARANTIAS VINCULADAS`
  8. `NÚMERO DE PARCELAS`
  9. `VALOR DA PARCELA`
  10. `DATA PRÓX. PARCELA`
  11. `SALDO DEVEDOR`
  12. `DATA VENCIMENTO FINAL`
- **Anexos vinculados**: cópias dos instrumentos contratuais, aditivos e extratos atualizados de todas as dívidas.

---

## 5. Armadilhas Críticas

1. **TIR "boa demais" (> 35%) gera `ALERTA` no BASA**: na aba `Check_up`, uma TIR acima de 35% (ou abaixo de 15%) dispara alerta de auditoria para verificar superestimação de receitas ou subestimação de custos/investimentos.
2. **Esquecer de descontar 1,3× das dívidas em ser nas garantias**: um imóvel que já garante outra operação no BASA compromete `1,3 × saldo devedor` antes de sobrar margem para o novo crédito.
3. **Balancete vencido**: limite de **60 dias** para projetos empresariais e **90 dias** para projetos rurais.
4. **Arrendamento mais curto que o financiamento ou sem registro em cartório**: invalida o imóvel como local de aplicação do projeto rural.
5. **Incluir gastos com mais de 6 meses ou terreno na base de financiamento**: contrapartida realizada só conta nos últimos **6 meses**, e terreno/benfeitorias preexistentes não ampliam a base financiável do Banco.
6. **Divergência entre receita projetada atual e DRE/média dos 12 meses**: razões fora de `[1,0 ; 1,2]` (receita) ou `[0,8 ; 1,2]` (LAIR) acendem `Verificar` no `Check_up` do analista.
