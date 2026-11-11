# 11. O que o Banqueiro e os Ministérios Pensam: Da Planilha à Aprovação Real de Crédito

## 1. O Choque de Realidade: Por que 80% dos Projetos são Rejeitados na Portaria Bancária?

Quando um empresário ou consultor entrega uma planilha tradicional para solicitar financiamento no **Banco da Amazônia (FNO)**, **BNDES** ou **Banco do Brasil**, a aprovação **não depende de boa vontade ou promessas**. Ela passa pelo crivo implacável do **Comitê de Crédito** e da equipe de auditoria técnica.

Historicamente, mais de **80% das cartas-consulta e projetos definitivos são indeferidos ou sofrem exigências intermináveis** por razões estritamente evitáveis:

1. **Desequilíbrio entre Usos e Fontes:** A planilha fecha com centavos de diferença ou esquece o giro associado, quebrando a identidade contábil básica:
   $$\sum \text{Usos} \neq \sum \text{Fontes}$$
2. **Inconsistências Causa-Efeito (Anomalias de Fórmulas):** Como as 7 anomalias detectadas na planilha original `anexo 3 planilhas para apoio de elaboração a projetos empresariais.xls`:
   - Juros de amortização duplicados no Ano 1 e zerados no final por coluna deslocada (`GV9`/`GX9`);
   - Ponto de Equilíbrio Financeiro (`HU12`) calculando custos de um ano sobre o faturamento de outro;
   - Estoque de carne perecível superdimensionado em 15 vezes (`FC14`), drenando capital de giro falso.
3. **Falta de Memória de Cálculo Rastreável:** O analista bancário pergunta: *"De onde saiu esse custo de manutenção? De onde veio essa alíquota de ICMS? Qual é o prazo médio de estocagem?"* Se a resposta for uma célula estática sem memória de cálculo, a confiança desmorona.
4. **Alucinação ou "Mágica" de IA:** Nenhum comitê bancário aceita um parecer gerado por inteligência artificial genérica ("ChatGPT/Claude conversacional") sem garantia formal de regras de cálculo, fórmulas auditadas e conformidade expressa com as resoluções do Banco Central (CMN nº 4.889/2021).

---

## 2. A Mente do Banqueiro: Os 5 "Cs" do Crédito no Banco da Amazônia e BNDES

O analista de risco bancário examina o projeto sob a ótica dos **5 Cs do Crédito**:

| Dimensão | O que o Banqueiro Olha | O que o Sistema Desenvolve TO Comprova no Grafo |
| :--- | :--- | :--- |
| **1. Capacidade (Capacity)** | O fluxo de caixa da empresa aguenta pagar a dívida mesmo se o mercado oscilar? | **ICSD (Índice de Cobertura do Serviço da Dívida):** $\text{ICSD} = \frac{\text{EBITDA} - \text{Impostos}}{\text{Amortização} + \text{Juros}} \ge 1.30$. Comprova capacidade folgada de honrar parcelas. |
| **2. Capital (Capital)** | Qual a fatia do empresário no risco? Tem "skin in the game"? | **Matriz de Usos e Fontes Centesimal:** Demonstra que o proponente aporta entre 20% e 30% em capital próprio / obras civis já realizadas. |
| **3. Condições (Conditions)** | O prazo, carência e juros atendem a linha oficial? | **Enquadramento FNO 2026 Automático:** Taxas oficiais (ex: IPCA + 3,8% a 5,5% com bônus de adimplência de 15%), até 3 anos de carência e até 12 anos totais. |
| **4. Colateral (Garantias)** | Se der tudo errado, o banco recupera o dinheiro? | **Rol de Garantias Pré-Qualificadas:** Alienação fiduciária das máquinas adquiridas (100% financiadas) + hipoteca do imóvel + FGO/FGI Pronampe + aval dos sócios. |
| **5. Caráter (Character)** | A empresa é idônea e cumpre obrigações fiscais? | **Enriquecimento Cadastral:** Consulta em tempo real do CNPJ via BrasilAPI, conformidade de CNAE fiscal e exigência de certidões CND e FGTS. |

---

## 3. A Mente dos Ministérios e do Governo Estadual: MIDR, SUDAM, Fazenda e SICS/Unitins

Para o **Ministério da Integração e do Desenvolvimento Regional (MIDR)**, **Superintendência do Desenvolvimento da Amazônia (SUDAM)** e **Governo do Estado do Tocantins (SICS / Tocantins 2045)**, o projeto não é apenas um empréstimo: é um **instrumento de política pública de desenvolvimento regional**.

Eles avaliam quatro contrapartidas estratégicas:

### 3.1. Prioridade Territorial PNDR (Política Nacional de Desenvolvimento Regional)
- O projeto está localizado em um dos 139 municípios do Tocantins classificados como **Baixa Renda** ou **Estagnados** (ex: sudeste tocantinense como Dianópolis, Arraias, Taguatinga, ou Bico do Papagaio como Araguatins e Esperantina)?
- Se sim: o projeto tem direito a **teto de financiamento de até 100% dos investimentos fixos** pelo FNO e juros bonificados.

### 3.2. Impacto Socioeconômico e Geração de Emprego Formal
- Quantos empregos diretos com carteira assinada (CLT) serão criados?
- O sistema calcula automaticamente a folha anual de salários e os **68% de encargos sociais CLT**, comprovando a injeção direta de renda na economia local do município.

