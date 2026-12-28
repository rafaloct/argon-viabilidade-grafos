"""Flows de IA generativa — scaffold determinístico da Fase 1 (Genkit-ready).

Fronteira rígida cálculo × semântica: estes módulos apenas **estruturam**
entradas (upstream) e **compõem** narrativa (downstream). Nenhum número é
produzido aqui — os flows downstream emitem tokens ``{{NODE:...}}`` /
``{{KPI:...}}`` resolvidos por ``src.guardrails.bind_tokens`` a partir do
resultado do FinancialViabilityDAG.

Cada flow aceita um ``backend`` plugável: sem credenciais do Firebase Genkit /
Vertex AI, opera em modo ``mock_deterministic`` (heurísticas locais), mantendo
o contrato de saída idêntico para quando o backend real for conectado.
"""

from __future__ import annotations

import hashlib
import math
import re
import threading
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
from typing import Any, Callable, Dict, List, Literal, Optional, Tuple

from pydantic import BaseModel, Field, model_validator

from src import aws_bedrock, extenso, guardrails, numparse, regimes

BACKEND_ID = "mock_deterministic"


# ---------------------------------------------------------------------------
# Flow upstream 1 — voiceToMvpsFlow (transcrição → nós-raiz MVPS)
# ---------------------------------------------------------------------------

class ExtractedFieldConfidence(BaseModel):
    node_key: str = Field(description="Chave exata do INPUT_ROOT em MinimumViableProjectInputs")
    extracted_value: Any
    unit_mentioned: str = Field(default="", description="Unidade falada pelo produtor")
    normalized_to_mvps_unit: bool = True
    conversion_memory: str = ""
    confidence: float = Field(ge=0.0, le=1.0)
    verbatim_quote: str = ""
    requer_confirmacao: bool = Field(
        default=False,
        description="Valor extraído sem lastro literal no relato (ou fora da "
                    "faixa plausível) — não pode entrar no motor sem "
                    "confirmação humana (AUD-MET-18).",
    )


# Abaixo deste piso o valor não tem lastro suficiente para entrar no motor —
# espelha o `_LLM_CONFIDENCE_SEM_LASTRO` (0,3) e cobre casos intermediários
# (FILA-EXTR-01, padrão Instructor/Pydantic `low_confidence_fields`).
LOW_CONFIDENCE_THRESHOLD = 0.6


def low_confidence_fields_of(nodes: List["ExtractedFieldConfidence"]) -> List[str]:
    """Campos que exigem confirmação humana explícita: ``requer_confirmacao``
    ou confiança abaixo de ``LOW_CONFIDENCE_THRESHOLD``. Calculado
    deterministicamente aqui — a avaliação local de lastro é mais confiável
    que a auto-avaliação do modelo."""
    return [
        n.node_key for n in nodes
        if n.requer_confirmacao or n.confidence < LOW_CONFIDENCE_THRESHOLD
    ]


class VoiceMvpsExtractionSchema(BaseModel):
    transcript_raw: str
    detected_sector: Literal["INDUSTRIA", "AGROPECUARIA", "COMERCIO", "SERVICOS", "TURISMO"]
    extracted_nodes: List[ExtractedFieldConfidence]
    contaminated_defaults_to_clear: List[str] = Field(
        default_factory=list,
        description="Nós com default do caso-base que devem ir para missing_human_nodes",
    )
    confirmation_message_whatsapp: str
    low_confidence_fields: List[str] = Field(
        default_factory=list,
        description="node_keys com confiança baixa/sem lastro — sinalizados "
                    "para confirmação humana (FILA-EXTR-01; padrão Instructor).",
    )
    engine: str = BACKEND_ID

    @model_validator(mode="after")
    def _sync_low_confidence_fields(self) -> "VoiceMvpsExtractionSchema":
        self.low_confidence_fields = low_confidence_fields_of(self.extracted_nodes)
        return self


_SECTOR_KEYWORDS: List[tuple] = [
    (r"queij|leite|latic[ií]nio|gado|bovin|frango|gr[aã]o|soja|milho|arroz|"
     r"tambaqui|peixe|pisci|bode|caprin|ovelha|porco|mel\b|hortali|mandioca|"
     r"agricult|fazenda|s[ií]tio|ch[aá]cara", "AGROPECUARIA"),
    (r"f[aá]brica|ind[uú]stria|charque|processamento|beneficiamento|"
     r"frigor[ií]fico|confecc|m[oó]veis|serralheria", "INDUSTRIA"),
    (r"turismo|pousada|hotel|jalap[aã]o|restaurante|ecoturismo", "TURISMO"),
    (r"loja|venda|mercado|com[eé]rcio|revenda|armaz[eé]m", "COMERCIO"),
    (r"servi[cç]o|oficina|consultoria|energia solar|manuten[cç][aã]o", "SERVICOS"),
]

_NUM = r"(\d{1,3}(?:[.,]\d{3})+(?:[.,]\d+)?|\d+(?:[.,]\d+)?)"


def _parse_num(raw: str) -> float:
    """Converte string numérica pt-BR (``1.234,56``) ou US (``1,234.56``) para float."""
    return numparse.parse_number(raw, us_thousands=True)


def _find_number_near(text: str, keywords: List[str], window: int = 40) -> Optional[tuple]:
    """Retorna (valor_float, trecho) do número mais relevante próximo a uma keyword.

    Ordem de preferência por match: número dentro do próprio match, depois à
    frente, depois o mais próximo atrás — evita capturar cifras de cláusulas
    vizinhas (ex.: ``vendo a 28`` contaminando ``pago 14``).
    """
    for kw in keywords:
        for m in re.finditer(kw, text):
            try:
                inner = re.search(_NUM, m.group(0))
                if inner:
                    span = text[max(0, m.start() - 15): m.end() + 15]
                    return _parse_num(inner.group(1)), span.strip()
                after = re.search(_NUM, text[m.end(): m.end() + window])
                if after:
                    span = text[max(0, m.start() - window): m.end() + window]
                    return _parse_num(after.group(1)), span.strip()
                before = re.search(
                    _NUM + r"[^\d]*$", text[max(0, m.start() - window): m.start()]
                )
                if before:
                    span = text[max(0, m.start() - window): m.end() + window]
                    return _parse_num(before.group(1)), span.strip()
            except ValueError:
                continue
    return None


# Palavras que encerram o nome do produto — evita captura de lixo como
# "Queijo Por" ("queijo por ano") ou "rapadura em" ("rapadura em Palmas").
_PRODUTO_STOPWORDS = (
    r"de|do|da|em|no|na|por|para|pra|com|sem|ao|aos|a|o|e|um|uma|"
    r"reais|real|kg|quilo|litro|ano|m[êe]s|dia|semana|vez|vezes|mil"
)
_PROD_CONT = r"(?:\s+(?!%(stop)s\b)[a-zA-ZÀ-ú]+)?" % {"stop": _PRODUTO_STOPWORDS}
_PROD_CONT_DE = (
    r"(?:\s+de\s+[a-zA-ZÀ-ú]+|\s+(?!%(stop)s\b)[a-zA-ZÀ-ú]+)?"
    % {"stop": _PRODUTO_STOPWORDS}
)


def _find_product(text: str) -> Optional[str]:
    m = re.search(
        r"(queijo%(cont)s|charque|carne de bode|tambaqui|til[aá]pia|"
        r"polpa de \w+|mel\b|artesanato de \w+|arroz|milho|soja|"
        r"farinha(?:\s+de\s+\w+)?|mandioca|banana|caf[eé]|marmelada|geleia|"
        r"sorvete|doce de \w+|suco de \w+|cacha[cç]a|cerveja|sabonete|"
        r"energia solar|\w+(?=\s+(?:por quilo|por kg|por litro)))"
        % {"cont": _PROD_CONT},
        text,
    )
    if m:
        return m.group(0).strip()
    # Padrão genérico: "<verbo de produção> X" — cobre produtos fora do
    # vocabulário embutido ("produzo rapadura", "fábrica de coxim de couro").
    m = re.search(
        r"(?:produz(?:o|ir|imos|e)?\s+(?:de\s+)?|f[aá]brica\s+de\s+|"
        r"cria[cç][aã]o\s+de\s+|cultivo\s+de\s+|beneficiamento\s+de\s+|"
        r"processamento\s+de\s+|vendo\s+)"
        r"([a-zA-ZÀ-ú]+%(cont)s)" % {"cont": _PROD_CONT_DE},
        text,
    )
    if m and len(m.group(1)) > 2:
        return m.group(1).strip()
    return None


# Rótulos curtos dos nós extraídos na mensagem de confirmação WhatsApp.
_EXTRACT_NODE_LABELS = {
    "produto_principal": "produto",
    "capacidade_instalada_anual_kg": "capacidade anual",
    "preco_venda_principal_kg": "preço de venda",
    "preco_materia_prima_kg": "preço da matéria-prima",
    "municipio": "município",
}


def _node_label(node_key: str) -> str:
    return _EXTRACT_NODE_LABELS.get(node_key, node_key.replace("_", " "))


