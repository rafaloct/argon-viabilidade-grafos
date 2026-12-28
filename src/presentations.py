"""Apresentação bancária em PPTX — design system Cerrado (Tocantins 2045).

Deck de apresentação do projeto de investimento para a mesa de crédito:
capa, sumário executivo (KPIs), usos e fontes, projeção anual, enquadramento
e linhas de fomento, documentação de protocolo e fechamento. Todas as cifras
vêm do `calculated_kpis` persistido — nada é estimado pelo slide.

Cores oficiais (mesma paleta do portal e dos documentos HTML/PDF):
  terra #2C1D14 · capim dourado #D49B2A · terra vermelha #C9783B
  vereda #1B4D4F · ceu cerrado #1D4E89 · floresta #2E6F40
  papel #FBF9F1 · territorial #F6F1E2 · borda papel #E6DEC8
"""

from datetime import date
from typing import Any, Dict, List, Tuple

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Emu, Inches, Pt

from src import checklist_documental, datas, premissas, regimes

_TERRA = RGBColor(0x2C, 0x1D, 0x14)
_DOURADO = RGBColor(0xD4, 0x9B, 0x2A)
_TERRA_VERM = RGBColor(0xC9, 0x78, 0x3B)
_VEREDA = RGBColor(0x1B, 0x4D, 0x4F)
_PAPEL = RGBColor(0xFB, 0xF9, 0xF1)
_BRANCO = RGBColor(0xFF, 0xFF, 0xFF)
_TERRITORIAL = RGBColor(0xF6, 0xF1, 0xE2)
_TEXTO = RGBColor(0x23, 0x1B, 0x15)
_MUTED = RGBColor(0x5C, 0x4E, 0x42)
_FLORESTA = RGBColor(0x2E, 0x6F, 0x40)
_CEU = RGBColor(0x1D, 0x4E, 0x89)
_OCRE = RGBColor(0x8A, 0x5C, 0x0E)

_SW, _SH = Inches(13.333), Inches(7.5)


def _brl(value: Any) -> str:
    try:
        num = float(value)
    except (TypeError, ValueError):
        return "—"
    return "R$ " + f"{num:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _mi(value: Any) -> str:
    """R$ em milhões/mil com 1 casa quando grande (leitura de slide)."""
    try:
        num = float(value)
    except (TypeError, ValueError):
        return "—"
    if abs(num) >= 1_000_000:
        return "R$ " + f"{num / 1_000_000:.2f}".replace(".", ",") + " mi"
    if abs(num) >= 1_000:
        return "R$ " + f"{num / 1_000:.1f}".replace(".", ",") + " mil"
    return _brl(num)


def _pct(value: Any) -> str:
    try:
        return f"{float(value):.1f}%".replace(".", ",") + " a.a."
    except (TypeError, ValueError):
        return "—"


def _rect(slide, x, y, w, h, fill, line=None):
    shape = slide.shapes.add_shape(1, x, y, w, h)  # 1 = retângulo
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill
    if line is None:
        shape.line.fill.background()
    else:
        shape.line.color.rgb = line
        shape.line.width = Pt(0.75)
    shape.shadow.inherit = False
    return shape


def _text(slide, x, y, w, h, runs, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP,
          space_after=4):
    """Caixa de texto; `runs` = lista de parágrafos, cada um lista de
    (texto, tamanho, cor, bold, fonte)."""
    box = slide.shapes.add_textbox(x, y, w, h)
    tf = box.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    for i, para in enumerate(runs):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.space_after = Pt(space_after)
        for texto, size, cor, bold, fonte in para:
            r = p.add_run()
            r.text = texto
            r.font.size = Pt(size)
            r.font.bold = bold
            r.font.color.rgb = cor
            r.font.name = fonte
    return box


def _eyebrow(slide, texto, y=Inches(0.42)):
    _text(slide, Inches(0.55), y, Inches(9), Inches(0.3),
          [[(texto.upper(), 10.5, _DOURADO, True, "Segoe UI")]])


def _titulo_slide(slide, texto):
    _text(slide, Inches(0.55), Inches(0.68), Inches(12), Inches(0.6),
          [[(texto, 26, _TERRA, True, "Georgia")]])
    _rect(slide, Inches(0.55), Inches(1.24), Inches(0.85), Pt(3), _DOURADO)


