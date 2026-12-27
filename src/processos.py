"""Gestão de processos de atendimento — da avaliação ao despacho.

Um processo nasce de um projeto persistido e acompanha o trabalho da equipe
de apoio: status operacional, histórico de movimentações (andamentos),
anexos dos documentos obrigatórios (Supabase Storage) e o despacho final
para o gestor da linha de fomento (BASA, SUDECO, BNDES...).

Storage: bucket público `processos-anexos` (Supabase Storage REST).
"""

from __future__ import annotations

import io
import os
import re
import uuid
import zipfile
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import httpx

from src import aws_bedrock, db

STORAGE_BUCKET = "processos-anexos"

# Máquina de estados do atendimento: transições permitidas.
STATUS_FLOW = {
    "recebido": ["em_analise", "arquivado"],
    "em_analise": ["aguardando_documentos", "em_montagem", "arquivado"],
    "aguardando_documentos": ["em_montagem", "em_analise", "arquivado"],
    "em_montagem": ["pronto_despacho", "aguardando_documentos", "em_analise"],
    "pronto_despacho": ["despachado", "em_montagem"],
    "despachado": ["concluido", "devolvido"],
    "devolvido": ["em_montagem", "aguardando_documentos", "arquivado"],
    "concluido": [],
    "arquivado": ["recebido"],
}

STATUS_LABELS = {
    "recebido": "Recebido",
    "em_analise": "Em análise",
    "aguardando_documentos": "Aguardando documentos",
    "em_montagem": "Em montagem do dossiê",
    "pronto_despacho": "Pronto para despacho",
    "despachado": "Despachado",
    "devolvido": "Devolvido pelo gestor",
    "concluido": "Concluído",
    "arquivado": "Arquivado",
}

_TIPOS_MOV = {"criacao", "status", "nota", "anexo", "despacho", "sistema",
              "assumir", "andamento"}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _storage_base() -> str:
    return os.environ.get("SUPABASE_URL", "https://lgtphbbpgqnzduhtyate.supabase.co").rstrip("/")


def _storage_key() -> str:
    return (
        os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "").strip()
        or os.environ.get("SUPABASE_KEY", "").strip()
    )


def _storage_headers(token: Optional[str] = None,
                     content_type: Optional[str] = None) -> dict:
    """Headers do Storage REST: apikey anon + Bearer = JWT do operador
    quando presente (RLS authenticated); senão, a própria chave do env."""
    h = {"apikey": _storage_key(),
         "Authorization": f"Bearer {token or _storage_key()}"}
    if content_type:
        h["Content-Type"] = content_type
    return h


def _gen_numero(seq_hint: str = "") -> str:
    return f"DTO-{datetime.now().strftime('%Y')}-{uuid.uuid4().hex[:6].upper()}"


def criar_processo(client, project_id: str, linha_fomento: Optional[str] = None,
                   orgao_destino: Optional[str] = None, responsavel: Optional[str] = None,
                   observacoes: Optional[str] = None,
                   autor: Optional[str] = None) -> Dict[str, Any]:
    """Abre um processo de atendimento sobre um projeto avaliado.

    ``responsavel`` inicia ``None`` (fila) — o processo só ganha dono quando
    alguém executa ``assumir``. ``autor`` registra quem abriu na timeline.
    """
    rows = client.select("projects", {"id": f"eq.{project_id}", "select": "id"})
    if not rows:
        raise ValueError("Projeto não encontrado.")
    proc = client.insert("processos", {
        "project_id": project_id,
        "numero": _gen_numero(),
        "status": "recebido",
        "linha_fomento": linha_fomento,
        "orgao_destino": orgao_destino,
        "responsavel": responsavel,
        "observacoes": observacoes,
    })[0]
    _movimentar(client, proc["id"], tipo="criacao", para_status="recebido",
                descricao=f"Processo {proc['numero']} aberto a partir do projeto.",
                autor=autor or responsavel)
    if responsavel:
        sync_project_membership(project_id)
    return proc