def _confirmacao_extracao(
    nodes: List[ExtractedFieldConfidence], produto: Any, sector: str
) -> str:
    """Mensagem de confirmação da extração (voz/WhatsApp): cada valor volta
    por extenso em pt_BR (``confirmacao_valor`` — FILA-WA-01/EXTR-01) e os
    campos de baixa confiança são sinalizados explicitamente para o produtor."""
    if not nodes:
        return (
            "Ainda não consegui identificar os dados do seu relato. "
            "Me conta de outro jeito? Por exemplo: 'produzo 300 kg de queijo "
            "por mês e vendo a 30 reais o quilo em Palmas'. Responda SIM para "
            "confirmar ou corrija o que estiver errado."
        )
    resumo = "; ".join(
        extenso.confirmacao_valor(
            _node_label(n.node_key), n.node_key, n.extracted_value
        )
        for n in nodes
    )
    nome = str(produto).title() if produto else "produção"
    msg = (
        f"Entendi que seu projeto é de {nome} ({sector.lower()}). "
        f"Anotei: {resumo}."
    )
    low = low_confidence_fields_of(nodes)
    if low:
        labels = ", ".join(_node_label(k) for k in dict.fromkeys(low))
        msg += (
            f" Confirme principalmente: {labels} — não consegui conferir "
            "esses valores no seu relato."
        )
    msg += (
        " Está certo? Responda SIM para confirmar ou corrija o que estiver errado."
    )
    return msg


def extract_mvps_from_transcript(
    transcript: str,
    backend: Optional[Callable[[str], VoiceMvpsExtractionSchema]] = None,
) -> VoiceMvpsExtractionSchema:
    """Mock determinístico do ``voiceToMvpsFlow``.

    Em produção, o backend real (Cloud Speech-to-Text v2 + Gemini 2.5 Flash
    com structured output) é injetado via ``backend``; aqui, heurísticas de
    regex extraem produto/setor/quantidades da transcrição pt-BR e montam o
    mesmo contrato ``VoiceMvpsExtractionSchema``.
    """
    if backend is not None:
        return backend(transcript)

    text = (transcript or "").lower()
    sector = "INDUSTRIA"
    for pattern, detected in _SECTOR_KEYWORDS:
        if re.search(pattern, text):
            sector = detected
            break

    nodes: List[ExtractedFieldConfidence] = []

    produto = _find_product(text)
    if produto:
        nodes.append(ExtractedFieldConfidence(
            node_key="produto_principal",
            extracted_value=produto.title(),
            unit_mentioned="texto",
            confidence=0.8,
            verbatim_quote=produto,
        ))

    specs = [
        ("capacidade_instalada_anual_kg",
         [_NUM + r"\s*(?:kg|quilos?|ton(?:eladas)?|unid(?:ades)?)?[^,;.]{0,30}?por ano"], 0.75),
        ("preco_venda_principal_kg",
         [_NUM + r"\s*reais\s*o\s*(?:quilo|kg|litro|cada|unidade)",
          r"vend\w*\s*a\s*" + _NUM, r"por\s+" + _NUM + r"\s*reais"], 0.7),
        ("preco_materia_prima_kg",
         [r"pago\s+" + _NUM, r"custa\s+" + _NUM, r"custo\s+de\s+" + _NUM], 0.65),
        ("capacidade_instalada_anual_kg",
         [_NUM + r"\s*(?:kg|quilos?|unid(?:ades)?)?[^,;.]{0,30}?por m[êe]s",
          _NUM + r"[^,;.]{0,20}?mensal"], 0.7),
    ]
    seen = {n.node_key for n in nodes}
    for node_key, kws, conf in specs:
        if node_key in seen:
            continue
        found = _find_number_near(text, kws)
        if found:
            valor, trecho = found
            escala_mem = ""
            if re.search(r"\bmil\b", trecho):
                valor, escala_mem = valor * 1000, f"{valor / 1000} mil → {valor}; "
            if node_key == "capacidade_instalada_anual_kg" and \
                    re.search(r"ton(?:eladas?)?\b", trecho):
                valor, escala_mem = valor * 1000, f"tonelada → {valor} kg; "
            monthly = (
                node_key == "capacidade_instalada_anual_kg"
                and re.search(r"m[êe]s|mensal", trecho) is not None
            )
            nodes.append(ExtractedFieldConfidence(
                node_key=node_key,
                extracted_value=valor * 12 if monthly else valor,
                unit_mentioned="kg/mês" if monthly else ("R$/unidade" if "reais" in trecho or "custa" in trecho or "pago" in trecho else "kg/ano"),
                normalized_to_mvps_unit=True,
                conversion_memory=(escala_mem + (f"{valor} × 12 = {valor * 12}" if monthly else f"{valor} mantido")),
                confidence=conf,
                verbatim_quote=trecho[:160],
            ))
            seen.add(node_key)

    defaults_to_clear: List[str] = []
    if produto and "charque" not in produto.lower():
        defaults_to_clear = [
            "coef_materia_prima_por_kg", "preco_materia_prima_kg",
            "coef_mat_secundario_por_kg", "preco_mat_secundario_kg",
            "subproduto_nome", "preco_venda_subproduto_kg",
            "obras_civis_total_rs", "maquinas_equipamentos_total_rs",
            "moveis_utensilios_total_rs", "folha_direta_anual_rs",
        ]

    confirmacao = _confirmacao_extracao(nodes, produto, sector)

    return VoiceMvpsExtractionSchema(
        transcript_raw=transcript or "",
        detected_sector=sector,
        extracted_nodes=nodes,
        contaminated_defaults_to_clear=defaults_to_clear,
        confirmation_message_whatsapp=confirmacao,
    )


# ---------------------------------------------------------------------------
# Backend LLM real (OpenRouter) — structured output JSON → mesmo schema tipado
# ---------------------------------------------------------------------------

_LLM_NODE_KEYS = {
    "produto_principal", "capacidade_instalada_anual_kg",
    "preco_venda_principal_kg", "preco_materia_prima_kg", "municipio",
}

_LLM_PROMPT = """Você extrai campos estruturados do relato falado de um produtor rural \
do Tocantins sobre seu projeto produtivo. Responda APENAS com JSON válido (sem \
markdown, sem comentário) neste formato exato:

{
  "detected_sector": "INDUSTRIA|AGROPECUARIA|COMERCIO|SERVICOS|TURISMO",
  "produto_principal": "string ou null",
  "capacidade_instalada_anual_kg": numero ou null,
  "capacidade_periodo": "mes" | "ano" | null,
  "preco_venda_principal_kg": numero ou null,
  "preco_materia_prima_kg": numero ou null,
  "municipio": "string ou null"
}

Regras:
- Se a capacidade for citada "por mês" (ex.: "500 kg por mês"), copie o valor \
mensal em capacidade_instalada_anual_kg e marque capacidade_periodo="mes". \
Se for anual, marque "ano". Não faça a conversão — só reporte o período.
- Preços em R$ por kg/unidade/litro.
- detected_sector: escolha o melhor dentre os 5 valores.
- Use null quando o campo não aparecer no relato. Não invente números."""


def _llm_config() -> Optional[tuple]:
    """(api_url, api_key, model) quando OPENROUTER_API_KEY está configurada."""
    import os
    key = (os.environ.get("OPENROUTER_API_KEY") or "").strip()
    if not key:
        return None
    base = (os.environ.get("OPENROUTER_BASE_URL")
            or "https://openrouter.ai/api/v1").rstrip("/")
    model = (os.environ.get("AI_EXTRACT_MODEL")
             or "nvidia/nemotron-3.5-super-vl:free")
    return f"{base}/chat/completions", key, model


# Modelos gratuitos alternativos tentados em sequência quando o primário falha
# (429/timeout/erro transitório). Sobrescrevível via AI_EXTRACT_MODEL_FALLBACKS
# (lista separada por vírgula).
_LLM_FALLBACK_MODELS = (
    "meta-llama/llama-3.3-70b-instruct:free",
    "google/gemma-3-27b-it:free",
)


def _llm_models() -> List[tuple]:
    """Configs ordenadas para a tentativa: primário + fallbacks deduplicados."""
    cfg = _llm_config()
    if cfg is None:
        return []
    import os
    url, key, primary = cfg
    extra = [m.strip() for m in
             (os.environ.get("AI_EXTRACT_MODEL_FALLBACKS") or "").split(",")
             if m.strip()]
    seen, out = set(), []
    for model in [primary] + (extra or list(_LLM_FALLBACK_MODELS)):
        if model and model not in seen:
            seen.add(model)
            out.append((url, key, model))
    return out


# ---------------------------------------------------------------------------
# Lastro/proveniência da extração LLM (AUD-MET-18)
#
# Um número devolvido pelo LLM só vira nó-raiz "confiável" quando (a) é finito,
# (b) cabe na faixa plausível do nó e (c) aparece literalmente no relato
# (em qualquer grafia pt-BR usual: 30 | 30,50 | 1.500 | 6 mil | 3 milhões).
# Quando a checagem falha o nó é preservado com ``confidence ≤ 0.3`` +
# ``requer_confirmacao=True`` — nunca entra no motor sem confirmação.
# Campos de texto sem citação literal no relato são descartados (alucinação).
# ``verbatim_quote`` passa a ser o trecho que contém o valor — nunca o início
# do relato (proveniência fictícia).
# ---------------------------------------------------------------------------