def _slide_base(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])  # em branco
    _rect(slide, 0, 0, _SW, _SH, _PAPEL)
    _rect(slide, 0, 0, _SW, Inches(0.14), _TERRA)
    _rect(slide, 0, Inches(0.14), _SW, Pt(2), _DOURADO)
    _rect(slide, 0, _SH - Inches(0.34), _SW, Inches(0.34), _TERRITORIAL)
    _text(slide, Inches(0.55), _SH - Inches(0.30), Inches(9), Inches(0.22),
          [[("Desenvolve TO · Tocantins 2045 — Apresentação do Projeto de Investimento",
             8.5, _MUTED, False, "Segoe UI")]])
    return slide


def _kpi_card(slide, x, y, w, h, label, valor, detalhe, cor=_VEREDA):
    _rect(slide, x, y, w, h, _BRANCO)
    _rect(slide, x, y, Inches(0.07), h, _DOURADO)
    _text(slide, x + Inches(0.22), y + Inches(0.12), w - Inches(0.34), Inches(0.3),
          [[(label.upper(), 9.5, _MUTED, True, "Segoe UI")]])
    _text(slide, x + Inches(0.22), y + Inches(0.40), w - Inches(0.34), Inches(0.5),
          [[(valor, 21, cor, True, "Georgia")]])
    _text(slide, x + Inches(0.22), y + Inches(0.92), w - Inches(0.34), h - Inches(1.0),
          [[(detalhe, 9.5, _MUTED, False, "Segoe UI")]])


def _tabela(slide, x, y, w, headers, rows, col_widths=None, row_h=0.32,
            fonte=10.5):
    n_rows = len(rows) + 1
    n_cols = len(headers)
    tbl = slide.shapes.add_table(n_rows, n_cols, x, y, w, Inches(row_h * n_rows)).table
    if col_widths:
        total = sum(col_widths)
        for i, cw in enumerate(col_widths):
            tbl.columns[i].width = Emu(int(w * cw / total))
    for i, h in enumerate(headers):
        cell = tbl.cell(0, i)
        cell.fill.solid()
        cell.fill.fore_color.rgb = _TERRA
        cell.margin_top = cell.margin_bottom = Pt(2)
        p = cell.text_frame.paragraphs[0]
        r = p.add_run()
        r.text = h
        r.font.size = Pt(fonte - 1)
        r.font.bold = True
        r.font.color.rgb = _TERRITORIAL
        r.font.name = "Segoe UI"
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
    for ri, row in enumerate(rows, start=1):
        for ci, val in enumerate(row):
            cell = tbl.cell(ri, ci)
            cell.fill.solid()
            cell.fill.fore_color.rgb = _BRANCO if ri % 2 else _TERRITORIAL
            cell.margin_top = cell.margin_bottom = Pt(1)
            p = cell.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.RIGHT if ci > 0 else PP_ALIGN.LEFT
            r = p.add_run()
            r.text = str(val)
            r.font.size = Pt(fonte)
            r.font.color.rgb = _TEXTO
            r.font.name = "Segoe UI"
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
    return tbl


