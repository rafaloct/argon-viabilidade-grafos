"""Coleta WhatsApp consolidada — máquina de estados da sessão (FILA-WA-01).

Contexto (docs/AGENDA-PESQUISA-2026-11-26.md §FILA-WA-01): desde 01/10/2026
a Meta cobra por mensagem entregue inclusive em janela `service` de 24h —
cada resposta solta do produtor gerava uma mensagem de volta. Esta camada
move o estado da coleta do n8n/JSONB solto para a tabela
``viabilidade_graph.whatsapp_collection_sessions`` (migration 018) e
consolida o round trip:

- **Blocos de 3–5 perguntas** (``plan_question_blocks``): as 7 pendências
  máximas viram 1–2 blocos enxutos em vez de um despejo único — espelha as
  "3–5 telas" de um WhatsApp Flow quando o canal é texto puro (Evolution).
- **Confirmação por extenso** (``num2words`` pt_BR): valores monetários
  informais voltam como ``R$ 30,50 (trinta reais e cinquenta centavos)`` na
  MESMA mensagem — elimina o round trip manual de confirmação de parse.
- **Janela Meta de 24h** (``window_expires_at``) e TTL da sessão
  (``session_ttl_at``) persistidos; reengajamento por template limitado a
  ``REENGAGEMENT_MAX`` tentativas.
- **Idempotência por ``key.id``** do webhook Evolution
  (``whatsapp_inbound_events``) — reenvios não re-mesclam nem re-enviam.
- **Gate de anexos**: documentos/fotos só são vinculados quando o projeto
  tem operador responsável em ``project_operadores`` (reconciliação via RPC
  ``wa_project_operador_count``); sem vínculo o anexo é bloqueado e
  registrado para auditoria.

Backends de estado (mesmo contrato, padrão ``finops_store``):

- ``PostgrestSessionStore`` — RPCs ``wa_*`` SECURITY DEFINER da migration
  018 via ``SupabaseRest`` (compartilhado entre réplicas Dokploy);
- ``InMemorySessionStore`` — fallback de processo (dev/testes e, de forma
  degradada, ambientes sem a migration aplicada — a coleta continua, só a
  deduplicação/janela perdem persistência cross-réplica).

``WA_SESSION_BACKEND`` = ``auto`` (default) | ``postgrest`` | ``memory``.
"""

from __future__ import annotations

import datetime as dt
import logging
import math
import os
import re
import threading
from typing import Any, Callable, Dict, List, Optional, Tuple

try:  # num2words >= 0.5.13 — por extenso pt_BR (spec FILA-WA-01)
    from num2words import num2words as _num2words
except Exception:  # pragma: no cover - ambiente sem a dependência
    _num2words = None

from src import numparse

log = logging.getLogger(__name__)

# Janela de atendimento Meta (free-form/service) — 24h após o último inbound.
WINDOW_S = 24 * 60 * 60
# Vida máxima de uma sessão de coleta abandonada.
TTL_S = 7 * 24 * 60 * 60
# Tentativas máximas de reengajamento via template fora da janela.
REENGAGEMENT_MAX = 2
# Blocos de perguntas: 3–5 por mensagem (espelho textual de telas de Flows).
BLOCK_MIN = 3
BLOCK_MAX = 5

STATUS_LIVE = ("active", "awaiting_confirmation")
STATUS_TERMINAL = ("completed", "expired", "cancelled")


class SessionStoreError(RuntimeError):
    """Falha do backend de sessões — o caller decide o fallback."""


# ---------------------------------------------------------------------------
# Blocos de perguntas (3–5) — "telas" do modo texto
# ---------------------------------------------------------------------------


def plan_question_blocks(missing: List[Dict[str, str]]) -> List[List[Dict[str, str]]]:
    """Agrupa os nós pendentes em blocos de ``BLOCK_MIN``–``BLOCK_MAX`` itens.

    Com ``n <= 5`` devolve um bloco único. Acima disso, rebalanceia para que
    nenhum bloco fique com menos de 3 (7 → 4+3, 6 → 3+3, 8 → 4+4, 9 → 5+4,
    11 → 4+4+3…). O produtor responde um bloco por vez; o próximo bloco só
    é enviado quando o atual zera — menos mensagens soltas por sessão.
    """
    items = [m for m in missing]
    n = len(items)
    if n == 0:
        return []
    if n <= BLOCK_MAX:
        return [items]
    nblocks = math.ceil(n / BLOCK_MAX)
    base, extra = divmod(n, nblocks)
    blocks: List[List[Dict[str, str]]] = []
    idx = 0
    for b in range(nblocks):
        size = base + (1 if b < extra else 0)
        blocks.append(items[idx : idx + size])
        idx += size
    return blocks