def sync_project_membership(project_id: Optional[str]) -> None:
    """Reconcilia ``project_operadores`` (posse RLS por projeto — AUD-CONF-03)
    com os responsáveis atuais dos processos do projeto.

    A membership é escrita exclusivamente com ``service_role`` — a policy
    ``authenticated`` das tabelas de PII/financeiro exige posse explícita e
    ninguém se autoconcede posse. Sem ``SUPABASE_SERVICE_ROLE_KEY`` a
    sincronização é no-op (RLS permanece fail-closed: sem membership,
    ``authenticated`` não lê nada). Falhas de persistência são best-effort —
    a posse do processo (``processos.responsavel``) segue sendo a fonte.
    """
    if not project_id:
        return
    svc = db.get_service_role_client()
    if svc is None:
        return
    try:
        procs = svc.select("processos", {"project_id": f"eq.{project_id}",
                                        "select": "responsavel"})
        nomes = {(p.get("responsavel") or "").strip().lower()
                 for p in procs if p.get("responsavel")}
        operador_ids: List[str] = []
        if nomes:
            ops = svc.select("operadores", {"ativo": "eq.true",
                                            "select": "id,nome,email"})
            operador_ids = [
                o["id"] for o in ops
                if (o.get("nome") or "").strip().lower() in nomes
                or (o.get("email") or "").strip().lower() in nomes
            ]
        svc.delete("project_operadores",
                   {"project_id": f"eq.{project_id}",
                    "papel_no_projeto": "eq.responsavel"})
        if operador_ids:
            svc.insert("project_operadores",
                       [{"project_id": project_id,
                         "operador_id": oid,
                         "papel_no_projeto": "responsavel"}
                        for oid in operador_ids])
    except httpx.HTTPError:
        return


def grant_project_membership_for_operator(
    project_id: Optional[str],
    operador: Optional[Dict[str, Any]],
    *,
    granted_by: Optional[str] = None,
    papel_no_projeto: str = "apoiador",
) -> bool:
    """Registra posse em ``project_operadores`` para o operador criador (BL-05).

    Resolve o deadlock RLS no ``POST /intake`` sem enfraquecer a política de
    projetos soltos (decisão 2026-12-25): o operador só ganha acesso ao projeto
    que acabou de criar. A gravação ocorre exclusivamente via ``service_role``
    (fail-closed quando ``SUPABASE_SERVICE_ROLE_KEY`` não está configurada) e
    usa ``papel_no_projeto='apoiador'`` por padrão para não ser sobrescrita por
    ``sync_project_membership`` (que reconcilia ``responsavel`` de processos).
    """
    if not project_id or not isinstance(operador, dict):
        return False
    svc = db.get_service_role_client()
    if svc is None:
        return False
    try:
        operador_id = (operador.get("id") or "").strip()
        if not operador_id:
            chaves = {
                (operador.get("user_id") or "").strip().lower(),
                (operador.get("nome") or "").strip().lower(),
                (operador.get("email") or "").strip().lower(),
            }
            chaves.discard("")
            if not chaves:
                return False
            ops = svc.select(
                "operadores",
                {"ativo": "eq.true", "select": "id,user_id,nome,email"},
            )
            for op in ops:
                if (
                    (op.get("user_id") or "").strip().lower() in chaves
                    or (op.get("nome") or "").strip().lower() in chaves
                    or (op.get("email") or "").strip().lower() in chaves
                ):
                    operador_id = op["id"]
                    break
        if not operador_id:
            return False
        existing = svc.select(
            "project_operadores",
            {
                "project_id": f"eq.{project_id}",
                "operador_id": f"eq.{operador_id}",
                "select": "project_id",
            },
        )
        if existing:
            return True
        svc.insert(
            "project_operadores",
            {
                "project_id": project_id,
                "operador_id": operador_id,
                "papel_no_projeto": papel_no_projeto,
                "granted_by": granted_by or operador.get("nome") or "intake",
            },
        )
        return True
    except httpx.HTTPStatusError as exc:
        if exc.response is not None and exc.response.status_code == 409:
            return True
        return False
    except httpx.HTTPError:
        return False


def _movimentar(client, processo_id: str, tipo: str, descricao: str,
                de_status: Optional[str] = None, para_status: Optional[str] = None,
                autor: Optional[str] = None, metadata: Optional[dict] = None) -> None:
    client.insert("processo_movimentacoes", {
        "processo_id": processo_id,
        "tipo": tipo if tipo in _TIPOS_MOV else "nota",
        "de_status": de_status,
        "para_status": para_status,
        "descricao": descricao,
        "autor": autor,
        "metadata": metadata or {},
    })


def registrar_exportacao(client, processo_id: str, descricao: str,
                         autor: Optional[str] = None,
                         metadata: Optional[dict] = None) -> None:
    """Trilha do pipeline projeto → vault: registra a geração de um pacote
    de export no histórico do processo (tipo 'sistema')."""
    _movimentar(client, processo_id, tipo="sistema", descricao=descricao,
                autor=autor, metadata=metadata)


