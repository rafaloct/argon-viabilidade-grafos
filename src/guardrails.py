"""Guard-rails determinísticos da camada de IA generativa (Fase 1 — Genkit).

Lei de Ferro do projeto: ``src/engine.py`` (FinancialViabilityDAG) é a única
autoridade numérica e jurídica. Texto gerado por LLM nunca transporta cifras
livres — toda referência quantitativa sai do modelo como token simbólico
``{{NODE:<campo_mvps>}}`` ou ``{{KPI:<caminho.no.resultado>}}`` e é resolvida
pelo backend a partir do grafo/JSON determinístico.

Três barreiras implementadas aqui:

1. **Zero-Float Generation** — ``bind_tokens`` substitui tokens por valores
   formatados do DAG e registra a linhagem de cada substituição.
2. **Numeric Leak Detector** — ``scan_numeric_leaks`` rejeita prosa do LLM que
   contenha ``R$`` ou ``%`` fora de tokens (exceto literais normativos da
   allowlist, ex.: Lei nº 7.827/1989, LC nº 214/2025, marcos 1993/2045).
3. **Pseudonimização LGPD** — ``pseudonymize_pii``/``rehydrate_pii`` trocam
   PII direta (CNPJ/CPF, razão social, WhatsApp) por tokens antes do envio ao
   modelo e reidratam localmente na montagem do documento.
"""

from __future__ import annotations

import re
from typing import Any, Callable, Dict, List, Mapping, Optional, Tuple

# ---------------------------------------------------------------------------
# 1. Token Binding
# ---------------------------------------------------------------------------

TOKEN_RE = re.compile(r"\{\{(NODE|KPI|PII|REF):([A-Za-z0-9_.\[\]-]+)\}\}")

# Literais normativos e históricos que a prosa pode citar sem token (fontes em
# src/legal.py e no Plano Estratégico TO 1993–2010 / Tocantins 2045).
NORMATIVE_LITERAL_ALLOWLIST = (
    "7.827/1989",
    "13.999/2020",
    "13.709/2018",
    "123/2006",
    "214/2025",
    "227/2026",
    "132/2023",
    "4.889/2021",
    "1.700",
    "1993",
    "2010",
    "2045",
)

_NUM_MONEY_RE = re.compile(r"R\$\s*[\d\.,]+")
_NUM_PCT_RE = re.compile(r"(?<![\d.,])\d{1,3}(?:[.,]\d+)?\s*%")


def _strip_allowlisted(text: str) -> str:
    cleaned = text
    for literal in NORMATIVE_LITERAL_ALLOWLIST:
        cleaned = cleaned.replace(literal, "")
    return cleaned


def scan_numeric_leaks(text: str) -> List[Dict[str, Any]]:
    """Varre a saída crua do LLM à procura de cifras fora de tokens.

    Deve ser chamado ANTES de ``bind_tokens`` (o texto renderizado contém
    números legítimos vindos do DAG). Retorna lista de infrações
    ``{"tipo": "moeda"|"percentual", "trecho": str, "pos": int}`` — lista
    vazia significa conformidade com a Zero-Float Generation Rule.
    """
    cleaned = _strip_allowlisted(text)
    leaks: List[Dict[str, Any]] = []
    for m in _NUM_MONEY_RE.finditer(cleaned):
        leaks.append({"tipo": "moeda", "trecho": m.group(0), "pos": m.start()})
    for m in _NUM_PCT_RE.finditer(cleaned):
        leaks.append({"tipo": "percentual", "trecho": m.group(0), "pos": m.start()})
    return leaks


def resolve_json_path(data: Any, path: str) -> Any:
    """Resolve ``a.b[0].c`` num dict/list aninhado; retorna None se ausente."""
    cur = data
    for part in re.split(r"\.", path):
        if part == "":
            continue
        m = re.fullmatch(r"([A-Za-z0-9_-]+)(?:\[(\d+)\])?", part)
        if not m:
            return None
        key, idx = m.group(1), m.group(2)
        if isinstance(cur, Mapping):
            if key not in cur:
                return None
            cur = cur[key]
        else:
            return None
        if idx is not None:
            i = int(idx)
            if not isinstance(cur, (list, tuple)) or i >= len(cur):
                return None
            cur = cur[i]
    return cur


