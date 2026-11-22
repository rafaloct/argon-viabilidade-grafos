"""Conector Google — exportação da Carta Consulta / Projeto Definitivo
como Google Doc editável com link compartilhável.

O documento é gerado a partir do mesmo HTML oficial servido por
``GET /projects/{id}/documents`` e enviado ao Google Drive como
``text/html`` com conversão para ``application/vnd.google-apps.document``
(o Drive realiza a conversão HTML → Doc server-side). Por padrão o Doc
permanece **restrito** à conta Google da equipe (``restricted``); uma
permissão ``anyone`` (``reader``/``writer``) só é concedida quando o
chamador opta explicitamente por ``anyone_reader`` ou ``anyone_writer``.

Autenticação — OAuth 2.0 do conector Google (Junctio), mesmas credenciais
da conta de serviço do projeto, sem depender dos endpoints MCP preview:

- ``GOOGLE_OAUTH_ACCESS_TOKEN`` — atalho direto (útil em testes/dev;
  expira em ~1h e não é renovado).
- ``GOOGLE_OAUTH_CLIENT_ID`` + ``GOOGLE_OAUTH_CLIENT_SECRET`` +
  ``GOOGLE_OAUTH_REFRESH_TOKEN`` — fluxo canônico; o access token é
  renovado via ``https://oauth2.googleapis.com/token`` e mantido em
  cache em memória até ~60s antes da expiração.

Nunca levanta exceção por falha de rede/HTTP — retorna dicts com ``ok`` e
``erro`` para o chamador decidir o status HTTP.
"""

from __future__ import annotations

import json
import os
import threading
import time
import uuid
from typing import Any, Dict, Optional

import httpx

GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_DRIVE_UPLOAD_URL = "https://www.googleapis.com/upload/drive/v3/files"
GOOGLE_DRIVE_FILES_URL = "https://www.googleapis.com/drive/v3/files"
GOOGLE_DOC_MIME = "application/vnd.google-apps.document"
GOOGLE_TIMEOUT_SECONDS = 30.0

# Margem de segurança: renova o access token 60s antes do expires_in.
_TOKEN_EXPIRY_SKEW_S = 60.0

_token_cache_lock = threading.Lock()
_token_cache: Dict[str, Any] = {"access_token": None, "expires_at": 0.0}

SHARE_MODES = ("anyone_writer", "anyone_reader", "restricted")
_SHARE_ROLE = {"anyone_writer": "writer", "anyone_reader": "reader"}


def get_access_token_env() -> str:
    return os.environ.get("GOOGLE_OAUTH_ACCESS_TOKEN", "").strip()


def _oauth_client_id() -> str:
    return os.environ.get("GOOGLE_OAUTH_CLIENT_ID", "").strip()


def _oauth_client_secret() -> str:
    return os.environ.get("GOOGLE_OAUTH_CLIENT_SECRET", "").strip()


def _oauth_refresh_token() -> str:
    return os.environ.get("GOOGLE_OAUTH_REFRESH_TOKEN", "").strip()


def google_doc_export_configured() -> bool:
    """True quando há um caminho de autenticação Google operante:
    access token direto ou o trio client_id/secret + refresh token."""
    if get_access_token_env():
        return True
    return bool(
        _oauth_client_id()
        and _oauth_client_secret()
        and _oauth_refresh_token()
    )


def _request_fresh_access_token(timeout: float = GOOGLE_TIMEOUT_SECONDS) -> Dict[str, Any]:
    """Troca o refresh token por um access token novo (OAuth 2.0 Google)."""
    try:
        resp = httpx.post(
            GOOGLE_TOKEN_URL,
            data={
                "client_id": _oauth_client_id(),
                "client_secret": _oauth_client_secret(),
                "refresh_token": _oauth_refresh_token(),
                "grant_type": "refresh_token",
            },
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            timeout=timeout,
        )
        if resp.status_code >= 400:
            return {
                "ok": False,
                "erro": f"Google OAuth HTTP {resp.status_code}: {resp.text[:300]}",
                "status": resp.status_code,
            }
        data = resp.json()
        access_token = data.get("access_token")
        if not access_token:
            return {"ok": False, "erro": "Resposta OAuth sem access_token", "status": 502}
        expires_in = float(data.get("expires_in") or 3600)
        with _token_cache_lock:
            _token_cache["access_token"] = access_token
            _token_cache["expires_at"] = time.monotonic() + expires_in
        return {"ok": True, "access_token": access_token}
    except Exception as exc:  # noqa: BLE001 - falha de rede nao derruba a API
        return {"ok": False, "erro": f"Falha ao renovar token Google: {exc}", "status": 502}


def get_access_token(timeout: float = GOOGLE_TIMEOUT_SECONDS) -> Dict[str, Any]:
    """Devolve um access token válido: override de env, cache ou refresh.

    Retorna ``{"ok": True, "access_token": ...}`` ou
    ``{"ok": False, "erro", "status"}``.
    """
    direct = get_access_token_env()
    if direct:
        return {"ok": True, "access_token": direct}
    if not google_doc_export_configured():
        return {
            "ok": False,
            "erro": "Credenciais Google ausentes (GOOGLE_OAUTH_* nao configurado)",
            "status": 503,
        }
    with _token_cache_lock:
        cached = _token_cache["access_token"]
        if cached and time.monotonic() < _token_cache["expires_at"] - _TOKEN_EXPIRY_SKEW_S:
            return {"ok": True, "access_token": cached}
    return _request_fresh_access_token(timeout=timeout)


