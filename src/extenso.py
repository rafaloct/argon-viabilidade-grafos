"""Valores por extenso pt_BR — confirmação de parse em 1 mensagem.

Extraído de ``whatsapp_collection.py`` (FILA-WA-01) para ser reusado também
pela extração de voz (FILA-EXTR-01): valores monetários informais voltam ao
produtor como ``R$ 30,50 (trinta reais e cinquenta centavos)``, eliminando o
round trip manual de confirmação de parse — o mesmo texto serve à coleta
WhatsApp e à mensagem de confirmação do ``voiceToMvpsFlow``.

Mantém o contrato original: campos monetários (``*_rs``, ``preco_*``,
capex/orçamento/folha) ganham máscara BRL + por extenso em reais; demais
numéricos (capacidade, kg) ganham milhar + por extenso simples; valores não
numéricos voltam ao formato curto ``label=valor``.
"""

from __future__ import annotations

import math
import re
from typing import Any, Optional

try:  # num2words >= 0.5.13 — por extenso pt_BR (spec FILA-WA-01/FILA-EXTR-01)
    from num2words import num2words as _num2words
except Exception:  # pragma: no cover - ambiente sem a dependência
    _num2words = None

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