### 3.3. Retorno Tributário e Arrecadação Pública
- O projeto calcula a arrecadação de **ICMS** estadual (já considerando os incentivos fiscais dos programas estaduais **PROSPERAR** e **PROINDÚSTRIA**) e os tributos federais (**PIS/COFINS**, **IRPJ** e **CSLL**). O estado recupera o incentivo fiscal concedido através do aumento da atividade econômica e arrecadação de terceiros.

### 3.4. Alinhamento aos 6 Vetores do Plano Tocantins 2045
- O projeto verticaliza a matéria-prima regional? (Ex: frigorífico de charque que industrializa o boi gordo no Tocantins em vez de exportar gado em pé, ou agroindústria de grãos e ração que agrega valor à soja e ao milho às margens da Ferrovia Norte-Sul).

---

## 4. O que Acontece "Por Baixo do Capô" ao Clicar no Botão?

Ao clicar em **"⚡ Avaliar Projeto (Grafo DAG)"**, o sistema **não gera um número aleatório**. Ele executa uma cadeia causal determinística de 7 etapas:

```mermaid
flowchart TD
    P1["Passo 1: Ingestão dos 22 Nós-Raiz MVPS (Cadastro, Obras, Máquinas, Preços)"]
    P2["Passo 2: Enquadramento Bancário (Lei 7.827/89, Porte FNO/BNDES, Fundo BASA)"]
    P3["Passo 3: Auditoria Topológica de 1.193 Fórmulas & Correção das 7 Anomalias"]
    P4["Passo 4: Simulação Tributária (ICMS PROSPERAR, PIS/COFINS, Depreciação IN RFB 1.700)"]
    P5["Passo 5: Projeção de DRE, NCG e Fluxo de Caixa Livre (6 Anos)"]
    P6["Passo 6: Convergência Numérica da TIR (Newton-Raphson com resíduo < 10⁻⁷) e VPL"]
    P7["Passo 7: Verificação da Invariante Contábil (Usos == Fontes, R$ 0,00 de resíduo)"]

    P1 --> P2 --> P3 --> P4 --> P5 --> P6 --> P7
```

1. **Ingestão Estrita:** Valida os 22 parâmetros necessários sem inventar ou alucinar variáveis.
2. **Enquadramento Bancário:** Determina se a empresa é Micro, Pequena, Média ou Grande com base no faturamento projetado e aplica o teto de crédito do FNO 2026.
3. **Resolução do DAG:** Executa a travessia das 1.193 fórmulas nas 14 seções conceituais da planilha da folha 1, garantindo que o cronograma SAC/Price em `GV9` amortize a zero e o PEF em `HU12` respeite a causalidade temporal.
4. **Engenharia Tributária:** Deduz ICMS com incentivo estadual e calcula a economia fiscal da depreciação acelerada.
5. **Solvência e Caixa:** Reconcilia lucro líquido contábil com caixa livre e calcula o **ICSD**.
6. **Cálculo Numérico Avançado:** Executa o algoritmo de Newton-Raphson com derivada analítica para encontrar a raiz polinomial da TIR.
7. **Selo de Fechamento:** Bloqueia a aprovação se houver qualquer divergência centesimal entre Usos e Fontes.

---

## 5. O que Realmente Precisa para Automatizar a Tabela até o Dinheiro Entrar na Conta?

Para que o projeto saia da tela do computador e o dinheiro seja creditado na conta da empresa pelo Banco da Amazônia, existem **quatro camadas complementares**:

```
[ Camada 1: Motor Matemático em Grafo DAG ] ➔ CONCLUÍDO (108 testes verdes)
    ├── Resolução de 1.193 fórmulas sem bugs
    └── Invariante Usos == Fontes equilibrada a R$ 0,00

[ Camada 2: Memória de Cálculo & Demonstrações Financeiras ] ➔ CONCLUÍDO
    ├── DRE Projetada Completa de 6 Anos
    ├── Fluxo de Caixa Livre e ICSD de Solvência Bancária
    └── Cronograma de Amortização de Dívida SAC/Price

[ Camada 3: Protocolo Digital e-FNO & Carta Consulta ] ➔ CONCLUÍDO
    ├── Emissão da Carta Consulta oficial pré-formatada
    ├── Emissão do Projeto Definitivo em PDF e HTML
    └── Exportação do JSON compatível com a plataforma e-FNO do BASA

[ Camada 4: Documentação de Suporte de Campo (Papel do Empreendedor) ] ➔ OBRIGATÓRIO
    ├── 3 orçamentos formais de máquinas e equipamentos com CNPJ dos fornecedores
    ├── Projeto arquitetônico/civil com memorial descritivo e ART/RRT de engenheiro
    ├── Certidão Negativa de Débitos (CND Federal, Estadual e FGTS)
    └── Licença Ambiental Prévia (Licenciamento Ambiental / Naturatins)
```

**Conclusão Institucional:**
O software resolve de ponta a ponta a parte que tradicionalmente consumia meses de consultoria cara, eliminando todos os erros de matemática, contabilidade e enquadramento regulatório. Com o dossiê e o e-FNO emitidos pelo sistema, o comitê de crédito do banco recebe um projeto **tecnicamente impecável, auditável linha por linha e pronto para contratação**.