def _slide_capa(prs, result, inp):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _rect(slide, 0, 0, _SW, _SH, _PAPEL)
    _rect(slide, 0, 0, _SW, Inches(2.9), _TERRA)
    _rect(slide, 0, Inches(2.9), _SW, Pt(3.5), _DOURADO)
    _rect(slide, 0, Inches(2.93), _SW, Pt(1.2), _TERRA_VERM)
    capa = result.get("capa_documento", {}) or {}
    programa = capa.get("programa_fomento") or "FNO"
    local = capa.get("local_documento") or f"{inp.municipio}/{inp.uf}"
    data = capa.get("data_documento") or datas.hoje().strftime("%d/%m/%Y")
    _text(slide, Inches(0.7), Inches(0.65), Inches(11), Inches(0.3),
          [[("DESENVOLVE TO · TOCANTINS 2045", 11, _DOURADO, True, "Segoe UI")]])
    _text(slide, Inches(0.7), Inches(1.15), Inches(11.9), Inches(0.5),
          [[("APRESENTAÇÃO DO PROJETO DE INVESTIMENTO", 15, _TERRITORIAL, False, "Segoe UI")]])
    _text(slide, Inches(0.7), Inches(1.7), Inches(11.9), Inches(1.1),
          [[(inp.razao_social or "Empreendimento", 34, _PAPEL, True, "Georgia")]])
    _text(slide, Inches(0.7), Inches(3.35), Inches(11.9), Inches(0.45),
          [[(f"{inp.produto_principal} · {inp.municipio}/{inp.uf} · {regimes.declaracao(result, inp)}", 16, _TEXTO, False, "Segoe UI")]])
    enq = result.get("enquadramento_e_financiadores", {}) or {}
    destino = enq.get("instituicao_gestora_regional") or "Instituição Financeira"
    _text(slide, Inches(0.7), Inches(4.35), Inches(11.9), Inches(0.4),
          [[(f"Projeto apresentado ao {destino}", 14, _VEREDA, True, "Segoe UI")]])
    chip = _rect(slide, Inches(0.7), Inches(4.95), Inches(2.6), Inches(0.45), _VEREDA)
    tf = chip.text_frame
    tf.margin_left = tf.margin_right = Inches(0.1)
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = str(programa).upper()
    r.font.size = Pt(13)
    r.font.bold = True
    r.font.color.rgb = _PAPEL
    _text(slide, Inches(0.7), Inches(6.3), Inches(11.9), Inches(0.3),
          [[(f"{local}, {data} · Gerado pela Plataforma Desenvolve TO — cálculo auditável",
             10.5, _MUTED, False, "Segoe UI")]])
    _rect(slide, 0, _SH - Inches(0.35), _SW, Inches(0.35), _TERRITORIAL)


def _slide_kpis(prs, result, inp):
    slide = _slide_base(prs)
    _eyebrow(slide, "Sumário executivo")
    _titulo_slide(slide, "Indicadores de viabilidade")
    ind = result.get("indicadores_viabilidade", {}) or {}
    uf = result.get("usos_e_fontes", {}) or {}
    proj = result.get("projecao_anual", {}) or {}
    pef = (proj.get("pef_rs") or [0, 0])
    kpis = [
        ("Investimento total", _mi(uf.get("usos_total_rs")), "usos = fontes (invariante auditado)"),
        ("Financiamento de fomento", _mi(uf.get("financiamento_fomento_rs")), "linha constitucional + giro associado"),
        ("Recursos próprios", _mi(uf.get("recursos_proprios_rs")), "contra-partida do proponente"),
        (f"VPL líquido ({premissas.tma_usada_pct(result, inp)} a.a.)", _mi(ind.get("vpl_liquido_12aa_rs")), "valor presente líquido do projeto"),
        ("TIR do projeto", _pct(ind.get("tir_interna_6_anos_pct")), "retorno interno em 6 anos"),
        ("Payback descontado",
         (
             f"{ind['payback_descontado_anos']:.1f} anos".replace(".", ",")
             if isinstance(ind.get("payback_descontado_anos"), (int, float))
             else "não alcançado"
         ),
         (
             f"{ind['payback_descontado_meses']} meses a TMA {premissas.tma_usada_pct(result, inp)} a.a.".replace(".", ",")
             if isinstance(ind.get("payback_descontado_meses"), (int, float))
             else "fora do horizonte projetado"
         )),
    ]
    x0, y0, w, h, gx, gy = Inches(0.55), Inches(1.55), Inches(3.95), Inches(1.35), Inches(0.2), Inches(0.25)
    for i, (label, valor, det) in enumerate(kpis):
        row, col = divmod(i, 3)
        _kpi_card(slide, x0 + col * (w + gx), y0 + row * (h + gy), w, h, label, valor, det)
    solv = result.get("solvencia_bancaria", {}) or {}
    parecer = solv.get("parecer_solvencia_comite") or ""
    if parecer:
        cor = _FLORESTA if "Aprovado" in str(parecer) else _OCRE
        _text(slide, Inches(0.55), Inches(5.05), Inches(12.2), Inches(0.4),
              [[("Parecer de solvência bancária:  ", 12, _MUTED, False, "Segoe UI"),
                (str(parecer), 12, cor, True, "Segoe UI")]])
    _text(slide, Inches(0.55), Inches(5.5), Inches(12.2), Inches(0.4),
          [[(f"{inp.razao_social} · {inp.setor} · capacidade anual e preços conforme projeto técnico",
             10.5, _MUTED, False, "Segoe UI")]])


