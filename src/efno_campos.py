"""Mapa campo-a-campo do portal e-FNO (BASA) + checklist de protocolo — FILA-EFNO-01.

O Banco da Amazônia não expõe API pública do e-FNO: a operação é assistida.
Este módulo decompõe o payload oficial (``documents.generate_efno_payload``)
em campos copiáveis — agrupados pelas abas/telas do portal — para o operador
colar valor a valor já formatado em pt-BR, e monta o checklist de protocolo
(pré-requisitos do dossiê, abas a preencher, anexos digitais e conferência
final antes do envio).
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from src import documento_fiscal

# Abas/telas do portal e-FNO na ordem de preenchimento — espelham os blocos
# do payload oficial para o operador navegar sem tradução mental.
ABAS_EFNO: List[str] = [
    "Identificação do Proponente",
    "Enquadramento FNO / BASA",
    "Discriminação de Usos e Inversões",
    "Fontes de Recursos",
    "Itens Financiáveis",
    "Quadro de Emprego",
    "Garantias",
    "Condições de Financiamento",
    "Cronograma Operacional",
    "Indicadores de Viabilidade",
    "Indicadores Bancários (Solvência)",
]

# (aba, bloco_do_payload, chave_no_bloco, rótulo_no_portal, formato, casas_decimais)
# formato: texto | documento | moeda | percentual | decimal | inteiro | booleano | lista
_CAMPOS_FIXOS: List[Tuple[str, str, Optional[str], str, str, Optional[int]]] = [
    ("Identificação do Proponente", "identificacao_proponente", "razao_social", "Razão Social / Nome do Proponente", "texto", None),
    ("Identificação do Proponente", "identificacao_proponente", "cnpj_ou_cpf", "CNPJ ou CPF do Proponente", "documento", None),
    ("Identificação do Proponente", "identificacao_proponente", "setor_economico", "Setor Econômico", "texto", None),
    ("Identificação do Proponente", "identificacao_proponente", "produto_principal", "Produto Principal", "texto", None),
    ("Identificação do Proponente", "identificacao_proponente", "capacidade_anual_kg", "Capacidade Instalada Anual (kg)", "decimal", 2),
    ("Identificação do Proponente", "identificacao_proponente", "possui_inovacao_pdi", "Possui Inovação / PD&I", "booleano", None),
    ("Identificação do Proponente", "identificacao_proponente", "vetor_estrategico_2045", "Vetor Estratégico Tocantins 2045", "texto", None),
    ("Identificação do Proponente", "cabecalho_sistema", "municipio_empreendimento", "Município do Empreendimento", "texto", None),
    ("Identificação do Proponente", "cabecalho_sistema", "uf_jurisdicao", "UF do Empreendimento", "texto", None),

    ("Enquadramento FNO / BASA", "enquadramento_fno_basa", "fundo_competente", "Fundo Constitucional Competente", "texto", None),
    ("Enquadramento FNO / BASA", "enquadramento_fno_basa", "instituicao_gestora", "Instituição Gestora", "texto", None),
    ("Enquadramento FNO / BASA", "enquadramento_fno_basa", "classificacao_porte", "Classificação de Porte (FNO)", "texto", None),
    ("Enquadramento FNO / BASA", "enquadramento_fno_basa", "classificacao_bndes", "Classificação de Porte (BNDES)", "texto", None),
    ("Enquadramento FNO / BASA", "enquadramento_fno_basa", "linha_operacional", "Linha Operacional", "texto", None),
    ("Enquadramento FNO / BASA", "enquadramento_fno_basa", "amparo_legal", "Amparo Legal", "texto", None),
    ("Enquadramento FNO / BASA", "enquadramento_fno_basa", "teto_financiamento_pct", "Teto de Financiamento (%)", "percentual", 2),
    ("Enquadramento FNO / BASA", "enquadramento_fno_basa", "garantias_admissiveis", "Garantias Admissíveis na Linha", "lista", None),

    ("Discriminação de Usos e Inversões", "discriminacao_usos_e_inversoes", "terreno_realizado_rs", "Terreno (R$)", "moeda", None),
    ("Discriminação de Usos e Inversões", "discriminacao_usos_e_inversoes", "obras_civis_rs", "Obras Civis (R$)", "moeda", None),
    ("Discriminação de Usos e Inversões", "discriminacao_usos_e_inversoes", "maquinas_equipamentos_rs", "Máquinas e Equipamentos (R$)", "moeda", None),
    ("Discriminação de Usos e Inversões", "discriminacao_usos_e_inversoes", "moveis_utensilios_rs", "Móveis e Utensílios (R$)", "moeda", None),
    ("Discriminação de Usos e Inversões", "discriminacao_usos_e_inversoes", "total_usos_investimento_rs", "Total de Usos / Investimento (R$)", "moeda", None),

    ("Fontes de Recursos", "discriminacao_fontes_recursos", "financiamento_fno_solicitado_rs", "Financiamento FNO Solicitado (R$)", "moeda", None),
    ("Fontes de Recursos", "discriminacao_fontes_recursos", "capital_proprio_contrapartida_rs", "Capital Próprio / Contrapartida (R$)", "moeda", None),
    ("Fontes de Recursos", "discriminacao_fontes_recursos", "recursos_terceiros_rs", "Recursos de Terceiros (R$)", "moeda", None),
    ("Fontes de Recursos", "discriminacao_fontes_recursos", "total_fontes_rs", "Total de Fontes (R$)", "moeda", None),

    ("Garantias", "garantias", None, "Garantias Oferecidas (descrição)", "lista", None),
    ("Garantias", "garantias_estruturadas_basa", "garantias_reais_totais_rs", "Garantias Reais Totais (R$)", "moeda", None),
    ("Garantias", "garantias_estruturadas_basa", "garantia_minima_exigida_130pct_rs", "Garantia Mínima Exigida (R$)", "moeda", None),
    ("Garantias", "garantias_estruturadas_basa", "indice_cobertura_garantias_pct", "Índice de Cobertura das Garantias (%)", "percentual", 2),
    ("Garantias", "garantias_estruturadas_basa", "piso_normativo_pct", "Piso Normativo de Cobertura (%)", "percentual", 2),
    ("Garantias", "garantias_estruturadas_basa", "atende_piso_130pct", "Atende ao Piso de Cobertura", "booleano", None),
    ("Garantias", "garantias_estruturadas_basa", "aval_complementar_recomendado_rs", "Aval Complementar Recomendado (R$)", "moeda", None),

    ("Condições de Financiamento", "condicoes_financiamento", "carencia_meses", "Carência (meses)", "inteiro", None),
    ("Condições de Financiamento", "condicoes_financiamento", "parcelas_giro_meses", "Parcelas do Giro (meses)", "inteiro", None),
    ("Condições de Financiamento", "condicoes_financiamento", "parcelas_fixo_meses", "Parcelas do Fixo (meses)", "inteiro", None),
    ("Condições de Financiamento", "condicoes_financiamento", "prazo_total_meses", "Prazo Total (meses)", "inteiro", None),
    ("Condições de Financiamento", "condicoes_financiamento", "taxa_mensal_equivalente", "Taxa Mensal Equivalente", "decimal", 6),
    ("Condições de Financiamento", "condicoes_financiamento", "juros_implantacao_total_rs", "Juros da Fase de Implantação (R$)", "moeda", None),

    ("Cronograma Operacional", "cronograma_operacional", "horizonte_anos", "Horizonte de Projeção (anos)", "inteiro", None),
    ("Cronograma Operacional", "cronograma_operacional", "curva_ocupacao_pct", "Curva de Ocupação da Capacidade (%)", "lista", None),
    ("Cronograma Operacional", "cronograma_operacional", "taxa_juros_anual_pct", "Taxa de Juros Anual (%)", "percentual", 2),
    ("Cronograma Operacional", "cronograma_operacional", "tma_desconto_pct", "TMA — Taxa de Desconto (%)", "percentual", 2),
    ("Cronograma Operacional", "cronograma_operacional", "carencia_meses", "Carência (meses)", "inteiro", None),

    ("Indicadores de Viabilidade", "indicadores_viabilidade_basa", "vpl_liquido_12aa_rs", "VPL Líquido (R$)", "moeda", None),
    ("Indicadores de Viabilidade", "indicadores_viabilidade_basa", "tir_anual_equivalente_pct", "TIR Anual Equivalente (%)", "percentual", 2),
    ("Indicadores de Viabilidade", "indicadores_viabilidade_basa", "payback_descontado_anos", "Payback Descontado (anos)", "decimal", 2),
    ("Indicadores de Viabilidade", "indicadores_viabilidade_basa", "vp_fluxos_descontados_rs", "VP dos Fluxos Descontados (R$)", "moeda", None),
    ("Indicadores de Viabilidade", "indicadores_viabilidade_basa", "peo_ano1_rs", "PEO Ano 1 (R$)", "moeda", None),
    ("Indicadores de Viabilidade", "indicadores_viabilidade_basa", "pef_ano2_rs", "PEF Ano 2 (R$)", "moeda", None),

    ("Indicadores Bancários (Solvência)", "indicadores_bancarios", "dscr_medio", "ICSD/DSCR Médio (x)", "decimal", 2),
    ("Indicadores Bancários (Solvência)", "indicadores_bancarios", "dscr_minimo_observado", "ICSD/DSCR Mínimo Observado (x)", "decimal", 2),
    ("Indicadores Bancários (Solvência)", "indicadores_bancarios", "piso_dscr_politica", "Piso de ICSD/DSCR da Política (x)", "decimal", 2),
    ("Indicadores Bancários (Solvência)", "indicadores_bancarios", "aprovado_politica", "Aprovado na Política de Solvência", "booleano", None),
]


def _fmt_moeda(v: Any) -> str:
    """Monetário pt-BR sem símbolo — formato que os campos numéricos do
    portal aceitam ao colar (milhar '.', decimal ',')."""
    try:
        num = float(v)
    except (TypeError, ValueError):
        return ""
    return f"{num:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _fmt_dec(v: Any, digits: int = 2) -> str:
    try:
        return f"{float(v):.{int(digits)}f}".replace(".", ",")
    except (TypeError, ValueError):
        return ""


def _fmt_int(v: Any) -> str:
    try:
        return str(int(round(float(v))))
    except (TypeError, ValueError):
        return ""


def _fmt_bool(v: Any) -> str:
    return "SIM" if bool(v) else "NÃO"


def _fmt_doc(v: Any) -> str:
    """Documento vai sem máscara — o portal aplica a dele. CNPJ mantém as letras."""
    return documento_fiscal.normalizar(v) or str(v or "")


def _fmt_lista(v: Any) -> str:
    if not isinstance(v, (list, tuple)):
        return str(v) if v not in (None, "") else ""
    return "; ".join(str(x) for x in v)


def _fmt_campo(valor: Any, formato: str, digits: Optional[int] = None) -> str:
    if valor is None:
        return ""
    if formato == "moeda":
        return _fmt_moeda(valor)
    if formato == "percentual":
        return _fmt_dec(valor, digits or 2)
    if formato == "decimal":
        return _fmt_dec(valor, digits or 2)
    if formato == "inteiro":
        return _fmt_int(valor)
    if formato == "booleano":
        return _fmt_bool(valor)
    if formato == "documento":
        return _fmt_doc(valor)
    if formato == "lista":
        return _fmt_lista(valor)
    return str(valor)


def _campo(aba: str, chave: str, rotulo: str, valor: str, formato: str) -> Dict[str, Any]:
    return {
        "aba": aba,
        "chave": chave,
        "rotulo": rotulo,
        "valor": valor,
        "formato": formato,
    }


def flatten_efno_campos(payload: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Decompõe o payload e-FNO em campos copiáveis, agrupados pelas abas do
    portal. Cada campo carrega ``valor`` já formatado em pt-BR pronto para
    colar e ``chave`` (caminho no payload) para rastreabilidade."""
    por_aba: Dict[str, List[Dict[str, Any]]] = {aba: [] for aba in ABAS_EFNO}

    for aba, bloco, chave, rotulo, formato, digits in _CAMPOS_FIXOS:
        dados = payload.get(bloco)
        bruto = dados if chave is None else (dados or {}).get(chave)
        chave_campo = bloco if chave is None else f"{bloco}.{chave}"
        por_aba[aba].append(_campo(
            aba, chave_campo, rotulo,
            _fmt_campo(bruto, formato, digits), formato,
        ))

    for i, it in enumerate(payload.get("itens_financiaveis") or [], 1):
        base = f"itens_financiaveis[{i - 1}]"
        aba = "Itens Financiáveis"
        por_aba[aba].append(_campo(aba, f"{base}.descricao", f"Item {i} — Descrição", str(it.get("descricao") or ""), "texto"))
        por_aba[aba].append(_campo(aba, f"{base}.categoria", f"Item {i} — Categoria", str(it.get("categoria") or ""), "texto"))
        por_aba[aba].append(_campo(aba, f"{base}.quantidade", f"Item {i} — Quantidade", _fmt_dec(it.get("quantidade"), 2), "decimal"))
        por_aba[aba].append(_campo(aba, f"{base}.valor_unitario", f"Item {i} — Valor Unitário (R$)", _fmt_moeda(it.get("valor_unitario")), "moeda"))
        por_aba[aba].append(_campo(aba, f"{base}.valor_total", f"Item {i} — Valor Total (R$)", _fmt_moeda(it.get("valor_total")), "moeda"))

    qe = payload.get("quadro_emprego") or {}
    for i, c in enumerate(qe.get("itens") or [], 1):
        base = f"quadro_emprego.itens[{i - 1}]"
        aba = "Quadro de Emprego"
        por_aba[aba].append(_campo(aba, f"{base}.funcao", f"Cargo {i} — Função", str(c.get("funcao") or ""), "texto"))
        por_aba[aba].append(_campo(aba, f"{base}.quantidade", f"Cargo {i} — Quantidade", _fmt_int(c.get("quantidade")), "inteiro"))
        por_aba[aba].append(_campo(aba, f"{base}.salario_mensal", f"Cargo {i} — Salário Mensal (R$)", _fmt_moeda(c.get("salario_mensal")), "moeda"))
        por_aba[aba].append(_campo(aba, f"{base}.tipo", f"Cargo {i} — Tipo (MOD/MOI)", str(c.get("tipo") or "MOD"), "texto"))
    totais = qe.get("totais") or {}
    por_aba["Quadro de Emprego"].append(_campo(
        "Quadro de Emprego", "quadro_emprego.totais.mod_anual",
        "Folha MOD Anual (R$)", _fmt_moeda(totais.get("mod_anual")), "moeda"))
    por_aba["Quadro de Emprego"].append(_campo(
        "Quadro de Emprego", "quadro_emprego.totais.moi_anual",
        "Folha MOI Anual (R$)", _fmt_moeda(totais.get("moi_anual")), "moeda"))

    campos: List[Dict[str, Any]] = []
    for aba in ABAS_EFNO:
        campos.extend(por_aba[aba])
    return campos


