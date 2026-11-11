"""Renderização dos documentos do projeto: Carta Consulta e Projeto Definitivo.

Gera HTML autocontido (CSS inline, PT-BR) e PDF simples via fpdf2 a partir do
dict retornado por ``FinancialViabilityDAG.evaluate()`` e dos inputs MVPS.
"""

from __future__ import annotations
import html
from typing import Any, Dict, List

from fpdf import FPDF

from src import regional_policies



_CSS = """
body { font-family: Arial, Helvetica, sans-serif; color: #1a1a1a; margin: 32px; font-size: 13px; }
h1 { font-size: 22px; margin-bottom: 4px; }
h2 { font-size: 16px; margin-top: 28px; border-bottom: 2px solid #14532d; padding-bottom: 4px; color: #14532d; }
.subtitle { color: #555; margin-bottom: 20px; }
table { border-collapse: collapse; width: 100%; margin: 10px 0 18px 0; }
th, td { border: 1px solid #cbd5e1; padding: 6px 8px; text-align: left; vertical-align: top; }
th { background: #eef2f0; }
td.num, th.num { text-align: right; font-variant-numeric: tabular-nums; }
.kpi { display: inline-block; border: 1px solid #cbd5e1; border-radius: 6px; padding: 10px 16px; margin: 4px 8px 4px 0; min-width: 150px; }
.kpi .label { font-size: 11px; color: #555; text-transform: uppercase; }
.kpi .value { font-size: 18px; font-weight: bold; color: #14532d; }
.alert { background: #fffbeb; border: 1px solid #f59e0b; padding: 8px 12px; border-radius: 6px; margin: 10px 0; }
footer { margin-top: 32px; font-size: 11px; color: #777; border-top: 1px solid #e2e8f0; padding-top: 8px; }
"""

_PROJECTION_ROWS = [
    ("rob_rs", "Receita Operacional Bruta (ROB)"),
    ("cpv_rs", "Custo dos Produtos Vendidos (CPV)"),
    ("lucro_liquido_rs", "Lucro Líquido"),
    ("saldo_caixa_livre_rs", "Saldo de Caixa Livre"),
    ("peo_rs", "PEO (R$)"),
    ("pef_rs", "PEF (R$)"),
    ("necessidade_giro_rs", "Necessidade de Giro (R$)"),
]


def _esc(value: Any) -> str:
    return html.escape("" if value is None else str(value))


def _brl(value: Any) -> str:
    try:
        num = float(value)
    except (TypeError, ValueError):
        return "—"
    return "R$ " + f"{num:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _pct(value: Any) -> str:
    try:
        return f"{float(value):.2f}%"
    except (TypeError, ValueError):
        return "—"


def _table(headers: List[str], rows: List[List[Any]], numeric_cols: set | None = None) -> str:
    numeric_cols = numeric_cols or set()
    head = "".join(
        f'<th class="{"num" if i in numeric_cols else ""}">{_esc(h)}</th>' for i, h in enumerate(headers)
    )
    body_rows = []
    for row in rows:
        cells = "".join(
            f'<td class="{"num" if i in numeric_cols else ""}">{cell if isinstance(cell, str) and cell.startswith("<") else _esc(cell)}</td>'
            for i, cell in enumerate(row)
        )
        body_rows.append(f"<tr>{cells}</tr>")
    return f"<table><thead><tr>{head}</tr></thead><tbody>{''.join(body_rows)}</tbody></table>"


def _money_table(pairs: List[tuple]) -> str:
    return _table(
        ["Item", "Valor (R$)"],
        [[label, _brl(value)] for label, value in pairs],
        numeric_cols={1},
    )


def _kpi_cards(items: List[tuple]) -> str:
    cards = "".join(
        f'<div class="kpi"><div class="label">{_esc(label)}</div><div class="value">{_esc(value)}</div></div>'
        for label, value in items
    )
    return f'<div style="margin: 12px 0;">{cards}</div>'


