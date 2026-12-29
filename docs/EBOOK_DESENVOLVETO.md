# Desenvolve TO — Do diagnóstico territorial ao projeto bancável

## Manual do produto em linguagem direta

**Para quem é este guia:** para você que produz, empreende ou trabalha numa associação ou prefeitura do Tocantins — e também para o analista de crédito, consultor ou técnico de agência de fomento que vai ler os números depois de você.

**Versão:** 1.27 · Plataforma Desenvolve TO (Tocantins 2045) · Motor Argon Viability Graph

---

## 1. O que é a plataforma

O **Desenvolve TO** transforma o diagnóstico territorial do Tocantins — as vocações econômicas dos 139 municípios, os vetores estratégicos do plano Tocantins 2045 e as regras oficiais de financiamento — em um **projeto empresarial pronto para o banco**. Você responde a poucas perguntas sobre o seu negócio; a plataforma calcula toda a contabilidade, os impostos, o fluxo de caixa de 6 anos e gera os documentos no formato que o comitê de crédito espera receber.

O contexto: o Tocantins pertence à Amazônia Legal e é atendido pelo **Fundo Constitucional de Financiamento do Norte (FNO)**, operado pelo **Banco da Amazônia (BASA)** nos termos da Lei nº 7.827/1989 — dinheiro público com juros menores, carência e prazos longos, feito para viabilizar empreendimentos como o seu. O problema é que, historicamente, a maioria das planilhas entregues aos bancos voltava com exigências ou era recusada por erros de cálculo. O motor do Desenvolve TO nasceu da engenharia reversa da planilha oficial de apoio a projetos empresariais: 1.193 fórmulas, 1.384 nós e 2.084 arestas auditadas, com 7 erros matemáticos do arquivo original corrigidos — e o que antes exigia preencher 197 células soltas agora são **22 dados essenciais**.

Todo o conhecimento por trás dos números (auditoria matemática, histórico territorial, regras de fomento, o que o banqueiro avalia) está documentado no [Vault de Conhecimento](./vault/INDEX_VAULT.md).

---

## 2. A Trilha do Produtor — os 4 passos

A entrada principal da plataforma é a **Trilha do Produtor**, uma jornada guiada em 4 passos. Você fala a sua língua; a plataforma traduz para a língua do banco.

### Passo 1 — Você e seu município

O que você responde:

- **Nome do empreendimento** (ou da associação/cooperativa).
- **CNPJ ou CPF** — se tiver. Não tem CNPJ ainda? Tudo bem: o projeto pode ser de pessoa física ou associação.
- **Município** onde o projeto vai ficar (lista com os 139 do Tocantins).
- **Seu WhatsApp** — usado apenas para devolver o resultado e pedir dados que faltarem.

O que a plataforma descobre sozinha a partir daí:

- Com o **CNPJ**: razão social, município, UF e setor econômico (via CNAE na BrasilAPI).
- Com o **município**: vocação econômica, tipologia PNDR, se é prioritário para o FNO, incentivos estaduais (PROSPERAR, PROINDÚSTRIA) e oportunidades orçamentárias e editais do território.

### Passo 2 — Sua produção

O que você responde, em palavras simples:

- **O que você produz ou vende** (ex.: carne de charque, queijo coalho, polpa de fruta, energia solar).
- **Setor** (indústria, agropecuária, comércio, serviços ou inovação).
- **Quanto consegue produzir por ano** na capacidade máxima.
- **Por quanto vende** cada quilo/unidade.
- **Quanto custa a matéria-prima** e **quantos kg de insumo** viram 1 kg de produto (ex.: 1,54 kg de carne in natura para 1 kg de charque).

Está inseguro? Use o botão **"Carregar exemplo real"** para ver um caso auditado preenchido — e depois troque pelos seus números.

### Passo 3 — Seu investimento

O que você responde (valores aproximados bastam — o banco pedirá orçamentos formais depois):