def current_block(session: Dict[str, Any]) -> List[str]:
    """Primeiro bloco ainda não respondido (nós filtrados aos pendentes)."""
    pending = set(session.get("pending_node_ids") or [])
    for blk in session.get("blocks") or []:
        remaining = [n for n in blk if n in pending]
        if remaining:
            return remaining
    return []


def block_position(session: Dict[str, Any]) -> Tuple[int, int]:
    """(índice 1-based do bloco corrente, total de blocos)."""
    blocks = session.get("blocks") or []
    pending = set(session.get("pending_node_ids") or [])
    for i, blk in enumerate(blocks, 1):
        if any(n in pending for n in blk):
            return i, len(blocks)
    return len(blocks), len(blocks)


# ---------------------------------------------------------------------------
# Valores por extenso (confirmação de parse em 1 mensagem)
# ---------------------------------------------------------------------------

_MONETARY_HINT = re.compile(
    r"(^preco_|_rs$|capex|investimento|faturamento|receita|salario|"
    r"pro_labore|terreno|divida|orcamento|valor|folha)"
)


def is_monetary_field(node_id: str) -> bool:
    return bool(_MONETARY_HINT.search(node_id or ""))


def _fmt_br_number(value: float, decimals: int = 2) -> str:
    s = f"{value:,.{decimals}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def _extenso(valor: float, monetary: bool) -> Optional[str]:
    if _num2words is None:
        return None
    try:
        if monetary:
            return _num2words(valor, lang="pt_BR", to="currency")
        inteiro = int(valor) if float(valor).is_integer() else valor
        return _num2words(inteiro, lang="pt_BR")
    except Exception:  # pragma: no cover - lib robusta; guarda defensiva
        return None


def confirmacao_valor(label: str, node_id: str, valor: Any) -> str:
    """Renderiza ``label: R$ 30,50 (trinta reais e cinquenta centavos)``.

    Campos monetários (``*_rs``, ``preco_*``, capex/orçamento/folha) ganham
    máscara BRL + por extenso em reais; demais numéricos (capacidade, kg)
    ganham milhar + por extenso simples. Valores não numéricos voltam ao
    formato curto ``label=valor`` de antes.
    """
    if isinstance(valor, bool) or not isinstance(valor, (int, float)):
        return f"{label}={valor}"
    v = float(valor)
    if not math.isfinite(v):
        return label
    if is_monetary_field(node_id):
        extenso = _extenso(v, monetary=True)
        base = f"{label}: R$ {_fmt_br_number(v)}"
        return f"{base} ({extenso})" if extenso else base
    extenso = _extenso(v, monetary=False)
    fmt = _fmt_br_number(v, 0) if v.is_integer() else _fmt_br_number(v, 2)
    base = f"{label}: {fmt}"
    return f"{base} ({extenso})" if extenso else base


# ---------------------------------------------------------------------------
# Parse de texto livre (port server-side do Code node do workflow inbound)
# ---------------------------------------------------------------------------

_KV_LINE = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)\s*[:=]\s*(.+)$")
_NUM_LINE = re.compile(r"^(\d+)\s*[\.\)\-:]\s*(.+)$")


def parse_respostas_texto(
    text: str, pending_node_ids: List[str]
) -> Tuple[Dict[str, Any], int]:
    """Extrai ``respostas`` de uma mensagem WhatsApp de texto puro.

    Regras (paridade com o Code node ``Montar Callback`` do n8n):

    - ``chave: valor`` / ``chave=valor`` por linha → chave literal;
    - ``1. valor`` / ``2) valor`` / ``3 - valor`` → n-ésimo nó pendente;
    - se nada parseou e só há 1 nó pendente → a linha inteira é a resposta;
    - resto vira ``_texto_livre`` (vai a ``_respostas_coletadas`` p/ revisão).
    """
    respostas: Dict[str, Any] = {}
    parsed = 0
    text = (text or "").strip()
    for linha in [l.strip() for l in text.split("\n") if l.strip()]:
        kv = _KV_LINE.match(linha)
        if kv:
            respostas[kv.group(1).lower()] = kv.group(2).strip()
            parsed += 1
            continue
        num = _NUM_LINE.match(linha)
        if num:
            idx = int(num.group(1)) - 1
            if 0 <= idx < len(pending_node_ids):
                respostas[pending_node_ids[idx]] = num.group(2).strip()
                parsed += 1
    if parsed == 0 and text:
        if len(pending_node_ids) == 1:
            respostas[pending_node_ids[0]] = text
            parsed = 1
        else:
            respostas["_texto_livre"] = text
    return respostas, parsed


