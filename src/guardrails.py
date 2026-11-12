"""Guard-rails da camada de IA generativa (Fase 1 — blueprint Genkit).

Lei de Ferro: o motor DAG é a única autoridade numérica. A IA (ou a prosa
determinística token-bound) escreve SOBRE os nós, nunca deriva número. Este
módulo implementa:

1. Token Binding — ``{{NODE:<chave>}}`` e ``{{NODE:<chave>.ano_N}}`` resolvidos
   deterministicamente a partir de ``dag.nodes`` / ``calculated_kpis``.
2. Numeric Leak Detector — scanner regex que acusa qualquer cifra monetária ou
   percentual escrita "à mão" no texto gerado (anti-alucinação).
3. Pseudonimização — substituição de PII (CPF/CNPJ/nome) por tokens antes do
   envio a LLM externo e reidratação local na montagem do documento.
4. Anti-Contaminação de Defaults — detecta nós-raiz que permaneceram no default
   do modelo de referência quando o produto principal foi alterado, evitando
   que um projeto de queijo/peixe protocole coeficientes de charque.
"""

from __future__ import annotations
import re
from dataclasses import fields
from typing import Any, Dict, List, Optional, Tuple

NODE_TOKEN_RE = re.compile(r"\{\{NODE:([A-Za-z0-9_.]+)(?::(brl|pct|num|raw))?\}\}")
MONEY_LITERAL_RE = re.compile(r"R\$\s?-?\d{1,3}(?:\.\d{3})*(?:,\d{1,2})?")
PCT_LITERAL_RE = re.compile(r"(?<![\w])-?\d{1,3}(?:,\d{1,2})?\s?%(?:\s?a\.[am]\.)?")
# Literais tolerados: números de leis/normas e valores que o próprio template
# controla (anos, meses, contagens) — checados depois por contexto.
NORMATIVE_OK_RE = re.compile(
    r"(?:Lei|LC|EC|Resolução|Art\.?|CF/88|nº|Portaria|Decreto)\s+[\d.,]+",
    re.IGNORECASE,
)


def _brl(v: float) -> str:
    return f"R$ {v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _num(v: float) -> str:
    """Número pt-BR com milhar; decimais só quando relevantes."""
    if abs(v - round(v)) < 1e-9:
        return f"{v:,.0f}".replace(",", ".")
    return f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _pct(v: float) -> str:
    """Fração → percentual pt-BR ('0,4241' → '42,42%'; '0,8' → '80%')."""
    p = v * 100
    s = f"{p:.2f}".rstrip("0").rstrip(".")
    return s.replace(".", ",") + "%"


def _fmt_value(v: Any, fmt: Optional[str] = None) -> str:
    """Formatação pt-BR consistente com documents._brl/_num."""
    if isinstance(v, bool):
        return "Sim" if v else "Não"
    if fmt == "raw":
        return str(v)
    if isinstance(v, (int, float)):
        v = float(v)
        if fmt == "brl":
            return _brl(v)
        if fmt == "pct":
            return _pct(v)
        if fmt == "num":
            return _num(v)
        return _brl(v) if abs(v) >= 1000 else _num(v)
    return str(v)


