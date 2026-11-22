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
   PII direta (CNPJ/CPF, razão social, WhatsApp, e-mail, RG, endereço, CEP —
   inclusive em dicts/listas aninhados, ex.: ``participantes[0].cpf``) por
   tokens antes do envio ao modelo e reidratam localmente na montagem do
   documento; ``sanitize_pii`` mascara PII em texto livre e
   ``is_free_model``/``free_tier_pii_allowed`` impedem PII em provedores
   ``:free``.
"""

from __future__ import annotations

import os
import re
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional, Tuple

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
_NUM_PCT_RE = re.compile(r"(?<![\d.,])\d+(?:[.,]\d+)?\s*%")
_UNIT_WORDS = r"(?:meses|m[eê]s|anos?|dias?|vezes|kg|x)"
_NUM_UNIT_RE = re.compile(
    rf"(?<![\d.,])\d+(?:[.,]\d+)?\s*{_UNIT_WORDS}(?!\w)", re.IGNORECASE
)

_NORM_KEYWORD = (
    r"(?:Lei\s+Complementar|Lei|LC|EC|Emenda\s+Constitucional|Decreto(?:-Lei)?|"
    r"Portaria|Resolu[çc][ãa]o(?:\s+CMN|\s+BACEN)?|Res\.(?:\s*CMN)?|"
    r"Instru[çc][ãa]o\s+Normativa(?:\s+RFB)?|IN(?:\s+RFB)?|MP|Medida\s+Provis[óo]ria)"
)
_NORM_REF_RE = re.compile(
    rf"(?<!\w){_NORM_KEYWORD}\s*(?:n(?:\.\s*)?[º°o]?\.?\s*)?"
    r"\d{1,3}(?:\.\d{3})*(?:/\d{2,4})?(?![\d%])"
)
_NORM_SLASH_RE = re.compile(
    r"(?<![\d./])(?:"
    + "|".join(re.escape(l) for l in NORMATIVE_LITERAL_ALLOWLIST if "/" in l)
    + r")(?![\d/%])"
)
_YEAR_MARKS = tuple(l for l in NORMATIVE_LITERAL_ALLOWLIST if re.fullmatch(r"\d{4}", l))
_YEAR_RE = re.compile(r"(?<![\d.,/$])(?:" + "|".join(_YEAR_MARKS) + r")(?![\d/])(?![.,]\d)")
_YEAR_BAD_AFTER_RE = re.compile(
    rf"\s*(?:%|ao\s+(?:m[eê]s|ano|dia)\b|{_UNIT_WORDS}(?!\w))", re.IGNORECASE
)
_YEAR_BAD_BEFORE_RE = re.compile(r"R\$\s*$")


def _blank(m: "re.Match[str]") -> str:
    return " " * len(m.group(0))


def strip_normative_literals(text: str) -> str:
    """Remove (substituindo por espaços, preservando posições) apenas literais
    em **contexto normativo**: referência com palavra-chave (``Lei nº``, ``LC``,
    ``Res. CMN``, ``IN RFB``…), diplomas ``NNN/AAAA`` da allowlist com *word
    boundary* e marcos históricos (1993/2010/2045) isolados — nunca após
    ``R$`` nem seguidos de ``%``/unidade (``R$ 2045``, ``1993%`` permanecem).
    """
    out = _NORM_REF_RE.sub(_blank, text or "")
    out = _NORM_SLASH_RE.sub(_blank, out)

    def _year(m: "re.Match[str]") -> str:
        if _YEAR_BAD_BEFORE_RE.search(out[: m.start()]) or _YEAR_BAD_AFTER_RE.match(out, m.end()):
            return m.group(0)
        return _blank(m)

    return _YEAR_RE.sub(_year, out)


def _strip_allowlisted(text: str) -> str:
    return strip_normative_literals(TOKEN_RE.sub(_blank, text or ""))


def scan_numeric_leaks(text: str) -> List[Dict[str, Any]]:
    """Varre a saída crua do LLM à procura de cifras fora de tokens.

    Deve ser chamado ANTES de ``bind_tokens`` (o texto renderizado contém
    números legítimos vindos do DAG). Tokeniza primeiro (``{{…}}`` removidos),
    isola só literais em contexto normativo e detecta moeda, percentual e
    número com unidade (meses/anos/dias/vezes/x/kg). Retorna lista de
    infrações ``{"tipo": "moeda"|"percentual"|"unidade", "trecho": str,
    "pos": int}`` — vazia significa conformidade com a Zero-Float Rule.
    """
    cleaned = _strip_allowlisted(text)
    leaks: List[Dict[str, Any]] = []
    for tipo, rx in (("moeda", _NUM_MONEY_RE), ("percentual", _NUM_PCT_RE), ("unidade", _NUM_UNIT_RE)):
        for m in rx.finditer(cleaned):
            leaks.append({"tipo": tipo, "trecho": m.group(0), "pos": m.start()})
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
    "nome_completo",
    "nome_fantasia",
    "phone",
    "whatsapp",
    "telefone",
    "cpf",
    "cnpj",
    "email",
    "rg",
    "endereco",
    "logradouro",
    "cep",
)

_PII_FIELDS_SET = frozenset(PII_FIELDS)


def pseudonymize_pii(inputs: Mapping[str, Any]) -> Tuple[Dict[str, Any], Dict[str, str]]:
    """Substitui PII direta por ``{{PII:<caminho>}}`` para envio ao LLM.

    Recursiva: campos de ``PII_FIELDS`` (comparação lowercase) são trocados em
    qualquer profundidade — ``{{PII:cnpj_ou_cpf}}`` na raiz,
    ``{{PII:participantes[0].cpf}}`` em aninhados. Retorna
    ``(payload_pseudonimizado, mapa_reidratacao)``; o mapa fica exclusivamente
    no backend e alimenta ``rehydrate_pii`` na montagem final. O ``inputs``
    original nunca é mutado.
    """
    mapping: Dict[str, str] = {}

    def _walk(node: Any, path: str) -> Any:
        if isinstance(node, Mapping):
            out: Dict[str, Any] = {}
            changed = False
            for k, v in node.items():
                key_path = f"{path}.{k}" if path else str(k)
                if str(k).lower() in _PII_FIELDS_SET and v not in (None, ""):
                    mapping[key_path] = str(v)
                    out[k] = f"{{{{PII:{key_path}}}}}"
                    changed = True
                else:
                    nv = _walk(v, key_path)
                    out[k] = nv
                    changed = changed or nv is not v
            return out if changed else node
        if isinstance(node, list):
            out_l: List[Any] = []
            changed_l = False
            for i, v in enumerate(node):
                nv = _walk(v, f"{path}[{i}]")
                out_l.append(nv)
                changed_l = changed_l or nv is not v
            return out_l if changed_l else node
        return node

    return _walk(dict(inputs), ""), mapping


def rehydrate_pii(text: str, mapping: Mapping[str, str]) -> str:
    """Reidrata tokens ``{{PII:<caminho>}}`` com os valores reais (backend-only)."""
    def _sub(match: "re.Match[str]") -> str:
        return mapping.get(match.group(1), match.group(0))

    return re.sub(r"\{\{PII:([A-Za-z0-9_.\[\]-]+)\}\}", _sub, text)


# ---------------------------------------------------------------------------
# 3. Sanitização LGPD de texto livre + fronteira de provedores :free
# ---------------------------------------------------------------------------

# Telefone (AUD-MET-25): exige contexto, para não mascarar valores monetários
# de 10-11 dígitos ("financiamento de 1234567890 reais"). Três formas aceitas:
#   1. palavra-chave (tel|fone|celular|whats|zap) + DDD válido + número;
#   2. DDD entre parênteses ou seguido de separador + separador interno
#      (``(63) 98450-5563``, ``63 3215-1234``, ``+55 63 98450-5563``);
#   3. corrida sem separadores só com DDD válido + prefixo ``9`` (11 dígitos),
#      fora de contexto monetário (``R$``, vírgula/ponto decimal).
_DDD = r"(?:1[1-9]|2[12478]|3[1-578]|4[1-9]|5[1345]|6[1-9]|7[134579]|8[1-9]|9[1-9])"
_PHONE_RE = re.compile(
    rf"(?i:\b(?:tel(?:efone)?|fone|cel(?:ular)?|whats(?:app)?|zap)\b[\s:.\-nº°]*)"
    rf"(?:\+?55[\s-]?)?\(?{_DDD}\)?[\s.-]?9?\d{{4}}[-.\s]?\d{{4}}(?![\d])"
    rf"|(?<![\d.,])(?:\+?55[\s-]?)?(?:\({_DDD}\)[\s.-]?|{_DDD}[\s.-])"
    rf"9?\d{{4}}[-.\s]\d{{4}}(?!\d)"
    rf"|(?<![\d.,$])(?<!\$\s)(?:\+?55)?{_DDD}9\d{{8}}(?!\d|[.,]\d)"
)

_PII_PATTERNS: Tuple[Tuple[str, "re.Pattern[str]", str], ...] = (
    ("cnpj", re.compile(r"\b\d{2}[.\s]?\d{3}[.\s]?\d{3}[/\s]?\d{4}[-\s]?\d{2}\b"), "[cnpj_removido]"),
    ("cpf", re.compile(r"\b\d{3}[.\s]?\d{3}[.\s]?\d{3}[-.\s]?\d{2}\b"), "[cpf_removido]"),
    ("email", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"), "[email_removido]"),
    ("phone", _PHONE_RE, "[fone_removido]"),
    ("rg", re.compile(
        r"\b\d{1,2}\.\d{3}\.\d{3}-[\dXx]\b|\bRG[\s:nº°.]*\d[\d.\-Xx]{5,11}",
        re.IGNORECASE), "[rg_removido]"),
    ("cep", re.compile(
        r"\b\d{5}-\d{3}\b|\bCEP[\s:nº°.]*\d{5}-?\d{3}",
        re.IGNORECASE), "[cep_removido]"),
    ("endereco", re.compile(
        r"\b(?:Rua|Avenida|Av\.?|Travessa|Alameda|Quadra|Qd\.?|Rodovia)(?=\s)"
        r"[^\d\n]{0,40}?\s\d+\b",
        re.IGNORECASE), "[endereco_removido]"),
)


def sanitize_pii(
    text: str,
    known_names: Optional[Iterable[str]] = None,
    max_len: int = 4000,
) -> Tuple[str, List[str]]:
    """Mascara PII direta no texto antes de qualquer prompt/log.

    Retorna ``(texto_sanitizado, tipos_encontrados)``. Cobre CNPJ, CPF,
    e-mail, telefone, RG, CEP e endereço com número (logradouro sem número,
    ex.: "Rodovia BR-235 liga…", não é mascarado); ``known_names`` mascara
    nomes conhecidos de participantes como ``{{PII:nome}}`` (reportado como
    tipo ``"nome"``). Camada de defesa em profundidade: o worker n8n já
    aplica a mesma família de regexes — repetir aqui protege chamadas
    diretas que pulem o n8n. Trunca em ``max_len``.
    """
    found: List[str] = []
    clean = text or ""
    for nome, pattern, token in _PII_PATTERNS:
        if pattern.search(clean):
            found.append(nome)
            clean = pattern.sub(token, clean)
    for nome_pessoa in known_names or ():
        nome_pessoa = (nome_pessoa or "").strip()
        if len(nome_pessoa) < 3:
            continue
        rx = re.compile(rf"(?<!\w){re.escape(nome_pessoa)}(?!\w)", re.IGNORECASE)
        if rx.search(clean):
            if "nome" not in found:
                found.append("nome")
            clean = rx.sub("{{PII:nome}}", clean)
    return clean[:max_len], found


def is_free_model(model: str) -> bool:
    """``True`` para modelos OpenRouter do tier gratuito (sufixo ``:free``)."""
    return (model or "").strip().lower().endswith(":free")


def free_tier_pii_allowed() -> bool:
    """``True`` só quando ``AI_ALLOW_FREE_TIER_PII`` está explicitamente ativa
    (1/true/yes/sim) — default restritivo: PII nunca vai a provedor ``:free``."""
    return (os.environ.get("AI_ALLOW_FREE_TIER_PII") or "").strip().lower() in {
        "1", "true", "yes", "sim",
    }