def _identificacao_html(inp: Any) -> str:
    return _table(
        ["Campo", "Valor"],
        [
            ["Razão Social", inp.razao_social],
            ["Município", inp.municipio],
            ["UF", inp.uf],
            ["Setor", inp.setor],
            ["Produto Principal", inp.produto_principal],
            ["Subproduto", inp.subproduto_nome],
            ["CNPJ/CPF", inp.cnpj_ou_cpf or "—"],
            ["Vetor Estratégico Tocantins 2045", inp.vetor_tocantins_2045_code],
        ],
    )


def _usos_e_fontes_html(result: Dict[str, Any]) -> str:
    uf = result.get("usos_e_fontes", {})
    return _money_table([
        ("Usos totais", uf.get("usos_total_rs")),
        ("Financiamento de fomento", uf.get("financiamento_fomento_rs")),
        ("Recursos de terceiros (giro)", uf.get("recursos_terceiros_giro_rs")),
        ("Recursos próprios (aporte)", uf.get("recursos_proprios_rs")),
        ("Fontes totais", uf.get("fontes_total_rs")),
    ])


def _financiamento_html(result: Dict[str, Any]) -> str:
    resumo = result.get("resumo_investimento", {})
    return _money_table([
        ("Investimento fixo total", resumo.get("inv_fixo_total_rs")),
        ("Investimento total do empreendimento", resumo.get("inv_total_empreendimento_rs")),
        ("Financiamento de fomento", resumo.get("financiamento_fomento_rs")),
        ("Carta Consulta (total a realizar)", resumo.get("carta_consulta_total_rs")),
    ])


def _enquadramento_html(result: Dict[str, Any]) -> str:
    enq = result.get("enquadramento_e_financiadores", {})
    info = _table(
        ["Item", "Valor"],
        [
            ["Porte / Enquadramento societário-tributário", enq.get("enquadramento_societario_tributario")],
            ["Fundo constitucional competente", enq.get("fundo_constitucional_competente")],
            ["Instituição gestora", enq.get("instituicao_gestora_regional")],
            ["Classificação BNDES", enq.get("classificacao_bndes")],
        ],
    )
    linhas = enq.get("linhas_elegiveis", []) or []
    tabela = _table(
        ["Linha de financiamento", "Amparo legal", "Teto financiável", "Garantias aceitas"],
        [
            [
                linha.get("linha"),
                linha.get("amparo_legal"),
                _pct(linha.get("teto_financiavel_pct")),
                ", ".join(linha.get("garantias_aceitas", []) or []),
            ]
            for linha in linhas
        ],
    )
    alerta = enq.get("alerta_jurisdicao_planilha")
    alerta_html = f'<div class="alert">{_esc(alerta)}</div>' if alerta else ""
    return info + tabela + alerta_html


def _kpis_html(result: Dict[str, Any]) -> str:
    ind = result.get("indicadores_viabilidade", {})
    return _kpi_cards([
        ("VPL Líquido (12% a.a.)", _brl(ind.get("vpl_liquido_12aa_rs"))),
        ("TIR (6 anos)", _pct(ind.get("tir_interna_6_anos_pct"))),
        ("Payback descontado", f"{ind.get('payback_descontado_anos', '—')} anos"),
        ("VP dos fluxos descontados", _brl(ind.get("vp_fluxos_descontados_rs"))),
    ])


def _projecao_html(result: Dict[str, Any]) -> str:
    proj = result.get("projecao_anual", {})
    n_years = max((len(v) for v in proj.values() if isinstance(v, list)), default=0)
    headers = ["Indicador"] + [f"Ano {t + 1}" for t in range(n_years)]
    rows = []
    for key, label in _PROJECTION_ROWS:
        valores = proj.get(key, []) or []
        rows.append([label] + [_brl(v) for v in valores])
    return _table(headers, rows, numeric_cols=set(range(1, n_years + 1)))


