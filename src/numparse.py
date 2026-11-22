"""Parser numérico pt-BR único (AUD-MET-03).

Regras:
- ``R$``, ``%`` e espaços são ignorados.
- Ponto é milhar quando forma grupos de exatamente 3 dígitos (``1.500.000``,
  ``R$ 1.000``); o primeiro grupo não pode começar com 0 (``0.500`` é decimal).
- Vírgula é decimal (``1.234,56``). Com ``us_thousands=True`` aceita-se também
  ``1,234`` como milhar (contexto de texto livre/chat).
- ``1,234.56`` (vírgula antes do ponto) é inequívoco e lido como en-US.
- Entrada não parseável, ambígua (``1.2.3``) ou não finita levanta ``ValueError``.
"""
from __future__ import annotations

import math
import re
from typing import Any, List, Optional

_MILHAR_PONTO = re.compile(r"[1-9]\d{0,2}(?:\.\d{3})+")
_MILHAR_VIRGULA = re.compile(r"[1-9]\d{0,2}(?:,\d{3})+")
_DECIMAL = re.compile(r"\d+(?:\.\d+)?|\.\d+")


def parse_number(raw: Any, *, us_thousands: bool = False, dot_thousands: bool = True) -> float:
    """Converte ``raw`` em float; levanta ``ValueError`` se não for inequívoco.

    ``dot_thousands=False`` trata ponto único como decimal (taxas/percentuais).
    """
    if isinstance(raw, bool):
        raise ValueError(f"valor booleano não numérico: {raw!r}")
    if isinstance(raw, (int, float)):
        out = float(raw)
        if not math.isfinite(out):
            raise ValueError(f"número não finito: {raw!r}")
        return out
    s = re.sub(r"[\s\u00a0]", "", str(raw)).replace("R$", "").replace("%", "")
    sign = -1.0 if s.startswith("-") else 1.0
    s = s.lstrip("+-")
    if not s:
        raise ValueError(f"número vazio: {raw!r}")
    if "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):
            inteiro, dec = s.rsplit(",", 1)
            ok = bool(_MILHAR_PONTO.fullmatch(inteiro)) or inteiro.isdigit()
            s = inteiro.replace(".", "") + "." + dec
        else:
            inteiro, dec = s.rsplit(".", 1)
            ok = bool(_MILHAR_VIRGULA.fullmatch(inteiro)) or inteiro.isdigit()
            s = inteiro.replace(",", "") + "." + dec
        if not ok or not dec.isdigit():
            raise ValueError(f"formato numérico inválido: {raw!r}")
    elif "," in s:
        if us_thousands and _MILHAR_VIRGULA.fullmatch(s):
            s = s.replace(",", "")
        elif s.count(",") == 1:
            s = s.replace(",", ".")
        else:
            raise ValueError(f"formato numérico ambíguo: {raw!r}")
    elif "." in s:
        if dot_thousands and _MILHAR_PONTO.fullmatch(s):
            s = s.replace(".", "")
        elif s.count(".") > 1:
            raise ValueError(f"formato numérico ambíguo: {raw!r}")
    if not _DECIMAL.fullmatch(s):
        raise ValueError(f"número não parseável: {raw!r}")
    out = float(s)
    if not math.isfinite(out):
        raise ValueError(f"número não finito: {raw!r}")
    return sign * out


def to_float(
    val: Any,
    default: float = 0.0,
    *,
    errors: Optional[List[str]] = None,
    campo: str = "",
    **kw: Any,
) -> float:
    """Versão tolerante: ``None``/vazio/bool => ``default`` sem erro; texto não
    parseável (ou número não finito) => ``default`` **e** mensagem em ``errors``."""
    if val is None or isinstance(val, bool) or (isinstance(val, str) and not val.strip()):
        return default
    try:
        return parse_number(val, **kw)
    except ValueError as exc:
        if errors is not None:
            errors.append(f"{campo + ': ' if campo else ''}{exc}")
        return default