- **Obras civis** (galpão, reforma, instalação).
- **Máquinas e equipamentos**.
- **Móveis e utensílios**.
- Opcionalmente, o **detalhamento item a item** do orçamento e o **quadro de pessoal** (cargos, salários, quem trabalha na produção e na administração).

### Passo 4 — Resultado e documentos

A plataforma mostra o **resumo executivo** do seu projeto — quanto custa, quanto o banco financia, quanto entra do seu bolso, se ele se paga — e libera os **documentos prontos para protocolo**: Carta Consulta, Projeto Definitivo, planilha do banco e arquivo e-FNO. Se faltar algum dado ou você quiser revisão técnica, o acompanhamento continua pelo WhatsApp.

**Regra de ouro da plataforma:** ela nunca pergunta o que consegue descobrir sozinha. Alíquotas de impostos, tabelas de depreciação, encargos sociais sobre a folha, o fundo constitucional certo para o seu estado, o porte da empresa, os limites de financiamento do FNO e as garantias aceitas — tudo isso já vem preenchido e auditado.

**Uma proteção escondida nos bastidores:** a plataforma nunca assume que você vende 100% da capacidade logo no primeiro ano. A produção sobe em rampa — por exemplo, 50% no ano 1, crescendo até 90% em regime, ao longo de 6 a 10 anos projetados. Parece detalhe, mas é uma das maiores causas de recusa bancária: planilha que finge produção plena desde o primeiro mês levanta suspeita imediata no comitê. Aqui, a cautela já vem de fábrica.

---

## 3. Biblioteca de casos-base — comece de um modelo, não de uma tela em branco

Ninguém precisa começar do zero. A plataforma traz **modelos pré-calibrados** por vocação regional — parâmetros reais já auditados que você carrega com um clique e ajusta à sua realidade:

| Caso-base | Região de referência | Porte aproximado | Linha típica |
| :--- | :--- | :--- | :--- |
| **Frigorífico e charque bovina** — Duty Charque Ltda | Palmas/TO | R$ 377 mil | FNO / Banco da Amazônia |
| **Agroindústria de beneficiamento de grãos** — Porto Grãos S/A | Porto Nacional/TO | R$ 850 mil | FNO + BNDES |
| **Usina solar fotovoltaica e geração distribuída** — Araguaína Sol Ltda | Araguaína/TO | R$ 600 mil | Pronampe + FNO |
| **Piscicultura e frigorífico de tambaqui** — Gurupi Pescados Sustentáveis | Gurupi/TO | R$ 450 mil | FNO Amazônia |

### Como ajustar à sua realidade

1. Carregue o caso-base mais parecido com a sua ideia.
2. Troque o **município** pelo seu — a plataforma recalcula vocação, tipologia PNDR e tetos do FNO.
3. Ajuste **preços, capacidade, custos e investimentos** aos seus orçamentos e à sua região.
4. Refaça a simulação quantas vezes quiser — é grátis e instantânea.

Os casos-base são **pontos de partida honestos**, não respostas prontas. O número final só vale se os dados forem seus.

---

## 4. O que sai no final — e para quem vai cada documento

Quando você termina a trilha, a plataforma entrega quatro saídas, cada uma com um destinatário:

### Carta Consulta (HTML ou PDF)

O resumo de viabilidade e fomento: quem é o empreendimento, quanto custa o projeto, quanto o fundo financia, quais os indicadores principais. **É o documento da primeira conversa** com o gerente do banco ou com o técnico da agência de fomento — leve ele primeiro.

### Projeto Definitivo (HTML ou PDF)

