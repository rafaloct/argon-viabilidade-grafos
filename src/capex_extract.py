"""Extração de itens CAPEX (``itens_investimento``) de foto/PDF de orçamento.

M94 — o produtor anexa o orçamento discriminado (foto ou PDF) e a IA devolve
os itens normalizados no shape consumido pelo motor
(``{categoria, descricao, quantidade, valor_unitario}``), sempre como
**preview**: nada é persistido nem injetado no ``/projects/evaluate`` — a UI
mostra a lista para o produtor revisar e confirmar.

Regras de honestidade (plano M94):

- ``valor_unitario`` inválido (<=0, NaN, infinito, ausente) → item
  descartado + aviso — a IA nunca inventa preço;
- ``quantidade`` inválida → assume 1 + aviso;
- ``descricao`` vazia → item descartado + aviso (strip + teto de 200 chars);
- ``math.isfinite`` obrigatório em todo float — NaN/inf nunca entram na
  saída (aprendizado do M92);
- cap de 60 itens; ``total_extraido_rs`` confrontado com o total impresso
  no orçamento (divergência >5% → aviso);
- ``disponivel: false`` quando a cadeia LLM não existe, falhou ou o arquivo
  é ilegível — a API traduz para 501 e a UI sugere preenchimento manual.

Reusa ``anexo_analise._extrair_texto`` (pypdf ≤5 páginas / texto / imagem→VL)
e ``anexo_analise._chamar_llm`` (cadeia ``ai_flows._llm_models``; visão só no
primário — mesmo padrão de ``anexo_analise._classificar_imagem``).
"""

import base64
import logging
import math
import re
import unicodedata
from typing import Any, Dict, List, Optional, Tuple

from src import ai_flows, anexo_analise, aws_bedrock, ocr_local

log = logging.getLogger(__name__)

# As 9 categorias são as chaves do CAMPO do motor
# (engine.FinancialViabilityDAG._resolve_itemized_inputs).
CATEGORIAS_CAPEX: Tuple[str, ...] = (
    "maquinas_equipamentos",
    "moveis_utensilios",
    "obras_civis",
    "veiculo",
    "instalacoes",
    "montagem_engenharia",
    "ensaios_operacionais",
    "treinamento",
    "terreno",
)

_CATEGORIAS_SET = frozenset(CATEGORIAS_CAPEX)
_MAX_ITENS = 60
_MAX_DESCRICAO = 200
_TOLERANCIA_TOTAL = 0.05  # divergência >5% vs total_declarado → aviso

# Variações comuns que o modelo pode devolver em ``categoria_sugerida`` —
# normalizadas (minúsculas, sem acento, não-alfanumérico → "_").
_ALIASES_CATEGORIA = {
    "maquinas_e_equipamentos": "maquinas_equipamentos",
    "equipamentos": "maquinas_equipamentos",
    "maquinas": "maquinas_equipamentos",
    "moveis_e_utensilios": "moveis_utensilios",
    "moveis": "moveis_utensilios",
    "obras": "obras_civis",
    "obra_civil": "obras_civis",
    "veiculos": "veiculo",
    "instalacao": "instalacoes",
    "montagem": "montagem_engenharia",
    "engenharia": "montagem_engenharia",
    "ensaios": "ensaios_operacionais",
    "ensaio_operacional": "ensaios_operacionais",
    "capacitacao": "treinamento",
}