# (mínimo exclusivo, máximo inclusivo) por nó numérico — plausibilidade FNO.
_LLM_NUMERIC_RANGES = {
    "capacidade_instalada_anual_kg": (0.0, 1e9),
    "preco_venda_principal_kg": (0.0, 1e6),
    "preco_materia_prima_kg": (0.0, 1e6),
}

_LLM_CONFIDENCE_SEM_LASTRO = 0.3

_ACCENT_FOLD = {
    "a": "aàáâãä", "e": "eèéêë", "i": "iìíîï", "o": "oòóôõö",
    "u": "uùúûü", "c": "cç", "n": "nñ",
}


def _ascii_fold(s: str) -> str:
    """Remove diacríticos (``Agropecuária`` → ``AGROPECUARIA``) para comparar
    com allowlists — reparo de enum acentuado do LLM (FILA-EXTR-01)."""
    return "".join(
        c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c)
    )


def _folded_regex(literal: str) -> str:
    """Regex do literal cobrindo variantes acentuadas (``araguaina`` casa
    ``Araguaína``) — usado para conferir a citação no relato."""
    out = []
    for ch in literal.lower():
        fold = _ACCENT_FOLD.get(ch)
        out.append(f"[{re.escape(fold)}]" if fold else re.escape(ch))
    return "".join(out)


def _literal_number_patterns(valor: float) -> List[str]:
    """Grafias textuais de ``valor`` com fronteira de dígito — ``30`` não casa
    dentro de ``130`` nem de ``30,50`` (``(?<![\\d.,])…(?![\\d.,])``)."""
    v = float(valor)
    cands = {f"{v:g}", f"{v:.2f}".rstrip("0").rstrip(".")}
    if v.is_integer():
        iv = int(v)
        cands.update({str(iv), f"{iv:,}".replace(",", "."), f"{iv:,}"})
    else:
        inteiro, _, frac = f"{v:.10g}".partition(".")
        if inteiro.isdigit() and frac:
            milhar = f"{int(inteiro):,}".replace(",", ".")
            cands.add(f"{milhar},{frac}")
        cands.add(f"{v:.2f}".replace(".", ","))
    pats = [
        rf"(?<![\d.,]){re.escape(c)}(?![\d.,])"
        for c in sorted(cands, key=len, reverse=True)
        if c and "e" not in c.lower()
    ]
    # Escalas por extenso abreviadas: "6 mil" → 6000, "3 milhões" → 3.000.000.
    if v.is_integer():
        iv = int(v)
        if iv % 1_000_000 == 0 and iv > 0:
            q = iv // 1_000_000
            pats.append(rf"(?<![\d.,]){q}(?![\d.,])\s*milh(?:[aã]o|ões)\b")
        if iv % 1000 == 0 and iv > 0:
            q = iv // 1000
            pats.append(rf"(?<![\d.,]){q}(?![\d.,])\s*mil\b")
    return pats


def _quote_containing(text: str, pattern: str, window: int = 50) -> str:
    """Trecho do relato contendo o match (±``window`` chars) — o verbatim de
    verdade. ``""`` quando o padrão não aparece (sem lastro)."""
    m = re.search(pattern, text or "", re.IGNORECASE)
    if not m:
        return ""
    start = max(0, m.start() - window)
    end = min(len(text), m.end() + window)
    return text[start:end].strip()


def _string_quote(text: str, value: str) -> str:
    """Citação literal de ``value`` (fronteira de palavra, acentos flexíveis)."""
    pat = rf"(?<![\wÀ-ú]){_folded_regex(value)}(?![\wÀ-ú])"
    return _quote_containing(text, pat)


def _nodes_from_llm_json(data: Dict[str, Any], transcript: str) -> List[ExtractedFieldConfidence]:
    """Converte o JSON estruturado do LLM em nós-raiz tipados, com a mesma
    normalização de unidade do extrator determinístico (mensal ×12) e a
    validação de lastro/proveniência do AUD-MET-18."""
    nodes: List[ExtractedFieldConfidence] = []
    text = transcript or ""

    def _num(v):
        if isinstance(v, bool) or v is None:
            return None
        if isinstance(v, str):
            # Coerção "confident-extract" (FILA-EXTR-01): o modelo devolveu
            # número como texto — "28,50", "R$ 30", "500 kg" viram float via
            # parser pt-BR; não parseável ⇒ None (o campo é descartado).
            s = v.strip()
            if not s:
                return None
            try:
                return numparse.parse_number(s)
            except ValueError:
                m = re.search(_NUM, s)
                if m:
                    try:
                        return numparse.parse_number(m.group(1))
                    except ValueError:
                        pass
                return None
        try:
            f = float(v)
        except (TypeError, ValueError):
            return None
        return f if math.isfinite(f) else None

    def _numeric_node(node_key: str, val: float, conf: float,
                    unit: str, conv: str) -> ExtractedFieldConfidence:
        lo, hi = _LLM_NUMERIC_RANGES[node_key]
        quote = ""
        for pat in _literal_number_patterns(val):
            quote = _quote_containing(text, pat)
            if quote:
                break
        lastro_ok = lo < val <= hi and bool(quote)
        return ExtractedFieldConfidence(
            node_key=node_key, extracted_value=val, unit_mentioned=unit,
            conversion_memory=conv,
            confidence=conf if lastro_ok else _LLM_CONFIDENCE_SEM_LASTRO,
            verbatim_quote=quote,
            requer_confirmacao=not lastro_ok,
        )

    produto = data.get("produto_principal")
    if isinstance(produto, str) and produto.strip():
        p = produto.strip()
        quote = _string_quote(text, p)
        conf, req = 0.85, False
        if not quote:
            # LLM normalizou ("queijo coalho" p/ relato "queijo"): aceita
            # palavra significativa como lastro parcial, marcando confirmação.
            for word in p.split():
                if len(word) >= 3:
                    quote = _string_quote(text, word)
                    if quote:
                        conf, req = _LLM_CONFIDENCE_SEM_LASTRO, True
                        break
        if quote:
            nodes.append(ExtractedFieldConfidence(
                node_key="produto_principal", extracted_value=p.title(),
                unit_mentioned="texto", confidence=conf,
                verbatim_quote=quote, requer_confirmacao=req,
            ))

    cap = _num(data.get("capacidade_instalada_anual_kg"))
    if cap is not None and cap > 0:
        monthly = _ascii_fold(
            str(data.get("capacidade_periodo") or "")
        ).strip().lower() == "mes"
        node = _numeric_node(
            "capacidade_instalada_anual_kg", cap, 0.8,
            "kg/mês" if monthly else "kg/ano",
            f"{cap} × 12 = {cap * 12}" if monthly else f"{cap} mantido",
        )
        if monthly:
            node.extracted_value = cap * 12
        nodes.append(node)

    for key in ("preco_venda_principal_kg", "preco_materia_prima_kg"):
        val = _num(data.get(key))
        if val is not None and val > 0:
            nodes.append(_numeric_node(key, val, 0.8, "R$/unidade", ""))

    municipio = data.get("municipio")
    if isinstance(municipio, str) and municipio.strip():
        m = municipio.strip()
        quote = _string_quote(text, m)
        if quote:
            nodes.append(ExtractedFieldConfidence(
                node_key="municipio", extracted_value=m.title(),
                unit_mentioned="texto", confidence=0.7,
                verbatim_quote=quote,
            ))
    return nodes


LLM_STATUS: Dict[str, Any] = {
    "configured": False,
    "attempts": [],
    "engine": None,
    "error": None,
}


