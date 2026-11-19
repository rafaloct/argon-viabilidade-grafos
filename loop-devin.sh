#!/usr/bin/env bash
# loop-devin.sh — Drena a fila de auto-desenvolvimento do Desenvolve TO.
#
# Fila (fonte única de verdade):
#   obsidian-vault/Fila-Auto-desenvolvimento.md
# Protocolo do agente (guardrails):
#   docs/vault/21_CICLO_AUTO_DESENVOLVIMENTO.md
#
# Variante Devin CLI do loop-agy.sh (agy exige OAuth interativo ausente).
# Uso:  ./loop-devin.sh                     # foreground
#       tmux new -s desenvolve './loop-devin.sh'
#
# Tags na fila: #manual = exige humano (ignorada) · #P0..#P3 = prioridade.

set -u
export PATH="$HOME/.local/bin:$HOME/.devin/bin:$PATH"

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$REPO_ROOT" || exit 1

QUEUE='obsidian-vault/Fila-Auto-desenvolvimento.md'
PROTOCOL='docs/vault/21_CICLO_AUTO_DESENVOLVIMENTO.md'
LOG_DIR='logs'
LOG_FILE="$LOG_DIR/fila-devin-$(date +%Y%m%d).log"
LOCK_FILE='/tmp/loop-fila-devin-argon.lock'
MAX_FAIL=2
MAX_CYCLES=100
CYCLE=0
FAIL=0
MODEL="${DEVIN_MODEL:-gemini-4-argon-high}"
MODEL_FALLBACK="${DEVIN_MODEL_FALLBACK:-swe-2-max}"
QUOTA_FALLBACK_DONE=0
DEVIN_BIN="$(command -v devin || echo "$HOME/.devin/bin/devin")"

mkdir -p "$LOG_DIR"
exec 9>"$LOCK_FILE"
if ! flock -n 9; then
  echo "[$(date -Is)] Outra instância do loop já está rodando ($LOCK_FILE). Saindo."
  exit 1
fi

log() { echo "[$(date -Is)] $*" | tee -a "$LOG_FILE"; }

pending_count() {
  grep -E '^[[:space:]]*-[[:space:]]*\[ \]' "$QUEUE" 2>/dev/null | grep -vc '#manual' || true
}

next_task() {
  grep -nE '^[[:space:]]*-[[:space:]]*\[ \]' "$QUEUE" 2>/dev/null | grep -v '#manual' | head -1
}

if [ ! -f "$QUEUE" ] || [ ! -f "$PROTOCOL" ]; then
  log "ERRO: fila ou protocolo ausente ($QUEUE / $PROTOCOL)"
  exit 1
fi
if [ ! -x "$DEVIN_BIN" ]; then
  log "ERRO: devin CLI não encontrado ($DEVIN_BIN)"
  exit 1
fi

# Aprova todas as tools em modo print (-p). Sem isso, tool calls que exigem
# confirmação são rejeitadas e a sessão morre após ~10s.
export DEVIN_PERMISSION_MODE=dangerous

REMAINING=$(pending_count)
log "Loop iniciado (devin/$MODEL, fallback=$MODEL_FALLBACK ao esgotar quota). $REMAINING tarefa(s) pendente(s). Protocolo: $PROTOCOL"

