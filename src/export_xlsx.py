"""Módulo de Exportação Oficial em Planilha Excel (.xlsx) para o Banco da Amazônia (FNO), BNDES e FCO.

Gera um arquivo XLSX com formatação bancária corporativa de alto rigor, cobrindo as
9 seções do documento legado (Carta Consulta/capa, Usos e Fontes, investimentos
discriminados, projeção/DRE, despesas operacionais, capital de giro, PEO/PEF e fluxo
de caixa, payback/VPL/TIR por horizonte) mais memórias de cálculo auditáveis
(dívida mensal, embalagem, cenários de estresse), fórmulas contábeis consistentes,
cores institucionais do Governo do Tocantins / Consórcio Tripartite e verificação
explícita do resíduo financeiro (Usos == Fontes a R$ 0,00).
"""

from io import BytesIO
from typing import Any, Dict

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from src import checklist_documental, checkup_basa, despacho_agencia, endividamento_scr, guia_banco, opportunities, premissas, regimes, xlsx_recalc

# Cores institucionais bancárias
COLOR_HEADER_BG = "0D3B2E"  # Verde Petróleo escuro (FNO / Gov TO)
COLOR_HEADER_TXT = "FFFFFF"
COLOR_SUBHEADER_BG = "1F4E3D"
COLOR_ACCENT_BG = "E8F5E9"  # Verde suave
COLOR_HIGHLIGHT_BG = "E0F2FE"  # Azul suave
COLOR_BORDER = "CCCCCC"
COLOR_GREEN_TXT = "15803D"
COLOR_GOLD = "B45309"

FONT_NAME = "Segoe UI"


# O que não foi verificado ("a conferir", "a comprovar", referência) sai em cinza: não é bom nem ruim.
_COR_STATUS = {
    **dict.fromkeys(("POSITIVO", "ACIMA DA TMA", "DENTRO DO PRAZO", "EQUILIBRADO"), COLOR_GREEN_TXT),
    **dict.fromkeys(("A CONFERIR NO BANCO", "A COMPROVAR", "REFERÊNCIA", "MÉTRICA CANÔNICA", "NÃO APLICÁVEL"), "6B7280"),
}


def _apply_header_style(cell, text: str, bg_color: str = COLOR_HEADER_BG, font_size: int = 11, bold: bool = True):
    cell.value = text
    cell.font = Font(name=FONT_NAME, size=font_size, bold=bold, color=COLOR_HEADER_TXT)
    cell.fill = PatternFill(start_color=bg_color, end_color=bg_color, fill_type="solid")
    cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)


def _apply_currency_cell(cell, value: float, bold: bool = False, color: str = "000000"):
    cell.value = float(value or 0.0)
    cell.number_format = 'R$ #,##0.00;[Red]-R$ #,##0.00;"R$ 0,00"'
    cell.font = Font(name=FONT_NAME, size=10, bold=bold, color=color)
    cell.alignment = Alignment(horizontal="right", vertical="center")


def _apply_percent_cell(cell, value: float, bold: bool = False):
    cell.value = float(value or 0.0)
    cell.number_format = '0.00%'
    cell.font = Font(name=FONT_NAME, size=10, bold=bold)
    cell.alignment = Alignment(horizontal="right", vertical="center")


def _apply_text_cell(cell, value: str, bold: bool = False, align: str = "left", color: str = "000000"):
    cell.value = str(value)
    cell.font = Font(name=FONT_NAME, size=10, bold=bold, color=color)
    cell.alignment = Alignment(horizontal=align, vertical="center")


def _add_thin_borders(ws, min_row: int, max_row: int, min_col: int, max_col: int):
    thin = Side(border_style="thin", color=COLOR_BORDER)
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    for row in ws.iter_rows(min_row=min_row, max_row=max_row, min_col=min_col, max_col=max_col):
        for cell in row:
            cell.border = border


def _auto_fit_columns(ws, max_cols: int = 15):
    for col in range(1, max_cols + 1):
        col_letter = get_column_letter(col)
        max_len = 0
        for cell in ws[col_letter]:
            if cell.value:
                val_str = str(cell.value)
                if len(val_str) > max_len and len(val_str) < 60:
                    max_len = len(val_str)
        ws.column_dimensions[col_letter].width = max(max_len + 3, 14)


def _texto_do_numero(valor: float, formato: str) -> str:
    """Como o número aparece na célula; só o comprimento importa."""
    if "%" in formato:
        return f"{valor * 100:,.2f}%"
    if formato == "General":
        return f"{valor:.10g}"
    casas = 2 if "0.00" in formato else 1 if "0.0" in formato else 0
    unidade = " anos" if "anos" in formato else "x" if '"x"' in formato else ""
    return ("R$ " if "R$" in formato else "") + f"{valor:,.{casas}f}" + unidade


def _alargar_para_numeros(wb) -> None:
    """Número que não cabe aparece como ``###``. Alarga a coluna; nunca estreita.

    O valor de uma fórmula só existe depois do recálculo: as fórmulas em reais
    reservam o espaço do maior número da pasta.
    """
    precisa: Dict[Any, float] = {}
    formulas = set()
    for ws in wb.worksheets:
        juntas = {c for faixa in ws.merged_cells.ranges for linha in faixa.rows for c in linha}
        for linha in ws.iter_rows():
            for cell in linha:
                chave = (ws.title, cell.column)
                if (cell.row, cell.column) in juntas:
                    continue
                if isinstance(cell.value, str) and cell.value.startswith("="):
                    if "R$" in cell.number_format:
                        formulas.add(chave)
                elif isinstance(cell.value, (int, float)) and not isinstance(cell.value, bool):
                    fonte = cell.font
                    largura = len(_texto_do_numero(cell.value, cell.number_format)) * (fonte.sz or 11) / 11
                    largura = largura * (1.12 if fonte.b else 1) + 2
                    precisa[chave] = max(precisa.get(chave, 0), largura)
    maior = max(precisa.values(), default=0)
    for aba, coluna in set(precisa) | formulas:
        dimensao = wb[aba].column_dimensions[get_column_letter(coluna)]
        dimensao.width = max(dimensao.width, precisa.get((aba, coluna), 0),
                             maior if (aba, coluna) in formulas else 0)


def _apply_number_cell(cell, value: float, number_format: str = "#,##0.00", bold: bool = False):
    """Célula numérica genérica (mantém o valor como número, não string formatada)."""
    cell.value = float(value or 0.0)
    cell.number_format = number_format
    cell.font = Font(name=FONT_NAME, size=10, bold=bold)
    cell.alignment = Alignment(horizontal="right", vertical="center")


def _write_matrix_sheet(
    wb,
    title: str,
    banner: str,
    first_col_header: str,
    anos: list,
    rows: list,
    header_suffix: str = " (R$)",
):
    """Planilha-matriz: uma linha por série anual.

    rows: lista de tuplas (rótulo, série, bold, kind), kind in
    {"currency", "percent", "number"}.
    """
    ws = wb.create_sheet(title=title)
    ws.views.sheetView[0].showGridLines = True

    end_letter = get_column_letter(1 + len(anos))
    ws.merge_cells(f"A1:{end_letter}1")
    _apply_header_style(ws["A1"], banner, bg_color=COLOR_HEADER_BG, font_size=12)
    ws.row_dimensions[1].height = 24

    headers = [first_col_header] + [f"Ano {a}{header_suffix}" for a in anos]
    for col_i, h in enumerate(headers, start=1):
        _apply_header_style(ws.cell(row=3, column=col_i), h, bg_color=COLOR_SUBHEADER_BG, font_size=10)
    ws.row_dimensions[3].height = 20

    curr_row = 4
    for label, serie, is_bold, kind in rows:
        _apply_text_cell(ws.cell(row=curr_row, column=1), label, bold=is_bold)
        for col_idx, val in enumerate(serie, start=2):
            c = ws.cell(row=curr_row, column=col_idx)
            if kind == "currency":
                _apply_currency_cell(c, val, bold=is_bold)
            elif kind == "percent":
                _apply_percent_cell(c, val, bold=is_bold)
            else:
                _apply_number_cell(c, val, bold=is_bold)
        curr_row += 1

    _add_thin_borders(ws, 3, curr_row - 1, 1, 1 + len(anos))
    _auto_fit_columns(ws)
    return ws, curr_row


# ── FAST Standard 02c (FILA-XLSX-01) ─────────────────────────────────────────
# Três abas dedicadas logo após a folha de orientação: `Inputs` concentra TODAS
# as constantes do modelo (parâmetros escalares, séries anuais produzidas pelo
# motor DAG e valores de referência p/ auditoria); `Workings` contém somente
# fórmulas que leem `Inputs`; `Outputs` abre com o bloco de Checks e em seguida
# os KPIs, tudo por referência — zero constantes hardcoded em fórmulas.
# Linhas fixas da aba Inputs (compartilhadas com as fórmulas abaixo).
_IN = "Inputs!"
_R_TMA = 4        # TMA efetiva anual (fração)
_R_INV = 5        # Investimento total do empreendimento (R$)
_R_USOS = 6       # Usos totais (R$)
_R_FIN = 7        # Financiamento FNO/fomento (R$)
_R_PROP = 8       # Recursos próprios (R$)
_R_TOL_RES = 9    # Tolerância resíduo contábil (R$)
_R_TOL_VPL = 10   # Tolerância comparação VPL motor × planilha (R$)
_R_TOL_TIR = 11   # Tolerância comparação TIR (fração)
_R_SERV_MIN = 12  # Serviço mínimo da dívida para denominador de ICSD (R$)
_R_PISO = 13      # Piso DSCR/ICSD da política interna (x)
_R_TERC = 14      # Recursos de terceiros — capital de giro (R$)
_R_HDR_ANOS = 16  # Cabeçalho "Série / Ano" → colunas B..: 1..N
_R_SALDO = 17     # Saldo de caixa líquido anual
_R_EBITDA = 18    # EBIT / LAJIR (chave legada ebitda_lajida_rs)
_R_IR = 19        # IR pago
_R_SERV = 20      # Serviço total da dívida
_R_VPL_REF = 23   # Referência motor: VPL
_R_TIR_REF = 24   # Referência motor: TIR anual (fração) ou status textual
_R_ICSD_REF = 25  # Referência motor: ICSD médio (x)
_R_RES_REF = 26   # Referência motor: resíduo Usos−Fontes


def _pad_series(serie, n: int):
    """Série anual com exatamente ``n`` posições (None → 0.0) para as colunas."""
    s = list(serie or [])[:n]
    s += [0.0] * (n - len(s))
    return [float(v) if isinstance(v, (int, float)) else 0.0 for v in s]