def registrar_andamento(client, processo_id: str, descricao: str,
                        autor: Optional[str] = None,
                        metadata: Optional[dict] = None) -> None:
    """Andamento externo do protocolo — retorno do gestor, exigência,
    complementação enviada, deferimento/liberação. Distinto da 'nota'
    (anotação interna da equipe)."""
    _movimentar(client, processo_id, tipo="andamento", descricao=descricao,
                autor=autor, metadata=metadata)


def reabrir_doc_exigencia(client, project_id: Optional[str], doc_id: str,
                          motivo: str, autor: Optional[str] = None,
                          processo_id: Optional[str] = None) -> bool:
    """Loop fechado do acompanhamento: exigência do gestor reabre um doc do
    checklist (qualquer status → ``pendente``, ``origem=exigencia_gestor``).
    Devolve True quando o status foi alterado."""
    if not project_id:
        return False
    prows = client.select("projects", {"id": f"eq.{project_id}",
                                       "select": "documentacao_status"})
    if not prows:
        return False
    status_map = dict(prows[0].get("documentacao_status") or {})
    atual = status_map.get(doc_id) or {}
    if (atual.get("status") == "pendente"
            and atual.get("origem") == "exigencia_gestor"):
        return False  # já reaberto por exigência — não duplica movimentação
    status_map[doc_id] = {
        "status": "pendente",
        "origem": "exigencia_gestor",
        "motivo": motivo,
        "updated_at": _now(),
    }
    client.update("projects", {"id": f"eq.{project_id}"},
                  {"documentacao_status": status_map})
    if processo_id:
        _movimentar(
            client, processo_id, tipo="sistema",
            descricao=f"Exigência do gestor reabriu '{doc_id}': {motivo}",
            autor=autor,
            metadata={"doc_id": doc_id, "origem": "exigencia_gestor"})
    return True


def assumir(client, processo_id: str, quem: str,
            autor: Optional[str] = None,
            forcar: bool = False) -> Dict[str, Any]:
    """Atribui o processo a ``quem`` (tira da fila).

    Processo já assumido por terceiro exige ``forcar=True`` (gestão) — um
    operador comum não pode tomar o processo de outro sem devolução.
    """
    rows = client.select("processos", {"id": f"eq.{processo_id}"})
    if not rows:
        raise ValueError("Processo não encontrado.")
    atual = rows[0].get("responsavel")
    if atual == quem:
        return rows[0]  # idempotente — já é o dono
    if atual and not forcar:
        raise ValueError(
            f"Processo já está com '{atual}'. Devolva à fila ou peça à "
            "gestão para reatribuir."
        )
    updated = client.update("processos", {"id": f"eq.{processo_id}"},
                            {"responsavel": quem, "updated_at": _now()})[0]
    _movimentar(
        client, processo_id, tipo="assumir",
        descricao=(f"{quem} assumiu o processo"
                   + (f" (antes: {atual})" if atual else " (estava na fila)")),
        autor=autor or quem,
        metadata={"de_responsavel": atual, "para_responsavel": quem},
    )
    sync_project_membership(updated.get("project_id"))
    return updated


def devolver_fila(client, processo_id: str,
                  autor: Optional[str] = None,
                  motivo: Optional[str] = None) -> Dict[str, Any]:
    """Devolve o processo à fila (``responsavel`` volta a ``None``)."""
    rows = client.select("processos", {"id": f"eq.{processo_id}"})
    if not rows:
        raise ValueError("Processo não encontrado.")
    atual = rows[0].get("responsavel")
    if not atual:
        return rows[0]
    updated = client.update("processos", {"id": f"eq.{processo_id}"},
                            {"responsavel": None, "updated_at": _now()})[0]
    _movimentar(
        client, processo_id, tipo="assumir",
        descricao=(f"{atual} devolveu o processo à fila"
                   + (f" — {motivo}" if motivo else "")),
        autor=autor,
        metadata={"de_responsavel": atual, "para_responsavel": None},
    )
    sync_project_membership(updated.get("project_id"))
    return updated