# ---------------------------------------------------------------------------
# Máquina de estados da sessão (funções puras sobre o dict da linha)
# ---------------------------------------------------------------------------


def _utcnow() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def _iso(t: dt.datetime) -> str:
    return t.astimezone(dt.timezone.utc).isoformat()


def _parse_ts(value: Any) -> Optional[dt.datetime]:
    if value in (None, ""):
        return None
    if isinstance(value, dt.datetime):
        return value if value.tzinfo else value.replace(tzinfo=dt.timezone.utc)
    try:
        return dt.datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except (ValueError, TypeError):
        return None


def new_session(
    project_id: str,
    phone: str,
    missing: List[Dict[str, str]],
    *,
    window_s: int = WINDOW_S,
    ttl_s: int = TTL_S,
    meta: Optional[Dict[str, Any]] = None,
    operador_vinculado: Optional[bool] = None,
    now: Optional[dt.datetime] = None,
) -> Dict[str, Any]:
    """Linha-base de uma sessão (o store define ``id``/timestamps)."""
    now = now or _utcnow()
    return {
        "project_id": project_id,
        "phone": phone,
        "status": "active",
        "pending_node_ids": [m["node_id"] for m in missing],
        "blocks": [[m["node_id"] for m in blk] for blk in plan_question_blocks(missing)],
        "awaiting_confirmation": {},
        "mensagens_enviadas": 0,
        "window_expires_at": _iso(now + dt.timedelta(seconds=window_s)),
        "session_ttl_at": _iso(now + dt.timedelta(seconds=ttl_s)),
        "reengagement_attempts": 0,
        "last_inbound_key_id": None,
        "operador_vinculado": operador_vinculado,
        "anexos_recebidos": [],
        "anexos_bloqueados": [],
        "meta": dict(meta or {}),
    }


def is_live(session: Dict[str, Any], now: Optional[dt.datetime] = None) -> bool:
    if session.get("status") not in STATUS_LIVE:
        return False
    ttl = _parse_ts(session.get("session_ttl_at"))
    if ttl is not None and ttl <= (now or _utcnow()):
        return False
    return True


def window_open(session: Dict[str, Any], now: Optional[dt.datetime] = None) -> bool:
    expires = _parse_ts(session.get("window_expires_at"))
    return expires is None or expires > (now or _utcnow())


def needs_reengagement(
    session: Dict[str, Any], now: Optional[dt.datetime] = None
) -> bool:
    """Janela Meta fechada (ou nunca aberta), TTL vivo e tentativas < teto —
    só template pago alcança o produtor nesse estado."""
    return (
        is_live(session, now)
        and not window_open(session, now)
        and int(session.get("reengagement_attempts") or 0) < REENGAGEMENT_MAX
    )


def touch_inbound(session: Dict[str, Any], now: Optional[dt.datetime] = None) -> None:
    """Cada inbound reabre a janela de 24h (regra Meta)."""
    now = now or _utcnow()
    session["window_expires_at"] = _iso(now + dt.timedelta(seconds=WINDOW_S))


def advance_after_merge(
    session: Dict[str, Any],
    missing_restante: List[Dict[str, str]],
    now: Optional[dt.datetime] = None,
) -> None:
    """Atualiza ``pending_node_ids``/``blocks``/status após a mescla.

    Os blocos são REPLANEJADOS sobre os pendentes reais (3–5 por bloco):
    itens respondidos fora de ordem não deixam lacunas, e uma sessão
    aberta de forma implícita (inbound sem missing-inputs prévio) se
    autocorrige mesmo com ``missing_human_nodes`` obsoleto no projeto.
    """
    session["pending_node_ids"] = [m["node_id"] for m in missing_restante]
    session["blocks"] = [
        [m["node_id"] for m in blk] for blk in plan_question_blocks(missing_restante)
    ]
    if not missing_restante:
        session["status"] = "completed"


