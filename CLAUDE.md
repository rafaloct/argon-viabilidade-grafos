# CLAUDE.md: diretrizes permanentes de interface

O contrato geral do projeto (motor, infraestrutura, segredos, branches) está em
[AGENTS.md](AGENTS.md). Este arquivo vale para qualquer mudança de tela. O porquê
de cada escolha está em
[docs/design/IDENTIDADE-CAPIM-DOURADO.md](docs/design/IDENTIDADE-CAPIM-DOURADO.md).

## 1. Tokens

Dois arquivos guardam os mesmos valores: `:root` em `src/static_index.html` e
`apps/desenvolve_to_flutter/lib/cerrado.dart`. Mudou um, mude o outro. Não escreva
cor, canto ou sombra solta na tela.

| Token | Valor | Uso |
|---|---|---|
| Solo | `#8A3F20` | foco do teclado, passo concluído |
| Vereda | `#1B4D4F` (escura `#123638`) | botão, aba ativa, título; a escura é a abertura |
| Araguaia (rio) | `#1D5B7E` | informação e escala do mapa de investimento |
| Dourado | `#D49B2A` | só fio de 1 ou 2 px; nunca fundo nem texto sobre claro |
| Areia | `#F3F2EC` | fundo da página; conteúdo em branco |
| Texto | `#231B15`, `#4A443A`, `#5F594C` | principal, secundário, apoio |
| Alerta e perigo | `#7A4E0A`, `#A8321A` | sempre com palavra, nunca só a cor |

- **Tipografia:** Fraunces em título; Plus Jakarta Sans no resto. Só tamanho da
  escala: na web `--text-xs` a `--text-2xl`; no app 12, 13, 14, 15, 16, 17, 19,
  22, 24, 28 e 34. Nada abaixo de 12 px. Teste reprova tamanho solto.
- **Números:** algarismos de largura igual (`tabular-nums` na web, `cifra()` no
  app), à direita na tabela. Valor e “R$” não se separam na quebra de linha.
- **Espaço:** em peça nova, múltiplos de 4 px (4, 8, 12, 16, 24, 32).
- **Canto:** 2 px em marca e barra, 4 px no resto. Círculo só em foto e marcador.
- **Sombra:** só no que passa por cima da página. O resto se separa por fio.

## 2. Acessibilidade: WCAG AA, medida

- Contraste de 4,5:1 em texto e 3:1 em texto grande, contorno e foco. Meça; não
  estime.
- Tudo funciona por teclado, com foco visível. Painel que cobre a página prende o
  foco, fecha com Esc e devolve o foco a quem abriu.
- Todo controle tem nome. Desenho (mapa, gráfico) tem lista ou tabela equivalente.
- Alvo de toque de 48 por 48.
- Em 360 px: nada cortado, sem reticências e sem rolagem lateral.
- Impressão: preto no branco, sem menu, mapa ou botão. O resumo cabe em 1 folha A4.

## 3. Arquitetura

- **App Flutter** (`/`): tela pública. **Web legado** (`/equipe`, `/legado`): tela
  da equipe. Os dois leem a mesma API.
- **Compartilhado, em um lugar só:** cálculo e regra de crédito no motor (`src/`);
  municípios, vocações e oportunidades na API; fotos em `/static/parlamentares`;
  impressão em `/equipe#folha-municipio=…` e `/equipe#folha-oportunidade=…`.
- **Não duplicar:** nenhuma regra financeira, vocação ou classificação nova na
  tela. Se falta um dado, a API entrega.
- **Duplicado de propósito, com teste:** tokens e agrupamento dos marcadores.
- Tela nova de público vai para o Flutter. O legado recebe correção e o que é só
  da equipe.

## 4. Proibições

- Pílula, chip, KPI ou aba nova. Se parecer necessário, pare e justifique no PR.
- Grafismo indígena, cópia de cestaria ou trançado, símbolo sagrado, pessoa ou
  comunidade como enfeite.
- Foto sem fonte e licença registradas. Sem foto oficial, use iniciais.
- Zero, código ou documento de exemplo no lugar de dado ausente. Escreva “sem
  registro na base” ou tire a linha. Zero calculado de verdade continua.
- Cartão por município. Lista de município é tabela densa com painel de detalhe.
- Emoji ou símbolo decorativo na tela da equipe.
- Vocação, número ou autoria sem fonte primária, com ano e endereço.
- Selo “pré-protocolo” no topo. Ele fica junto do documento ou da etapa.

## 5. Antes de entregar

1. Capture antes e depois em 360 e 1280 px, e olhe as imagens.
2. Rode `pytest -q` e `pytest -q tests/audit`; no app, `flutter analyze` e
   `flutter test`.
3. Espere o CI oficial 4/4 no commit exato.
4. PR em rascunho. Merge na `main` publica em produção e depende de Rafael.
