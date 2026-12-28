"""Capa "Como usar este documento no banco" — UX-8 (pilar P5 do rework de UX).

Especificação: ``docs/vault/22_UX_REWORK_E_AGENTE_COMPANHEIRO.md`` §3 P5 —
toda exportação bancária da plataforma (HTML, PDF e XLSX) abre com uma folha
de orientação em linguagem simples, no padrão do WIC Online Application
Toolkit (USDA FNA): o que o documento é, para onde levar, o que levar junto,
os números que o proponente precisa saber de cor e o que acontece depois do
protocolo.

Builder único e determinístico — os três renderizadores (``documents.py``
HTML/PDF e ``export_xlsx.py``) consomem o mesmo payload, garantindo paridade
de conteúdo entre os formatos.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

GUIA_BANCO_TITULO = "Como usar este documento no banco"

_INSTITUICOES_GESTORAS = {
    "FNO": "Banco da Amazônia S.A.",
    "FCO": "Banco do Brasil S.A.",
    "FNE": "Banco do Nordeste do Brasil S.A.",
}


def _fmt_rs(value: Any) -> str:
    try:
        return f"R$ {float(value):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    except (TypeError, ValueError):
        return "—"


def _fmt_pct(value: Any) -> str:
    try:
        return f"{float(value):,.2f}%".replace(",", "X").replace(".", ",").replace("X", ".")
    except (TypeError, ValueError):
        return "—"


def _instituicao(result: Dict[str, Any], inp: Any) -> str:
    """Instituição a quem o documento é apresentado (mesma regra da capa)."""
    capa = result.get("capa_documento", {}) or {}
    programa = str(
        capa.get("programa_fomento")
        or getattr(inp, "programa_fomento", "")
        or ""
    ).strip().upper()
    if programa in _INSTITUICOES_GESTORAS:
        return _INSTITUICOES_GESTORAS[programa]
    gestora = (result.get("enquadramento_e_financiadores") or {}).get(
        "instituicao_gestora_regional"
    )
    return gestora or "Instituição Financeira"


_MASCULINOS = ("Projeto Definitivo", "documento")


def build_guia_banco(
    result: Dict[str, Any], inp: Any, doc_kind: str = "documento"
) -> Dict[str, Any]:
    """Payload determinístico da capa "como usar no banco".

    ``doc_kind`` nomeia o artefato na linguagem do proponente:
    "Carta Consulta", "Projeto Definitivo" ou "planilha".
    """
    municipio = getattr(inp, "municipio", "") or "seu município"
    uf = getattr(inp, "uf", "") or "UF"
    instituicao = _instituicao(result, inp)

    ind = result.get("indicadores_viabilidade") or {}
    resumo = result.get("resumo_investimento") or {}
    uf_blk = result.get("usos_e_fontes") or {}
    politica = (result.get("solvencia_bancaria") or {}).get("politica") or {}

    financiamento = uf_blk.get("financiamento_fomento_rs") or resumo.get(
        "financiamento_fomento_rs"
    )
    # P0: investimento total = Usos totais; contrapartida = próprios +
    # terceiros. O cálculo antigo (inv_total - financiamento) excluía os
    # recursos de terceiros do rótulo "sua parte + terceiros".
    investimento = uf_blk.get("usos_total_rs") or resumo.get(
        "inv_total_empreendimento_rs"
    )
    contrapartida = (uf_blk.get("recursos_proprios_rs") or 0) + (
        uf_blk.get("recursos_terceiros_giro_rs") or 0
    ) or None
    if contrapartida is None:
        try:
            if financiamento is not None and investimento is not None:
                contrapartida = float(investimento) - float(financiamento)
        except (TypeError, ValueError):
            contrapartida = None

    numeros: List[Tuple[str, str]] = [
        ("Financiamento solicitado", _fmt_rs(financiamento)),
        ("Investimento total do projeto", _fmt_rs(investimento)),
        ("Contrapartida (sua parte + terceiros)", _fmt_rs(contrapartida)),
        ("Dinheiro que sobra (VPL)", _fmt_rs(ind.get("vpl_liquido_12aa_rs"))),
        ("Rentabilidade (TIR)", _fmt_pct(ind.get("tir_interna_6_anos_pct"))),
    ]
    dscr_min = politica.get("dscr_minimo_observado")
    if dscr_min is not None:
        try:
            numeros.append(
                ("Folga de caixa p/ o banco (ICSD mínimo)", f"{float(dscr_min):,.2f}x".replace(",", "X").replace(".", ",").replace("X", "."))
            )
        except (TypeError, ValueError):
            pass

    passos: List[Tuple[str, str]] = [
        (
            "O que é este documento",
            f"É {'o' if doc_kind in _MASCULINOS else 'a'} {doc_kind} do seu projeto: a engenharia financeira completa "
            "que o banco usa para avaliar se o empreendimento se paga e se a "
            "parcela cabe no caixa. Todos os valores são calculados de forma "
            "auditável a partir dos dados declarados e, onde nada foi informado, "
            "das premissas do modelo, listadas no documento.",
        ),
        (
            "Para onde levar",
            f"Apresente na agência do {instituicao} mais próxima de "
            f"{municipio}/{uf} — é a instituição gestora do fundo que financia "
            "o seu projeto. Pode levar impresso ou em PDF/planilha.",
        ),
        (
            "O que levar junto",
            "Documentos pessoais (RG, CPF e comprovante de residência) e da "
            "empresa (cartão CNPJ, contrato social ou certidão da Junta). "
            "A seção 'Documentação Obrigatória para Protocolo' deste dossiê "
            "lista por fase o que o banco exige — antecipe o que estiver "
            "marcado como bloqueante.",
        ),
        (
            "O que acontece depois",
            "O gestor confere os números e a documentação, pode pedir ajustes "
            "ou documentos complementares, e só então a proposta vai à análise "
            "de crédito. Se aprovada, vem a contratação (CCB) e a liberação "
            "dos recursos por etapa do investimento.",
        ),
    ]

    aviso = (
        "Este documento é instrumento de apresentação e análise preliminar — "
        "não constitui aprovação de crédito nem garantia de contratação. "
        "A decisão final é do agente financeiro."
    )

    return {
        "titulo": GUIA_BANCO_TITULO,
        "doc_kind": doc_kind,
        "instituicao": instituicao,
        "municipio": municipio,
        "uf": uf,
        "passos": passos,
        "numeros": numeros,
        "aviso": aviso,
    }


def guia_banco_linhas(guia: Dict[str, Any]) -> List[str]:
    """Versão em linhas de texto — usada pelo pipeline PDF e por membro
    textual do dossiê. Números saem no padrão ``Rótulo: valor``."""
    linhas: List[str] = []
    for titulo, texto in guia.get("passos") or []:
        linhas.append(f"{titulo}:")
        linhas.append(texto)
        linhas.append("")
    linhas.append("Conheça seus números (o que o gestor vai perguntar):")
    for rotulo, valor in guia.get("numeros") or []:
        linhas.append(f"  {rotulo}: {valor}")
    linhas.append("")
    linhas.append(str(guia.get("aviso") or ""))
    return linhas