def _item(rotulo: str, status: str, detalhe: str = "") -> Dict[str, Any]:
    return {"rotulo": rotulo, "status": status, "detalhe": detalhe}


def build_checklist_efno(
    payload: Dict[str, Any],
    campos: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Checklist de protocolo e-FNO: pré-requisitos verificados pela
    plataforma (grupo 1), abas a preencher campo a campo (grupo 2), anexos
    digitais do dossiê (grupo 3) e conferência final no portal (grupo 4).

    ``apto_protocolo`` do resumo só olha o grupo 1 — itens automáticos que
    sustentam o protocolo; as etapas manuais ficam ``pendente`` por natureza.
    """
    campos = campos if campos is not None else flatten_efno_campos(payload)
    val = payload.get("validacao_cadastral") or {}
    ind_banc = payload.get("indicadores_bancarios") or {}
    fontes = payload.get("discriminacao_fontes_recursos") or {}
    garantias_est = payload.get("garantias_estruturadas_basa") or {}
    socio = payload.get("conformidade_socioambiental_basa") or {}
    bloqueios = (socio.get("conformidade_basa_2026") or {}).get("bloqueios") or []

    pre: List[Dict[str, Any]] = []
    pendencias_doc = list(val.get("pendencias") or [])
    pre.append(_item(
        "Documento do proponente (CNPJ/CPF) apto a protocolo",
        "ok" if val.get("apto_protocolo") else "pendente",
        "Documento validado — prossiga." if val.get("apto_protocolo")
        else " ".join(pendencias_doc) or "Documento ausente ou inválido.",
    ))
    pre.append(_item(
        "Invariante Usos == Fontes equilibrada",
        "ok" if fontes.get("invariante_equilibrada") else "pendente",
        "Usos e Fontes fecham com resíduo < R$ 0,01."
        if fontes.get("invariante_equilibrada")
        else "Usos e Fontes divergem — recalcule a avaliação antes do protocolo.",
    ))
    n_itens = len(payload.get("itens_financiaveis") or [])
    pre.append(_item(
        "Itens financiáveis discriminados (orçamento do CAPEX)",
        "ok" if n_itens else "pendente",
        f"{n_itens} item(ns) pronto(s) para a aba Itens Financiáveis."
        if n_itens else "Sem itens — detalhe o orçamento do CAPEX.",
    ))
    aprovado_pol = bool(ind_banc.get("aprovado_politica"))
    pre.append(_item(
        "Solvência — ICSD/DSCR dentro da política de crédito",
        "ok" if aprovado_pol else "atencao",
        f"DSCR mínimo {_fmt_dec(ind_banc.get('dscr_minimo_observado'), 2)}x vs. piso "
        f"{_fmt_dec(ind_banc.get('piso_dscr_politica'), 2)}x."
        + ("" if aprovado_pol else " Abaixo do piso — o comitê tende a exigir reestruturação."),
    ))
    atende_piso = bool(garantias_est.get("atende_piso_130pct"))
    pre.append(_item(
        "Cobertura de garantias vs. piso normativo",
        "ok" if atende_piso else "atencao",
        f"Cobertura {_fmt_dec(garantias_est.get('indice_cobertura_garantias_pct'), 2)}% vs. piso "
        f"{_fmt_dec(garantias_est.get('piso_normativo_pct'), 2)}%."
        + ("" if atende_piso else
           f" Hiato de R$ {_fmt_moeda(garantias_est.get('hiato_garantia_real_rs'))} — prever aval/fundo garantidor."),
    ))
    status_socio = {
        str(c.get("status")) for c in (socio.get("criterios") or []) if isinstance(c, dict)
    }
    if bloqueios:
        socio_status, socio_det = "pendente", " ".join(str(b) for b in bloqueios)
    elif status_socio & {"pendente", "nao_verificado"}:
        socio_status, socio_det = (
            "atencao",
            "Sem bloqueios automáticos, mas há critérios não verificados no "
            "pré-check — complete a autodeclaração socioambiental do projeto.",
        )
    else:
        socio_status, socio_det = "ok", "Sem bloqueios automáticos mapeados no pré-check."
    pre.append(_item(
        "Conformidade socioambiental (BASA Ambiental / CMN 4.327)",
        socio_status, socio_det,
    ))

    por_aba: Dict[str, int] = {}
    for c in campos:
        por_aba[c["aba"]] = por_aba.get(c["aba"], 0) + 1
    abas_itens = [
        _item(
            f"Aba \"{aba}\" — {n} campo(s)",
            "pendente",
            "Transcreva com os botões \"Copiar\" da aba e-FNO da plataforma — "
            "cada valor já sai formatado em pt-BR, pronto para colar.",
        )
        for aba, n in por_aba.items() if n
    ]

    anexos = [
        _item("Carta Consulta (PDF e HTML)", "ok", "Gerada — pasta 02_PROJETO do dossiê eletrônico."),
        _item("Projeto Definitivo (PDF)", "ok", "Gerado — 22 seções, capa e memória de cálculo."),
        _item("Planilha de Viabilidade (XLSX)", "ok", "Gerada — abas auditadas com fórmulas recalculadas."),
        _item("Payload e-FNO (JSON)", "ok", "Gerado — espelho estruturado deste preenchimento."),
        _item("Checklist de protocolo e-FNO (este documento)", "ok", "Guia de conferência — pasta 02_PROJETO."),
        _item(
            "Documentos do proponente por fase",
            "atencao",
            "Certidões, contratos e licenças não gerados pela plataforma — "
            "ver o _PENDENTES.txt de cada pasta do dossiê eletrônico.",
        ),
    ]

    confere = [
        _item(
            "Conferir total de Usos e de Fontes digitado no portal",
            "pendente",
            f"Deve fechar em R$ {_fmt_moeda(fontes.get('total_fontes_rs'))} — "
            "divergência indica campo colado no lugar errado.",
        ),
        _item(
            "Conferir o valor do financiamento FNO solicitado",
            "pendente",
            f"Deve ser R$ {_fmt_moeda(fontes.get('financiamento_fno_solicitado_rs'))}.",
        ),
        _item(
            "Salvar o número de protocolo gerado pelo portal",
            "pendente",
            "Anote e vincule ao processo na plataforma para acompanhar exigências.",
        ),
        _item(
            "Acompanhar exigências e validade dos anexos",
            "pendente",
            "Documentos ambientais do BASA Ambiental têm validade de 90 dias — "
            "responda diligências rápido para não expirar certidões.",
        ),
    ]

    grupos = [
        {"ordem": 1, "titulo": "1. Pré-requisitos do dossiê (verificados pela plataforma)", "itens": pre},
        {"ordem": 2, "titulo": "2. Preenchimento campo-a-campo no portal e-FNO", "itens": abas_itens},
        {"ordem": 3, "titulo": "3. Anexos digitais do dossiê", "itens": anexos},
        {"ordem": 4, "titulo": "4. Conferência e protocolo", "itens": confere},
    ]
    todos = [it for g in grupos for it in g["itens"]]
    return {
        "titulo": "Checklist de Protocolo e-FNO — Banco da Amazônia (BASA)",
        "portal": "e-FNO — Banco da Amazônia (BASA)",
        "gerado_em": datetime.now(timezone.utc).isoformat(),
        "grupos": grupos,
        "resumo": {
            "total": len(todos),
            "ok": sum(1 for it in todos if it["status"] == "ok"),
            "atencao": sum(1 for it in todos if it["status"] == "atencao"),
            "pendente": sum(1 for it in todos if it["status"] == "pendente"),
            "apto_protocolo": all(it["status"] != "pendente" for it in pre),
        },
    }


def render_checklist_efno_md(
    checklist: Dict[str, Any],
    payload: Optional[Dict[str, Any]] = None,
) -> str:
    """Markdown do checklist — membro ``02_PROJETO/Checklist_Protocolo_eFNO.md``
    do dossiê eletrônico (ZIP)."""
    resumo = checklist.get("resumo") or {}
    linhas = [
        "# CHECKLIST DE PROTOCOLO e-FNO — Banco da Amazônia (BASA)",
        "",
        "> Operação assistida: o BASA não disponibiliza API pública do e-FNO.",
        "> Preencha o portal campo a campo (botões \"Copiar\" na aba \"e-FNO\"",
        "> da plataforma) e suba os anexos digitais deste dossiê.",
        "",
    ]
    if payload:
        ident = payload.get("identificacao_proponente") or {}
        fontes = payload.get("discriminacao_fontes_recursos") or {}
        linhas += [
            f"**Proponente**: {ident.get('razao_social') or '—'}",
            f"**Município**: {(payload.get('cabecalho_sistema') or {}).get('municipio_empreendimento') or '—'}",
            f"**Financiamento FNO solicitado**: R$ {_fmt_moeda(fontes.get('financiamento_fno_solicitado_rs'))}",
            f"**Gerado em**: {checklist.get('gerado_em') or '—'}",
            "",
        ]
    linhas += [
        f"**Resumo**: {resumo.get('total', 0)} itens — {resumo.get('ok', 0)} ok, "
        f"{resumo.get('atencao', 0)} com atenção, {resumo.get('pendente', 0)} pendentes · "
        f"**Apto a protocolo**: {'SIM' if resumo.get('apto_protocolo') else 'NÃO — resolva os pré-requisitos pendentes'}",
        "",
    ]
    for g in checklist.get("grupos") or []:
        linhas.append(f"## {g.get('titulo')}")
        linhas.append("")
        for it in g.get("itens") or []:
            marca = "x" if it.get("status") == "ok" else " "
            sufixo = " — **(atenção)**" if it.get("status") == "atencao" else ""
            detalhe = f" — {it['detalhe']}" if it.get("detalhe") else ""
            linhas.append(f"- [{marca}] **{it.get('rotulo')}**{sufixo}{detalhe}")
        linhas.append("")
    linhas += [
        "---",
        "",
        "> Checklist gerado eletronicamente pela Plataforma Desenvolve TO",
        "> (Tocantins 2045). Instrumento de apoio ao protocolo — não",
        "> constitui aprovação de crédito nem garantia de contratação.",
    ]
    return "\n".join(linhas)


def build_mapa_campos(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Resposta dos endpoints ``.../export/e-fno/campos``: campos copiáveis
    agrupados por aba + checklist + validação cadastral (UXF-9)."""
    campos = flatten_efno_campos(payload)
    checklist = build_checklist_efno(payload, campos=campos)
    return {
        "versao_layout": (payload.get("cabecalho_sistema") or {}).get("versao_layout"),
        "gerado_em": payload.get("gerado_em"),
        "abas": ABAS_EFNO,
        "campos": campos,
        "checklist": checklist,
        "validacao_cadastral": payload.get("validacao_cadastral") or {},
    }