# Palavras-chave de classificação por descrição (comparadas ao texto
# normalizado: minúsculas, sem acento). Ordem: serviços/categorias mais
# específicas primeiro — "montagem de máquina" é serviço de montagem, não o
# bem; "instalação elétrica" é serviço, não equipamento.
_KEYWORDS_CATEGORIA: Tuple[Tuple[str, Tuple[str, ...]], ...] = (
    ("terreno", ("terreno", "lote", "gleba")),
    ("treinamento", ("treinamento", "capacitac", "curso", "qualificac")),
    ("ensaios_operacionais", ("ensaio", "comissionamento", "pre-operac",
                              "operacao assistida", "operacao experimental")),
    ("montagem_engenharia", ("montagem", "engenharia")),
    ("instalacoes", ("instalac", "hidraul", "eletric", "rede de agua",
                     "esgoto", "encanamento")),
    ("veiculo", ("caminh", "veicul", "carro", "pickup", "caminhonete",
                 "utilitario")),
    ("obras_civis", ("obra", "construc", "galpa", "m2", "alvenaria",
                     "reforma", "metro quadrado", "edificac")),
    ("moveis_utensilios", ("mesa", "cadeira", "armario", "movel", "utensil",
                           "estante", "balcao", "gaveteiro")),
    ("maquinas_equipamentos", ("forno", "maquina", "equip", "motor",
                               "freezer", "geladeira", "balanca", "tanque",
                               "caldeira", "estufa", "computador", "serra")),
)


# -----------------------------------------------------------------------------
# Prompt de sistema (extração CAPEX em orçamentos pt-BR)
# -----------------------------------------------------------------------------

_PROMPT_SISTEMA = (
    "Você extrai itens de investimento (CAPEX) de orçamentos, cotações e "
    "listas de preços em português do Brasil, para um projeto de fomento "
    "bancário (FNO/BASA). Responda APENAS JSON válido (sem markdown, sem "
    "comentário) neste formato exato: "
    '{"itens": [{"descricao": "<nome do item>", "quantidade": <numero>, '
    '"valor_unitario": <preco unitario em reais, numero>, '
    '"categoria_sugerida": "<uma das categorias abaixo>"}], '
    '"total_declarado": <total impresso no orcamento em reais, ou null>}. '
    "Categorias permitidas: maquinas_equipamentos, moveis_utensilios, "
    "obras_civis, veiculo, instalacoes, montagem_engenharia, "
    "ensaios_operacionais, treinamento, terreno. Regras: inclua SOMENTE "
    "bens e serviços de investimento (máquinas, equipamentos, obras, "
    "veículos, móveis, instalações, montagem, ensaios, treinamento, "
    "terreno) — NUNCA insumos, matéria-prima, embalagem ou itens de "
    "consumo. Ignore qualquer item cujo preço unitário não esteja legível "
    "— não invente valores nem estime preços. Se o frete já estiver "
    "embutido no preço, não lance linha de frete; frete cobrado à parte "
    "só entra se for serviço de instalação. Use null em total_declarado "
    "quando o total impresso não estiver legível. Preços sempre em reais, "
    "como número (sem R$)."
)


def _user_prompt(nome_arquivo: str, conteudo_desc: str) -> str:
    return (
        f"ARQUIVO DE ORÇAMENTO: {nome_arquivo or 'sem nome'}\n"
        f"{conteudo_desc}\n\n"
        "Responda APENAS o JSON com os itens de investimento."
    )


# -----------------------------------------------------------------------------
# Numérica defensiva — math.isfinite obrigatório (NaN/inf nunca entram)
# -----------------------------------------------------------------------------

def _norm_txt(v: Any) -> str:
    """Minúsculas, sem acento — para keywords e aliases de categoria."""
    t = unicodedata.normalize("NFKD", str(v or ""))
    return "".join(c for c in t if not unicodedata.combining(c)).lower()


