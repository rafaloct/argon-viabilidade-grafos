# Recriação das telas do Desenvolve TO

Protótipo: https://www.figma.com/design/CCeUYJnZHyIwGRbcNtN2KU
Antes e depois: `docs/evidence/recriacao-telas/` (computador 1280x900, celular 360x780).

## Fonte, tela e estado

"Implementada" quer dizer que a tela mostra dado lido pelo servidor. Nada aqui
liga fonte nova: o que o servidor não entrega aparece como lacuna.

| Fonte | Onde aparece | O que o servidor entrega | Estado |
|---|---|---|---|
| **CONAB (fonte prioritária)** | Ficha do município, Preços e custos; primeira em De onde vêm os dados | `/costs/references`: três valores fixos no código, para Palmas, Porto Nacional e Gurupi. Com `CONAB_REFERENCIAS_ATIVA`, `/territorial/municipalities/{n}/conab` lê preço, custo e safra dos arquivos da CONAB, na ficha e no simulador | Leitura real pronta, desligada até a resposta da CONAB; sem ela, valor gravado |
| Transferegov, emendas e programas | Listas, mapa, fichas | `/territorial/opportunities`, com hora da leitura em `feed.fontes` | Implementada |
| Portal da Transparência | Lista Emendas, fichas | Idem | Implementada |
| Diário Oficial do Estado | Lista Diário | Idem | Implementada |
| SICOR (Banco Central) | Ficha do município, Crédito rural | `/territorial/municipalities/{n}/credito-rural`: custeio, investimento, área, produtos, ano, hora, cópia antiga | Implementada |
| PNCP | Ficha do município, Preços e custos | `/costs/references`: três custos fixos no código. Compras abertas na tela da equipe, por `/territorial/compras-abertas` (`PNCP_COMPRAS_ATIVA`, desligada por padrão) | Parcial: valor gravado no app; compras na equipe, desligadas |
| CODEVASF | De onde vêm os dados | Citada em registros do cadastro. Obras na tela da equipe, por `/territorial/codevasf` (`CODEVASF_OBRAS_ATIVA`, desligada por padrão) | Parcial: só cadastro no app; obras na equipe, desligadas |
| Embrapa | Tela da equipe; De onde vêm os dados | `/interno/agro/*`, com acesso, desligado por padrão | Só na equipe |
| Obrasgov | Camadas, ficha, De onde vêm os dados | Só as obras ligadas à CODEVASF, na tela da equipe, desligadas por padrão | Lacuna mostrada no app |
| Siconfi | Ficha, De onde vêm os dados | Nada | Lacuna mostrada |
| CAPAG | Ficha, De onde vêm os dados | Só texto de regra do FINISA; não há a nota do município | Lacuna mostrada |
| MapBiomas | Camadas, ficha, De onde vêm os dados | Nada; exige conta | Lacuna mostrada |
| INPE | Camadas, ficha, De onde vêm os dados | Nada | Lacuna mostrada |
| ANA | Camadas, ficha, De onde vêm os dados | Só a exigência de outorga no checklist | Lacuna mostrada |

## Estados por tela

| Tela | Carregando | Vazio | Erro | Fonte e data |
|---|---|---|---|---|
| Radar | Contorno da lista | "Nada com essa busca", com limpar filtros | "O Radar não respondeu", com tentar de novo | "Entenda os números" e "De onde vêm os dados" |
| Município | Por seção | "Sem registro", sem virar zero | Por seção, com o nome do que falhou | Em cada seção |
| Oportunidade | Do Radar | "não informado" por campo | Do Radar | Ao pé da ficha |
| Camadas | Não se aplica | "Sem cor" | Não se aplica | Lista as camadas que não existem |
| Simulador ("E se…?") | "Recalculando cenário…" | Mostra o projeto de hoje | Com tentar de novo | Conta do motor, com os números digitados |

O crédito rural distingue quatro casos: fonte fora, parte da fonte fora, sem
registro no ano e cópia antiga.

## Decisões

- Sai o visual escuro de traço grosso; entram fundo claro e superfícies planas.
- Cores e letras da identidade TrioVia. O mapa usa um só tom, do claro ao escuro.
- "Procurar" no lugar de "Abertas": a base não garante que a chamada está aberta.
- "Indicou" no lugar de "enviou": emenda indicada não é emenda paga.
- Ordem do mapa fixa (cor, divisa, autores). Uma cor por vez, porque duas
  escalas sobrepostas não se leem.
- As vocações novas do PR #157 ficaram de fora: são regra de negócio, não tela.
- Do PR #157 vieram a rota da foto oficial, a ficha e a impressão da equipe.
- Os documentos impressos (`src/documents.py`) mantêm a letra antiga.

## Lacunas do backend

1. Corrigido: Porto Nacional estava com o código 1718207, que o SIDRA/IBGE
   informa como "inexistente ou extinto". O certo é 1718204. Os outros códigos
   em uso foram conferidos com a lista do IBGE (139 municípios), sem divergência.
2. Os valores de CONAB e PNCP são constantes no código, e os links vão para a
   página geral. O PR #160 já achou preços que não batem com o arquivo oficial
   da CONAB. Pelo SIDRA
   de 2024, Porto Nacional dá R$ 1.623 por tonelada de soja e R$ 882 de milho; o
   código traz R$ 2.100 e R$ 970. Não alterei: calibram um caso de referência.
   Precisam de conferência antes de sustentar um projeto.
3. O resultado do motor não informa versão nem hora do cálculo.