def fmt_brl(valor: Any) -> str:
    try:
        v = float(valor)
    except (TypeError, ValueError):
        return str(valor)
    s = f"{abs(v):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {'-' if v < 0 else ''}{s}"


def fmt_pct(valor: Any, casas: int = 2) -> str:
    try:
        v = float(valor)
    except (TypeError, ValueError):
        return str(valor)
    return f"{v:.{casas}f}".replace(".", ",") + "%"


def _heuristic_format(value: Any) -> str:
    """Formatação pt-BR conservadora por magnitude quando o token não declara
    um tipo explícito: valores >= 1000 tratados como monetário."""
    if isinstance(value, bool):
        return "sim" if value else "não"
    if isinstance(value, (int, float)):
        if abs(value) >= 1000:
            return fmt_brl(value)
        return f"{value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return str(value)


def bind_tokens(
    text: str,
    resolver: Callable[[str, str], Any],
    formatter: Optional[Callable[[Any], str]] = None,
) -> Tuple[str, List[Dict[str, Any]], List[str]]:
    """Substitui tokens ``{{NODE:key}}``/``{{KPI:path}}``/``{{PII:campo}}``.

    ``resolver(kind, key)`` devolve o valor bruto do nó; ``formatter`` (default
    ``_heuristic_format``) converte para texto pt-BR. Retorna
    ``(texto_renderizado, bindings, unresolved)`` — ``bindings`` alimenta o
    ``lineage_manifest`` do dossiê e ``unresolved`` lista chaves sem valor
    (o token é preservado literalmente, fail-visible).
    """
    fmt = formatter or _heuristic_format
    bindings: List[Dict[str, Any]] = []
    unresolved: List[str] = []

    def _sub(match: "re.Match[str]") -> str:
        kind, key = match.group(1), match.group(2)
        value = resolver(kind, key)
        if value is None:
            unresolved.append(key)
            return match.group(0)
        rendered = fmt(value)
        bindings.append({"token": match.group(0), "kind": kind, "key": key, "valor": value})
        return rendered

    return TOKEN_RE.sub(_sub, text), bindings, unresolved


def kpi_resolver(result: Mapping[str, Any], inputs: Mapping[str, Any]) -> Callable[[str, str], Any]:
    """Resolver padrão: ``KPI`` navega no resultado do DAG, ``NODE`` nos inputs
    MVPS, ``PII`` também nos inputs (campos de identificação)."""

    def _resolve(kind: str, key: str) -> Any:
        if kind == "KPI":
            return resolve_json_path(result, key)
        if kind in ("NODE", "PII"):
            return inputs.get(key)
        return None

    return _resolve


# ---------------------------------------------------------------------------
# 2. Pseudonimização LGPD (Art. 7º, V — execução de contrato de financiamento)
# ---------------------------------------------------------------------------

PII_FIELDS = (
    "cnpj_ou_cpf",
    "razao_social",
    "nome",
    "phone",
    "whatsapp",
)


def pseudonymize_pii(inputs: Mapping[str, Any]) -> Tuple[Dict[str, Any], Dict[str, str]]:
    """Substitui PII direta por ``{{PII:<campo>}}`` para envio ao LLM.

    Retorna ``(payload_pseudonimizado, mapa_reidratacao)``; o mapa fica
    exclusivamente no backend e alimenta ``rehydrate_pii`` na montagem final.
    """
    sanitized: Dict[str, Any] = dict(inputs)
    mapping: Dict[str, str] = {}
    for field in PII_FIELDS:
        value = sanitized.get(field)
        if value not in (None, ""):
            mapping[field] = str(value)
            sanitized[field] = f"{{{{PII:{field}}}}}"
    return sanitized, mapping


def rehydrate_pii(text: str, mapping: Mapping[str, str]) -> str:
    """Reidrata tokens ``{{PII:<campo>}}`` com os valores reais (backend-only)."""
    def _sub(match: "re.Match[str]") -> str:
        return mapping.get(match.group(1), match.group(0))

    return re.sub(r"\{\{PII:([A-Za-z0-9_]+)\}\}", _sub, text)
