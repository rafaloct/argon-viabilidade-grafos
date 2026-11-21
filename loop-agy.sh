#!/usr/bin/env bash
# loop-agy.sh — Drena a fila de auto-desenvolvimento do Obsidian Vault.
#
# Fila (fonte única de verdade):
#   obsidian-vault/Fila-Auto-desenvolvimento.md
# Protocolo do agente (guardrails):
#   docs/vault/21_CICLO_AUTO_DESENVOLVIMENTO.md
#
# Uso:
#   ./loop-agy.sh                     # foreground
#   tmux new -s fila './loop-agy.sh'  # ou em tmux
#   nohup ./loop-agy.sh >/dev/null 2>&1 &
#
# Tags na fila: #manual = exige humano (ignorada) · #P0..#P3 = prioridade.
# O agente marca '- [x]' na mesma linha com ' → commit <sha>' ao concluir.

set -u
export PATH="$HOME/.local/bin:$PATH"

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$REPO_ROOT" || exit 1

QUEUE='obsidian-vault/Fila-Auto-desenvolvimento.md'
PROTOCOL='docs/vault/21_CICLO_AUTO_DESENVOLVIMENTO.md'
LOG_DIR='logs'
LOG_FILE="$LOG_DIR/fila-agy-$(date +%Y%m%d).log"
LOCK_FILE='/tmp/loop-fila-agy.lock'
MAX_FAIL=2
MAX_CYCLES=100
CYCLE=0
FAIL=0

mkdir -p "$LOG_DIR"
exec 9>"$LOCK_FILE"
if ! flock -n 9; then
  echo "[$(date -Is)] Outra instância do loop já está rodando ($LOCK_FILE). Saindo."
  exit 1
fi

log() { echo "[$(date -Is)] $*" | tee -a "$LOG_FILE"; }

pending_count() {
  local n
  n=$(grep -E '^[[:space:]]*-[[:space:]]*\[ \]' "$QUEUE" 2>/dev/null | grep -vc '#manual' || true)
  echo "${n:-0}"
}

next_task() {
  grep -nE '^[[:space:]]*-[[:space:]]*\[ \]' "$QUEUE" 2>/dev/null | grep -v '#manual' | head -1
}

if [ ! -f "$QUEUE" ]; then
  log "ERRO: fila não encontrada em $QUEUE"
  exit 1
fi
if [ ! -f "$PROTOCOL" ]; then
  log "ERRO: protocolo não encontrado em $PROTOCOL"
  exit 1
fi

REMAINING=$(pending_count)
log "Loop iniciado. $REMAINING tarefa(s) pendente(s). Protocolo: $PROTOCOL"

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

  PROMPT=$(cat <<EOF
Você é o agente de AUTO-DESENVOLVIMENTO do Desenvolve TO.
ANTES DE TUDO leia '$PROTOCOL' e siga o protocolo completo, incluindo TODOS os guardrails inegociáveis (pytest verde, golden master, orçamento AWS, segredos, escopo humano, merge autônomo em main somente com CI verde + staging ok).

TAREFA DESTE CICLO (linha $LINENO da fila '$QUEUE'):
$TASK_TEXT
(As tags #argon/#P0-3/#manual no fim da linha são metadados de roteamento — não fazem parte da tarefa.)

REGRAS DESTE CICLO:
- Trabalhe SOMENTE nesta tarefa.
- Se ela exigir ação humana (dashboard, UI externa, credencial ausente), NÃO improvise: mova a linha para a seção 'Bloqueadas — exigem humano' da fila, adicione '#manual', registre o motivo em docs/vault/OVERNIGHT_OPERATIONS_LOG.md e encerre o ciclo.
- Se a tarefa JÁ estiver implementada, não refaça: valide com testes e apenas conclua a marcação.
- Ao concluir: marque '- [x]' NA MESMA LINHA do arquivo '$QUEUE' com sufixo ' → commit <sha-curto>'.
- Stage cirúrgico: 'git add' APENAS dos arquivos da tarefa + o arquivo da fila. PROIBIDO 'git add -A' ou 'git add .' (há arquivos não relacionados no working tree).
- Nunca commitar: obsidian-vault/Segredos*, obsidian-vault/.obsidian/, .env, chaves/tokens.
- Fluxo: commit em develop → push → PR develop→main → merge autônomo somente se CI verde + staging ok (conforme protocolo).
- Ao final imprima o resumo do ciclo: frente, arquivos, testes, PR/merge, consumo AWS.
EOF
)

  agy --dangerously-skip-permissions -p "$PROMPT" 2>&1 | tee -a "$LOG_FILE"
  RC=${PIPESTATUS[0]}

  AFTER=$(pending_count)
  if [ "$AFTER" -lt "$REMAINING" ]; then
    FAIL=0
    log "Ciclo $CYCLE concluído: fila $REMAINING → $AFTER (agy exit=$RC)."
  else
    FAIL=$((FAIL + 1))
    log "AVISO ciclo $CYCLE: fila não avançou ($REMAINING → $AFTER, agy exit=$RC, FAIL=$FAIL/$MAX_FAIL)."
    if [ "$FAIL" -ge "$MAX_FAIL" ]; then
      log "ERRO: agente travou na mesma tarefa $MAX_FAIL vezes. Encerrando para revisão humana."
      break
    fi
  fi

  sleep 5
done

log "Loop encerrado após $CYCLE ciclo(s). Restam $(pending_count) tarefa(s) na fila."