def extract_with_llm(transcript: str) -> Optional[VoiceMvpsExtractionSchema]:
    """Extração real via LLM (OpenRouter, JSON mode) → mesmo contrato do mock.

    Tenta o modelo primário e, se falhar, cada um dos modelos de fallback
    (``_LLM_FALLBACK_MODELS`` / ``AI_EXTRACT_MODEL_FALLBACKS``). Retorna
    ``None`` quando o provider não está configurado ou todas as tentativas
    falham — o chamador cai no extrator determinístico. O resultado de cada
    tentativa fica em ``LLM_STATUS`` para diagnóstico no payload.
    """
    LLM_STATUS.update({"configured": False, "attempts": [],
                       "engine": None, "error": None})
    if not (transcript or "").strip():
        LLM_STATUS["error"] = "transcript vazio"
        return None
    clean, pii = guardrails.sanitize_pii(transcript, max_len=6000)
    cfgs = _llm_models()
    has_bedrock = aws_bedrock.bedrock_configured()
    if pii and not guardrails.free_tier_pii_allowed():
        cfgs = [c for c in cfgs if not guardrails.is_free_model(c[2], c[0])]
        if not cfgs and not has_bedrock:
            LLM_STATUS["configured"] = True
            LLM_STATUS["error"] = "provedor :free bloqueado: PII detectada"
            return None
    if not cfgs and not has_bedrock:
        LLM_STATUS["error"] = "OPENROUTER_API_KEY e AWS Bedrock não configurados"
        return None
    LLM_STATUS["configured"] = True
    data: Optional[Dict[str, Any]] = None
    engine_used = ""
    if has_bedrock:
        txt_b, eng_b = aws_bedrock.invoke_bedrock_messages([
            {"role": "system", "content": _LLM_PROMPT},
            {"role": "user", "content": clean},
        ], temperature=0.0, task_tier="extraction", feature="extract_mvps")
        if txt_b:
            try:
                data = _parse_llm_json(txt_b)
                engine_used = eng_b
                LLM_STATUS["attempts"].append({"model": eng_b, "ok": True})
                LLM_STATUS["engine"] = eng_b
            except Exception as exc:
                LLM_STATUS["attempts"].append(
                    {"model": eng_b, "ok": False, "error": f"{type(exc).__name__}: {exc}"})
        else:
            LLM_STATUS["attempts"].append(
                {"model": "bedrock", "ok": False,
                 "error": aws_bedrock.BEDROCK_GOVERNANCE_STATE.get("last_error") or "sem resposta"})
    import httpx
    if data is None:
        blocked = aws_bedrock.bedrock_fallback_blocked() if has_bedrock else None
        if blocked:
            LLM_STATUS["error"] = f"fallback OpenRouter bloqueado: {blocked}"
            return None
        for url, key, model in cfgs:
            try:
                resp = httpx.post(
                    url,
                    headers={"Authorization": f"Bearer {key}"},
                    json={
                        "model": model,
                        "temperature": 0,
                        "response_format": {"type": "json_object"},
                        "messages": [
                            {"role": "system", "content": _LLM_PROMPT},
                            {"role": "user", "content": clean},
                        ],
                    },
                    timeout=20.0,
                )
                resp.raise_for_status()
                content = resp.json()["choices"][0]["message"]["content"]
                data = _parse_llm_json(content)
            except Exception as exc:
                import logging
                LLM_STATUS["attempts"].append(
                    {"model": model, "ok": False,
                     "error": f"{type(exc).__name__}: {exc}"})
                logging.getLogger(__name__).warning(
                    "voice-extract: LLM %s falhou (%s: %s) — próximo modelo/mock",
                    model, type(exc).__name__, exc,
                )
                continue
            LLM_STATUS["attempts"].append({"model": model, "ok": True})
            engine_used = f"openrouter:{model}"
            LLM_STATUS["engine"] = engine_used
            break
        else:
            return None

    sector = _ascii_fold(str(data.get("detected_sector") or "")).strip().upper()
    if sector not in ("INDUSTRIA", "AGROPECUARIA", "COMERCIO", "SERVICOS", "TURISMO"):
        sector = "INDUSTRIA"
    nodes = _nodes_from_llm_json(data, clean)
    produto = data.get("produto_principal") or ""
    defaults_to_clear = []
    if produto and "charque" not in str(produto).lower():
        defaults_to_clear = [
            "coef_materia_prima_por_kg", "preco_materia_prima_kg",
            "coef_mat_secundario_por_kg", "preco_mat_secundario_kg",
            "subproduto_nome", "preco_venda_subproduto_kg",
            "obras_civis_total_rs", "maquinas_equipamentos_total_rs",
            "moveis_utensilios_total_rs", "folha_direta_anual_rs",
        ]
    confirmacao = _confirmacao_extracao(nodes, produto, sector)
    return VoiceMvpsExtractionSchema(
        transcript_raw=transcript or "",
        detected_sector=sector,
        extracted_nodes=nodes,
        contaminated_defaults_to_clear=defaults_to_clear,
        confirmation_message_whatsapp=confirmacao,
        engine=engine_used,
    )


# ---------------------------------------------------------------------------
# Pré-reparo offline do JSON do LLM (FILA-EXTR-01 — "confident-extract")
#
# Em vez de descartar a saída do modelo quando ela viola a sintaxe JSON
# (comentários // e /* */, vírgula antes de }/], literais Python/JS, aspas
# simples, chaves sem aspas), aplicamos reparos determinísticos em passes
# progressivos — análogo ao confident-extract, mas offline e sem dependência
# nova. Todos os passes preservam o conteúdo das strings (scanner com estado
# de aspas), e o "lastro" do AUD-MET-18 continua sendo a barreira que decide
# se o valor entra no motor — o reparo só resgata a ESTRUTURA.
# ---------------------------------------------------------------------------


def _map_outside_strings(text: str, func) -> str:
    """Aplica ``func`` só aos trechos fora de strings ('...' ou "...")."""
    out: List[str] = []
    buf: List[str] = []
    i, n = 0, len(text)
    quote: Optional[str] = None
    while i < n:
        ch = text[i]
        if quote:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 2
                continue
            if ch == quote:
                quote = None
            i += 1
            continue
        if ch in "\"'":
            if buf:
                out.append(func("".join(buf)))
                buf = []
            quote = ch
            out.append(ch)
            i += 1
            continue
        buf.append(ch)
        i += 1
    if buf:
        out.append(func("".join(buf)))
    return "".join(out)


def _strip_json_comments(text: str) -> str:
    """Remove ``//…`` e ``/*…*/`` fora das strings."""
    out: List[str] = []
    i, n = 0, len(text)
    quote: Optional[str] = None
    while i < n:
        ch = text[i]
        if quote:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 2
                continue
            if ch == quote:
                quote = None
            i += 1
            continue
        if ch in "\"'":
            quote = ch
            out.append(ch)
            i += 1
            continue
        if ch == "/" and i + 1 < n and text[i + 1] == "/":
            while i < n and text[i] != "\n":
                i += 1
            continue
        if ch == "/" and i + 1 < n and text[i + 1] == "*":
            end = text.find("*/", i + 2)
            i = n if end < 0 else end + 2
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _drop_trailing_commas(text: str) -> str:
    """Remove vírgula imediatamente antes de ``}``/``]`` fora das strings."""
    out: List[str] = []
    i, n = 0, len(text)
    quote: Optional[str] = None
    while i < n:
        ch = text[i]
        if quote:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 2
                continue
            if ch == quote:
                quote = None
            i += 1
            continue
        if ch in "\"'":
            quote = ch
            out.append(ch)
            i += 1
            continue
        if ch == ",":
            j = i + 1
            while j < n and text[j] in " \t\r\n":
                j += 1
            if j < n and text[j] in "}]":
                i += 1
                continue
        out.append(ch)
        i += 1
    return "".join(out)


_PY_LITERAL_RE = re.compile(
    r"(?<![\w.])(-Infinity|Infinity|None|True|False|NaN)(?![\w.])"
)
_PY_LITERAL_MAP = {
    "None": "null", "True": "true", "False": "false",
    "NaN": "null", "Infinity": "null", "-Infinity": "null",
}
_UNQUOTED_KEY_RE = re.compile(r"([{,]\s*)([A-Za-z_][A-Za-z0-9_]*)(\s*:)")


def _fix_python_literals(text: str) -> str:
    return _map_outside_strings(
        text, lambda s: _PY_LITERAL_RE.sub(lambda m: _PY_LITERAL_MAP[m.group(1)], s)
    )


def _quote_unquoted_keys(text: str) -> str:
    return _map_outside_strings(
        text, lambda s: _UNQUOTED_KEY_RE.sub(r'\1"\2"\3', s)
    )


def _single_to_double_quotes(text: str) -> str:
    """Converte strings ``'…'`` para ``"…"`` — só fora de strings ``"…"``
    (apóstrofos dentro do texto são preservados) e mantendo escapes que não
    são ``\\'``/``\\\\`` (ex.: ``\\n`` continua escape de quebra de linha)."""
    out: List[str] = []
    i, n = 0, len(text)
    in_dq = False
    while i < n:
        ch = text[i]
        if in_dq:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 2
                continue
            if ch == '"':
                in_dq = False
            i += 1
            continue
        if ch == '"':
            in_dq = True
            out.append(ch)
            i += 1
            continue
        if ch == "'":
            j = i + 1
            buf: List[str] = []
            while j < n and text[j] != "'":
                if text[j] == "\\" and j + 1 < n:
                    nxt = text[j + 1]
                    if nxt == "'":
                        buf.append("'")
                    elif nxt == "\\":
                        buf.append("\\\\")
                    else:
                        buf.append("\\" + nxt)
                    j += 2
                    continue
                buf.append(text[j])
                j += 1
            if j >= n:  # apóstrofo sem par — mantém literal
                out.append(ch)
                i += 1
                continue
            content = "".join(buf).replace('"', '\\"')
            out.append('"' + content + '"')
            i = j + 1
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def repair_llm_json(content: str) -> Dict[str, Any]:
    """JSON bruto do modelo → dict, com pré-reparo offline progressivo.

    Passes: fences/ruído → ``json.loads`` direto → comentários + vírgulas
    sobrando + literais Python/JS → aspas simples + chaves sem aspas. Falha
    na última tentativa propaga ``json.JSONDecodeError`` — o chamador cai no
    próximo modelo/mock (fail-safe)."""
    import json

    def _reject_constant(name: str) -> None:
        # json.loads aceita Infinity/NaN nativamente — rejeitamos para que o
        # passe de reparo os normalize a null (semantica JSON estrita).
        raise ValueError(f"constante JSON inválida: {name}")

    text = (content or "").strip()
    text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.MULTILINE).strip()
    m = re.search(r"\{.*\}", text, flags=re.DOTALL)
    if not m:
        raise ValueError("resposta do LLM sem objeto JSON")
    raw = m.group(0)
    try:
        return json.loads(raw, parse_constant=_reject_constant)
    except (json.JSONDecodeError, ValueError):
        pass
    repaired = _drop_trailing_commas(_fix_python_literals(_strip_json_comments(raw)))
    try:
        return json.loads(repaired, parse_constant=_reject_constant)
    except (json.JSONDecodeError, ValueError):
        pass
    repaired = _drop_trailing_commas(
        _quote_unquoted_keys(_single_to_double_quotes(repaired))
    )
    return json.loads(repaired, parse_constant=_reject_constant)


