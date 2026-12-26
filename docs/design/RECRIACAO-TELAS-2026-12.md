# Recriação das telas do Desenvolve TO

Protótipo: https://www.figma.com/design/CCeUYJnZHyIwGRbcNtN2KU
Antes e depois: `docs/evidence/recriacao-telas/` (computador 1280x900, celular 360x780).

## Fonte, tela e estado

"Implementada" quer dizer que a tela mostra dado lido pelo servidor. Nada aqui
liga fonte nova: o que o servidor não entrega aparece como lacuna.

| Fonte | Onde aparece | O que o servidor entrega | Estado |
|---|---|---|---|
| Transferegov, emendas e programas | Listas, mapa, fichas | `/territorial/opportunities`, com hora da leitura em `feed.fontes` | Implementada |
| Portal da Transparência | Lista Emendas, fichas | Idem | Implementada |
| Diário Oficial do Estado | Lista Diário | Idem | Implementada |
| SICOR (Banco Central) | Ficha do município, Crédito rural | `/territorial/municipalities/{n}/credito-rural`: custeio, investimento, área, produtos, ano, hora, cópia antiga | Implementada |
| CONAB | Ficha do município, Preços e custos | `/costs/references`: três valores fixos no código. A leitura dos arquivos da CONAB está no PR #160, desligada | Parcial: valor gravado |
| PNCP | Ficha do município, Preços e custos | `/costs/references`: três custos fixos no código. Compras abertas estão no PR #159, desligadas | Parcial: valor gravado |
| CODEVASF | De onde vêm os dados | Citada em registros do cadastro. Obras estão no PR #158, desligadas | Parcial: só cadastro |
| Embrapa | Tela da equipe; De onde vêm os dados | `/interno/agro/*`, com acesso, desligado por padrão | Só na equipe |
| Obrasgov | Camadas, ficha, De onde vêm os dados | Nada na `main` (é a fonte do PR #158) | Lacuna mostrada |
| Siconfi | Ficha, De onde vêm os dados | Nada | Lacuna mostrada |
| CAPAG | Ficha, De onde vêm os dados | Só texto de regra do FINISA; não há a nota do município | Lacuna mostrada |
| MapBiomas | Camadas, ficha, De onde vêm os dados | Nada; exige conta | Lacuna mostrada |
| INPE | Camadas, ficha, De onde vêm os dados | Nada | Lacuna mostrada |
| ANA | Camadas, ficha, De onde vêm os dados | Só a exigência de outorga no checklist | Lacuna mostrada |
| "vital" | Fora da tela | Nenhuma fonte com esse nome. A única ocorrência é o adjetivo "elo vital" em `src/sheet_sections.py` | A definir |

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

1. A referência da CONAB e a do PNCP para Porto Nacional usam o código 1718207;
   o do IBGE é 1718204. Por isso não aparecem na ficha desse município.
2. Os valores de CONAB e PNCP são constantes no código, e os links vão para a
   página geral. O PR #160 já achou preços que não batem com o arquivo oficial
   da CONAB. Precisam de conferência antes de sustentar um projeto.
3. O resultado do motor não informa versão nem hora do cálculo.
