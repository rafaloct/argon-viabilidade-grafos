"""Oficina de Projetos — intake, classificação E1 e checklist documental.

Pipeline: proposta recebida -> classificação (setor/porte/município/editais)
-> checklist documental cruzado com o catálogo BASA. Single-tenant.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from src import checklist_documental

TIPOS_PROPOSTA = {
    "plano_negocios",
    "plano_trabalho",
    "plano_manejo",
    "plano_restauracao",
    "mvp",
    "proposta_basa",
    "outro",
}

STATUS_PROPOSTA = {
    "RECEBIDO",
    "CLASSIFICADO",
    "COLETANDO_DADOS",
    "EM_ANALISE",
    "DOCUMENTOS_PENDENTES",
    "PRONTO_PARA_PROTOCOLO",
    "SUBMETIDO",
    "SELECIONADO",
    "EM_EXECUCAO",
    "CONCLUIDO",
    "ARQUIVADO",
}

# CNAE -> setor macro (aproximacao para triagem; o motor legal.py refina)
_CNAE_RURAL_PREFIXOS = ("01", "02", "03")  # agro, pecuaria, pesca, extracao vegetal
_CNAE_EDUCACAO = ("85",)
_CNAE_CONSULTORIA = ("70", "71")

_EDITAIS = {
    "fno_basa": {
        "nome": "FNO/BASA (crédito reembolsável)",
        "requer_cnpj": True,
        "fundo_perdido": False,
        "regiao": "Norte (inclui TO)",
    },
    "amabio": {
        "nome": "AMABIO (fundo perdido bioeconomia Amazônia Legal)",
        "requer_cnpj": True,
        "fundo_perdido": True,
        "regiao": "Amazônia Legal (TO incluído)",
        "restricoes": [
            "constituição formal até 31/12/2025",
            "faturamento 2025 > R$100 mil ou >R$200 mil captados",
            "escopo sociobiodiversidade/bioeconomia",
        ],
    },
    "bndes_garagem": {
        "nome": "BNDES Garagem (aceleração + prêmios)",
        "requer_cnpj": False,
        "fundo_perdido": False,
        "regiao": "nacional",
    },
    "fapto": {
        "nome": "FAPTO / editais estaduais TO",
        "requer_cnpj": True,
        "fundo_perdido": "varia",
        "regiao": "Tocantins",
    },
    "pronampe": {
        "nome": "Pronampe (capital de giro ME/EPP)",
        "requer_cnpj": True,
        "fundo_perdido": False,
        "regiao": "nacional",
    },
    "finep_inovacred": {
        "nome": "FINEP Inovacred (P&D)",
        "requer_cnpj": True,
        "fundo_perdido": "parcial",
        "regiao": "nacional",
    },
}

_BIOECONOMIA_KW = (
    "bioeconomia", "sociobiodiversidade", "açai", "acai", "castanha",
    "borracha", "copaiba", "andiroba", "manejo florestal", "floresta",
    "agroextrativ", "bioativo",
)

_EDTECH_KW = (
    "edtech", "educação", "educacao", "curso", "tutor", "plataforma educacional",
    "e-learning", "ensino", "formação", "formacao",
)


def _norm(text: Any) -> str:
    return str(text or "").strip().lower()


def _detect_tipo(descricao: str, tipo_informado: Optional[str]) -> str:
    if tipo_informado in TIPOS_PROPOSTA:
        return tipo_informado
    d = _norm(descricao)
    if not d:
        return "outro"
    regras = [
        ("plano_manejo", ("manejo florestal", "plano de manejo", "pmfs")),
        ("plano_restauracao", ("restauração", "restauracao", "recomposição", "recuperação de área")),
        ("plano_trabalho", ("plano de trabalho", "cronograma", "metas e atividades")),
        ("mvp", ("mvp", "mínimo produto viável", "prova de conceito", "piloto")),
        ("proposta_basa", ("sumula", "proposta basa", "ficha proposta")),
        ("plano_negocios", ("plano de negócio", "plano de negocio", "business plan", "modelo de negócio")),
    ]
    for tipo, kws in regras:
        if any(k in d for k in kws):
            return tipo
    return "outro"


def _detect_setor(cnae: Optional[str], setor_informado: Optional[str]) -> str:
    if setor_informado:
        return str(setor_informado).strip().upper()
    digits = re.sub(r"\D", "", str(cnae or ""))
    if len(digits) >= 2:
        if digits[:2] in _CNAE_RURAL_PREFIXOS:
            return "RURAL"
        if digits[:2] in _CNAE_EDUCACAO:
            return "SERVICOS_EDUCACAO"
        if digits[:2] in _CNAE_CONSULTORIA:
            return "SERVICOS_CONSULTORIA"
    return "NAO_DEFINIDO"


def _detect_porte(receita_bruta: Any, porte_informado: Optional[str]) -> str:
    if porte_informado:
        return str(porte_informado).strip().upper()
    try:
        rb = float(receita_bruta)
    except (TypeError, ValueError):
        return "NAO_DEFINIDO"
    if rb <= 81_000:
        return "MEI"
    if rb <= 360_000:
        return "ME"
    if rb <= 4_800_000:
        return "EPP"
    if rb <= 90_000_000:
        return "MEDIO_I"
    if rb <= 300_000_000:
        return "MEDIO_II"
    return "GRANDE"


def classify_proposal(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Classificação E1 — determinística, sem rede.

    Recebe campos opcionais: tipo, descricao, cnpj_cpf, cnae, setor,
    municipio, uf, porte, receita_bruta_anual, constituição_year.
    Retorna classificação + editais candidatos com score + checklist documental.
    """
    descricao = payload.get("descricao") or payload.get("titulo") or ""
    tipo = _detect_tipo(descricao, payload.get("tipo"))
    setor = _detect_setor(payload.get("cnae"), payload.get("setor"))
    porte = _detect_porte(payload.get("receita_bruta_anual"), payload.get("porte"))
    uf = str(payload.get("uf") or "").strip().upper()[:2]
    municipio = payload.get("municipio")
    has_cnpj = bool(re.sub(r"\D", "", str(payload.get("cnpj_cpf") or "")) and
                    len(re.sub(r"\D", "", str(payload.get("cnpj_cpf") or ""))) == 14)
    d = _norm(descricao) + " " + _norm(payload.get("titulo"))

    editais: List[Dict[str, Any]] = []

    # FNO/BASA — crédito reembolsável, Norte/TO
    if uf in ("TO", "AC", "AP", "AM", "MA", "PA", "RO", "RR") or not uf:
        editais.append({**_EDITAIS["fno_basa"], "score": 70 if setor == "RURAL" else 50,
                        "motivo": "região Norte/FNO; refinar por porte e tipologia municipal"})

    # AMABIO — fundo perdido bioeconomia
    if any(k in d for k in _BIOECONOMIA_KW) and has_cnpj:
        editais.append({**_EDITAIS["amabio"], "score": 85,
                        "motivo": "escopo bioeconomia + CNPJ presente",
                        "alertas": list(_EDITAIS["amabio"]["restricoes"])})
    elif any(k in d for k in _BIOECONOMIA_KW):
        editais.append({**_EDITAIS["amabio"], "score": 40,
                        "motivo": "escopo bioeconomia mas sem CNPJ",
                        "alertas": ["exige CNPJ ativo + constituição até 31/12/2025"]})

    # BNDES Garagem — startup/edtech/impacto
    if any(k in d for k in _EDTECH_KW) or tipo == "mvp":
        editais.append({**_EDITAIS["bndes_garagem"], "score": 75,
                        "motivo": "perfil startup/tech — Módulo Criação não exige CNPJ"})

    # FAPTO — inovação no Tocantins
    if uf == "TO" or (municipio and uf == "TO"):
        editais.append({**_EDITAIS["fapto"], "score": 60,
                        "motivo": "projeto no Tocantins — verificar chamadas FAPTO abertas"})

    # Pronampe — ME/EPP capital de giro
    if porte in ("ME", "EPP") and has_cnpj:
        editais.append({**_EDITAIS["pronampe"], "score": 55,
                        "motivo": "ME/EPP com CNPJ — capital de giro"})

    # FINEP — P&D/CT&I
    if tipo in ("mvp", "plano_negocios") and any(
        k in d for k in ("inovação", "inovacao", "pesquisa", "p&d", "tecnologia")
    ):
        editais.append({**_EDITAIS["finep_inovacred"], "score": 50,
                        "motivo": "componente de P&D detectado"})

    # Linha de crédito dominante para checklist documental
    if setor == "RURAL":
        linha_checklist = "fno_basa"
    elif any(k in d for k in _EDTECH_KW):
        linha_checklist = "bndes"
    elif porte in ("ME", "EPP"):
        linha_checklist = "pronampe"
    else:
        linha_checklist = "fno_basa"

    checklist = checklist_documental.checklist_linha(linha_checklist)

    faltantes: List[str] = []
    if not municipio:
        faltantes.append("municipio")
    if not payload.get("cnae"):
        faltantes.append("cnae")
    if setor == "NAO_DEFINIDO":
        faltantes.append("setor_ou_cnae")
    if porte == "NAO_DEFINIDO":
        faltantes.append("porte_ou_receita_bruta")
    if not has_cnpj:
        faltantes.append("cnpj_ou_cpf")

    return {
        "tipo": tipo,
        "setor": setor,
        "porte": porte,
        "uf": uf or None,
        "municipio": municipio,
        "possui_cnpj": has_cnpj,
        "editais_candidatos": sorted(editais, key=lambda e: -e["score"]),
        "linha_checklist": linha_checklist,
        "checklist": checklist,
        "campos_faltantes_classificacao": faltantes,
    }


def build_proposal_documents(classificacao: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Gera os registros proposal_documents previstos para a proposta."""
    docs: List[Dict[str, Any]] = []
    linha = classificacao.get("linha_checklist") or "fno_basa"
    checklist = checklist_documental.checklist_linha(linha)
    for item in checklist.get("documentos", []):
        nome = item.get("doc") or item.get("documento") or item.get("nome") or str(item)
        docs.append({
            "doc_kind": f"checklist:{linha}:{str(nome)[:80]}",
            "status": "PENDENTE",
            "payload": {"origem": "checklist_documental", "linha": linha, "item": item},
        })
    return docs