def _auth_headers(access_token: str) -> Dict[str, str]:
    return {"Authorization": f"Bearer {access_token}"}


def create_google_doc_from_html(
    titulo: str,
    html: str,
    access_token: str,
    timeout: float = GOOGLE_TIMEOUT_SECONDS,
) -> Dict[str, Any]:
    """Sobe o HTML ao Drive com conversão para Google Doc (multipart/related).

    Retorna ``{"ok": True, "document_id", "web_view_link"}`` ou
    ``{"ok": False, "erro", "status"}``.
    """
    boundary = f"dto_gdoc_{uuid.uuid4().hex}"
    metadata = {"name": titulo, "mimeType": GOOGLE_DOC_MIME}
    body = (
        f"--{boundary}\r\n"
        "Content-Type: application/json; charset=UTF-8\r\n\r\n"
        f"{json.dumps(metadata, ensure_ascii=False)}\r\n"
        f"--{boundary}\r\n"
        "Content-Type: text/html; charset=UTF-8\r\n\r\n"
    ).encode("utf-8") + html.encode("utf-8") + f"\r\n--{boundary}--\r\n".encode("utf-8")
    headers = _auth_headers(access_token)
    headers["Content-Type"] = f"multipart/related; boundary={boundary}"
    try:
        resp = httpx.post(
            GOOGLE_DRIVE_UPLOAD_URL,
            params={"uploadType": "multipart", "fields": "id,name,webViewLink"},
            content=body,
            headers=headers,
            timeout=timeout,
        )
        if resp.status_code >= 400:
            return {
                "ok": False,
                "erro": f"Google Drive upload HTTP {resp.status_code}: {resp.text[:300]}",
                "status": resp.status_code,
            }
        data = resp.json()
        doc_id = data.get("id")
        if not doc_id:
            return {"ok": False, "erro": "Upload Drive sem id retornado", "status": 502}
        return {
            "ok": True,
            "document_id": doc_id,
            "web_view_link": data.get("webViewLink") or f"https://docs.google.com/document/d/{doc_id}/edit",
        }
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "erro": f"Falha no upload ao Google Drive: {exc}", "status": 502}


def share_anyone(
    document_id: str,
    access_token: str,
    role: str = "writer",
    timeout: float = GOOGLE_TIMEOUT_SECONDS,
) -> Dict[str, Any]:
    """Concede permissão de link público (``type=anyone``) ao documento."""
    try:
        resp = httpx.post(
            f"{GOOGLE_DRIVE_FILES_URL}/{document_id}/permissions",
            params={"fields": "id,type,role"},
            json={"type": "anyone", "role": role},
            headers=_auth_headers(access_token),
            timeout=timeout,
        )
        if resp.status_code >= 400:
            return {
                "ok": False,
                "erro": f"Google Drive permissions HTTP {resp.status_code}: {resp.text[:300]}",
                "status": resp.status_code,
            }
        return {"ok": True, "permission": resp.json()}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "erro": f"Falha ao compartilhar o Google Doc: {exc}", "status": 502}


def export_html_to_google_doc(
    titulo: str,
    html: str,
    share: str = "restricted",
    timeout: float = GOOGLE_TIMEOUT_SECONDS,
) -> Dict[str, Any]:
    """Orquestra o export: token → upload com conversão → link compartilhável.

    ``share``: ``restricted`` (padrão — sem permissão pública; o Doc fica
    restrito à conta de serviço/proprietário), ``anyone_reader`` (qualquer
    pessoa com o link apenas lê) ou ``anyone_writer`` (qualquer pessoa com
    o link edita — somente por opt-in explícito do chamador, nunca default;
    AUD-CONF-04).
    """
    if share not in SHARE_MODES:
        return {"ok": False, "erro": f"share inválido: {share}", "status": 422}
    tok = get_access_token(timeout=timeout)
    if not tok.get("ok"):
        return tok
    access_token = tok["access_token"]
    up = create_google_doc_from_html(titulo, html, access_token, timeout=timeout)
    if not up.get("ok"):
        return up
    document_id = up["document_id"]
    resultado: Dict[str, Any] = {
        "ok": True,
        "document_id": document_id,
        "web_view_link": up["web_view_link"],
        "edit_link": f"https://docs.google.com/document/d/{document_id}/edit",
        "share": share,
    }
    role = _SHARE_ROLE.get(share)
    if role:
        perm = share_anyone(document_id, access_token, role=role, timeout=timeout)
        if not perm.get("ok"):
            # O Doc já existe — devolver o link mesmo sem compartilhamento,
            # marcando o aviso para o chamador decidir (doc ainda restrito).
            resultado["ok"] = True
            resultado["aviso"] = (
                "Documento criado, mas o link compartilhável falhou: "
                + str(perm.get("erro"))
            )
            resultado["share"] = "restricted"
            return resultado
    return resultado
