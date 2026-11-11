# 03. Guia Sistemático de Preenchimento e Prevenção de Falhas

## 1. A Revolução do MVPS: De 197 Células para 22 Nós Essenciais

O preenchimento de projetos de financiamento para fundos constitucionais (FNO/FCO) e bancos de desenvolvimento historicamente enfrentava um abismo de fricção: planilhas com centenas de células desprotegidas, onde a alteração inadvertida de uma fórmula quebrava os balanços dos anos seguintes.

O **Desenvolve TO** introduz o conceito de **Conjunto Mínimo de Entradas Viáveis (MVPS — Minimum Viable Project Inputs)**:

| Camada de Dados | Quantidade Original | Abordagem no Desenvolve TO |
| :--- | :--- | :--- |
| **Nós-Raiz Manuais** | 197 células | **Apenas 22 parâmetros essenciais** inseridos pelo usuário ou pré-carregados via presets |
| **Nós Enriquecidos por Conectores** | 0 automatizados | **175 parâmetros inferidos** via BrasilAPI (CNPJ, CNAE, Setor, Município, UF, Fundo, Impostos) |
| **Nós Derivados Topologicamente** | 1.187 fórmulas frágeis | **1.187 nós calculados determinísticamente** pelo motor DAG em milissegundos |

---

## 2. Dicionário dos 22 Nós-Raiz do MVPS

Os 22 inputs mínimos necessários para avaliar a viabilidade completa e emitir a documentação bancária dividem-se em 6 clusters lógicos:

### Cluster 1: Identificação, Localização e Vínculo Estratégico
1. `cnpj_ou_cpf`: Documento do proponente. Se informado, aciona a BrasilAPI para preencher razão social, município e setor.
2. `razao_social`: Nome empresarial para cabeçalho da Carta Consulta e protocolo.
3. `municipio`: Cidade de implantação no Tocantins (cruza com prioridades PNDR).
4. `uf`: Unidade federativa (define competência constitucional: TO = FNO; GO/MT/MS/DF = FCO; MA/BA/PI = FNE).
5. `setor`: `INDUSTRIA`, `AGROPECUARIA`, `COMERCIO`, `SERVICOS` ou `INOVACAO_CTI`.
6. `possui_inovacao_pdi`: Booleano que qualifica o projeto para linhas FINEP Inovacred ou FNO Inovação.
7. `vetor_tocantins_2045_code`: Código do vetor do Planejamento 2045 ao qual o empreendimento se conecta.

### Cluster 2: Capacidade Instalada, Produto e Ramp-Up de Receita
8. `produto_principal`: Nome do item principal produzido/comercializado (ex.: "Charque Bovina (kg)").
9. `capacidade_instalada_anual_kg`: Volume físico total no ponto ótimo de engenharia (100%).
10. `preco_venda_principal_kg`: Preço unitário líquido de fábrica (R$/unidade ou R$/kg).
11. `subproduto_nome`: Nome do subproduto aproveitado (ex.: "Ossos e Farinha Residual").
12. `preco_venda_subproduto_kg`: Preço unitário de venda do subproduto.
13. `curva_ocupacao_capacidade`: Vetor de 6 a 10 valores decimais entre 0.0 e 1.0 representando o ramp-up de produção anual (ex.: `[0.50, 0.60, 0.70, 0.80, 0.90, 0.90]`).

### Cluster 3: Ficha Técnica Unitária (Insumos e Energia)
14. `coef_materia_prima_por_kg`: Rendimento industrial do insumo principal (ex.: 1.54 kg de ponta de agulha por 1 kg de charque).
15. `preco_materia_prima_kg`: Custo unitário do insumo primário (R$/kg).
16. `coef_mat_secundario_por_kg`: Insumo auxiliar (ex.: 0.02 kg de sal grosso por kg).
17. `preco_mat_secundario_kg`: Custo do insumo secundário.
18. `consumo_energia_cap_plena_kwh`: Consumo anual de eletricidade a 100% de capacidade.
19. `tarifa_energia_kwh`: Custo da tarifa industrial vigente no Tocantins (Energisa TO).

### Cluster 4: Quadro de Pessoal e Mão de Obra
20. `quadro_pessoal`: Lista de cargos contendo quantidade, salário-base mensal e segregação entre mão de obra direta (MOD - custo de produção) e indireta (MOI - despesa administrativa).

### Cluster 5: Investimento Fixo (CAPEX)
21. `itens_investimento_fixo`: Relação de máquinas, veículos, móveis e obras civis a realizar, com seus valores venais e vidas úteis fiscais.

### Cluster 6: Financiamento e Contrapartida
22. `parametros_financiamento`: Prazo total (anos), carência (meses), taxa de juros nominal (% a.a.) e percentual pretendido de financiamento (ex.: 80% do FNO e 20% próprio).

---

## 3. As 5 Grandes Armadilhas que Causam Recusa Bancária (e Como o Motor as Evita)

Ao analisar centenas de propostas reprovadas em comitês de crédito do Banco da Amazônia e Banco do Brasil, identificamos 5 armadilhas recorrentes:

```mermaid
flowchart TD
    subgraph Erros["Falhas Comuns em Planilhas Manuais"]
        E1["1. Quebra de Usos e Fontes<br/>Fontes < Usos no Ano 0"]
        E2["2. Ramp-up Irreal<br/>100% de produção no Ano 1"]
        E3["3. Asfixia por Giro Negligenciado<br/>Projetar apenas máquinas e esquecer estoques"]
        E4["4. Superestimar Prazo de Amortização<br/>Parcela da dívida superior ao EBITDA"]
        E5["5. Confundir Margem Bruta com Lucro Líquido<br/>Omitir impostos por dentro e encargos de folha"]
    end

    subgraph Solucoes["Garantias Algorítmicas do Desenvolve TO"]
        S1["Verificação Automática da Invariante Contábil<br/>Usos ≡ Fontes forçado por construção no DAG"]
        S2["Validação Obrigatória de Curva de Partida<br/>Mínimo de 6 anos com ocupação gradativa"]
        S3["Cálculo Exato da NCG pelo Ciclo Financeiro<br/>Financiamento de Giro Associado incluso no FNO"]
        S4["Análise Dinâmica de Cobertura da Dívida (ICSD)<br/>Alerta se Fluxo Livre < 1,2x Amortização"]
        S5["DRE Projetada com Regime Tributário Completo<br/>PIS, COFINS, ICMS, IRPJ, CSLL e Encargos de 13º"]
    end

    E1 --> S1
    E2 --> S2
    E3 --> S3
    E4 --> S4
    E5 --> S5
```

---

## 4. O Algoritmo de Detecção de Dados Faltantes (`detect_missing_human_inputs`)

Antes de gerar relatórios ou solicitar dados ao empreendedor, a função `detect_missing_human_inputs(inputs)` varre os nós-raiz.

- Se o `cnpj_ou_cpf` estiver preenchido, o motor executa `enrich_from_cnpj()` e resolve automaticamente:
  - `razao_social`
  - `municipio`
  - `uf`
  - `setor` (via mapeamento CNAE Fiscal)
- Apenas os parâmetros intrinsecamente negociais que permanecerem vazios (ex: valor das máquinas ou capacidade desejada) são consolidados em uma lista de perguntas objetivas enviadas via **n8n / WhatsApp (Evolution API)**.