def _parse_llm_json(content: str) -> Dict[str, Any]:
    """Tolera code fences e ruído ao redor do JSON do modelo — delega ao
    pré-reparo ``repair_llm_json`` (FILA-EXTR-01)."""
    return repair_llm_json(content)


# ---------------------------------------------------------------------------
# Fatia C — interpretação do retorno do gestor (vault doc 20)
# ---------------------------------------------------------------------------

_PROMPT_ANDAMENTO = (
    "Você é um analista de protocolo de projetos de fomento bancário (FNO/BASA, "
    "FCO, BNDES). O gestor respondeu sobre um processo despachado. Classifique "
    "o retorno e responda APENAS JSON: "
    '{"tipo": "exigencia|deferimento|indeferimento|complemento|informacao", '
    '"resumo": "<uma frase>", '
    '"protocolo": "<nº de protocolo citado ou null>", '
    '"prazo_dias": <int ou null>, '
    '"itens_exigidos": ["<o que foi pedido, em texto>"], '
    '"doc_ids_relacionados": ["<doc_id da lista fornecida, só se claramente '
    'relacionado>"], '
    '"status_sugerido": "<em_analise|aguardando_documentos|em_montagem|'
    'pronto_despacho|despachado|devolvido|concluido|null>"}'
    " Regras: 'exigencia' = gestor pediu correção/documento; 'complemento' = "
    "pedido de informação adicional sem reprovação; 'deferimento' = aprovado/"
    "liberado; 'indeferimento' = negado; 'informacao' = só posição/recibo. "
    "doc_ids_relacionados SÓ com IDs da lista de documentos exigidos recebida."
)

_TIPOS_ANDAMENTO = ("exigencia", "deferimento", "indeferimento",
                    "complemento", "informacao")

_STATUS_ANDAMENTO_ALLOWLIST = frozenset({
    "em_analise", "aguardando_documentos", "em_montagem",
    "pronto_despacho", "despachado", "devolvido", "concluido",
})

# Contra-checagem determinística (AUD-MET-20): negação ("não", "sem")
# próxima de deferimento/aprovação no texto do gestor contradiz uma
# classificação 'deferimento' do LLM — "NÃO foi deferido" não vira
# deferimento. Radicais cobrem deferido/deferida/deferimento/deferiu e
# aprovado/aprovada/aprovação/aprovou nas duas ordens (mesma cláusula).
_NEGACAO_DEFERIMENTO_RE = re.compile(
    r"(?:\bn[aã]o\b|\bsem\b)[^.;!]{0,40}?\b(?:deferi|aprova)\w*"
    r"|\b(?:deferi|aprova)\w*[^.;!]{0,40}?(?:\bn[aã]o\b|\bsem\b)",
    re.IGNORECASE,
)


def _prazo_dias_inteiro(valor: Any) -> Optional[int]:
    """``prazo_dias`` vindo do LLM: só inteiro em [0, 365]; o resto vira None."""
    if isinstance(valor, bool):
        return None
    if isinstance(valor, int):
        dias = valor
    elif isinstance(valor, float) and valor.is_integer():
        dias = int(valor)
    elif isinstance(valor, str) and re.fullmatch(r"\d{1,3}", valor.strip()):
        dias = int(valor.strip())
    else:
        return None
    return dias if 0 <= dias <= 365 else None


def _resultado_retorno_gestor(data: Dict[str, Any],
                              docs: Optional[List[Dict[str, Any]]],
                              texto_limpo: str,
                              engine: str,
                              vault: Optional["guardrails.PiiTokenVault"] = None
                              ) -> Dict[str, Any]:
    """Normaliza e valida a saída do LLM (AUD-MET-20): allowlists de
    ``tipo``/``status_sugerido``, ``prazo_dias`` inteiro 0–365, doc_ids
    restritos ao checklist e contra-checagem de negação no texto. Com
    ``vault`` (FILA-PII-01), reidrata localmente os tokens ``{{PII:…}}``
    ecoados pelo modelo nos campos de texto e descarta o cofre — o valor
    real nunca saiu do backend."""
    tipo = str(data.get("tipo") or "informacao").lower()
    if tipo not in _TIPOS_ANDAMENTO:
        tipo = "informacao"
    requer_revisao = False
    if tipo == "deferimento" and _NEGACAO_DEFERIMENTO_RE.search(texto_limpo or ""):
        tipo = "informacao"
        requer_revisao = True
    status = str(data.get("status_sugerido") or "").strip().lower()
    ids_validos = {d["doc_id"] for d in (docs or [])}
    resumo = str(data.get("resumo") or "")[:500]
    protocolo = data.get("protocolo")
    itens = [str(i)[:300] for i in (data.get("itens_exigidos") or [])][:10]
    if vault is not None:
        resumo = vault.rehydrate(resumo)
        if isinstance(protocolo, str):
            protocolo = vault.rehydrate(protocolo)
        itens = [vault.rehydrate(i) for i in itens]
        vault.discard()
    return {
        "tipo": tipo,
        "resumo": resumo,
        "protocolo": protocolo,
        "prazo_dias": _prazo_dias_inteiro(data.get("prazo_dias")),
        "itens_exigidos": itens,
        "doc_ids_relacionados": [
            d for d in (data.get("doc_ids_relacionados") or [])
            if d in ids_validos],
        "status_sugerido": (
            status if status in _STATUS_ANDAMENTO_ALLOWLIST else None),
        "requer_revisao": requer_revisao,
        "engine": engine,
    }


def interpretar_retorno_gestor(texto: str,
                               docs: Optional[List[Dict[str, Any]]] = None
                               ) -> Optional[Dict[str, Any]]:
    """Classifica o retorno do gestor bancário (andamento do protocolo).

    ``docs``: lista flat do checklist do projeto (doc_id, nome) para mapear
    itens exigidos de volta aos documentos — devolve ``None`` sem provider
    ou se todas as tentativas falharem (chamador cai no formulário manual).
    Resultado das tentativas em ``LLM_STATUS`` (padrão ai_status, M78).
    """
    LLM_STATUS.update({"configured": False, "attempts": [],
                       "engine": None, "error": None})
    if not (texto or "").strip():
        LLM_STATUS["error"] = "texto vazio"
        return None
    vault = guardrails.PiiTokenVault()
    clean, pii = guardrails.sanitize_pii(texto, max_len=6000, vault=vault)
    cfgs = _llm_models()
    has_bedrock = aws_bedrock.bedrock_configured()
    if pii and not guardrails.free_tier_pii_allowed():
        cfgs = [c for c in cfgs if not guardrails.is_free_model(c[2], c[0])]
        if not cfgs and not has_bedrock:
            LLM_STATUS["configured"] = True
            LLM_STATUS["error"] = "provedor :free bloqueado: PII detectada"
            return None
    if not cfgs and not has_bedrock:
        LLM_STATUS["error"] = "OPENROUTER_API_KEY e AWS Bedrock não configurados"
        return None
    LLM_STATUS["configured"] = True
    lista_docs = "\n".join(f"- {d['doc_id']} :: {d.get('nome', d['doc_id'])}"
                           for d in (docs or []))
    user = (f"DOCUMENTOS EXIGIDOS DO PROCESSO:\n{lista_docs}\n\n"
            f"RETORNO DO GESTOR:\n\"\"\"\n{clean.strip()}\n\"\"\"\n\n"
            "Responda APENAS o JSON de classificação.")
    if has_bedrock:
        txt_b, eng_b = aws_bedrock.invoke_bedrock_messages([
            {"role": "system", "content": _PROMPT_ANDAMENTO},
            {"role": "user", "content": user},
        ], temperature=0.0, task_tier="reasoning", feature="interpretar_retorno_gestor")
        if txt_b:
            try:
                data_b = _parse_llm_json(txt_b)
                LLM_STATUS["attempts"].append({"model": eng_b, "ok": True})
                LLM_STATUS["engine"] = eng_b
                return _resultado_retorno_gestor(
                    data_b, docs, clean, eng_b, vault=vault)
            except Exception as exc:
                LLM_STATUS["attempts"].append(
                    {"model": eng_b, "ok": False, "error": f"{type(exc).__name__}: {exc}"})
    import httpx
    blocked = aws_bedrock.bedrock_fallback_blocked() if has_bedrock else None
    if blocked:
        LLM_STATUS["error"] = f"fallback OpenRouter bloqueado: {blocked}"
        return None
    for url, key, model in cfgs:
        try:
            resp = httpx.post(
                url,
                headers={"Authorization": f"Bearer {key}"},
                json={
                    "model": model,
                    "temperature": 0,
                    "response_format": {"type": "json_object"},
                    "messages": [
                        {"role": "system", "content": _PROMPT_ANDAMENTO},
                        {"role": "user", "content": user},
                    ],
                },
                timeout=20.0,
            )
            resp.raise_for_status()
            data = _parse_llm_json(resp.json()["choices"][0]["message"]["content"])
        except Exception as exc:
            import logging
            LLM_STATUS["attempts"].append(
                {"model": model, "ok": False,
                 "error": f"{type(exc).__name__}: {exc}"})
            logging.getLogger(__name__).warning(
                "interpretar-andamento: LLM %s falhou (%s: %s)",
                model, type(exc).__name__, exc,
            )
            continue
        LLM_STATUS["attempts"].append({"model": model, "ok": True})
        LLM_STATUS["engine"] = f"openrouter:{model}"
        return _resultado_retorno_gestor(
            data, docs, clean, f"openrouter:{model}", vault=vault)
    return None


