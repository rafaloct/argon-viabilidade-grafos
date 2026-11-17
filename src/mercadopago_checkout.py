"""Conector Mercado Pago — cobrança da taxa de elaboração do projeto.

A taxa de elaboração e o no ``custo_projeto_total`` do DAG
(``taxa_elaboracao_projeto_pct_fin`` = 2% sobre o financiamento de fomento
simulado). Este modulo implementa o checkout dessa cobranca:

- ``create_preference`` — Checkout Pro (preferencia hospedada no Mercado
  Pago; o ``init_point`` redireciona o proponente para o checkout).
- ``verify_webhook_signature`` — validacao HMAC-SHA256 do header
  ``x-signature`` (``ts=...,v1=...``) com ``MERCADOPAGO_WEBHOOK_SECRET``,
  conforme o manifest oficial
  ``id:{data.id};request-id:{x-request-id};ts:{ts};``.
- ``fetch_payment`` — reconsulta server-side do pagamento notificado; a
  fonte de verdade do status e sempre a API do MP, nunca o corpo do
  webhook (defesa contra notificacao forjada).

Credenciais via ambiente (Dokploy env / GitHub secrets — nunca em codigo):
``MERCADOPAGO_ACCESS_TOKEN`` (server-side), ``MERCADOPAGO_PUBLIC_KEY``
(exposta ao front via ``/config/public``) e ``MERCADOPAGO_WEBHOOK_SECRET``.

Nunca levanta excecao por falha de rede/HTTP — retorna dicts com ``ok`` e
``erro`` para o chamador decidir o status HTTP.
"""

from __future__ import annotations

import hashlib
import hmac
import os
from typing import Any, Dict, Optional

import httpx

MP_API_BASE = "https://api.mercadopago.com"
MP_TIMEOUT_SECONDS = 10.0
MP_STATEMENT_DESCRIPTOR = "DESENVOLVE TO"
TAXA_ITEM_ID = "taxa-elaboracao-projeto"
TAXA_ITEM_TITLE = "Taxa de elaboracao do projeto empresarial — Desenvolve TO"


def get_access_token() -> str:
    return os.environ.get("MERCADOPAGO_ACCESS_TOKEN", "").strip()


def get_public_key() -> str:
    return os.environ.get("MERCADOPAGO_PUBLIC_KEY", "").strip()


def get_webhook_secret() -> str:
    return os.environ.get("MERCADOPAGO_WEBHOOK_SECRET", "").strip()


def is_configured() -> bool:
    """True quando o access token esta presente (checkout operante)."""
    return bool(get_access_token())


def _auth_headers() -> Dict[str, str]:
    return {
        "Authorization": f"Bearer {get_access_token()}",
        "Content-Type": "application/json",
    }


def create_preference(
    valor_rs: float,
    external_reference: str,
    titulo: str = TAXA_ITEM_TITLE,
    notification_url: Optional[str] = None,
    payer_email: Optional[str] = None,
    back_urls: Optional[Dict[str, str]] = None,
    metadata: Optional[Dict[str, Any]] = None,
    timeout: float = MP_TIMEOUT_SECONDS,
) -> Dict[str, Any]:
    """Cria preferencia do Checkout Pro e devolve o link de pagamento.

    Retorna ``{"ok": True, "preference_id", "init_point",
    "sandbox_init_point"}`` ou ``{"ok": False, "erro", "status"}``. Nunca
    levanta excecao — indisponibilidade do MP nao pode quebrar a API.
    """
    if not is_configured():
        return {"ok": False, "erro": "MERCADOPAGO_ACCESS_TOKEN nao configurado", "status": 503}
    payload: Dict[str, Any] = {
        "items": [
            {
                "id": TAXA_ITEM_ID,
                "title": titulo,
                "quantity": 1,
                "unit_price": round(float(valor_rs), 2),
                "currency_id": "BRL",
            }
        ],
        "external_reference": external_reference,
        "statement_descriptor": MP_STATEMENT_DESCRIPTOR,
    }
    if notification_url:
        payload["notification_url"] = notification_url
    if payer_email:
        payload["payer"] = {"email": payer_email}
    if back_urls:
        payload["back_urls"] = back_urls
        payload["auto_return"] = "approved"
    if metadata:
        payload["metadata"] = metadata
    try:
        resp = httpx.post(
            f"{MP_API_BASE}/checkout/preferences",
            headers=_auth_headers(),
            json=payload,
            timeout=timeout,
        )
        if resp.status_code >= 400:
            return {"ok": False, "erro": f"Mercado Pago HTTP {resp.status_code}: {resp.text[:300]}", "status": resp.status_code}
        data = resp.json()
        return {
            "ok": True,
            "preference_id": data.get("id"),
            "init_point": data.get("init_point"),
            "sandbox_init_point": data.get("sandbox_init_point"),
        }
    except Exception as exc:  # noqa: BLE001 - rede indisponivel nao derruba a avaliacao
        return {"ok": False, "erro": f"Falha ao contatar o Mercado Pago: {exc}", "status": 502}


