#!/usr/bin/env bash
# Configura milestones NATIVOS, labels, Project board, tag e release do Argon.
# Uso (1 comando, com gh autenticado como dono do repo):
#   bash scripts/configurar-github.sh
# Para também criar a tag/release v1.29.0 apontando para a main atual:
#   CONFIRM_TAG=1 bash scripts/configurar-github.sh
# Idempotente: pode rodar de novo; o que já existe é reaproveitado.
set -euo pipefail
REPO="${REPO:-rafaloct/argon-viabilidade-grafos}"
OWNER="${REPO%%/*}"

command -v gh >/dev/null || { echo "Instale o GitHub CLI: https://cli.github.com"; exit 1; }
gh auth status >/dev/null 2>&1 || { echo "Rode antes: gh auth login"; exit 1; }
echo "Repo: $REPO"

# ---------- Labels (cor + descrição) ----------
label() { gh label create "$1" --repo "$REPO" --color "$2" --description "$3" --force >/dev/null && echo "label ok: $1"; }
label seguranca   B60205 "Auth, posse, RLS e confidencialidade"
label retencao    0E8A16 "Alerta de regra, relatório assinado, cenários"
label monetizacao FBCA04 "API com cota, planos, cobrança, página TrioVia"
label maturacao   5319E7 "INPI/UFT, onboarding, SLA, release vendável"
label epico       1D76DB "Épico de milestone (M1–M4)"
label agentico    C5DEF5 "Issue pronta para desenvolvimento agêntico"

# ---------- Milestones nativos ----------
# Cria se não existir; imprime o número do milestone.
milestone() { # titulo due descricao
  local title="$1" due="$2" desc="$3" num
  num=$(gh api "repos/$REPO/milestones?state=all&per_page=100" \
        --jq ".[] | select(.title==\"$title\") | .number" | head -1)
  if [ -z "$num" ]; then
    num=$(gh api -X POST "repos/$REPO/milestones" \
          -f title="$title" -f state=open -f description="$desc" \
          -f due_on="${due}T23:59:59Z" --jq .number)
    echo "milestone criado: #$num $title (due $due)" >&2
  else
    gh api -X PATCH "repos/$REPO/milestones/$num" \
      -f description="$desc" -f due_on="${due}T23:59:59Z" >/dev/null
    echo "milestone já existia: #$num $title" >&2
  fi
  echo "$num"
}

M1=$(milestone "M1 Fechar a fortaleza — auth, posse e RLS" 2027-01-31 \
  "Fechar o vazamento provado na auditoria de confidencialidade de 22/11/2026: autenticação no dossiê/exports, posse/tenant e RLS, dono por projeto e trilha, testes xfail AUD-CONF verdes. Nenhuma ampliação de funcionalidade antes disto. Épico: #110.")
M2=$(milestone "M2 Retenção — alerta de regra, relatório assinado, cenários" 2027-03-15 \
  "Transformar o corpus normativo versionado em retenção: changelog de regras, alerta de mudança por projeto afetado, relatório assinado verificável e cenários nomeados comparáveis. Épico: #115.")
M3=$(milestone "M3 Monetização — API com cota, planos, página TrioVia" 2027-04-30 \
  "Monetizar o que já existe: chaves de API com cota sobre o FinOps/Mercado Pago, planos e cobrança, página do produto em triovia.org e painel territorial do gestor. Épico: #120.")
M4=$(milestone "M4 Maturação vendável — INPI/UFT, onboarding, SLA, release" 2027-06-30 \
  "Produto vendável TrioVia: autores/dossiê UFT-INPI, release congelada com tag SemVer e manifesto SHA-256, onboarding self-service, SLA/suporte/operação. Épico: #125.")

# ---------- Associar issues #110–#129 ----------
assign() { # milestone_num issues...
  local m="$1"; shift
  for n in "$@"; do
    gh api -X PATCH "repos/$REPO/issues/$n" -F milestone="$m" >/dev/null
    echo "issue #$n -> milestone #$m"
  done
}
assign "$M1" 110 111 112 113 114
assign "$M2" 115 116 117 118 119
assign "$M3" 120 121 122 123 124
assign "$M4" 125 126 127 128 129

# ---------- Project board (Projects v2, dono = usuário) ----------
TITLE="Argon — Produto Vendável TrioVia"
PNUM=$(gh project list --owner "$OWNER" --format json \
       --jq ".projects[] | select(.title==\"$TITLE\") | .number" 2>/dev/null | head -1 || true)
if [ -z "${PNUM:-}" ]; then
  PNUM=$(gh project create --owner "$OWNER" --title "$TITLE" --format json --jq .number)
  echo "project criado: #$PNUM"
else
  echo "project já existia: #$PNUM"
fi
for n in $(seq 110 129); do
  gh project item-add "$PNUM" --owner "$OWNER" \
    --url "https://github.com/$REPO/issues/$n" >/dev/null 2>&1 \
    && echo "project: issue #$n adicionada" || echo "project: issue #$n já estava (ou falhou)"
done
echo "Board: https://github.com/users/$OWNER/projects/$PNUM"
echo "Na UI do board: visão Board por Status (Backlog/Todo/In progress/In review/Done) e campo Milestone."

# ---------- Tag + release da versão de produção ----------
if gh release view v1.29.0 --repo "$REPO" >/dev/null 2>&1; then
  echo "release v1.29.0 já existe"
elif [ "${CONFIRM_TAG:-0}" = "1" ]; then
  # ATENÇÃO: aponta para a main ATUAL. Só confirme se a main é o que está em produção.
  gh release create v1.29.0 --repo "$REPO" --target main \
    --title "Argon Viabilidade v1.29.0" \
    --notes "Primeira tag/release formal do Argon Viabilidade (versão declarada em produção). DAG de viabilidade multi-fundo (FNO/FCO/FNE/BNDES/FINEP/Pronampe), regras normativas versionadas com hash, Monte Carlo/Sobol, 5 Cs, radar territorial. Protocolo de versionamento em VERSIONING.md; histórico em CHANGELOG.md."
  echo "release v1.29.0 criada"
else
  echo "Tag/release v1.29.0 NÃO criada (segurança). Se a main atual é a produção, rode:"
  echo "  CONFIRM_TAG=1 bash scripts/configurar-github.sh"
fi

echo
echo "Milestones: https://github.com/$REPO/milestones"
echo "Releases:   https://github.com/$REPO/releases"
