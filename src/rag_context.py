"""Contexto de projeto por telefone para o bot RAG (Camada B — UX-5).

Especificação: ``docs/vault/22_UX_REWORK_E_AGENTE_COMPANHEIRO.md`` §4 Camada B
— o bot WhatsApp consulta a plataforma pelo telefone do remetente e recebe um
resumo determinístico do projeto em coleta, para responder "em que pé estou"
sem inventar números (o motor segue a única autoridade numérica).

Vínculo telefone → projeto: ``mvps_inputs._respostas_coletadas._meta.phone``,
gravado pelo ``POST /projects/collect-response`` (retorno da coleta WhatsApp
via n8n — ver ``integrations/desenvolveto-whatsapp-inbound.n8n.json``).

LGPD: o contexto devolvido exclui deliberadamente CNPJ/CPF, razão social e
valores financeiros brutos — apenas identificadores de projeto, município,
setor/porte, fundo competente e pendências rotuladas (dados de negócio, não
pessoais), prontos para injeção textual no prompt do AnythingLLM.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from src import coach

RAG_CONTEXT_VERSION = "1.0.0"

_DIGITS_RE = re.compile(r"\D")


def normalizar_telefone(phone: str) -> str:
    """Extrai apenas os dígitos do telefone (formato gravado em ``_meta.phone``)."""
    return _DIGITS_RE.sub("", phone or "")


def _pendencia_titulo(node_id: str) -> str:
    tpl = coach.NODE_TEMPLATES.get(node_id)
    if tpl is not None:
        return tpl.titulo
    return node_id.replace("_", " ")


def pendencias_do_projeto(project: Dict[str, Any]) -> List[str]:
    """Títulos amigáveis dos nós-raiz ainda pendentes no projeto persistido."""
    missing = project.get("missing_human_nodes") or []
    titulos: List[str] = []
    for item in missing:
        node_id = item.get("node_id") if isinstance(item, dict) else str(item)
        if node_id:
            titulos.append(_pendencia_titulo(node_id))
    return titulos


def build_project_context(project: Dict[str, Any]) -> Dict[str, Any]:
    """Monta o bloco de contexto determinístico e livre de PII.

    Retorna dict com ``project_id``, ``contexto`` (texto único, pt-BR,
    <= ~400 caracteres, seguro para prepend no prompt do RAG), ``pendencias``
    (lista de títulos) e ``proximo_passo`` (primeira pendência ou instrução
    de revisão). Campos pessoais (``cnpj_cpf``, ``razao_social``) e valores
    monetários ficam fora por decisão deliberada de privacidade.
    """
    project_id = str(project.get("id") or "")
    partes: List[str] = []
    municipio = (project.get("municipio") or "").strip()
    uf = (project.get("uf") or "").strip()
    if municipio:
        partes.append(f"município {municipio}" + (f"-{uf}" if uf else ""))
    setor = (project.get("setor") or "").strip()
    if setor:
        partes.append(f"setor {setor}")
    porte = (project.get("porte_enquadrado") or "").strip()
    if porte:
        partes.append(f"porte {porte}")
    fundo = (project.get("fundo_competente") or "").strip()
    if fundo:
        partes.append(f"fundo competente {fundo}")

    titulos = pendencias_do_projeto(project)
    status = (project.get("status") or "").strip()
    resumo = ", ".join(partes) if partes else "projeto sem localização registrada"

    if titulos:
        faltam = "; ".join(titulos[:4])
        if len(titulos) > 4:
            faltam += f" e mais {len(titulos) - 4}"
        contexto = (
            f"O produtor tem um projeto em coleta ({resumo}, status {status or 'DRAFT'}). "
            f"Dados que ainda faltam para destravar a análise: {faltam}."
        )
        proximo = f"pedir {titulos[0]}"
    else:
        contexto = (
            f"O produtor tem um projeto com dados completos ({resumo}, "
            f"status {status or 'DRAFT'}). Próximo passo: revisão da equipe e despacho ao banco."
        )
        proximo = "revisão da equipe / despacho ao banco"

    return {
        "project_id": project_id,
        "contexto": contexto[:600],
        "pendencias": titulos,
        "proximo_passo": proximo,
        "municipio": municipio,
        "uf": uf,
        "status": status,
        "version": RAG_CONTEXT_VERSION,
    }


def params_busca_por_telefone(phone: str) -> Optional[Dict[str, str]]:
    """Parâmetros PostgREST para localizar o projeto mais recente do telefone.

    ``None`` quando o telefone não tem dígitos suficientes para busca segura
    (< 8 dígitos — evita casar qualquer projeto por sufixo ambíguo).
    """
    digits = normalizar_telefone(phone)
    if len(digits) < 8:
        return None
    return {
        "select": "id,municipio,uf,setor,porte_enquadrado,fundo_competente,status,missing_human_nodes",
        "order": "created_at.desc",
        "limit": "1",
        "mvps_inputs->_respostas_coletadas->_meta->>phone": f"eq.{digits}",
    }
