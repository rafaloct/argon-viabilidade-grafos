# Notas de Crítica Visual — DTO-UI-1 (Redesign UI Desenvolve TO · Taste Skill)

> **Spec**: `docs/design/REDESIGN-UI-TASTE-2026-11-21.md`
> **Ferramenta**: `node tools/visual-review/shoot.mjs` (Playwright Chromium 1440×900 + 390×844 + check 360px)
> **Evidências ANTES/DEPOIS**: `docs/evidence/ui-redesign/before/` e `docs/evidence/ui-redesign/after/`
> **Executor**: Antigravity / Gemini (inspeção visual nativa dos PNGs gerados)

---

## Baseline (`before/`) — Crítica Inicial

Auditoria estática de `src/static_index.html` + inspeção visual dos 7 PNGs de `before/`:

1. **Iconografia fragmentada com emojis**: 78 ocorrências de emojis/símbolos decorativos (`⚠`, `🏛️`, `✅`, `✔`, `📄`, `⚡`, `🤖`, `📲`, `⬇`, `📥`, `⏱`, `🧠`, `📎`, `👤`, `🔍`, `📊`, `🔄`, `📍`, `🛡️`, `✋`, `🔒`, `⏳`, `⚙️`, `👷`, `⛔`, `📌`, `💰`, `🏦`, `📦`, `ℹ️`, `●`, `┄`, `▸`, `▾`, `▴`, `▶`, `↗`, `↩`, `↻`, `↺`) + entidades `&#10003;`/`&#10007;` coexistindo com SVGs inline. No Coach do projeto, `📌` vermelho e `📄` colorido chocavam fortemente com o traço editorial Cerrado.
2. **Defeito de canto no `.trilha-card`**: o uso de `border-image: linear-gradient(...) 1` anulava `border-radius`, criando cantos quadrados de 90° com vazamento de gradiente nas laterais esquerda/direita.
3. **KPI Grid órfão no Módulo 9**: `repeat(auto-fit, minmax(180px, 1fr))` renderizava 5 cards na 1ª linha e 1 card órfão (`PEF`) sozinho na 2ª linha.
4. **Topbar mobile quebrando em duas colunas**: em 390px, `.top-gov-bar .brand` dividia `GOVERNO DO ESTADO DO TOCANTINS` à esquerda e `• SICS • TOCANTINS 2045` à direita.
5. **Ausência de breadcrumb e hierarquia de abas plana**: no Modo Técnico, as 11 abas eram texto simples com sublinhado fino, sem indicação de caminho/seção ativa e com o botão `← Voltar à Trilha do Produtor` solto ocupando espaço vertical extra.
6. **Estados vazios sem acabamento**: Módulo 6 (`DRE`), Módulo 7 (`Usos e Fontes`), Módulo 8 (`Fluxo de Caixa`) e `Documentos & Liberação` exibiam apenas texto simples ou caixa cinza sem ilustração ou CTA.
7. **Tipografia e profundidade**: fontes do sistema sem `JetBrains Mono` nem `Fraunces`/`Plus Jakarta Sans` carregados; cards sem escala de sombras nem `:focus-visible` consistente.

---

## Iteração 1 — Elevação de Tokens, Iconografia SVG Autoral e Ritmo

### Mudanças aplicadas
- **Iconografia SVG autoral**: criado `static/icons.svg` (39 símbolos autorais em grid `24×24`, `stroke="currentColor"`, `stroke-width="1.75"`, cantos arredondados) servido em `GET /static/icons.svg` (`image/svg+xml`) e espelhado no sprite inline `#dto-icon-sprite` + helper JS `dtoIco(name, cls)` em `src/static_index.html`.
- **Zero emojis**: 87 substituições exatas eliminando 100% dos emojis, entidades `&#10003;`/`&#10007;` e símbolos unicode decorativos em HTML, JS, badges, botões, tooltips e diálogos (mantidas setas `→←↑↓` e operadores matemáticos `−≡Σ`). Legenda do grafo migrada para swatches CSS `.legend-dot` e `.legend-dash`.
- **Tokens Taste Skill**: carregamento `display=swap` de **Fraunces**, **Plus Jakarta Sans** e **JetBrains Mono**; escala tipográfica modular (`--text-xs`..`--text-2xl`), sombras quentes (`--shadow-xs/sm/md`), raios (`--radius-sm/md/lg/pill`), `:focus-visible` acessível em Capim Dourado + Vereda, e `font-variant-numeric: tabular-nums` nas tabelas financeiras.
- **Layout e ritmo**:
  - `.trilha-card` refeito com `::before` de 4px tricolor + `border-radius: 14px` + `--shadow-sm`.
  - `.kpi-grid` ajustado para matriz balanceada `3×2` em desktop (`2` cols em tablet, `1` col em mobile).
  - `.context-bar` + `#expertBreadcrumb` (`Desenvolve TO / Modo Técnico / <Seção Atual>`) integrado ao botão de retorno e sincronizado em `switchTab()`.
  - `.nav-tabs` elevado para bandeja segmentada (`--bg-territorial`) com pílula ativa elevada (mantendo `flex-wrap: wrap` sem `overflow-x` conforme UXF-4).
  - `.top-gov-bar .brand` com `flex-wrap: wrap` limpo em 360px/390px.