O dossiê completo no formato oficial de protocolo: capa formal com programa de fomento e instituição destinataria, sumário numerado e **22 seções** — identificação, usos e fontes, quadro de financiamento, orçamento discriminado, quadro de pessoal, enquadramento legal e linhas de fomento, políticas regionais e incentivos, indicadores de viabilidade, projeção anual de 6 anos, DRE, fluxo de caixa, capital de giro (NCG/Fleuriet), cronogramas anual e mensal da dívida, solvência bancária (ICSD/DSCR), pontos de equilíbrio, TIR por horizonte, regimes tributários, reforma tributária, análise de estresse, garantias e auditoria do grafo. **Vai para o comitê de crédito do banco.**

### Planilha do banco (.xlsx)

O dossiê de viabilidade em Excel com **15 abas auditáveis**: Capa, Resumo Executivo, Usos e Fontes, DRE de 6 anos, Fluxo de Caixa, Cronograma da Dívida, Solvência Bancária (ICSD), Orçamento de CAPEX, Quadro de Pessoal, Capital de Giro, Embalagem, Dívida Mensal, TIR por Horizonte, Estresse e Tributos e Auditoria — com bloco consultivo de ICMS-ST embutido na aba Capital de Giro quando aplicável. **Vai para o analista de crédito**, que confere a memória de cálculo linha por linha.

### Arquivo e-FNO (JSON)

O payload digital (versão 2.0) no padrão do portal **e-FNO do Banco da Amazônia**: dados cadastrais, itens financiáveis, quadro de emprego, garantias, condições de financiamento (carência, prazos de giro e fixo) e indicadores bancários com parecer de solvência. **Vai para o protocolo digital** da operação.

---

## 5. Glossário sem economês

Os termos que aparecem no seu resultado, explicados como se conversa na beira do balcão:

**VPL (Valor Presente Líquido).** É a máquina do tempo do dinheiro: R$ 100 mil daqui a cinco anos valem menos que R$ 100 mil hoje. O VPL traz todo o lucro futuro do projeto para "reais de hoje" e desconta o investimento. **Se der positivo, o projeto paga tudo, remunera seu dinheiro melhor que a alternativa segura e ainda sobra.**

**TIR (Taxa Interna de Retorno).** É a "rentabilidade intrínseca" do negócio, como a taxa de juros que o projeto rende por ano. Se a TIR é 42% e o financiamento custa 8%, é como plantar numa terra que rende muito mais do que custa o arrendamento — o empréstimo joga a seu favor.

**TMA, WACC e Selic.** A TMA (Taxa Mínima de Atratividade) é a "régua" que você escolhe para exigir do projeto — o padrão é 12% ao ano. No modo técnico, ela pode ser calculada pelo WACC (o custo médio ponderado entre o dinheiro do banco e o seu próprio) ou pela Selic mais um prêmio de risco. É como comparar o negócio com o melhor pasto alternativo antes de cercar este aqui.

**PEO e PEF (Pontos de Equilíbrio).** O PEO é o faturamento mínimo para pagar as contas do mês e não dar prejuízo — o "ponto de sobrevivência". O PEF acrescenta a parcela do financiamento: é o faturamento mínimo para pagar as contas **e** o banco. O analista olha primeiro se sua receita projetada passa do PEF com folga.

**NCG — Capital de Giro (método Fleuriet).** É o fôlego de dinheiro vivo para manter as portas abertas enquanto o cliente ainda não pagou. Uma empresa pode ter lucro no papel e quebrar porque paga o fornecedor em 10 dias e recebe do supermercado em 60. A NCG mede exatamente esse buraco — e o FNO financia parte dele como "giro associado".

**ICSD / DSCR (Índice de Cobertura do Serviço da Dívida).** Responde à pergunta do banqueiro: "se o mercado oscilar, o caixa ainda paga a parcela?" Um ICSD de 1,30 significa que para cada R$ 1,00 de dívida no ano, o projeto gera R$ 1,30 de caixa disponível. Abaixo de 1,0 é sinal vermelho; a política de crédito padrão exige piso de 1,30.