def build_node_catalog(nodes: Dict[str, Any], inputs_root: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Catálogo plano chave→valor para o Token Binding.

    Une os nós calculados do DAG com os nós-raiz de entrada (MVPS), para que a
    narrativa possa citar tanto KPIs terminais quanto premissas do produtor.
    """
    catalog = dict(nodes)
    for k, v in (inputs_root or {}).items():
        catalog.setdefault(k, v)
    return catalog


def render_node_tokens(text: str, catalog: Dict[str, Any], *, annotate: bool = True) -> Tuple[str, List[str]]:
    """Substitui ``{{NODE:key}}`` pelo valor formatado do nó.

    ``{{NODE:key.ano_N}}`` indexa listas ano a ano (N começa em 1). Retorna
    ``(texto_renderizado, refs_usadas)``; tokens sem nó correspondente ficam
    intactos e são reportados pelo caller.
    """
    refs: List[str] = []

    def _sub(m: re.Match) -> str:
        expr = m.group(1)
        fmt = m.group(2)
        ano_idx: Optional[int] = None
        key = expr
        if ".ano_" in expr:
            key, _, tail = expr.rpartition(".ano_")
            try:
                ano_idx = int(tail) - 1
            except ValueError:
                return m.group(0)
        if key not in catalog:
            return m.group(0)
        value = catalog[key]
        if ano_idx is not None:
            if isinstance(value, (list, tuple)) and 0 <= ano_idx < len(value):
                value = value[ano_idx]
            else:
                return m.group(0)
        refs.append(key)
        ref = f" [ref: {key}]" if annotate else ""
        return _fmt_value(value, fmt) + ref

    return NODE_TOKEN_RE.sub(_sub, text), refs


def unresolved_tokens(text: str) -> List[str]:
    return [m[0] for m in NODE_TOKEN_RE.findall(text)]


def scan_numeric_leaks(text: str) -> List[str]:
    """Acusa cifras monetárias/percentuais soltas no texto (anti-alucinação).

    Valores provenientes do Token Binding carregam ``[ref: key]`` e são
    ignorados — só flagramos cifras sem linhagem.
    """
    leaks: List[str] = []
    for match in MONEY_LITERAL_RE.finditer(text):
        tail = text[match.end(): match.end() + 24]
        if "[ref:" not in tail and not NORMATIVE_OK_RE.search(text[max(0, match.start() - 60):match.start()]):
            leaks.append(match.group(0))
    for match in PCT_LITERAL_RE.finditer(text):
        tail = text[match.end(): match.end() + 24]
        ctx = text[max(0, match.start() - 60):match.start()]
        if "[ref:" not in tail and not NORMATIVE_OK_RE.search(ctx):
            leaks.append(match.group(0))
    return leaks


# ---------------------------------------------------------------------------
# Pseudonimização (LGPD) — PII nunca vai para LLM externo
# ---------------------------------------------------------------------------

def pseudonymize(text: str, entities: Dict[str, str]) -> Tuple[str, Dict[str, str]]:
    """Troca valores de ``entities`` (token→valor real) pelos tokens no texto.

    ``entities = {"{{PROPONENTE_NOME}}": "Duty Charque Ltda", ...}``
    Retorna (texto_pseudonimizado, mapping_para_reidratar).
    """
    out = text
    for token, real in entities.items():
        if real:
            out = out.replace(str(real), token)
    return out, entities


def rehydrate(text: str, mapping: Dict[str, str]) -> str:
    out = text
    for token, real in mapping.items():
        out = out.replace(token, str(real))
    return out


def cnpj_cpf_tokens(inp: Any) -> Dict[str, str]:
    """Mapa padrão de pseudonimização a partir dos inputs MVPS."""
    return {
        "{{PROPONENTE_NOME}}": getattr(inp, "razao_social", "") or "",
        "{{PROPONENTE_DOC}}": getattr(inp, "cnpj_ou_cpf", "") or "",
    }


# ---------------------------------------------------------------------------
# Anti-Contaminação de Defaults (Barreira 4 do blueprint)
# ---------------------------------------------------------------------------

# Campos fortemente correlacionados ao produto: se o produto muda e eles não
# foram informados explicitamente, herdaram o perfil do modelo de referência.
_PRODUCT_CORRELATED_FIELDS = {
    "subproduto_nome", "coef_materia_prima_por_kg", "coef_mat_secundario_por_kg",
    "preco_venda_principal_kg", "preco_materia_prima_kg",
    "capacidade_instalada_anual_kg", "obras_civis_total_rs",
    "maquinas_equipamentos_total_rs", "moveis_utensilios_total_rs",
    "folha_direta_anual_rs", "folha_indireta_anual_rs",
}


def detect_inherited_defaults(inputs_payload: Dict[str, Any], model_cls: Any) -> List[Dict[str, Any]]:
    """Lista campos herdados do default quando o produto foi alterado.

    ``inputs_payload`` = dict cru enviado pelo cliente (antes de completar com
    defaults); ``model_cls`` = dataclass ``MinimumViableProjectInputs``.
    Retorna alertas ``REQUIRES_CONFIRMATION`` — o caller decide se exibe na UI
    ou bloqueia o protocolo.
    """
    defaults = {f.name: f.default for f in fields(model_cls)}
    produto_default = defaults.get("produto_principal")
    produto_informado = inputs_payload.get("produto_principal")
    if not produto_informado or produto_informado == produto_default:
        return []
    alertas = []
    for nome in sorted(_PRODUCT_CORRELATED_FIELDS):
        if nome not in inputs_payload:
            alertas.append({
                "tipo": "default_herdado",
                "campo": nome,
                "valor_default": defaults.get(nome),
                "acao": "REQUIRES_CONFIRMATION",
                "detalhe": (
                    f"produto_principal='{produto_informado}' mas '{nome}' não foi "
                    f"informado — usando valor do modelo de referência. Confirme ou ajuste."
                ),
            })
    return alertas