def _num_finito(v: Any) -> Optional[float]:
    """Float finito ou ``None``. Aceita string pt-BR ("1.234,56", "R$ 850,00")
    e US ("1,234.56", "US$ 1,234.56", "-1,234").
    NaN, ±inf, bools e lixo → ``None`` (regra duríssima M92)."""
    if v is None or isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        f = float(v)
    else:
        s = str(v).strip()
        if not s:
            return None
        s = re.sub(r"(?i)\b(?:us|brl|usd)?\s*[r$]?\s*\$?", "", s, count=1) if ("$" in s or "R$" in s or "US$" in s) else s
        s = s.replace("R$", "").replace("US$", "").replace("$", "").replace("\u00a0", "").replace(" ", "").strip()
        if not s:
            return None
        sign = ""
        if s[0] in ("+", "-"):
            sign, s = s[0], s[1:]
        if not s:
            return None
        # Separadores: pt-BR "1.234,56" | US "1,234.56" | milhar "1.234"/"1,234".
        # Regra: com os dois separadores, o último é o decimal; com um só e
        # grupos de 3 dígitos, é separador de milhar; senão, vírgula é decimal.
        if "," in s and "." in s:
            if s.rfind(",") > s.rfind("."):
                s = s.replace(".", "").replace(",", ".")
            else:
                s = s.replace(",", "")
        elif re.fullmatch(r"\d{1,3}(\.\d{3})+", s):
            s = s.replace(".", "")
        elif re.fullmatch(r"\d{1,3}(,\d{3})+", s):
            s = s.replace(",", "")
        elif "," in s:
            s = s.replace(",", ".")
        try:
            f = float(sign + s)
        except ValueError:
            return None
    # Magnitude acima de 1e12 não é orçamento real e pode transbordar para inf
    # na multiplicação qtd×valor — descarta como inválido (hardening M94).
    return f if math.isfinite(f) and abs(f) <= 1e12 else None


# -----------------------------------------------------------------------------
# Normalização determinística pós-LLM
# -----------------------------------------------------------------------------

def _classificar_categoria(sugerida: Any, descricao: str) -> Tuple[str, bool]:
    """Whitelist → keywords da descrição → fallback. Devolve (categoria,
    ``True`` se caiu no fallback)."""
    chave = re.sub(r"[^a-z0-9]+", "_", _norm_txt(sugerida)).strip("_")
    chave = _ALIASES_CATEGORIA.get(chave, chave)
    if chave in _CATEGORIAS_SET:
        return chave, False
    desc = _norm_txt(descricao)
    for categoria, keywords in _KEYWORDS_CATEGORIA:
        if any(kw in desc for kw in keywords):
            return categoria, False
    return "maquinas_equipamentos", True


def _normalizar_itens(llm_json: Dict[str, Any]) -> Tuple[List[Dict[str, Any]],
                                                         List[str]]:
    """Aplica as regras determinísticas do plano M94 sobre o JSON do LLM.

    Devolve ``(itens, avisos)`` — avisos agregados em pt-BR claro para o
    produtor (não técnico)."""
    avisos: List[str] = []
    itens: List[Dict[str, Any]] = []
    raw = llm_json.get("itens") if isinstance(llm_json, dict) else None
    if not isinstance(raw, list):
        raw = []

    sem_preco = 0
    sem_descricao = 0
    qtd_assumida = 0
    fallback_cat = 0
    truncado = False

    for entry in raw:
        if len(itens) >= _MAX_ITENS:
            truncado = True
            break
        if not isinstance(entry, dict):
            sem_descricao += 1
            continue
        descricao = str(entry.get("descricao") or "").strip()[:_MAX_DESCRICAO]
        if not descricao:
            sem_descricao += 1
            continue
        valor = _num_finito(entry.get("valor_unitario"))
        if valor is None or valor <= 0:
            sem_preco += 1
            continue
        quantidade = _num_finito(entry.get("quantidade"))
        if quantidade is None or quantidade <= 0:
            quantidade = 1.0
            qtd_assumida += 1
        categoria, fallback = _classificar_categoria(
            entry.get("categoria_sugerida"), descricao)
        fallback_cat += 1 if fallback else 0
        itens.append({
            "categoria": categoria,
            "descricao": descricao,
            "quantidade": quantidade,
            "valor_unitario": valor,
        })

    if sem_preco:
        avisos.append(
            f"Ignorei {sem_preco} item(ns) sem preço legível — a leitura não "
            "inventa valores; confira no orçamento e inclua manualmente.")
    if sem_descricao:
        avisos.append(
            f"Ignorei {sem_descricao} item(ns) sem descrição legível.")
    if qtd_assumida:
        avisos.append(
            f"Em {qtd_assumida} item(ns) a quantidade não estava legível — "
            "assumi 1 unidade; corrija se preciso.")
    if fallback_cat:
        avisos.append(
            f"{fallback_cat} item(ns) sem categoria clara foram classificados "
            "como 'máquinas e equipamentos' — revise antes de confirmar.")
    if truncado:
        avisos.append(
            f"O orçamento tem muitos itens — listei apenas os {_MAX_ITENS} "
            "primeiros; some o restante manualmente.")

    total_extraido = sum(i["quantidade"] * i["valor_unitario"] for i in itens)
    total_declarado = _num_finito(llm_json.get("total_declarado"))
    if (total_declarado is not None and total_declarado > 0
            and math.isfinite(total_extraido) and total_extraido > 0
            and abs(total_extraido - total_declarado) / total_declarado
            > _TOLERANCIA_TOTAL):
        avisos.append(
            f"A soma dos itens (R$ {total_extraido:,.2f}) ficou diferente do "
            f"total do orçamento (R$ {total_declarado:,.2f}) — confira se "
            "ficou algum item de fora.")

    if not itens and not truncado:
        avisos.append(
            "Não encontrei itens de investimento com preço legível neste "
            "arquivo — confira se o orçamento está nítido ou preencha "
            "manualmente.")

    return itens, avisos