**Payback descontado.** Em quanto tempo o projeto devolve o investimento, já descontando a desvalorização do dinheiro no tempo. Payback de 2,9 anos quer dizer que antes do terceiro aniversário da empresa, o que ela gerou já pagou tudo que foi investido.

---

## 6. Modo técnico — para analistas e consultores

Além da trilha simplificada, o botão **"Ver análise completa"** abre o modo técnico, com o simulador em **9 módulos** (Identificação, CAPEX e Bens, Financiamento, Produção e BOM, Vendas e ICMS, DRE e Lucro, Giro/NCG, Fluxo de Caixa, Retorno e VPL), o grafo de cálculo navegável (DAG em Cytoscape), o painel da planilha legada em 14 seções e o Observatório dos 139 municípios.

### Regimes tributários efetivos

O campo `regime_tributario` seleciona o regime que efetivamente apura IRPJ e CSLL no fluxo de caixa: **legado** (convenção da planilha original, Golden Master), **lucro_real**, **lucro_presumido** ou **simples_anexo_ii** (DAS). O bloco `analise_regime_tributario` sempre traz o comparativo consultivo dos regimes ano a ano.

### Reforma tributária do consumo (IVA dual)

O campo `regime_consumo` alterna entre **legado** (ICMS + PIS/COFINS) e **iva_dual** (IBS + CBS no cenário 2033, EC 132/2023 + LC 214/2025). O bloco `reforma_tributaria_consumo` estima a carga de referência (trava legal de 26,5%), o impacto nas deduções de vendas e sinaliza produtos da Cesta Básica Nacional — estritamente consultivo.

### ICMS Substituição Tributária (ICMS-ST)

Camada opt-in (`aplicar_icms_st`) e consultiva para operações interestaduais com mercadorias sujeitas a ST: calcula a base presumida (receita interestadual vezes 1 + MVA ajustada), o ICMS-ST devido pelo UF de destino e o valor líquido a recolher. Não altera DRE nem o fluxo de caixa do Golden Master.

### Risco e robustez

- **Análise de estresse:** 4 cenários determinísticos — receita −10%, CAPEX +15%, matéria-prima +10% e ramp-up atrasado em 1 ano — com VPL, TIR, payback e veredito de viabilidade em cada um.
- **Diagrama de Tornado (`POST /projects/sensitivity`):** varia cada parâmetro crítico (preço de venda, preço da matéria-prima, capacidade, taxa de juros, máquinas, obras civis) em −20% a +20% e ranqueia a elasticidade do VPL — mostra qual variável mais pode derrubar o projeto.
- **Monte Carlo (`POST /projects/monte-carlo`):** 300 a 2.000 iterações com distribuições triangulares e choque de mercado correlacionado; devolve probabilidade de VPL positivo, percentis (P5 a P95) e VaR 95%.

### Flags de especialista

`metodo_tma` (fixo | wacc | selic), `dscr_minimo_politica`, `icms_credito_detalhado` (créditos de entradas + CIAP em 48 avos + saldo credor), `csll_em_caixa` e `pro_labore_classificacao` — todas opt-in: os valores padrão preservam o Golden Master certificado.

---

## 7. Coleta assistida via WhatsApp — como funciona

Se faltar dado para fechar a análise, você não precisa voltar ao computador nem preencher planilha:

1. **A plataforma detecta o que falta.** A função `detect_missing_human_inputs` varre os dados e separa apenas o que nenhuma fonte pública consegue inferir — em geral, até 7 perguntas: CNPJ/CPF, produto, capacidade anual, preço de venda, ficha técnica de insumos, orçamento de investimentos e quadro de pessoal.
2. **Você recebe um bloco único de perguntas no WhatsApp.** A mensagem sai pela integração n8n/Evolution com a referência do seu projeto (`Ref.: <id>`). Uma mensagem só, sem interrogatório.
3. **Você responde citando a mensagem.** O sistema identifica de qual projeto é a resposta e encaixa cada valor no lugar certo — respostas que não couberem vão para revisão da equipe, nada se perde.
4. **A plataforma confirma e diz o que ainda falta.** "Recebido: produto, capacidade. Ainda faltam: orçamento de investimentos." Quando completa, o projeto segue para a análise.