def _write_fast_sheets(wb, result: Dict[str, Any], inputs: Any) -> None:
    """Camada FAST Standard 02c: Inputs → Workings (fórmulas) → Outputs (+Checks)."""
    indicadores = result.get("indicadores_viabilidade", {})
    usos_fontes = result.get("usos_e_fontes", {})
    resumo_inv = result.get("resumo_investimento", {})
    solvencia = result.get("solvencia_bancaria", {})
    dre = result.get("dre_detalhada", {})
    fc = result.get("fluxo_caixa_detalhado", {})
    cronograma_div = result.get("cronograma_divida", [])
    auditoria = result.get("auditoria_grafo", {})

    saldo = list(fc.get("saldo_caixa_liquido_anual_rs") or [])
    n = max(len(saldo), len(dre.get("receita_liquida_rs") or []), 1)
    saldo = _pad_series(saldo, n)
    ebitda = _pad_series(dre.get("ebitda_lajida_rs"), n)
    ir_pago = _pad_series(fc.get("ir_pago_rs"), n)
    servico = _pad_series(
        [d.get("servico_total_divida_rs", 0.0) for d in cronograma_div], n)
    last_col = get_column_letter(1 + n)          # última coluna de série (B..)
    irr_last = get_column_letter(2 + n)          # vetor TIR: t0 + n anos

    # ── Aba INPUTS ───────────────────────────────────────────────────────────
    ws_in = wb.create_sheet(title="Inputs", index=2)
    ws_in.views.sheetView[0].showGridLines = False
    ws_in.merge_cells("A1:H1")
    _apply_header_style(
        ws_in["A1"], "INPUTS — PARÂMETROS, SÉRIES E REFERÊNCIAS DO MODELO (FAST STANDARD 02c)",
        bg_color=COLOR_HEADER_BG, font_size=12)
    ws_in.row_dimensions[1].height = 24

    ws_in[f"A{_R_TMA - 1}"] = "PARÂMETROS ESCALARES (única fonte de constantes)"
    ws_in[f"A{_R_TMA - 1}"].font = Font(name=FONT_NAME, size=11, bold=True, color=COLOR_HEADER_BG)

    tir_pct = indicadores.get("tir_interna_6_anos_pct")
    tir_status = indicadores.get("tir_status") or "indefinida"
    escalares = [
        (_R_TMA, "TMA efetiva anual (fração)", float(auditoria.get("tma_efetiva_aa") or 0.0), "percent"),
        (_R_INV, "Investimento total do empreendimento (R$)", float(resumo_inv.get("inv_total_empreendimento_rs") or 0.0), "currency"),
        (_R_USOS, "Usos totais do projeto (R$)", float(usos_fontes.get("usos_total_rs") or 0.0), "currency"),
        (_R_FIN, "Financiamento FNO / fomento (R$)", float(usos_fontes.get("financiamento_fomento_rs") or 0.0), "currency"),
        (_R_PROP, "Recursos próprios (R$)", float(usos_fontes.get("recursos_proprios_rs") or 0.0), "currency"),
        (_R_TOL_RES, "Tolerância de resíduo contábil — drift de centavos (R$)", 0.05, "currency"),
        (_R_TOL_VPL, "Tolerância de comparação VPL planilha × motor (R$)", 1.0, "currency"),
        (_R_TOL_TIR, "Tolerância de comparação TIR (fração)", 0.005, "percent"),
        (_R_SERV_MIN, "Serviço mínimo da dívida p/ denominador de ICSD (R$)", 0.01, "currency"),
        (_R_PISO, "Piso ICSD/DSCR da política interna (x)", float((solvencia.get("politica") or {}).get("piso_dscr") or getattr(inputs, "dscr_minimo_politica", 1.30)), "number"),
        (_R_TERC, "Recursos de terceiros — capital de giro (R$)", float(usos_fontes.get("recursos_terceiros_giro_rs") or 0.0), "currency"),
    ]
    for row, label, val, kind in escalares:
        _apply_text_cell(ws_in.cell(row=row, column=1), label, bold=True)
        c = ws_in.cell(row=row, column=2)
        if kind == "currency":
            _apply_currency_cell(c, val)
        elif kind == "percent":
            _apply_percent_cell(c, val)
        else:
            _apply_number_cell(c, val, number_format='0.00"x"')

    ws_in[f"A{_R_HDR_ANOS - 1}"] = "SÉRIES ANUAIS (saídas do motor DAG — entradas do modelo FAST)"
    ws_in[f"A{_R_HDR_ANOS - 1}"].font = Font(name=FONT_NAME, size=11, bold=True, color=COLOR_HEADER_BG)
    _apply_header_style(ws_in.cell(row=_R_HDR_ANOS, column=1), "Série anual ↓ / Ano →", bg_color=COLOR_SUBHEADER_BG, font_size=10)
    for i in range(n):
        _apply_header_style(ws_in.cell(row=_R_HDR_ANOS, column=2 + i), f"Ano {i + 1}", bg_color=COLOR_SUBHEADER_BG, font_size=10)
        ws_in.cell(row=_R_HDR_ANOS, column=2 + i).value = i + 1
    for row, label, serie in [
        (_R_SALDO, "Saldo de caixa líquido anual (R$)", saldo),
        (_R_EBITDA, "EBIT / LAJIR (R$)", ebitda),
        (_R_IR, "IR pago no exercício (R$)", ir_pago),
        (_R_SERV, "Serviço total da dívida (R$)", servico),
    ]:
        _apply_text_cell(ws_in.cell(row=row, column=1), label, bold=True)
        for i, v in enumerate(serie):
            _apply_currency_cell(ws_in.cell(row=row, column=2 + i), v)

    ws_in[f"A{_R_VPL_REF - 1}"] = "REFERÊNCIAS DO MOTOR (alvo dos Checks da aba Outputs)"
    ws_in[f"A{_R_VPL_REF - 1}"].font = Font(name=FONT_NAME, size=11, bold=True, color=COLOR_HEADER_BG)
    referencias = [
        (_R_VPL_REF, "VPL líquido — motor (R$)", float(indicadores.get("vpl_liquido_12aa_rs") or 0.0), "currency"),
        (_R_TIR_REF, "TIR anual — motor (fração)", (tir_pct / 100.0) if isinstance(tir_pct, (int, float)) else tir_status, "percent" if isinstance(tir_pct, (int, float)) else "text"),
        (_R_ICSD_REF, "ICSD médio — motor (x)", float(solvencia.get("media_icsd") or 0.0), "number"),
        (_R_RES_REF, "Resíduo Usos−Fontes — motor (R$)", float(solvencia.get("invariante_usos_fontes_residuo_rs") or 0.0), "currency"),
    ]
    for row, label, val, kind in referencias:
        _apply_text_cell(ws_in.cell(row=row, column=1), label, bold=True)
        c = ws_in.cell(row=row, column=2)
        if kind == "currency":
            _apply_currency_cell(c, val)
        elif kind == "percent":
            _apply_percent_cell(c, val)
        elif kind == "number":
            _apply_number_cell(c, val, number_format='0.00"x"')
        else:
            _apply_text_cell(c, str(val), align="right")

    _add_thin_borders(ws_in, _R_TMA - 1, _R_TERC, 1, 2)
    _add_thin_borders(ws_in, _R_HDR_ANOS, _R_SERV, 1, 1 + n)
    _add_thin_borders(ws_in, _R_VPL_REF - 1, _R_RES_REF, 1, 2)
    _auto_fit_columns(ws_in, max_cols=1)
    for col in range(2, 2 + n):
        ws_in.column_dimensions[get_column_letter(col)].width = 16

    # ── Aba WORKINGS (somente fórmulas sobre Inputs — zero constantes) ────────
    ws_wk = wb.create_sheet(title="Workings", index=3)
    ws_wk.views.sheetView[0].showGridLines = False
    ws_wk.merge_cells("A1:H1")
    _apply_header_style(
        ws_wk["A1"], "WORKINGS — MEMÓRIA DE CÁLCULO (somente fórmulas sobre Inputs)",
        bg_color=COLOR_HEADER_BG, font_size=12)
    ws_wk.row_dimensions[1].height = 24

    _apply_header_style(ws_wk.cell(row=3, column=1), "Ano", bg_color=COLOR_SUBHEADER_BG, font_size=10)
    for i in range(n):
        col = get_column_letter(2 + i)
        c = ws_wk.cell(row=3, column=2 + i)
        c.value = f"={_IN}{col}{_R_HDR_ANOS}"
        c.font = Font(name=FONT_NAME, size=10, bold=True)
        c.alignment = Alignment(horizontal="center", vertical="center")

    def _w(row: int, col_idx: int, formula: str, kind: str = "currency", bold: bool = False):
        c = ws_wk.cell(row=row, column=col_idx)
        c.value = formula
        if kind == "currency":
            c.number_format = 'R$ #,##0.00;[Red]-R$ #,##0.00;"R$ 0,00"'
        elif kind == "percent":
            c.number_format = '0.00%'
        else:
            c.number_format = '0.00"x"'
        c.font = Font(name=FONT_NAME, size=10, bold=bold)
        c.alignment = Alignment(horizontal="right", vertical="center")
        return c

    for i in range(n):
        col = get_column_letter(2 + i)
        # Fluxo descontado à TMA: saldo_ano / (1 + TMA)^ano — espelha
        # engine.py::fluxo_descontado.
        _w(4, 2 + i, f"={_IN}{col}{_R_SALDO}/(1+{_IN}$B${_R_TMA})^{col}$3")
        _w(5, 2 + i, f"={col}4" if i == 0 else f"={get_column_letter(1 + i)}5+{col}4")
        # ICSD: (EBIT − IR pago) / serviço da dívida, guardado por denominador
        # mínimo — espelha engine.py::icsd (None → texto vazio).
        _w(7, 2 + i,
           f"=IF({_IN}{col}{_R_SERV}>{_IN}$B${_R_SERV_MIN},"
           f"({_IN}{col}{_R_EBITDA}-{_IN}{col}{_R_IR})/{_IN}{col}{_R_SERV},\"\")",
           kind="number")

    _apply_text_cell(ws_wk.cell(row=4, column=1), "Fluxo de caixa descontado à TMA (R$)")
    _apply_text_cell(ws_wk.cell(row=5, column=1), "Fluxo descontado acumulado (R$)")
    _apply_text_cell(ws_wk.cell(row=6, column=1), "Vetor de fluxos p/ TIR (t0=−investimento) (R$)")
    _apply_text_cell(ws_wk.cell(row=7, column=1), "ICSD ano a ano (x)")
    # Vetor t0..tN para a IRR: t0 = −investimento, t1..tN = saldo anual —
    # espelha engine.py::cashflows_6y.
    _w(6, 2, f"=-{_IN}$B${_R_INV}")
    for i in range(n):
        _w(6, 3 + i, f"={_IN}{get_column_letter(2 + i)}{_R_SALDO}")

    escalares_wk = [
        (9, "VP dos fluxos descontados à TMA (R$)", f"=SUM(B4:{last_col}4)", "currency"),
        (10, "Fontes totais — financiamento + terceiros + próprio (R$)", f"={_IN}$B${_R_FIN}+{_IN}$B${_R_TERC}+{_IN}$B${_R_PROP}", "currency"),
        (11, "Resíduo Usos − Fontes (R$)", f"={_IN}$B${_R_USOS}-B10", "currency"),
        (12, "ICSD médio (x)", f"=IFERROR(AVERAGE(B7:{last_col}7),0)", "number"),
        (13, "ICSD mínimo observado (x)", f"=IF(COUNT(B7:{last_col}7)=0,\"\",MIN(B7:{last_col}7))", "number"),
        (14, "TIR anual (IRR sobre t0..tN)", f"=IFERROR(IRR(B6:{irr_last}6),\"\")", "percent"),
    ]
    for row, label, formula, kind in escalares_wk:
        _apply_text_cell(ws_wk.cell(row=row, column=1), label, bold=True)
        _w(row, 2, formula, kind=kind, bold=True)

    _add_thin_borders(ws_wk, 3, 7, 1, 1 + n)
    _add_thin_borders(ws_wk, 9, 14, 1, 2)
    _auto_fit_columns(ws_wk, max_cols=1)
    for col in range(2, 2 + n):
        ws_wk.column_dimensions[get_column_letter(col)].width = 16

    # ── Aba OUTPUTS (Checks no topo, depois KPIs — tudo por referência) ───────
    ws_out = wb.create_sheet(title="Outputs", index=4)
    ws_out.views.sheetView[0].showGridLines = False
    ws_out.merge_cells("A1:E1")
    _apply_header_style(
        ws_out["A1"], "OUTPUTS — CHECKS DE AUDITORIA E KPIs DO MODELO (FAST STANDARD 02c)",
        bg_color=COLOR_HEADER_BG, font_size=12)
    ws_out.row_dimensions[1].height = 24

    ws_out.merge_cells("A3:E3")
    _apply_header_style(ws_out["A3"], "BLOCO DE CHECKS — AUDITORIA AUTOMÁTICA", bg_color=COLOR_SUBHEADER_BG, font_size=10)
    for col_i, h in enumerate(["Verificação", "Valor (planilha)", "Referência", "Status"], start=1):
        _apply_header_style(ws_out.cell(row=4, column=col_i), h, bg_color=COLOR_SUBHEADER_BG, font_size=10)

    checks = [
        ("Usos == Fontes (resíduo dentro da tolerância)",
         "=Workings!$B$11", "=Inputs!$B$26",
         f"=IF(ABS(B5)<=Inputs!$B${_R_TOL_RES},\"OK\",\"ERRO\")", "currency"),
        ("VPL da planilha coerente com o motor",
         "=Workings!$B$9-Inputs!$B$5", f"=Inputs!$B${_R_VPL_REF}",
         f"=IF(ABS(B6-C6)<=Inputs!$B${_R_TOL_VPL},\"OK\",\"DIVERGENTE\")", "currency"),
        ("TIR da planilha coerente com o motor",
         "=Workings!$B$14", f"=Inputs!$B${_R_TIR_REF}",
         f"=IF(ISNUMBER(Inputs!$B${_R_TIR_REF}),IF(ISNUMBER(B7),IF(ABS(B7-C7)<=Inputs!$B${_R_TOL_TIR},\"OK\",\"DIVERGENTE\"),\"SEM RAIZ\"),\"N/A\")",
         "percent"),
        ("ICSD médio da planilha coerente com o motor",
         "=Workings!$B$12", f"=Inputs!$B${_R_ICSD_REF}",
         f"=IF(ABS(B8-C8)<=Inputs!$B${_R_TOL_RES},\"OK\",\"DIVERGENTE\")", "number"),
        ("ICSD mínimo observado ≥ piso da política",
         "=Workings!$B$13", f"=Inputs!$B${_R_PISO}",
         "=IF(ISNUMBER(B9),IF(B9>=C9,\"OK\",\"ABAIXO DO PISO\"),\"N/A\")", "number"),
    ]
    for i, (label, f_val, f_ref, f_status, kind) in enumerate(checks):
        row = 5 + i
        _apply_text_cell(ws_out.cell(row=row, column=1), label, bold=True)
        c_val = ws_out.cell(row=row, column=2)
        c_val.value = f_val
        if kind == "currency":
            c_val.number_format = 'R$ #,##0.00;[Red]-R$ #,##0.00;"R$ 0,00"'
        elif kind == "percent":
            c_val.number_format = '0.00%'
        else:
            c_val.number_format = '0.00"x"'
        c_val.font = Font(name=FONT_NAME, size=10)
        c_val.alignment = Alignment(horizontal="right", vertical="center")
        c_ref = ws_out.cell(row=row, column=3)
        c_ref.value = f_ref
        c_ref.number_format = c_val.number_format
        c_ref.font = Font(name=FONT_NAME, size=10)
        c_ref.alignment = Alignment(horizontal="right", vertical="center")
        c_st = ws_out.cell(row=row, column=4)
        c_st.value = f_status
        c_st.font = Font(name=FONT_NAME, size=10, bold=True, color=COLOR_GREEN_TXT)
        c_st.alignment = Alignment(horizontal="center", vertical="center")
    _add_thin_borders(ws_out, 3, 9, 1, 4)

    ws_out.merge_cells("A11:E11")
    _apply_header_style(ws_out["A11"], "INDICADORES-CHAVE DO MODELO (calculados por fórmula)", bg_color=COLOR_SUBHEADER_BG, font_size=10)
    kpis_out = [
        ("Valor Presente Líquido — VPL (R$)", "=Workings!$B$9-Inputs!$B$5", "currency"),
        ("VP dos fluxos de caixa descontados (R$)", "=Workings!$B$9", "currency"),
        ("Taxa Interna de Retorno — TIR anual", "=Workings!$B$14", "percent"),
        ("ICSD médio (x)", "=Workings!$B$12", "number"),
        ("ICSD mínimo (x)", "=Workings!$B$13", "number"),
        ("Usos totais do projeto (R$)", "=Inputs!$B$6", "currency"),
        ("Fontes totais do projeto (R$)", "=Workings!$B$10", "currency"),
        ("Resíduo contábil Usos − Fontes (R$)", "=Workings!$B$11", "currency"),
    ]
    for i, (label, formula, kind) in enumerate(kpis_out):
        row = 12 + i
        _apply_text_cell(ws_out.cell(row=row, column=1), label, bold=True)
        c = ws_out.cell(row=row, column=2)
        c.value = formula
        if kind == "currency":
            c.number_format = 'R$ #,##0.00;[Red]-R$ #,##0.00;"R$ 0,00"'
        elif kind == "percent":
            c.number_format = '0.00%'
        else:
            c.number_format = '0.00"x"'
        c.font = Font(name=FONT_NAME, size=10, bold=True)
        c.alignment = Alignment(horizontal="right", vertical="center")
    _add_thin_borders(ws_out, 11, 19, 1, 4)

    _auto_fit_columns(ws_out, max_cols=4)
    ws_out.column_dimensions["A"].width = 52


def _write_rtc_fonte_block(ws, row_ta: int, reforma_trib: Dict[str, Any]) -> int:
    """Lastro oficial TRIB-3: calculadoras RTC da Receita Federal + códigos de
    verificação da Portaria Cotec nº 342/2026 (credibilidade na análise BASA)."""
    fonte = (reforma_trib or {}).get("rtc_fonte") or {}
    componentes = fonte.get("componentes") or []
    if not fonte or not componentes:
        return row_ta
    portaria = fonte.get("portaria") or {}
    ws.merge_cells(f"A{row_ta}:G{row_ta}")
    _apply_header_style(
        ws.cell(row=row_ta, column=1),
        "FONTE OFICIAL — CALCULADORA RTC DA RECEITA FEDERAL (PORTARIA COTEC Nº 342/2026)",
        bg_color=COLOR_SUBHEADER_BG, font_size=10,
    )
    row_ta += 1
    start_rf = row_ta
    _apply_text_cell(ws.cell(row=row_ta, column=1), "Componente oficial (repositório)", bold=True)
    _apply_text_cell(ws.cell(row=row_ta, column=2), "Versão", bold=True)
    ws.merge_cells(f"C{row_ta}:E{row_ta}")
    _apply_text_cell(ws.cell(row=row_ta, column=3), "Commit verificado (SHA-1, art. 2º §1º)", bold=True)
    row_ta += 1
    for c in componentes:
        escopo = "" if c.get("em_escopo") else " (fora de escopo)"
        _apply_text_cell(ws.cell(row=row_ta, column=1), f"{c.get('repositorio')}{escopo}")
        _apply_text_cell(ws.cell(row=row_ta, column=2), str(c.get("versao") or "-"))
        ws.merge_cells(f"C{row_ta}:E{row_ta}")
        _apply_text_cell(ws.cell(row=row_ta, column=3), str(c.get("sha1_commit") or "-"))
        row_ta += 1
    _add_thin_borders(ws, start_rf, row_ta - 1, 1, 5)
    notas = [
        f"{portaria.get('titulo', 'Portaria Cotec nº 342/2026')} — {portaria.get('publicacao_dou', '')} — licença MIT.",
        str(fonte.get("verificacao") or ""),
        str(portaria.get("disclaimer_art6") or ""),
    ]
    if fonte.get("ncm_produto"):
        notas.append(
            f"NCM do produto principal: {fonte.get('ncm_produto')} — {fonte.get('ncm_produto_observacao')}"
        )
    elif fonte.get("ncm_produto_observacao"):
        notas.append(str(fonte.get("ncm_produto_observacao")))
    for nota in notas:
        if not nota or nota == "None":
            continue
        ws.merge_cells(f"A{row_ta}:G{row_ta}")
        cell_n = ws.cell(row=row_ta, column=1)
        cell_n.value = nota
        cell_n.font = Font(name=FONT_NAME, size=9, italic=True)
        cell_n.alignment = Alignment(wrap_text=True)
        row_ta += 1
    return row_ta + 1