def listar_processos(client, status: Optional[str] = None,
                     responsavel: Optional[str] = None,
                     project_id: Optional[str] = None,
                     visao: Optional[str] = None,
                     operador_nome: Optional[str] = None) -> List[Dict[str, Any]]:
    """Lista processos com escopo de visão.

    ``visao``: ``'todas'`` (gestão), ``'fila'`` (só sem responsável),
    ``'minhas'`` (só do operador) ou ``'minhas_fila'`` (do operador + fila —
    visão padrão de quem não é gestão).
    """
    params: Dict[str, str] = {"order": "updated_at.desc"}
    if status:
        params["status"] = f"eq.{status}"
    if responsavel:
        params["responsavel"] = f"eq.{responsavel}"
    if project_id:
        params["project_id"] = f"eq.{project_id}"
    if visao == "fila":
        params["responsavel"] = "is.null"
    elif visao == "minhas" and operador_nome:
        params["responsavel"] = f"eq.{operador_nome}"
    elif visao == "minhas_fila" and operador_nome:
        params["or"] = f"(responsavel.eq.{operador_nome},responsavel.is.null)"
    return client.select("processos", params)


def detalhar_processo(client, processo_id: str) -> Optional[Dict[str, Any]]:
    rows = client.select("processos", {"id": f"eq.{processo_id}"})
    if not rows:
        return None
    proc = rows[0]
    proc["movimentacoes"] = client.select(
        "processo_movimentacoes",
        {"processo_id": f"eq.{processo_id}", "order": "created_at.desc"})
    proc["anexos"] = client.select(
        "processo_anexos",
        {"processo_id": f"eq.{processo_id}", "order": "created_at.asc"})
    proj = client.select("projects", {"id": f"eq.{proc['project_id']}",
                                    "select": "id,mvps_inputs,calculated_kpis,documentacao_status"})
    proc["projeto"] = proj[0] if proj else None
    proc["proximos_status"] = STATUS_FLOW.get(proc["status"], [])
    return proc


def mudar_status(client, processo_id: str, novo_status: str, autor: Optional[str] = None,
                 descricao: Optional[str] = None) -> Dict[str, Any]:
    rows = client.select("processos", {"id": f"eq.{processo_id}"})
    if not rows:
        raise ValueError("Processo não encontrado.")
    proc = rows[0]
    atual = proc["status"]
    if novo_status not in STATUS_FLOW:
        raise ValueError(f"Status inválido: {novo_status}")
    if novo_status not in STATUS_FLOW.get(atual, []):
        raise ValueError(
            f"Transição não permitida: {atual} → {novo_status} "
            f"(permitidas: {', '.join(STATUS_FLOW.get(atual, [])) or 'nenhuma'})"
        )
    patch: Dict[str, Any] = {"status": novo_status, "updated_at": _now()}
    # Responsável NÃO muda aqui: a posse só muda via assumir()/devolver_fila()
    # — mudar status não é assumir o processo.
    updated = client.update("processos", {"id": f"eq.{processo_id}"}, patch)[0]
    _movimentar(
        client, processo_id, tipo="status",
        de_status=atual, para_status=novo_status,
        descricao=descricao or f"Status: {STATUS_LABELS.get(atual, atual)} → {STATUS_LABELS.get(novo_status, novo_status)}",
        autor=autor,
    )
    return updated


def registrar_nota(client, processo_id: str, texto: str,
                   autor: Optional[str] = None) -> None:
    _movimentar(client, processo_id, tipo="nota", descricao=texto, autor=autor)


def _san(nome: str) -> str:
    return re.sub(r"[^a-zA-Z0-9._-]", "_", nome)[:120]


def upload_anexo(client, processo_id: str, nome_arquivo: str, conteudo: bytes,
                 mime: str = "application/octet-stream", doc_id: Optional[str] = None,
                 uploaded_by: Optional[str] = None,
                 token: Optional[str] = None) -> Dict[str, Any]:
    """Sobe o arquivo ao bucket (privado) e registra anexo + movimentação."""
    rows = client.select("processos", {"id": f"eq.{processo_id}"})
    if not rows:
        raise ValueError("Processo não encontrado.")
    path = f"{processo_id}/{uuid.uuid4().hex[:8]}_{_san(nome_arquivo)}"
    url = f"{_storage_base()}/storage/v1/object/{STORAGE_BUCKET}/{path}"
    resp = httpx.post(
        url,
        headers={**_storage_headers(token, mime), "x-upsert": "true"},
        content=conteudo,
        timeout=30.0,
    )
    resp.raise_for_status()
    anexo = client.insert("processo_anexos", {
        "processo_id": processo_id,
        "doc_id": doc_id,
        "nome_arquivo": nome_arquivo,
        "storage_path": path,
        "mime": mime,
        "tamanho": len(conteudo),
        "uploaded_by": uploaded_by,
    })[0]
    s3_uri = aws_bedrock.s3_put_dossie_object(
        f"anexos/{path}", conteudo, content_type=mime
    )
    meta_anexo: Dict[str, Any] = {"anexo_id": anexo["id"], "doc_id": doc_id}
    if s3_uri:
        meta_anexo["s3_vault_uri"] = s3_uri
        anexo["s3_vault_uri"] = s3_uri
    _movimentar(
        client, processo_id, tipo="anexo",
        descricao=f"Anexo recebido: {nome_arquivo}" + (f" (doc: {doc_id})" if doc_id else ""),
        autor=uploaded_by,
        metadata=meta_anexo,
    )
    if doc_id:
        _sync_doc_status(client, rows[0].get("project_id"), doc_id, anexo["id"])
    return anexo