# ---------------------------------------------------------------------------
# Flow downstream — narrativeComposerFlow (tokens {{NODE:}}/{{KPI:}} only)
# ---------------------------------------------------------------------------

class NarrativeSection(BaseModel):
    secao_id: str
    titulo: str
    texto_tokens: str = Field(
        description="Prosa com tokens {{NODE:key}}/{{KPI:path}} — zero cifras livres"
    )
    polished: bool = Field(
        default=False,
        description=(
            "True quando texto_tokens foi reescrito por LLM "
            "(polish_narrative_llm) com o conjunto de tokens preservado; "
            "False = prosa determinística original."
        ),
    )


class NarrativeBundle(BaseModel):
    kind: Literal["carta_consulta", "definitivo"] = "carta_consulta"
    secoes: List[NarrativeSection]
    engine: str = BACKEND_ID
    leaks: List[Dict[str, Any]] = Field(default_factory=list)


def compose_secao_processo() -> "NarrativeSection":
    """Fatia E — seção de tramitação: evidências reais do dossiê via tokens
    ``{{REF:}}``, resolvidos por ``ref_map_processo`` (anexos, datas,
    protocolo). Nenhum dado de processo entra como literal na prosa."""
    return NarrativeSection(
        secao_id="tramitacao_dossie",
        titulo="Tramitação e Evidências do Dossiê",
        texto_tokens=(
            "O processo de instrução do pedido encontra-se em "
            "{{REF:status_processo}}, sob responsabilidade de "
            "{{REF:responsavel_processo}}. A documentação comprobatória "
            "anexada ao dossiê compreende {{REF:anexos_verificados}}. "
            "Quanto ao protocolo junto ao financiador, {{REF:despacho_protocolo}}. "
            "Últimos andamentos registrados: {{REF:andamentos}}."
        ),
    )


_STATUS_PROC_PT = {
    "recebido": "recebimento", "em_analise": "análise",
    "aguardando_documentos": "coleta documental",
    "em_montagem": "montagem do dossiê",
    "pronto_despacho": "prontidão para despacho",
    "despachado": "acompanhamento pós-protocolo",
    "devolvido": "tratamento de exigências",
    "concluido": "conclusão", "arquivado": "arquivo",
}


def ref_map_processo(proc: Dict[str, Any]) -> Dict[str, str]:
    """Monta os valores dos tokens ``{{REF:}}`` a partir do processo detalhado
    (evidências reais: anexos, movimentações, protocolo)."""
    def _data(iso: Optional[str]) -> str:
        return (iso or "")[:10]

    anexos = proc.get("anexos") or []
    movs = proc.get("movimentacoes") or []

    partes = []
    for a in anexos:
        veredito = (a.get("analise") or {}).get("veredito")
        sufx = {
            "verificado": "verificado por IA",
            "suspeito": "sob revisão",
        }.get(veredito, "anexado")
        partes.append(f"{a.get('nome_arquivo') or 'anexo'} ({sufx} em {_data(a.get('created_at'))})")
    anexos_txt = "; ".join(partes) if partes else "nenhum anexo até o momento"

    if proc.get("despacho_protocolo"):
        despacho = (f"o pedido foi protocolado sob o número "
                    f"{proc['despacho_protocolo']} em "
                    f"{_data(proc.get('despachado_em'))}"
                    + (f" junto a {proc['orgao_destino']}" if proc.get("orgao_destino") else ""))
    else:
        despacho = "o pedido ainda não foi despachado"

    ands = [m for m in movs if m.get("tipo") in ("andamento", "despacho", "devolucao")][:3]
    and_txt = "; ".join(
        f"{_data(m.get('created_at'))} — {m.get('descricao', '')[:120]}" for m in ands
    ) or "nenhum andamento registrado"

    return {
        "status_processo": _STATUS_PROC_PT.get(proc.get("status"), proc.get("status") or "—"),
        "responsavel_processo": proc.get("responsavel") or "fila de atendimento (sem responsável)",
        "anexos_verificados": anexos_txt,
        "despacho_protocolo": despacho,
        "andamentos": and_txt,
    }


def compose_narrative_tokens(
    kind: str = "carta_consulta",
    com_processo: bool = False,
) -> NarrativeBundle:
    """Esqueleto narrativo de padrão bancário, exclusivamente em tokens.

    O compositor real (Gemini 2.5 Pro + Context Caching das normas) substituirá
    estes templates; o contrato (tokens + verificação de leaks) permanece.
    """
    secoes = [
        NarrativeSection(
            secao_id="enquadramento",
            titulo="Enquadramento Normativo e Jurisdicional",
            texto_tokens=(
                "O empreendimento {{NODE:razao_social}}, estabelecido no município de "
                "{{NODE:municipio}}/{{NODE:uf}}, enquadra-se como {{KPI:enquadramento_e_financiadores.enquadramento_societario_tributario}} "
                "e é elegível ao {{KPI:enquadramento_e_financiadores.fundo_constitucional_competente}} "
                "nos termos da Lei nº 7.827/1989 e da Programação Financeira FNO vigente. "
                "Regime tributário usado no cálculo: {{NODE:regime_tributario}}."
            ),
        ),
        NarrativeSection(
            secao_id="justificativa_regional",
            titulo="Justificativa Estratégica e Inserção Regional",
            texto_tokens=(
                "O projeto de produção de {{NODE:produto_principal}} em {{NODE:municipio}} "
                "alinha-se ao vetor estratégico {{NODE:vetor_tocantins_2045_code}} do "
                "planejamento Tocantins 2045, na linhagem do eixo de agroindustrialização "
                "do Plano Estratégico 1993–2010."
            ),
        ),
        NarrativeSection(
            secao_id="capacidade_pagamento",
            titulo="Defesa de Capacidade de Pagamento e Liquidez",
            texto_tokens=(
                "O investimento total de {{KPI:usos_e_fontes.usos_total_rs}} é coberto por "
                "financiamento de {{KPI:usos_e_fontes.financiamento_fomento_rs}} e recursos "
                "próprios/terceiros, com a invariante Usos ≡ Fontes verificada centavo a "
                "centavo. O VPL a {{NODE:tma_desconto_anual}} de TMA atinge "
                "{{KPI:indicadores_viabilidade.vpl_liquido_12aa_rs}}, com "
                "{{KPI:indicadores_viabilidade.tir_payback_descricao}}. "
                "O ICSD mínimo observado é {{KPI:solvencia_bancaria.politica.dscr_minimo_observado}}x, "
                "contra o piso normativo de {{NODE:dscr_minimo_politica}}x."
            ),
        ),
    ]
    if kind == "definitivo":
        secoes.append(NarrativeSection(
            secao_id="processo_produtivo",
            titulo="Engenharia do Processo Produtivo e Coeficientes Técnicos",
            texto_tokens=(
                "À capacidade instalada de {{NODE:capacidade_instalada_anual_kg}} por ano, "
                "cada unidade de {{NODE:produto_principal}} consome "
                "{{NODE:coef_materia_prima_por_kg}} de matéria-prima a "
                "{{NODE:preco_materia_prima_kg}} e {{NODE:coef_mat_secundario_por_kg}} de "
                "insumos secundários, gerando receita ao preço de "
                "{{NODE:preco_venda_principal_kg}} por unidade vendida."
            ),
        ))
    if com_processo:
        secoes.append(compose_secao_processo())
    bundle = NarrativeBundle(kind=kind, secoes=secoes)
    bundle.leaks = [
        {"secao_id": s.secao_id, **leak}
        for s in secoes
        for leak in guardrails.scan_numeric_leaks(s.texto_tokens)
    ]
    return bundle


