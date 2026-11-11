# 02. Plano Estratégico Tocantins 2045 e Matriz Territorial

## 1. Linhagem Histórica: De 1993 a 2045

A plataforma **Desenvolve TO** não é apenas um software de cálculo financeiro isolado: ela é o motor algorítmico desenhado para materializar as teses centrais de desenvolvimento socioeconômico do Estado do Tocantins, conectando o planejamento governamental à concessão real de crédito produtivo.

```
+-----------------------------------------------------------------------------------+
| 1993–2010: Plano Estratégico (ASPLAN / T2D00003.pdf)                              |
| Tese da Reestruturação Social Produtiva (Eixo Vertical + Eixo Horizontal)        |
+-----------------------------------------------------------------------------------+
                                         │
                                         ▼
+-----------------------------------------------------------------------------------+
| 2026: Camada Empírica Atual (FNO, FCO, BNDES, Pronampe, FAPTO, Unitins, UFT)     |
| Diagnóstico de Campo, FNO Palmas e Micro-regiões Produtivas                       |
+-----------------------------------------------------------------------------------+
                                         │
                                         ▼
+-----------------------------------------------------------------------------------+
| 2045: Planejamento Estratégico de Longo Prazo (SICS + Unitins + UFT + FAPTO)     |
| Diversificação, Complexidade Econômica, Bioeconomia e Transição Sustentável       |
+-----------------------------------------------------------------------------------+
```

---

## 2. A Matriz Fundacional: O Plano de 1993 (ASPLAN)

Em 1993, a Assessoria de Planejamento do Governo do Tocantins (ASPLAN) formulou o documento que balizou a criação da infraestrutura física do estado:

### O Eixo Vertical (Competitividade Externa)
- Foco na logística pesada de escoamento para mercados globais.
- Integração da **Ferrovia Norte-Sul (FNS)**, da **Hidrovia Tocantins-Araguaia** e dos eixos rodoviários transversais **BR-235** e **BR-242**.
- **Impacto Econômico:** Redução de até **US$ 30 por tonelada** no frete em direção ao Porto de Itaqui (São Luís/MA), viabilizando o agronegócio de grãos em escala mundial.

### O Eixo Horizontal (Inclusão Social e Emprego)
- Foco na agroindustrialização interna e agregação de valor local.
- **Tese Central (pág. 42/46):** A transformação industrial primária (abate de carnes, processamento de pescado, moagem de grãos, laticínios) **eleva em +70% a geração de empregos diretos e indiretos** em comparação à exportação de commodities in natura.
- **PROGER-TO:** Programa desenhado com metodologia da FAO para gerar 50.000 empregos em 1.000 unidades cooperativas/comunitárias a um custo de apenas **US$ 1.000 por posto de trabalho gerado**.

### Os Quatro Pilares Institucionais (pág. 36)
1. **Conselho Estadual e Conselhos Regionais de Desenvolvimento:** Governança territorial descentralizada.
2. **Companhia Estadual de Desenvolvimento:** Braço de estruturação de ativos econômicos.
3. **Banco de Desenvolvimento do Tocantins:** Instrumento financeiro desenhado para alavancar em até 15 vezes o capital social do estado em crédito produtivo.
4. **Fundação de Geociências e Economia Aplicada + UNITINS:** A Universidade Estadual do Tocantins estabelecida como o grande centro difusor de tecnologia, pesquisa aplicada e capacitação técnica para os pequenos e médios empreendedores locais (pág. 43).

---

## 3. Os 6 Vetores Estratégicos Integrados no Grafo

A tabela `viabilidade_graph.strategic_vectors` (e seu fallback nativo em `src/territorial.py`) categoriza cada projeto avaliado em um dos vetores de desenvolvimento:

| Código do Vetor | Horizonte | Título Oficial | Diretriz Estrutural e Impacto Regional |
| :--- | :--- | :--- | :--- |
| `TO1993_EIXO_VERTICAL_LOGISTICA` | 1993–2010 | Corredor Logístico Intermodal FNS / Hidrovia | Projetos adjacentes aos terminais ferroviários (Porto Nacional, Palmeirante, Gurupi) voltados ao transporte e armazenagem de grãos e minérios. |
| `TO1993_EIXO_HORIZONTAL_AGROINDUSTRIA` | 1993–2010 | Verticalização Agropecuária e Emprego | Frigoríficos, laticínios, beneficiamento de couro e subprodutos que ampliam o emprego local em mais de 70% per capita. |
| `TO1993_DESCENTRALIZACAO_REGIONAL` | 1993–2010 | Interiorização do Desenvolvimento e Cidades Médias | Distribuição espacial para conter o êxodo rural e fortalecer polos como Dianópolis, Guaraí, Araguatins e Colinas. |
| `TO2045_DIVERSIFICACAO_SOFISTICACAO` | 2026–2045 | Diversificação e Sofisticação Econômica | Transição de complexidade econômica (produtos de maior conteúdo tecnológico, química verde, insumos biológicos e serviços digitais). |
| `TO2045_AGREGACAO_VALOR_REGIONAL` | 2026–2045 | Agroindústria 4.0 e Arranjos Produtivos Locais | Rastreabilidade animal, carnes especiais, derivados nobres de soja/milho e piscicultura intensiva nos reservatórios do Tocantins. |
| `TO2045_SUSTENTABILIDADE_TRANSICAO` | 2026–2045 | Sustentabilidade, Bioeconomia e Energia Solar | Geração distribuída fotovoltaica, bioenergia a partir de resíduos, créditos de carbono florestal e agricultura de baixo carbono (Plano ABC+). |

---

## 4. Matriz Territorial dos 139 Municípios do Tocantins

O motor analisa o município informado e cruza com a **Política Nacional de Desenvolvimento Regional (PNDR)** e as prioridades do **Fundo Constitucional de Financiamento do Norte (FNO)**:

```mermaid
graph LR
    subgraph Regioes["Macro-Regiões Produtivas do Tocantins"]
        BICO["1. Bico do Papagaio (Norte)<br/>Araguatins, Tocantinópolis, Augustinópolis<br/>• Vocação: Fruticultura, Pecuária de Leite, Comércio"]
        CENTRONORTE["2. Centro-Norte & Ferrovia<br/>Araguaína, Colinas, Guaraí<br/>• Vocação: Frigoríficos Bovinos, Grãos, ZPE"]
        CENTRO["3. Região Central & Capital<br/>Palmas, Porto Nacional, Paraíso<br/>• Vocação: Serviços Avançados, Esmagamento de Grãos, Indústria Leve"]
        SUL["4. Região Sul<br/>Gurupi, Formoso do Araguaia, Alvorada<br/>• Vocação: Bacia Arrozeira, Soja, Calcário, Confinamento"]
        SUDESTE["5. Sudeste & Serras Gerais<br/>Dianópolis, Taguatinga, Natividade<br/>• Vocação: Fruticultura Irrigada, Ecoturismo, Energia Solar"]
        JALAPAO["6. Jalapão<br/>Mateiros, Ponte Alta, São Félix<br/>• Vocação: Turismo Sustentável, Biojoias (Capim Dourado), Agroecologia"]
    end

    subgraph BeneficiosFNO["Diferenciais de Fomento FNO / PNDR"]
        PRIORITARIO["Municípios de Baixa / Média Renda PNDR<br/>• Financiamento de até 100% dos Itens Fixos<br/>• Bônus de Adimplência de até 15% nas Taxas<br/>• Prazos de até 12 a 20 Anos"]
        CAPITAIS["Pólos Desenvolvidos (Palmas / Araguaína)<br/>• Financiamento de 80% dos Itens Fixos<br/>• Exigência de 20% de Contrapartida Própria"]
    end

    BICO --> PRIORITARIO
    SUDESTE --> PRIORITARIO
    JALAPAO --> PRIORITARIO
    CENTRONORTE --> PRIORITARIO
    SUL --> PRIORITARIO
    CENTRO --> CAPITAIS
```

### Oportunidade Estratégica: Alinhamento Automático do Projeto
Quando o usuário seleciona um município prioritário (ex.: Araguatins ou Dianópolis), o motor do **Desenvolve TO**:
1. Informa na Carta Consulta que o projeto está em **Município Prioritário da PNDR**.
2. Eleva o limite máximo financiável pelo FNO para **100% dos investimentos fixos e até 30% do giro associado**.
3. Adiciona automaticamente a justificativa regional de fixação de mão de obra e elevação do IDH municipal para avaliação pelo Banco da Amazônia.