def patch_payload(session: Dict[str, Any]) -> Dict[str, Any]:
    """Whitelist de campos graváveis via ``wa_session_patch``."""
    keys = (
        "status", "pending_node_ids", "blocks", "awaiting_confirmation",
        "mensagens_enviadas", "window_expires_at", "session_ttl_at",
        "reengagement_attempts", "last_inbound_key_id", "operador_vinculado",
        "anexos_recebidos", "anexos_bloqueados", "meta",
    )
    return {k: session[k] for k in keys if k in session}


def session_summary(session: Dict[str, Any]) -> Dict[str, Any]:
    """Recorte da sessão devolvido à API/n8n (sem payload bruto)."""
    blk_idx, blk_total = block_position(session)
    return {
        "id": session.get("id"),
        "project_id": session.get("project_id"),
        "status": session.get("status"),
        "pending_node_ids": session.get("pending_node_ids") or [],
        "current_block": current_block(session),
        "block_index": blk_idx,
        "blocks_total": blk_total,
        "window_expires_at": session.get("window_expires_at"),
        "session_ttl_at": session.get("session_ttl_at"),
        "reengagement_attempts": int(session.get("reengagement_attempts") or 0),
        "mensagens_enviadas": int(session.get("mensagens_enviadas") or 0),
        "operador_vinculado": session.get("operador_vinculado"),
        "anexos_recebidos": len(session.get("anexos_recebidos") or []),
        "anexos_bloqueados": len(session.get("anexos_bloqueados") or []),
    }


# ---------------------------------------------------------------------------
# Mensagens consolidadas (1 por evento — nunca uma por nó)
# ---------------------------------------------------------------------------


def _labels_missing(block_ids: List[str], missing: List[Dict[str, str]]) -> List[Dict[str, str]]:
    by_id = {m["node_id"]: m for m in missing}
    return [by_id[n] for n in block_ids if n in by_id]


def build_open_messages(
    session: Dict[str, Any], missing: List[Dict[str, str]], nome: str = ""
) -> List[str]:
    """Primeira mensagem da coleta: só o bloco corrente (não as 7 de uma vez).

    Devolve a lista de textos a enviar (hoje sempre 1 — a interface já
    suporta multi-mensagem para Flows/outros canais).
    """
    bloco = current_block(session)
    itens = _labels_missing(bloco, missing)
    if not itens:
        return []
    idx, total = block_position(session)
    saudacao = f", {nome}" if nome else ""
    header = f"Desenvolve TO{saudacao} — dados pendentes"
    if total > 1:
        header += f" (etapa {idx} de {total})"
    header += ":"
    linhas = [
        f"{i}. {m.get('pergunta_ao_usuario') or m['node_id']}"
        for i, m in enumerate(itens, 1)
    ]
    rodape = "Responda numerando (1., 2. …) ou citando esta mensagem."
    ref = session.get("project_id")
    return ["\n".join([header, *linhas, rodape, f"Ref.: {ref}"] if ref else [header, *linhas, rodape])]


def build_collect_reply(
    *,
    recebidos_extenso: List[str],
    revisao_labels: List[str],
    missing_restante: List[Dict[str, str]],
    session: Optional[Dict[str, Any]],
    anexos_note: Optional[str] = None,
) -> str:
    """A ÚNICA mensagem de retorno do inbound: confirmação por extenso +
    próximo bloco (ou fechamento). Substitui o reply-por-mensagem anterior."""
    partes: List[str] = []
    if recebidos_extenso:
        partes.append("Recebido: " + "; ".join(recebidos_extenso) + ".")
    if revisao_labels:
        partes.append(
            "Também anotei para revisão da nossa equipe: "
            + ", ".join(revisao_labels)
            + "."
        )
    if anexos_note:
        partes.append(anexos_note)
    if missing_restante and session is not None:
        bloco = current_block(session)
        itens = _labels_missing(bloco, missing_restante)
        if itens:
            idx, total = block_position(session)
            header = "Ainda faltam"
            header += f" (etapa {idx} de {total})" if total > 1 else ""
            linhas = [
                f"{i}. {m.get('pergunta_ao_usuario') or m['node_id']}"
                for i, m in enumerate(itens, 1)
            ]
            partes.append(header + ":\n" + "\n".join(linhas))
        else:  # pendentes fora dos blocos planejados (caso degenerado)
            faltam = ", ".join(m["node_id"].replace("_", " ") for m in missing_restante)
            partes.append(f"Ainda faltam: {faltam}.")
    elif missing_restante:  # sem sessão (inbound sem telefone) — fallback flat
        faltam = ", ".join(m["node_id"].replace("_", " ") for m in missing_restante)
        partes.append(f"Ainda faltam: {faltam}.")
    else:
        partes.append(
            "Obrigado! Recebemos todos os dados necessários para seguir "
            "com a análise do seu projeto."
        )
    return " ".join(partes).strip()