Na prática, a conversa é assim:

> **Plataforma:** Desenvolve TO — dados pendentes para análise do seu projeto:
> 1. Lista de máquinas, veículos, móveis e área de obras civis a realizar
> 2. Quantidade de funcionários diretos/indiretos e salários mensais previstos
> Ref.: 8f3a1b2c-…
>
> **Você (citando a mensagem):** galpão 300 m² a R$ 90 mil, uma desidratadora de R$ 45 mil, caminhonete usada R$ 60 mil; 4 funcionários na produção a 1.800 e 1 ajudante de escritório a 1.500
>
> **Plataforma:** Recebido: orçamento de investimentos, quadro de pessoal. Obrigado! Recebemos todos os dados necessários para seguir com a análise do seu projeto.

O fluxo existe para o produtor que está no campo, na feira ou no barracão — a única coisa que ele precisa é o celular que já usa todo dia.

---

## 8. Caso real — Duty Charque, Palmas/TO

O projeto de referência da plataforma é uma indústria de charque em Palmas — a materialização da diretriz de verticalização pecuária do Plano Estratégico do Tocantins de 1993. Os dados: capacidade de 2.000.000 kg/ano, preço de venda de R$ 2,20/kg, 1,54 kg de ponta de agulha a R$ 1,00/kg por quilo de charque, ocupação de 50% no primeiro ano chegando a 90% em regime, 80% de financiamento FNO a 8% ao ano.

Os números certificados (modo corrigido, TMA de 12% a.a.):

| Indicador | Valor | O que significa |
| :--- | :--- | :--- |
| Investimento total | **R$ 351.712,47** | Tudo que o empreendimento precisa: obras, máquinas, móveis, giro e custo do projeto |
| Financiamento FNO | **R$ 224.900,92** | O banco entra com 80% dos itens financiáveis + giro associado |
| VPL | **R$ 354.310,08** | Mesmo cobrando 12% a.a. de exigência, o projeto cria quase R$ 354 mil de riqueza líquida |
| TIR | **40,25% a.a.** | O negócio rende mais de 5 vezes o custo do financiamento — alavancagem a favor do empreendedor |
| Payback descontado | **2,92 anos** | Antes de completar 3 anos, o caixa gerado já pagou todo o investimento |

Leitura honesta: esses números saem de uma ficha técnica coerente e de preços reais de mercado à época. **Não são promessa** — são o que a matemática devolve quando os dados de entrada são bons. O modo legado da planilha original marcava VPL de R$ 457.413,06 com os 7 erros; a diferença é o preço de contar certo.

---

## 9. Perguntas frequentes

**"Não sei meus custos, e agora?"**
Comece por um caso-base parecido com o seu e ajuste aos poucos. Para custos que você não domina (frete, energia, salários regionais), estime com honestidade e refine depois — a plataforma também pergunta pelo WhatsApp só o que for indispensável. Estimativa honesta vale mais que número inventado bonito.

**"O número é garantia de aprovação?"**
Não. A plataforma entrega um projeto **tecnicamente impecável** — o que elimina a causa de recusa de mais de 80% das planilhas (erros de cálculo e desenquadramento). A decisão final é do comitê de crédito, que ainda avalia garantias, certidões e histórico do proponente.

**"Posso simular sem CNPJ?"**
Sim. Informe CPF ou até prossiga sem documento — só perde o preenchimento automático de razão social e CNAE (que vem da consulta de CNPJ). Pessoa física, produtor rural e associação informal são bem-vindos na trilha.

**"Quanto custa usar?"**
A simulação e os documentos gerados na plataforma são gratuitos — é um produto público do ecossistema Tocantins 2045 (SICS, Unitins, UFT e FAPTO).