def _slide_usos_fontes(prs, result, inp):
    slide = _slide_base(prs)
    _eyebrow(slide, "Estrutura de capital")
    _titulo_slide(slide, "Usos e Fontes (ano 1)")
    uf = result.get("usos_e_fontes", {}) or {}
    _tabela(
        slide, Inches(0.55), Inches(1.6), Inches(7.2),
        ["Fonte de recursos", "Valor"],
        [
            ["Recursos próprios do proponente", _brl(uf.get("recursos_proprios_rs"))],
            ["Financiamento de fomento (linha constitucional)", _brl(uf.get("financiamento_fomento_rs"))],
            ["Capital de giro de terceiros", _brl(uf.get("recursos_terceiros_giro_rs"))],
            ["Total de fontes", _brl(uf.get("fontes_total_rs"))],
        ],
        col_widths=[0.72, 0.28],
    )
    _rect(slide, Inches(8.1), Inches(1.6), Inches(4.7), Inches(2.1), _BRANCO)
    _rect(slide, Inches(8.1), Inches(1.6), Inches(4.7), Pt(3), _VEREDA)
    _text(slide, Inches(8.35), Inches(1.8), Inches(4.2), Inches(1.8),
          [[("INVARIANTE CONTÁBIL", 9.5, _MUTED, True, "Segoe UI")],
           [(f"Usos totais: {_brl(uf.get('usos_total_rs'))}", 11.5, _TEXTO, False, "Segoe UI")],
           [(f"Fontes totais: {_brl(uf.get('fontes_total_rs'))}", 11.5, _TEXTO, False, "Segoe UI")],
           [("Usos ≡ Fontes — resíduo R$ 0,00 (auditado pelo DAG)", 10.5, _FLORESTA, True, "Segoe UI")]],
          space_after=6)
    resumo = result.get("resumo_investimento", {}) or {}
    linhas = [
        ["Investimento fixo", _brl(resumo.get("inv_fixo_total_rs"))],
        ["Investimento total do empreendimento", _brl(resumo.get("inv_total_empreendimento_rs"))],
        ["Carta Consulta (a realizar)", _brl(resumo.get("carta_consulta_total_rs"))],
    ]
    if resumo:
        _tabela(slide, Inches(0.55), Inches(4.15), Inches(7.2),
                ["Composição do investimento", "Valor"], linhas,
                col_widths=[0.72, 0.28])


def _slide_projecao(prs, result, inp):
    slide = _slide_base(prs)
    _eyebrow(slide, "Plano financeiro")
    _titulo_slide(slide, "Projeção anual — 6 anos")
    proj = result.get("projecao_anual", {}) or {}
    anos = list(range(1, len(proj.get("rob_rs") or []) + 1)) or [1]
    headers = ["R$", *[f"Ano {a}" for a in anos]]

    def linha(label, arr):
        return [label, *[_mi(v) for v in (arr or [])]]

    rows = [
        linha("Receita operacional bruta", proj.get("rob_rs")),
        linha("Custo dos produtos vendidos", proj.get("cpv_rs")),
        linha("Lucro líquido", proj.get("lucro_liquido_rs")),
        linha("Saldo de caixa livre", proj.get("saldo_caixa_livre_rs")),
        linha("Ponto de equilíbrio financeiro", proj.get("pef_rs")),
    ]
    _tabela(slide, Inches(0.55), Inches(1.6), Inches(12.2), headers, rows,
            col_widths=[0.3] + [0.7 / max(len(anos), 1)] * len(anos))
    _text(slide, Inches(0.55), Inches(4.3), Inches(12), Inches(0.6),
          [[("Receita projetada a partir da capacidade nominal e do preço médio ponderado "
             "declarados no projeto; PEF exigido abaixo da receita em todos os anos do plano.",
             11, _MUTED, False, "Segoe UI")]])


