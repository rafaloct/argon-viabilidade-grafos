"""Enriquecimento de inputs MVPS a partir do CNPJ via BrasilAPI.

Consulta pública https://brasilapi.com.br/api/cnpj/v1/{cnpj} e mapeia os campos
cadastrais para os nós-raiz do MVPS, derivando o setor a partir do CNAE fiscal.
"""

from __future__ import annotations
import re
from typing import Any, Dict, Optional

import httpx

from src.engine import detect_missing_human_inputs

BRASILAPI_CNPJ_URL = "https://brasilapi.com.br/api/cnpj/v1/"
TIMEOUT_SECONDS = 10.0


def cnae_to_setor(codigo: Any) -> str:
    """Mapeia os 2 primeiros dígitos do CNAE fiscal para o setor MVPS."""
    try:
        prefix = int(str(codigo).strip()[:2])
    except (TypeError, ValueError):
        return "SERVICOS"
    if prefix in (1, 2, 3):
        return "AGROPECUARIA"
    if 5 <= prefix <= 33:
        return "INDUSTRIA"
    if prefix in (45, 46, 47):
        return "COMERCIO"
    return "SERVICOS"


def enrich_from_cnpj(cnpj_digits: str, client: Optional[httpx.Client] = None) -> Dict[str, Any]:
    """
    Busca dados cadastrais do CNPJ na BrasilAPI e retorna:

    - ``resolved``: campos do MVPS preenchidos (razao_social, municipio, uf,
      setor via CNAE, cnpj_ou_cpf);
    - ``unresolved``: nós-raiz humanos que permanecem pendentes;
    - ``fonte``: origem dos dados;
    - ``cnae``: bloco bruto do CNAE fiscal.

    Levanta ``ValueError`` para CNPJ inválido e ``httpx.HTTPError`` em falhas
    de rede/HTTP da BrasilAPI.
    """
    digits = re.sub(r"\D", "", cnpj_digits or "")
    if len(digits) != 14:
        raise ValueError("CNPJ deve ter 14 dígitos numéricos")

    owns_client = client is None
    http = client or httpx.Client(timeout=TIMEOUT_SECONDS)
    try:
        resp = http.get(f"{BRASILAPI_CNPJ_URL}{digits}")
        resp.raise_for_status()
        data = resp.json()
    finally:
        if owns_client:
            http.close()

    uf = str(data.get("uf") or "").strip().upper()
    setor = cnae_to_setor(data.get("cnae_fiscal"))
    resolved = {
        "cnpj_ou_cpf": digits,
        "razao_social": data.get("razao_social") or "",
        "municipio": data.get("municipio") or "",
        "uf": uf,
        "setor": setor,
    }
    resolved = {k: v for k, v in resolved.items() if v not in ("", None)}

    unresolved = [
        m["node_id"]
        for m in detect_missing_human_inputs({"cnpj_ou_cpf": digits})
    ]

    return {
        "resolved": resolved,
        "unresolved": unresolved,
        "fonte": "brasilapi",
        "cnae": {
            "codigo": data.get("cnae_fiscal"),
            "descricao": data.get("cnae_fiscal_descricao"),
            "setor_derivado": setor,
        },
    }
