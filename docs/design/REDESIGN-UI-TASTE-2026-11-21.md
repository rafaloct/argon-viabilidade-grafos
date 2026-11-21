# Spec: Redesign UI Desenvolve TO — disciplina Taste Skill + iconografia SVG autoral

> **Alvo**: `src/static_index.html` (9.392 linhas, app financeiro completo —
> DAG, planilhas, projetos, envio). Manter 100% da funcionalidade; o trabalho
> é camada visual/UX, não reescrita de lógica.
> **Executor**: agy (Gemini — visão nativa) via loop-agy.sh.
> **Regra dura do mantenedor**: ZERO emojis na UI. Ícones = SVGs autorais
> inline, stroke consistente, na paleta Tocantins 2045.

## Inventário do problema (medido)

- 60 emojis em static_index.html: ⚠🏛✅📄✔⚡🧠🤖🔍📲📥📎 e afins
- Tokens de cor já existem e são bons (papel/terra/capim/vereda/ceu) —
  o déficit é tipografia, ritmo, densidade e iconografia
- Layout é Flat UI denso; falta hierarquia, respiro e acabamento

## O que entregar

### 1. Design tokens — elevar, não trocar
Manter paleta Tocantins 2045. Refinar:
- Tipografia: definir escala modular (display/body/mono p/ valores
  monetários — JetBrains Mono ou similar p/ R$, %, índices)
- Elevação/sombra e bordas consistentes; focus-visible visível (a11y)
- Densidade: app financeiro denso é OK, mas com hierarquia clara —
  labels, valores e estados separados

### 2. Iconografia SVG autoral — substituir TODOS os emojis
- Criar `static/icons.svg` (sprite) ou helper JS que injeta SVG inline
- Estilo: stroke 1.5-2px, cantos consistentes, viewBox 24, `currentColor`
- Mínimo ~20 ícones cobrindo os usos reais: check, alerta, prédio/órgão,
  documento, upload/download, busca, chip, anexo, IA/robô, zap/WhatsApp,
  impressora, sync, lock, user, chart, calendar, mail, phone, external
- Proibido: emoji, caracteres unicode decorativos (→ use →/←/↑/↓ ok),
  bibliotecas de ícones genéricas (lucide/heroicons NÃO — autoral)

### 3. Ritmo e layout
- Topbar/nav: hierarquia clara, breadcrumb ou seção atual visível
- Cards: header/valor/ação consistentes; zebra tables com hover
- Estados: loading/empty/error com ilustração SVG + texto útil
- Responsivo 360px sem overflow horizontal

### 4. Loop de crítica visual (agy tem visão — usar de verdade)
Ferramenta: `tools/visual-review/shoot.mjs` (Playwright — venv do repo
já tem; se não, `python -m playwright` ou node playwright-core 1.65.1).
Fluxo obrigatório por iteração:
1. `shoot.mjs` — 1440×900 + 390×844: full-page + por região principal
   (topbar, cards, tabelas, formulários, estados)
2. Crítica VISUAL pelo próprio agy (ele vê PNGs): aplicar rubric —
   hierarquia em 3s? densidade confortável? algum emoji restante?
   alinhamento? estados visíveis? mobile ok?
3. Fix → re-shoot. Máx 4 iterações; registrar docs/design/NOTES-VISUAL.md
   (o que criticou, o que mudou, por que parou)
4. Screenshot ANTES/DEPOIS em docs/evidence/ui-redesign/ (commitado)

## Regras

- ZERO regressão funcional: app continua operando (self-test do repo
  passa; fluxos de planilha/DAG intactos)
- Sem libs pesadas novas; SVG inline/sprite apenas
- Copy pt-BR preservada; sem emojis em lugar nenhum (incl. toasts,
  botões, empty states, tooltips)
- Commit em develop → PR → checks verdes → merge → deploy Dokploy
- Se algo exigir decisão de produto, marcar #manual — não improvisar

## Atualização 2026-11-21 — skills instaladas no host

O host agora tem skills de design instaladas e auto-carregadas pelo agy:
- `~/.gemini/antigravity-cli/skills/design-taste-frontend/SKILL.md` (tasteskill 2.5.1 — gate.mjs, references, assets)
- `~/.gemini/antigravity-cli/skills/brainstorming/SKILL.md` (fase de direção)

USAR as duas: brainstorming para divergir a direção visual do app antes de
codar; design-taste-frontend como disciplina de acabamento (hierarquia,
ritmo, micro-interações). O gate.mjs da skill deve passar no HTML final.
