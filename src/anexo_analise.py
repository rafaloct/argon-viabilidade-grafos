"""Leitura documental de anexos — Fatia A do copiloto do processo (vault doc 20).

A IA lê o arquivo anexado a um processo, classifica-o contra o checklist
documental do projeto e extrai campos-chave (CNPJ, datas, emitente).

Regras de coerência (vault doc 20 §3):
- auto-vínculo ao checklist só com ``confianca >= LIMIAR_AUTOVINCULO`` e zero
  inconsistências — abaixo disso a sugestão fica visível sem efeito;
- inconsistências **nunca** marcam ``pronto`` (doc vai a ``em_andamento``);
- toda análise vira movimentação ``sistema`` + coluna ``analise`` no anexo;
- ``engine``/``attempts`` sempre expostos (padrão ``ai_status``, M78).
"""

import base64
import io
import logging
import os
import re
from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import httpx

from src import ai_flows, aws_bedrock, checklist_documental, datas, guardrails, ocr_local, processos

log = logging.getLogger(__name__)

LIMIAR_AUTOVINCULO = float(os.environ.get("AI_ANEXO_LIMIAR", "0.7"))
_MAX_TEXTO = 12_000
_MAX_PAGINAS = 5


def _agora() -> str:
    return datetime.now(timezone.utc).isoformat()


# -----------------------------------------------------------------------------
# Extração de conteúdo legível do arquivo
# -----------------------------------------------------------------------------

def _extrair_texto(conteudo: bytes, mime: str) -> Tuple[Optional[str], str]:
    """Retorna (texto, metodo). ``metodo``: pypdf | texto | imagem |
    pdf_sem_texto | mime_nao_suportado | erro.

    ``texto`` é ``str`` comum ou ``ocr_local.OcrResult`` (subclasse de
    ``str``): quando a leitura é cortada pelos limites ``_MAX_PAGINAS`` /
    ``_MAX_TEXTO`` o retorno carrega ``truncado``/``paginas_lidas``/
    ``paginas_total`` e o próprio texto recebe o marcador de leitura
    parcial (AUD-MET-23 — nunca apresentar corte como documento completo).
    """
    mime = (mime or "").lower()
    is_pdf = mime == "application/pdf" or conteudo[:4] == b"%PDF"
    if is_pdf:
        try:
            from pypdf import PdfReader
            reader = PdfReader(io.BytesIO(conteudo))
            paginas_total = len(reader.pages)
            partes = [(p.extract_text() or "")
                      for p in reader.pages[:_MAX_PAGINAS]]
            texto = "\n".join(partes).strip()
            if texto:
                lidas = min(paginas_total, _MAX_PAGINAS)
                truncado = paginas_total > lidas or len(texto) > _MAX_TEXTO
                texto = texto[:_MAX_TEXTO]
                if truncado:
                    texto += ocr_local.MARCADOR_LEITURA_PARCIAL
                return ocr_local.OcrResult(
                    texto, truncado=truncado, paginas_lidas=lidas,
                    paginas_total=paginas_total), "pypdf"
            return None, "pdf_sem_texto"
        except ImportError:
            return None, "erro_pypdf_ausente"
        except Exception as exc:
            log.warning("anexo_analise: falha ao ler PDF (%s)", exc)
            return None, "pdf_corrompido"
    if mime.startswith("image/"):
        return None, "imagem"  # vai para o caminho VL
    if mime.startswith("text/") or mime in ("application/json",):
        try:
            truncado = len(conteudo) > _MAX_TEXTO
            texto = conteudo[:_MAX_TEXTO].decode("utf-8", errors="replace")
            if truncado:
                texto += ocr_local.MARCADOR_LEITURA_PARCIAL
            return ocr_local.OcrResult(texto, truncado=truncado), "texto"
        except Exception:
            return None, "erro_decode"
    # MIME genérico/desconhecido: tenta texto se majoritariamente imprimível
    try:
        truncado = len(conteudo) > _MAX_TEXTO
        bruto = conteudo[:_MAX_TEXTO].decode("utf-8", errors="replace")
        imprimiveis = sum(
            1 for c in bruto
            if (c.isprintable() or c.isspace()) and c != "�")
        if bruto and imprimiveis / len(bruto) > 0.9:
            if truncado:
                bruto += ocr_local.MARCADOR_LEITURA_PARCIAL
            return ocr_local.OcrResult(bruto, truncado=truncado), "texto_inferido"
    except Exception:
        pass
    return None, "mime_nao_suportado"