# -----------------------------------------------------------------------------
# Chamadas LLM: texto (cadeia completa) e imagem (visão só no primário)
# -----------------------------------------------------------------------------

def _extrair_via_texto(texto: str, nome_arquivo: str
                       ) -> Tuple[Optional[Dict[str, Any]], str]:
    messages = [
        {"role": "system", "content": _PROMPT_SISTEMA},
        {"role": "user", "content": _user_prompt(
            nome_arquivo, f'CONTEÚDO EXTRAÍDO:\n"""\n{texto}\n"""')},
    ]
    return anexo_analise._chamar_llm(messages)


def _extrair_via_imagem(conteudo: bytes, mime: str, nome_arquivo: str
                        ) -> Tuple[Optional[Dict[str, Any]], str]:
    """Imagem em base64 para o modelo primário (VL) — mesmos padrão e flag
    ``apenas_primeiro=True`` de ``anexo_analise._classificar_imagem``: os
    fallbacks da cadeia podem ser texto-only."""
    b64 = base64.b64encode(conteudo).decode("ascii")
    messages = [
        {"role": "system", "content": _PROMPT_SISTEMA},
        {"role": "user", "content": [
            {"type": "text", "text": _user_prompt(
                nome_arquivo,
                "CONTEÚDO: imagem anexada (ler o orçamento na imagem).")},
            {"type": "image_url",
             "image_url": {"url": f"data:{mime or 'image/jpeg'};base64,{b64}"}},
        ]},
    ]
    return anexo_analise._chamar_llm(messages, apenas_primeiro=True)


# -----------------------------------------------------------------------------
# Orquestração — extração pura, sem persistência
# -----------------------------------------------------------------------------