**"Funciona fora do Tocantins?"**
O foco é o Tocantins e o FNO, mas o motor enquadra qualquer UF: Goiás, Mato Grosso e Mato Grosso do Sul caem no FCO (Banco do Brasil); Maranhão, Bahia e Piauí no FNE (Banco do Nordeste). As vocações e o observatório territorial, porém, são tocantinenses.

**"Posso refazer a simulação quantas vezes quiser?"**
Sim — e deve. Teste preços pessimistas, aumente o investimento, atrase a produção. Melhor o projeto quebrar na tela do que no banco.

**"Não sei mexer em computador. Consigo assim mesmo?"**
A trilha foi desenhada para celular e a coleta assistida acontece por WhatsApp: você responde perguntas como numa conversa. E sempre pode pedir o acompanhamento técnico pelo botão do WhatsApp no final.

**"Os meus dados ficam salvos? E quem vê?"**
O projeto fica gravado na plataforma para gerar documentos e continuar a coleta. São dados do empreendimento que você levaria ao banco de qualquer forma — tratados com a mesma seriedade.

**"O que falta para o dinheiro entrar na conta?"**
A plataforma resolve a engenharia financeira. Do seu lado ainda ficam: 3 orçamentos formais de máquinas e obras (com CNPJ dos fornecedores), projeto arquitetônico com ART/RRT, certidões negativas (CND federal, estadual, FGTS) e licença ambiental prévia quando exigida.

**"O ICMS-ST ou a reforma tributária mudam meu projeto?"**
São blocos consultivos: mostram o impacto estimado sem alterar os números certificados do fluxo de caixa. Para operações interestaduais sujeitas a ST e para o horizonte pós-2033 do IVA dual, eles ajudam o seu contador e o analista a conversarem com dados na mão.

**"Posso levar o projeto a outro banco que não o Banco da Amazônia?"**
Pode. A Carta Consulta, o Projeto Definitivo e a planilha Excel servem para qualquer instituição — BNDES, Banco do Brasil (FCO), Banco do Nordeste (FNE), Pronampe ou editais de fomento. Só o arquivo e-FNO é específico do protocolo digital do BASA.

**"Sou gestor de prefeitura ou de agência. O que a plataforma me entrega?"**
Além de orientar os empreendedores do seu município, você ganha o Observatório Territorial: vocação econômica, tipologia PNDR e radar de oportunidades (emendas, convênios, portarias e FNO 2026) dos 139 municípios — insumo direto para captação de recursos e planejamento local.

---

## 10. Onde ir a seguir

- **Plataforma em produção:** [https://desenvolveto.ipexdesenvolvimento.cloud](https://desenvolveto.ipexdesenvolvimento.cloud) — abra no navegador do celular ou do computador e comece pela Trilha do Produtor.
- **Acompanhamento:** dentro da plataforma, o botão **"Receber acompanhamento no WhatsApp"** conecta você ao fluxo de suporte e revisão técnica.
- **Documentação técnica e API:** no próprio endereço de produção, `/docs` (Swagger) e `/redoc`. O código-fonte e as auditorias completas estão no repositório `rafaloct/argon-viabilidade-grafos` e no [Vault de Conhecimento](./vault/INDEX_VAULT.md).
- **Gestores públicos e agências:** o Observatório Territorial (139 municípios, vocações e radar de oportunidades FNO/editais) e o radar de incentivos estaduais estão disponíveis no modo técnico da mesma plataforma.

O Desenvolve TO não substitui o analista, o contador ou o técnico da sua agência — ele prepara você para chegar a todos eles com um projeto que já nasceu de pé.

---

*Plataforma Desenvolve TO — Tocantins 2045 · Consórcio SICS · Unitins · UFT · FAPTO · Motor Argon Viability Graph*

*Autor e mantenedor: Rafael Luciano da Silva*