### Crítica visual da Iteração 1 (inspeção dos PNGs `iter1/` e `iter1b/`)
- **Aprovado**: tipografia Fraunces + Plus Jakarta Sans + JetBrains Mono elevou a leitura em < 3s; `.trilha-card` com cantos perfeitos; 3×2 KPI grid balanceado; Coach do projeto sem emojis; mobile 360px e 390px com `overflowPx: 0`.
- **Gaps detectados pela visão na Iteração 1b**:
  1. Na aba **Documentos & Liberação**, `renderLiberacaoChecklist()` sobrescrevia o HTML estático com o antigo `.info-box` genérico em vez do estado vazio editorial `.dto-state`.
  2. No **Módulo 8 (Fluxo de Caixa Livre)**, a área `#statementViewFC` ficava em branco antes do cálculo enquanto Módulos 6 e 7 já tinham ilustrações `.dto-state`.
  3. Na aba **Gestão de Atendimento**, o card `Acesso da equipe de apoio` não tinha ícone de cadeado, usava botão secundário para a ação primária `Entrar` e tinha contraste fraco com o fundo.
  4. O sub-botão ativo (`Fluxo de Caixa Livre (6 Anos)`) não recebia destaque visual claro para `.btn-secondary.active`.

---

## Iteração 2 (`after/`) — Polimento de Estados Vazios, Ações e Verificação Final

### Mudanças aplicadas
- `renderLiberacaoChecklist()` atualizado para renderizar `.dto-state dto-state--info` com ilustração SVG editorial de dossiê + botão primário `Ir para o Simulador →`.
- `#statementViewFC` (Módulo 8) recebeu `.dto-state` com ilustração SVG de fluxo de caixa consistente com Módulos 6 e 7.
- `_loginHtml()` em Gestão de Atendimento elevado com `dtoIco('lock')`, superfície branca com `--shadow-sm`, inputs alinhados e botão primário `Entrar →` (`.btn-primary`).
- Adicionado estado `.btn-secondary.active` em Vereda para sub-abas de demonstrativos.
- `shoot.py` estendido para capturar também a Etapa 4 da Trilha populada (`desktop-trilha-step4-full.png`), validando visualmente o Memorial Técnico IA, What-If e o painel de Despacho sem emojis.

### Resultado da Rubric (Iteração 2 — Parada Aprovada)
| Critério da Spec | Resultado | Evidência |
| :--- | :--- | :--- |
| Hierarquia clara em 3s | **Aprovado** | Fraunces + Plus Jakarta Sans + JetBrains Mono, breadcrumb ativo, abas segmentadas, 3×2 KPI grid |
| Densidade financeira confortável | **Aprovado** | Separação label/valor/estado, `tabular-nums`, zebra + hover sutil |
| ZERO emojis na UI | **Aprovado** | 0 ocorrências em `static_index.html` (regex + 10/10 views Playwright `renderedEmojis: []`) |
| Alinhamento e acabamento | **Aprovado** | Cantos do `.trilha-card` corrigidos, 3×2 KPIs sem órfão, login alinhado |
| Estados vazios / foco visível | **Aprovado** | Ilustrações SVG editoriais (DRE, Usos e Fontes, FC, Liberação com CTA), `:focus-visible` global |
| Mobile 360px / 390px sem overflow | **Aprovado** | `overflowPx: 0` em 10/10 views (1440px, 390px e 360px) |
| Zero regressão funcional | **Aprovado** | `self-test` Golden Master intacto + `pytest` 100% verde + JS validado com `node --check` |

**Motivo da parada**: todos os critérios da rubric visual e funcional foram atingidos na Iteração 2 (dentro do teto de 4 iterações), sem defeitos visuais residuais nem dívida de layout.