# -----------------------------------------------------------------------------
# Checklist do projeto (documentos candidatos à classificação)
# -----------------------------------------------------------------------------

def _docs_do_projeto(proj: Dict[str, Any]) -> List[Dict[str, Any]]:
    kpis = proj.get("calculated_kpis") or {}
    aplicado = checklist_documental.aplicar_checklist(
        proj.get("mvps_inputs") or {},
        kpis.get("enquadramento_e_financiadores") or {})
    docs = []
    for bloco in aplicado["checklist"]:
        for d in bloco["documentos"]:
            docs.append({
                "doc_id": d["doc_id"],
                "nome": d.get("doc") or d["doc_id"],
                "orgao": d.get("orgao_emissor") or "",
                "bloqueia": bool(d.get("bloqueia_protocolo")),
            })
    return docs


# -----------------------------------------------------------------------------
# Classificação via LLM (texto) e via modelo de visão (imagem)
# -----------------------------------------------------------------------------

ERRO_GRATUITO = "provedor gratuito bloqueado: documento pode ter dado pessoal"

_PROMPT_SISTEMA = (
    "Você é um analista documental de projetos de fomento bancário (FNO/BASA). "
    "Classifique o documento anexado contra a lista de documentos exigidos do "
    "processo e extraia campos-chave. Responda APENAS JSON no formato: "
    '{"doc_id_sugerido": "<doc_id da lista ou null>", '
    '"tipo_documento": "<ex.: Certidão Negativa de Débitos>", '
    '"confianca": <0.0-1.0>, '
    '"campos": {"cnpj": "<apenas dígitos ou null>", "data_emissao": "AAAA-MM-DD ou null", '
    '"data_validade": "AAAA-MM-DD ou null", "emitente": "<órgão ou null>"}, '
    '"inconsistencias": ["<problemas evidentes: doc de terceiro, tipo errado, ilegível...>"]}'
)


def _user_prompt(docs: List[Dict[str, Any]], nome_arquivo: str, conteudo_desc: str) -> str:
    linhas = "\n".join(
        f"- {d['doc_id']} :: {d['nome']} :: {d['orgao']}" for d in docs)
    return (
        f"DOCUMENTOS EXIGIDOS DO PROCESSO:\n{linhas}\n\n"
        f"ARQUIVO: {nome_arquivo}\n{conteudo_desc}\n\n"
        "Responda APENAS o JSON de classificação."
    )


def _chamar_llm(messages: List[Dict[str, Any]], json_mode: bool = True,
                apenas_primeiro: bool = False,
                task_tier: str = "extraction") -> Tuple[Optional[Dict[str, Any]], str]:
    """Itera Amazon Bedrock Frontier Router (quando habilitado) e a cadeia de
    modelos (`ai_flows._llm_models`) e devolve (json_parsed, engine). Nunca
    levanta — retorna (None, '') em falha total."""
    if aws_bedrock.bedrock_configured():
        tier_efetivo = "vision" if apenas_primeiro else task_tier
        txt_b, eng_b = aws_bedrock.invoke_bedrock_messages(
            messages, temperature=0.0, task_tier=tier_efetivo,
            feature="anexo_analise")
        if txt_b:
            try:
                parsed = ai_flows._parse_llm_json(txt_b)
                ai_flows.LLM_STATUS.setdefault("attempts", []).append(
                    {"model": eng_b, "ok": True, "tier": tier_efetivo})
                ai_flows.LLM_STATUS["engine"] = eng_b
                return parsed, eng_b
            except Exception as exc:
                ai_flows.LLM_STATUS.setdefault("attempts", []).append(
                    {"model": eng_b, "ok": False, "tier": tier_efetivo,
                     "error": f"{type(exc).__name__}: {exc}"})
    cfgs = ai_flows._llm_models()
    # Documento anexado é dado pessoal presumido, como o áudio: não vai a nível gratuito.
    if cfgs and not guardrails.free_tier_pii_allowed():
        cfgs = [c for c in cfgs if not guardrails.is_free_model(c[2], c[0])]
        if not cfgs:
            ai_flows.LLM_STATUS["error"] = ERRO_GRATUITO
            return None, ""
    for url, key, model in cfgs:
        try:
            payload: Dict[str, Any] = {
                "model": model, "temperature": 0, "messages": messages,
            }
            if json_mode:
                payload["response_format"] = {"type": "json_object"}
            resp = httpx.post(url, headers={"Authorization": f"Bearer {key}"},
                              json=payload, timeout=30.0)
            resp.raise_for_status()
            content = resp.json()["choices"][0]["message"]["content"]
            return ai_flows._parse_llm_json(content), f"openrouter:{model}"
        except Exception as exc:
            ai_flows.LLM_STATUS.setdefault("attempts", []).append(
                {"model": model, "ok": False,
                 "error": f"{type(exc).__name__}: {exc}"})
            log.warning("anexo_analise: LLM %s falhou (%s)", model, exc)
            if apenas_primeiro:
                break
    return None, ""


