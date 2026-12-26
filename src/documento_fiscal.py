"""CPF e CNPJ: normalização e dígito verificador, incluindo CNPJ com letras.

Desde julho/2026 a Receita emite CNPJ alfanumérico (IN RFB nº 2.229/2024): as
12 primeiras posições aceitam 0-9 e A-Z; os dois dígitos verificadores seguem
numéricos. O cálculo é o mesmo módulo 11, com o valor de cada caractere igual
ao código ASCII menos 48. CNPJ só com números continua válido, sem mudança.
"""

from __future__ import annotations

import re
from typing import Any, Sequence

_CNPJ_RE = re.compile(r"[0-9A-Z]{12}[0-9]{2}")
_CPF_RE = re.compile(r"[0-9]{11}")
_PESOS_CNPJ = (6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2)
_PESOS_CPF = (11, 10, 9, 8, 7, 6, 5, 4, 3, 2)


def normalizar(valor: Any) -> str:
    """Tira a máscara e passa para maiúsculas, **sem apagar letras**.

    Texto sem nenhum número não é documento (o dígito verificador é sempre
    numérico) e devolve vazio.
    """
    doc = re.sub(r"[^0-9A-Z]", "", str(valor or "").upper())
    return doc if re.search(r"[0-9]", doc) else ""


def _dv(base: str, pesos: Sequence[int]) -> int:
    resto = sum((ord(c) - 48) * p for c, p in zip(base, pesos)) % 11
    return 0 if resto < 2 else 11 - resto


def _confere(doc: str, pesos: Sequence[int]) -> bool:
    base = doc[:-2]
    d1 = _dv(base, pesos[1:])
    return doc == f"{base}{d1}{_dv(f'{base}{d1}', pesos)}"


def cnpj_valido(doc: str) -> bool:
    """``doc`` já normalizado."""
    return bool(_CNPJ_RE.fullmatch(doc)) and len(set(doc)) > 1 and _confere(doc, _PESOS_CNPJ)


def cpf_valido(doc: str) -> bool:
    """``doc`` já normalizado."""
    return bool(_CPF_RE.fullmatch(doc)) and len(set(doc)) > 1 and _confere(doc, _PESOS_CPF)