while [ "$CYCLE" -lt "$MAX_CYCLES" ]; do
  CYCLE=$((CYCLE + 1))
  REMAINING=$(pending_count)

  if [ "$REMAINING" -eq 0 ]; then
    log "Fila vazia — tudo concluído ou bloqueado (#manual). Encerrando."
    break
  fi

  LINE=$(next_task)
  if [ -z "$LINE" ]; then
    log "ERRO: pending_count=$REMAINING mas nenhuma linha capturável. Encerrando."
    break
  fi

  LINENO="${LINE%%:*}"
  TASK_RAW="${LINE#*:}"
  TASK_TEXT="$(printf '%s' "$TASK_RAW" | sed -E 's/^[[:space:]]*-[[:space:]]*\[[ xX!]\][[:space:]]*//')"

  log "── Ciclo $CYCLE · linha $LINENO · restam $REMAINING · FAIL=$FAIL ──"
  log "Tarefa: $TASK_TEXT"

  PROMPT=$(cat <<PROMPT_EOF
Você é o agente de AUTO-DESENVOLVIMENTO do Desenvolve TO.
ANTES DE TUDO leia '$PROTOCOL' e siga o protocolo completo, incluindo TODOS os guardrails inegociáveis (pytest verde, golden master, orçamento AWS, segredos, escopo humano, merge autônomo em main somente com CI verde + staging ok).

TAREFA DESTE CICLO (linha $LINENO da fila '$QUEUE'):
$TASK_TEXT
(As tags #argon/#P0-3/#manual no fim da linha são metadados de roteamento — não fazem parte da tarefa.)

REGRAS DESTE CICLO:
- Trabalhe SOMENTE nesta tarefa.
- Branch de trabalho: develop. Antes de começar: git checkout develop && git pull origin develop.
- Se ela exigir ação humana (dashboard, UI externa, credencial ausente), NÃO improvise: mova a linha para a seção 'Bloqueadas — exigem humano' da fila, adicione '#manual', registre o motivo em docs/vault/OVERNIGHT_OPERATIONS_LOG.md e encerre o ciclo.
- Se a tarefa JÁ estiver implementada, não refaça: valide com testes e apenas conclua a marcação.
- Ao concluir: marque '- [x]' NA MESMA LINHA do arquivo '$QUEUE' com sufixo ' → commit <sha-curto>'.
- Stage cirúrgico: 'git add' APENAS dos arquivos da tarefa + o arquivo da fila. PROIBIDO 'git add -A' ou 'git add .' (há arquivos não relacionados no working tree).
- Nunca commitar: obsidian-vault/Segredos*, obsidian-vault/.obsidian/, .env, chaves/tokens.
- Fluxo: commit em develop → push → PR develop→main → merge autônomo somente se CI verde + staging ok (conforme protocolo).
- Ao final imprima o resumo do ciclo: frente, arquivos, testes, PR/merge, consumo AWS.
PROMPT_EOF
)

  printf '%s' "$PROMPT" > /tmp/loop-devin-prompt.txt
  "$DEVIN_BIN" -p "$(cat /tmp/loop-devin-prompt.txt)" \
      --model "$MODEL" \
      --respect-workspace-trust false \
      2>&1 | tee -a "$LOG_FILE" | tee /tmp/loop-devin-last-cycle.log
  RC=${PIPESTATUS[0]}

  # Fallback de quota: erro de limite/429/exhausted no ciclo → trava em
  # MODEL_FALLBACK para os proximos ciclos (nao conta como FAIL do agente).
  if [ "$QUOTA_FALLBACK_DONE" != "1" ] && [ "$MODEL" != "$MODEL_FALLBACK" ]; then
    if grep -qiE 'insufficient_quota|RESOURCE_EXHAUSTED|rate.?limit|error.?429|quota.*(exceed|exhaust|limit)|exceed.*quota|out of (quota|credits)|billing.*(limit|required)|capacity.*unavailable' /tmp/loop-devin-last-cycle.log; then
      log "QUOTA do modelo $MODEL esgotada/indisponivel — fallback PERMANENTE para $MODEL_FALLBACK (ciclo refaz a tarefa)."
      QUOTA_FALLBACK_DONE=1
      MODEL="$MODEL_FALLBACK"
      FAIL=0
    fi
  fi

  AFTER=$(pending_count)
  if [ "$AFTER" -lt "$REMAINING" ]; then
    FAIL=0
    log "Ciclo $CYCLE concluído: fila $REMAINING → $AFTER (devin exit=$RC)."
  else
    FAIL=$((FAIL + 1))
    log "AVISO ciclo $CYCLE: fila não avançou ($REMAINING → $AFTER, devin exit=$RC, FAIL=$FAIL/$MAX_FAIL)."
    if [ "$FAIL" -ge "$MAX_FAIL" ]; then
      log "ERRO: agente travou na mesma tarefa $MAX_FAIL vezes. Encerrando para revisão humana."
      break
    fi
  fi
  sleep 3
done

log "Loop encerrado após $CYCLE ciclo(s). Restam $(pending_count) tarefa(s) na fila."