def _classificar_texto(texto: str, docs: List[Dict[str, Any]],
                       nome_arquivo: str) -> Tuple[Optional[Dict[str, Any]], str]:
    messages = [
        {"role": "system", "content": _PROMPT_SISTEMA},
        {"role": "user", "content": _user_prompt(
            docs, nome_arquivo, f'CONTEÚDO EXTRAÍDO:\n"""\n{texto}\n"""')},
    ]
    return _chamar_llm(messages)


def _classificar_imagem(conteudo: bytes, mime: str, docs: List[Dict[str, Any]],
                        nome_arquivo: str) -> Tuple[Optional[Dict[str, Any]], str]:
    """Caminho de visão: imagem em base64 para o modelo primário (VL).
    Só tenta o primeiro modelo da cadeia — os fallbacks podem ser texto-only."""
    b64 = base64.b64encode(conteudo).decode("ascii")
    messages = [
        {"role": "system", "content": _PROMPT_SISTEMA},
        {"role": "user", "content": [
            {"type": "text", "text": _user_prompt(
                docs, nome_arquivo, "CONTEÚDO: imagem anexada (ler o documento na imagem).")},
            {"type": "image_url",
             "image_url": {"url": f"data:{mime or 'image/jpeg'};base64,{b64}"}},
        ]},
    ]
    return _chamar_llm(messages, apenas_primeiro=True)


# -----------------------------------------------------------------------------
# Regras determinísticas pós-LLM (não dependem do modelo acertar)
# -----------------------------------------------------------------------------

_DIGITOS = re.compile(r"\D+")


def _apenas_digitos(v: Any) -> str:
    return _DIGITOS.sub("", str(v or ""))


def _parse_data(v: Any) -> Optional[date]:
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})", str(v or ""))
    if not m:
        m = re.search(r"(\d{2})/(\d{2})/(\d{4})", str(v or ""))
        if not m:
            return None
        return date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
    return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))


def _regras_deterministicas(analise: Dict[str, Any],
                            proj: Dict[str, Any]) -> None:
    """Aplica validações independentes do modelo sobre os campos extraídos."""
    campos = analise.get("campos") or {}
    inc = analise.setdefault("inconsistencias", [])
    avisos = analise.setdefault("avisos_renovacao", [])
    validade = _parse_data(campos.get("data_validade"))
    if validade:
        dias_restantes = (validade - datas.hoje()).days
        analise["dias_ate_vencimento"] = dias_restantes
        if dias_restantes < 0:
            inc.append(f"documento vencido em {validade.isoformat()}")
        elif dias_restantes <= 15:
            avisos.append(
                f"certidão vence em {dias_restantes} dia(s) ({validade.isoformat()}) — "
                "risco de expirar durante o trâmite de comitê/contratação; recomendado reemitir antes do despacho"
            )
    cnpj_doc = _apenas_digitos(campos.get("cnpj"))
    cnpj_proj = _apenas_digitos(
        (proj.get("mvps_inputs") or {}).get("cnpj_ou_cpf"))
    if (cnpj_doc and cnpj_proj and len(cnpj_doc) == len(cnpj_proj) == 14
            and cnpj_doc != cnpj_proj):
        inc.append("CNPJ do documento diverge do CNPJ do projeto")


# -----------------------------------------------------------------------------
# Orquestração
# -----------------------------------------------------------------------------