_ORIGENS_ANEXO = ("anexo_processo", "anexo_processo_ia")


def _sync_doc_status(client, project_id: Optional[str], doc_id: str,
                     anexo_id: Optional[str], status: str = "pronto",
                     origem: str = "anexo_processo") -> None:
    """Elo verificar → anexar: um anexo vinculado a um ``doc_id`` do checklist
    marca o documento em ``projects.documentacao_status`` (``pronto`` por
    padrão; a IA pode passar ``em_andamento`` quando há inconsistência).
    Passar ``anexo_id=None`` reverte para ``pendente`` quando o último anexo
    daquele doc é removido — mas só se a marcação veio de anexo (``origem``)."""
    if not project_id:
        return
    try:
        prows = client.select("projects", {"id": f"eq.{project_id}",
                                           "select": "documentacao_status"})
        if not prows:
            return
        status_map = dict(prows[0].get("documentacao_status") or {})
        atual = status_map.get(doc_id) or {}
        if anexo_id:
            status_map[doc_id] = {
                "status": status,
                "origem": origem,
                "anexo_id": anexo_id,
                "updated_at": _now(),
            }
        elif atual.get("origem") in _ORIGENS_ANEXO:
            status_map[doc_id] = {
                "status": "pendente",
                "origem": atual["origem"],
                "updated_at": _now(),
            }
        else:
            return  # status manual não é mexido por remoção de anexo
        client.update("projects", {"id": f"eq.{project_id}"},
                      {"documentacao_status": status_map})
    except Exception:
        pass  # checklist é best-effort — nunca derruba o upload/remoção


def download_anexo(anexo: Dict[str, Any], token: Optional[str] = None) -> bytes:
    """Baixa o arquivo do bucket privado (JWT authenticated)."""
    url = f"{_storage_base()}/storage/v1/object/{STORAGE_BUCKET}/{anexo['storage_path']}"
    resp = httpx.get(url, headers=_storage_headers(token), timeout=30.0)
    resp.raise_for_status()
    return resp.content


def remover_anexo(client, processo_id: str, anexo_id: str, motivo: str,
                  autor: Optional[str] = None,
                  token: Optional[str] = None) -> None:
    """Remove anexo (objeto + registro). O motivo fica na timeline — o rastro
    de que o arquivo existiu e por que saiu é preservado."""
    rows = client.select("processo_anexos", {"id": f"eq.{anexo_id}",
                                           "processo_id": f"eq.{processo_id}"})
    if not rows:
        raise ValueError("Anexo não encontrado.")
    anexo = rows[0]
    url = f"{_storage_base()}/storage/v1/object/{STORAGE_BUCKET}/{anexo['storage_path']}"
    httpx.delete(url, headers=_storage_headers(token), timeout=30.0)
    client.delete("processo_anexos", {"id": f"eq.{anexo_id}"})
    if anexo.get("doc_id"):
        restantes = client.select(
            "processo_anexos",
            {"processo_id": f"eq.{processo_id}",
             "doc_id": f"eq.{anexo['doc_id']}", "select": "id"})
        if not restantes:
            prows = client.select("processos", {"id": f"eq.{processo_id}",
                                              "select": "project_id"})
            _sync_doc_status(client, (prows[0] if prows else {}).get("project_id"),
                             anexo["doc_id"], anexo_id=None)
    _movimentar(
        client, processo_id, tipo="sistema",
        descricao=f"Anexo removido: {anexo['nome_arquivo']} — motivo: {motivo or 'não informado'}",
        autor=autor,
        metadata={"anexo_id": anexo_id, "nome_arquivo": anexo["nome_arquivo"]},
    )


