"""CAPAG: capacidade de pagamento das prefeituras, do Tesouro Nacional.

Lê o recorte do Tocantins gravado por ``scripts/extract_capag.py``. Não há rede em
produção: a fonte sai a cada quadrimestre. Desligado por padrão; liga com
``CAPAG_ATIVA=true``.

As regras citadas vêm da Portaria Normativa MF nº 1.583/2023, com a alteração da
nº 1.764/2024. O Tesouro avisa que esta nota é prévia: a definitiva só sai no pedido
de crédito com garantia da União.
"""

from __future__ import annotations

import json
import os
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path

from fastapi import APIRouter

_ARQUIVO = Path(__file__).with_name("tesouro_data") / "capag_to.json"
# Um quadrimestre e mais um mês de folga para a publicação.
_VALIDADE = timedelta(days=150)

DEFINICAO = (
    "CAPAG é a nota do Tesouro Nacional para a situação fiscal da prefeitura. "
    "Junta endividamento, poupança corrente e liquidez."
)
LIMITE = (
    "É uma prévia, feita com o que a prefeitura declarou. A nota definitiva só sai "
    "quando ela pede crédito com garantia da União. Não avalia a sua empresa nem o "
    "seu projeto."
)
REGRA_URL = (
    "https://www.in.gov.br/en/web/dou/-/"
    "portaria-normativa-mf-n-1.583-de-13-de-dezembro-de-2023-530597625"
)

router = APIRouter(tags=["tesouro"])


def ativa() -> bool:
    return os.environ.get("CAPAG_ATIVA", "").strip().lower() in {"1", "true", "sim"}


@lru_cache(maxsize=1)
def _dados() -> dict:
    return json.loads(_ARQUIVO.read_text(encoding="utf-8"))


def leitura(nota: str, icf: str | None) -> str:
    """O que a nota quer dizer para a prefeitura, pela portaria."""
    if nota == "n.e.":
        return (
            "O Tesouro não deu nota: a prefeitura tem Eicf, a pior nota de qualidade "
            "das informações fiscais."
        )
    if nota == "n.d.":
        return "O Tesouro não calculou a nota por problema nos dados declarados."
    if icf in {"Dicf", "Eicf"}:
        return (
            f"A qualidade das informações fiscais é {icf}. Pela portaria, isso impede a "
            "garantia da União para quem está fora do Programa de Acompanhamento e "
            "Transparência Fiscal, mesmo com nota boa."
        )
    if nota in {"A", "A+", "B", "B+"}:
        return "Com esta nota, a prefeitura atende ao requisito de CAPAG para pedir garantia da União."
    return (
        "Com esta nota, a prefeitura não atende ao requisito de CAPAG para a garantia da "
        "União. A portaria prevê exceções."
    )


def consultar(hoje: date | None = None) -> dict:
    """As notas dos 139 municípios, com data-base, definição e limite."""
    d = _dados()
    hoje = hoje or (datetime.now(timezone.utc) - timedelta(hours=3)).date()
    return {
        **{k: d[k] for k in ("fonte", "pagina", "arquivo", "licenca", "posicao", "ano_base")},
        "definicao": DEFINICAO,
        "limite": LIMITE,
        "regra_url": REGRA_URL,
        "pode_haver_mais_nova": hoje - date.fromisoformat(d["posicao"]) > _VALIDADE,
        "municipios": {
            k: {**m, "leitura": leitura(m["nota"], m["icf"])} for k, m in d["municipios"].items()
        },
    }


@router.get("/territorial/capag")
def territorial_capag() -> dict:
    """CAPAG dos municípios do Tocantins, pelo código do IBGE."""
    return {"ativa": True, **consultar()} if ativa() else {"ativa": False}