def analisar_anexo(client, processo_id: str, anexo_id: str,
                   autor: Optional[str] = None,
                   token: Optional[str] = None) -> Dict[str, Any]:
    """Lê um anexo, classifica contra o checklist e aplica as regras de efeito.

    Persiste ``analise`` na linha do anexo (tolerante à coluna ausente) e
    registra movimentação ``sistema``. Devolve o dict da análise.
    """
    ai_flows.LLM_STATUS.update({"configured": bool(ai_flows._llm_models()),
                                "attempts": [], "engine": None, "error": None})
    rows = client.select("processo_anexos", {"id": f"eq.{anexo_id}",
                                           "processo_id": f"eq.{processo_id}"})
    if not rows:
        raise ValueError("Anexo não encontrado.")
    anexo = rows[0]
    prows = client.select("processos", {"id": f"eq.{processo_id}",
                                      "select": "project_id"})
    project_id = (prows[0] if prows else {}).get("project_id")
    pjs = client.select(
        "projects",
        {"id": f"eq.{project_id}",
         "select": "id,mvps_inputs,calculated_kpis,documentacao_status"})
    proj = pjs[0] if pjs else {}
    docs = _docs_do_projeto(proj)

    conteudo = processos.download_anexo(anexo, token=token)
    texto, metodo = _extrair_texto(conteudo, anexo.get("mime") or "")
    aviso_parcial = ocr_local.aviso_leitura_parcial(texto)

    analise: Dict[str, Any] = {
        "analisado_em": _agora(),
        "metodo_extracao": metodo,
        "doc_id_sugerido": None,
        "tipo_documento": None,
        "confianca": 0.0,
        "campos": {},
        "inconsistencias": [],
        "leitura_parcial": False,
    }
    llm_json: Optional[Dict[str, Any]] = None
    engine = ""
    metodo_efetivo = metodo
    if texto:
        llm_json, engine = _classificar_texto(
            texto, docs, anexo["nome_arquivo"])
    elif metodo == "imagem":
        llm_json, engine = _classificar_imagem(
            conteudo, anexo.get("mime") or "", docs, anexo["nome_arquivo"])
        # Fallback M100: modelo de visão falhou → OCR local (tesseract) e
        # o texto vai para o classificador de texto (que tem fallback
        # próprio na cadeia). Só roda se o VL não respondeu.
        if llm_json is None:
            ocr_txt = aws_bedrock.textract_detect_text(conteudo)
            if ocr_txt:
                metodo_efetivo = "imagem_textract"
                llm_json, engine = _classificar_texto(
                    ocr_txt, docs, anexo["nome_arquivo"])
            else:
                ocr_txt = ocr_local.ocr_imagem(conteudo)
                if ocr_txt:
                    metodo_efetivo = "imagem_ocr"
                    aviso_parcial = ocr_local.aviso_leitura_parcial(ocr_txt)
                    llm_json, engine = _classificar_texto(
                        ocr_txt, docs, anexo["nome_arquivo"])
    elif metodo == "pdf_sem_texto":
        # M100 + Textract: PDF escaneado (sem camada de texto) → tenta Textract
        # ou rasteriza as páginas e roda tesseract.
        ocr_txt = aws_bedrock.textract_detect_text(conteudo)
        if ocr_txt:
            metodo_efetivo = "pdf_textract"
            llm_json, engine = _classificar_texto(
                ocr_txt, docs, anexo["nome_arquivo"])
        else:
            ocr_txt = ocr_local.ocr_pdf(conteudo)
            if ocr_txt:
                metodo_efetivo = "pdf_ocr"
                aviso_parcial = ocr_local.aviso_leitura_parcial(ocr_txt)
                llm_json, engine = _classificar_texto(
                    ocr_txt, docs, anexo["nome_arquivo"])
    analise["metodo_extracao"] = metodo_efetivo
    if llm_json is None and metodo_efetivo in ("imagem_ocr", "pdf_ocr"):
        analise["inconsistencias"].append(
            f"texto extraído por OCR local ({metodo_efetivo}), mas a "
            "classificação IA não respondeu")
    if llm_json is None and metodo_efetivo in (
            "pdf_sem_texto", "mime_nao_suportado", "pdf_corrompido",
            "erro_pypdf_ausente", "erro_decode"):
        analise["inconsistencias"].append(
            f"conteúdo não legível automaticamente ({metodo})")
    if llm_json:
        analise.update({
            "doc_id_sugerido": llm_json.get("doc_id_sugerido"),
            "tipo_documento": llm_json.get("tipo_documento"),
            "confianca": float(llm_json.get("confianca") or 0.0),
            "campos": llm_json.get("campos") or {},
            "inconsistencias": list(llm_json.get("inconsistencias") or []),
        })
    if aviso_parcial:
        # AUD-MET-23: documento cortado nunca é tratado como completo —
        # a inconsistência bloqueia o auto-vínculo e leva o doc a
        # 'em_andamento' para revisão humana.
        analise["inconsistencias"].append(aviso_parcial)
        analise["leitura_parcial"] = True
    if llm_json is None and ai_flows.LLM_STATUS.get("error") == ERRO_GRATUITO:
        analise["inconsistencias"].append(
            "leitura automática não feita: a IA configurada é gratuita e não pode receber documento")
    analise["engine"] = engine or "sem_llm"
    _regras_deterministicas(analise, proj)

    sugestao = analise["doc_id_sugerido"]
    ids_validos = {d["doc_id"] for d in docs}
    if sugestao and sugestao not in ids_validos:
        analise["inconsistencias"].append(
            f"doc_id sugerido '{sugestao}' fora do checklist")
        sugestao = None
    conf_ok = analise["confianca"] >= LIMIAR_AUTOVINCULO
    inconsistente = bool(analise["inconsistencias"])
    doc_efetivo = anexo.get("doc_id") or (sugestao if conf_ok else None)

    # Efeitos sobre o anexo + checklist do projeto
    if not anexo.get("doc_id") and sugestao and conf_ok and not inconsistente:
        client.update("processo_anexos", {"id": f"eq.{anexo_id}"},
                      {"doc_id": sugestao})
        anexo["doc_id"] = sugestao
        analise["vinculo_automatico"] = sugestao
    if doc_efetivo:
        status_doc = "em_andamento" if inconsistente else "pronto"
        origem = "anexo_processo_ia"
        processos._sync_doc_status(client, project_id, doc_efetivo,
                                   anexo["id"], status=status_doc,
                                   origem=origem)
    try:
        client.update("processo_anexos", {"id": f"eq.{anexo_id}"},
                      {"analise": analise})
    except Exception as exc:  # coluna pode faltar antes da migration 008
        log.warning("anexo_analise: não persisti 'analise' no anexo (%s)", exc)
    resumo = (
        f"Análise IA de '{anexo['nome_arquivo']}': "
        f"{analise['tipo_documento'] or metodo}"
        + (f" → {doc_efetivo}" if doc_efetivo else "")
        + (f" ({analise['confianca']:.0%})" if llm_json else "")
        + (f" — ⚠ {len(analise['inconsistencias'])} inconsistência(s)"
           if inconsistente else "")
    )
    processos._movimentar(
        client, processo_id, tipo="sistema", descricao=resumo,
        autor=autor,
        metadata={"analise_anexo": analise, "anexo_id": anexo_id},
    )
    return analise