def _auditoria_html(result: Dict[str, Any]) -> str:
    aud = result.get("auditoria_grafo", {})
    return _table(
        ["Item", "Valor"],
        [
            ["Modo corrigido (bugs da planilha legada)", "Sim" if aud.get("modo_corrigido") else "Não"],
            ["Nós calculados no DAG", aud.get("nos_calculados")],
            ["Arestas ativas", aud.get("arestas_ativas")],
        ],
    )


def _page(title: str, inp: Any, body_sections: List[str], subtitle: str) -> str:
    sections = "\n".join(body_sections)
    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<title>{_esc(title)}</title>
<style>{_CSS}</style>
</head>
<body>
<h1>{_esc(title)}</h1>
<div class="subtitle">{_esc(subtitle)}</div>
{sections}
<footer>Plataforma Desenvolve TO — Tocantins 2045 · Motor Argon Viability Graph</footer>
</body>
</html>"""


def _politica_regional_html(inp: Any, result: Dict[str, Any]) -> str:
    pol = regional_policies.evaluate_regional_policy_benefits(inp, result)
    score_info = pol.get("score_tocantins_2045", {})
    fno_info = pol.get("diretrizes_fno_basa", {})
    est_info = pol.get("incentivos_estaduais_to", {})
    tabela = _table(
        ["Dimensão da Política Regional", "Diagnóstico e Benefício Aplicável"],
        [
            ["Tipologia PNDR (Decreto nº 9.810/2019)", f"{pol.get('tipologia_pndr')} ({pol.get('microrregiao')})"],
            ["Prioridade Legal FNO (Art. 159 CF/88)", fno_info.get("prioridade_legal_art159")],
            ["Teto Financiável de Itens Fixos", f"{fno_info.get('teto_financiamento_fixos_pct')}% (Giro Associado: até {fno_info.get('teto_giro_associado_pct')}%)"],
            ["Bônus de Adimplência FNO", f"Taxa cai de {fno_info.get('taxa_nominal_anual_pct')}% para {fno_info.get('taxa_com_bonus_adimplencia_pct')}% a.a."],
            ["Incentivos Fiscais Estaduais (TO)", f"{', '.join(est_info.get('programas_elegiveis', []))} (ICMS efetivo ~{est_info.get('aliquota_efetiva_com_prosperar_pct')}%)"],
            ["Score de Impacto Tocantins 2045", f"{score_info.get('score_total')}/100 — {score_info.get('classificacao')}"],
        ]
    )
    parecer = f'<div class="alert" style="background: #f0fdf4; border-color: #22c55e; color: #14532d;"><strong>Parecer Socioeconômico Oficial:</strong><br/>{_esc(pol.get("parecer_socioeconomico_formal"))}</div>'
    return tabela + parecer


def _shared_sections(result: Dict[str, Any], inp: Any) -> List[str]:
    return [
        "<h2>Identificação do Empreendimento</h2>" + _identificacao_html(inp),
        "<h2>Usos e Fontes</h2>" + _usos_e_fontes_html(result),
        "<h2>Quadro de Financiamento</h2>" + _financiamento_html(result),
        "<h2>Enquadramento Legal e Linhas de Fomento</h2>" + _enquadramento_html(result),
        "<h2>Políticas de Desenvolvimento Regional &amp; Incentivos Fiscais</h2>" + _politica_regional_html(inp, result),
        "<h2>Indicadores de Viabilidade (KPIs)</h2>" + _kpis_html(result),
    ]



def render_carta_consulta(result: Dict[str, Any], inp: Any) -> str:
    """HTML autocontido da Carta Consulta (resumo de viabilidade + fomento)."""
    return _page(
        "Carta Consulta — Projeto de Investimento",
        inp,
        _shared_sections(result, inp),
        f"{inp.razao_social} · {inp.municipio}/{inp.uf}",
    )


def render_projeto_definitivo(result: Dict[str, Any], inp: Any) -> str:
    """HTML autocontido do Projeto Definitivo (carta consulta + projeção + auditoria)."""
    sections = _shared_sections(result, inp) + [
        "<h2>Projeção Anual (6 anos)</h2>" + _projecao_html(result),
        "<h2>Auditoria do Grafo</h2>" + _auditoria_html(result),
    ]
    return _page(
        "Projeto Definitivo — Análise de Viabilidade Econômico-Financeira",
        inp,
        sections,
        f"{inp.razao_social} · {inp.municipio}/{inp.uf}",
    )


# ------------------------------------------------------------------------------
# PDF (fpdf2 — fontes core latin-1)
# ------------------------------------------------------------------------------

def _latin1(text: Any) -> str:
    return str(text).encode("latin-1", "replace").decode("latin-1")


def _num(value: Any) -> str:
    try:
        return f"{float(value):,.2f}"
    except (TypeError, ValueError):
        return "-"


def _pdf_lines(result: Dict[str, Any], inp: Any, definitivo: bool) -> List[str]:
    ind = result.get("indicadores_viabilidade", {})
    enq = result.get("enquadramento_e_financiadores", {})
    lines: List[str] = []
    lines.append("== IDENTIFICACAO ==")
    lines.append(f"Razao social: {inp.razao_social}")
    lines.append(f"Municipio/UF: {inp.municipio}/{inp.uf} | Setor: {inp.setor}")
    lines.append(f"Produto: {inp.produto_principal} | Subproduto: {inp.subproduto_nome}")
    lines.append(f"CNPJ/CPF: {inp.cnpj_ou_cpf or '-'}")
    lines.append(f"Vetor estrategico: {inp.vetor_tocantins_2045_code}")
    lines.append("")
    lines.append("== USOS E FONTES ==")
    uf = result.get("usos_e_fontes", {})
    for label, key in [
        ("Usos totais", "usos_total_rs"),
        ("Financiamento de fomento", "financiamento_fomento_rs"),
        ("Recursos de terceiros (giro)", "recursos_terceiros_giro_rs"),
        ("Recursos proprios (aporte)", "recursos_proprios_rs"),
        ("Fontes totais", "fontes_total_rs"),
    ]:
        lines.append(f"{label}: R$ {_num(uf.get(key))}")
    lines.append("")
    lines.append("== QUADRO DE FINANCIAMENTO ==")
    resumo = result.get("resumo_investimento", {})
    for label, key in [
        ("Investimento fixo total", "inv_fixo_total_rs"),
        ("Investimento total do empreendimento", "inv_total_empreendimento_rs"),
        ("Financiamento de fomento", "financiamento_fomento_rs"),
        ("Carta Consulta (total a realizar)", "carta_consulta_total_rs"),
    ]:
        lines.append(f"{label}: R$ {_num(resumo.get(key))}")
    lines.append("")
    lines.append("== ENQUADRAMENTO E LINHAS DE FOMENTO ==")
    lines.append(f"Porte: {enq.get('enquadramento_societario_tributario')}")
    lines.append(f"Fundo constitucional: {enq.get('fundo_constitucional_competente')}")
    lines.append(f"Instituicao gestora: {enq.get('instituicao_gestora_regional')}")
    lines.append(f"Classificacao BNDES: {enq.get('classificacao_bndes')}")
    for linha in enq.get("linhas_elegiveis", []) or []:
        lines.append(
            f"- {linha.get('linha')} | teto {_num(linha.get('teto_financiavel_pct'))}% | "
            f"{linha.get('amparo_legal')}"
        )
    if enq.get("alerta_jurisdicao_planilha"):
        lines.append(f"Alerta: {enq.get('alerta_jurisdicao_planilha')}")
    lines.append("")
    lines.append("== INDICADORES DE VIABILIDADE (KPIs) ==")
    lines.append(f"VPL Liquido (12% a.a.): R$ {_num(ind.get('vpl_liquido_12aa_rs'))}")
    lines.append(f"TIR (6 anos): {_num(ind.get('tir_interna_6_anos_pct'))}%")
    lines.append(f"Payback descontado: {_num(ind.get('payback_descontado_anos'))} anos")
    lines.append(f"VP dos fluxos descontados: R$ {_num(ind.get('vp_fluxos_descontados_rs'))}")
    if definitivo:
        lines.append("")
        lines.append("== PROJECAO ANUAL ==")
        proj = result.get("projecao_anual", {})
        n_years = max((len(v) for v in proj.values() if isinstance(v, list)), default=0)
        lines.append("Ano:            " + " | ".join(f"{t + 1:>12}" for t in range(n_years)))
        for key, label in _PROJECTION_ROWS:
            valores = proj.get(key, []) or []
            lines.append(
                f"{label[:14]:<14} " + " | ".join(f"{_num(v):>12}" for v in valores)
            )
        lines.append("")
        lines.append("== AUDITORIA DO GRAFO ==")
        aud = result.get("auditoria_grafo", {})
        lines.append(f"Modo corrigido: {'Sim' if aud.get('modo_corrigido') else 'Nao'}")
        lines.append(f"Nos calculados: {_num(aud.get('nos_calculados'))}")
        lines.append(f"Arestas ativas: {_num(aud.get('arestas_ativas'))}")
    return lines


def render_pdf(result: Dict[str, Any], inp: Any, definitivo: bool = False) -> bytes:
    """PDF simples (texto corrido + tabelas em linhas) do documento."""
    pdf = FPDF()
    pdf.set_auto_page_break(True, margin=15)
    pdf.add_page()
    title = (
        "Projeto Definitivo - Analise de Viabilidade" if definitivo else "Carta Consulta - Projeto de Investimento"
    )
    pdf.set_font("helvetica", "B", 14)
    pdf.multi_cell(0, 8, _latin1(f"{title} - {inp.razao_social}"), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("helvetica", "", 9)
    pdf.multi_cell(
        0, 5,
        _latin1(f"{inp.municipio}/{inp.uf} - {inp.setor} - Vetor {inp.vetor_tocantins_2045_code}"),
        new_x="LMARGIN", new_y="NEXT",
    )
    pdf.ln(3)
    for line in _pdf_lines(result, inp, definitivo):
        if line.startswith("=="):
            pdf.set_font("helvetica", "B", 11)
            pdf.multi_cell(0, 6, _latin1(line.replace("==", "").strip()), new_x="LMARGIN", new_y="NEXT")
        elif line.startswith("- "):
            pdf.set_font("helvetica", "", 8)
            pdf.multi_cell(0, 4, _latin1(line), new_x="LMARGIN", new_y="NEXT")
        else:
            pdf.set_font("helvetica", "", 9)
            pdf.multi_cell(0, 5, _latin1(line) if line else " ", new_x="LMARGIN", new_y="NEXT")
    return bytes(pdf.output())


def generate_efno_payload(result: Dict[str, Any], inp: Any) -> Dict[str, Any]:
    """
    Gera o espelho estruturado para protocolo e preenchimento digital no
    portal e-FNO do Banco da Amazônia (BASA) (Milestone M14).
    """
    enq = result.get("enquadramento_e_financiadores", {})
    ind = result.get("indicadores_viabilidade", {})
    uf = result.get("usos_e_fontes", {})
    usos_total = uf.get("usos_total_rs", 0.0)
    fin_fomento = uf.get("financiamento_fomento_rs", 0.0)
    rec_proprios = uf.get("recursos_proprios_rs", 0.0)
    rec_terceiros = uf.get("recursos_terceiros_giro_rs", 0.0)
    fontes_total = uf.get("fontes_total_rs", 0.0)
    proj = result.get("projecao_anual", {})

    linhas = enq.get("linhas_elegiveis", [])
    fno_info = next(
        (l for l in linhas if "FNO" in l.get("linha", "")),
        linhas[0] if linhas else {},
    )

    return {
        "cabecalho_sistema": {
            "plataforma_emissora": "Desenvolve TO — Argon Viabilidade",
            "padrao_integracao": "e-FNO Digital BASA / CMN 4.889 / MCR-10",
            "versao_layout": "2026.2",
            "uf_jurisdicao": inp.uf,
            "municipio_empreendimento": inp.municipio,
        },
        "identificacao_proponente": {
            "razao_social": inp.razao_social,
            "cnpj_ou_cpf": inp.cnpj_ou_cpf or "Nao informado",
            "setor_economico": inp.setor,
            "produto_principal": inp.produto_principal,
            "capacidade_anual_kg": inp.capacidade_instalada_anual_kg,
            "vetor_estrategico_2045": inp.vetor_tocantins_2045_code,
            "possui_inovacao_pdi": inp.possui_inovacao_pdi,
        },
        "enquadramento_fno_basa": {
            "fundo_competente": enq.get("fundo_constitucional_competente", "FNO"),
            "instituicao_gestora": enq.get("instituicao_gestora_regional", "Banco da Amazônia (BASA)"),
            "classificacao_porte": enq.get("enquadramento_societario_tributario", "EPP"),
            "classificacao_bndes": enq.get("classificacao_bndes", "Pequena Empresa"),
            "linha_operacional": fno_info.get("linha", "FNO Empresarial / Industrial"),
            "amparo_legal": fno_info.get("amparo_legal", "Lei nº 7.827/1989"),
            "teto_financiamento_pct": fno_info.get("teto_financiavel_pct", 100.0),
            "garantias_admissiveis": fno_info.get("garantias_aceitas", []),
        },
        "discriminacao_usos_e_inversoes": {
            "terreno_realizado_rs": getattr(inp, "terreno_realizado_rs", 0.0),
            "obras_civis_rs": getattr(inp, "obras_civis_total_rs", 0.0),
            "maquinas_equipamentos_rs": getattr(inp, "maquinas_equipamentos_total_rs", 0.0),
            "moveis_utensilios_rs": getattr(inp, "moveis_utensilios_total_rs", 0.0),
            "total_usos_investimento_rs": usos_total,
        },
        "discriminacao_fontes_recursos": {
            "financiamento_fno_solicitado_rs": fin_fomento,
            "capital_proprio_contrapartida_rs": rec_proprios,
            "recursos_terceiros_rs": rec_terceiros,
            "total_fontes_rs": fontes_total,
            "invariante_equilibrada": abs(usos_total - fontes_total) < 0.01,
        },
        "indicadores_viabilidade_basa": {
            "vpl_liquido_12aa_rs": ind.get("vpl_liquido_12aa_rs", 0.0),
            "tir_anual_equivalente_pct": ind.get("tir_interna_6_anos_pct", 0.0),
            "payback_descontado_anos": ind.get("payback_descontado_anos", 0.0),
            "vp_fluxos_descontados_rs": ind.get("vp_fluxos_descontados_rs", 0.0),
            "peo_ano1_rs": (proj.get("peo_rs") or [0.0])[0],
            "pef_ano2_rs": (proj.get("pef_rs") or [0.0, 0.0])[1] if len(proj.get("pef_rs", [])) > 1 else 0.0,
        },
        "cronograma_operacional": {
            "horizonte_anos": len(inp.curva_ocupacao_capacidade),
            "curva_ocupacao_pct": [round(c * 100, 1) for c in inp.curva_ocupacao_capacidade],
            "taxa_juros_anual_pct": round(inp.taxa_juros_anual_pos_carencia * 100, 2),
            "tma_desconto_pct": round(inp.tma_desconto_anual * 100, 2),
            "carencia_meses": 12,
        },
        "parecer_politica_regional": regional_policies.evaluate_regional_policy_benefits(inp, result),
    }