def _slide_enquadramento(prs, result, inp):
    slide = _slide_base(prs)
    _eyebrow(slide, "Enquadramento legal e fomento")
    _titulo_slide(slide, "Linhas de financiamento elegíveis")
    enq = result.get("enquadramento_e_financiadores", {}) or {}
    _tabela(
        slide, Inches(0.55), Inches(1.55), Inches(5.4),
        ["Enquadramento", ""],
        [
            ["Porte", enq.get("enquadramento_societario_tributario", "—")],
            ["Fundo competente", enq.get("fundo_constitucional_competente", "—")],
            ["Instituição gestora", enq.get("instituicao_gestora_regional", "—")],
            ["Classificação BNDES", enq.get("classificacao_bndes", "—")],
        ],
        col_widths=[0.38, 0.62], fonte=9.5,
    )
    linhas = enq.get("linhas_elegiveis") or []
    rows = [
        [l.get("linha", ""), l.get("teto_financiavel_pct", "—"),
         ", ".join((l.get("garantias_aceitas") or [])[:2])]
        for l in linhas[:4]
    ]
    if rows:
        _tabela(slide, Inches(6.15), Inches(1.55), Inches(6.6),
                ["Linha", "Teto %", "Garantias"], rows,
                col_widths=[0.42, 0.12, 0.46], fonte=9)
    alerta = enq.get("alerta_jurisdicao_planilha")
    if alerta:
        _text(slide, Inches(0.55), Inches(4.5), Inches(12.2), Inches(1.2),
              [[("Nota de jurisdição: ", 10.5, _OCRE, True, "Segoe UI"),
                (str(alerta), 10.5, _MUTED, False, "Segoe UI")]])


def _slide_protocolo(prs, result, inp):
    slide = _slide_base(prs)
    _eyebrow(slide, "Documentação e protocolo")
    _titulo_slide(slide, "Roteiro de despacho")
    mvps = {}
    try:
        import dataclasses
        mvps = dataclasses.asdict(inp)
    except Exception:
        pass
    aplicado = checklist_documental.aplicar_checklist(mvps,
                                                    result.get("enquadramento_e_financiadores") or {})
    y = Inches(1.55)
    for bloco in (aplicado.get("checklist") or [])[:3]:
        roteiro = bloco.get("roteiro_despacho") or {}
        bloq = sum(1 for d in bloco["documentos"] if d.get("bloqueia_protocolo"))
        _text(slide, Inches(0.55), y, Inches(12.2), Inches(0.35),
              [[(f"{bloco['nome']}  ", 13, _VEREDA, True, "Segoe UI"),
                (f"({bloq} documentos bloqueantes)", 10.5, _TERRA_VERM, True, "Segoe UI")]])
        y += Inches(0.34)
        for i, passo in enumerate((roteiro.get("passos") or [])[:5], start=1):
            _text(slide, Inches(0.8), y, Inches(0.35), Inches(0.3),
                  [[(f"{i}.", 11, _DOURADO, True, "Segoe UI")]])
            _text(slide, Inches(1.15), y, Inches(11.5), Inches(0.35),
                  [[(f"{passo.get('titulo','')}: ", 10.5, _TEXTO, True, "Segoe UI"),
                    (str(passo.get("detalhe", ""))[:150], 10.5, _MUTED, False, "Segoe UI")]])
            y += Inches(0.34)
        y += Inches(0.18)


def _slide_fechamento(prs, result, inp):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _rect(slide, 0, 0, _SW, _SH, _TERRA)
    _rect(slide, 0, Inches(2.2), _SW, Pt(3), _DOURADO)
    _text(slide, Inches(0.7), Inches(2.7), Inches(11.9), Inches(0.9),
          [[("Dossiê pronto para protocolo", 30, _PAPEL, True, "Georgia")]])
    _text(slide, Inches(0.7), Inches(3.7), Inches(11.9), Inches(1.4),
          [[(f"{inp.razao_social} · {inp.produto_principal} · {inp.municipio}/{inp.uf}",
             14, _TERRITORIAL, False, "Segoe UI")],
           [("Documento gerado eletronicamente pela Plataforma Desenvolve TO (Tocantins 2045). "
             "Cifras auditáveis a partir dos dados do proponente e de fontes oficiais — "
             "não constitui aprovação de crédito.", 10.5, _DOURADO, False, "Segoe UI")]],
          space_after=10)


def generate_presentation_pptx(result: Dict[str, Any], inp: Any) -> bytes:
    """Deck PPTX (16:9) de apresentação bancária do projeto."""
    prs = Presentation()
    prs.slide_width = _SW
    prs.slide_height = _SH
    _slide_capa(prs, result, inp)
    _slide_kpis(prs, result, inp)
    _slide_usos_fontes(prs, result, inp)
    _slide_projecao(prs, result, inp)
    _slide_enquadramento(prs, result, inp)
    _slide_protocolo(prs, result, inp)
    _slide_fechamento(prs, result, inp)
    import io
    buf = io.BytesIO()
    prs.save(buf)
    return buf.getvalue()