def _bind_keyed(
    text: str,
    resolver: Callable[[str, str], Any],
    formatter_for: Callable[[str], Callable[[Any], str]],
) -> tuple:
    """Variante de ``guardrails.bind_tokens`` cujo formatador recebe a chave do
    token (permite decidir moeda × percentual por sufixo do campo)."""
    bindings: List[Dict[str, Any]] = []
    unresolved: List[str] = []

    def _sub(match: "re.Match[str]") -> str:
        kind, key = match.group(1), match.group(2)
        value = resolver(kind, key)
        if value is None:
            unresolved.append(key)
            return match.group(0)
        rendered = formatter_for(key)(value)
        bindings.append({
            "token": match.group(0), "kind": kind, "key": key,
            "valor": value, "rendered": rendered,
        })
        return rendered

    return guardrails.TOKEN_RE.sub(_sub, text), bindings, unresolved


def render_narrative(
    bundle: NarrativeBundle,
    result: Dict[str, Any],
    inputs: Dict[str, Any],
    ref_map: Optional[Dict[str, str]] = None,
    regime: str = "",
) -> Dict[str, Any]:
    """Resolve os tokens do bundle contra o resultado do DAG.

    Retorna ``{"secoes_renderizadas": [...], "bindings": [...], "unresolved":
    [...]}`` — bindings alimenta o lineage manifest do dossiê. ``ref_map``
    (opcional) resolve tokens ``{{REF:}}`` com evidências do processo.
    """
    # O memorial diz o nome do regime, não o código, e se ninguém o escolheu.
    regime = regime or regimes.declaracao(result, SimpleNamespace(**inputs))
    kpi_res = guardrails.kpi_resolver(result, {**inputs, "regime_tributario": regime})

    def resolver(kind: str, key: str) -> Any:
        if kind == "REF":
            return (ref_map or {}).get(key)
        return kpi_res(kind, key)

    # Formatador ciente da chave: sufixo ``_pct`` ou fração <= 1 em campo de
    # taxa/alíquota/TMA rende percentual pt-BR; demais seguem a heurística.
    def _fmt_keyed(key: str) -> Callable[[Any], str]:
        def _fmt(value: Any) -> str:
            if key.endswith("_pct") and isinstance(value, (int, float)):
                return guardrails.fmt_pct(value)
            if (
                isinstance(value, (int, float))
                and 0 < value <= 1
                and re.search(r"tma|taxa|aliquota|pct|juros", key)
            ):
                return guardrails.fmt_pct(value * 100)
            return guardrails._heuristic_format(value)
        return _fmt

    rendered: List[Dict[str, str]] = []
    bindings: List[Dict[str, Any]] = []
    unresolved: List[str] = []
    for s in bundle.secoes:
        texto, b, u = _bind_keyed(s.texto_tokens, resolver, _fmt_keyed)
        rendered.append({"secao_id": s.secao_id, "titulo": s.titulo, "texto": texto})
        bindings.extend({"secao_id": s.secao_id, **x} for x in b)
        unresolved.extend(u)
    return {
        "secoes_renderizadas": rendered,
        "bindings": bindings,
        "unresolved": sorted(set(unresolved)),
    }


# ---------------------------------------------------------------------------
# Polimento LLM das seções narrativas (prosa bancária, tokens preservados)
# ---------------------------------------------------------------------------
#
# O LLM apenas REESCREVE conectivos — nunca transporta cifra nem afirmação
# nova. Validação por seção (_polish_rejection_reason): (a) multiconjunto de
# tokens {{NODE:}}/{{KPI:}} idêntico incluindo o rótulo (radical da última
# palavra de conteúdo à esquerda de cada token) — VPL↔TIR trocados é rejeitado;
# (b) sequência (kind,key) na mesma ordem do original; (c) delta de modais/
# promessas/negações em lista negra não pode crescer; (d) comprimento dentro de
# ±15% do original; (e) diff de radicais de conteúdo ≤ 30% em cada direção;
# (f) nenhum dígito fora de tokens e fora da allowlist normativa de
# guardrails.py. Falha numa seção → aquela seção cai no texto determinístico
# (fallback por seção, não global). Se nenhuma seção for polida (sem chave,
# HTTP down, todas rejeitadas) → retorna None e o caller usa o bundle original.

_POLISH_PROMPT = (
    "Reescreva o texto para prosa bancária mais natural em pt-BR, MANTENDO "
    "todos os tokens {{NODE:…}}/{{KPI:…}} intactos, na MESMA ordem e com a "
    "MESMA palavra imediatamente anterior a cada token. Proibido inserir "
    "qualquer número/cifra, modais (deve/pode/talvez), negações (não/nem/sem) "
    "ou promessas (garantido/sem risco/aprovado). Mantenha tamanho similar ao "
    "original. Responda apenas o texto reescrito."
)

_POLISH_DEFAULT_MODEL = "nvidia/nemotron-3.5-super-vl:free"

# Cache do polimento LLM: ``texto_tokens`` é template estático por ``kind``,
# então cada seção só precisa ser polida 1× por processo — os documentos
# (Carta Consulta/Projeto Definitivo) chamam ``polish_narrative_llm`` a cada
# render e, sem cache, pagavam 1 chamada LLM sequencial por seção
# (~30-80s por documento). Só resultados validados são cacheados — falhas
# transitórias de provider não ficam "grudadas". O valor é o par
# ``(texto_polido, engine_tag)``: o provider que produziu o texto viaja com
# o hit para a trilha de auditoria nunca rotular o provedor errado
# (AUD-MET-22).
_POLISH_CACHE: Dict[str, Tuple[str, str]] = {}
_POLISH_CACHE_LOCK = threading.Lock()


def _polish_llm_config() -> Optional[tuple]:
    """Reusa ``_llm_config`` (OPENROUTER_API_KEY/BASE_URL) com modelo próprio:
    env ``AI_POLISH_MODEL``, default ``_POLISH_DEFAULT_MODEL``."""
    cfg = _llm_config()
    if cfg is None:
        return None
    import os
    url, key, _extract_model = cfg
    model = (os.environ.get("AI_POLISH_MODEL") or _POLISH_DEFAULT_MODEL).strip()
    return url, key, model


_WORD_RE = re.compile(r"\w+")
_SENTENCE_BOUNDARY_RE = re.compile(r"[.;:!?]")

# Função gramatical (artigos, preposições, conjunções, pronomes, auxiliares) —
# nunca carrega conteúdo semântico no diff de vocabulário nem no rótulo de token.
_POLISH_STOPWORDS = frozenset({
    "a", "o", "as", "os", "um", "uma", "uns", "umas",
    "de", "do", "da", "dos", "das", "em", "no", "na", "nos", "nas",
    "por", "pelo", "pela", "pelos", "pelas", "com", "sem", "sob", "sobre",
    "ate", "apos", "ante", "entre", "contra", "desde", "para", "pra",
    "e", "ou", "mas", "nem", "que", "se", "como", "quando", "onde",
    "porque", "pois", "portanto", "contudo", "todavia", "entretanto",
    "ja", "ainda", "tambem", "so", "apenas", "mesmo", "muito", "mais",
    "menos", "tao", "tanto", "cada", "todo", "toda", "todos", "todas",
    "outro", "outra", "outros", "outras", "qual", "quais", "cujo", "cuja",
    "eu", "tu", "ele", "ela", "nos", "vos", "eles", "elas",
    "me", "te", "lhe", "meu", "minha", "seu", "sua", "nosso", "nossa",
    "este", "esta", "isto", "esse", "essa", "isso", "aquele", "aquela", "aquilo",
    "ao", "aos", "a", "ser", "ter", "estar", "foi", "sao", "era", "era",
    "eh", "sera", "estao", "estava", "ha", "haver", "ano", "anos",
    "lhe", "lo", "la", "lhes", "los", "las", "lho", "nesse", "nessa", "nisso",
    "neste", "nesta", "nisto", "daquele", "daquela", "daquilo", "deste",
    "desta", "disto", "num", "numa", "dum", "duma", "ali", "aqui", "la",
    "the",  # segurança contra resposta bilíngue
})

# Padrões de modais/promessas/negação aplicados ao DELTA (ocorrências no
# candidato > ocorrências no original → rejeita). Texto já normalizado.
_POLISH_BLACKLIST_RE = [
    re.compile(p) for p in (
        r"garant\w*",
        r"sem risco|risco zero|zero risco",
        r"assegur\w*",
        r"certeza|certamente",
        r"aprovad\w*|aprovac\w*",
        r"infalivel",
        r"jamais|nunca|sempre",
        r"obrigatori\w*",
        r"\bdev(e|em|era|eria|eriam|eram)\b",
        r"\bpod(e|em|era|eria|eriam)\b",
        r"talvez|provavelmente|possivelmente",
        r"independe\w*|nao depende\w*|dispensa\w*|isent\w*",
        r"\bnao\b|\bnem\b|\bsem\b|\bnenhum\w*",
    )
]

_POLISH_GROWTH_TOLERANCE = 0.15
_POLISH_VOCAB_TOLERANCE = 0.30