def fetch_payment(payment_id: str, timeout: float = MP_TIMEOUT_SECONDS) -> Optional[Dict[str, Any]]:
    """Reconsulta o pagamento na API do MP (fonte canonica do status).

    Retorna o dict do pagamento ou ``None`` em qualquer falha. Nunca
    levanta excecao.
    """
    if not is_configured() or not payment_id:
        return None
    try:
        resp = httpx.get(
            f"{MP_API_BASE}/v1/payments/{payment_id}",
            headers=_auth_headers(),
            timeout=timeout,
        )
        resp.raise_for_status()
        data = resp.json()
        return data if isinstance(data, dict) else None
    except Exception:  # noqa: BLE001
        return None


def verify_webhook_signature(
    x_signature: Optional[str],
    x_request_id: Optional[str],
    data_id: Optional[str],
) -> bool:
    """Valida o header ``x-signature`` do webhook conforme manifest oficial.

    ``manifest = "id:{data.id};request-id:{x_request_id};ts:{ts};"`` —
    HMAC-SHA256 com ``MERCADOPAGO_WEBHOOK_SECRET`` comparado ao ``v1`` em
    tempo constante. Retorna ``False`` se o segredo nao estiver
    configurado, se faltar qualquer peca ou se a assinatura divergir.
    """
    secret = get_webhook_secret()
    if not secret or not x_signature or not x_request_id or not data_id:
        return False
    params = dict(
        kv.split("=", 1) for kv in x_signature.split(",") if "=" in kv
    )
    ts = params.get("ts", "").strip()
    v1 = params.get("v1", "").strip()
    if not ts or not v1:
        return False
    data_id_norm = str(data_id).lower() if str(data_id).isalnum() else str(data_id)
    manifest = f"id:{data_id_norm};request-id:{x_request_id};ts:{ts};"
    expected = hmac.new(
        secret.encode("utf-8"), manifest.encode("utf-8"), hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(expected, v1)


def parse_webhook_notification(
    query_params: Dict[str, Any], body: Any
) -> Dict[str, Any]:
    """Normaliza a notificacao do MP (duas formas suportadas).

    - Webhooks (JSON): ``{"action": "payment.updated", "type": "payment",
      "data": {"id": "123"}, "live_mode": true}`` — o ``data.id`` tambem
      costuma vir como query param ``?data.id=123&type=payment``.
    - IPN legado: query ``?topic=payment&id=123`` (sem corpo JSON).
    - ``merchant_order``: topic ``merchant_order`` com ``id`` do recurso.

    Devolve ``{"tipo", "acao", "data_id", "resource", "live_mode"}`` —
    ``data_id`` ja normalizado para str.
    """
    body = body if isinstance(body, dict) else {}
    tipo = (
        query_params.get("type")
        or query_params.get("topic")
        or body.get("type")
        or body.get("topic")
        or ""
    )
    data_id = (
        query_params.get("data.id")
        or query_params.get("id")
        or (body.get("data") or {}).get("id")
        or body.get("id")
    )
    return {
        "tipo": str(tipo),
        "acao": str(body.get("action") or ""),
        "data_id": "" if data_id is None else str(data_id),
        "resource": str(query_params.get("resource") or body.get("resource") or ""),
        "live_mode": bool(body.get("live_mode", True)),
    }


def resumo_pagamento(payment: Dict[str, Any]) -> Dict[str, Any]:
    """Extrai os campos uteis do pagamento para persistir no projeto."""
    return {
        "payment_id": str(payment.get("id") or ""),
        "status": payment.get("status"),
        "status_detail": payment.get("status_detail"),
        "valor_pago_rs": payment.get("transaction_amount"),
        "metodo": payment.get("payment_method_id"),
        "external_reference": payment.get("external_reference"),
        "data_aprovacao": payment.get("date_approved"),
    }