def build_reengagement_text(
    session: Dict[str, Any], missing: List[Dict[str, str]]
) -> str:
    """Texto do template de reengajamento (fora da janela de 24h)."""
    bloco = current_block(session)
    itens = _labels_missing(bloco, missing) or missing
    labels = ", ".join(m["node_id"].replace("_", " ") for m in itens) or "dados do projeto"
    ref = session.get("project_id")
    return (
        "Desenvolve TO — ainda faltam dados do seu projeto "
        f"({labels}). Responda por aqui para continuarmos a análise. "
        f"Ref.: {ref}"
    )


def build_flow_payload(
    session: Dict[str, Any], missing: List[Dict[str, str]]
) -> Dict[str, Any]:
    """Descritor de WhatsApp Flows (3–5 telas) — caminho preferencial quando
    o canal suportar formulário nativo (Meta Cloud API). No canal Evolution
    (texto) serve como metadado: as telas espelham os blocos 3–5 já
    consolidados, e UMA mensagem Flow substitui N mensagens de texto."""
    telas = []
    for i, blk in enumerate(session.get("blocks") or [], 1):
        telas.append(
            {
                "screen": f"COLETA_{i}",
                "title": f"Dados do projeto — etapa {i} de {len(session.get('blocks') or [])}",
                "fields": [
                    {
                        "node_id": node_id,
                        "pergunta": (
                            _labels_missing([node_id], missing)[0].get("pergunta_ao_usuario")
                            if _labels_missing([node_id], missing)
                            else node_id.replace("_", " ")
                        ),
                    }
                    for node_id in blk
                ],
            }
        )
    return {
        "flow_type": "whatsapp_flow",
        "telas": telas,
        "telas_total": len(telas),
        "project_id": session.get("project_id"),
        "session_id": session.get("id"),
    }


# ---------------------------------------------------------------------------
# Stores — InMemory (fallback/dev) e PostgREST (RPCs wa_* da migration 018)
# ---------------------------------------------------------------------------

_WA_PATCH_KEYS = (
    "status", "pending_node_ids", "blocks", "awaiting_confirmation",
    "mensagens_enviadas", "window_expires_at", "session_ttl_at",
    "reengagement_attempts", "last_inbound_key_id", "operador_vinculado",
    "anexos_recebidos", "anexos_bloqueados", "meta",
)