def analisar_lote_anexos(
    client,
    processo_id: str,
    autor: Optional[str] = None,
    token: Optional[str] = None,
    forcar: bool = False,
) -> Dict[str, Any]:
    """Analisa em paralelo (`ThreadPoolExecutor(max_workers=4)`) todos os anexos
    pendentes de um processo (ou todos quando `forcar=True`) usando o roteador
    Frontier (`vision` / `extraction`)."""
    from concurrent.futures import ThreadPoolExecutor

    prows = client.select("processos", {"id": f"eq.{processo_id}", "select": "id"})
    if not prows:
        raise ValueError("Processo não encontrado.")
    rows = client.select(
        "processo_anexos",
        {"processo_id": f"eq.{processo_id}", "order": "created_at.asc"},
    )
    alvos = [
        r for r in rows
        if forcar or not (r.get("analise") or {}).get("analisado_em")
    ]

    def _run_one(anexo_row: Dict[str, Any]) -> Dict[str, Any]:
        aid = anexo_row["id"]
        try:
            res = analisar_anexo(client, processo_id, aid, autor=autor, token=token)
            return {"anexo_id": aid, "nome_arquivo": anexo_row.get("nome_arquivo"), "ok": True, "analise": res}
        except Exception as exc:
            return {"anexo_id": aid, "nome_arquivo": anexo_row.get("nome_arquivo"), "ok": False, "erro": str(exc)}

    if alvos:
        with ThreadPoolExecutor(max_workers=min(4, len(alvos))) as pool:
            resultados = list(pool.map(_run_one, alvos))
    else:
        resultados = []

    auto_vinc = sum(
        1 for r in resultados
        if r.get("ok") and (r.get("analise") or {}).get("vinculo_automatico")
    )
    com_inc = sum(
        1 for r in resultados
        if r.get("ok") and (r.get("analise") or {}).get("inconsistencias")
    )
    return {
        "processo_id": processo_id,
        "total_anexos": len(rows),
        "analisados_agora": len(alvos),
        "pulados_ja_analisados": len(rows) - len(alvos),
        "auto_vinculados": auto_vinc,
        "com_inconsistencia": com_inc,
        "resultados": resultados,
    }