def extrair_itens_capex(conteudo: bytes, mime: str,
                        nome_arquivo: str) -> Dict[str, Any]:
    """Extrai itens ``itens_investimento`` de um arquivo de orçamento.

    Contrato de saída (sempre 7 chaves)::

        {itens, avisos, metodo_extracao, engine, total_extraido_rs,
         total_declarado, disponivel}

    ``disponivel`` é ``False`` — com aviso honesto — quando não há cadeia
    LLM configurada, todas as tentativas falharam ou o arquivo é ilegível.
    """
    ai_flows.LLM_STATUS.update({
        "configured": bool(ai_flows._llm_models() or aws_bedrock.bedrock_configured()),
        "attempts": [], "engine": None, "error": None,
    })
    texto, metodo = anexo_analise._extrair_texto(conteudo, mime or "")
    aviso_parcial = ocr_local.aviso_leitura_parcial(texto)

    out: Dict[str, Any] = {
        "itens": [],
        "avisos": [],
        "metodo_extracao": metodo,
        "engine": "sem_llm",
        "total_extraido_rs": 0.0,
        "total_declarado": None,
        "disponivel": False,
        "leitura_parcial": False,
    }

    if not ai_flows._llm_models() and not aws_bedrock.bedrock_configured():
        out["avisos"].append(
            "A leitura automática por IA não está disponível no momento — "
            "preencha os itens manualmente.")
        return out

    llm_json: Optional[Dict[str, Any]] = None
    engine = ""
    metodo_efetivo = metodo
    ilegivel = False
    if texto:
        llm_json, engine = _extrair_via_texto(texto, nome_arquivo)
    elif metodo == "imagem":
        llm_json, engine = _extrair_via_imagem(conteudo, mime, nome_arquivo)
        # Fallback M100 + Textract: modelo de visão falhou → tenta Textract e
        # depois OCR local (tesseract).
        if llm_json is None:
            ocr_txt = aws_bedrock.textract_detect_text(conteudo)
            if ocr_txt:
                metodo_efetivo = "imagem_textract"
                llm_json, engine = _extrair_via_texto(ocr_txt, nome_arquivo)
            else:
                ocr_txt = ocr_local.ocr_imagem(conteudo)
                if ocr_txt:
                    metodo_efetivo = "imagem_ocr"
                    aviso_parcial = ocr_local.aviso_leitura_parcial(ocr_txt)
                    llm_json, engine = _extrair_via_texto(ocr_txt, nome_arquivo)
    elif metodo == "pdf_sem_texto":
        ocr_txt = aws_bedrock.textract_detect_text(conteudo)
        if ocr_txt:
            metodo_efetivo = "pdf_textract"
            llm_json, engine = _extrair_via_texto(ocr_txt, nome_arquivo)
        else:
            ocr_txt = ocr_local.ocr_pdf(conteudo)
            if ocr_txt:
                metodo_efetivo = "pdf_ocr"
                aviso_parcial = ocr_local.aviso_leitura_parcial(ocr_txt)
                llm_json, engine = _extrair_via_texto(ocr_txt, nome_arquivo)
            else:
                ilegivel = True
    else:
        ilegivel = True
    out["metodo_extracao"] = metodo_efetivo
    if ilegivel:
        out["avisos"].append(
            "Não consegui ler este arquivo — envie uma foto nítida ou um "
            "PDF do orçamento, ou preencha os itens manualmente.")
        return out

    if not isinstance(llm_json, dict):
        if engine:
            out["engine"] = engine
        if ai_flows.LLM_STATUS.get("error") == anexo_analise.ERRO_GRATUITO:
            # Tentar de novo não adianta: a trava recusou, não a rede.
            out["avisos"].append(
                "A leitura automática por IA não está disponível para documentos — "
                "preencha os itens manualmente.")
            return out
        out["avisos"].append(
            "A leitura automática por IA não conseguiu processar o arquivo "
            "agora — tente novamente ou preencha os itens manualmente.")
        return out

    itens, avisos = _normalizar_itens(llm_json)
    if aviso_parcial:
        # AUD-MET-23: orçamento cortado não é apresentado como completo.
        avisos = [aviso_parcial + " — confira os itens manualmente."] + avisos
    total = sum(i["quantidade"] * i["valor_unitario"] for i in itens)
    out.update({
        "itens": itens,
        "avisos": avisos,
        "engine": engine or "sem_llm",
        "total_extraido_rs": round(total, 2) if math.isfinite(total) else 0.0,
        "total_declarado": _num_finito(llm_json.get("total_declarado")),
        "disponivel": True,
        "leitura_parcial": bool(aviso_parcial),
    })
    if out["total_declarado"] is not None and out["total_declarado"] <= 0:
        out["total_declarado"] = None
    return out