class InMemorySessionStore:
    """Estado em processo — dev/teste e fallback degradado quando a migration
    018 ainda não está aplicada. Mesmo contrato do backend Postgres."""

    name = "memory"

    def __init__(self) -> None:
        self._sessions: Dict[str, Dict[str, Any]] = {}
        self._events: Dict[str, Dict[str, Any]] = {}
        self._lock = threading.Lock()
        self._seq = 0

    def _new_id(self) -> str:
        import uuid as _uuid

        return str(_uuid.uuid4())

    def open_session(
        self,
        project_id: str,
        phone: str,
        pending: List[str],
        blocks: List[List[str]],
        window_s: int,
        ttl_s: int,
        meta: Dict[str, Any],
        operador_vinculado: Optional[bool],
    ) -> Dict[str, Any]:
        with self._lock:
            for s in self._sessions.values():
                if (
                    s["project_id"] == project_id
                    and s["phone"] == phone
                    and s["status"] in STATUS_LIVE
                ):
                    s["window_expires_at"] = _iso(_utcnow() + dt.timedelta(seconds=window_s))
                    if operador_vinculado is not None:
                        s["operador_vinculado"] = operador_vinculado
                    return s
            self._seq += 1
            now = _utcnow()
            session = {
                "id": self._new_id(),
                "project_id": project_id,
                "phone": phone,
                "status": "active",
                "pending_node_ids": list(pending),
                "blocks": [list(b) for b in blocks],
                "awaiting_confirmation": {},
                "mensagens_enviadas": 0,
                "window_expires_at": _iso(now + dt.timedelta(seconds=window_s)),
                "session_ttl_at": _iso(now + dt.timedelta(seconds=ttl_s)),
                "reengagement_attempts": 0,
                "last_inbound_key_id": None,
                "operador_vinculado": operador_vinculado,
                "anexos_recebidos": [],
                "anexos_bloqueados": [],
                "meta": dict(meta or {}),
                "created_at": _iso(now),
                "updated_at": _iso(now),
            }
            self._sessions[session["id"]] = session
            return session

    def get_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        return self._sessions.get(session_id)

    def find_active(
        self, project_id: Optional[str] = None, phone: Optional[str] = None
    ) -> Optional[Dict[str, Any]]:
        now = _utcnow()
        for s in sorted(
            self._sessions.values(), key=lambda x: x.get("created_at") or "", reverse=True
        ):
            if s["status"] not in STATUS_LIVE:
                continue
            if project_id and s["project_id"] != project_id:
                continue
            if phone and s["phone"] != phone:
                continue
            ttl = _parse_ts(s.get("session_ttl_at"))
            if ttl is not None and ttl <= now:
                continue
            return s
        return None

    def save_session(self, session: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            session["updated_at"] = _iso(_utcnow())
            self._sessions[session["id"]] = session
            return session

    def inbound_claim(
        self,
        key_id: str,
        session_id: Optional[str] = None,
        project_id: Optional[str] = None,
        phone: Optional[str] = None,
        kind: str = "text",
        payload: Optional[Dict[str, Any]] = None,
    ) -> bool:
        if not key_id:
            return True
        with self._lock:
            if key_id in self._events:
                return False
            self._events[key_id] = {
                "key_id": key_id,
                "session_id": session_id,
                "project_id": project_id,
                "phone": phone,
                "kind": kind,
                "received_at": _iso(_utcnow()),
            }
            return True

    def due_reengagement(self, limit: int = 50) -> List[Dict[str, Any]]:
        now = _utcnow()
        due = [
            s
            for s in self._sessions.values()
            if needs_reengagement(s, now)
        ]
        due.sort(key=lambda s: s.get("window_expires_at") or "")
        return due[: max(1, limit)]

    def expire_stale(self) -> int:
        now = _utcnow()
        n = 0
        for s in self._sessions.values():
            ttl = _parse_ts(s.get("session_ttl_at"))
            if s["status"] in STATUS_LIVE and ttl is not None and ttl <= now:
                s["status"] = "expired"
                s["updated_at"] = _iso(now)
                n += 1
        return n


class PostgrestSessionStore:
    """RPCs ``viabilidade_graph.wa_*`` (SECURITY DEFINER, migration 018)."""

    name = "postgrest"

    def __init__(self, client: Any) -> None:
        if client is None:
            raise SessionStoreError("cliente Supabase ausente para store postgrest")
        self._client = client

    def _rpc(self, fn: str, payload: Dict[str, Any]) -> Any:
        try:
            return self._client.rpc(fn, payload)
        except Exception as exc:
            raise SessionStoreError(f"rpc {fn} falhou: {type(exc).__name__}: {exc}") from exc

    def probe(self) -> bool:
        """Confirma que a migration 018 está aplicada (RPC existe)."""
        try:
            self._client.rpc("wa_session_get", {"p_session_id": None})
            return True
        except Exception:
            return False

    def open_session(
        self,
        project_id: str,
        phone: str,
        pending: List[str],
        blocks: List[List[str]],
        window_s: int,
        ttl_s: int,
        meta: Dict[str, Any],
        operador_vinculado: Optional[bool],
    ) -> Dict[str, Any]:
        return self._rpc(
            "wa_session_open",
            {
                "p_project_id": project_id,
                "p_phone": phone,
                "p_pending": pending,
                "p_blocks": blocks,
                "p_window_s": int(window_s),
                "p_ttl_s": int(ttl_s),
                "p_meta": dict(meta or {}),
                "p_operador_link": operador_vinculado,
            },
        )

    def get_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        return self._rpc("wa_session_get", {"p_session_id": session_id})

    def find_active(
        self, project_id: Optional[str] = None, phone: Optional[str] = None
    ) -> Optional[Dict[str, Any]]:
        return self._rpc(
            "wa_session_find_active", {"p_project_id": project_id, "p_phone": phone}
        )

    def save_session(self, session: Dict[str, Any]) -> Dict[str, Any]:
        patch = {k: session[k] for k in _WA_PATCH_KEYS if k in session}
        out = self._rpc("wa_session_patch", {"p_session_id": session["id"], "p_patch": patch})
        return out if isinstance(out, dict) else session

    def inbound_claim(
        self,
        key_id: str,
        session_id: Optional[str] = None,
        project_id: Optional[str] = None,
        phone: Optional[str] = None,
        kind: str = "text",
        payload: Optional[Dict[str, Any]] = None,
    ) -> bool:
        return bool(
            self._rpc(
                "wa_inbound_claim",
                {
                    "p_key_id": key_id,
                    "p_session_id": session_id,
                    "p_project_id": project_id,
                    "p_phone": phone,
                    "p_kind": kind,
                    "p_payload": dict(payload or {}),
                },
            )
        )

    def due_reengagement(self, limit: int = 50) -> List[Dict[str, Any]]:
        rows = self._rpc(
            "wa_sessions_due_reengagement",
            {"p_limit": int(limit), "p_max_attempts": REENGAGEMENT_MAX},
        )
        return rows if isinstance(rows, list) else []

    def expire_stale(self) -> int:
        out = self._rpc("wa_sessions_expire_stale", {})
        return int(out or 0)

    def operador_count(self, project_id: str) -> int:
        return int(
            self._rpc("wa_project_operador_count", {"p_project_id": project_id}) or 0
        )


# ---------------------------------------------------------------------------
# Resolução do backend (env-driven, cacheada)
# ---------------------------------------------------------------------------

_RESOLVED: Optional[Any] = None
_RESOLVE_LOCK = threading.Lock()
_RESOLVED_CLIENT_ID: Optional[int] = None


def reset_session_store() -> None:
    global _RESOLVED, _RESOLVED_CLIENT_ID
    with _RESOLVE_LOCK:
        _RESOLVED = None
        _RESOLVED_CLIENT_ID = None


def resolve_session_store(client: Any = None) -> Any:
    """``WA_SESSION_BACKEND`` = ``auto`` | ``postgrest`` | ``memory``.

    ``auto``: PostgREST quando há Supabase E a migration 018 responde na
    probe; senão memória (coleta funciona; dedupe/janela viram por-processo).
    O backend é cacheado por identidade do client — testes devem chamar
    ``reset_session_store()`` ao trocar o fake (ids de objetos podem ser
    reutilizados após GC)."""
    global _RESOLVED, _RESOLVED_CLIENT_ID
    if client is None:
        try:
            from src import db

            client = db.get_client()
        except Exception:
            client = None
    mode = (os.environ.get("WA_SESSION_BACKEND") or "auto").strip().lower()
    with _RESOLVE_LOCK:
        if _RESOLVED is not None and _RESOLVED_CLIENT_ID == id(client):
            return _RESOLVED
        store = _build_store(mode, client)
        _RESOLVED = store
        _RESOLVED_CLIENT_ID = id(client)
        if getattr(store, "name", "") == "memory" and mode == "auto" and client is not None:
            log.warning(
                "whatsapp_collection: RPCs wa_* indisponíveis (migration 018?) — "
                "sessões em memória de processo (dedupe/janela não compartilhados)"
            )
        return store


def _build_store(mode: str, client: Any) -> Any:
    if mode == "memory":
        return InMemorySessionStore()
    if mode == "postgrest":
        store = PostgrestSessionStore(client)
        return store if store.probe() else _broken("postgrest sem migration 018 (probe falhou)")
    if mode != "auto":
        log.warning("whatsapp_collection: WA_SESSION_BACKEND=%r desconhecido — auto", mode)
    if client is not None:
        store = PostgrestSessionStore(client)
        if store.probe():
            return store
    return InMemorySessionStore()


def _broken(reason: str) -> Any:
    """Modo forçado sem pré-requisito → store que falha em tudo (fail-closed),
    padrão ``BrokenSpendBackend`` do finops_store."""

    class _Broken:
        name = "broken"

        def __init__(self, why: str) -> None:
            self._why = why

        def __getattr__(self, item: str) -> Any:
            def _fail(*a: Any, **k: Any) -> Any:
                raise SessionStoreError(self._why)

            return _fail

    return _Broken(reason)