def generate_viability_xlsx(result: Dict[str, Any], inputs: Any) -> BytesIO:
    """Gera um arquivo XLSX com memória de cálculo bancária auditável completa."""
    wb = openpyxl.Workbook()
    wb.remove(wb.active)

    # Extrai namespaces do resultado
    indicadores = result.get("indicadores_viabilidade", {})
    usos_fontes = result.get("usos_e_fontes", {})
    resumo_inv = result.get("resumo_investimento", {})
    enquadramento = result.get("enquadramento_e_financiadores", {})
    solvencia = result.get("solvencia_bancaria", {})
    dre = result.get("dre_detalhada", {})
    fc = result.get("fluxo_caixa_detalhado", {})
    cronograma_div = result.get("cronograma_divida", [])
    capa = result.get("capa_documento", {})
    projecao = result.get("projecao_anual", {})
    capital_giro = result.get("capital_giro_detalhado", {})
    embalagem = result.get("embalagem_detalhada", {})
    det_capex = result.get("detalhamento_capex", {})
    det_pessoal = result.get("detalhamento_pessoal", {})
    cronograma_mensal = result.get("cronograma_mensal_divida", [])
    fleuriet = result.get("fleuriet_mensal", {})
    estresse = result.get("analise_estresse", {})
    split_realizado = result.get("usos_fontes_split_realizado", {})
    analise_trib = result.get("analise_regime_tributario", {})
    reforma_trib = result.get("reforma_tributaria_consumo", {})
    auditoria = result.get("auditoria_grafo", {})

    # 0. ABA CAPA (Carta Consulta — seção 1 do documento legado)
    ws_capa = wb.create_sheet(title="Capa")
    ws_capa.views.sheetView[0].showGridLines = False

    ws_capa.merge_cells("A1:E1")
    _apply_header_style(ws_capa["A1"], "GOVERNO DO ESTADO DO TOCANTINS • PLATAFORMA DESENVOLVE TO", bg_color=COLOR_HEADER_BG, font_size=13)
    ws_capa.row_dimensions[1].height = 28
    ws_capa.merge_cells("A2:E2")
    _apply_header_style(ws_capa["A2"], "CARTA CONSULTA — PROJETO DE VIABILIDADE ECONÔMICO-FINANCEIRA", bg_color=COLOR_SUBHEADER_BG, font_size=11)
    ws_capa.row_dimensions[2].height = 22

    razao_capa = getattr(inputs, "razao_social", "Duty Indústria e Comércio de Charque Ltda")
    municipio_capa = getattr(inputs, "municipio", "Palmas")
    uf_capa = getattr(inputs, "uf", "TO")
    produto_capa = getattr(inputs, "produto_principal", "Charque (kg)")

    capa_rows = [
        ("Programa de Fomento:", capa.get("programa_fomento", getattr(inputs, "programa_fomento", "FNO"))),
        ("Local do Documento:", capa.get("local_documento", getattr(inputs, "local_documento", "Palmas/TO"))),
        ("Data do Documento:", capa.get("data_documento") or getattr(inputs, "data_documento", "") or "-"),
        ("Proponente / Razão Social:", razao_capa),
        ("Município / UF:", f"{municipio_capa} - {uf_capa}"),
        ("Produto Principal:", produto_capa),
        ("Investimento Total (R$):", resumo_inv.get("inv_total_empreendimento_rs", 0.0)),
        ("Financiamento Solicitado (R$):", usos_fontes.get("financiamento_fomento_rs", 0.0)),
    ]
    row_idx = 4
    for label, val in capa_rows:
        _apply_text_cell(ws_capa.cell(row=row_idx, column=1), label, bold=True)
        ws_capa.merge_cells(f"B{row_idx}:E{row_idx}")
        c_val = ws_capa.cell(row=row_idx, column=2)
        if isinstance(val, (int, float)):
            _apply_currency_cell(c_val, val)
        else:
            _apply_text_cell(c_val, str(val))
        row_idx += 1

    row_idx += 1
    ws_capa[f"A{row_idx}"] = "GARANTIAS OFERECIDAS"
    ws_capa[f"A{row_idx}"].font = Font(name=FONT_NAME, size=11, bold=True, color=COLOR_HEADER_BG)
    row_idx += 1
    garantias = capa.get("garantias_oferecidas") or getattr(inputs, "garantias_oferecidas", [])
    if garantias:
        for g in garantias:
            ws_capa.merge_cells(f"A{row_idx}:E{row_idx}")
            _apply_text_cell(ws_capa.cell(row=row_idx, column=1), f"• {g}")
            row_idx += 1
    else:
        ws_capa.merge_cells(f"A{row_idx}:E{row_idx}")
        _apply_text_cell(ws_capa.cell(row=row_idx, column=1), "• A definir em negociação com o agente financeiro")
        row_idx += 1

    row_idx += 1
    ws_capa.merge_cells(f"A{row_idx}:E{row_idx}")
    cell_legal = ws_capa.cell(row=row_idx, column=1)
    cell_legal.value = (
        "Documento gerado eletronicamente pela Plataforma Desenvolve TO (Tocantins 2045). "
        "Instrumento de apresentação e análise preliminar — não constitui aprovação de "
        "crédito nem garantia de contratação."
    )
    cell_legal.font = Font(name=FONT_NAME, size=9, italic=True)
    cell_legal.alignment = Alignment(wrap_text=True)
    ws_capa.row_dimensions[row_idx].height = 30

    _auto_fit_columns(ws_capa)

    # 0.1 ABA COMO USAR NO BANCO (UX-8 — folha de orientação do proponente,
    # mesmo payload determinístico do HTML/PDF: passos + números-chave)
    ws_guia = wb.create_sheet(title="Como Usar no Banco")
    ws_guia.views.sheetView[0].showGridLines = False

    guia = guia_banco.build_guia_banco(result, inputs, "planilha")
    ws_guia.merge_cells("A1:E1")
    _apply_header_style(
        ws_guia["A1"], "COMO USAR ESTE DOCUMENTO NO BANCO",
        bg_color=COLOR_HEADER_BG, font_size=13,
    )
    ws_guia.row_dimensions[1].height = 28
    ws_guia.merge_cells("A2:E2")
    _apply_header_style(
        ws_guia["A2"], f"Folha de orientação do proponente — {guia['instituicao']}",
        bg_color=COLOR_SUBHEADER_BG, font_size=10, bold=False,
    )
    ws_guia.row_dimensions[2].height = 20

    row_g = 4
    for idx, (titulo, texto) in enumerate(guia["passos"], start=1):
        _apply_text_cell(ws_guia.cell(row=row_g, column=1), f"{idx}. {titulo}", bold=True, color=COLOR_SUBHEADER_BG)
        ws_guia.merge_cells(f"B{row_g}:E{row_g}")
        c_txt = ws_guia.cell(row=row_g, column=2)
        _apply_text_cell(c_txt, texto)
        c_txt.alignment = Alignment(wrap_text=True, vertical="top")
        ws_guia.row_dimensions[row_g].height = 52
        row_g += 1

    row_g += 1
    ws_guia.merge_cells(f"A{row_g}:E{row_g}")
    _apply_header_style(
        ws_guia.cell(row=row_g, column=1),
        "CONHEÇA SEUS NÚMEROS — O QUE O GESTOR VAI PERGUNTAR",
        bg_color=COLOR_SUBHEADER_BG, font_size=10,
    )
    row_g += 1
    for rotulo, valor in guia["numeros"]:
        _apply_text_cell(ws_guia.cell(row=row_g, column=1), rotulo, bold=True)
        ws_guia.merge_cells(f"B{row_g}:E{row_g}")
        _apply_text_cell(ws_guia.cell(row=row_g, column=2), valor)
        row_g += 1

    row_g += 1
    ws_guia.merge_cells(f"A{row_g}:E{row_g}")
    c_aviso = ws_guia.cell(row=row_g, column=1)
    c_aviso.value = guia["aviso"]
    c_aviso.font = Font(name=FONT_NAME, size=9, italic=True)
    c_aviso.alignment = Alignment(wrap_text=True)
    ws_guia.row_dimensions[row_g].height = 30

    _add_thin_borders(ws_guia, 4, row_g - 2, 1, 5)
    _auto_fit_columns(ws_guia)
    ws_guia.column_dimensions["B"].width = 80

    # FILA-XLSX-01 — Camada FAST Standard 02c (abas Inputs/Workings/Outputs,
    # Checks no topo da aba Outputs). Fica entre a folha de orientação e o
    # resumo executivo: posição fixa 2..4, sem tocar as abas bancárias.
    _write_fast_sheets(wb, result, inputs)

    # 1. ABA RESUMO EXECUTIVO
    ws_resumo = wb.create_sheet(title="1. Resumo Executivo")
    ws_resumo.views.sheetView[0].showGridLines = True

    # Título Institucional
    ws_resumo.merge_cells("A1:G1")
    _apply_header_style(ws_resumo["A1"], "GOVERNO DO ESTADO DO TOCANTINS • TOCANTINS 2045", bg_color=COLOR_HEADER_BG, font_size=13)
    ws_resumo.row_dimensions[1].height = 28

    ws_resumo.merge_cells("A2:G2")
    _apply_header_style(ws_resumo["A2"], "PLATAFORMA DESENVOLVE TO — DOSSIÊ DE VIABILIDADE ECONÔMICO-FINANCEIRA", bg_color=COLOR_SUBHEADER_BG, font_size=11)
    ws_resumo.row_dimensions[2].height = 22

    # Dados do Proponente
    row_idx = 4
    ws_resumo[f"A{row_idx}"] = "IDENTIFICAÇÃO DO PROJETO E ENQUADRAMENTO"
    ws_resumo[f"A{row_idx}"].font = Font(name=FONT_NAME, size=11, bold=True, color=COLOR_HEADER_BG)
    row_idx += 1

    razao = getattr(inputs, "razao_social", "Duty Indústria e Comércio de Charque Ltda")
    cnpj = getattr(inputs, "cnpj_ou_cpf", None) or "Sem registro na base"
    municipio = getattr(inputs, "municipio", "Palmas")
    setor = getattr(inputs, "setor", "Indústria / Agroindústria")
    vetor = getattr(inputs, "vetor_tocantins_2045_code", "Diversificação e Sofisticação Econômica")

    info_cadastrais = [
        ("Proponente / Razão Social:", razao),
        ("CNPJ / CPF:", cnpj),
        ("Município / UF:", f"{municipio} - TO"),
        ("Setor de Atividade:", setor),
        ("Vetor Estratégico Tocantins 2045:", vetor),
        ("Fundo Constitucional Aplicável:", enquadramento.get("fundo_constitucional_competente", "FNO (Banco da Amazônia)")),
        ("Enquadramento de Porte Bancário:", enquadramento.get("enquadramento_societario_tributario", "EPP")),
        ("Regime Tributário:", regimes.declaracao(result, inputs)),
    ]

    for label, val in info_cadastrais:
        ws_resumo[f"A{row_idx}"] = label
        ws_resumo[f"A{row_idx}"].font = Font(name=FONT_NAME, size=10, bold=True)
        ws_resumo.merge_cells(f"B{row_idx}:E{row_idx}")
        ws_resumo[f"B{row_idx}"] = str(val)
        ws_resumo[f"B{row_idx}"].font = Font(name=FONT_NAME, size=10)
        row_idx += 1

    row_idx += 1
    # Tabela de KPIs Principais
    ws_resumo[f"A{row_idx}"] = "INDICADORES-CHAVE DE VIABILIDADE ECONÔMICA (KPIs)"
    ws_resumo[f"A{row_idx}"].font = Font(name=FONT_NAME, size=11, bold=True, color=COLOR_HEADER_BG)
    row_idx += 1

    kpi_headers = ["Indicador", "Valor Calculado", "Parâmetro / Benchmark", "Situação"]
    for col_i, h in enumerate(kpi_headers, start=1):
        cell = ws_resumo.cell(row=row_idx, column=col_i)
        _apply_header_style(cell, h, bg_color=COLOR_SUBHEADER_BG, font_size=10)
    ws_resumo.row_dimensions[row_idx].height = 20
    kpi_start_row = row_idx + 1
    row_idx += 1

    vpl = indicadores.get("vpl_liquido_12aa_rs", 0.0)
    tir_pct = indicadores.get("tir_interna_6_anos_pct")
    tir_status = indicadores.get("tir_status") or "ok"
    tir = tir_pct / 100.0 if isinstance(tir_pct, (int, float)) else None
    # FILA-TIR-01: TIRM (MIRR à TMA) — métrica bancária canônica, sempre
    # presente quando o fluxo tem saída negativa e entrada positiva.
    tirm_pct = indicadores.get("tir_modificada_6_anos_pct")
    tirm = tirm_pct / 100.0 if isinstance(tirm_pct, (int, float)) else None
    _TIR_STATUS_LABEL = {"indefinida": "INDEFINIDA", "multiplas_raizes": "AMBÍGUA (múltiplas raízes)"}
    payback = indicadores.get("payback_descontado_anos")
    inv_total = resumo_inv.get("inv_total_empreendimento_rs", usos_fontes.get("usos_total_rs", 0.0))
    finan = usos_fontes.get("financiamento_fomento_rs", 0.0)
    proprio = usos_fontes.get("recursos_proprios_rs", 0.0)

    tma_usada = (result.get("auditoria_grafo") or {}).get("tma_efetiva_aa") or inputs.tma_desconto_anual
    kpis_data = [
        (f"Valor Presente Líquido (VPL a {premissas.tma_usada_pct(result, inputs)} a.a.)", vpl, "currency", "> R$ 0,00", "POSITIVO" if vpl > 0 else "NEGATIVO"),
        (
            ("Taxa Interna de Retorno (TIR Anual)", tir, "percent", f"≥ TMA ({premissas.tma_usada_pct(result, inputs)} a.a.)",
             "ACIMA DA TMA" if tir >= tma_usada else "ABAIXO DA TMA")
            if tir is not None
            else ("Taxa Interna de Retorno (TIR Anual)", _TIR_STATUS_LABEL.get(tir_status, "INDEFINIDA"),
                  "text", f"≥ TMA ({premissas.tma_usada_pct(result, inputs)} a.a.)", "PREJUDICADO — decisão pelo VPL")
        ),
        (
            ("Taxa Interna de Retorno Modificada (TIRM/MIRR Anual)", tirm, "percent",
             "taxa financ./reinvest. = TMA",
             "MÉTRICA CANÔNICA" if tir_status == "multiplas_raizes" else "REFERÊNCIA")
            if tirm is not None
            else ("Taxa Interna de Retorno Modificada (TIRM/MIRR Anual)", "—",
                  "text", "taxa financ./reinvest. = TMA", "NÃO APLICÁVEL")
        ),
        (
            ("Payback Descontado (Retorno do Capital)", f"{payback:.2f} anos", "text",
             "< 6 anos do horizonte", "DENTRO DO PRAZO" if payback <= 6 else "ALTO RISCO")
            if isinstance(payback, (int, float))
            else ("Payback Descontado (Retorno do Capital)", "NÃO ALCANÇADO no horizonte",
                  "text", "< 6 anos do horizonte", "ALTO RISCO")
        ),
        ("Investimento Total do Projeto", inv_total, "currency", "100,0% do orçamento", "EQUILIBRADO"),
        ("Financiamento Solicitado FNO / BASA", finan, "currency", f"{(finan/inv_total*100) if inv_total else 0:.1f}% dos Usos", "A CONFERIR NO BANCO"),
        ("Recursos Próprios (Contrapartida)", proprio, "currency", f"{(proprio/inv_total*100) if inv_total else 0:.1f}% dos Usos", "A COMPROVAR"),
    ]

    for label, val, val_type, bench, status in kpis_data:
        _apply_text_cell(ws_resumo.cell(row=row_idx, column=1), label, bold=True)
        c_val = ws_resumo.cell(row=row_idx, column=2)
        if val_type == "currency":
            _apply_currency_cell(c_val, val, bold=True)
        elif val_type == "percent":
            _apply_percent_cell(c_val, val, bold=True)
        else:
            _apply_text_cell(c_val, str(val), bold=True, align="right")
        _apply_text_cell(ws_resumo.cell(row=row_idx, column=3), bench, align="center")
        c_stat = ws_resumo.cell(row=row_idx, column=4)
        _apply_text_cell(c_stat, status, bold=True, align="center", color=_COR_STATUS.get(status, "EF4444"))
        row_idx += 1

    _add_thin_borders(ws_resumo, kpi_start_row - 1, row_idx - 1, 1, 4)

    # Parecer Bancário
    row_idx += 1
    ws_resumo.merge_cells(f"A{row_idx}:G{row_idx}")
    ws_resumo[f"A{row_idx}"] = "LEITURA INTERNA PRÉ-PROTOCOLO (NÃO É PARECER DO BANCO)"
    ws_resumo[f"A{row_idx}"].font = Font(name=FONT_NAME, size=11, bold=True, color=COLOR_HEADER_BG)
    row_idx += 1

    residuo = solvencia.get("invariante_usos_fontes_residuo_rs", 0.0)
    parecer_box = ws_resumo.cell(row=row_idx, column=1)
    ws_resumo.merge_cells(f"A{row_idx}:G{row_idx+2}")
    tir_txt_parecer = f" e TIR de {tir*100:.2f}% a.a." if tir is not None else " (TIR indefinida/ambígua — decisão pelo VPL)"
    if vpl > 0:
        parecer_texto = (
            f"O VPL é positivo: "
            f"R$ {vpl:,.2f}{tir_txt_parecer} "
            f"A invariante contábil fundamental (Usos == Fontes) foi verificada matematicamente com resíduo exato de R$ {residuo:.2f}. "
            f"VPL positivo não habilita o protocolo: garantias e documentos estão nas abas Check_up BASA e Docs Protocolo."
        )
    else:
        parecer_texto = (
            f"O projeto apresenta VPL de R$ {vpl:,.2f} à TMA adotada — "
            f"abaixo do ponto de corte para viabilidade. Recomenda-se revisar premissas de receita, "
            f"CAPEX e estrutura de capital antes do protocolo. "
            f"A invariante contábil (Usos == Fontes) foi verificada com resíduo de R$ {residuo:.2f}."
        )
    parecer_box.value = parecer_texto
    parecer_box.font = Font(name=FONT_NAME, size=9.5, italic=True)
    parecer_box.alignment = Alignment(wrap_text=True, vertical="top")
    parecer_box.fill = PatternFill(start_color=COLOR_ACCENT_BG, end_color=COLOR_ACCENT_BG, fill_type="solid")

    _auto_fit_columns(ws_resumo)

    # 2. ABA USOS E FONTES
    ws_uf = wb.create_sheet(title="2. Usos e Fontes")
    ws_uf.views.sheetView[0].showGridLines = True

    ws_uf.merge_cells("A1:E1")
    _apply_header_style(ws_uf["A1"], "QUADRO DE USOS E FONTES DO INVESTIMENTO (AUDITORIA BANCÁRIA)", bg_color=COLOR_HEADER_BG, font_size=12)
    ws_uf.row_dimensions[1].height = 24

    uf_headers = ["Item de Investimento / Destinação", "Total Previsto (R$)", "Financiamento FNO (R$)", "Recursos Próprios (R$)", "% Participação"]
    for col_i, h in enumerate(uf_headers, start=1):
        _apply_header_style(ws_uf.cell(row=3, column=col_i), h, bg_color=COLOR_SUBHEADER_BG, font_size=10)
    ws_uf.row_dimensions[3].height = 20

    obras = getattr(inputs, "obras_civis_total_rs", 134221.86)
    maquinas = getattr(inputs, "maquinas_equipamentos_total_rs", 78623.50)
    moveis = getattr(inputs, "moveis_utensilios_total_rs", 8064.00)
    total_fixo = resumo_inv.get("inv_fixo_total_rs", obras + maquinas + moveis)
    usos_totais = usos_fontes.get("usos_total_rs", inv_total)
    giro_necessario = usos_totais - total_fixo

    pct_fno = getattr(inputs, "pct_financiamento_fomento", 0.80)
    uf_rows = [
        ("1. Obras Civis e Instalações Industriais", obras, obras * pct_fno, obras * (1.0 - pct_fno), obras / usos_totais if usos_totais else 0),
        ("2. Máquinas e Equipamentos de Produção", maquinas, maquinas * pct_fno, maquinas * (1.0 - pct_fno), maquinas / usos_totais if usos_totais else 0),
        ("3. Móveis, Utensílios e Informática", moveis, moveis * pct_fno, moveis * (1.0 - pct_fno), moveis / usos_totais if usos_totais else 0),
        ("Subtotal Investimento Fixo (CAPEX)", total_fixo, total_fixo * pct_fno, total_fixo * (1.0 - pct_fno), total_fixo / usos_totais if usos_totais else 0),
        ("4. Necessidade de Capital de Giro e Projeto", giro_necessario, finan - (total_fixo * pct_fno), proprio - (total_fixo * (1.0 - pct_fno)), giro_necessario / usos_totais if usos_totais else 0),
        ("TOTAL DOS USOS DO PROJETO", usos_totais, finan, proprio, 1.0),
    ]

    for i, (item, tot, f_val, p_val, pct) in enumerate(uf_rows, start=4):
        is_bold = "Subtotal" in item or "TOTAL" in item
        _apply_text_cell(ws_uf.cell(row=i, column=1), item, bold=is_bold)
        _apply_currency_cell(ws_uf.cell(row=i, column=2), tot, bold=is_bold)
        _apply_currency_cell(ws_uf.cell(row=i, column=3), f_val, bold=is_bold)
        _apply_currency_cell(ws_uf.cell(row=i, column=4), p_val, bold=is_bold)
        _apply_percent_cell(ws_uf.cell(row=i, column=5), pct, bold=is_bold)

    _add_thin_borders(ws_uf, 3, 9, 1, 5)

    # Invariante Check
    ws_uf.cell(row=11, column=1).value = "Invariante Contábil de Equilíbrio:"
    ws_uf.cell(row=11, column=1).font = Font(name=FONT_NAME, size=10, bold=True)
    c_check = ws_uf.cell(row=11, column=2)
    c_check.value = "Usos - Fontes = R$ 0,00 (PERFEITO)" if abs(residuo) < 0.01 else f"DIFERENÇA: R$ {residuo:.2f}"
    c_check.font = Font(name=FONT_NAME, size=10, bold=True, color=COLOR_GREEN_TXT if abs(residuo) < 0.01 else "EF4444")

    # Split investimento realizado x a realizar (origem de recursos — seção 2 do legado)
    if split_realizado:
        ws_uf.cell(row=13, column=1).value = "ORIGEM DE RECURSOS — REALIZADO x A REALIZAR"
        ws_uf.cell(row=13, column=1).font = Font(name=FONT_NAME, size=10, bold=True, color=COLOR_HEADER_BG)
        for col_i, h in enumerate(["", "Realizado (R$)", "A Realizar (R$)"], start=1):
            if h:
                _apply_header_style(ws_uf.cell(row=14, column=col_i), h, bg_color=COLOR_SUBHEADER_BG, font_size=9)
        _apply_text_cell(ws_uf.cell(row=15, column=1), "Usos", bold=True)
        _apply_currency_cell(ws_uf.cell(row=15, column=2), split_realizado.get("usos_realizado_rs", 0.0))
        _apply_currency_cell(ws_uf.cell(row=15, column=3), split_realizado.get("usos_a_realizar_rs", 0.0))
        _apply_text_cell(ws_uf.cell(row=16, column=1), "Fontes", bold=True)
        _apply_currency_cell(ws_uf.cell(row=16, column=2), split_realizado.get("fontes_realizado_rs", 0.0))
        _apply_currency_cell(ws_uf.cell(row=16, column=3), split_realizado.get("fontes_a_realizar_rs", 0.0))
        _add_thin_borders(ws_uf, 14, 16, 1, 3)

    _auto_fit_columns(ws_uf)

    # 3. ABA DRE PROJETADA (6 ANOS)
    ws_dre = wb.create_sheet(title="3. DRE 6 Anos")
    ws_dre.views.sheetView[0].showGridLines = True

    ws_dre.merge_cells("A1:G1")
    _apply_header_style(ws_dre["A1"], "DEMONSTRAÇÃO DO RESULTADO DO EXERCÍCIO PROJETADA (DRE - 6 ANOS)", bg_color=COLOR_HEADER_BG, font_size=12)
    ws_dre.row_dimensions[1].height = 24

    anos = dre.get("anos", [1, 2, 3, 4, 5, 6])
    dre_headers = ["Conta da DRE"] + [f"Ano {a} (R$)" for a in anos]
    for col_i, h in enumerate(dre_headers, start=1):
        _apply_header_style(ws_dre.cell(row=3, column=col_i), h, bg_color=COLOR_SUBHEADER_BG, font_size=10)
    ws_dre.row_dimensions[3].height = 20

    # BL-04: DRE fechada verticalmente (ROL - CPV = Lucro Bruto; Lucro Bruto -
    # Desp. Operacionais [incl. juros] = Lucro Operacional Líquido; - CSLL - IRPJ = LL).
    # Depreciação (já no CPV), Juros (já em Desp. Op.), EBIT e EBITDA real saem no
    # bloco de conciliação abaixo, evitando subtração duplicada na coluna.
    lol_serie = dre.get("lucro_operacional_liquido_rs") or [
        round(float(lb or 0) - float(do or 0), 2)
        for lb, do in zip(
            dre.get("lucro_bruto_rs", []),
            dre.get("despesas_operacionais_rs", []),
        )
    ]
    ebit_serie = dre.get("ebit_lajir_rs") or dre.get("ebitda_lajida_rs", [])
    ebitda_real_serie = dre.get("ebitda_lajida_real_rs") or [
        round(float(eb or 0) + float(dp or 0), 2)
        for eb, dp in zip(ebit_serie, dre.get("depreciacao_fiscal_rs", []))
    ]

    dre_mapping = [
        ("Receita Operacional Bruta (ROB)", dre.get("receita_bruta_rs", []), False),
        ("(-) Deduções Tributárias sobre Vendas", dre.get("deducoes_tributarias_rs", []), False),
        ("(=) Receita Operacional Líquida (ROL)", dre.get("receita_liquida_rs", []), True),
        ("(-) Custo dos Produtos Vendidos (CPV, incl. Depreciação)", dre.get("custo_produtos_vendidos_rs", []), False),
        ("(=) Lucro Bruto", dre.get("lucro_bruto_rs", []), True),
        ("(-) Despesas Operacionais e Financeiras (incl. Juros FNO)", dre.get("despesas_operacionais_rs", []), False),
        ("(=) Lucro Operacional Líquido (LAIR antes da CSLL)", lol_serie, True),
        ("(-) CSLL", dre.get("csll_rs", []), False),
        ("(-) IRPJ", dre.get("irpj_rs", []), False),
        ("(=) LUCRO LÍQUIDO DO EXERCÍCIO", dre.get("lucro_liquido_rs", []), True),
    ]

    curr_row = 4
    for label, serie, is_bold in dre_mapping:
        _apply_text_cell(ws_dre.cell(row=curr_row, column=1), label, bold=is_bold)
        for col_idx, val in enumerate(serie, start=2):
            _apply_currency_cell(ws_dre.cell(row=curr_row, column=col_idx), val, bold=is_bold)
        curr_row += 1

    _add_thin_borders(ws_dre, 3, curr_row - 1, 1, 1 + len(anos))

    curr_row += 1
    ws_dre.merge_cells(start_row=curr_row, start_column=1, end_row=curr_row, end_column=1 + len(anos))
    _apply_header_style(
        ws_dre.cell(row=curr_row, column=1),
        "CONCILIAÇÃO OPERACIONAL — ITENS JÁ INCLUSOS NA DRE ACIMA (MEMO)",
        bg_color=COLOR_SUBHEADER_BG,
        font_size=10,
    )
    curr_row += 1
    memo_start = curr_row
    memo_mapping = [
        ("(Memo) Depreciação Fiscal (inclusa no CPV)", dre.get("depreciacao_fiscal_rs", []), False),
        ("(Memo) Juros do Financiamento FNO (inclusos nas Desp. Operacionais)", dre.get("juros_financiamento_fno_rs", []), False),
        ("(Memo) EBIT / LAJIR (Lucro Bruto − Desp. Comerciais e Adm.)", ebit_serie, True),
        ("(Memo) EBITDA / LAJIDA Real (EBIT + Depreciação)", ebitda_real_serie, True),
    ]
    for label, serie, is_bold in memo_mapping:
        _apply_text_cell(ws_dre.cell(row=curr_row, column=1), label, bold=is_bold)
        for col_idx, val in enumerate(serie, start=2):
            _apply_currency_cell(ws_dre.cell(row=curr_row, column=col_idx), val, bold=is_bold)
        curr_row += 1

    _add_thin_borders(ws_dre, memo_start - 1, curr_row - 1, 1, 1 + len(anos))
    _auto_fit_columns(ws_dre)

    # 4. ABA FLUXO DE CAIXA LIVRE
    ws_fc = wb.create_sheet(title="4. Fluxo de Caixa")
    ws_fc.views.sheetView[0].showGridLines = True

    ws_fc.merge_cells("A1:G1")
    _apply_header_style(ws_fc["A1"], "FLUXO DE CAIXA PROJETADO DO HORIZONTE DE 6 ANOS", bg_color=COLOR_HEADER_BG, font_size=12)
    ws_fc.row_dimensions[1].height = 24

    fc_anos = fc.get("anos", [1, 2, 3, 4, 5, 6])
    fc_headers = ["Linha do Fluxo de Caixa"] + [f"Ano {a} (R$)" for a in fc_anos]
    for col_i, h in enumerate(fc_headers, start=1):
        _apply_header_style(ws_fc.cell(row=3, column=col_i), h, bg_color=COLOR_SUBHEADER_BG, font_size=10)
    ws_fc.row_dimensions[3].height = 20

    from src.documents import csll_provisionada

    csll_prov = csll_provisionada(fc)
    fc_mapping = [
        ("A1. Lucro Líquido", fc.get("lucro_liquido_fc_rs", []), False),
        ("A2. (+) Depreciação", fc.get("depreciacao_fc_rs", []), False),
        ("A3. (+) IRPJ Provisionado", fc.get("irpj_provisionado_fc_rs", []), False),
        *([("A3b. (+) CSLL Provisionada", csll_prov, False)] if csll_prov else []),
        (f"Geração Operacional de Caixa (A1+A2+A3{'+A3b' if csll_prov else ''})",
         fc.get("geracao_operacional_caixa_rs", []), True),
        ("A4. (+) Financiamento do Ativo Fixo", fc.get("financiamento_fixo_fc_rs", []), False),
        ("A5. (+) Liberação de Capital de Giro", fc.get("var_cap_giro_liberacao_fc_rs", []), False),
        ("A6. (+) Aporte de Capital Próprio", fc.get("aporte_proprio_fc_rs", []), False),
        ("Recebimentos Totais do Período", fc.get("recebimentos_totais_fc_rs", []), True),
        ("B1. (-) Aquisição de Ativo Fixo (incl. projeto)", fc.get("aquisicao_ativo_fixo_fc_rs", []), False),
        *([("B1b. (-) Tarifas do BASA", fc["tarifas_basa_fc_rs"], False)] if any(fc.get("tarifas_basa_fc_rs") or []) else []),
        ("B2. (-) Amortização do Financiamento", fc.get("amortizacao_fc_rs", []), False),
        ("B3. (-) IRPJ Pago", fc.get("ir_pago_rs", []), False),
        ("B3b. (-) CSLL Paga", fc.get("csll_pago_rs", []), False),
        ("B3c. (-) Imposto do Último Ano, a Vencer", fc.get("imposto_a_vencer_rs", []), False),
        ("B4. (-) Variação Positiva do Capital de Giro", fc.get("var_cap_giro_aplicacao_fc_rs", []), False),
        ("(-) Pagamentos Totais do Período", fc.get("pagamentos_totais_fc_rs", []), True),
        ("(=) Saldo de Caixa Líquido Anual", fc.get("saldo_caixa_liquido_anual_rs", []), True),
        ("Saldo de Caixa Acumulado", fc.get("saldo_caixa_acumulado_rs", []), True),
        ("Ponto de Equilíbrio Operacional — PEO (R$)", projecao.get("peo_rs", []), False),
        ("Ponto de Equilíbrio Financeiro — PEF (R$)", projecao.get("pef_rs", []), False),
    ]

    curr_row = 4
    for label, serie, is_bold in fc_mapping:
        _apply_text_cell(ws_fc.cell(row=curr_row, column=1), label, bold=is_bold)
        for col_idx, val in enumerate(serie, start=2):
            if label.startswith("Ponto de Equilíbrio") and isinstance(val, (int, float)) and val < 0:
                _apply_text_cell(ws_fc.cell(row=curr_row, column=col_idx), "não há", align="right")
            else:
                _apply_currency_cell(ws_fc.cell(row=curr_row, column=col_idx), val, bold=is_bold)
        curr_row += 1

    for label, serie in [
        ("PEO equivalente (kg/mês)", indicadores.get("peo_equivalente_kg_mes", [])),
        ("PEF equivalente (kg/mês)", indicadores.get("pef_equivalente_kg_mes", [])),
    ]:
        _apply_text_cell(ws_fc.cell(row=curr_row, column=1), label)
        for col_idx, val in enumerate(serie, start=2):
            if isinstance(val, (int, float)) and val < 0:
                _apply_text_cell(ws_fc.cell(row=curr_row, column=col_idx), "não há", align="right")
            else:
                _apply_number_cell(ws_fc.cell(row=curr_row, column=col_idx), val)
        curr_row += 1
    _apply_text_cell(ws_fc.cell(row=curr_row + 1, column=1), "VP dos Fluxos Descontados à TMA:", bold=True)
    _apply_currency_cell(ws_fc.cell(row=curr_row + 1, column=2), indicadores.get("vp_fluxos_descontados_rs", 0.0), bold=True)
    _apply_text_cell(ws_fc.cell(row=curr_row + 2, column=1), "Payback Descontado:", bold=True)
    _pb_fc = indicadores.get("payback_descontado_anos")
    if isinstance(_pb_fc, (int, float)):
        _apply_number_cell(ws_fc.cell(row=curr_row + 2, column=2), _pb_fc, number_format='0.00 "anos"', bold=True)
    else:
        _apply_text_cell(ws_fc.cell(row=curr_row + 2, column=2), "não alcançado no horizonte", bold=True, align="right")

    _add_thin_borders(ws_fc, 3, curr_row - 1, 1, 1 + len(fc_anos))
    _auto_fit_columns(ws_fc)

    # 5. ABA SERVIÇO DA DÍVIDA FNO
    ws_div = wb.create_sheet(title="5. Cronograma da Dívida")
    ws_div.views.sheetView[0].showGridLines = True

    ws_div.merge_cells("A1:F1")
    _apply_header_style(ws_div["A1"], "CRONOGRAMA DE AMORTIZAÇÃO E SERVIÇO DA DÍVIDA FNO / BANCO DA AMAZÔNIA", bg_color=COLOR_HEADER_BG, font_size=12)
    ws_div.row_dimensions[1].height = 24

    div_headers = ["Período / Ano", "Saldo Devedor Inicial (R$)", "Juros Anuais FNO (R$)", "Amortização Principal (R$)", "Serviço Total da Dívida (R$)", "Saldo Devedor Final (R$)"]
    for col_i, h in enumerate(div_headers, start=1):
        _apply_header_style(ws_div.cell(row=3, column=col_i), h, bg_color=COLOR_SUBHEADER_BG, font_size=10)
    ws_div.row_dimensions[3].height = 20

    curr_row = 4
    for d in cronograma_div:
        ano = d.get("ano", 0)
        _apply_text_cell(ws_div.cell(row=curr_row, column=1), f"Ano {ano}", bold=True, align="center")
        _apply_currency_cell(ws_div.cell(row=curr_row, column=2), d.get("saldo_devedor_inicial_rs", 0.0))
        _apply_currency_cell(ws_div.cell(row=curr_row, column=3), d.get("juros_fno_rs", 0.0))
        _apply_currency_cell(ws_div.cell(row=curr_row, column=4), d.get("amortizacao_principal_rs", 0.0))
        _apply_currency_cell(ws_div.cell(row=curr_row, column=5), d.get("servico_total_divida_rs", 0.0), bold=True)
        _apply_currency_cell(ws_div.cell(row=curr_row, column=6), d.get("saldo_devedor_final_rs", 0.0))
        curr_row += 1

    if curr_row > 4:
        _add_thin_borders(ws_div, 3, curr_row - 1, 1, 6)

    _auto_fit_columns(ws_div)

    # 6. ABA SOLVÊNCIA BANCÁRIA (ICSD)
    ws_solv = wb.create_sheet(title="6. Solvência Bancária (ICSD)")
    ws_solv.views.sheetView[0].showGridLines = True

    ws_solv.merge_cells("A1:E1")
    _apply_header_style(ws_solv["A1"], "ANÁLISE DE SOLVÊNCIA BANCÁRIA E COBERTURA DO SERVIÇO DA DÍVIDA", bg_color=COLOR_HEADER_BG, font_size=12)
    ws_solv.row_dimensions[1].height = 24

    solv_headers = ["Ano", "Índice ICSD (x)", "Mínimo Exigido", "Margem EBIT (%)", "Parecer do Comitê de Risco"]
    for col_i, h in enumerate(solv_headers, start=1):
        _apply_header_style(ws_solv.cell(row=3, column=col_i), h, bg_color=COLOR_SUBHEADER_BG, font_size=10)
    ws_solv.row_dimensions[3].height = 20

    icsd_list = solvencia.get("icsd_ano_a_ano", [])
    m_ebitda = solvencia.get("margem_ebitda_media_pct", 0.0)
    curr_row = 4
    for idx, icsd in enumerate(icsd_list, start=1):
        _apply_text_cell(ws_solv.cell(row=curr_row, column=1), f"Ano {idx}", bold=True, align="center")
        c_icsd = ws_solv.cell(row=curr_row, column=2)
        if isinstance(icsd, (int, float)):
            c_icsd.value = f"{icsd:.2f}x"
        else:
            c_icsd.value = "-"
        c_icsd.font = Font(name=FONT_NAME, size=10, bold=True)
        c_icsd.alignment = Alignment(horizontal="center", vertical="center")

        piso = (solvencia.get("politica") or {}).get("piso_dscr", 1.30)
        _apply_text_cell(ws_solv.cell(row=curr_row, column=3), f"{piso:.2f}x", align="center")
        _apply_text_cell(ws_solv.cell(row=curr_row, column=4), f"{m_ebitda:.1f}%", align="center")

        c_status = ws_solv.cell(row=curr_row, column=5)
        if not isinstance(icsd, (int, float)):
            status_txt = "Sem dívida no período"
            st_color = COLOR_GREEN_TXT
        else:
            status_txt = "Excelente (ICSD >= 1.30)" if icsd >= 1.3 else "Adequado (ICSD >= 1.15)" if icsd >= 1.15 else "Atenção (ICSD < 1.15)"
            st_color = COLOR_GREEN_TXT if icsd >= 1.15 else "EF4444"
        _apply_text_cell(c_status, status_txt, bold=True, align="center", color=st_color)
        curr_row += 1

    if curr_row > 4:
        _add_thin_borders(ws_solv, 3, curr_row - 1, 1, 5)

    # Indicador oficial BASA (GAP-02 / DIV-02): comprometimento da disponibilidade bruta ≤ 70% (1,43×) / PRONAF ≤ 80% (1,25×)
    ck = result.get("checkup_basa") or checkup_basa.build_checkup_basa(result, inputs)
    comp_max = ck.get("comprometimento_maximo_pct")
    teto_comp = ck.get("teto_comprometimento_pct", 70.0)
    dscr_basa = ck.get("dscr_minimo_basa_equivalente", 1.43)
    ver_comp = (ck.get("travas_por_codigo") or {}).get("comprometimento_disponibilidade_bruta", {}).get("veredito", "-")
    row_basa = max(curr_row + 2, 12)
    ws_solv.merge_cells(f"A{row_basa}:E{row_basa}")
    _apply_header_style(
        ws_solv.cell(row=row_basa, column=1),
        "TRAVA OFICIAL BASA — COMPROMETIMENTO DA DISPONIBILIDADE BRUTA (CAP_PAG / PRONAF)",
        bg_color=COLOR_SUBHEADER_BG, font_size=10,
    )
    row_basa += 1
    _apply_text_cell(ws_solv.cell(row=row_basa, column=1), "Comprometimento BASA (máx.)", bold=True)
    _apply_text_cell(
        ws_solv.cell(row=row_basa, column=2),
        f"{comp_max:.2f}%" if isinstance(comp_max, (int, float)) else "-",
        bold=True, align="center",
    )
    _apply_text_cell(ws_solv.cell(row=row_basa, column=3), f"<= {teto_comp:.0f}% (DSCR >= {dscr_basa:.2f}x)", align="center")
    _apply_text_cell(ws_solv.cell(row=row_basa, column=4), str(ck.get("modalidade", "FNO_EMPRESARIAL")), align="center")
    _apply_text_cell(
        ws_solv.cell(row=row_basa, column=5), str(ver_comp), bold=True, align="center",
        color=COLOR_GREEN_TXT if ver_comp == "OK" else "EF4444",
    )
    _add_thin_borders(ws_solv, row_basa - 1, row_basa, 1, 5)

    if solvencia.get("deducao_scr_ativa"):
        row_scr_note = row_basa + 2
        ws_solv.merge_cells(f"A{row_scr_note}:E{row_scr_note}")
        serv_prev = solvencia.get("servico_divida_previa_scr_rs") or []
        _apply_text_cell(
            ws_solv.cell(row=row_scr_note, column=1),
            (
                f"Nota SCR (GAP-05): Serviço anual da dívida prévia SCR deduzido do CFADS/CAPAG "
                f"(total horizonte: R$ {sum(float(x or 0.0) for x in serv_prev):,.2f} — ver aba 'Quadro SCR')."
            ),
            bold=True,
            color=COLOR_HEADER_BG,
        )

    _auto_fit_columns(ws_solv)

    # 6b. ABA CHECK_UP BASA (12 Travas Oficiais — GAP-02)
    ws_ck = wb.create_sheet(title="Check_up BASA")
    ws_ck.views.sheetView[0].showGridLines = True

    ws_ck.merge_cells("A1:F1")
    _apply_header_style(
        ws_ck["A1"],
        "CHECK_UP BASA — 12 TRAVAS OFICIAIS DE CRÉDITO (PLANILHA PROJETO ECONÔMICO / PRONAF)",
        bg_color=COLOR_HEADER_BG, font_size=12,
    )
    ws_ck.row_dimensions[1].height = 24

    ws_ck.merge_cells("A2:F2")
    _apply_header_style(
        ws_ck["A2"],
        (
            f"Modalidade: {ck.get('modalidade', 'FNO_EMPRESARIAL')} | "
            f"Teto Comprometimento: <= {teto_comp:.0f}% (DSCR >= {dscr_basa:.2f}x) | "
            f"Status Geral: {ck.get('status_geral', '-')} | "
            f"OK: {ck.get('contadores', {}).get('ok', 0)} · "
            f"Alertas: {ck.get('contadores', {}).get('alerta', 0)} · "
            f"Não Conformes: {ck.get('contadores', {}).get('nao_conforme', 0)}"
        ),
        bg_color=COLOR_SUBHEADER_BG, font_size=10, bold=False,
    )
    ws_ck.row_dimensions[2].height = 20

    ck_headers = ["#", "Indicador Oficial (Check_up)", "Valor Apurado", "Critério Oficial BASA", "Veredito", "Observação Técnica"]
    for col_i, h in enumerate(ck_headers, start=1):
        _apply_header_style(ws_ck.cell(row=4, column=col_i), h, bg_color=COLOR_SUBHEADER_BG, font_size=10)
    ws_ck.row_dimensions[4].height = 20

    ck_row = 5
    for tr in ck.get("travas") or []:
        _apply_text_cell(ws_ck.cell(row=ck_row, column=1), str(tr.get("numero", "")), bold=True, align="center")
        _apply_text_cell(ws_ck.cell(row=ck_row, column=2), str(tr.get("indicador", "")), bold=True)
        _apply_text_cell(ws_ck.cell(row=ck_row, column=3), str(tr.get("valor_formatado", "-")), align="center")
        _apply_text_cell(ws_ck.cell(row=ck_row, column=4), str(tr.get("criterio_oficial", "")))
        st_tr = str(tr.get("status", ""))
        ver_tr = str(tr.get("veredito", ""))
        ver_color = (
            COLOR_GREEN_TXT if st_tr == "OK"
            else COLOR_GOLD if st_tr == "ALERTA"
            else "EF4444" if st_tr == "NAO_CONFORME"
            else "475569"
        )
        _apply_text_cell(ws_ck.cell(row=ck_row, column=5), ver_tr, bold=True, align="center", color=ver_color)
        c_obs = ws_ck.cell(row=ck_row, column=6)
        _apply_text_cell(c_obs, str(tr.get("observacao", "")))
        c_obs.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
        ws_ck.row_dimensions[ck_row].height = 28
        ck_row += 1

    _add_thin_borders(ws_ck, 4, ck_row - 1, 1, 6)

    pronaf_info = ck.get("pronaf") or {}
    if pronaf_info.get("ativo"):
        ck_row += 1
        ws_ck.merge_cells(f"A{ck_row}:F{ck_row}")
        c_pr = ws_ck.cell(row=ck_row, column=1)
        cr_obs = pronaf_info.get("custo_receita_observado_pct")
        c_pr.value = (
            f"Regras PRONAF (Manual Consolidado V1.1, p. 26): Comprometimento <= 80% (DSCR >= 1,25x) | "
            f"Custo/Receita observado: {cr_obs:.2f}% (teto <= 60%) | Reinversão de lucro não permitida."
            if isinstance(cr_obs, (int, float))
            else "Regras PRONAF (Manual Consolidado V1.1, p. 26): Comprometimento <= 80% | Custo/Receita <= 60% | Reinversão de lucro não permitida."
        )
        c_pr.font = Font(name=FONT_NAME, size=9, italic=True, color=COLOR_HEADER_BG)

    ck_row += 1
    ws_ck.merge_cells(f"A{ck_row}:F{ck_row}")
    c_src = ws_ck.cell(row=ck_row, column=1)
    c_src.value = f"Fonte normativa: {ck.get('fonte_normativa', '')}"
    c_src.font = Font(name=FONT_NAME, size=9, italic=True)

    _auto_fit_columns(ws_ck, max_cols=6)
    ws_ck.column_dimensions["A"].width = 6
    ws_ck.column_dimensions["B"].width = 38
    ws_ck.column_dimensions["D"].width = 40
    ws_ck.column_dimensions["F"].width = 60

    # 6c. ABA QUADRO SCR — Endividamento Prévio (12 Colunas Oficiais) & Restritivos (GAP-05)
    scr_data = result.get("endividamento_scr")
    if not isinstance(scr_data, dict):
        scr_data = endividamento_scr.avaliar_endividamento_scr(
            getattr(inputs, "dividas_existentes_scr", None),
            getattr(inputs, "restritivos", None),
            scr_data_base=getattr(inputs, "scr_data_base", None),
            autorizacao_scr_assinada=getattr(inputs, "autorizacao_scr_assinada", None),
            data_protocolo_ref=getattr(inputs, "data_documento", None) or None,
            deduzir_divida_previa_cfads=bool(getattr(inputs, "deduzir_divida_previa_cfads", True)),
        )
    scr_resumo = scr_data.get("resumo") or {}
    scr_rest = scr_data.get("restritivos") or {}
    scr_dividas = scr_data.get("dividas") or []

    ws_scr = wb.create_sheet(title="Quadro SCR")
    ws_scr.views.sheetView[0].showGridLines = True

    ws_scr.merge_cells("A1:O1")
    _apply_header_style(
        ws_scr["A1"],
        "QUADRO DE ENDIVIDAMENTO — SCR (12 COLUNAS OFICIAIS BASA) E RESTRITIVOS NA DATA DO PROTOCOLO",
        bg_color=COLOR_HEADER_BG, font_size=12,
    )
    ws_scr.row_dimensions[1].height = 24

    ws_scr.merge_cells("A2:O2")
    _apply_header_style(
        ws_scr["A2"],
        (
            f"Data-Base SCR: {scr_data.get('scr_data_base') or 'Não informada'} | "
            f"Contratos: {scr_resumo.get('qtd_contratos', 0)} (BASA: {scr_resumo.get('qtd_contratos_basa', 0)}) | "
            f"Saldo Devedor Total: R$ {float(scr_resumo.get('saldo_devedor_total_rs') or 0.0):,.2f} | "
            f"Dedução CFADS/CAPAG: {'ATIVA' if scr_data.get('deduzir_divida_previa_cfads') else 'INATIVA'} | "
            f"Restritivos: {'BLOQUEADO' if scr_rest.get('bloqueado_protocolo') else 'APTO'}"
        ),
        bg_color=COLOR_SUBHEADER_BG, font_size=10, bold=False,
    )
    ws_scr.row_dimensions[2].height = 20

    scr_headers = [
        "BANCO",
        "Nº CONTRATO",
        "VALOR (R$)",
        "TAXA DE JUROS (% a.a.)",
        "FINALIDADE",
        "IMÓVEL OBJETO DO CRÉDITO",
        "GARANTIAS VINCULADAS",
        "NÚMERO DE PARCELAS",
        "VALOR DA PARCELA (R$)",
        "DATA PRÓX. PARCELA",
        "SALDO DEVEDOR (R$)",
        "DATA VENCIMENTO FINAL",
        "BASA (S/N)",
        "VENCIDO (R$)",
        "PREJUÍZO (R$)",
    ]
    for col_i, h in enumerate(scr_headers, start=1):
        _apply_header_style(ws_scr.cell(row=4, column=col_i), h, bg_color=COLOR_SUBHEADER_BG, font_size=9)
    ws_scr.row_dimensions[4].height = 22

    scr_row = 5
    if scr_dividas:
        for d in scr_dividas:
            _apply_text_cell(ws_scr.cell(row=scr_row, column=1), str(d.get("banco") or "-"), bold=True)
            _apply_text_cell(ws_scr.cell(row=scr_row, column=2), str(d.get("num_contrato") or "-"), align="center")
            _apply_currency_cell(ws_scr.cell(row=scr_row, column=3), float(d.get("valor_contratado_rs") or 0.0))
            _apply_percent_cell(ws_scr.cell(row=scr_row, column=4), float(d.get("taxa_juros") or 0.0) / 100.0)
            _apply_text_cell(ws_scr.cell(row=scr_row, column=5), str(d.get("finalidade") or "-"))
            _apply_text_cell(ws_scr.cell(row=scr_row, column=6), str(d.get("imovel_objeto") or "-"))
            _apply_text_cell(ws_scr.cell(row=scr_row, column=7), str(d.get("garantias_vinculadas") or "-"))
            c_np = ws_scr.cell(row=scr_row, column=8)
            c_np.value = int(d.get("num_parcelas") or 0)
            c_np.alignment = Alignment(horizontal="center", vertical="center")
            _apply_currency_cell(ws_scr.cell(row=scr_row, column=9), float(d.get("valor_parcela_rs") or 0.0))
            _apply_text_cell(ws_scr.cell(row=scr_row, column=10), str(d.get("data_prox_parcela") or "-"), align="center")
            _apply_currency_cell(ws_scr.cell(row=scr_row, column=11), float(d.get("saldo_devedor_rs") or 0.0), bold=True)
            _apply_text_cell(ws_scr.cell(row=scr_row, column=12), str(d.get("data_vencimento_final") or "-"), align="center")
            _apply_text_cell(
                ws_scr.cell(row=scr_row, column=13),
                "Sim" if d.get("basa_sn") else "Não",
                bold=bool(d.get("basa_sn")),
                align="center",
            )
            _apply_currency_cell(ws_scr.cell(row=scr_row, column=14), float(d.get("vencido_rs") or 0.0))
            _apply_currency_cell(ws_scr.cell(row=scr_row, column=15), float(d.get("prejuizo_rs") or 0.0))
            scr_row += 1
        # Linha de Total
        total_fill = PatternFill(start_color=COLOR_ACCENT_BG, end_color=COLOR_ACCENT_BG, fill_type="solid")
        _apply_text_cell(ws_scr.cell(row=scr_row, column=1), "TOTAL GERAL SCR", bold=True)
        for ci in (2, 4, 5, 6, 7, 8, 9, 10, 12):
            _apply_text_cell(ws_scr.cell(row=scr_row, column=ci), "-", align="center")
        _apply_currency_cell(ws_scr.cell(row=scr_row, column=3), float(scr_resumo.get("valor_contratado_total_rs") or 0.0), bold=True)
        _apply_currency_cell(ws_scr.cell(row=scr_row, column=11), float(scr_resumo.get("saldo_devedor_total_rs") or 0.0), bold=True)
        _apply_text_cell(ws_scr.cell(row=scr_row, column=13), f"BASA: {scr_resumo.get('qtd_contratos_basa', 0)}", bold=True, align="center")
        _apply_currency_cell(ws_scr.cell(row=scr_row, column=14), float(scr_resumo.get("total_vencido_rs") or 0.0), bold=True)
        _apply_currency_cell(ws_scr.cell(row=scr_row, column=15), float(scr_resumo.get("total_prejuizo_rs") or 0.0), bold=True)
        for ci in range(1, 16):
            ws_scr.cell(row=scr_row, column=ci).fill = total_fill
        _add_thin_borders(ws_scr, 4, scr_row, 1, 15)
    else:
        ws_scr.merge_cells(f"A{scr_row}:O{scr_row}")
        _apply_text_cell(
            ws_scr.cell(row=scr_row, column=1),
            "Nenhuma operação de crédito prévia declarada no SCR (R$ 0,00 em ser — confirmar com extrato SCR/Bacen na data do protocolo).",
            align="center",
        )
        _add_thin_borders(ws_scr, 4, scr_row, 1, 15)

    # Tabela 2: Projeção anual do serviço da dívida prévia SCR (CFADS/CAPAG)
    scr_row += 2
    serv_scr_anual = scr_resumo.get("servico_anual_total_rs") or []
    juros_scr_anual = scr_resumo.get("juros_anuais_previos_rs") or []
    amort_scr_anual = scr_resumo.get("amortizacao_anual_previa_rs") or []
    if serv_scr_anual:
        n_scr_y = len(serv_scr_anual)
        ws_scr.merge_cells(start_row=scr_row, start_column=1, end_row=scr_row, end_column=n_scr_y + 2)
        _apply_header_style(
            ws_scr.cell(row=scr_row, column=1),
            "PROJEÇÃO ANUAL DO SERVIÇO DA DÍVIDA PRÉVIA (SCR) — IMPACTO NO CFADS / CAPAG",
            bg_color=COLOR_SUBHEADER_BG, font_size=10,
        )
        scr_row += 1
        _apply_header_style(ws_scr.cell(row=scr_row, column=1), "Rubrica SCR (R$)", bg_color=COLOR_SUBHEADER_BG, font_size=9)
        for ti in range(n_scr_y):
            _apply_header_style(ws_scr.cell(row=scr_row, column=2 + ti), f"Ano {ti + 1}", bg_color=COLOR_SUBHEADER_BG, font_size=9)
        _apply_header_style(ws_scr.cell(row=scr_row, column=2 + n_scr_y), "Total Horizonte", bg_color=COLOR_SUBHEADER_BG, font_size=9)
        t2_start = scr_row
        scr_row += 1
        t2_fill = PatternFill(start_color=COLOR_ACCENT_BG, end_color=COLOR_ACCENT_BG, fill_type="solid")
        for rot, serie in (
            ("Juros de contratos prévios (CAPAG!R17)", juros_scr_anual),
            ("Amortizações de contratos prévios (CAPAG!R30)", amort_scr_anual),
            ("Serviço Total da Dívida Prévia (SCR)", serv_scr_anual),
        ):
            is_tot = rot.startswith("Serviço Total")
            _apply_text_cell(ws_scr.cell(row=scr_row, column=1), rot, bold=is_tot)
            for ti in range(n_scr_y):
                _apply_currency_cell(ws_scr.cell(row=scr_row, column=2 + ti), float(serie[ti] if ti < len(serie) else 0.0), bold=is_tot)
            _apply_currency_cell(ws_scr.cell(row=scr_row, column=2 + n_scr_y), float(sum(serie)), bold=True)
            if is_tot:
                for ci in range(1, n_scr_y + 3):
                    ws_scr.cell(row=scr_row, column=ci).fill = t2_fill
            scr_row += 1
        _add_thin_borders(ws_scr, t2_start, scr_row - 1, 1, n_scr_y + 2)
        scr_row += 1

    # Tabela 3: Restritivos na Data do Protocolo & Rating BASA (AA..H)
    ws_scr.merge_cells(f"A{scr_row}:E{scr_row}")
    _apply_header_style(
        ws_scr.cell(row=scr_row, column=1),
        "RESTRITIVOS NA DATA DO PROTOCOLO E RATING DE RISCO BASA (AA–H)",
        bg_color=COLOR_SUBHEADER_BG, font_size=10,
    )
    t3_start = scr_row
    scr_row += 1

    def _fmt_flag_xlsx(v: Any) -> str:
        if v is True:
            return "Nada Consta (OK)"
        if v is False:
            return "RESTRIÇÃO ATIVA"
        return "Não informado"

    rating_xl = scr_rest.get("rating_risco_basa") or "Não informado"
    red_xl = scr_rest.get("rating_redutor_pct")
    if isinstance(red_xl, (int, float)):
        rating_xl = f"{rating_xl} (redutor {red_xl:.0f}%)"

    rest_rows_xl = [
        ("Data da Consulta Restritiva", str(scr_rest.get("data_consulta") or "Não informada")),
        ("Data de Referência do Protocolo", str(scr_rest.get("data_protocolo") or "-")),
        ("Consulta na Data do Protocolo", "Sim" if scr_rest.get("consulta_na_data_protocolo") is True else ("NÃO (reconsultar no dia)" if scr_rest.get("consulta_vencida") else "Não informada")),
        ("SERASA", _fmt_flag_xlsx(scr_rest.get("serasa_ok"))),
        ("CADIN", _fmt_flag_xlsx(scr_rest.get("cadin_ok"))),
        ("CIOB", _fmt_flag_xlsx(scr_rest.get("ciob_ok"))),
        ("SCR — Trava Vencido + Prejuízo > 0 (SCR_SN)", f"{scr_rest.get('scr_sn', 'Não')} (R$ {float(scr_resumo.get('soma_vencido_prejuizo_rs') or 0.0):,.2f})"),
        ("Rating de Risco BASA (AA–H)", rating_xl),
        ("Situação para Protocolo", "BLOQUEADO" if scr_rest.get("bloqueado_protocolo") else "APTO"),
    ]
    for lbl, val_txt in rest_rows_xl:
        _apply_text_cell(ws_scr.cell(row=scr_row, column=1), lbl, bold=True)
        ws_scr.merge_cells(f"B{scr_row}:E{scr_row}")
        st_col = "EF4444" if ("BLOQUEADO" in val_txt or "RESTRIÇÃO" in val_txt or "Sim (" in val_txt) else (COLOR_GREEN_TXT if val_txt in ("APTO", "Nada Consta (OK)", "Sim") else "000000")
        _apply_text_cell(ws_scr.cell(row=scr_row, column=2), val_txt, bold=(lbl == "Situação para Protocolo"), color=st_col)
        scr_row += 1
    _add_thin_borders(ws_scr, t3_start, scr_row - 1, 1, 5)

    scr_row += 1
    ws_scr.merge_cells(f"A{scr_row}:O{scr_row}")
    c_scr_src = ws_scr.cell(row=scr_row, column=1)
    c_scr_src.value = f"Fonte normativa: {scr_data.get('fonte_normativa', '')}"
    c_scr_src.font = Font(name=FONT_NAME, size=9, italic=True)

    _auto_fit_columns(ws_scr, max_cols=15)

    anos_dre = dre.get("anos", list(range(1, len(projecao.get("rob_rs", [])) + 1))) or [1, 2, 3, 4, 5, 6]

    # 7. ABA ORÇAMENTO CAPEX (seção 3 do legado — investimentos fixos discriminados)
    ws_capex = wb.create_sheet(title="Orçamento CAPEX")
    ws_capex.views.sheetView[0].showGridLines = True

    ws_capex.merge_cells("A1:E1")
    _apply_header_style(ws_capex["A1"], "ORÇAMENTO DISCRIMINADO DOS INVESTIMENTOS FIXOS (CAPEX)", bg_color=COLOR_HEADER_BG, font_size=12)
    ws_capex.row_dimensions[1].height = 24

    itens_capex = det_capex.get("itens") or []
    curr_row = 3
    if itens_capex:
        capex_headers = ["Categoria", "Descrição do Item", "Quantidade", "Valor Unitário (R$)", "Valor Total (R$)"]
        for col_i, h in enumerate(capex_headers, start=1):
            _apply_header_style(ws_capex.cell(row=curr_row, column=col_i), h, bg_color=COLOR_SUBHEADER_BG, font_size=10)
        curr_row += 1
        start_items = curr_row
        for it in itens_capex:
            qtd = float(it.get("quantidade", 0) or 0)
            vunit = float(it.get("valor_unitario", 0) or 0)
            _apply_text_cell(ws_capex.cell(row=curr_row, column=1), str(it.get("categoria", "")), align="center")
            _apply_text_cell(ws_capex.cell(row=curr_row, column=2), str(it.get("descricao", "")))
            _apply_number_cell(ws_capex.cell(row=curr_row, column=3), qtd, number_format="#,##0")
            _apply_currency_cell(ws_capex.cell(row=curr_row, column=4), vunit)
            _apply_currency_cell(ws_capex.cell(row=curr_row, column=5), qtd * vunit, bold=True)
            curr_row += 1
        _add_thin_borders(ws_capex, start_items - 1, curr_row - 1, 1, 5)
        curr_row += 1

    # Resumo por categoria (sempre presente — cobre o caso agregado sem itens)
    ws_capex[f"A{curr_row}"] = "RESUMO POR CATEGORIA DE INVESTIMENTO"
    ws_capex[f"A{curr_row}"].font = Font(name=FONT_NAME, size=11, bold=True, color=COLOR_HEADER_BG)
    curr_row += 1
    for col_i, h in enumerate(["Categoria", "Valor (R$)", "% do Investimento Fixo"], start=1):
        _apply_header_style(ws_capex.cell(row=curr_row, column=col_i), h, bg_color=COLOR_SUBHEADER_BG, font_size=10)
    curr_row += 1
    start_res = curr_row

    cat_pre = det_capex.get("categorias_pre_operacionais_rs", {}) or {}
    inv_fixo_ref = resumo_inv.get("inv_fixo_total_rs", 0.0) or 1.0
    cat_rows = [
        ("Terreno (investimento já realizado)", getattr(inputs, "terreno_realizado_rs", 0.0)),
        ("Obras Civis e Instalações Industriais", getattr(inputs, "obras_civis_total_rs", 0.0)),
        ("Máquinas e Equipamentos de Produção", getattr(inputs, "maquinas_equipamentos_total_rs", 0.0)),
        ("Móveis, Utensílios e Informática", getattr(inputs, "moveis_utensilios_total_rs", 0.0)),
        ("Veículo", cat_pre.get("veiculo", 0.0)),
        ("Instalações (elétrica/hidráulica)", cat_pre.get("instalacoes", 0.0)),
        ("Montagem e Engenharia", cat_pre.get("montagem_engenharia", 0.0)),
        ("Ensaios Operacionais", cat_pre.get("ensaios_operacionais", 0.0)),
        ("Treinamento de Pessoal", cat_pre.get("treinamento", 0.0)),
    ]
    for label, val in cat_rows:
        _apply_text_cell(ws_capex.cell(row=curr_row, column=1), label)
        _apply_currency_cell(ws_capex.cell(row=curr_row, column=2), val)
        _apply_percent_cell(ws_capex.cell(row=curr_row, column=3), val / inv_fixo_ref if inv_fixo_ref else 0.0)
        curr_row += 1

    _apply_text_cell(ws_capex.cell(row=curr_row, column=1), "TOTAL INVESTIMENTO FIXO (CAPEX)", bold=True)
    _apply_currency_cell(ws_capex.cell(row=curr_row, column=2), resumo_inv.get("inv_fixo_total_rs", 0.0), bold=True)
    _apply_percent_cell(ws_capex.cell(row=curr_row, column=3), 1.0, bold=True)
    curr_row += 1
    _apply_text_cell(ws_capex.cell(row=curr_row, column=1), "INVESTIMENTO TOTAL DO EMPREENDIMENTO", bold=True)
    _apply_currency_cell(ws_capex.cell(row=curr_row, column=2), resumo_inv.get("inv_total_empreendimento_rs", 0.0), bold=True)
    curr_row += 1
    _add_thin_borders(ws_capex, start_res - 1, curr_row - 1, 1, 3)

    _auto_fit_columns(ws_capex)

    # 8. ABA QUADRO PESSOAL (seção 6 do legado — despesas operacionais / folha)
    ws_pes = wb.create_sheet(title="Quadro Pessoal")
    ws_pes.views.sheetView[0].showGridLines = True

    ws_pes.merge_cells("A1:F1")
    _apply_header_style(ws_pes["A1"], "QUADRO DE PESSOAL E CUSTO DA MÃO DE OBRA (FOLHA ANUAL)", bg_color=COLOR_HEADER_BG, font_size=12)
    ws_pes.row_dimensions[1].height = 24

    itens_pes = det_pessoal.get("itens") or []
    curr_row = 3
    if itens_pes:
        pes_headers = ["Função / Cargo", "Tipo", "Quantidade", "Salário Mensal (R$)", "Custo Anual c/ 13º (R$)"]
        for col_i, h in enumerate(pes_headers, start=1):
            _apply_header_style(ws_pes.cell(row=curr_row, column=col_i), h, bg_color=COLOR_SUBHEADER_BG, font_size=10)
        curr_row += 1
        start_items = curr_row
        for p in itens_pes:
            qtd = float(p.get("quantidade", 0) or 0)
            sal = float(p.get("salario_mensal", 0) or 0)
            _apply_text_cell(ws_pes.cell(row=curr_row, column=1), str(p.get("funcao", "")))
            _apply_text_cell(ws_pes.cell(row=curr_row, column=2), str(p.get("tipo", "")).upper(), align="center")
            _apply_number_cell(ws_pes.cell(row=curr_row, column=3), qtd, number_format="#,##0")
            _apply_currency_cell(ws_pes.cell(row=curr_row, column=4), sal)
            _apply_currency_cell(ws_pes.cell(row=curr_row, column=5), qtd * sal * 13.0, bold=True)
            curr_row += 1
        _add_thin_borders(ws_pes, start_items - 1, curr_row - 1, 1, 5)
        curr_row += 1

    enc_pct = getattr(inputs, "encargos_sociais_pct", 0.60)
    folha_dir = det_pessoal.get("folha_direta_anual_rs", getattr(inputs, "folha_direta_anual_rs", 0.0))
    folha_ind = det_pessoal.get("folha_indireta_anual_rs", getattr(inputs, "folha_indireta_anual_rs", 0.0))
    pro_labore_mes = getattr(inputs, "pro_labore_mensal_total_rs", 0.0)

    for col_i, h in enumerate(["Componente da Folha", "Base Anual (R$)", "Encargos Sociais (R$)", "Total c/ Encargos (R$)"], start=1):
        _apply_header_style(ws_pes.cell(row=curr_row, column=col_i), h, bg_color=COLOR_SUBHEADER_BG, font_size=10)
    curr_row += 1
    start_res = curr_row
    folha_rows = [
        ("Mão de Obra Direta (MOD)", folha_dir),
        ("Mão de Obra Indireta (MOI)", folha_ind),
        ("Pró-labore dos Dirigentes (12 meses)", pro_labore_mes * 12.0),
    ]
    for label, base in folha_rows:
        encargos = base * enc_pct if "Pró-labore" not in label else 0.0
        _apply_text_cell(ws_pes.cell(row=curr_row, column=1), label)
        _apply_currency_cell(ws_pes.cell(row=curr_row, column=2), base)
        _apply_currency_cell(ws_pes.cell(row=curr_row, column=3), encargos)
        _apply_currency_cell(ws_pes.cell(row=curr_row, column=4), base + encargos, bold=True)
        curr_row += 1
    total_folha = sum(b for _, b in folha_rows)
    total_enc = folha_dir * enc_pct + folha_ind * enc_pct
    _apply_text_cell(ws_pes.cell(row=curr_row, column=1), "TOTAL GERAL DA FOLHA", bold=True)
    _apply_currency_cell(ws_pes.cell(row=curr_row, column=2), total_folha, bold=True)
    _apply_currency_cell(ws_pes.cell(row=curr_row, column=3), total_enc, bold=True)
    _apply_currency_cell(ws_pes.cell(row=curr_row, column=4), total_folha + total_enc, bold=True)
    curr_row += 1
    _add_thin_borders(ws_pes, start_res - 1, curr_row - 1, 1, 4)

    ws_pes.cell(row=curr_row + 1, column=1).value = f"Alíquota de encargos sociais aplicada: {enc_pct:.0%} sobre MOD e MOI (13 salários/ano)."
    ws_pes.cell(row=curr_row + 1, column=1).font = Font(name=FONT_NAME, size=9, italic=True)

    _auto_fit_columns(ws_pes)

    # 10. ABA CAPITAL DE GIRO (seção 7 do legado — composição)
    ws_cg, cg_end_row = _write_matrix_sheet(
        wb, "Capital de Giro",
        "COMPOSIÇÃO DA NECESSIDADE DE CAPITAL DE GIRO (NCG)",
        "Componente", anos_dre,
        [
            ("Caixa Mínimo Operacional", capital_giro.get("caixa_minimo_rs", []), False, "currency"),
            ("Financiamento de Vendas (contas a receber)", capital_giro.get("financiamento_vendas_rs", []), False, "currency"),
            ("Estoque de Matéria-Prima", capital_giro.get("estoque_materia_prima_rs", []), False, "currency"),
            ("Estoque de Material Secundário", capital_giro.get("estoque_material_secundario_rs", []), False, "currency"),
            ("Estoque de Produto Acabado", capital_giro.get("estoque_produto_acabado_rs", []), False, "currency"),
            ("(-) Crédito de Fornecedores", capital_giro.get("credito_fornecedores_rs", []), False, "currency"),
            ("Desconto de Duplicatas", capital_giro.get("desconto_duplicatas_rs", []), False, "currency"),
            ("Impostos a Recolher", capital_giro.get("impostos_a_recolher_rs", []), False, "currency"),
            ("Capital de Giro Associado ao Financiamento", capital_giro.get("fco_capital_giro_associado_rs", []), False, "currency"),
            ("Capital de Giro Próprio", capital_giro.get("capital_giro_proprio_rs", []), False, "currency"),
            ("Necessidade de Capital de Giro (NCG)", projecao.get("necessidade_giro_rs", []), True, "currency"),
        ],
    )

    # 10a. BLOCO ICMS-ST (CONSULTIVO — opt-in; a substituição tributária é apurada
    # à parte e NÃO integra deduções de vendas, DRE ou fluxo de caixa neste
    # milestone). Só é emitido quando o resultado carrega o bloco "icms_st".
    icms_st = result.get("icms_st") or {}
    if icms_st:
        n_anos_st = len(icms_st.get("base_st_rs") or anos_dre)
        end_col_st = 1 + n_anos_st
        end_letter_st = get_column_letter(end_col_st)
        row_st = cg_end_row + 1
        ws_cg.merge_cells(f"A{row_st}:{end_letter_st}{row_st}")
        _apply_header_style(
            ws_cg.cell(row=row_st, column=1),
            "ICMS SUBSTITUIÇÃO TRIBUTÁRIA (CONSULTIVO — SEM EFEITO EM DEDUÇÕES, DRE OU FLUXO DE CAIXA)",
            bg_color=COLOR_SUBHEADER_BG, font_size=11,
        )
        row_st += 1
        params_st = (
            f"CNAE: {icms_st.get('cnae_principal') or '-'}  |  "
            f"Vendas interestaduais: {(icms_st.get('pct_vendas_interestaduais') or 0.0):.0%} da ROB  |  "
            f"MVA ajustada: {(icms_st.get('mva_utilizada') or 0.0):.0%}  |  "
            f"Alíquota interna destino: {(icms_st.get('aliquota_icms_interna_destino_efetiva') or 0.0):.0%}  |  "
            f"Alíquota interestadual: {(icms_st.get('aliquota_icms_interestadual') or 0.0):.0%}"
        )
        ws_cg.cell(row=row_st, column=1).value = params_st
        ws_cg.cell(row=row_st, column=1).font = Font(name=FONT_NAME, size=9, italic=True)
        row_st += 1
        st_header_row = row_st
        _apply_header_style(ws_cg.cell(row=row_st, column=1), "Conta ICMS-ST", bg_color=COLOR_SUBHEADER_BG, font_size=10)
        for i in range(n_anos_st):
            _apply_header_style(ws_cg.cell(row=row_st, column=2 + i), f"Ano {i + 1} (R$)", bg_color=COLOR_SUBHEADER_BG, font_size=10)
        row_st += 1
        for label_st, key_st, bold_st in [
            ("ROB Interestadual (outros UFs)", "rob_interestadual_rs", False),
            ("Base ST — PVPA (receita × (1 + MVA))", "base_st_rs", False),
            ("(-) ICMS Próprio Interestadual", "icms_proprio_interestadual_rs", False),
            ("ICMS-ST Devido (base × alíquota interna)", "icms_st_devido_rs", False),
            ("(=) ICMS-ST a Recolher (piso zero)", "icms_st_a_recolher_rs", True),
        ]:
            _apply_text_cell(ws_cg.cell(row=row_st, column=1), label_st, bold=bold_st)
            for i, v in enumerate(icms_st.get(key_st) or []):
                _apply_currency_cell(ws_cg.cell(row=row_st, column=2 + i), v, bold=bold_st)
            row_st += 1
        _add_thin_borders(ws_cg, st_header_row, row_st - 1, 1, end_col_st)
        if icms_st.get("observacao"):
            ws_cg.cell(row=row_st + 1, column=1).value = f"Nota: {icms_st.get('observacao')}"
            ws_cg.cell(row=row_st + 1, column=1).font = Font(name=FONT_NAME, size=9, italic=True)

    # 11. ABA EMBALAGEM (memória de cálculo do custo de embalagem)
    _write_matrix_sheet(
        wb, "Embalagem",
        "CUSTO ANUAL DE EMBALAGENS (MEMÓRIA DE CÁLCULO)",
        "Tipo de Embalagem", anos_dre,
        [
            ("Saco a Vácuo 30 kg (70% da produção)", embalagem.get("saco_vacuo_30kg_rs", []), False, "currency"),
            ("Saco 1 kg (30% da produção)", embalagem.get("saco_1kg_rs", []), False, "currency"),
            ("Caixa de Papelão (1 cx / 30 kg)", embalagem.get("caixa_papelao_rs", []), False, "currency"),
            ("CUSTO TOTAL DE EMBALAGEM", embalagem.get("custo_total_rs", []), True, "currency"),
        ],
    )

    # 13. ABA DÍVIDA MENSAL (seção 3.1 do legado — 72 meses de implantação/carência/amortização)
    ws_dm = wb.create_sheet(title="Dívida Mensal")
    ws_dm.views.sheetView[0].showGridLines = True

    ws_dm.merge_cells("A1:F1")
    _apply_header_style(ws_dm["A1"], "CRONOGRAMA MENSAL DA DÍVIDA — IMPLANTAÇÃO, CARÊNCIA E AMORTIZAÇÃO (72 MESES)", bg_color=COLOR_HEADER_BG, font_size=12)
    ws_dm.row_dimensions[1].height = 24

    dm_headers = ["Mês", "Fase", "Desembolso (R$)", "Juros (R$)", "Amortização (R$)", "Saldo Devedor (R$)"]
    for col_i, h in enumerate(dm_headers, start=1):
        _apply_header_style(ws_dm.cell(row=3, column=col_i), h, bg_color=COLOR_SUBHEADER_BG, font_size=10)
    ws_dm.row_dimensions[3].height = 20

    curr_row = 4
    for d in cronograma_mensal:
        _apply_number_cell(ws_dm.cell(row=curr_row, column=1), d.get("mes", 0), number_format="0")
        _apply_text_cell(ws_dm.cell(row=curr_row, column=2), str(d.get("fase", "")), align="center")
        _apply_currency_cell(ws_dm.cell(row=curr_row, column=3), d.get("desembolso_rs", 0.0))
        _apply_currency_cell(ws_dm.cell(row=curr_row, column=4), d.get("juros_rs", 0.0))
        _apply_currency_cell(ws_dm.cell(row=curr_row, column=5), d.get("amortizacao_rs", 0.0))
        _apply_currency_cell(ws_dm.cell(row=curr_row, column=6), d.get("saldo_devedor_rs", 0.0))
        curr_row += 1

    if curr_row > 4:
        _add_thin_borders(ws_dm, 3, curr_row - 1, 1, 6)

    _auto_fit_columns(ws_dm)

    # 13a. ABA FLEURIET MENSAL (FILA-FLEUR-01 — dinâmica NCG/CDG/ST mês a mês
    # com alerta de efeito tesoura; camada derivada/consultiva do motor).
    fleuriet_serie = fleuriet.get("serie_mensal") or []
    fleuriet_resumo = fleuriet.get("resumo_anual") or []
    if fleuriet_serie:
        ws_fl = wb.create_sheet(title="Fleuriet Mensal")
        ws_fl.views.sheetView[0].showGridLines = True

        ws_fl.merge_cells("A1:I1")
        _apply_header_style(ws_fl["A1"], "DINÂMICA DE FLEURIET — NCG = ACC − PCC  E  ST = CDG − NCG (SÉRIE MENSAL)", bg_color=COLOR_HEADER_BG, font_size=12)
        ws_fl.row_dimensions[1].height = 24

        et_fl = fleuriet.get("efeito_tesoura") or {}
        curr_row = 3
        _apply_text_cell(ws_fl.cell(row=curr_row, column=1), "Capital de Giro inicial (CDG₀ — fontes permanentes − usos permanentes):", bold=True)
        _apply_currency_cell(ws_fl.cell(row=curr_row, column=5), fleuriet.get("cdg_inicial_rs", 0.0), bold=True)
        curr_row += 1
        _apply_text_cell(ws_fl.cell(row=curr_row, column=1), "Saldo de tesouraria mínimo da série:", bold=True)
        _apply_currency_cell(ws_fl.cell(row=curr_row, column=5), fleuriet.get("saldo_tesouraria_minimo_rs", 0.0), bold=True)
        curr_row += 1
        _apply_text_cell(ws_fl.cell(row=curr_row, column=1), "Efeito tesoura (ST < 0 com ΔNCG > ΔCDG):", bold=True)
        _apply_text_cell(
            ws_fl.cell(row=curr_row, column=5),
            ("DETECTADO — meses " + ", ".join(f"m{m}" for m in (et_fl.get("meses") or [])))
            if et_fl.get("detectado") else "não detectado",
            bold=bool(et_fl.get("detectado")), align="right",
        )
        curr_row += 2

        # Resumo anual (fechamento de cada ano: NCG/CDG/ST no mês 12y).
        fl_headers_res = ["Ano", "NCG fim de ano (R$)", "CDG fim de ano (R$)", "ST fim de ano (R$)", "ΔNCG no ano (R$)", "ΔCDG no ano (R$)", "Meses ST < 0"]
        for col_i, h in enumerate(fl_headers_res, start=1):
            _apply_header_style(ws_fl.cell(row=curr_row, column=col_i), h, bg_color=COLOR_SUBHEADER_BG, font_size=10)
        start_res_fl = curr_row
        curr_row += 1
        for r in fleuriet_resumo:
            _apply_number_cell(ws_fl.cell(row=curr_row, column=1), r.get("ano", 0), number_format="0", bold=True)
            _apply_currency_cell(ws_fl.cell(row=curr_row, column=2), r.get("ncg_fim_ano_rs", 0.0))
            _apply_currency_cell(ws_fl.cell(row=curr_row, column=3), r.get("cdg_fim_ano_rs", 0.0))
            _apply_currency_cell(ws_fl.cell(row=curr_row, column=4), r.get("saldo_tesouraria_fim_ano_rs", 0.0))
            _apply_currency_cell(ws_fl.cell(row=curr_row, column=5), r.get("delta_ncg_rs", 0.0))
            _apply_currency_cell(ws_fl.cell(row=curr_row, column=6), r.get("delta_cdg_rs", 0.0))
            _apply_number_cell(ws_fl.cell(row=curr_row, column=7), len(r.get("meses_st_negativo") or []), number_format="0")
            curr_row += 1
        _add_thin_borders(ws_fl, start_res_fl, curr_row - 1, 1, 7)
        curr_row += 1

        # Série mensal completa (12 × n_anos meses).
        fl_headers = ["Mês", "Ano", "ACC (R$)", "PCC (R$)", "NCG (R$)", "CDG (R$)", "Saldo de Tesouraria (R$)", "ΔNCG (R$)", "ΔCDG (R$)"]
        for col_i, h in enumerate(fl_headers, start=1):
            _apply_header_style(ws_fl.cell(row=curr_row, column=col_i), h, bg_color=COLOR_SUBHEADER_BG, font_size=10)
        ws_fl.row_dimensions[curr_row].height = 20
        start_serie = curr_row
        curr_row += 1
        for x in fleuriet_serie:
            _apply_number_cell(ws_fl.cell(row=curr_row, column=1), x.get("mes", 0), number_format="0")
            _apply_number_cell(ws_fl.cell(row=curr_row, column=2), x.get("ano", 0), number_format="0")
            _apply_currency_cell(ws_fl.cell(row=curr_row, column=3), x.get("acc_rs", 0.0))
            _apply_currency_cell(ws_fl.cell(row=curr_row, column=4), x.get("pcc_rs", 0.0))
            _apply_currency_cell(ws_fl.cell(row=curr_row, column=5), x.get("ncg_rs", 0.0))
            _apply_currency_cell(ws_fl.cell(row=curr_row, column=6), x.get("cdg_rs", 0.0))
            _apply_currency_cell(ws_fl.cell(row=curr_row, column=7), x.get("saldo_tesouraria_rs", 0.0), bold=bool(x.get("efeito_tesoura")))
            _apply_currency_cell(ws_fl.cell(row=curr_row, column=8), x.get("delta_ncg_rs", 0.0))
            _apply_currency_cell(ws_fl.cell(row=curr_row, column=9), x.get("delta_cdg_rs", 0.0))
            curr_row += 1
        _add_thin_borders(ws_fl, start_serie, curr_row - 1, 1, 9)

        ws_fl.cell(row=curr_row + 1, column=1).value = (
            "Nota: ACC = necessidades cíclicas (caixa mínimo, financiamento de vendas, estoques, IVA a apropriar); "
            "PCC = fontes operacionais não onerosas (fornecedores, impostos). CDG evolui por (lucro líquido + "
            "depreciação)/12 − amortização do principal. ΔNCG alimenta o CFADS via var_cap_giro. Camada derivada "
            "— saldos ACC/PCC são médias anuais mantidas nos 12 meses do ano."
        )
        ws_fl.cell(row=curr_row + 1, column=1).font = Font(name=FONT_NAME, size=9, italic=True)

        _auto_fit_columns(ws_fl)

    # 13b. ABA PROJEÇÃO MENSAL (FILA-MENSAL-01 — motor nativo t=0..120,
    # camada consultiva: convenção de contagem, modo de carência, KPIs
    # mensais e reconciliação anual↔mensal auditável)
    pm = result.get("projecao_mensal") or {}
    pm_serie = pm.get("serie_mensal") or []
    if pm_serie:
        ws_pm = wb.create_sheet(title="Projeção Mensal")
        ws_pm.views.sheetView[0].showGridLines = True

        ws_pm.merge_cells("A1:J1")
        _apply_header_style(ws_pm["A1"], "PROJEÇÃO MENSAL NATIVA — t=0..120 (MOTOR CONSULTIVO FILA-MENSAL-01)", bg_color=COLOR_HEADER_BG, font_size=12)
        ws_pm.row_dimensions[1].height = 24

        curr_row = 3
        _apply_text_cell(ws_pm.cell(row=curr_row, column=1), "Convenção de contagem de dias:", bold=True)
        _apply_text_cell(ws_pm.cell(row=curr_row, column=5), pm.get("convencao_contagem", ""), align="right")
        curr_row += 1
        _apply_text_cell(ws_pm.cell(row=curr_row, column=1), "Modo de juros na carência:", bold=True)
        _apply_text_cell(ws_pm.cell(row=curr_row, column=5), pm.get("modo_juros_carencia", ""), align="right")
        curr_row += 1
        _apply_text_cell(ws_pm.cell(row=curr_row, column=1), "Horizonte (meses):", bold=True)
        _apply_number_cell(ws_pm.cell(row=curr_row, column=5), pm.get("meses", 0), number_format="0")
        curr_row += 2

        kpis_m = pm.get("kpis_mensais") or {}
        _apply_text_cell(ws_pm.cell(row=curr_row, column=1), "VPL — desconto mensal (R$):", bold=True)
        _apply_currency_cell(ws_pm.cell(row=curr_row, column=5), kpis_m.get("vpl_mensal_rs", 0.0), bold=True)
        curr_row += 1
        _apply_text_cell(ws_pm.cell(row=curr_row, column=1), "VPL — convenção ano-fim (R$):", bold=True)
        _apply_currency_cell(ws_pm.cell(row=curr_row, column=5), kpis_m.get("vpl_convencao_ano_fim_rs", 0.0))
        curr_row += 1
        _apply_text_cell(ws_pm.cell(row=curr_row, column=1), "TIR mensal anualizada (%):", bold=True)
        _apply_number_cell(ws_pm.cell(row=curr_row, column=5), kpis_m.get("tir_anualizada_pct") or 0.0, number_format="0.00")
        curr_row += 1
        _apply_text_cell(ws_pm.cell(row=curr_row, column=1), "Payback descontado (meses):", bold=True)
        _apply_number_cell(ws_pm.cell(row=curr_row, column=5), kpis_m.get("payback_meses") or 0.0, number_format="0.0")
        curr_row += 2

        # Reconciliação anual↔mensal — ponte auditável do VPL.
        rec = pm.get("reconciliacao") or {}
        vpl_rec = rec.get("vpl") or {}
        _apply_text_cell(ws_pm.cell(row=curr_row, column=1), "RECONCILIAÇÃO ANUAL↔MENSAL", bold=True)
        curr_row += 1
        _apply_text_cell(ws_pm.cell(row=curr_row, column=1), "VPL anual certificado (R$):", bold=True)
        _apply_currency_cell(ws_pm.cell(row=curr_row, column=5), vpl_rec.get("anual_rs", 0.0))
        curr_row += 1
        _apply_text_cell(ws_pm.cell(row=curr_row, column=1), "Efeito timing da dívida (R$):", bold=True)
        _apply_currency_cell(ws_pm.cell(row=curr_row, column=5), vpl_rec.get("efeito_timing_divida_rs", 0.0))
        curr_row += 1
        _apply_text_cell(ws_pm.cell(row=curr_row, column=1), "Efeito mid-year do desconto (R$):", bold=True)
        _apply_currency_cell(ws_pm.cell(row=curr_row, column=5), vpl_rec.get("efeito_mid_year_rs", 0.0))
        curr_row += 1
        _apply_text_cell(ws_pm.cell(row=curr_row, column=1), "VPL mensal reconstruído (R$):", bold=True)
        _apply_currency_cell(ws_pm.cell(row=curr_row, column=5), vpl_rec.get("mensal_rs", 0.0), bold=True)
        curr_row += 1
        _apply_text_cell(ws_pm.cell(row=curr_row, column=1), "Resíduo da ponte (R$):", bold=True)
        _apply_currency_cell(ws_pm.cell(row=curr_row, column=5), vpl_rec.get("residual_ponte_rs", 0.0))
        curr_row += 1
        _apply_text_cell(ws_pm.cell(row=curr_row, column=1), "Status:", bold=True)
        _apply_text_cell(
            ws_pm.cell(row=curr_row, column=5),
            "RECONCILIADO" if rec.get("reconciliado") else "DIVERGÊNCIAS DOCUMENTADAS",
            bold=True, align="right",
        )
        curr_row += 2

        # Resumo anual da projeção mensal.
        pm_res = pm.get("resumo_anual") or []
        res_headers = ["Ano", "ROB (R$)", "Deduções (R$)", "CPV (R$)", "EBIT (R$)", "Juros pagos (R$)", "Amortização (R$)", "Fluxo de caixa (R$)"]
        for col_i, h in enumerate(res_headers, start=1):
            _apply_header_style(ws_pm.cell(row=curr_row, column=col_i), h, bg_color=COLOR_SUBHEADER_BG, font_size=10)
        start_res = curr_row
        curr_row += 1
        for r in pm_res:
            _apply_number_cell(ws_pm.cell(row=curr_row, column=1), r.get("ano", 0), number_format="0", bold=True)
            _apply_currency_cell(ws_pm.cell(row=curr_row, column=2), r.get("rob_rs", 0.0))
            _apply_currency_cell(ws_pm.cell(row=curr_row, column=3), r.get("deducoes_rs", 0.0))
            _apply_currency_cell(ws_pm.cell(row=curr_row, column=4), r.get("cpv_rs", 0.0))
            _apply_currency_cell(ws_pm.cell(row=curr_row, column=5), r.get("ebitda_rs", 0.0))
            _apply_currency_cell(ws_pm.cell(row=curr_row, column=6), r.get("juros_pago_rs", 0.0))
            _apply_currency_cell(ws_pm.cell(row=curr_row, column=7), r.get("amortizacao_rs", 0.0))
            _apply_currency_cell(ws_pm.cell(row=curr_row, column=8), r.get("fluxo_caixa_rs", 0.0), bold=True)
            curr_row += 1
        _add_thin_borders(ws_pm, start_res, curr_row - 1, 1, 8)
        curr_row += 1

        # Série mensal completa (t=1..N).
        pm_headers = ["Mês", "Ano", "Fase dívida", "Ocupação (%)", "ROB (R$)", "EBIT (R$)", "Juros pagos (R$)", "Amortização (R$)", "Saldo devedor (R$)", "Fluxo de caixa (R$)"]
        for col_i, h in enumerate(pm_headers, start=1):
            _apply_header_style(ws_pm.cell(row=curr_row, column=col_i), h, bg_color=COLOR_SUBHEADER_BG, font_size=10)
        ws_pm.row_dimensions[curr_row].height = 20
        start_serie_pm = curr_row
        curr_row += 1
        for x in pm_serie:
            _apply_number_cell(ws_pm.cell(row=curr_row, column=1), x.get("mes", 0), number_format="0")
            _apply_number_cell(ws_pm.cell(row=curr_row, column=2), x.get("ano", 0), number_format="0")
            _apply_text_cell(ws_pm.cell(row=curr_row, column=3), x.get("fase_divida", ""))
            _apply_number_cell(ws_pm.cell(row=curr_row, column=4), x.get("ocupacao_pct", 0.0), number_format="0.0")
            _apply_currency_cell(ws_pm.cell(row=curr_row, column=5), x.get("rob_rs", 0.0))
            _apply_currency_cell(ws_pm.cell(row=curr_row, column=6), x.get("ebitda_rs", 0.0))
            _apply_currency_cell(ws_pm.cell(row=curr_row, column=7), x.get("juros_pago_rs", 0.0))
            _apply_currency_cell(ws_pm.cell(row=curr_row, column=8), x.get("amortizacao_rs", 0.0))
            _apply_currency_cell(ws_pm.cell(row=curr_row, column=9), x.get("saldo_devedor_rs", 0.0))
            _apply_currency_cell(ws_pm.cell(row=curr_row, column=10), x.get("fluxo_caixa_rs", 0.0), bold=True)
            curr_row += 1
        _add_thin_borders(ws_pm, start_serie_pm, curr_row - 1, 1, 10)

        ws_pm.cell(row=curr_row + 1, column=1).value = (
            "Nota: camada consultiva — o fluxo mensal espelha a construção anual certificada; a única divergência "
            "remanescente fora do cenário CAPITALIZE é o timing intra-anual dos juros (mensal incide sobre o saldo "
            "decrescente), documentada na reconciliação. Convenções: 30/360 (mês comercial), ACT/365 (dias corridos), "
            "BUS/252 (dias úteis menos feriados nacionais). ΔNCG no 1º mês de cada ano; IR/CSLL rateados em 12."
        )
        ws_pm.cell(row=curr_row + 1, column=1).font = Font(name=FONT_NAME, size=9, italic=True)

        _auto_fit_columns(ws_pm)

    # 14. ABA TIR HORIZONTE (seção 9 do legado — TIR por horizonte + TIR descontada)
    ws_tir = wb.create_sheet(title="TIR Horizonte")
    ws_tir.views.sheetView[0].showGridLines = True

    ws_tir.merge_cells("A1:G1")
    _apply_header_style(ws_tir["A1"], "TAXA INTERNA DE RETORNO POR HORIZONTE — TIR PERÍODO / ANUAL / MENSAL E TIR DESCONTADA", bg_color=COLOR_HEADER_BG, font_size=12)
    ws_tir.row_dimensions[1].height = 24

    tir_headers = ["Horizonte (anos)", "TIR do Período", "TIR Anual", "TIR Mensal", "TIR Descontada (período)", "TIR Descontada (anual)", "TIR Descontada (mensal)"]
    for col_i, h in enumerate(tir_headers, start=1):
        _apply_header_style(ws_tir.cell(row=3, column=col_i), h, bg_color=COLOR_SUBHEADER_BG, font_size=10)
    ws_tir.row_dimensions[3].height = 20

    curr_row = 4
    def _pct_or_dash(cell, raw):
        if isinstance(raw, (int, float)):
            _apply_percent_cell(cell, raw / 100.0)
        else:
            _apply_text_cell(cell, "—", align="right")

    for t in indicadores.get("tir_por_horizonte", []):
        _apply_number_cell(ws_tir.cell(row=curr_row, column=1), t.get("horizonte_anos", 0), number_format="0", bold=True)
        _pct_or_dash(ws_tir.cell(row=curr_row, column=2), t.get("tir_periodo_pct"))
        _pct_or_dash(ws_tir.cell(row=curr_row, column=3), t.get("tir_anual_pct"))
        _pct_or_dash(ws_tir.cell(row=curr_row, column=4), t.get("tir_mensal_pct"))
        _pct_or_dash(ws_tir.cell(row=curr_row, column=5), t.get("tir_descontada_periodo_pct"))
        _pct_or_dash(ws_tir.cell(row=curr_row, column=6), t.get("tir_descontada_anual_pct"))
        _pct_or_dash(ws_tir.cell(row=curr_row, column=7), t.get("tir_descontada_mensal_pct"))
        curr_row += 1

    if curr_row > 4:
        _add_thin_borders(ws_tir, 3, curr_row - 1, 1, 7)

    curr_row += 1
    _apply_text_cell(ws_tir.cell(row=curr_row, column=1), "Payback Descontado (horizonte 6 anos):", bold=True)
    _pb_tir = indicadores.get("payback_descontado_anos")
    if isinstance(_pb_tir, (int, float)):
        _apply_number_cell(ws_tir.cell(row=curr_row, column=2), _pb_tir, number_format='0.00 "anos"', bold=True)
    else:
        _apply_text_cell(ws_tir.cell(row=curr_row, column=2), "não alcançado no horizonte", bold=True, align="right")
    curr_row += 1
    _apply_text_cell(ws_tir.cell(row=curr_row, column=1), f"VPL Líquido (TMA {premissas.tma_usada_pct(result, inputs)} a.a.):", bold=True)
    _apply_currency_cell(ws_tir.cell(row=curr_row, column=2), indicadores.get("vpl_liquido_12aa_rs", 0.0), bold=True)

    _auto_fit_columns(ws_tir)

    # 15. ABA ESTRESSE (cenários determinísticos — robustez do projeto)
    ws_est = wb.create_sheet(title="Estresse")
    ws_est.views.sheetView[0].showGridLines = True

    ws_est.merge_cells("A1:E1")
    _apply_header_style(ws_est["A1"], "ANÁLISE DE ESTRESSE — CENÁRIOS DETERMINÍSTICOS DE SENSIBILIDADE", bg_color=COLOR_HEADER_BG, font_size=12)
    ws_est.row_dimensions[1].height = 24

    est_headers = ["Cenário de Estresse", "VPL Líquido (R$)", "TIR Anual", "Payback Descontado (anos)", "Viável?"]
    for col_i, h in enumerate(est_headers, start=1):
        _apply_header_style(ws_est.cell(row=3, column=col_i), h, bg_color=COLOR_SUBHEADER_BG, font_size=10)
    ws_est.row_dimensions[3].height = 20

    rotulos_cenario = {
        "receita_-10pct": "Queda de 10% na receita (preço de venda)",
        "capex_+15pct": "Aumento de 15% no CAPEX",
        "mp_+10pct": "Aumento de 10% na matéria-prima",
        "rampup_atrasado": "Ramp-up atrasado em 1 ano",
    }
    curr_row = 4
    for nome, dados in estresse.items():
        _apply_text_cell(ws_est.cell(row=curr_row, column=1), rotulos_cenario.get(nome, nome), bold=True)
        if isinstance(dados, dict):
            _apply_currency_cell(ws_est.cell(row=curr_row, column=2), dados.get("vpl_liquido_rs", 0.0))
            _tir_est = dados.get("tir_pct")
            if isinstance(_tir_est, (int, float)):
                _apply_percent_cell(ws_est.cell(row=curr_row, column=3), _tir_est / 100.0)
            else:
                _apply_text_cell(ws_est.cell(row=curr_row, column=3), "—", align="right")
            _pb_est = dados.get("payback_descontado_anos")
            if isinstance(_pb_est, (int, float)):
                _apply_number_cell(ws_est.cell(row=curr_row, column=4), _pb_est, number_format="0.00")
            else:
                _apply_text_cell(ws_est.cell(row=curr_row, column=4), "não rec.", align="right")
            viavel = bool(dados.get("viavel", False))
            _apply_text_cell(
                ws_est.cell(row=curr_row, column=5),
                "SIM" if viavel else "NÃO",
                bold=True, align="center",
                color=COLOR_GREEN_TXT if viavel else "EF4444",
            )
        else:
            for c_i in range(2, 5):
                _apply_text_cell(ws_est.cell(row=curr_row, column=c_i), "-", align="center")
            _apply_text_cell(ws_est.cell(row=curr_row, column=5), "ERRO", bold=True, align="center", color="EF4444")
        curr_row += 1

    if curr_row > 4:
        _add_thin_borders(ws_est, 3, curr_row - 1, 1, 5)

    _auto_fit_columns(ws_est)

    # 15. ABA OPORTUNIDADES — radar de fomento convergente com o projeto
    # (município + afinidade temática), mesma fonte do Observatório (M90).
    try:
        match_opps = opportunities.opportunities_for_project(
            {
                "municipio": getattr(inputs, "municipio", "") or "",
                "produto_principal": getattr(inputs, "produto_principal", "") or "",
                "subproduto_nome": getattr(inputs, "subproduto_nome", "") or "",
                "setor": getattr(inputs, "setor", "") or "",
            },
            limite=12,
        )
    except Exception:  # noqa: BLE001 — feed externo não pode quebrar o workbook
        match_opps = {"municipio": getattr(inputs, "municipio", "") or "",
                      "total_municipio": 0, "oportunidades": []}
    if match_opps.get("oportunidades"):
        ws_opp = wb.create_sheet(title="Oportunidades")
        ws_opp.views.sheetView[0].showGridLines = True

        ws_opp.merge_cells("A1:H1")
        _apply_header_style(
            ws_opp["A1"],
            f"OPORTUNIDADES DE FOMENTO CONVERGENTES — {str(match_opps.get('municipio') or '').upper()} "
            f"({match_opps.get('total_municipio', 0)} mapeadas · live + snapshot)",
            bg_color=COLOR_HEADER_BG, font_size=12)
        ws_opp.row_dimensions[1].height = 24

        opp_headers = ["ID", "Oportunidade", "Categoria", "Fonte / Órgão",
                       "Valor Global", "Situação", "Prazo / Exercício", "Link Oficial"]
        for col_i, h in enumerate(opp_headers, start=1):
            _apply_header_style(ws_opp.cell(row=3, column=col_i), h,
                                bg_color=COLOR_SUBHEADER_BG, font_size=10)
        ws_opp.row_dimensions[3].height = 20

        curr_row = 4
        for o in match_opps["oportunidades"]:
            _apply_text_cell(ws_opp.cell(row=curr_row, column=1), str(o.get("id")))
            _apply_text_cell(ws_opp.cell(row=curr_row, column=2), str(o.get("titulo")))
            _apply_text_cell(ws_opp.cell(row=curr_row, column=3), str(o.get("categoria")))
            _apply_text_cell(
                ws_opp.cell(row=curr_row, column=4),
                f"{o.get('fonte')} · {o.get('orgao_concessor') or '—'}")
            if o.get("valor_global") is not None:
                _apply_currency_cell(
                    ws_opp.cell(row=curr_row, column=5), float(o["valor_global"]))
            else:
                _apply_text_cell(ws_opp.cell(row=curr_row, column=5), "—", align="center")
            _apply_text_cell(ws_opp.cell(row=curr_row, column=6), str(o.get("status")))
            _apply_text_cell(ws_opp.cell(row=curr_row, column=7), str(o.get("prazo_submissao")))
            link_cell = ws_opp.cell(row=curr_row, column=8)
            _apply_text_cell(link_cell, str(o.get("link_oficial") or "—"))
            if o.get("link_oficial"):
                link_cell.hyperlink = o["link_oficial"]
                link_cell.style = "Hyperlink"
            curr_row += 1

        _add_thin_borders(ws_opp, 3, curr_row - 1, 1, 8)
        _auto_fit_columns(ws_opp, max_cols=8)
        ws_opp.column_dimensions["B"].width = 55
        ws_opp.column_dimensions["D"].width = 45
        ws_opp.column_dimensions["H"].width = 50

    # 15a. ABA DOCS PROTOCOLO — checklist documental obrigatório por linha de
    # crédito elegível (fase | documento | obrigatório | órgão | base legal),
    # flagando os itens que bloqueiam o protocolo da proposta.
    chk_docs = checklist_documental.aplicar_checklist(
        {"programa_fomento": getattr(inputs, "programa_fomento", "") or ""},
        enquadramento,
    )
    blocos_docs = chk_docs.get("checklist") or []
    if blocos_docs:
        ws_docs = wb.create_sheet(title="Docs Protocolo")
        ws_docs.views.sheetView[0].showGridLines = True

        ws_docs.merge_cells("A1:G1")
        _apply_header_style(ws_docs["A1"], "DOCUMENTAÇÃO OBRIGATÓRIA PARA PROTOCOLO — CHECKLIST POR LINHA DE CRÉDITO", bg_color=COLOR_HEADER_BG, font_size=12)
        ws_docs.row_dimensions[1].height = 24

        doc_headers = ["Linha / Programa", "Fase", "Documento", "Obrigatório", "Órgão Emissor", "Base Legal", "Detalhe"]
        for col_i, h in enumerate(doc_headers, start=1):
            _apply_header_style(ws_docs.cell(row=3, column=col_i), h, bg_color=COLOR_SUBHEADER_BG, font_size=10)
        ws_docs.row_dimensions[3].height = 20

        curr_row = 4
        for bloco in blocos_docs:
            for d in bloco["documentos"]:
                _apply_text_cell(ws_docs.cell(row=curr_row, column=1), bloco["nome"])
                _apply_text_cell(ws_docs.cell(row=curr_row, column=2), str(d["fase"]).title(), align="center")
                _apply_text_cell(ws_docs.cell(row=curr_row, column=3), str(d["doc"]))
                marca = (
                    "Sim — bloqueia protocolo" if d.get("bloqueia_protocolo")
                    else "Sim" if d["obrigatorio"] else "Condicional"
                )
                _apply_text_cell(
                    ws_docs.cell(row=curr_row, column=4), marca,
                    bold=bool(d.get("bloqueia_protocolo")), align="center",
                    color="EF4444" if d.get("bloqueia_protocolo") else "000000",
                )
                _apply_text_cell(ws_docs.cell(row=curr_row, column=5), str(d["orgao_emissor"]))
                _apply_text_cell(ws_docs.cell(row=curr_row, column=6), str(d["base_legal"]))
                _apply_text_cell(ws_docs.cell(row=curr_row, column=7), str(d["detalhe"]))
                curr_row += 1

        _add_thin_borders(ws_docs, 3, curr_row - 1, 1, 7)

        # Fontes oficiais e templates dos fomentadores — portais, formulários
        # e modelos disponibilizados para instruir a proposta.
        curr_row += 2
        fontes_headers = ["Linha / Programa", "Fonte Oficial", "Tipo", "Endereço (URL)", "Conteúdo"]
        for col_i, h in enumerate(fontes_headers, start=1):
            _apply_header_style(ws_docs.cell(row=curr_row, column=col_i), h, bg_color=COLOR_SUBHEADER_BG, font_size=10)
        fontes_head_row = curr_row
        curr_row += 1
        for bloco in blocos_docs:
            for f in bloco.get("fontes_oficiais") or []:
                _apply_text_cell(ws_docs.cell(row=curr_row, column=1), bloco["nome"])
                _apply_text_cell(ws_docs.cell(row=curr_row, column=2), f["titulo"])
                _apply_text_cell(ws_docs.cell(row=curr_row, column=3), f["tipo"])
                url_cell = ws_docs.cell(row=curr_row, column=4)
                _apply_text_cell(url_cell, f["url"])
                url_cell.hyperlink = f["url"]
                url_cell.style = "Hyperlink"
                _apply_text_cell(ws_docs.cell(row=curr_row, column=5), f.get("contem", "—"))
                curr_row += 1
        _add_thin_borders(ws_docs, fontes_head_row, curr_row - 1, 1, 5)

        _auto_fit_columns(ws_docs, max_cols=7)
        # Colunas de texto longo com largura fixa para leitura bancária
        ws_docs.column_dimensions["C"].width = 55
        ws_docs.column_dimensions["D"].width = 45
        ws_docs.column_dimensions["E"].width = 50
        ws_docs.column_dimensions["F"].width = 45
        ws_docs.column_dimensions["G"].width = 50

    # 16. ABA TRIBUTOS & AUDITORIA (bloco consultivo: comparativo anual de
    # regimes IRPJ+CSLL/DAS, key-values da Reforma Tributária do Consumo e
    # convenções escalares da auditoria do grafo — trilha MIDR/SUDAM)
    trib_rows = []
    for rotulo_t, chave_t, bold_t in [
        ("IRPJ+CSLL — Regime Efetivo do Fluxo de Caixa", "irpj_csll_efetivo_rs", True),
        ("IRPJ+CSLL — Referência da Planilha Legada", "carga_ir_csll_referencia_legado_rs", False),
        ("IRPJ+CSLL — Lucro Real", "irpj_csll_lucro_real_rs", False),
        ("IRPJ+CSLL — Lucro Presumido", "irpj_csll_lucro_presumido_rs", False),
        ("DAS — Simples Nacional (Anexo II)", "das_simples_anexo_ii_rs", False),
    ]:
        serie_t = analise_trib.get(chave_t) or []
        if serie_t:
            trib_rows.append((rotulo_t, serie_t, bold_t, "currency"))
    aliq_simples = analise_trib.get("simples_anexo_ii_aliquota_efetiva_pct") or []
    if aliq_simples:
        trib_rows.append((
            "Alíquota Efetiva do Simples (% s/ RBT)",
            [float(v) / 100.0 for v in aliq_simples], False, "percent",
        ))

    if trib_rows or reforma_trib or auditoria:
        ws_ta, ta_row = _write_matrix_sheet(
            wb, "Tributos & Auditoria",
            "REGIMES TRIBUTÁRIOS, REFORMA DO CONSUMO E AUDITORIA DO GRAFO (BLOCO CONSULTIVO)",
            "Cenário / Indicador", anos_dre, trib_rows,
        )
        row_ta = ta_row + 1

        if reforma_trib:
            ws_ta.merge_cells(f"A{row_ta}:G{row_ta}")
            _apply_header_style(
                ws_ta.cell(row=row_ta, column=1),
                "REFORMA TRIBUTÁRIA DO CONSUMO — EC 132/2023 + LC 214/2025 (CONSULTIVO)",
                bg_color=COLOR_SUBHEADER_BG, font_size=10,
            )
            row_ta += 1
            start_rt = row_ta
            status_rt = reforma_trib.get("aliquota_referencia_status") or {}
            for rotulo_t, valor_t, kind_t in [
                ("Carga sobre consumo atual (% da ROB)", (reforma_trib.get("carga_consumo_atual_pct_rob") or 0.0) / 100.0, "percent"),
                ("Carga estimada do IVA dual (% da ROB)", (reforma_trib.get("carga_iva_dual_estimada_pct") or 0.0) / 100.0, "percent"),
                ("Impacto estimado na dedução de vendas (p.p.)", reforma_trib.get("impacto_estimado_na_deducao_pct") or 0.0, "number"),
                ("Trava legal da alíquota de referência (%)", (status_rt.get("trava_legal_pct") or 0.0) / 100.0, "percent"),
                ("Produto na Cesta Básica Nacional", "Sim" if reforma_trib.get("produto_cesta_basica_nacional") else "Não", "text"),
            ]:
                _apply_text_cell(ws_ta.cell(row=row_ta, column=1), rotulo_t)
                c_t = ws_ta.cell(row=row_ta, column=2)
                if kind_t == "percent":
                    _apply_percent_cell(c_t, valor_t)
                elif kind_t == "number":
                    _apply_number_cell(c_t, valor_t)
                else:
                    _apply_text_cell(c_t, valor_t)
                row_ta += 1
            _add_thin_borders(ws_ta, start_rt, row_ta - 1, 1, 2)
            cronograma_rt = reforma_trib.get("cronograma_transicao") or []
            if cronograma_rt:
                nota_crono = (
                    "Cronograma de transição: "
                    + " → ".join(str(c.get("periodo", "")) for c in cronograma_rt)
                    + " — IVA dual pleno em 2033 (ICMS/ISS extintos)."
                )
                ws_ta.merge_cells(f"A{row_ta}:G{row_ta}")
                cell_nota = ws_ta.cell(row=row_ta, column=1)
                cell_nota.value = nota_crono
                cell_nota.font = Font(name=FONT_NAME, size=9, italic=True)
                row_ta += 2
            row_ta = _write_rtc_fonte_block(ws_ta, row_ta, reforma_trib)

        if auditoria:
            ws_ta.merge_cells(f"A{row_ta}:G{row_ta}")
            _apply_header_style(
                ws_ta.cell(row=row_ta, column=1),
                "AUDITORIA DO GRAFO — CONVENÇÕES DE CÁLCULO E CUSTO DE CAPITAL",
                bg_color=COLOR_SUBHEADER_BG, font_size=10,
            )
            row_ta += 1
            start_au = row_ta
            for rotulo_t, valor_t, kind_t in [
                ("Método de desconto da TMA", auditoria.get("metodo_tma") or "-", "text"),
                ("TMA efetiva (% a.a.)", auditoria.get("tma_efetiva_aa") or 0.0, "percent"),
                ("Regime tributário efetivo", auditoria.get("regime_tributario_efetivo") or "-", "text"),
                ("Regime de consumo efetivo", auditoria.get("regime_consumo_efetivo") or "-", "text"),
            ]:
                _apply_text_cell(ws_ta.cell(row=row_ta, column=1), rotulo_t, bold=True)
                c_t = ws_ta.cell(row=row_ta, column=2)
                if kind_t == "percent":
                    _apply_percent_cell(c_t, valor_t)
                else:
                    _apply_text_cell(c_t, str(valor_t))
                row_ta += 1
            _add_thin_borders(ws_ta, start_au, row_ta - 1, 1, 2)

        _auto_fit_columns(ws_ta)

    # 17. ABA DESPACHO AGENCIAS (Revisão Trabalhista, Cofre de Arquivos e Roteiro Presencial)
    try:
        pkg_desp = despacho_agencia.build_agency_dispatch_package(result, inputs)
        ws_da = wb.create_sheet(title="Despacho Agencias")
        ws_da.views.sheetView[0].showGridLines = True

        ws_da.merge_cells("A1:F1")
        _apply_header_style(
            ws_da["A1"],
            "REVISÃO TRABALHISTA, COFRE DE ARQUIVOS OBRIGATÓRIOS E DESPACHO PARA AGÊNCIAS COMPETENTES",
            bg_color=COLOR_HEADER_BG, font_size=12,
        )
        ws_da.row_dimensions[1].height = 24

        trab = pkg_desp.get("revisao_plano_e_processos_trabalhistas") or {}
        otim = trab.get("simulacao_otimizacao_trabalhista") or {}
        cofre = pkg_desp.get("cofre_acumulo_arquivos_obrigatorios") or {}
        score_pront = pkg_desp.get("score_prontidao_protocolo") or {}
        gar = pkg_desp.get("cobertura_garantias_bancarias") or {}
        fg = gar.get("fundo_garantidor_complementar") or {}
        inc_est = pkg_desp.get("enquadramento_incentivos_estaduais_to") or {}
        cg_fl = pkg_desp.get("ciclo_financeiro_capital_giro") or {}

        r_da = 3
        _apply_header_style(ws_da.cell(row=r_da, column=1), "Indicador Trabalhista / Documental", bg_color=COLOR_SUBHEADER_BG, font_size=10)
        _apply_header_style(ws_da.cell(row=r_da, column=2), "Valor / Situação", bg_color=COLOR_SUBHEADER_BG, font_size=10)
        r_da += 1
        start_kv = r_da
        for k_label, k_val in [
            ("Empregos Diretos Formais (MOD + MOI)", f"{trab.get('empregos_diretos_formais', 0)} posto(s)"),
            ("Empregos Indiretos Estimados (Matriz 1993 +70%)", f"{trab.get('empregos_indiretos_estimados_to1993', 0)} posto(s)"),
            ("Folha Anual Consolidada (R$)", f"R$ {trab.get('folha_anual_total_rs', 0.0):,.2f}"),
            ("Alíquota Técnica Recomendada de Encargos (%)", f"{(otim.get('decomposicao_provisoes_clt') or {}).get('aliquota_tecnica_recomendada_pct', 0.0):.2f}%"),
            ("Economia / Ajuste Anual de Caixa em Encargos (R$)", f"R$ {otim.get('economia_ou_ajuste_anual_caixa_rs', 0.0):,.2f}"),
            ("Progresso de Acúmulo Documental no Cofre (%)", f"{cofre.get('indice_acumulo_pct', 0.0):.1f}% ({cofre.get('total_ja_acumulados', 0)}/{cofre.get('total_documentos_mapeados', 0)})"),
        ]:
            _apply_text_cell(ws_da.cell(row=r_da, column=1), k_label, bold=True)
            _apply_text_cell(ws_da.cell(row=r_da, column=2), k_val)
            r_da += 1
        _add_thin_borders(ws_da, start_kv, r_da - 1, 1, 2)

        r_da += 1
        ws_da.merge_cells(f"A{r_da}:B{r_da}")
        _apply_header_style(
            ws_da.cell(row=r_da, column=1),
            "PRONTIDÃO BANCÁRIA, GARANTIAS REAIS, INCENTIVOS TO E CICLO FLEURIET",
            bg_color=COLOR_SUBHEADER_BG, font_size=10,
        )
        r_da += 1
        start_enq = r_da
        piso_gar = gar.get("piso_normativo_fno_basa_pct", 130.0)
        linha_gar = (gar.get("piso_por_linha") or {}).get("modalidade_linha", "")
        aval_txt = (
            f"Exigido: {fg.get('aval_complementar_recomendado_fmt', 'R$ 0,00')} via "
            f"{fg.get('fundo_preferencial_sugerido', 'FGO / FGI / FAMPE')} "
            f"(Combinada: {fg.get('indice_cobertura_combinada_pct', 0.0):.2f}%)"
            if gar.get("exige_aval_fundo_garantidor")
            else f"Dispensado (cobertura real >= {piso_gar:.0f}%)"
        )
        finam_est = inc_est.get("incentivo_federal_finam_sudam") or {}
        if inc_est.get("elegivel_incentivo_estadual"):
            progs_inc = ", ".join(inc_est.get("programas_elegiveis") or [])
            inc_txt = (
                f"{progs_inc} · TARE-TO | ICMS {inc_est.get('aliquota_icms_nominal_pct', 17.0):.1f}% → "
                f"{inc_est.get('aliquota_efetiva_recomendada_pct', 4.25):.2f}% | "
                f"Economia ICMS estimada: R$ {inc_est.get('economia_icms_anual_estimada_rs', 0.0):,.2f}/ano | "
                "Transição IBS 2029–2032 (EC 132/2023 + LC 214/2025)"
            )
        else:
            inc_txt = f"Nenhum incentivo estadual específico de ICMS aplicável (UF: {inc_est.get('uf', '-')})"
        if finam_est.get("elegivel"):
            inc_txt += " | FINAM/SUDAM (Lei 9.532/1997 — Lucro Real: 18% IR + -75% IRPJ)"

        for k_label, k_val in [
            (
                "Score de Prontidão para Protocolo (0–100)",
                f"{score_pront.get('score_0_100', 0.0):.1f}/100 — {score_pront.get('faixa_prontidao', '-')}",
            ),
            (
                f"Índice de Cobertura de Garantias Reais (vs. Piso {piso_gar:.0f}% {linha_gar})",
                f"{gar.get('indice_cobertura_garantias_pct', 0.0):.2f}% "
                f"({gar.get('garantias_reais_totais_fmt', 'R$ 0,00')} / {gar.get('financiamento_pleiteado_fmt', 'R$ 0,00')}) — "
                f"{'Atende' if gar.get('atende_piso_130pct') else 'Abaixo do'} piso {piso_gar:.0f}%",
            ),
            (
                "Aval Complementar (FGO / FGI / FAMPE)",
                aval_txt,
            ),
            (
                "Incentivos Fiscais Estaduais TO (SICS-TO / TARE-TO) e FINAM/SUDAM",
                inc_txt,
            ),
            (
                "Ciclo Financeiro Fleuriet (NCG Ano 1 → Maturidade)",
                f"NCG {cg_fl.get('ncg_ano1_fmt', 'R$ 0,00')} → {cg_fl.get('ncg_maturidade_fmt', 'R$ 0,00')} | "
                f"Ciclo Financeiro: {cg_fl.get('ciclo_financeiro_dias', 0.0):.1f} dias "
                f"(Operacional: {cg_fl.get('ciclo_operacional_dias', 0.0):.1f} dias)",
            ),
        ]:
            _apply_text_cell(ws_da.cell(row=r_da, column=1), k_label, bold=True)
            c_val = ws_da.cell(row=r_da, column=2)
            _apply_text_cell(c_val, k_val)
            c_val.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
            r_da += 1
        _add_thin_borders(ws_da, start_enq, r_da - 1, 1, 2)

        r_da += 1
        for col_i, h in enumerate(["Passo", "Entidade Competente", "Onde Comparecer", "Quem Procurar", "Demanda a Resolver", "Protocolo de Saída"], start=1):
            _apply_header_style(ws_da.cell(row=r_da, column=col_i), h, bg_color=COLOR_SUBHEADER_BG, font_size=10)
        start_ag = r_da
        r_da += 1
        for ag in pkg_desp.get("roteiro_agencias_competentes") or []:
            _apply_text_cell(ws_da.cell(row=r_da, column=1), str(ag.get("ordem")), align="center")
            _apply_text_cell(ws_da.cell(row=r_da, column=2), str(ag.get("entidade_competente")))
            _apply_text_cell(ws_da.cell(row=r_da, column=3), str(ag.get("onde_ir")))
            _apply_text_cell(ws_da.cell(row=r_da, column=4), str(ag.get("quem_procurar")))
            _apply_text_cell(ws_da.cell(row=r_da, column=5), str(ag.get("demanda_a_resolver")))
            _apply_text_cell(ws_da.cell(row=r_da, column=6), str(ag.get("comprovante_saida")))
            r_da += 1
        _add_thin_borders(ws_da, start_ag, r_da - 1, 1, 6)
        _auto_fit_columns(ws_da, max_cols=6)
        ws_da.column_dimensions["B"].width = 60
        ws_da.column_dimensions["E"].width = 55
        ws_da.column_dimensions["F"].width = 45
    except Exception:
        pass

    # Última aba: o que o cálculo usou sem ter sido informado, e como o VPL é feito.
    transparencia = premissas.bloco(result, inputs)
    ws_pm = wb.create_sheet("Premissas do Modelo")
    ws_pm.views.sheetView[0].showGridLines = False
    for col_i, h in enumerate(["Premissa", "Valor usado", "De onde veio", "Onde se muda"], start=1):
        _apply_header_style(ws_pm.cell(row=1, column=col_i), h)
    linha = 2
    for p in transparencia["premissas"]:
        for col_i, k in enumerate(("nome", "valor", "origem", "onde_mudar"), start=1):
            _apply_text_cell(ws_pm.cell(row=linha, column=col_i), p[k])
        linha += 1
    _add_thin_borders(ws_pm, 1, linha - 1, 1, 4)
    linha += 1
    _apply_text_cell(ws_pm.cell(row=linha, column=1), "Como o VPL é calculado", bold=True)
    for nota in transparencia["metodo"]:
        linha += 1
        ws_pm.merge_cells(start_row=linha, start_column=1, end_row=linha, end_column=4)
        _apply_text_cell(ws_pm.cell(row=linha, column=1), nota)
        ws_pm.cell(row=linha, column=1).alignment = Alignment(wrap_text=True, vertical="top")
        ws_pm.row_dimensions[linha].height = 48
    for letra, largura in (("A", 46), ("B", 74), ("C", 46), ("D", 40)):
        ws_pm.column_dimensions[letra].width = largura

    _alargar_para_numeros(wb)

    # Grava no buffer BytesIO. fullCalcOnLoad pede recálculo integral na
    # abertura (Excel/LibreOffice), e a etapa FILA-XLSX-01 materializa o cache
    # das fórmulas via soffice headless antes de o arquivo seguir para o
    # ZIP/export — leitores data_only=True passam a enxergar os valores.
    wb.calculation.fullCalcOnLoad = True
    output = BytesIO()
    wb.save(output)
    output = BytesIO(xlsx_recalc.recalculate_xlsx_bytes(output.getvalue()))
    output.seek(0)
    return output