def atualizar_processo(client, processo_id: str, campos: Dict[str, Any],
                       autor: Optional[str] = None) -> Dict[str, Any]:
    """Edita dados do processo (responsável, destino, prioridade, linha,
    observações) — cada edição vira movimentação na timeline."""
    permitidos = {"responsavel", "orgao_destino", "prioridade",
                  "linha_fomento", "observacoes"}
    patch = {k: v for k, v in campos.items() if k in permitidos}
    if not patch:
        raise ValueError("Nenhum campo editável informado.")
    rows = client.select("processos", {"id": f"eq.{processo_id}"})
    if not rows:
        raise ValueError("Processo não encontrado.")
    antes = dict(rows[0])
    patch["updated_at"] = _now()
    updated = client.update("processos", {"id": f"eq.{processo_id}"}, patch)[0]
    diffs = [f"{k}: {antes.get(k) or '—'} → {v or '—'}"
             for k, v in patch.items() if k != "updated_at" and antes.get(k) != v]
    _movimentar(
        client, processo_id, tipo="sistema",
        descricao="Dados do processo atualizados — " + "; ".join(diffs)
                  if diffs else "Dados do processo reconfirmados sem alteração.",
        autor=autor,
    )
    if "responsavel" in patch:
        sync_project_membership(updated.get("project_id"))
    return updated


def gerar_zip_despacho(client, processo_id: str,
                       documentos_gerados: Optional[Dict[str, bytes]] = None,
                       token: Optional[str] = None) -> bytes:
    """ZIP de despacho: todos os anexos do processo + documentos gerados
    pela plataforma (se fornecidos) + manifesto de rastreabilidade."""
    proc = detalhar_processo(client, processo_id)
    if proc is None:
        raise ValueError("Processo não encontrado.")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for anexo in proc["anexos"]:
            try:
                dados = download_anexo(anexo, token=token)
            except Exception:
                dados = b""
            pasta = anexo.get("doc_id") or "outros"
            z.writestr(f"anexos/{pasta}/{_san(anexo['nome_arquivo'])}", dados)
        for nome, blob in (documentos_gerados or {}).items():
            if blob:
                z.writestr(f"gerados/{_san(nome)}", blob)
        manifesto = [
            f"Processo: {proc['numero']} ({proc['id']})",
            f"Status: {STATUS_LABELS.get(proc['status'], proc['status'])}",
            f"Órgão de destino: {proc.get('orgao_destino') or '—'}",
            f"Gerado em: {_now()}",
            "",
            "ANEXOS",
            *[f"- {a['nome_arquivo']} (doc_id={a.get('doc_id') or 'livre'}, "
              f"{a.get('tamanho') or 0} bytes, {a.get('created_at','')[:10]})"
              for a in proc["anexos"]],
            "",
            "MOVIMENTAÇÕES",
            *[f"- [{m['created_at'][:16]}] {m['tipo']}: {m['descricao']}"
              for m in reversed(proc["movimentacoes"])],
        ]
        z.writestr("MANIFESTO.txt", "\n".join(manifesto))
    return buf.getvalue()


def despachar(client, processo_id: str, orgao_destino: str, forma: str,
              protocolo: Optional[str] = None, autor: Optional[str] = None,
              observacao: Optional[str] = None) -> Dict[str, Any]:
    """Registra o despacho do dossiê ao gestor (transição para 'despachado')."""
    rows = client.select("processos", {"id": f"eq.{processo_id}"})
    if not rows:
        raise ValueError("Processo não encontrado.")
    atual = rows[0]["status"]
    if "despachado" not in STATUS_FLOW.get(atual, []):
        raise ValueError(
            f"Despacho só é permitido a partir de 'pronto_despacho' (atual: {atual})."
        )
    updated = client.update("processos", {"id": f"eq.{processo_id}"}, {
        "status": "despachado",
        "orgao_destino": orgao_destino,
        "despachado_em": _now(),
        "despacho_forma": forma,
        "despacho_protocolo": protocolo,
        "updated_at": _now(),
    })[0]
    _movimentar(
        client, processo_id, tipo="despacho",
        de_status=atual, para_status="despachado",
        descricao=f"Despachado para {orgao_destino} via {forma}"
                  + (f" — protocolo {protocolo}" if protocolo else "")
                  + (f". {observacao}" if observacao else ""),
        autor=autor,
        metadata={"forma": forma, "protocolo": protocolo},
    )
    return updated