def _normalize_pt(text: str) -> str:
    """Lowercase + remoção de acentos (NFKD sem marcas combinantes)."""
    decomposed = unicodedata.normalize("NFKD", (text or "").lower())
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def _content_radicals(text: str) -> List[str]:
    """Radicais (5 primeiros chars normalizados) das palavras de conteúdo:
    não-stopword com len >= 3."""
    out = []
    for w in _WORD_RE.findall(_normalize_pt(text)):
        if len(w) >= 3 and w not in _POLISH_STOPWORDS:
            out.append(w[:5])
    return out


def _token_label(segment: str) -> Optional[str]:
    """Radical da última palavra de conteúdo dentro das 3 palavras
    imediatamente à esquerda do token, no trecho após a última fronteira de
    sentença. ``None`` quando não há palavra de conteúdo."""
    tail = _SENTENCE_BOUNDARY_RE.split(segment)[-1]
    window = _WORD_RE.findall(_normalize_pt(tail))[-3:]
    for w in reversed(window):
        if len(w) >= 3 and w not in _POLISH_STOPWORDS:
            return w[:5]
    return None


def _token_multiset(text: str) -> List[tuple]:
    """Lista ordenada de ``(kind, key, label)`` por token. ``label`` âncora o
    token à palavra de conteúdo imediatamente à sua esquerda — trocar o
    substantivo que precede ``{{KPI:…}}`` (ex.: VPL↔TIR) muda o multiconjunto
    mesmo com os mesmos tokens."""
    out = []
    prev_end = 0
    for m in guardrails.TOKEN_RE.finditer(text or ""):
        kind, key = m.group(1), m.group(2)
        out.append((kind, key, _token_label((text or "")[prev_end:m.start()])))
        prev_end = m.end()
    return sorted(out, key=lambda t: (t[0], t[1], t[2] or ""))


def _token_sequence(text: str) -> List[tuple]:
    """Sequência ``(kind, key)`` na ordem em que os tokens aparecem."""
    return [(k, key) for k, key in guardrails.TOKEN_RE.findall(text or "")]


def _polish_rejection_reason(original: str, candidate: str) -> Optional[str]:
    """Motivo curto da rejeição do polimento, ou ``None`` quando aceito.

    Camadas (qualquer uma reprova): multiconjunto de tokens com rótulo de
    vizinhança, ordem da sequência de tokens, delta de modais/promessas/
    negações da lista negra, comprimento ±15%, diff de radicais de conteúdo
    ≤30% (novidades e omissões)."""
    if _token_multiset(candidate) != _token_multiset(original):
        return "tokens ou rótulos de vizinhança divergentes"
    if _token_sequence(candidate) != _token_sequence(original):
        return "ordem dos tokens alterada"
    orig_norm = _normalize_pt(original)
    cand_norm = _normalize_pt(candidate)
    for pat in _POLISH_BLACKLIST_RE:
        if len(pat.findall(cand_norm)) > len(pat.findall(orig_norm)):
            return f"modal/promessa/negação injetada ({pat.pattern})"
    if len(candidate) > len(original) * (1 + _POLISH_GROWTH_TOLERANCE):
        return "crescimento acima de +15%"
    if len(candidate) < len(original) * (1 - _POLISH_GROWTH_TOLERANCE):
        return "encolhimento além de -15%"
    orig_vocab = set(_content_radicals(guardrails.TOKEN_RE.sub(" ", original)))
    cand_vocab = set(_content_radicals(guardrails.TOKEN_RE.sub(" ", candidate)))
    limite = _POLISH_VOCAB_TOLERANCE * len(orig_vocab)
    if len(cand_vocab - orig_vocab) > limite:
        return "vocabulário novo acima de 30%"
    if len(orig_vocab - cand_vocab) > limite:
        return "omissão de vocabulário acima de 30%"
    return None


def _has_free_digits(text: str) -> bool:
    """True se há dígito fora de tokens ``{{…}}`` e fora dos literais
    normativos allowlistados (Lei nº 7.827/1989, marcos 1993/2010/2045…)."""
    residual = guardrails.strip_normative_literals(guardrails.TOKEN_RE.sub(" ", text or ""))
    return re.search(r"\d", residual) is not None


def _polish_text_llm(url: str, key: str, model: str, texto: str) -> Optional[str]:
    """Uma chamada chat/completions: retorna o texto reescrito ou levanta
    exceção (HTTP/parse) para o caller tratar como falha da seção."""
    import httpx
    resp = httpx.post(
        url,
        headers={"Authorization": f"Bearer {key}"},
        json={
            "model": model,
            "temperature": 0.3,
            "messages": [
                {"role": "system", "content": _POLISH_PROMPT},
                {"role": "user", "content": texto},
            ],
        },
        timeout=30.0,
    )
    resp.raise_for_status()
    content = resp.json()["choices"][0]["message"]["content"]
    return (content or "").strip() or None


def polish_narrative_llm(bundle: NarrativeBundle) -> Optional[NarrativeBundle]:
    """Polimento LLM do memorial: reescreve ``texto_tokens`` mantendo tokens.

    Fallback por seção: cada ``NarrativeSection`` que falhar na chamada ou na
    validação (tokens ≠ ou dígito livre) mantém o texto determinístico e fica
    com ``polished=False``. ``engine`` do bundle resultante reflete o provider
    que de fato produziu cada seção (Bedrock tem prioridade sobre OpenRouter):

    - ``bedrock:<modelo>`` / ``openrouter:<modelo>`` quando as seções polidas
      vieram do mesmo provider;
    - ``tag1+tag2`` quando providers distintos poliram seções diferentes;
    - sufixo ``:parcial`` quando só parte das seções passou (auditoria lê
      ``polished`` seção a seção);
    - retorna ``None`` quando não há provider, o provider falha ou nenhuma
      seção passou na validação — os callers seguem com o bundle original.
    """
    cfg = _polish_llm_config()
    has_bedrock = aws_bedrock.bedrock_configured()
    if (cfg is None and not has_bedrock) or bundle is None or not bundle.secoes:
        return None
    if cfg is not None:
        url, key, model = cfg
        cache_ns = "openrouter"
    else:
        url, key, model = "", "", aws_bedrock.bedrock_models()[0][1]
        cache_ns = "bedrock"

    import logging
    log = logging.getLogger(__name__)

    def _polish_section(s: NarrativeSection) -> Optional[Tuple[str, str]]:
        ck = hashlib.sha256(f"{cache_ns}:{model}\x00{s.texto_tokens}".encode()).hexdigest()
        with _POLISH_CACHE_LOCK:
            hit = _POLISH_CACHE.get(ck)
        if hit is not None:
            return hit
        candidate: Optional[str] = None
        candidate_engine = ""
        if has_bedrock:
            txt_b, eng_b = aws_bedrock.invoke_bedrock_messages([
                {"role": "system", "content": _POLISH_PROMPT},
                {"role": "user", "content": s.texto_tokens},
            ], temperature=0.3, task_tier="reasoning", feature="polish_narrative")
            if txt_b:
                candidate = txt_b.strip()
                candidate_engine = eng_b or "bedrock"
        if candidate is None and cfg is not None:
            try:
                candidate = _polish_text_llm(url, key, model, s.texto_tokens)
                candidate_engine = f"openrouter:{model}"
            except Exception as exc:
                log.warning(
                    "narrative-polish: LLM %s falhou na seção %s (%s: %s) — texto determinístico",
                    model, s.secao_id, type(exc).__name__, exc,
                )
                return None
        if not candidate:
            return None
        reason = _polish_rejection_reason(s.texto_tokens, candidate)
        if reason is not None:
            log.warning(
                "narrative-polish: seção %s rejeitada — %s",
                s.secao_id, reason,
            )
            return None
        if _has_free_digits(candidate):
            log.warning(
                "narrative-polish: seção %s rejeitada — dígito livre fora de token",
                s.secao_id,
            )
            return None
        result = (candidate, candidate_engine)
        with _POLISH_CACHE_LOCK:
            _POLISH_CACHE[ck] = result
        return result

    secoes_out: List[NarrativeSection] = []
    polished_count = 0
    engines: set = set()
    with ThreadPoolExecutor(max_workers=min(4, len(bundle.secoes))) as pool:
        candidates = list(pool.map(_polish_section, bundle.secoes))
    for s, result in zip(bundle.secoes, candidates):
        if result is not None:
            candidate, eng = result
            secoes_out.append(NarrativeSection(
                secao_id=s.secao_id, titulo=s.titulo,
                texto_tokens=candidate, polished=True,
            ))
            polished_count += 1
            engines.add(eng)
        else:
            secoes_out.append(NarrativeSection(
                secao_id=s.secao_id, titulo=s.titulo,
                texto_tokens=s.texto_tokens, polished=False,
            ))

    if polished_count == 0:
        return None

    base = "+".join(sorted(engines))
    engine = (
        base
        if polished_count == len(secoes_out)
        else f"{base}:parcial"
    )
    out = NarrativeBundle(kind=bundle.kind, secoes=secoes_out, engine=engine)
    out.leaks = [
        {"secao_id": s.secao_id, **leak}
        for s in secoes_out
        for leak in guardrails.scan_numeric_leaks(s.texto_tokens)
    ]
    return out
