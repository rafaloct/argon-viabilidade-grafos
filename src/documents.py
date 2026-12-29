"""Renderização dos documentos do projeto: Carta Consulta e Projeto Definitivo.

Gera HTML autocontido (CSS inline, PT-BR) e PDF simples via fpdf2 a partir do
dict retornado por ``FinancialViabilityDAG.evaluate()`` e dos inputs MVPS.
"""

from __future__ import annotations
import dataclasses
import hashlib
import html
import json
import re
from datetime import date, datetime, timezone
from typing import Any, Dict, List, Tuple

from fpdf import FPDF

from src import checklist_documental, checkup_basa, datas, despacho_agencia, documento_fiscal, endividamento_scr, fno2026, guia_banco, opportunities, participantes_societario, premissas, regimes, regional_policies, socioambiental



_CSS = """
/* ===== Design System Cerrado (Tocantins 2045) — mesma identidade do portal =====
   Paleta: papel #FBF9F1 · territorial #F6F1E2 · zebra #FAF7EE · borda #E6DEC8
   terra #2C1D14 · capim dourado #D49B2A · terra vermelha #C9783B
   vereda #1B4D4F · ceu cerrado #1D4E89 · floresta #2E6F40 · fogo #D94E1F */
* { box-sizing: border-box; }
body { font-family: "Segoe UI", Arial, Helvetica, sans-serif; color: #231B15; margin: 0;
  font-size: 13px; line-height: 1.6; background: #FBF9F1; }
h1, h2, h3, .capa-titulo, .sumario-titulo {
  font-family: "Fraunces", Georgia, "Times New Roman", serif; letter-spacing: -0.01em; }
.doc-header { background: linear-gradient(120deg, #2C1D14 0%, #3a2a1c 60%, #1B4D4F 130%);
  color: #FDF8EA; padding: 26px 42px 30px; position: relative; }
.doc-header::after { content: ""; display: block; position: absolute; left: 0; right: 0; bottom: 0;
  height: 8px; background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='24' height='8' viewBox='0 0 24 8'%3E%3Cpath d='M0 6.5 L6 1.5 L12 6.5 L18 1.5 L24 6.5' fill='none' stroke='%23D49B2A' stroke-width='1'/%3E%3Cpath d='M0 1.5 L6 6.5 L12 1.5 L18 6.5 L24 1.5' fill='none' stroke='%23C9783B' stroke-width='0.75'/%3E%3C/svg%3E");
  background-repeat: repeat-x; }
.doc-header .brand { font-size: 10px; letter-spacing: 3px; text-transform: uppercase;
  color: #D49B2A; margin-bottom: 8px; font-weight: 700; }
.doc-header h1 { font-size: 23px; margin: 0 0 4px 0; font-weight: 700; }
.doc-header .subtitle { color: #E9D8A6; margin: 0; font-size: 12.5px; }
.doc-ref { max-width: 880px; margin: 18px auto 0; padding: 8px 28px;
  font-size: 11px; color: #5C4E42; letter-spacing: 0.3px;
  border-bottom: 1px solid #E6DEC8; }
.doc-ref b { color: #1B4D4F; }
.container { max-width: 880px; margin: 8px auto 26px; padding: 0 28px; }
h2 { font-size: 15.5px; margin: 30px 0 12px; color: #1B4D4F; border-left: 5px solid #D49B2A;
  background: #F6F1E2; padding: 8px 12px; border-radius: 0 6px 6px 0; }
h3 { font-size: 13.5px; color: #231B15; margin: 18px 0 8px; }
.subtitle { color: #5C4E42; margin-bottom: 20px; }
table { border-collapse: collapse; width: 100%; margin: 10px 0 18px 0; font-size: 12.5px;
  background: #ffffff; border-radius: 8px; overflow: hidden;
  box-shadow: 0 1px 3px rgba(44, 29, 20, 0.08); }
th, td { padding: 7px 10px; text-align: left; vertical-align: top; }
th { background: #2C1D14; color: #F6F1E2; font-weight: 600; font-size: 11.5px;
  text-transform: uppercase; letter-spacing: 0.4px; }
td { border-bottom: 1px solid #E6DEC8; }
tbody tr:nth-child(even) td { background: #FAF7EE; }
tbody tr:last-child td { border-bottom: none; }
td.num, th.num { text-align: right; font-variant-numeric: tabular-nums; }
.kpi { display: inline-block; background: #ffffff; border: 1px solid #E6DEC8;
  border-left: 4px solid #D49B2A; border-radius: 8px; padding: 10px 16px;
  margin: 4px 8px 4px 0; min-width: 155px; box-shadow: 0 1px 2px rgba(44,29,20,0.06); }
.kpi .label { font-size: 10px; color: #5C4E42; text-transform: uppercase; letter-spacing: 0.5px; }
.kpi .value { font-size: 18px; font-weight: bold; color: #1B4D4F; margin-top: 2px; }
.alert { background: #FBF3DC; border: 1px solid #D49B2A; border-left-width: 4px;
  padding: 10px 14px; border-radius: 6px; margin: 12px 0; color: #5C4E42; }
p.narrativa { text-align: justify; text-justify: inter-word; margin: 6px 0 14px 0;
  color: #231B15; hyphens: auto; }
/* ===== Ficha técnica — grade campo:valor sem visual de tabela ===== */
dl.ficha { display: grid; grid-template-columns: repeat(2, 1fr); gap: 0 28px;
  margin: 10px 0 18px; background: #FFFFFF; border: 1px solid #E6DEC8;
  border-radius: 8px; padding: 12px 18px; }
dl.ficha .fi { display: flex; justify-content: space-between; align-items: baseline;
  gap: 14px; padding: 6px 0; border-bottom: 1px dotted #E6DEC8; }
dl.ficha .fi:last-child, dl.ficha .fi:nth-last-child(2):nth-child(odd) { border-bottom: none; }
dl.ficha dt { font-size: 10.5px; font-weight: 700; text-transform: uppercase;
  letter-spacing: 0.4px; color: #6f6654; flex-shrink: 0; }
dl.ficha dd { margin: 0; font-size: 12.5px; color: #231B15; text-align: right;
  font-weight: 500; }
/* ===== Demonstrativo contábil — linhas de seção, subtotal e total ===== */
table.stmt td { font-variant-numeric: tabular-nums; }
table.stmt tr.st-sec td { background: #F6F1E2; font-weight: 700; font-size: 11px;
  text-transform: uppercase; letter-spacing: 0.5px; color: #1B4D4F;
  border-bottom: 1px solid #E6DEC8; }
table.stmt tr.st-sub td { border-top: 1px solid #231B15; font-weight: 600;
  background: #FBF9F1; }
table.stmt tr.st-tot td { border-top: 3px double #2C1D14; font-weight: 800;
  color: #1B4D4F; background: #FBF3DC; }
td.neg { color: #C9783B; font-weight: 600; }
/* ===== Checklist de protocolo — agrupado por fase, com chips ===== */
.check-grupo { border: 1px solid #E6DEC8; border-radius: 8px; overflow: hidden;
  margin: 10px 0 18px; background: #FFFFFF; }
.check-fase { background: #F6F1E2; color: #1B4D4F; font-weight: 700; font-size: 11px;
  text-transform: uppercase; letter-spacing: 0.6px; padding: 6px 14px;
  border-bottom: 1px solid #E6DEC8; }
.check-item { display: flex; gap: 12px; align-items: baseline; padding: 8px 14px;
  border-bottom: 1px solid #F1E9D5; font-size: 12.5px; }
.check-item:last-child { border-bottom: none; }
.check-item .doc { flex: 1; color: #231B15; }
.check-item .meta { font-size: 10.5px; color: #6f6654; display: block; margin-top: 2px; }
.chip { display: inline-block; font-size: 9.5px; font-weight: 800; letter-spacing: 0.5px;
  text-transform: uppercase; padding: 2px 8px; border-radius: 99px; white-space: nowrap;
  align-self: center; }
.chip.bloq { background: rgba(217, 78, 31, 0.12); color: #D94E1F; border: 1px solid rgba(217,78,31,.35); }
.chip.req { background: rgba(27, 77, 79, 0.1); color: #1B4D4F; border: 1px solid rgba(27,77,79,.3); }
.chip.cond { background: rgba(138, 92, 14, 0.1); color: #8a5c0e; border: 1px solid rgba(138,92,14,.3); }
.assinaturas { margin: 34px 0 6px; padding: 18px 20px 24px; background: #FFFFFF;
  border: 1px solid #E6DEC8; border-radius: 8px; page-break-inside: avoid; }
.assinaturas .ass-titulo { font-family: "Fraunces", Georgia, serif; font-size: 13.5px;
  font-weight: 700; color: #1B4D4F; margin-bottom: 4px; }
.assinaturas .ass-local-data { font-size: 12px; color: #5C4E42; margin-bottom: 30px; }
.assinaturas .ass-grid { display: flex; gap: 48px; }
.assinaturas .ass-col { flex: 1; text-align: center; }
.assinaturas .ass-linha { border-top: 1px solid #231B15; padding-top: 5px;
  font-size: 11.5px; color: #231B15; font-weight: 600; }
.assinaturas .ass-cargo { font-size: 10.5px; color: #6f6654; margin-top: 2px; }
/* ===== Guia "como usar no banco" (UX-8 — folha de orientação do proponente) ===== */
.guia-banco { max-width: 880px; margin: 26px auto; background: #FFFFFF;
  border: 1px solid #E6DEC8; border-top: 4px solid #D49B2A; border-radius: 8px;
  padding: 20px 26px 14px; }
.guia-banco h2 { margin-top: 0; }
.guia-passo { margin: 0 0 10px; }
.guia-passo-t { font-weight: 700; font-size: 12.5px; color: #1B4D4F; }
.guia-passo p { margin: 2px 0 0; font-size: 12.5px; color: #5C4E42; }
.guia-aviso { margin-top: 12px; font-size: 10.5px; color: #6f6654; font-style: italic;
  border-top: 1px dashed #E6DEC8; padding-top: 8px; }
.nota-legal { max-width: 880px; margin: 22px auto 0; padding: 10px 28px;
  font-size: 10px; color: #6f6654; line-height: 1.5; }
footer.doc-end { max-width: 880px; margin: 18px auto; padding: 12px 28px;
  font-size: 10.5px; color: #6f6654; border-top: 2px solid #D49B2A; }
@media print {
  body { background: #ffffff; }
  .doc-ref { margin: 0 auto; padding: 6px 0; }
  .container { max-width: none; margin: 0; padding: 0 8mm; }
  .doc-header, .doc-header::after, th, h2, .kpi, .alert, .capa-programa {
    -webkit-print-color-adjust: exact; print-color-adjust: exact; }
  h2 { page-break-after: avoid; }
  table, .assinaturas { page-break-inside: avoid; }
}
"""

_CSS_FORMAL = """
/* === Formato oficial imprimível do Projeto Definitivo (padrão documento legado) === */
@page {
  size: A4;
  margin: 22mm 20mm 20mm 20mm;
  @top-center { content: string(docheader); font-size: 9px; color: #555; }
  @bottom-center { content: "Página " counter(page) " de " counter(pages); font-size: 9px; color: #555; }
}
@page :first { @top-center { content: none; } }
body.doc-formal { counter-reset: secnum; margin: 0; background: #FBF9F1; }
.doc-running { display: none; string-set: docheader content(); }
.doc-body { max-width: 880px; margin: 26px auto; padding: 0 28px; }
.capa { min-height: 92vh; display: flex; flex-direction: column; justify-content: space-between;
  text-align: center; padding: 0; background: #FFFFFF; max-width: 880px; margin: 26px auto;
  border: 1px solid #E6DEC8; outline: 4px double #D49B2A; outline-offset: -10px; }
.capa-topo { }
.capa-programa { font-size: 15px; font-weight: bold; letter-spacing: 1.5px; text-transform: uppercase;
  color: #FDF8EA; background: linear-gradient(120deg, #2C1D14 0%, #3a2a1c 55%, #1B4D4F 140%);
  padding: 18px 30px 26px; position: relative; }
.capa-programa::after { content: ""; display: block; position: absolute; left: 0; right: 0; bottom: 0;
  height: 8px; background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='24' height='8' viewBox='0 0 24 8'%3E%3Cpath d='M0 6.5 L6 1.5 L12 6.5 L18 1.5 L24 6.5' fill='none' stroke='%23D49B2A' stroke-width='1'/%3E%3Cpath d='M0 1.5 L6 6.5 L12 1.5 L18 6.5 L24 1.5' fill='none' stroke='%23C9783B' stroke-width='0.75'/%3E%3C/svg%3E");
  background-repeat: repeat-x; }
.capa-centro { padding: 24px 48px; }
.capa-doc-tipo { font-size: 12px; letter-spacing: 4px; color: #8a5c0e; text-transform: uppercase;
  margin-bottom: 16px; font-weight: 700; }
.capa-titulo { font-size: 28px; margin: 8px 0 14px 0; color: #2C1D14; }
.capa-produto { font-size: 14px; color: #5C4E42; }
.capa-id { margin-top: 18px; font-size: 10.5px; color: #6f6654; letter-spacing: 0.4px; }
.capa-rodape { padding: 24px 48px 36px; }
.capa-destino { font-size: 14px; font-weight: bold; margin-bottom: 8px; color: #1B4D4F; }
.capa-local-data { font-size: 13px; color: #231B15; margin-bottom: 22px; }
.capa-plataforma { font-size: 10px; color: #6f6654; letter-spacing: 0.5px; }
.sumario { padding: 32px 0; max-width: 880px; margin: 26px auto; background: #FFFFFF;
  border: 1px solid #E6DEC8; border-radius: 8px; }
.sumario-titulo { text-align: center; border: none; font-size: 17px; letter-spacing: 3px;
  text-transform: uppercase; margin: 0 0 6px; color: #2C1D14; background: none; padding: 0; }
.sumario-titulo::after { content: ""; display: block; width: 64px; height: 3px;
  background: #D49B2A; margin: 8px auto 0; border-radius: 2px; }
ol.toc { list-style: none; padding: 0 48px; margin: 18px 0 8px; counter-reset: toc; }
ol.toc li { counter-increment: toc; padding: 8px 4px; border-bottom: 1px dotted #d3c49d;
  font-size: 13px; color: #231B15; }
ol.toc li::before { content: counter(toc) ".  "; font-weight: bold; color: #1B4D4F; }
section.doc-section { counter-increment: secnum; counter-reset: subsec; }
section.doc-section h2 .sec-num { color: #C9783B; }
section.doc-section h3 { counter-increment: subsec; font-size: 14px; color: #231B15; margin-top: 18px; }
section.doc-section h3::before { content: counter(secnum) "." counter(subsec) "  "; color: #1B4D4F; }
footer.page-footer { display: none; }
@media print {
  body.doc-formal { background: #ffffff; }
  .capa { page-break-after: always; break-after: page; margin: 0 auto; }
  .sumario { page-break-after: always; break-after: page; margin: 0 auto; border: none; border-radius: 0; padding: 0; }
  .guia-banco { page-break-after: always; break-after: page; margin: 0 auto; border: none; border-radius: 0; padding: 0; }
  .doc-body { max-width: none; margin: 0; padding: 0; }
  section.doc-section { page-break-before: always; break-before: page; }
  footer.doc-end { display: none; }
  footer.page-footer { display: block; position: fixed; bottom: 0; left: 0; right: 0;
    font-size: 9px; color: #777; border-top: 1px solid #e2e8f0; padding-top: 4px; text-align: center; }
}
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


_STMT_TOTAL_RE = re.compile(
    r"tota(l|is)\b|l[ií]quid[oa]\b|resultado|saldo|margem|lucro|fontes|usos"
    r"|autogera[cç][aã]o|giro pr[oó]prio$|icms a recolher", re.IGNORECASE
)
# Parcela ("A1.", "B3b.", "(-)"), documento ("[contratação]") e regime não são total, mesmo com essas palavras.
_STMT_PARCELA_RE = re.compile(r"^\W*(\(-\)|\[|[AB]\d+b?\.|lucro (real|presumido)\b)", re.IGNORECASE)


def _e_total(label: str) -> bool:
    return bool(_STMT_TOTAL_RE.search(label)) and not _STMT_PARCELA_RE.match(label)


def _is_neg(cell: Any) -> bool:
    s = str(cell or "").strip()
    return s.startswith("-") or s.startswith("(-") or s.startswith("(−")


def _table(headers: List[str], rows: List[List[Any]], numeric_cols: set | None = None) -> str:
    """Tabela de demonstrativo contábil: header em terra, zebra papel,
    numéricos à direita e semântica automática de linha — o primeiro campo
    contendo 'total'/'líquido'/'resultado'/'saldo' vira linha de total
    (dupla linha superior, padrão de fecho de demonstrativo) e valores
    negativos saem em terra vermelha."""
    numeric_cols = numeric_cols or set()
    head = "".join(
        f'<th class="{"num" if i in numeric_cols else ""}">{_esc(h)}</th>' for i, h in enumerate(headers)
    )
    body_rows = []
    for row in rows:
        label = str(row[0] or "") if row else ""
        cls = ' class="st-tot"' if _e_total(label) else ""
        cells = "".join(
            f'<td class="{"num" if i in numeric_cols else ""}{" neg" if _is_neg(cell) else ""}">'
            f'{cell if isinstance(cell, str) and cell.startswith("<") else _esc(cell)}</td>'
            for i, cell in enumerate(row)
        )
        body_rows.append(f"<tr{cls}>{cells}</tr>")
    return f'<table class="stmt"><thead><tr>{head}</tr></thead><tbody>{"".join(body_rows)}</tbody></table>'


def _ficha(pairs: List[tuple]) -> str:
    """Ficha técnica — grade de campo:valor (2 colunas) para dados cadastrais;
    mais limpa que uma tabela Item/Valor."""
    itens = "".join(
        f'<div class="fi"><dt>{_esc(label)}</dt><dd>{_esc(value)}</dd></div>'
        for label, value in pairs
    )
    return f'<dl class="ficha">{itens}</dl>'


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


def _narrativa(texto: str) -> str:
    """Parágrafo de prosa/memória de cálculo no estilo do documento legado."""
    return f'<p class="narrativa">{texto}</p>'


def _milhar(value: Any) -> str:
    """Inteiro com separador de milhar PT-BR (ex.: 2.000.000)."""
    try:
        return f"{float(value):,.0f}".replace(",", ".")
    except (TypeError, ValueError):
        return "—"


def _dec(value: Any, digits: int = 2) -> str:
    """Decimal PT-BR com vírgula (ex.: 1,54)."""
    try:
        return f"{float(value):.{digits}f}".replace(".", ",")
    except (TypeError, ValueError):
        return "—"


def _plural(n: Any, singular: str, plural: str) -> str:
    return singular if n == 1 else plural


def _veredito_consolidado(result: Dict[str, Any], pol: Dict[str, Any]) -> str:
    """Fail-closed: REPROVACAO_BASA nunca vira 'aprovado' (P0 Gemini).

    O consolidado antigo olhava só a trava de comprometimento; garantias
    insuficientes geravam REPROVACAO_BASA no Check_up e 'aprovado' na
    solvência, no mesmo documento.
    """
    ck = result.get("checkup_basa") or {}
    status = str(ck.get("status_geral") or "").upper()
    if status == "REPROVACAO_BASA":
        return "Reprovado no Check_up BASA — pendências bloqueantes (não aprovado)"
    if status == "ALERTA":
        return "Em análise — alerta no Check_up BASA"
    return "Aprovado" if pol.get("aprovado") else "Em análise"


def _metadados_documento(result: Dict[str, Any], inp: Any, kind: str) -> Dict[str, str]:
    """Run/hash determinístico do documento (P0: metadados ausentes)."""
    try:
        payload = dataclasses.asdict(inp) if dataclasses.is_dataclass(inp) else dict(vars(inp))
    except Exception:
        payload = {"razao_social": getattr(inp, "razao_social", "")}
    canon = json.dumps(
        {"kind": kind, "inputs": payload,
         "usos": (result.get("usos_e_fontes") or {}),
         "kpis": (result.get("indicadores_viabilidade") or {})},
        sort_keys=True, ensure_ascii=False, default=str,
    )
    digest = hashlib.sha256(canon.encode("utf-8")).hexdigest()
    try:
        from src import __version__ as engine_version
    except Exception:
        engine_version = "desconhecida"
    return {
        "run_id": f"run-{digest[:16]}",
        "sha256": digest,
        "engine_version": str(engine_version),
        "kind": kind,
    }


def _alerta_seed_template(inp: Any, result: Optional[Dict[str, Any]] = None) -> str:
    """Superfície do guard anti-seed no documento (P0: vazamento do exemplo).

    Produto diferente do caso-base com campos idênticos ao template charque
    (ex.: subproduto 'Ossos (kg)') exige confirmação explícita no documento,
    não só na API.
    """
    avisos = (result or {}).get("avisos_contaminacao_template") or {}
    campos = avisos.get("campos_suspeitos") or []
    if not campos:
        try:
            from src.engine import detect_template_default_inheritance
            payload = dataclasses.asdict(inp) if dataclasses.is_dataclass(inp) else dict(vars(inp))
            campos = detect_template_default_inheritance(payload).get("campos_suspeitos") or []
            # Documento recebe inputs completos: só idênticos ao modelo contam
            # (ausente já virou default e seria ruído em todo documento).
            campos = [c for c in campos if c.get("origem") == "IDENTICO_AO_MODELO"]
        except Exception:
            campos = []
    if not campos:
        return ""
    nomes = ", ".join(str(c.get("campo")) for c in campos)
    return (
        "ALERTA DE HERANÇA DO CASO-BASE (seed): os campos "
        f"{nomes} estão idênticos ao exemplo-modelo (charque) e exigem "
        "confirmação do proponente antes do protocolo — REQUIRES_CONFIRMATION."
    )


def _alerta_csll_zero(result: Dict[str, Any]) -> str:
    """CSLL provisionada na DRE mas zerada no caixa: divulgar (P0)."""
    dre = result.get("dre_detalhada") or {}
    fc = result.get("fluxo_caixa_detalhado") or {}
    provisionada = sum(float(v or 0) for v in (dre.get("csll_rs") or []))
    paga = sum(float(v or 0) for v in (fc.get("csll_pago_rs") or []))
    if provisionada > 0.01 and paga <= 0.01:
        return (
            f"ALERTA CSLL: {_brl(provisionada)} provisionados na DRE no horizonte "
            "já estão deduzidos na autogeração de caixa no próprio ano de competência "
            "(convenção legada csll_em_caixa=False), sem linha separada de desembolso "
            "diferido (+1 ano como o IRPJ); ativar csll_em_caixa=True explicita a saída "
            "em B3b com diferimento de 1 ano sem dupla contagem."
        )
    return ""


def _identificacao_html(inp: Any, result: Optional[Dict[str, Any]] = None) -> str:
    est = (result or {}).get("estrutura_societaria") or {}
    if not est and any(
        getattr(inp, k, None)
        for k in ("capital_social", "capital_social_integralizado_rs", "data_constituicao", "telefone_contato", "rating_externo")
    ):
        est = participantes_societario.avaliar_estrutura_societaria(inp, result)
    id_comp = est.get("identificacao_complementar") or {}
    cap_soc = est.get("capital_social") or {}

    intro = _narrativa(
        f"O presente projeto de viabilidade econômica e financeira refere-se à implantação de "
        f"{_esc(inp.razao_social)}, unidade produtiva de {_esc(inp.produto_principal)} sediada no "
        f"município de {_esc(inp.municipio)}/{_esc(inp.uf)}, inserida no vetor estratégico "
        f"{_esc(inp.vetor_tocantins_2045_code)} do Tocantins 2045."
    )
    ficha_pairs: List[tuple] = [
        ("Razão Social", inp.razao_social),
        ("Município / UF", f"{inp.municipio}/{inp.uf}"),
        ("Setor", inp.setor),
        ("Produto Principal", inp.produto_principal),
        ("Subproduto", inp.subproduto_nome),
        ("CNPJ/CPF", inp.cnpj_ou_cpf or "—"),
        ("Vetor Estratégico TO-2045", inp.vetor_tocantins_2045_code),
        ("Regime Tributário", regimes.declaracao(result or {}, inp)),
    ]
    if id_comp.get("data_constituicao"):
        ficha_pairs.append(("Data de Constituição", id_comp["data_constituicao"]))
    if id_comp.get("telefone_contato"):
        ficha_pairs.append(("Telefone de Contato", id_comp["telefone_contato"]))
    if id_comp.get("lucro_liquido_atual_rs") is not None:
        ficha_pairs.append(("Lucro Líquido Atual", _brl(id_comp["lucro_liquido_atual_rs"])))
    if id_comp.get("patrimonio_liquido_atual_rs") is not None:
        ficha_pairs.append(("Patrimônio Líquido Atual", _brl(id_comp["patrimonio_liquido_atual_rs"])))
    rating_ext = id_comp.get("rating_externo") or {}
    if rating_ext.get("nota"):
        ficha_pairs.append((
            "Avaliação de Risco Externa (Bloco 13)",
            f"{rating_ext.get('agencia', 'Agência')} — {rating_ext.get('nota')}"
            + (f" ({rating_ext['data_referencia']})" if rating_ext.get("data_referencia") else ""),
        ))

    cap_html = ""
    if cap_soc.get("informado"):
        cap_rows = [
            ["Capital Social Autorizado", _brl(cap_soc["autorizado_rs"]) if cap_soc.get("autorizado_rs") is not None else "—"],
            ["Capital Social Subscrito", _brl(cap_soc["subscrito_rs"]) if cap_soc.get("subscrito_rs") is not None else "—"],
            ["Capital Social Integralizado", _brl(cap_soc["integralizado_rs"]) if cap_soc.get("integralizado_rs") is not None else "—"],
            ["Capital a Integralizar", _brl(cap_soc["a_integralizar_rs"]) if cap_soc.get("a_integralizar_rs") is not None else "—"],
        ]
        if cap_soc.get("tipo_participacao"):
            cap_rows.append(["Tipo de Participação (Quotas / Ações)", str(cap_soc["tipo_participacao"])])
        if cap_soc.get("quantidade_quotas_acoes") is not None:
            cap_rows.append(["Quantidade de Quotas / Ações", _milhar(cap_soc["quantidade_quotas_acoes"])])
        if cap_soc.get("valor_unitario_rs") is not None:
            cap_rows.append(["Valor Unitário da Quota / Ação", _brl(cap_soc["valor_unitario_rs"])])
        if cap_soc.get("cobertura_endividamento_pct") is not None:
            cap_rows.append([
                "Cobertura Capital Integralizado / Endividamento (Trava #4 >= 30%)",
                f"{_pct(cap_soc['cobertura_endividamento_pct'])} ({'Atende' if cap_soc.get('atende_piso_checkup_30pct') else 'Insuficiente'})",
            ])
        cap_html = "<h3>Capital Social da Empresa (Bloco 1 — Carta Consulta)</h3>" + _table(
            ["Componente do Capital Social", "Valor / Especificação"],
            cap_rows,
        )
        for al in cap_soc.get("alertas") or []:
            cap_html += f'<div class="alert">{_esc(al)}</div>'

    meta = _metadados_documento(result or {}, inp, "documento")
    meta_html = _ficha([
        ("Run ID", meta["run_id"]),
        ("SHA-256 (entradas + KPIs)", meta["sha256"]),
        ("Versão do motor", meta["engine_version"]),
    ])
    seed = _alerta_seed_template(inp, result)
    seed_html = f'<div class="alert">{_esc(seed)}</div>' if seed else ""
    return intro + _ficha(ficha_pairs) + seed_html + meta_html + cap_html


def _usos_e_fontes_html(result: Dict[str, Any]) -> str:
    uf = result.get("usos_e_fontes", {})
    intro = _narrativa(
        f"O quadro de usos e fontes consolida, para o primeiro ano, os recursos já realizados e a "
        f"realizar pelo empreendimento. Os usos totais de {_brl(uf.get('usos_total_rs'))} são "
        f"integralmente cobertos pelas fontes — {_brl(uf.get('financiamento_fomento_rs'))} do fundo "
        f"constitucional, {_brl(uf.get('recursos_terceiros_giro_rs'))} de recursos de terceiros para "
        f"capital de giro e {_brl(uf.get('recursos_proprios_rs'))} de recursos próprios do "
        f"empresário —, respeitada a invariante contábil usos = fontes."
    )
    tabela = intro + _money_table([
        ("Usos totais", uf.get("usos_total_rs")),
        ("Financiamento de fomento", uf.get("financiamento_fomento_rs")),
        ("Recursos de terceiros (giro)", uf.get("recursos_terceiros_giro_rs")),
        ("Recursos próprios (aporte)", uf.get("recursos_proprios_rs")),
        ("Fontes totais", uf.get("fontes_total_rs")),
    ])
    split = result.get("usos_fontes_split_realizado") or {}
    if split:
        tabela += "<h3>Realizado x A Realizar</h3>" + _table(
            ["Grupo", "Realizado", "A realizar"],
            [
                ["Usos", _brl(split.get("usos_realizado_rs")), _brl(split.get("usos_a_realizar_rs"))],
                ["Fontes", _brl(split.get("fontes_realizado_rs")), _brl(split.get("fontes_a_realizar_rs"))],
            ],
            numeric_cols={1, 2},
        )
    return tabela


def _financiamento_html(result: Dict[str, Any], inp: Any) -> str:
    resumo = result.get("resumo_investimento", {})
    fin_pct = float(getattr(inp, "pct_financiamento_fomento", 0.0) or 0.0) * 100.0
    giro_pct = float(getattr(inp, "pct_capital_giro_associado", 0.0) or 0.0) * 100.0
    intro = _narrativa(
        f"O financiamento de fomento participa com {fin_pct:.0f}% dos itens financiáveis, cabendo a "
        f"participação de recursos próprios do empresário de {100.0 - fin_pct:.0f}%. No primeiro ano "
        f"não há necessidade de inversões próprias em giro na empresa, atendida pelo capital de giro "
        f"associado de até {giro_pct:.0f}% dos investimentos fixos financiados."
    )
    giro = fno2026.giro_do_resultado(result, inp)
    if giro:
        intro += _narrativa(_esc(giro["texto"]))
    return intro + _money_table([
        ("Investimento fixo total", resumo.get("inv_fixo_total_rs")),
        ("Investimento total do empreendimento", resumo.get("inv_total_empreendimento_rs")),
        ("Financiamento de fomento", resumo.get("financiamento_fomento_rs")),
        ("Itens financiaveis a realizar (fixo a realizar + projeto + giro associado)", resumo.get("carta_consulta_total_rs")),
        ("Usos a realizar (total do empreendimento)", (result.get("usos_fontes_split_realizado") or {}).get("usos_a_realizar_rs")),
    ])


def _enquadramento_html(result: Dict[str, Any], inp: Any) -> str:
    enq = result.get("enquadramento_e_financiadores", {})
    intro = _narrativa(
        f"O empreendimento enquadra-se como {_esc(enq.get('enquadramento_societario_tributario'))}, "
        f"sendo competente para o financiamento o {_esc(enq.get('fundo_constitucional_competente'))}, "
        f"operado na região por {_esc(enq.get('instituicao_gestora_regional'))}. Pela classificação "
        f"{_esc(enq.get('classificacao_bndes'))}, observam-se as linhas elegíveis abaixo, com seus "
        f"tetos financiáveis, amparo legal e garantias admitidas."
    )
    enq_det = enq.get("enquadramento_detalhado") or {}
    ficha_enq = [
        ("Porte / Enquadramento", enq.get("enquadramento_societario_tributario")),
        ("Faixa oficial FNO", enq.get("porte_fno_label") or enq.get("porte_fno_codigo")),
        ("Fundo constitucional", enq.get("fundo_constitucional_competente")),
        ("Instituição gestora", enq.get("instituicao_gestora_regional")),
        ("Classificação BNDES", enq.get("classificacao_bndes")),
    ]
    if enq_det.get("criterio_determinante") and enq_det.get("criterio_determinante") != "ROB_PROPONENTE":
        ficha_enq.append(("Critério determinante (GAP-04)", enq_det.get("criterio_determinante")))
        if enq_det.get("rob_enquadramento_rs") is not None:
            ficha_enq.append(("ROB / RABAP de enquadramento", _brl(enq_det.get("rob_enquadramento_rs"))))
    info = intro + _ficha(ficha_enq)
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
    alertas_extra = "".join(
        f'<div class="alert">{_esc(a)}</div>'
        for a in (enq_det.get("alertas_enquadramento") or [])
    )
    return info + tabela + alerta_html + alertas_extra


def _checklist_documental_html(result: Dict[str, Any], inp: Any) -> str:
    """Documentação Obrigatória para Protocolo — checklist por linha de fomento
    elegível, com fase do processo de crédito, obrigatoriedade, órgão emissor e
    base legal de cada documento (src/checklist_documental.py)."""
    enq = result.get("enquadramento_e_financiadores", {}) or {}
    aplicado = checklist_documental.aplicar_checklist(
        {
            "programa_fomento": getattr(inp, "programa_fomento", "") or "",
            "uf": getattr(inp, "uf", "") or "",
        },
        enq,
    )
    blocos = aplicado.get("checklist") or []
    if not blocos:
        return ""
    n_bloq = aplicado.get("total_bloqueantes_protocolo", 0)
    partes = [
        _narrativa(
            f"A relação abaixo consolida a documentação exigida para o protocolo da proposta "
            f"junto aos gestores das linhas de fomento elegíveis, organizada pela fase do "
            f"processo de crédito em que cada peça é exigida. Os itens marcados como "
            f"bloqueantes ({n_bloq} ao todo, nas fases de cadastro e projeto) impedem o "
            f"próprio registro da proposta; os demais são exigidos até a formalização das "
            f"garantias, o licenciamento ou a contratação. A base legal de cada exigência é "
            f"informada; quando a exigência é usual de mercado, recomenda-se confirmá-la com "
            f"o gestor da linha."
        )
    ]
    for bloco in blocos:
        partes.append(f"<h3>{_esc(bloco['nome'])}</h3>")
        partes.append(
            _narrativa(
                f"O protocolo no {_esc(bloco['gestor'])} exige {bloco['total_documentos']} "
                f"documentos, dos quais {len(bloco['documentos_bloqueantes_protocolo'])} "
                f"obrigatórios já nas fases de cadastro e projeto — ausências nesse grupo "
                f"impedem o protocolo da proposta."
            )
        )
        por_fase: Dict[str, List[Dict[str, Any]]] = {}
        for d in bloco["documentos"]:
            por_fase.setdefault(d["fase"], []).append(d)
        grupo = ['<div class="check-grupo">']
        for fase, docs in por_fase.items():
            grupo.append(f'<div class="check-fase">Fase: {_esc(fase)}</div>')
            for d in docs:
                if d.get("bloqueia_protocolo"):
                    chip = '<span class="chip bloq">Bloqueia protocolo</span>'
                elif d["obrigatorio"]:
                    chip = '<span class="chip req">Obrigatório</span>'
                else:
                    chip = '<span class="chip cond">Condicional</span>'
                meta = f'{_esc(d["orgao_emissor"])}'
                if d.get("base_legal"):
                    meta += f' · {_esc(d["base_legal"])}'
                grupo.append(
                    f'<div class="check-item">{chip}<div class="doc">{_esc(d["doc"])}'
                    f'<span class="meta">{meta}</span></div></div>'
                )
        grupo.append("</div>")
        partes.append("".join(grupo))
        fontes = bloco.get("fontes_oficiais") or []
        if fontes:
            partes.append(
                _narrativa(
                    "Portais, formulários e modelos oficiais disponibilizados pelo "
                    "gestor da linha para instruir a proposta:"
                )
            )
            fontes_rows = [
                [f["titulo"], f["tipo"], f["url"], f.get("contem", "—")]
                for f in fontes
            ]
            partes.append(
                _table(
                    ["Fonte Oficial", "Tipo", "Endereço", "Conteúdo"],
                    fontes_rows,
                )
            )
    return "".join(partes)


def _kpis_html(result: Dict[str, Any], inp: Any) -> str:
    ind = result.get("indicadores_viabilidade", {})
    proj = result.get("projecao_anual", {})
    n_years = max((len(v) for v in proj.values() if isinstance(v, list)), default=6)
    intro = _narrativa(
        f"Este item analisa o retorno dos investimentos aplicados no empreendimento dentro dos "
        f"períodos projetados, determinando se o capital obterá resultado superior ao de outras "
        f"opções do mercado de investimentos. O valor atual do fluxo de caixa descontado para o "
        f"período de {n_years} anos, à taxa mínima de atratividade de {premissas.tma_usada_pct(result, inp)} ao ano, é de "
        f"{_brl(ind.get('vp_fluxos_descontados_rs'))}, apresentando diferença de "
        f"{_brl(ind.get('vpl_liquido_12aa_rs'))} para os investimentos deste projeto."
    )
    payback_anos = ind.get("payback_descontado_anos")
    payback_txt = (
        f"{payback_anos} anos" if isinstance(payback_anos, (int, float))
        else "não alcançado no horizonte"
    )
    alertas_html = ""
    alertas_viab = [a for a in (ind.get("alertas_viabilidade") or []) if a]
    if alertas_viab:
        alertas_html = (
            "<div class='alerta-metodologico' style='margin-top:0.6rem'>"
            + "<br/>".join(f"ATENÇÃO — {_esc(a)}" for a in alertas_viab)
            + "</div>"
        )
    return intro + _kpi_cards([
        (f"VPL Líquido ({premissas.tma_usada_pct(result, inp)} a.a.)", _brl(ind.get("vpl_liquido_12aa_rs"))),
        ("TIR (6 anos)", _pct(ind.get("tir_interna_6_anos_pct"))),
        ("Payback descontado", payback_txt),
        ("VP dos fluxos descontados", _brl(ind.get("vp_fluxos_descontados_rs"))),
    ]) + alertas_html


def _projecao_html(result: Dict[str, Any], inp: Any) -> str:
    proj = result.get("projecao_anual", {})
    curva = list(getattr(inp, "curva_ocupacao_capacidade", []) or [])
    occ_ini = f"{curva[0] * 100:.0f}%" if curva else "—"
    occ_max = f"{max(curva) * 100:.0f}%" if curva else "—"
    intro = _narrativa(
        f"A projeção parte da capacidade instalada de {_milhar(inp.capacidade_instalada_anual_kg)} "
        f"kg/ano de {_esc(inp.produto_principal)}, comercializado a "
        f"{_brl(inp.preco_venda_principal_kg)}/kg, com curva de ocupação de {occ_ini} no 1º ano até "
        f"{occ_max} em regime. A ficha técnica unitária exige {_dec(inp.coef_materia_prima_por_kg)} kg de "
        f"matéria-prima e {_dec(inp.coef_mat_secundario_por_kg)} kg de material secundário por kg "
        f"produzido, cotados a {_brl(inp.preco_materia_prima_kg)}/kg e "
        f"{_brl(inp.preco_mat_secundario_kg)}/kg, respectivamente."
    )
    n_years = max((len(v) for v in proj.values() if isinstance(v, list)), default=0)
    headers = ["Indicador"] + [f"Ano {t + 1}" for t in range(n_years)]
    rows = []
    for key, label in _PROJECTION_ROWS:
        valores = proj.get(key, []) or []
        if key in ("peo_rs", "pef_rs"):
            rows.append([label] + [_equilibrio(v, _brl) for v in valores])
        else:
            rows.append([label] + [_brl(v) for v in valores])
    return intro + _table(headers, rows, numeric_cols=set(range(1, n_years + 1))) + _embalagem_html(result)


def _embalagem_html(result: Dict[str, Any]) -> str:
    """Memória de embalagem (embalagem_detalhada): custo anual dos materiais de
    acondicionamento que integram o custo dos produtos vendidos — saco a vácuo
    de 30 kg (70% da produção), saco de 1 kg (30%) e caixa de papelão."""
    emb = result.get("embalagem_detalhada") or {}
    chaves = [
        ("saco_vacuo_30kg_rs", "Saco a vácuo 30 kg (70% da produção)"),
        ("saco_1kg_rs", "Saco 1 kg (30% da produção)"),
        ("caixa_papelao_rs", "Caixa de papelão (1 cx / 30 kg)"),
        ("custo_total_rs", "Custo total de embalagem"),
    ]
    linhas = [(key, label) for key, label in chaves if emb.get(key)]
    if not linhas:
        return ""
    intro = _narrativa(
        "A memória de embalagem discrimina, ano a ano, o custo dos materiais de "
        "acondicionamento do produto, componente do custo dos produtos vendidos."
    )
    n = max(len(emb.get(key) or []) for key, _ in linhas)
    headers = ["Material de embalagem"] + [f"Ano {t + 1}" for t in range(n)]
    rows = [[label] + [_brl(v) for v in (emb.get(key) or [])] for key, label in linhas]
    return "<h3>Memória de Embalagem</h3>" + intro + _table(headers, rows, numeric_cols=set(range(1, n + 1)))


def _auditoria_html(result: Dict[str, Any]) -> str:
    aud = result.get("auditoria_grafo", {})
    tabela = _narrativa(
        "Registra o modo de cálculo efetivo do grafo de viabilidade e a trilha de dependências "
        "percorrida pelo motor, conferindo rastreabilidade integral aos números do documento."
    ) + _table(
        ["Item", "Valor"],
        [
            ["Modo corrigido (bugs da planilha legada)", "Sim" if aud.get("modo_corrigido") else "Não"],
            ["Regime tributário efetivo", aud.get("regime_tributario_efetivo")],
            ["Regime de consumo efetivo", aud.get("regime_consumo_efetivo")],
            ["TMA efetiva (a.a.)", aud.get("tma_efetiva_aa")],
            ["Nós calculados no DAG", aud.get("nos_calculados")],
            ["Arestas ativas", aud.get("arestas_ativas")],
        ],
    )
    trilha = result.get("trilha_auditoria") or []
    if trilha:
        passos = "".join(f"<li>{_esc(p)}</li>" for p in trilha)
        tabela += f"<h3>Trilha de Auditoria</h3><ul>{passos}</ul>"
    return tabela


def _despacho_agencia_html(result: Dict[str, Any], inp: Any) -> str:
    """Seção 27 do Projeto Definitivo: Revisão Trabalhista, Cofre de Arquivos
    Obrigatórios, Roteiro de Agências Competentes e Termo Tripartite TO-2045."""
    try:
        pkg = despacho_agencia.build_agency_dispatch_package(result, inp)
    except Exception:
        return "<p>Roteiro de despacho indisponível no momento da geração.</p>"
    trab = pkg.get("revisao_plano_e_processos_trabalhistas") or {}
    otim = trab.get("simulacao_otimizacao_trabalhista") or {}
    cofre = pkg.get("cofre_acumulo_arquivos_obrigatorios") or {}
    ags = pkg.get("roteiro_agencias_competentes") or []
    desps = pkg.get("despachos_por_entidade") or []

    rows_trab = [
        ["Empregos Diretos Formais (MOD + MOI)", f"{trab.get('empregos_diretos_formais', 0)} posto(s)"],
        ["Empregos Indiretos Estimados (Matriz 1993 +70%)", f"{trab.get('empregos_indiretos_estimados_to1993', 0)} posto(s)"],
        ["Folha Anual Consolidada", _brl(trab.get("folha_anual_total_rs", 0.0))],
        ["Alíquota Recomendada de Encargos Sociais", f"{(otim.get('decomposicao_provisoes_clt') or {}).get('aliquota_tecnica_recomendada_pct', 0.0):.2f}%"],
        ["Progresso no Cofre de Arquivos Obrigatórios", f"{cofre.get('indice_acumulo_pct', 0.0):.1f}% ({cofre.get('total_ja_acumulados', 0)}/{cofre.get('total_documentos_mapeados', 0)})"],
    ]
    rows_ag = [
        [str(a.get("ordem")), a.get("entidade_competente"), a.get("onde_ir"), a.get("demanda_a_resolver"), a.get("comprovante_saida")]
        for a in ags
    ]
    rows_desp = [
        [d.get("id"), d.get("destinatario"), d.get("finalidade")]
        for d in desps
    ]
    return (
        _narrativa(
            "Consolida a revisão preventiva de obrigações trabalhistas e previdenciárias (CNDT/TST, CRF-FGTS, CND RFB/INSS, eSocial e NR-31), "
            "o acúmulo progressivo de arquivos obrigatórios por fase e o roteiro presencial para protocolo nas agências competentes, "
            "fechando o ciclo proposto na Tabela Inicial (Plano Estratégico 1993 ASPLAN → Diagnóstico 2026 → Tocantins 2045)."
        )
        + "<h3>Indicadores Trabalhistas e Cofre Documental</h3>"
        + _table(["Indicador", "Valor / Situação"], rows_trab)
        + "<h3>Roteiro Presencial nas Agências Competentes</h3>"
        + _table(["Passo", "Entidade Competente", "Local", "Demanda", "Comprovante Exigido"], rows_ag)
        + "<h3>Minutas de Despacho Emitidas por Entidade</h3>"
        + _table(["Código", "Destinatário", "Finalidade"], rows_desp)
    )


def _page(title: str, inp: Any, body_sections: List[str], subtitle: str) -> str:
    sections = "\n".join(body_sections)
    emissao = datas.hoje().strftime("%d/%m/%Y")
    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<title>{_esc(title)}</title>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,600;9..144,700&display=swap">
<style>{_CSS}</style>
</head>
<body>
<header class="doc-header">
  <div class="brand">Plataforma Desenvolve TO · Tocantins 2045</div>
  <h1>{_esc(title)}</h1>
  <div class="subtitle">{_esc(subtitle)}</div>
</header>
<div class="doc-ref">Ref.: <b>{_esc(title)}</b> — {_esc(inp.razao_social)} · {_esc(inp.municipio)}/{_esc(inp.uf)} · Emitido em {emissao} · Documento eletrônico para análise bancária</div>
<main class="container">
{sections}
</main>
<div class="nota-legal">Documento gerado eletronicamente pela Plataforma Desenvolve TO (Tocantins 2045). Os valores decorrem de cálculo auditável a partir dos dados declarados pelo proponente, das premissas do modelo listadas neste documento e de fontes oficiais (Receita Federal, BCB, SUDECO, BNDES). Este documento é instrumento de apresentação e análise preliminar — não constitui aprovação de crédito nem garantia de contratação.</div>
<footer class="doc-end">Plataforma Desenvolve TO — Tocantins 2045 · Motor Argon Viability Graph</footer>
</body>
</html>"""


def _oportunidades_html(result: Dict[str, Any], inp: Any) -> str:
    """Radar de oportunidades convergentes com o projeto (M90).

    Lista instrumentos de fomento live+snapshot elegíveis no município do
    empreendimento, ordenados por afinidade temática com o produto/setor.
    O feed pode falhar sem derrubar o documento — nesse caso a seção sai
    com nota honesta de indisponibilidade.
    """
    payload = {
        "municipio": getattr(inp, "municipio", "") or "",
        "produto_principal": getattr(inp, "produto_principal", "") or "",
        "subproduto_nome": getattr(inp, "subproduto_nome", "") or "",
        "setor": getattr(inp, "setor", "") or "",
    }
    try:
        match = opportunities.opportunities_for_project(payload, limite=8)
    except Exception:  # noqa: BLE001 — feed externo não pode quebrar o doc
        match = {"municipio": payload["municipio"], "total_municipio": 0,
                 "oportunidades": [], "indisponivel": True}

    opps = match.get("oportunidades") or []
    total = match.get("total_municipio", 0)
    municipio = match.get("municipio") or payload["municipio"] or "o município"

    if not opps:
        nota = (
            "Não foi possível consultar o radar de oportunidades no momento da "
            "emissão." if match.get("indisponivel")
            else f"Nenhuma oportunidade adicional foi mapeada para { _esc(municipio) } "
                 "no radar atual."
        )
        return _narrativa(
            f"{nota} O Observatório Territorial da plataforma pode ser "
            "consultado para verificação atualizada antes do protocolo."
        )

    linhas = []
    for o in opps:
        valor = _brl(o.get("valor_global")) if o.get("valor_global") else "—"
        linhas.append([
            f"{o.get('titulo')}\n[{o.get('id')}]",
            f"{o.get('fonte')} · {o.get('orgao_concessor') or '—'}",
            valor,
            f"{o.get('status')} · {o.get('prazo_submissao')}",
        ])
    intro = _narrativa(
        f"O radar de fomento da plataforma mapeou <strong>{total}</strong> "
        f"oportunidade(s) potencialmente elegível(is) para empreendimentos em "
        f"<strong>{_esc(municipio)}</strong> (transferências especiais, emendas, "
        "incentivos estaduais e editais). As mais convergentes com o objeto do "
        "projeto constam abaixo — a existência do instrumento sinaliza demanda "
        "pública e fontes complementares de capital, sem constituir garantia de "
        "concessão: situação, exigências e prazos devem ser confirmados na fonte "
        "oficial antes do protocolo."
    )
    return intro + _table(
        ["Oportunidade", "Fonte / Órgão", "Valor Global", "Situação · Prazo"],
        linhas,
    )


def _politica_regional_html(inp: Any, result: Dict[str, Any]) -> str:
    pol = regional_policies.evaluate_regional_policy_benefits(inp, result)
    score_info = pol.get("score_tocantins_2045", {})
    fno_info = pol.get("diretrizes_fno_basa", {})
    est_info = pol.get("incentivos_estaduais_to", {})
    finam_info = pol.get("incentivo_federal_finam_sudam", {})
    alerta_ibs = pol.get("alerta_transicao_ibs_2029_2032", {})
    progs_est = est_info.get("programas_elegiveis") or []
    est_desc = (
        f"{', '.join(progs_est)} (ICMS efetivo estimado ~{est_info.get('aliquota_efetiva_recomendada_pct')}%)"
        if progs_est
        else "Nenhum incentivo estadual específico de ICMS aplicável ao setor/CNAE/UF"
    )
    finam_desc = (
        "Elegível (Lucro Real — 18% IR ao FINAM + redução de 75% do IRPJ)"
        if finam_info.get("elegivel")
        else finam_info.get("motivo_enquadramento", "Exige apuração pelo Lucro Real")
    )
    tabela = _table(
        ["Dimensão da Política Regional", "Diagnóstico e Benefício Aplicável"],
        [
            ["Tipologia PNDR (Decreto nº 11.962/2024)", f"{pol.get('tipologia_pndr')} ({pol.get('microrregiao')})"],
            ["Prioridade Legal FNO (Art. 159 CF/88)", fno_info.get("prioridade_legal_art159")],
            ["Teto Financiável de Itens Fixos", f"{fno_info.get('teto_financiamento_texto')} ({fno_info.get('teto_financiamento_fonte')})"],
            ["Teto do Giro Associado", f"1/3 do financiamento total, nas linhas empresariais ({fno2026.FONTE_GIRO})"],
            ["Bônus de Adimplência FNO", f"Taxa cai de {fno_info.get('taxa_nominal_anual_pct')}% para {fno_info.get('taxa_com_bonus_adimplencia_pct')}% a.a."],
            ["Incentivos Fiscais Estaduais (TO — 7 Leis SICS-TO)", est_desc],
            ["Incentivo Federal FINAM / SUDAM (Lei nº 9.532/1997)", finam_desc],
            ["Transição Reforma Tributária (ICMS → IBS 2029–2032)", alerta_ibs.get("mensagem", "Transição gradual 2029–2032 (EC 132/2023 e LC 214/2025).")],
            ["Score de Impacto Tocantins 2045", f"{score_info.get('score_total')}/100 — {score_info.get('classificacao')}"],
        ]
    )
    parecer = f'<div class="alert" style="background: #f0fdf4; border-color: #22c55e; color: #14532d;"><strong>Parecer Socioeconômico Oficial:</strong><br/>{_esc(pol.get("parecer_socioeconomico_formal"))}</div>'
    return tabela + parecer


def _orcamento_capex_html(result: Dict[str, Any], inp: Any) -> str:
    """Seções 1.3/1.4 do documento legado — investimentos a realizar
    discriminados por categoria (qtd × unitário × total)."""
    det = result.get("detalhamento_capex", {})
    itens = det.get("itens") or []
    resumo = result.get("resumo_investimento", {})
    inv_fixo = float(resumo.get("inv_fixo_total_rs") or 0.0)
    terreno = float(getattr(inp, "terreno_realizado_rs", 0.0) or 0.0)
    html = _narrativa(
        f"Os investimentos fixos com a implantação desta unidade produtiva estão orçados em "
        f"{_brl(inv_fixo)}, dos quais {_brl(terreno)} já realizados em terreno e "
        f"{_brl(inv_fixo - terreno)} a aplicar, discriminados a seguir com quantidades e preços "
        f"unitários de mercado."
    )
    if itens:
        grupos: Dict[str, List[Dict[str, Any]]] = {}
        for it in itens:
            grupos.setdefault(str(it.get("categoria", "outros")), []).append(it)
        for cat, lista in grupos.items():
            total = sum(float(i.get("quantidade", 0) or 0) * float(i.get("valor_unitario", 0) or 0) for i in lista)
            rows = [
                [i.get("descricao", "—"), i.get("quantidade", 0), _brl(i.get("valor_unitario")), _brl(float(i.get("quantidade", 0) or 0) * float(i.get("valor_unitario", 0) or 0))]
                for i in lista
            ]
            rows.append([f"Subtotal — {cat.replace('_', ' ').title()}", "", "", _brl(total)])
            html += f"<h3>{_esc(cat.replace('_', ' ').title())}</h3>" + _table(
                ["Item", "Qtd", "Unitário", "Total"], rows, numeric_cols={1, 2, 3}
            )
    resumo = result.get("resumo_investimento", {})
    html += _money_table([
        ("Máquinas e equipamentos", inp.maquinas_equipamentos_total_rs),
        ("Móveis e utensílios", inp.moveis_utensilios_total_rs),
        ("Obras civis", inp.obras_civis_total_rs),
        ("Veículo", inp.veiculo_total_rs),
        ("Instalações", inp.instalacoes_total_rs),
        ("Montagem e engenharia", inp.montagem_engenharia_total_rs),
        ("Ensaios operacionais", inp.ensaios_operacionais_total_rs),
        ("Treinamento", inp.treinamento_total_rs),
        ("Investimento fixo a realizar", resumo.get("inv_fixo_total_rs", 0) - inp.terreno_realizado_rs),
    ])
    return html


def _quadro_pessoal_html(result: Dict[str, Any], inp: Any) -> str:
    det = result.get("detalhamento_pessoal", {})
    itens = det.get("itens") or []
    encargos_pct = float(getattr(inp, "encargos_sociais_pct", 0.0) or 0.0) * 100.0
    html = ""
    if itens:
        rows = [
            [p.get("funcao", "—"), p.get("quantidade", 0), _brl(p.get("salario_mensal")),
             _brl(float(p.get("quantidade", 0) or 0) * float(p.get("salario_mensal", 0) or 0) * 13.0),
             "Direta (MOD)" if str(p.get("tipo", "")).upper() == "MOD" else "Indireta (MOI)"]
            for p in itens
        ]
        html += _table(["Função", "Qtd", "Salário mensal", "Anual (×13)", "Tipo"], rows, numeric_cols={1, 2, 3})
    html += _money_table([
        ("Folha direta anual (MOD)", det.get("folha_direta_anual_rs")),
        ("Folha indireta anual (MOI)", det.get("folha_indireta_anual_rs")),
    ])
    html += _narrativa(
        f"* Os salários anuais incluem o 13º salário. Os encargos sociais incidem à razão de "
        f"{encargos_pct:.0f}% sobre a mão-de-obra direta e indireta."
    )
    return html


# As parcelas somam até o capital de giro próprio, nos dois formatos.
_GIRO_ROWS = [
    ("caixa_minimo_rs", "Caixa mínimo"),
    ("financiamento_vendas_rs", "Financiamento de vendas (clientes)"),
    ("estoque_materia_prima_rs", "Estoque de matéria-prima"),
    ("estoque_material_secundario_rs", "Estoque de material secundário"),
    ("estoque_produto_acabado_rs", "Estoque de produtos acabados"),
    ("credito_fornecedores_rs", "(-) Crédito de fornecedores"),
    ("desconto_duplicatas_rs", "(-) Desconto de duplicatas"),
    ("impostos_a_recolher_rs", "(-) Impostos a recolher"),
    ("iva_credito_apropriar_rs", "Créditos de IVA a apropriar"),
    ("fco_capital_giro_associado_rs", "(-) Recurso de giro FNO/FCO"),
    ("capital_giro_proprio_rs", "Capital de giro próprio"),
]


def _linhas_do_giro(ncg: Dict[str, Any]) -> List[Tuple[str, List[float]]]:
    """Linhas da composição. Créditos de IVA só aparecem quando existem."""
    return [(label, ncg.get(key) or []) for key, label in _GIRO_ROWS
            if key != "iva_credito_apropriar_rs" or any(ncg.get(key) or [])]


def _ncg_html(result: Dict[str, Any], inp: Any) -> str:
    ncg = result.get("capital_giro_detalhado", {})
    if not ncg:
        return ""
    intro = _narrativa(
        f"A necessidade de capital de giro é apurada pela metodologia Fleuriet: somam-se as "
        f"necessidades cíclicas — caixa mínimo de {inp.prazo_caixa_minimo_dias:.0f} dias sobre "
        f"custos e despesas descaixados, financiamento de {inp.pct_vendas_a_prazo * 100:.0f}% das "
        f"vendas a prazo médio de {inp.prazo_medio_vendas_dias:.0f} dias e estoques de "
        f"matéria-prima ({inp.prazo_estoque_mp_dias:.0f} dias), material secundário "
        f"({inp.prazo_estoque_ms_dias:.0f} dias) e produtos acabados "
        f"({inp.prazo_estoque_pa_dias:.0f} dias) — e deduzem-se os recursos espontâneos "
        f"(fornecedores a {inp.prazo_fornecedores_dias:.0f} dias, desconto de duplicatas e impostos "
        f"a recolher). O saldo é o capital de giro próprio exigido, complementado pelo giro "
        f"associado do fundo constitucional."
    )
    n = max((len(v) for v in ncg.values() if isinstance(v, list)), default=0)
    headers = ["Componente"] + [f"Ano {t + 1}" for t in range(n)]
    rows = [[label] + [_brl(v) for v in valores] for label, valores in _linhas_do_giro(ncg)]
    return intro + _table(headers, rows, numeric_cols=set(range(1, n + 1))) + _fleuriet_html(result)


def _fleuriet_html(result: Dict[str, Any]) -> str:
    """Dinâmica de Fleuriet mensal (FILA-FLEUR-01): resumo anual do tripé
    NCG/CDG/ST, série mensal completa e alerta de efeito tesoura."""
    fl = result.get("fleuriet_mensal") or {}
    serie = fl.get("serie_mensal") or []
    resumo = fl.get("resumo_anual") or []
    if not serie or not resumo:
        return ""
    et = fl.get("efeito_tesoura") or {}
    intro = _narrativa(
        "A dinâmica de Fleuriet acompanha mês a mês o tripé NCG = ACC − PCC "
        "(necessidade de capital de giro), CDG (capital de giro permanente, que "
        "evolui pelo resultado retido menos a amortização da dívida) e ST = CDG − "
        "NCG (saldo de tesouraria). O efeito tesoura — ST negativo com a "
        "necessidade crescendo acima da cobertura permanente (ΔNCG > ΔCDG) — "
        "sinaliza financiamento de giro operacional com fontes onerosas de curto "
        "prazo. Os saldos ACC/PCC são médias anuais mantidas nos 12 meses do ano."
    )
    alerta = ""
    if et.get("detectado"):
        meses_txt = ", ".join(f"m{m}" for m in (et.get("meses") or []))
        alerta = (
            f'<div class="alert"><b>Efeito tesoura detectado:</b> saldo de '
            f"tesouraria negativo com ΔNCG &gt; ΔCDG nos meses {meses_txt} — "
            "revisar prazos de recebimento, estoques e fontes espontâneas."
            "</div>"
        )
    rows_resumo = [
        [
            f"Ano {r['ano']}", _brl(r["ncg_fim_ano_rs"]), _brl(r["cdg_fim_ano_rs"]),
            _brl(r["saldo_tesouraria_fim_ano_rs"]), _brl(r["delta_ncg_rs"]),
            _brl(r["delta_cdg_rs"]),
            str(len(r.get("meses_st_negativo") or [])) or "0",
        ]
        for r in resumo
    ]
    tabela_resumo = _table(
        ["Ano", "NCG fim de ano", "CDG fim de ano", "ST fim de ano",
         "ΔNCG no ano", "ΔCDG no ano", "Meses ST < 0"],
        rows_resumo, numeric_cols={1, 2, 3, 4, 5, 6},
    )
    rows_mensal = [
        [
            x["mes"], x["ano"], _brl(x["acc_rs"]), _brl(x["pcc_rs"]),
            _brl(x["ncg_rs"]), _brl(x["cdg_rs"]), _brl(x["saldo_tesouraria_rs"]),
            _brl(x["delta_ncg_rs"]), _brl(x["delta_cdg_rs"]),
        ]
        for x in serie
    ]
    tabela_mensal = _table(
        ["Mês", "Ano", "ACC", "PCC", "NCG", "CDG", "Saldo de Tesouraria",
         "ΔNCG", "ΔCDG"],
        rows_mensal, numeric_cols={1, 2, 3, 4, 5, 6, 7, 8},
    )
    return intro + alerta + tabela_resumo + tabela_mensal


def _projecao_mensal_html(result: Dict[str, Any]) -> str:
    """Projeção mensal nativa (FILA-MENSAL-01): convenções vigentes, KPIs
    mensais e a reconciliação anual↔mensal auditável (ponte do VPL)."""
    pm = result.get("projecao_mensal") or {}
    rec = pm.get("reconciliacao") or {}
    serie = pm.get("serie_mensal") or []
    if not serie:
        return ""
    kpis = pm.get("kpis_mensais") or {}
    vpl_rec = rec.get("vpl") or {}
    tir_rec = rec.get("tir") or {}
    intro = _narrativa(
        f"A projeção mensal nativa acompanha mês a mês as operações, o serviço "
        f"da dívida e o fluxo de caixa sob a convenção de contagem "
        f"{pm.get('convencao_contagem')} e o modo de carência "
        f"{pm.get('modo_juros_carencia')}. A camada é consultiva: a "
        f"certificação oficial permanece na projeção anual, e a reconciliação "
        f"abaixo quantifica cada ponte entre os dois níveis — o mensal incide "
        f"juros sobre o saldo intra-anual decrescente (estritamente mais fino "
        f"que a convenção anual sobre o saldo de abertura do ano) e desconta "
        f"os fluxos no fim de cada mês em vez do fim de cada ano."
    )
    payback_m = kpis.get("payback_meses")
    rows_conv = [
        ["Convenção de contagem de dias", pm.get("convencao_contagem", "")],
        ["Modo de juros na carência", pm.get("modo_juros_carencia", "")],
        ["Horizonte projetado", f"{pm.get('meses', 0)} meses"],
        ["VPL — desconto mensal", _brl(kpis.get("vpl_mensal_rs"))],
        ["VPL — convenção ano-fim", _brl(kpis.get("vpl_convencao_ano_fim_rs"))],
        ["TIR mensal anualizada", _pct(kpis.get("tir_anualizada_pct"))],
        ["Payback descontado",
         f"{float(payback_m):.1f} meses" if payback_m is not None else "não recupera no horizonte"],
    ]
    tabela_conv = _table(
        ["Parâmetro", "Valor"], rows_conv, numeric_cols=set(),
    )
    juros_g = (rec.get("linhas_globais") or {}).get("juros_financiamento") or {}
    amort_g = (rec.get("linhas_globais") or {}).get("amortizacao") or {}
    rows_rec = [
        ["VPL anual certificado", _brl(vpl_rec.get("anual_rs"))],
        ["(+) Efeito timing da dívida", _brl(vpl_rec.get("efeito_timing_divida_rs"))],
        ["(+) Efeito mid-year do desconto", _brl(vpl_rec.get("efeito_mid_year_rs"))],
        ["(=) VPL mensal reconstruído", _brl(vpl_rec.get("mensal_rs"))],
        ["Resíduo da ponte", _brl(vpl_rec.get("residual_ponte_rs"))],
        ["Juros — anual vs soma mensal",
         f"{_brl(juros_g.get('anual_total_rs'))} vs {_brl(juros_g.get('mensal_total_rs'))} "
         f"(Δ {_brl(juros_g.get('diff_rs'))})"],
        ["Amortização — anual vs soma mensal",
         f"{_brl(amort_g.get('anual_total_rs'))} vs {_brl(amort_g.get('mensal_total_rs'))} "
         f"(Δ {_brl(amort_g.get('diff_rs'))})"],
        ["TIR — anual vs mensal anualizada",
         f"{_pct(tir_rec.get('anual_pct'))} vs {_pct(tir_rec.get('mensal_anualizada_pct'))} "
         + (f"(Δ {float(tir_rec['diff_pp']):+.2f} p.p.)" if tir_rec.get("diff_pp") is not None else "")],
        ["Status da reconciliação",
         "RECONCILIADO" if rec.get("reconciliado") else "DIVERGÊNCIAS DOCUMENTADAS"],
    ]
    tabela_rec = _table(
        ["Reconciliação anual↔mensal", "Valor"], rows_rec, numeric_cols=set(),
    )
    divergencias = rec.get("divergencias") or []
    alerta = ""
    if divergencias:
        alerta = (
            '<div class="alert"><b>Divergências de reconciliação:</b> '
            + "; ".join(divergencias[:6])
            + "</div>"
        )
    return intro + tabela_conv + tabela_rec + alerta


def _analise_vertical_html(result: Dict[str, Any]) -> str:
    """Análise vertical e margem de contribuição (quadro 1 da análise
    econômico-financeira do documento legado): CV/CF como % da ROB e a MC
    que alimenta os pontos de equilíbrio."""
    av = result.get("analise_vertical") or {}
    if not av:
        return ""
    intro = _narrativa(
        "A análise vertical decompõe a receita em custos variáveis e fixos; a margem de "
        "contribuição (receita menos custos variáveis) é a parcela do faturamento disponível "
        "para cobrir os custos fixos e gerar lucro — base do ponto de equilíbrio."
    )
    n = len(av.get("anos") or [])
    headers = ["Indicador"] + [f"Ano {t}" for t in (av.get("anos") or [])]
    def row(label, key, fmt):
        return [label] + [fmt(v) if isinstance(v, (int, float)) else "—" for v in (av.get(key) or [])]
    rows = [
        row("Receita Operacional Bruta", "rob_rs", _brl),
        row("(-) Custos variáveis", "custos_variaveis_rs", _brl),
        row("    % da receita", "custos_variaveis_pct_rob", _pct),
        row("Margem de contribuição", "margem_contribuicao_rs", _brl),
        row("    % da receita", "margem_contribuicao_pct_rob", _pct),
        row("(-) Custos fixos", "custos_fixos_rs", _brl),
        row("    % da receita", "custos_fixos_pct_rob", _pct),
        row("Lucro operacional (MC − CF)", "lucro_operacional_rs", _brl),
        row("    % da receita", "lucro_operacional_pct_rob", _pct),
    ]
    return intro + _table(headers, rows, numeric_cols=set(range(1, n + 1)))


def _peo_pef_html(result: Dict[str, Any]) -> str:
    ind = result.get("indicadores_viabilidade", {})
    proj = result.get("projecao_anual", {})
    intro = _narrativa(
        "O ponto de equilíbrio operacional (PEO = custos fixos ÷ margem de contribuição) indica a "
        "receita mínima que cobre os custos fixos do empreendimento; o ponto de equilíbrio "
        "financeiro (PEF) acresce a amortização da dívida a esses custos. Os equivalentes em "
        "kg/mês traduzem esses pontos no volume mínimo de vendas do produto."
    )
    fontes = {"peo_rs": proj, "pef_rs": proj,
              "peo_equivalente_kg_mes": ind, "pef_equivalente_kg_mes": ind}
    n_anos = max(len(proj.get("peo_rs") or []), len(proj.get("pef_rs") or []), 1)
    rows = [["Indicador"] + [f"Ano {t + 1}" for t in range(n_anos)]]
    for key, label, fmt in [
        ("peo_rs", "PEO (R$/ano)", _brl),
        ("pef_rs", "PEF (R$/ano)", _brl),
        ("peo_equivalente_kg_mes", "PEO equivalente (kg/mês)", lambda v: f"{v:,.0f}".replace(",", ".")),
        ("pef_equivalente_kg_mes", "PEF equivalente (kg/mês)", lambda v: f"{v:,.0f}".replace(",", ".")),
    ]:
        rows.append([label] + [_equilibrio(v, fmt) if isinstance(v, (int, float)) else "—" for v in (fontes[key].get(key) or [])])
    return intro + _table(rows[0], rows[1:], numeric_cols=set(range(1, n_anos + 1)))


def _tir_horizonte_html(result: Dict[str, Any], inp: Any) -> str:
    tir = (result.get("indicadores_viabilidade", {}) or {}).get("tir_por_horizonte", [])
    if not tir:
        return ""
    intro = _narrativa(
        "A taxa interna de retorno mensura os retornos do investimento considerando a ausência de "
        "custos de oportunidade, ou seja, é a taxa que iguala a zero o valor presente líquido. "
        f"A TIR descontada mensura os mesmos retornos tendo como parâmetro o custo de oportunidade "
        f"de {premissas.tma_usada_pct(result, inp)} ao ano."
    )
    rows = [
        [f"{t['horizonte_anos']} anos",
         _pct(t.get("tir_periodo_pct")), _pct(t.get("tir_anual_pct")), _pct(t.get("tir_mensal_pct")),
         _pct(t.get("tir_descontada_periodo_pct")), _pct(t.get("tir_descontada_anual_pct")),
         _pct(t.get("tir_descontada_mensal_pct"))]
        for t in tir
    ]
    return intro + _table(
        ["Horizonte", "TIR período", "TIR anual", "TIR mensal",
         "TIR descontada (período)", "TIR descontada anual", "TIR descontada mensal"],
        rows, numeric_cols={1, 2, 3, 4, 5, 6},
    )


# O imposto pago já está em "Pagamentos totais": vem antes do total, nunca depois.
_FLUXO_ROWS = [
    ("lucro_liquido_fc_rs", "A1. Lucro líquido"),
    ("depreciacao_fc_rs", "A2. (+) Depreciação"),
    ("irpj_provisionado_fc_rs", "A3. (+) IRPJ provisionado"),
    ("geracao_operacional_caixa_rs", "Autogeração de caixa (A1+A2+A3)"),
    ("financiamento_fixo_fc_rs", "A4. (+) Financiamento do ativo fixo"),
    ("var_cap_giro_liberacao_fc_rs", "A5. (+) Liberação de capital de giro"),
    ("aporte_proprio_fc_rs", "A6. (+) Aporte de capital próprio"),
    ("recebimentos_totais_fc_rs", "Recebimentos totais"),
    ("aquisicao_ativo_fixo_fc_rs", "B1. (-) Aquisição de ativo fixo (incl. projeto)"),
    ("tarifas_basa_fc_rs", "B1b. (-) Tarifas do BASA"),
    ("amortizacao_fc_rs", "B2. (-) Amortização do financiamento"),
    ("ir_pago_rs", "B3. (-) IRPJ pago"),
    ("csll_pago_rs", "B3b. (-) CSLL paga"),
    ("imposto_a_vencer_rs", "B3c. (-) Imposto do último ano, a vencer"),
    ("var_cap_giro_aplicacao_fc_rs", "B4. (-) Variação positiva do capital de giro"),
    ("pagamentos_totais_fc_rs", "Pagamentos totais"),
    ("saldo_caixa_liquido_anual_rs", "Saldo líquido anual"),
    ("saldo_caixa_acumulado_rs", "Saldo acumulado"),
]


def csll_provisionada(fc: Dict[str, Any]) -> List[float]:
    """CSLL somada à autogeração quando é paga no ano seguinte; ``[]`` quando não há."""
    partes = [fc.get(k) or [] for k in ("lucro_liquido_fc_rs", "depreciacao_fc_rs", "irpj_provisionado_fc_rs")]
    csll = [round(total - sum(ano), 2) for total, *ano in zip(fc.get("geracao_operacional_caixa_rs") or [], *partes)]
    return csll if any(v > 0.05 for v in csll) else []  # abaixo disso é arredondamento


def _linhas_do_fluxo(fc: Dict[str, Any]) -> List[Tuple[str, List[float]]]:
    """Linhas do fluxo de caixa. Tarifas do BASA e CSLL provisionada (que entra na
    autogeração quando a CSLL é paga no ano seguinte) só aparecem quando existem."""
    linhas = []
    for key, label in _FLUXO_ROWS:
        valores = fc.get(key) or []
        if key == "geracao_operacional_caixa_rs":
            csll = csll_provisionada(fc)
            if csll:
                linhas.append(("A3b. (+) CSLL provisionada", csll))
                label = "Autogeração de caixa (A1+A2+A3+A3b)"
        if key != "tarifas_basa_fc_rs" or any(valores):
            linhas.append((label, valores))
    return linhas


def _fluxo_caixa_html(result: Dict[str, Any]) -> str:
    fc = result.get("fluxo_caixa_detalhado", {})
    intro = _narrativa(
        "Os recebimentos partem da autogeração de caixa — lucro líquido somado à depreciação e ao "
        "imposto de renda provisionado — acrescida dos financiamentos (exclusive o capital de giro "
        "associado) e do aporte de capital próprio. Nos pagamentos figuram a aquisição do ativo "
        "fixo (inclusive o projeto), a amortização do financiamento, o imposto de renda pago e a "
        "variação positiva do capital de giro."
    )
    n = max((len(v) for v in fc.values() if isinstance(v, list)), default=0)
    headers = ["Conta"] + [f"Ano {t + 1}" for t in range(n)]
    rows = [[label] + [_brl(v) for v in valores] for label, valores in _linhas_do_fluxo(fc)]
    csll = _alerta_csll_zero(result)
    csll_html = f'<div class="alert">{_esc(csll)}</div>' if csll else ""
    return intro + _table(headers, rows, numeric_cols=set(range(1, n + 1))) + csll_html


_DRE_ROWS = [
    ("receita_bruta_rs", "Receita Operacional Bruta (ROB)"),
    ("deducoes_tributarias_rs", "(-) Deduções tributárias sobre vendas"),
    ("receita_liquida_rs", "Receita Operacional Líquida (ROL)"),
    ("custo_produtos_vendidos_rs", "(-) Custo dos Produtos Vendidos (CPV, com depreciação)"),
    ("lucro_bruto_rs", "Lucro Bruto"),
    ("despesas_operacionais_rs", "(-) Despesas operacionais e financeiras (com juros)"),
    ("lucro_operacional_liquido_rs", "Lucro Operacional Líquido"),
    ("csll_rs", "(-) CSLL"),
    ("irpj_rs", "(-) IRPJ"),
    ("lucro_liquido_rs", "Lucro Líquido do exercício"),
]

# Já estão dentro das linhas da DRE: listá-las como desconto contaria duas vezes.
_TITULO_CONFERENCIA = "Para conferência (já incluído acima)"
_DRE_CONFERENCIA = [
    ("depreciacao_fiscal_rs", "Depreciação fiscal (já no CPV)"),
    ("juros_financiamento_fno_rs", "Juros do financiamento (já nas despesas)"),
    ("ebit_lajir_rs", "EBIT / LAJIR"),
    ("ebitda_lajida_real_rs", "EBITDA / LAJIDA (EBIT + depreciação)"),
]


def _dre_completa(result: Dict[str, Any]) -> Dict[str, Any]:
    """``dre_detalhada`` com as séries que projetos salvos antes de 27/12/2026 não
    têm. Neles, ``ebitda_lajida_rs`` já era o EBIT (o CPV inclui a depreciação)."""
    dre = dict(result.get("dre_detalhada") or {})

    def soma(a: str, b: str, sinal: int) -> List[float]:
        return [round((x or 0.0) + sinal * (y or 0.0), 2) for x, y in zip(dre.get(a) or [], dre.get(b) or [])]

    if dre:
        dre.setdefault("lucro_operacional_liquido_rs", soma("lucro_bruto_rs", "despesas_operacionais_rs", -1))
        dre.setdefault("ebit_lajir_rs", dre.get("ebitda_lajida_rs") or [])
        dre.setdefault("ebitda_lajida_real_rs", soma("ebit_lajir_rs", "depreciacao_fiscal_rs", 1))
    return dre


def _dre_html(result: Dict[str, Any], inp: Any) -> str:
    """DRE gerencial ano a ano (dre_detalhada do motor), com quadro de conferência."""
    dre = _dre_completa(result)
    if not dre:
        return ""
    regime = (result.get("auditoria_grafo") or {}).get("regime_tributario_efetivo") or "—"
    intro = _narrativa(
        f"Memória de cálculo: as deduções sobre vendas correspondem ao ICMS de "
        f"{inp.aliquota_icms_vendas * 100:.0f}% e ao PIS/COFINS de "
        f"{_dec(inp.aliquota_pis_cofins_vendas * 100)}% sobre o faturamento. As despesas "
        f"operacionais somam as comerciais (1% de propaganda e 0,5% outras sobre as vendas), as "
        f"administrativas (pró-labore de {_brl(inp.pro_labore_mensal_total_rs)}/mês mais 3% sobre "
        f"as vendas) e as financeiras (juros do financiamento e 0,5% sobre as vendas a prazo, "
        f"estimadas em {inp.pct_vendas_a_prazo * 100:.0f}% da receita). CSLL e IRPJ incidem sobre "
        f"o lucro tributável segundo o regime efetivo {regime}."
    )
    n = max((len(v) for v in dre.values() if isinstance(v, list)), default=0)
    headers = ["DRE"] + [f"Ano {t + 1}" for t in range(n)]
    num = set(range(1, n + 1))

    def linhas(contas: List[tuple]) -> List[List[str]]:
        return [[label] + [_brl(v) for v in (dre.get(key) or [])] for key, label in contas]

    return (intro + _table(headers, linhas(_DRE_ROWS), numeric_cols=num)
            + _table([_TITULO_CONFERENCIA] + headers[1:],
                     linhas(_DRE_CONFERENCIA), numeric_cols=num))


def _cronograma_divida_html(result: Dict[str, Any], inp: Any) -> str:
    """Cronograma anual de amortização e juros do financiamento (cronograma_divida)."""
    crono = result.get("cronograma_divida") or []
    if not crono:
        return ""
    taxa_pct = float(getattr(inp, "taxa_juros_anual_pos_carencia", 0.0) or 0.0) * 100.0
    intro = _narrativa(
        f"O quadro apresenta, exercício a exercício, o saldo devedor inicial, a amortização do "
        f"principal, os juros de {taxa_pct:.0f}% ao ano e o serviço total da dívida, até a "
        f"liquidação integral do contrato."
    )
    rows = [
        [f"Ano {x.get('ano')}", _brl(x.get("saldo_devedor_inicial_rs")),
         _brl(x.get("amortizacao_principal_rs")), _brl(x.get("juros_fno_rs")),
         _brl(x.get("servico_total_divida_rs")), _brl(x.get("saldo_devedor_final_rs"))]
        for x in crono
    ]
    return intro + _table(
        ["Período", "Saldo devedor inicial", "Amortização do principal", "Juros",
         "Serviço total da dívida", "Saldo devedor final"],
        rows, numeric_cols={1, 2, 3, 4, 5},
    )


def _solvencia_html(result: Dict[str, Any]) -> str:
    """Solvência bancária: ICSD ano a ano, CFADS, política de crédito (piso DSCR)
    e parecer do comitê (solvencia_bancaria do motor)."""
    sol = result.get("solvencia_bancaria") or {}
    if not sol:
        return ""
    intro = _narrativa(
        "A solvência do projeto é aferida pelo ICSD — razão entre o EBIT deduzido do imposto de "
        "renda pago e o serviço anual da dívida — e pelo DSCR sobre o CFADS, ambos confrontados "
        "com o piso mínimo exigido pela política de crédito do fundo constitucional."
    )
    n = max((len(v) for v in sol.values() if isinstance(v, list)), default=0)

    def _idx(v: Any) -> str:
        return f"{v:.2f}" if isinstance(v, (int, float)) else "—"

    headers = ["Indicador"] + [f"Ano {t + 1}" for t in range(n)] + ["Média"]
    rows = [
        ["ICSD = (EBIT − IR pago) / serviço da dívida"]
        + [_idx(v) for v in (sol.get("icsd_ano_a_ano") or [])]
        + [_idx(sol.get("media_icsd"))],
    ]
    if sol.get("deducao_scr_ativa"):
        rows.append(
            ["CFADS antes da dedução de dívida prévia (SCR)"]
            + [_brl(v) for v in (sol.get("cfads_antes_scr_rs") or [])]
            + ["—"]
        )
        rows.append(
            ["(-) Serviço anual da dívida prévia (SCR)"]
            + [_brl(v) for v in (sol.get("servico_divida_previa_scr_rs") or [])]
            + ["—"]
        )
    rows.extend([
        ["CFADS (caixa disponível para o serviço da dívida)"]
        + [_brl(v) for v in (sol.get("cfads_rs") or [])]
        + ["—"],
        ["ICSD sobre CFADS (DSCR de project finance)"]
        + [_idx(v) for v in (sol.get("icsd_cfads_ano_a_ano") or [])]
        + [_idx(sol.get("media_icsd_cfads"))],
    ])
    if sol.get("deducao_scr_ativa") and sol.get("icsd_capag_consolidado_ano_a_ano"):
        rows.append(
            ["ICSD CAPAG consolidado (CFADS bruto / dívida nova + SCR)"]
            + [_idx(v) for v in (sol.get("icsd_capag_consolidado_ano_a_ano") or [])]
            + ["—"]
        )
    tabela = _table(headers, rows, numeric_cols=set(range(1, n + 2)))
    pol = sol.get("politica") or {}
    anos_abaixo = pol.get("anos_abaixo_do_piso") or []
    # AUD-MET-17: veredito da política interna explicitado; o consolidado só
    # aparece quando o bloco carrega os dois padrões (politica + Check_up BASA).
    ver_pol = pol.get("aprovado_politica_interna", pol.get("aprovado"))
    rows_pol = [
        ["Piso de DSCR exigido (política interna FNO/BNDES)", _idx(pol.get("piso_dscr"))],
        ["DSCR mínimo observado na série", _idx(pol.get("dscr_minimo_observado"))],
        ["Anos abaixo do piso", ", ".join(f"Ano {a}" for a in anos_abaixo) if anos_abaixo else "Nenhum"],
        ["Resultado — política interna de crédito (piso DSCR)", "Aprovado" if ver_pol else "Em análise"],
    ]
    comp_basa = sol.get("comprometimento_disponibilidade_bruta_pct")
    if isinstance(comp_basa, (int, float)):
        teto_basa = sol.get("comprometimento_basa_teto_pct", 70.0)
        dscr_eq = sol.get("dscr_minimo_basa_equivalente", 1.43)
        ver_basa = sol.get("comprometimento_basa_veredito") or "—"
        rows_pol.append([
            f"Comprometimento máximo da disponibilidade bruta (BASA ≤ {teto_basa:.0f}% / DSCR ≥ {dscr_eq:.2f}×)",
            f"{_pct(comp_basa)} — {ver_basa}",
        ])
        if "aprovado_checkup_basa" in pol:
            rows_pol.append([
                "Resultado consolidado (política interna + Check_up BASA)",
                _veredito_consolidado(result, pol),
            ])
    rows_pol.extend([
        ["Margem EBIT média sobre a ROB", _pct(sol.get("margem_ebitda_media_pct"))],
        ["Margem líquida média sobre a ROB", _pct(sol.get("margem_liquida_media_pct"))],
        ["Resíduo da invariante Usos = Fontes", _brl(sol.get("invariante_usos_fontes_residuo_rs"))],
    ])
    tabela += _table(["Parâmetro da política de crédito", "Valor"], rows_pol)
    parecer = sol.get("parecer_solvencia_comite")
    parecer_html = (
        f'<div class="alert" style="background: #f0fdf4; border-color: #22c55e; color: #14532d;">'
        f"<strong>Parecer do Comitê de Solvência:</strong> {_esc(parecer)}</div>"
        if parecer else ""
    )
    return intro + tabela + parecer_html


def _regime_tributario_html(result: Dict[str, Any]) -> str:
    """Comparativo consultivo de regimes tributários (analise_regime_tributario):
    IRPJ+CSLL efetivo x referências Legado/Lucro Real/Lucro Presumido/DAS Simples,
    mais a memória de apuração do ICMS (convenção detalhada ou legada)."""
    art = result.get("analise_regime_tributario") or {}
    if not art:
        return ""
    intro = _narrativa(
        "Quadro consultivo que compara a carga efetiva de IRPJ e CSLL do regime adotado pelo "
        "projeto com as referências do Lucro Real, do Lucro Presumido e do Simples Nacional, "
        "seguida da memória de apuração do ICMS — débitos sobre vendas, créditos de entradas e "
        "crédito de ativo imobilizado (CIAP)."
    )
    chaves = [
        ("irpj_csll_efetivo_rs", f"IRPJ+CSLL — regime efetivo ({art.get('regime_efetivo_selecionado', '—')})"),
        ("carga_ir_csll_referencia_legado_rs", "IRPJ+CSLL — referência planilha legada"),
        ("irpj_csll_lucro_real_rs", "IRPJ+CSLL — Lucro Real"),
        ("irpj_csll_lucro_presumido_rs", "IRPJ+CSLL — Lucro Presumido"),
        ("das_simples_anexo_ii_rs", "DAS — Simples Nacional Anexo II"),
    ]
    n = max((len(v) for v in art.values() if isinstance(v, list)), default=0)
    headers = ["Cenário tributário"] + [f"Ano {t + 1}" for t in range(n)]
    rows = [[label] + [_brl(v) for v in (art.get(key) or [])] for key, label in chaves]
    rows.append(
        ["Alíquota efetiva do Simples (DAS/ROB)"]
        + [_pct(v) for v in (art.get("simples_anexo_ii_aliquota_efetiva_pct") or [])]
    )
    html_out = intro + _table(headers, rows, numeric_cols=set(range(1, n + 1)))
    icms = art.get("icms_detalhado") or {}
    if icms:
        html_out += f"<h3>Apuração de ICMS — convenção {_esc(icms.get('convencao'))}</h3>" + _table(
            ["Conta ICMS"] + [f"Ano {t + 1}" for t in range(n)],
            [
                ["Débito sobre vendas"] + [_brl(v) for v in (icms.get("debito_vendas_rs") or [])],
                ["(-) Crédito de entradas"] + [_brl(v) for v in (icms.get("credito_entradas_rs") or [])],
                ["(-) Crédito CIAP (ativo imobilizado)"] + [_brl(v) for v in (icms.get("credito_ciap_rs") or [])],
                ["ICMS a recolher"] + [_brl(v) for v in (icms.get("recolher_rs") or [])],
                ["Saldo credor acumulado"] + [_brl(v) for v in (icms.get("saldo_credor_rs") or [])],
            ],
            numeric_cols=set(range(1, n + 1)),
        )
    st = result.get("icms_st") or {}
    if st:
        n_st = max((len(v) for v in st.values() if isinstance(v, list)), default=0)
        html_out += "<h3>ICMS Substituição Tributária (Consultivo)</h3>" + _table(
            ["Conta ICMS-ST"] + [f"Ano {t + 1}" for t in range(n_st)],
            [
                ["ROB interestadual (outros UFs)"] + [_brl(v) for v in (st.get("rob_interestadual_rs") or [])],
                ["Base ST — PVPA (receita × (1 + MVA))"] + [_brl(v) for v in (st.get("base_st_rs") or [])],
                ["(-) ICMS próprio interestadual"] + [_brl(v) for v in (st.get("icms_proprio_interestadual_rs") or [])],
                ["ICMS-ST devido (base × alíquota interna destino)"] + [_brl(v) for v in (st.get("icms_st_devido_rs") or [])],
                ["(=) ICMS-ST a recolher (piso zero)"] + [_brl(v) for v in (st.get("icms_st_a_recolher_rs") or [])],
            ],
            numeric_cols=set(range(1, n_st + 1)),
        )
        params_st = (
            f"Vendas interestaduais: {_pct((st.get('pct_vendas_interestaduais') or 0.0) * 100)} da ROB · "
            f"MVA ajustada: {_pct((st.get('mva_utilizada') or 0.0) * 100)} · "
            f"alíquota interna destino: {_pct((st.get('aliquota_icms_interna_destino_efetiva') or 0.0) * 100)} · "
            f"alíquota interestadual: {_pct((st.get('aliquota_icms_interestadual') or 0.0) * 100)}"
        )
        if st.get("cnae_principal"):
            params_st += f" · CNAE: {_esc(st.get('cnae_principal'))}"
        html_out += _narrativa(params_st)
        if st.get("observacao"):
            html_out += f'<div class="alert">{_esc(st.get("observacao"))}</div>'
    notas = " ".join(x for x in [art.get("nota_metodologica"), art.get("observacao")] if x)
    if notas:
        html_out += f'<div class="alert">{_esc(notas)}</div>'
    return html_out


def _reforma_tributaria_html(result: Dict[str, Any]) -> str:
    """Reforma Tributária do Consumo (reforma_tributaria_consumo): cronograma de
    transição EC 132/2023 + LC 214/2025, carga atual x IVA dual e regra da cesta
    básica — bloco consultivo exigido por MIDR/SUDAM e comitês de crédito."""
    rt = result.get("reforma_tributaria_consumo") or {}
    if not rt:
        return ""
    intro = _narrativa(
        "Bloco consultivo que antecipa a substituição do ICMS e do PIS/COFINS pelo IVA dual "
        "(CBS/IBS) no cronograma da EC nº 132/2023 e da LC nº 214/2025, indicando a regra da "
        "cesta básica aplicável ao produto e o impacto estimado nas deduções de vendas."
    )
    cron = rt.get("cronograma_transicao") or []
    tabela = intro + _table(
        ["Período", "CBS (federal)", "IBS (estadual/municipal)", "ICMS/ISS"],
        [[c.get("periodo"), c.get("cbs"), c.get("ibs"), c.get("icms_iss")] for c in cron],
    )
    status = rt.get("aliquota_referencia_status") or {}
    tabela += _table(
        ["Parâmetro da Reforma Tributária", "Valor"],
        [
            ["Produto na Cesta Básica Nacional (Anexo I, LC 214/2025)",
             "Sim" if rt.get("produto_cesta_basica_nacional") else "Não"],
            ["Regra aplicável ao produto", rt.get("regra_cesta_basica")],
            ["Carga sobre consumo atual (% da ROB)", _pct(rt.get("carga_consumo_atual_pct_rob"))],
            ["Carga estimada no IVA dual (% da ROB)", _pct(rt.get("carga_iva_dual_estimada_pct"))],
            ["Impacto estimado na dedução de vendas (p.p.)", _pct(rt.get("impacto_estimado_na_deducao_pct"))],
            ["Trava legal da alíquota de referência", _pct(status.get("trava_legal_pct"))],
            ["Estimativas recentes da alíquota de referência", status.get("estimativas_recentes_pct")],
            ["Imposto Seletivo", rt.get("imposto_seletivo")],
        ],
    )
    base = rt.get("base_legal")
    nota = " ".join(x for x in [f"Base legal: {base}" if base else "", rt.get("nao_cumulatividade_plena")] if x)
    if nota:
        tabela += f'<div class="alert">{_esc(nota)}</div>'
    tabela += _rtc_fonte_html(rt)
    return tabela


def _rtc_fonte_html(rt: Dict[str, Any]) -> str:
    """Lastro oficial (TRIB-3): calculadoras RTC da Receita Federal +
    códigos de verificação da Portaria Cotec nº 342/2026 — credibilidade
    documental na análise bancária (BASA)."""
    fonte = rt.get("rtc_fonte") or {}
    componentes = fonte.get("componentes") or []
    portaria = fonte.get("portaria") or {}
    if not fonte:
        return ""
    rows = []
    for c in componentes:
        papel = c.get("papel_na_plataforma") or ""
        if not c.get("em_escopo"):
            papel = f"Fora de escopo — {papel}" if not papel.startswith("Fora de escopo") else papel
        rows.append([
            f"{c.get('nome')} ({c.get('repositorio')})",
            c.get("versao"),
            c.get("sha1_commit"),
            papel,
        ])
    tabela = _narrativa(
        "Para dar lastro oficial às referências tributárias deste memorial, a "
        "plataforma registra a fonte de cálculo de referência do Fisco — as "
        "calculadoras RTC da Receita Federal publicadas sob licença MIT — com "
        "os códigos de verificação das versões iniciais constantes da Portaria "
        "Cotec nº 342/2026 (DOU de 13/11/2026):"
    ) + _table(
        ["Componente oficial (repositório)", "Versão", "Commit verificado (SHA-1)", "Papel na plataforma"],
        rows,
    )
    ncm_linha = ""
    if fonte.get("ncm_produto"):
        ncm_linha = f" NCM do produto principal: {_esc(fonte.get('ncm_produto'))} — {_esc(fonte.get('ncm_produto_observacao') or '')}"
    elif fonte.get("ncm_produto_observacao"):
        ncm_linha = f" {_esc(fonte.get('ncm_produto_observacao'))}"
    nota = (
        f"{_esc(portaria.get('titulo', 'Portaria Cotec nº 342/2026'))} — "
        f"{_esc(portaria.get('publicacao_dou', ''))}. "
        f"{_esc(fonte.get('papel_no_documento', ''))} "
        f"{_esc(fonte.get('verificacao', ''))} "
        f"{_esc(portaria.get('disclaimer_art6', ''))}{ncm_linha}"
    )
    tabela += f'<div class="alert">{nota}</div>'
    return tabela


def _nota_juros(result: Dict[str, Any]) -> str:
    """Por que os juros dos dois quadros da dívida somam valores diferentes."""
    anual = sum(x.get("juros_fno_rs") or 0 for x in result.get("cronograma_divida") or [])
    mensal = sum(x.get("juros_rs") or 0 for x in result.get("cronograma_mensal_divida") or [])
    if not anual or not mensal or abs(anual - mensal) < 1:
        return ""
    return (
        f"Os dois quadros da dívida usam métodos diferentes para os juros. O cronograma anual (total de "
        f"R$ {_num(anual)}) aplica a taxa anual ao saldo do início de cada ano. O demonstrativo mensal (total de "
        f"R$ {_num(mensal)}) aplica a taxa mensal equivalente ao saldo de cada mês, que diminui a cada parcela. "
        f"A DRE, o fluxo de caixa e os indicadores deste documento usam o cronograma anual."
    )


def _fecha_centavos(fases: Dict[str, Dict[str, float]]) -> None:
    """Cada parcela é arredondada; a última fase absorve os centavos, e o quadro soma o que foi emprestado."""
    if not fases:
        return
    falta = sum(f["desembolso"] - f["amortizacao"] for f in fases.values())
    if abs(falta) < 1:
        list(fases.values())[-1]["amortizacao"] += falta


def _demonstrativo_mensal_html(result: Dict[str, Any]) -> str:
    """Resumo por fase do demonstrativo mensal de desembolso/carência (M32)."""
    cm = result.get("cronograma_mensal_divida") or []
    if not cm:
        return ""
    meses_fase: Dict[str, int] = {}
    for x in cm:
        meses_fase[x["fase"]] = meses_fase.get(x["fase"], 0) + 1
    n_desembolsos = sum(
        1 for x in cm if x.get("fase") == "implantacao" and (x.get("desembolso_rs") or 0) > 0
    ) or meses_fase.get("implantacao", 0)
    n_impl = meses_fase.get("implantacao", 0)
    n_carencia = meses_fase.get("carencia", 0)
    intro = _narrativa(
        f"O demonstrativo mensal explicita as fases da dívida: a implantação, com "
        f"{n_desembolsos} desembolsos escalonados ao longo de {n_impl} "
        f"{_plural(n_impl, 'mês', 'meses')}, com juros pagos a cada mês; a carência, de "
        f"{n_carencia} {_plural(n_carencia, 'mês', 'meses')}, sem cobrança; e a amortização — "
        f"{meses_fase.get('amortizacao_giro', 0)} parcelas mensais do capital de giro associado e "
        f"{meses_fase.get('amortizacao_fixo', 0)} parcelas mensais do investimento fixo."
    )
    fases: Dict[str, Dict[str, float]] = {}
    for x in cm:
        f = fases.setdefault(x["fase"], {"desembolso": 0.0, "juros": 0.0, "amortizacao": 0.0, "ini": x["mes"], "fim": x["mes"]})
        f["desembolso"] += x["desembolso_rs"]
        f["juros"] += x["juros_rs"]
        f["amortizacao"] += x["amortizacao_rs"]
        f["fim"] = x["mes"]
    _fecha_centavos(fases)
    rotulo = {"implantacao": "Implantação (3 desembolsos)", "carencia": "Carência",
              "amortizacao_giro": "Amortização do giro (12m)", "amortizacao_fixo": "Amortização do fixo (48m)"}
    rows = [
        [rotulo.get(k, k), f"m{v['ini']}–m{v['fim']}", _brl(v["desembolso"]), _brl(v["juros"]), _brl(v["amortizacao"])]
        for k, v in fases.items()
    ]
    nota = _nota_juros(result)
    return (intro + _table(["Fase", "Meses", "Desembolsos", "Juros", "Amortizações"], rows, numeric_cols={2, 3, 4})
            + (_narrativa(nota) if nota else ""))


def _estresse_html(result: Dict[str, Any]) -> str:
    est = result.get("analise_estresse") or {}
    if not est:
        return ""
    intro = _narrativa(
        "Os cenários adversos testam a resiliência do projeto a choques de receita, de "
        "investimento, de matéria-prima e de atraso na rampa de produção, informando ao comitê de "
        "crédito em que condições o empreendimento permanece viável."
    )
    rotulo = {
        "receita_-10pct": "Receita −10%",
        "capex_+15pct": "CAPEX +15%",
        "mp_+10pct": "Matéria-prima +10%",
        "rampup_atrasado": "Ramp-up atrasado (1 ano)",
    }
    rows = []
    for k, v in est.items():
        if "erro" in v:
            rows.append([rotulo.get(k, k), "—", "—", "—", "Erro"])
        else:
            pb = v.get("payback_descontado_anos")
            rows.append([rotulo.get(k, k), _brl(v.get("vpl_liquido_rs")), _pct(v.get("tir_pct")),
                         pb if isinstance(pb, (int, float)) else "não rec.", "Sim" if v.get("viavel") else "Não"])
    return intro + _table(["Cenário", "VPL", "TIR", "Payback (anos)", "Viável"], rows, numeric_cols={1, 2, 3})


def _garantias_html(
    result: Dict[str, Any],
    inp: Any = None,
    carta_consulta: bool = False,
) -> str:
    """Seção estruturada de Garantias (GAP-03 / DIV-03): separação Preexistentes /
    A Adquirir / Progressivas / Suplementares, dedução 1,3× responsabilidades em ser
    no BASA, pisos por linha e escada de avaliação ROV / Laudo NBR 14.653 / BASA."""
    capa = result.get("capa_documento", {})
    garantias = capa.get("garantias_oferecidas") or []
    gar = despacho_agencia.avaliar_cobertura_garantias_bancarias(inp or {}, result)
    fases = gar.get("garantias_por_fase") or {}
    cob_ini = gar.get("cobertura_inicial") or {}
    cob_fin = gar.get("cobertura_final") or {}
    em_ser = gar.get("responsabilidades_em_ser_basa") or {}
    piso = gar.get("piso_por_linha") or {}
    escada = gar.get("avaliacao_imoveis_escada") or {}
    itens_est = gar.get("itens_estruturados") or []

    partes: List[str] = []
    if carta_consulta:
        partes.append(
            _narrativa(
                "Estimativa preliminar de garantias oferecidas (Roteiro Carta Consulta BASA 2021 — Bloco 12). "
                "Nesta etapa de Carta Consulta é dispensada a anexação de Laudos de Avaliação, os quais "
                "deverão ser apresentados no Projeto Definitivo conforme a escada normativa abaixo."
            )
        )
    elif garantias:
        partes.append(
            _narrativa(
                "Estrutura de garantias da operação com separação oficial entre bens preexistentes, "
                "bens a adquirir, garantia progressiva (obras civis a construir — excluídas do índice inicial) "
                "e dedução de 1,3× sobre responsabilidades em ser no Banco da Amazônia (aba Garant / Check_up)."
            )
        )

    if garantias:
        lista = "".join(f"<li>{_esc(g)}</li>" for g in garantias)
        partes.append(f"<ul>{lista}</ul>")

    rows_resumo = [
        [
            "Garantias Preexistentes (Bruto)",
            _brl(fases.get("preexistentes_brutas_rs", 0.0)),
            "Imóveis/ativos já detidos pelo proponente ou garantidores",
        ],
        [
            "(−) Ônus Prévio em Ser no BASA (1,3 × saldo em ser)",
            _brl(em_ser.get("garantias_comprometidas_130pct_rs", 0.0)),
            f"Saldo em ser: {_brl(em_ser.get('saldo_devedor_em_ser_rs', 0.0))} × 1,30",
        ],
        [
            "(=) Preexistentes Líquidas (Margem Livre)",
            _brl(fases.get("preexistentes_liquidas_rs", 0.0)),
            "Parcela livre para compor a nova operação",
        ],
        [
            "(+) Bens a Adquirir com o Financiamento",
            _brl(fases.get("a_adquirir_rs", 0.0)),
            "Alienação fiduciária de máquinas, equipamentos e veículos",
        ],
        [
            "(=) Garantia Inicial Líquida (exclui obras a construir)",
            f"{_brl(cob_ini.get('valor_liquido_rs', 0.0))} ({_pct(cob_ini.get('indice_pct', 0.0))})",
            f"Piso {piso.get('modalidade_linha', 'FNO')}: ≥ {cob_ini.get('piso_pct', 130.0):.0f}% → {cob_ini.get('veredito_checkup', '—')}",
        ],
        [
            "(+) Garantia Progressiva (Obras Civis / Instalações)",
            _brl(fases.get("progressivas_rs", 0.0)),
            "Incorporada conforme evolução físico-financeira da obra",
        ],
        [
            "(=) Garantia Final Líquida (após implantação)",
            f"{_brl(cob_fin.get('valor_liquido_rs', 0.0))} ({_pct(cob_fin.get('indice_pct', 0.0))})",
            f"Piso {piso.get('modalidade_linha', 'FNO')}: ≥ {cob_fin.get('piso_pct', 130.0):.0f}% → {cob_fin.get('veredito_checkup', '—')}",
        ],
    ]
    if float(fases.get("suplementares_rs") or 0.0) > 0.0:
        rows_resumo.append(
            [
                "Garantia Suplementar / Fidejussória (Informativo)",
                _brl(fases.get("suplementares_rs", 0.0)),
                "Aval dos dirigentes/sócios (não soma no índice real físico)",
            ]
        )
    partes.append(
        "<h3>Demonstrativo de Cobertura Inicial vs. Final</h3>"
        + _table(["Componente de Garantia", "Valor / Índice", "Critério / Enquadramento"], rows_resumo)
    )

    if itens_est:
        rows_itens = [
            [
                str(it.get("descricao", "")),
                str(it.get("fase_garantia", "")),
                str(it.get("tipo", "")),
                _brl(it.get("valor_avaliado_rs", 0.0)),
                _brl(it.get("onus_comprometido_130pct_rs", 0.0)),
                _brl(it.get("valor_disponivel_margem_rs", 0.0)),
                str(it.get("tipo_avaliacao_exigida", "")),
            ]
            for it in itens_est
        ]
        partes.append(
            "<h3>Detalhamento das Garantias Estruturadas</h3>"
            + _table(
                ["Descrição", "Fase", "Tipo", "Avaliação", "Ônus 1,3×", "Margem Livre", "Instrumento Avaliação"],
                rows_itens,
                numeric_cols={3, 4, 5},
            )
        )

    travas_av = escada.get("travas_avaliacao") or []
    nota_dispensa = (
        " <em>(Dispensado na Carta Consulta; obrigatório no Projeto Definitivo / contratação.)</em>"
        if carta_consulta
        else ""
    )
    bloco_escada = (
        '<div class="alert" style="background:#F8FAFC;border-color:#1D4E89;color:#1E293B;">'
        f"<strong>Escada Oficial de Avaliação de Imóveis (ROV / ABNT NBR 14.653 / BASA):</strong> "
        f"Exigência máxima identificada: <strong>{_esc(escada.get('exigencia_maxima', 'NAO_APLICAVEL'))}</strong> "
        f"(maior imóvel: {_brl(escada.get('maior_valor_imovel_rs', 0.0))}). "
        "Regras: ROV aceito somente até R$ 500.000,00 (imóvel rural); acima de R$ 500.000,00 exige Laudo "
        "ABNT NBR 14.653 + ART quitada; acima de R$ 1.000.000,00 exige validação pelo corpo técnico-científico do BASA."
        f"{nota_dispensa}"
        "</div>"
    )
    partes.append(bloco_escada)

    if travas_av:
        itens_trava = "".join(f"<li>{_esc(t)}</li>" for t in travas_av)
        partes.append(
            '<div class="alert" style="background:#FEF2F2;border-color:#B91C1C;color:#7F1D1D;">'
            f"<strong>Travas de Avaliação Disparadas:</strong><ul>{itens_trava}</ul></div>"
        )

    partes.append(_narrativa(gar.get("parecer_comite_garantias") or ""))
    return "".join(partes)


_UNBOUND_NUMBER_RE = re.compile(r"\d+(?:[.,]\d+)*")


def _residual_sections(rendered: Dict[str, Any]) -> List[Tuple[str, str]]:
    """Texto de cada seção renderizada após subtrair os valores ligados pelo
    grafo: valores ``rendered`` dos ``bindings`` (na ordem), tokens residuais
    ``{{…}}`` não resolvidos e literais normativos allowlistados. O que sobra
    é prosa sem linhagem de cálculo."""
    from src import guardrails

    by_sec: Dict[str, List[str]] = {}
    for b in rendered.get("bindings") or []:
        by_sec.setdefault(b.get("secao_id"), []).append(str(b.get("rendered", "")))
    out: List[Tuple[str, str]] = []
    for s in rendered.get("secoes_renderizadas") or []:
        residual = str(s.get("texto", ""))
        for val in by_sec.get(s.get("secao_id"), []):
            if val:
                residual = residual.replace(val, "", 1)
        residual = guardrails.strip_normative_literals(guardrails.TOKEN_RE.sub(" ", residual))
        out.append((s.get("secao_id"), residual))
    return out


def verify_rendered_number_lineage(rendered: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Verificador numérico pós-geração (camada render — FILA-NARR-01/R32):
    todo número impresso na narrativa deve existir no DAG, i.e. ter chegado ao
    texto via ``bindings`` de um token ``{{NODE:}}/{{KPI:}}/{{REF:}}``.

    Extrai de cada seção os trechos numéricos remanescentes no residual
    pós-subtração e os marca ``{"secao_id", "trecho", "pos"}`` — mesma forma
    das infrações de ``guardrails.scan_numeric_leaks``. Lista vazia = toda
    cifra tem linhagem ao grafo; trechos retornados são cifras sem linhagem
    (número inventado) a bloquear/auditar. O valor do trecho nunca é ecoado
    em documentos — usar apenas a contagem ou a posição na trilha.
    """
    marks: List[Dict[str, Any]] = []
    for sec_id, residual in _residual_sections(rendered):
        for m in _UNBOUND_NUMBER_RE.finditer(residual):
            marks.append({"secao_id": sec_id, "trecho": m.group(0), "pos": m.start()})
    return marks


def _rendered_free_digits(rendered: Dict[str, Any]) -> int:
    """Segunda barreira pós-render (Numeric Leak Detector estendido): conta
    dígitos no texto final que NÃO vieram de um binding do grafo — remove de
    cada seção os valores renderizados registrados em ``bindings``, tokens
    residuais ``{{…}}`` e os literais normativos allowlistados; o que sobrar
    com ``\\d`` é cifra sem linhagem → leak.

    O detector clássico ``scan_numeric_leaks`` (R$/%) não basta aqui porque o
    texto renderizado já contém os números legítimos vindos do DAG; esta versão
    subtrai exatamente o que foi ligado e rejeita qualquer dígito remanescente.
    Conta dígitos individuais (compat) somando os trechos marcados por
    ``verify_rendered_number_lineage``.
    """
    import re as _re

    return sum(
        len(_re.findall(r"\d", m["trecho"]))
        for m in verify_rendered_number_lineage(rendered)
    )


def _memorial_ia_html(result: Dict[str, Any], inp: Any, kind: str = "carta_consulta") -> str:
    """Memorial Técnico — narrativa auditável da camada de IA.

    Compõe as seções token-bound de ``ai_flows``, tenta o polimento LLM
    (``polish_narrative_llm`` — fallback por seção) e resolve contra o
    resultado real do DAG: toda cifra impressa vem de ``bindings``. Após o
    render, ``_rendered_free_digits`` atua como segunda barreira — dígito sem
    linhagem reverte ao bundle determinístico.
    """
    import dataclasses
    from src import ai_flows

    unbound_markers: List[Dict[str, Any]] = []
    try:
        bundle = ai_flows.compose_narrative_tokens(kind=kind)
        polished = ai_flows.polish_narrative_llm(bundle)
        used = polished or bundle
        rendered = ai_flows.render_narrative(used, result, dataclasses.asdict(inp), regime=regimes.declaracao(result, inp))
        if polished is not None:
            unbound_markers = verify_rendered_number_lineage(rendered)
            if unbound_markers:
                # Cifra sem binding no texto polido → reverte tudo p/ determinístico
                used = bundle
                polished = None
                rendered = ai_flows.render_narrative(used, result, dataclasses.asdict(inp), regime=regimes.declaracao(result, inp))
    except Exception as exc:  # narrativa nunca quebra o documento
        return f'<div class="alert">Memorial técnico indisponível nesta avaliação ({_esc(exc)}).</div>'
    secoes = rendered.get("secoes_renderizadas") or []
    bindings = rendered.get("bindings") or []
    leaks = getattr(used, "leaks", []) or []
    unresolved = rendered.get("unresolved") or []
    parts = [
        '<p class="narrativa" style="color:#6b7280;font-size:11px;">'
        "Texto de leitura bancária gerado pela camada de IA — cada cifra é vinculada "
        "ao nó do grafo de cálculo de onde foi lida; nada é estimado pelo texto."
        "</p>"
    ]
    for s in secoes:
        parts.append(f"<h3>{_esc(s['titulo'])}</h3>")
        parts.append(_narrativa(_esc(s["texto"])))
    rodape = f"{len(bindings)} cifras ligadas ao cálculo real"
    if polished is not None:
        # UXF-10: rótulo neutro — o documento bancário nunca expõe o
        # identificador interno do provedor/modelo (openrouter:...).
        rodape = "prosa polida pelo assistente de análise — " + rodape
    if leaks:
        rodape += f" · {len(leaks)} cifra(s) fora do grafo"
    if unbound_markers:
        # marcação do bloqueio (R32): só a contagem — o valor inventado
        # nunca é ecoado no documento
        rodape += (f" · polimento revertido — {len(unbound_markers)} "
                   "cifra(s) fora do grafo bloqueada(s)")
    if unresolved:
        rodape += f" · tokens não resolvidos: {', '.join(unresolved)}"
    parts.append(
        f'<p class="narrativa" style="font-size:11px;color:#6b7280;">Auditoria: {rodape}.</p>'
    )
    return "".join(parts)


def _participantes_societario_html(result: Dict[str, Any], inp: Any) -> str:
    """Blocos 2 e 3 do Roteiro Carta Consulta BASA 2021 + Outorga Conjugal e Carta de Anuência."""
    est = result.get("estrutura_societaria")
    if not isinstance(est, dict):
        est = participantes_societario.avaliar_estrutura_societaria(inp, result)

    parts = est.get("participantes") or []
    grupo = est.get("grupo_economico") or {}
    empresas_grupo = grupo.get("empresas") or []
    outorgas = (est.get("outorga_conjugal") or {}).get("itens") or []
    anuencia = est.get("carta_anuencia") or {}
    nao_serv = est.get("declaracao_nao_servidor_federal") or []

    blocos: List[str] = []

    # Bloco 2: Direção, Controle Societário e Multi-Participantes
    blocos.append("<h3>Direção, Controle Societário e Multi-Participantes (Bloco 2 — Carta Consulta)</h3>")
    if parts:
        rows_part = []
        for p in parts:
            part_txt = "—"
            if p.get("participacao_pct") is not None and p.get("participacao_rs") is not None:
                part_txt = f"{_pct(p['participacao_pct'])} ({_brl(p['participacao_rs'])})"
            elif p.get("participacao_pct") is not None:
                part_txt = _pct(p["participacao_pct"])
            elif p.get("participacao_rs") is not None:
                part_txt = _brl(p["participacao_rs"])
            ec_rb = p.get("estado_civil") or "—"
            if p.get("regime_bens"):
                ec_rb += f" ({p['regime_bens']})"
            formal_flags = []
            if p.get("conjuge_nome"):
                formal_flags.append(f"Cônjuge: {p['conjuge_nome']}")
            if p.get("outorga_conjugal_obtida") is True:
                formal_flags.append("Outorga conjugal: Obtida")
            elif p.get("outorga_conjugal_obtida") is False:
                formal_flags.append("Outorga conjugal: AUSENTE")
            elif p.get("exige_outorga_conjugal"):
                formal_flags.append("Outorga conjugal: Pendente")
            if p.get("carta_anuencia_assinada") is True:
                formal_flags.append("Anuência (An.12): Assinada")
            elif p.get("carta_anuencia_assinada") is False:
                formal_flags.append("Anuência (An.12): AUSENTE")
            if p.get("nao_servidor_federal") is True:
                formal_flags.append("NP438 An.10: Não servidor")
            elif p.get("nao_servidor_federal") is False:
                formal_flags.append("NP438 An.10: SERVIDOR FEDERAL (VEDADO)")
            rows_part.append([
                p.get("nome") or "—",
                p.get("papel_label") or p.get("papel") or "—",
                p.get("cpf_cnpj") or "—",
                p.get("cargo_funcao") or "—",
                p.get("telefone") or "—",
                part_txt,
                ec_rb,
                "; ".join(formal_flags) if formal_flags else "—",
            ])
        blocos.append(
            _table(
                ["Nome / Razão Social", "Papel", "CPF / CNPJ", "Cargo / Função", "Telefone", "Participação", "Estado Civil / Regime", "Conformidade / Outorga"],
                rows_part,
            )
        )
        if est.get("soma_participacao_societaria_pct") is not None:
            blocos.append(
                _narrativa(f"Total de participação societária declarada na direção/sócios: {_pct(est['soma_participacao_societaria_pct'])}.")
            )
    else:
        blocos.append(
            _narrativa(
                "Nenhum participante adicional (sócios-administradores, cônjuges, avalistas ou proprietários anuentes) "
                "informado até o momento — preencher quadro societário completo antes do protocolo da Carta Consulta."
            )
        )

    if outorgas:
        rows_out = [
            [
                o.get("nome") or "—",
                o.get("papel") or "—",
                o.get("estado_civil") or "Não informado",
                o.get("regime_bens") or "—",
                "Sim" if o.get("exige_outorga") else ("Verificar" if o.get("exige_outorga") is None else "Não"),
                o.get("status") or "—",
            ]
            for o in outorgas
        ]
        blocos.append(
            "<h3>Outorga Conjugal (Avalistas, Garantidores e Anuentes)</h3>"
            + _table(["Participante", "Papel", "Estado Civil", "Regime de Bens", "Exige Outorga", "Situação"], rows_out)
        )

    if anuencia.get("aplicavel"):
        rows_an = [
            [
                it.get("nome") or "—",
                it.get("cpf_cnpj") or "—",
                "Sim" if it.get("carta_anuencia_assinada") else ("Não" if it.get("carta_anuencia_assinada") is False else "Pendente"),
                "Sim" if it.get("outorga_conjugal_obtida") else ("Não" if it.get("outorga_conjugal_obtida") is False else "Pendente"),
                "CONFORME" if it.get("conforme") else "PENDENTE / BLOQUEADO",
            ]
            for it in (anuencia.get("itens") or [])
        ]
        blocos.append(
            "<h3>Carta de Anuência (Anexo 12 BASA — Imóvel de Terceiros)</h3>"
            + _table(["Anuente / Garantia", "CPF/CNPJ", "Anuência Assinada", "Assinatura do Cônjuge", "Situação"], rows_an)
        )

    if nao_serv:
        rows_ns = [
            [
                s.get("nome") or "—",
                s.get("cpf_cnpj") or "—",
                "Não é servidor federal (OK)" if s.get("nao_servidor_federal") is True else (
                    "SERVIDOR FEDERAL (VEDADO FNO)" if s.get("nao_servidor_federal") is False else "Pendente declaração"
                ),
            ]
            for s in nao_serv
        ]
        blocos.append(
            "<h3>Declaração de Sócio-Administrador (NP 438 — Anexo 10 FNO)</h3>"
            + _table(["Sócio-Administrador", "CPF", "Situação NP 438 Anexo 10"], rows_ns)
        )

    # Bloco 3: Árvore Societária do Grupo Econômico (>= 10% ou ingerência)
    blocos.append("<h3>Árvore Societária do Grupo Econômico — ≥ 10% ou Ingerência (Bloco 3 — Carta Consulta)</h3>")
    if empresas_grupo:
        rows_grp = [
            [
                e.get("razao_social") or "—",
                e.get("cnpj") or "—",
                _pct(e.get("pct_participacao") or 0.0),
                "Sim" if e.get("ingerencia") else "Não",
                e.get("vinculo_societario") or "—",
                _brl(e.get("rob_anual_rs") or 0.0),
                "Soma no Grupo (>= 10% / ingerência)" if ((e.get("pct_participacao") or 0.0) >= 10.0 or e.get("ingerencia")) else "Abaixo de 10% sem ingerência",
            ]
            for e in empresas_grupo
        ]
        blocos.append(
            _table(
                ["Empresa Coligada / Interligada", "CNPJ", "Participação %", "Ingerência", "Vínculo", "ROB Anual (R$)", "Critério BASA"],
                rows_grp,
                numeric_cols={2, 5},
            )
        )
        blocos.append(
            _narrativa(
                f"ROB da proponente: {_brl(grupo.get('rob_proponente_rs'))} · "
                f"ROB das coligadas qualificadas ({grupo.get('empresas_consideradas_qtd', 0)}): {_brl(grupo.get('rob_coligadas_qualificadas_rs'))} · "
                f"ROB efetiva do Grupo Econômico: {_brl(grupo.get('rob_grupo_efetivo_rs'))}."
            )
        )
    else:
        blocos.append(
            _narrativa(
                "Nenhuma empresa coligada ou interligada informada (participação >= 10% ou função de ingerência). "
                "Confirmar ausência de grupo econômico antes do protocolo (causa #1 de reenquadramento de porte)."
            )
        )

    for bloq in est.get("bloqueios") or []:
        blocos.append(
            '<div class="alert" style="background:#FEF2F2;border-color:#B91C1C;color:#7F1D1D;">'
            f"<strong>BLOQUEIO SOCIETÁRIO / FORMALIZAÇÃO:</strong> {_esc(bloq)}</div>"
        )
    for pend in est.get("pendencias") or []:
        blocos.append(
            '<div class="alert" style="background:#FFFBEB;border-color:#B45309;color:#78350F;">'
            f"<strong>Pendência Societária:</strong> {_esc(pend)}</div>"
        )

    return "".join(blocos)


def _shared_sections(result: Dict[str, Any], inp: Any) -> List[Tuple[str, str]]:
    return [
        ("Identificação do Empreendimento", _identificacao_html(inp, result=result)),
        ("Usos e Fontes", _usos_e_fontes_html(result)),
        ("Quadro de Financiamento", _financiamento_html(result, inp)),
        ("Investimentos a Realizar (Orçamento Discriminado)", _orcamento_capex_html(result, inp)),
        ("Quadro de Pessoal", _quadro_pessoal_html(result, inp)),
        ("Enquadramento Legal e Linhas de Fomento", _enquadramento_html(result, inp)),
        ("Políticas de Desenvolvimento Regional & Incentivos Fiscais", _politica_regional_html(inp, result)),
        ("Oportunidades de Fomento Convergentes", _oportunidades_html(result, inp)),
        ("Indicadores de Viabilidade (KPIs)", _kpis_html(result, inp)),
        ("Memorial Técnico — Narrativa Auditável (IA)", _memorial_ia_html(result, inp)),
    ]


_PROGRAMAS_FOMENTO = {
    "FNO": "Fundo Constitucional de Financiamento do Norte — FNO",
    "FCO": "Fundo Constitucional de Financiamento do Centro-Oeste — FCO",
    "FNE": "Fundo Constitucional de Financiamento do Nordeste — FNE",
}

_INSTITUICOES_GESTORAS = {
    "FNO": "Banco da Amazônia S.A.",
    "FCO": "Banco do Brasil S.A.",
    "FNE": "Banco do Nordeste do Brasil S.A.",
}


def _programa_fomento_label(capa: Dict[str, Any]) -> str:
    programa = str(capa.get("programa_fomento") or "").strip()
    if not programa:
        return "Programa de Fomento"
    return _PROGRAMAS_FOMENTO.get(programa.upper(), programa)


def _instituicao_destinataria(result: Dict[str, Any], capa: Dict[str, Any]) -> str:
    """Instituição a quem o projeto é apresentado (capa do documento legado)."""
    programa = str(capa.get("programa_fomento") or "").strip().upper()
    if programa in _INSTITUICOES_GESTORAS:
        return _INSTITUICOES_GESTORAS[programa]
    gestora = (result.get("enquadramento_e_financiadores") or {}).get("instituicao_gestora_regional")
    return gestora or "Instituição Financeira"


def _capa_html(result: Dict[str, Any], inp: Any) -> str:
    """Página de capa formal (P1 do documento legado): programa, empreendimento,
    instituição destinataria e local+data."""
    capa = result.get("capa_documento", {}) or {}
    programa = _programa_fomento_label(capa)
    instituicao = _instituicao_destinataria(result, capa)
    if instituicao == "Instituição Financeira":
        destino = "Projeto apresentado à Instituição Financeira"
    else:
        destino = f"Projeto apresentado ao {_esc(instituicao)}"
    local = capa.get("local_documento") or f"{inp.municipio}/{inp.uf}"
    data = capa.get("data_documento") or datas.hoje().strftime("%d/%m/%Y")
    return f"""<section class="capa">
<div class="capa-topo"><div class="capa-programa">{_esc(programa)}</div></div>
<div class="capa-centro">
<div class="capa-doc-tipo">Projeto Definitivo</div>
<h1 class="capa-titulo">{_esc(inp.razao_social)}</h1>
<div class="capa-produto">{_esc(inp.produto_principal)} · {_esc(inp.municipio)}/{_esc(inp.uf)}</div>
<div class="capa-id">CNPJ/CPF: {_esc(inp.cnpj_ou_cpf or "—")} · Vetor Estratégico {_esc(inp.vetor_tocantins_2045_code)} · Emissão {_esc(data)}</div>
</div>
<div class="capa-rodape">
<div class="capa-destino">{destino}</div>
<div class="capa-local-data">{_esc(local)}, {_esc(data)}</div>
<div class="capa-plataforma">Plataforma Desenvolve TO — Tocantins 2045 · Motor Argon Viability Graph</div>
</div>
</section>"""


def _sumario_html(titles: List[str]) -> str:
    """Sumário numerado das seções (página seguinte à capa)."""
    items = "".join(f"<li>{_esc(t)}</li>" for t in titles)
    return (
        '<section class="sumario">'
        '<h2 class="sumario-titulo">Sumário</h2>'
        f'<ol class="toc">{items}</ol>'
        "</section>"
    )


def _numbered_sections(pairs: List[Tuple[str, str]]) -> List[str]:
    """Envolve cada seção em <section class="doc-section"> com h2 numerado
    no estilo legado (1., 2., ...); h3 internos recebem 1.1, 1.2 via CSS."""
    out = []
    for num, (title, body) in enumerate(pairs, start=1):
        out.append(
            '<section class="doc-section">'
            f'<h2><span class="sec-num">{num}.</span> {_esc(title)}</h2>'
            f"{body}</section>"
        )
    return out


def _assinaturas_html(inp: Any) -> str:
    """Fecho bancário: local/data e linhas de assinatura do proponente e do
    responsável técnico (padrão de projeto definitivo protocolável)."""
    local = f"{inp.municipio}/{inp.uf}"
    data = datas.hoje().strftime("%d/%m/%Y")
    return f"""<div class="assinaturas">
<div class="ass-titulo">Declaração e Assinaturas</div>
<div class="ass-local-data">{_esc(local)}, {data} — Declaro(amos) que as informações prestadas neste projeto são verdadeiras e assumo(amos) o compromisso de utilizá-lo para os fins a que se destina.</div>
<div class="ass-grid">
<div class="ass-col"><div class="ass-linha">{_esc(inp.razao_social)}</div><div class="ass-cargo">Proponente / Representante Legal</div></div>
<div class="ass-col"><div class="ass-linha">Responsável Técnico</div><div class="ass-cargo">Nome · Registro profissional nº _______________</div></div>
</div>
</div>"""


def _guia_banco_html(result: Dict[str, Any], inp: Any, doc_kind: str) -> str:
    """Folha de orientação "Como usar este documento no banco" (UX-8).

    Bloco em linguagem simples que abre toda exportação bancária: o que o
    documento é, para onde levar, o que levar junto, os números que o
    proponente precisa saber e o que acontece depois do protocolo.
    """
    g = guia_banco.build_guia_banco(result, inp, doc_kind)
    passos = "".join(
        '<div class="guia-passo">'
        f'<div class="guia-passo-t">{i}. {_esc(t)}</div>'
        f"<p>{_esc(txt)}</p></div>"
        for i, (t, txt) in enumerate(g["passos"], start=1)
    )
    numeros = "".join(
        f'<div class="fi"><dt>{_esc(r)}</dt><dd>{_esc(v)}</dd></div>'
        for r, v in g["numeros"]
    )
    return (
        '<section class="guia-banco">'
        f'<h2 class="guia-titulo">{_esc(g["titulo"])}</h2>'
        f"{passos}"
        "<h3>Conheça seus números — o que o gestor vai perguntar</h3>"
        f'<dl class="ficha guia-numeros">{numeros}</dl>'
        f'<div class="guia-aviso">{_esc(g["aviso"])}</div>'
        "</section>"
    )


def _page_definitivo(title: str, inp: Any, capa: str, sumario: str, sections_html: str, guia: str = "") -> str:
    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<title>{_esc(title)}</title>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,600;9..144,700&display=swap">
<style>{_CSS}{_CSS_FORMAL}</style>
</head>
<body class="doc-formal">
<div class="doc-running">{_esc(inp.razao_social)} — {_esc(title)}</div>
{capa}
{sumario}
{guia}
<main class="doc-body">
{sections_html}
{_assinaturas_html(inp)}
</main>
<div class="nota-legal">Documento gerado eletronicamente pela Plataforma Desenvolve TO (Tocantins 2045). Os valores decorrem de cálculo auditável a partir dos dados declarados pelo proponente, das premissas do modelo listadas neste documento e de fontes oficiais (Receita Federal, BCB, SUDECO, BNDES). Este documento é instrumento de apresentação e análise preliminar — não constitui aprovação de crédito nem garantia de contratação.</div>
<footer class="page-footer">{_esc(inp.razao_social)} — Plataforma Desenvolve TO</footer>
<footer class="doc-end">Plataforma Desenvolve TO — Tocantins 2045 · Motor Argon Viability Graph</footer>
</body>
</html>"""


def render_carta_consulta(result: Dict[str, Any], inp: Any) -> str:
    """HTML autocontido da Carta Consulta (resumo de viabilidade + fomento + Blocos 1-3 e 12)."""
    # UX-8: a Carta Consulta não tem capa formal — a folha "como usar no
    # banco" abre o documento orientando o proponente antes das seções.
    sections = [_guia_banco_html(result, inp, "Carta Consulta")]
    shared = _shared_sections(result, inp)
    # Inserir Blocos 2 e 3 (Direção/Participantes e Grupo Econômico) logo após Bloco 1 (Identificação + Capital Social)
    sections.append(f"<h2>{_esc(shared[0][0])}</h2>{shared[0][1]}")
    sections.append(
        f"<h2>Direção, Controle Societário e Grupo Econômico (Blocos 2 e 3)</h2>"
        f"{_participantes_societario_html(result, inp)}"
    )
    sections += [f"<h2>{_esc(t)}</h2>{b}" for t, b in shared[1:]]
    gar_cc = _garantias_html(result, inp, carta_consulta=True)
    if gar_cc:
        sections.append(f"<h2>Garantias Oferecidas (Estimativa — Bloco 12)</h2>{gar_cc}")
    sections.append(f"<h2>Premissas do Modelo e Método</h2>{_transparencia_html(result, inp)}")
    return _page(
        "Carta Consulta — Projeto de Investimento",
        inp,
        sections,
        f"{inp.razao_social} · {inp.municipio}/{inp.uf}",
    )


def _checkup_basa_html(result: Dict[str, Any], inp: Any) -> str:
    """Seção Check_up BASA — 12 travas oficiais da Planilha de Projeto Econômico e PRONAF."""
    ck = result.get("checkup_basa") or checkup_basa.build_checkup_basa(result, inp)
    travas = ck.get("travas") or []
    if not travas:
        return ""
    teto = ck.get("teto_comprometimento_pct", 70.0)
    dscr_eq = ck.get("dscr_minimo_basa_equivalente", 1.43)
    cont = ck.get("contadores") or {}
    intro = _narrativa(
        f"Folha de checagem determinística espelhada nas 12 travas oficiais da aba Check_up "
        f"do Banco da Amazônia (modalidade {ck.get('modalidade', 'FNO_EMPRESARIAL')}; "
        f"teto de comprometimento da disponibilidade bruta de {teto:.0f}%, equivalente a "
        f"DSCR mínimo de {dscr_eq:.2f}×). Contadores: {cont.get('ok', 0)} OK · "
        f"{cont.get('alerta', 0)} Alerta(s) · {cont.get('nao_conforme', 0)} Não Conforme(s) · "
        f"{cont.get('prejudicado', 0)} Prejudicado(s)."
    )
    rows = [
        [
            str(tr.get("numero", "")),
            str(tr.get("indicador", "")),
            str(tr.get("valor_formatado", "—")),
            str(tr.get("criterio_oficial", "")),
            str(tr.get("veredito", "")),
            str(tr.get("observacao", "")),
        ]
        for tr in travas
    ]
    tabela = _table(
        ["#", "Indicador Oficial (Check_up BASA)", "Valor", "Critério Oficial", "Veredito", "Observação"],
        rows,
    )
    pronaf_info = ck.get("pronaf") or {}
    extra = ""
    if pronaf_info.get("ativo"):
        cr = pronaf_info.get("custo_receita_observado_pct")
        cr_txt = _pct(cr) if isinstance(cr, (int, float)) else "—"
        extra = (
            '<div class="alert" style="background:#EFF6FF;border-color:#1D4E89;color:#1E3A8A;">'
            f"<strong>Regras PRONAF (Manual Consolidado V1.1, p. 26):</strong> "
            f"Comprometimento ≤ 80% (DSCR ≥ 1,25×) · Custo/Receita observado: {cr_txt} "
            f"(limite ≤ 60%) · Reinversão de lucro não permitida.</div>"
        )
    fonte = (
        f'<p style="font-size:11px;color:#5C4E42;margin-top:8px;">'
        f"<em>Fonte normativa: {_esc(ck.get('fonte_normativa', ''))}</em></p>"
    )
    return intro + tabela + extra + fonte


def _score_5cs_html(result: Dict[str, Any], inp: Any) -> str:
    """Seção Score de Prontidão 5Cs + Altman Z'' (FILA-CREDIT-01)."""
    from src import score_credito_5cs as _sc5

    ck = result.get("checkup_basa")
    scr = result.get("endividamento_scr")
    sc = _sc5.build_score_prontidao_5cs(result, inp, checkup=ck, endiv_scr=scr)
    if not sc:
        return ""
    alt = sc.get("altman_z2") or {}
    z_txt = f"{float(alt['z']):.2f}" if isinstance(alt.get("z"), (int, float)) else "—"

    intro = _narrativa(
        f"Síntese determinística de prontidão para protocolo bancário: score "
        f"{_dec(sc.get('score_0_100'), 1)}/100 — classificação {sc.get('classificacao', '—')} "
        f"({sc.get('faixa_prontidao', '—')}), decomposto pelos 5 Cs do Crédito "
        f"(20 pontos cada) e complementado pelo Altman Z'' projetado de {z_txt} "
        f"(zona {alt.get('zona', '—')}; {alt.get('formula', '')}). "
        f"Indicador consultivo — não substitui a análise do gestor da linha."
    )

    rows: List[List[Any]] = []
    for c_key in ("carater", "capacidade", "capital", "colateral", "condicoes"):
        bloco = (sc.get("cs") or {}).get(c_key) or {}
        primeira = True
        for ind in bloco.get("indicadores") or []:
            col_c = (
                f"{bloco.get('nome', c_key)} ({_dec(bloco.get('pontos'), 1)}/"
                f"{_dec(bloco.get('pontos_max'), 0)})"
                if primeira else ""
            )
            primeira = False
            rows.append([
                col_c,
                str(ind.get("indicador", "")),
                str(ind.get("valor_formatado", "—")),
                f"{_dec(ind.get('pontos'), 1)}/{_dec(ind.get('pontos_max'), 0)}",
                str(ind.get("justificativa", "")),
            ])
    tabela = _table(["C (subtotal)", "Indicador", "Valor", "Pontos", "Justificativa"], rows)

    comp = alt.get("componentes_rs") or {}
    alt_tab = ""
    if alt:
        alt_tab = "<h3>Altman Z'' — componentes projetados (ano de estabilização)</h3>" + _table(
            ["Componente", "Valor", "X", "Índice"],
            [
                ["CGL / Ativo Total", _brl(comp.get("cgl_rs")), "X1", _dec(alt.get("x1_cgl_ativo"), 4)],
                ["Lucros Acumulados / Ativo", _brl(comp.get("lucros_acumulados_rs")), "X2", _dec(alt.get("x2_lucros_acum_ativo"), 4)],
                ["EBIT / Ativo Total", _brl(comp.get("ebit_rs")), "X3", _dec(alt.get("x3_ebit_ativo"), 4)],
                ["PL contábil / Passivo", f"{_brl(comp.get('patrimonio_liquido_rs'))} / {_brl(comp.get('passivo_total_rs'))}", "X4", _dec(alt.get("x4_pl_passivo"), 4)],
            ],
            numeric_cols={3},
        )

    falt = sc.get("dados_faltantes") or []
    extra = ""
    if falt:
        extra = (
            '<div class="alert"><strong>Dados faltantes (pontuação reduzida):</strong> '
            + _esc("; ".join(str(f) for f in falt)) + "</div>"
        )
    fonte = (
        f'<p style="font-size:11px;color:#5C4E42;margin-top:8px;">'
        f"<em>{_esc(sc.get('fonte_metodologica', ''))} — {_esc(sc.get('disclaimer', ''))}</em></p>"
    )
    return intro + tabela + alt_tab + extra + fonte


def _endividamento_scr_html(result: Dict[str, Any], inp: Any) -> str:
    """Seção Quadro de Endividamento — SCR (12 colunas oficiais BASA) e Restritivos na Data do Protocolo (GAP-05)."""
    scr = result.get("endividamento_scr")
    if not isinstance(scr, dict):
        scr = endividamento_scr.avaliar_endividamento_scr(
            getattr(inp, "dividas_existentes_scr", None),
            getattr(inp, "restritivos", None),
            scr_data_base=getattr(inp, "scr_data_base", None),
            autorizacao_scr_assinada=getattr(inp, "autorizacao_scr_assinada", None),
            data_protocolo_ref=getattr(inp, "data_documento", None) or None,
            deduzir_divida_previa_cfads=bool(getattr(inp, "deduzir_divida_previa_cfads", True)),
        )
    resumo = scr.get("resumo") or {}
    rest = scr.get("restritivos") or {}
    dividas = scr.get("dividas") or []

    db_txt = scr.get("scr_data_base") or "Não informada (coincidir com balancete se PJ)"
    aut_val = scr.get("autorizacao_scr_assinada")
    aut_txt = "Assinada" if aut_val is True else ("Pendente" if aut_val is False else "Não informada")
    ded_txt = "ATIVA (serviço anual deduzido do CFADS/CAPAG)" if scr.get("deduzir_divida_previa_cfads") else "Inativa / sem dívidas prévias"

    intro = _narrativa(
        f"Quadro oficial de Endividamento no Sistema de Informações de Créditos (SCR/Bacen — 12 colunas oficiais BASA, "
        f"incluindo contratos no próprio Banco da Amazônia) e verificação de restritivos na data do protocolo. "
        f"Data-base SCR: {db_txt} · Autorização SCR (Res. CMN nº 5.037/2022): {aut_txt} · Dedução no CFADS/CAPAG: {ded_txt}."
    )

    headers_scr = [
        "Banco",
        "Nº Contrato",
        "Valor (R$)",
        "Taxa Juros (% a.a.)",
        "Finalidade",
        "Imóvel Objeto do Crédito",
        "Garantias Vinculadas",
        "Nº Parcelas",
        "Valor Parcela (R$)",
        "Data Próx. Parcela",
        "Saldo Devedor (R$)",
        "Data Venc. Final",
        "BASA (S/N)",
        "Vencido (R$)",
        "Prejuízo (R$)",
    ]

    if dividas:
        rows_scr = [
            [
                str(d.get("banco") or "—"),
                str(d.get("num_contrato") or "—"),
                _brl(d.get("valor_contratado_rs")),
                f"{float(d.get('taxa_juros') or 0.0):.2f}%",
                str(d.get("finalidade") or "—"),
                str(d.get("imovel_objeto") or "—"),
                str(d.get("garantias_vinculadas") or "—"),
                str(d.get("num_parcelas") or 0),
                _brl(d.get("valor_parcela_rs")),
                str(d.get("data_prox_parcela") or "—"),
                _brl(d.get("saldo_devedor_rs")),
                str(d.get("data_vencimento_final") or "—"),
                "Sim" if d.get("basa_sn") else "Não",
                _brl(d.get("vencido_rs")),
                _brl(d.get("prejuizo_rs")),
            ]
            for d in dividas
        ]
        rows_scr.append([
            f"TOTAL ({resumo.get('qtd_contratos', 0)} contrato(s) · BASA: {resumo.get('qtd_contratos_basa', 0)})",
            "—",
            _brl(resumo.get("valor_contratado_total_rs")),
            "—",
            "—",
            "—",
            "—",
            "—",
            "—",
            "—",
            _brl(resumo.get("saldo_devedor_total_rs")),
            "—",
            f"BASA: {_brl(resumo.get('saldo_devedor_basa_rs'))}",
            _brl(resumo.get("total_vencido_rs")),
            _brl(resumo.get("total_prejuizo_rs")),
        ])
        tabela_dividas = _table(headers_scr, rows_scr, numeric_cols={2, 3, 7, 8, 10, 13, 14})
    else:
        tabela_dividas = (
            _table(
                headers_scr,
                [[
                    "Nenhuma operação declarada",
                    "—", "R$ 0,00", "0,00%", "—", "—", "—", "0", "R$ 0,00", "—",
                    "R$ 0,00", "—", "Não", "R$ 0,00", "R$ 0,00",
                ]],
                numeric_cols={2, 3, 7, 8, 10, 13, 14},
            )
            + '<p style="font-size:12px;color:#5C4E42;">Nenhuma dívida prévia informada no SCR (R$ 0,00 em ser; '
            "confirmar com extrato SCR/Bacen e cópias contratuais na data do protocolo).</p>"
        )

    bloco_servico = ""
    serv_anual = resumo.get("servico_anual_total_rs") or []
    if any(float(x or 0.0) > 0.0 for x in serv_anual):
        n_y = len(serv_anual)
        juros_anual = resumo.get("juros_anuais_previos_rs") or [0.0] * n_y
        amort_anual = resumo.get("amortizacao_anual_previa_rs") or [0.0] * n_y
        bloco_servico = "<h3>Projeção Anual do Serviço da Dívida Prévia (Impacto no CFADS / CAPAG)</h3>" + _table(
            ["Componente (SCR)"] + [f"Ano {t + 1}" for t in range(n_y)] + ["Total Horizonte"],
            [
                ["Juros de contratos existentes (CAPAG!R17)"] + [_brl(v) for v in juros_anual] + [_brl(sum(juros_anual))],
                ["Amortizações de contratos existentes (CAPAG!R30)"] + [_brl(v) for v in amort_anual] + [_brl(sum(amort_anual))],
                ["Serviço Total da Dívida Prévia (SCR)"] + [_brl(v) for v in serv_anual] + [_brl(resumo.get("servico_total_horizonte_rs"))],
            ],
            numeric_cols=set(range(1, n_y + 2)),
        )

    def _status_bool(val: Any) -> str:
        if val is True:
            return "Nada Consta (OK)"
        if val is False:
            return "RESTRIÇÃO ATIVA"
        return "Não informado"

    rating_basa = rest.get("rating_risco_basa") or "Não informado"
    red_pct = rest.get("rating_redutor_pct")
    rating_txt = f"{rating_basa} (redutor {red_pct:.0f}%)" if isinstance(red_pct, (int, float)) else str(rating_basa)
    dt_cons = rest.get("data_consulta") or "Não informada"
    dt_prot = rest.get("data_protocolo") or "—"
    if rest.get("consulta_na_data_protocolo") is True:
        vig_txt = "Sim (consulta na data do protocolo)"
    elif rest.get("consulta_vencida"):
        _dd = rest.get("dias_defasagem_consulta")
        if isinstance(_dd, int) and _dd >= 0:
            vig_txt = f"NÃO — defasagem de {_dd} dia(s) (reconsultar no dia)"
        elif isinstance(_dd, int):
            vig_txt = "NÃO — data da consulta posterior ao protocolo (revalidar)"
        else:
            vig_txt = "NÃO — data da consulta inválida (revalidar)"
    else:
        vig_txt = "Não informada"

    rows_rest = [
        ["Data da Consulta Restritiva", dt_cons],
        ["Data de Referência do Protocolo", dt_prot],
        ["Consulta Válida na Data do Protocolo (Frm_GerarProposta)", vig_txt],
        ["SERASA", _status_bool(rest.get("serasa_ok"))],
        ["CADIN", _status_bool(rest.get("cadin_ok"))],
        ["CIOB", _status_bool(rest.get("ciob_ok"))],
        ["SCR — Trava Vencido + Prejuízo > 0 (SCR_SN)", f"{rest.get('scr_sn', 'Não')} ({_brl(resumo.get('soma_vencido_prejuizo_rs'))})"],
        ["Rating de Risco BASA (AA–H / Trava D–H)", rating_txt],
        ["Tratamento Formal de Restrição", str(rest.get("tratamento_restricao") or "Não aplicável")],
        ["Situação de Protocolo (Restritivos / SCR)", "BLOQUEADO" if rest.get("bloqueado_protocolo") else "APTO"],
    ]
    tabela_rest = "<h3>Restritivos na Data do Protocolo e Rating de Risco BASA</h3>" + _table(
        ["Verificação Oficial BASA", "Situação Apurada"],
        rows_rest,
    )

    alert_html = ""
    if rest.get("bloqueado_protocolo"):
        motivos = "; ".join(rest.get("motivos_bloqueio") or [])
        alert_html = (
            '<div class="alert" style="background:#FEF2F2;border-color:#B91C1C;color:#7F1D1D;">'
            f"<strong>BLOQUEIO DE PROTOCOLO (SCR / RESTRITIVOS):</strong> {_esc(motivos)}</div>"
        )
    elif rest.get("alertas"):
        avisos = "; ".join(rest.get("alertas") or [])
        alert_html = (
            '<div class="alert" style="background:#FFFBEB;border-color:#B45309;color:#78350F;">'
            f"<strong>Alertas de Restritivos / Rating BASA:</strong> {_esc(avisos)}</div>"
        )

    fonte = (
        f'<p style="font-size:11px;color:#5C4E42;margin-top:8px;">'
        f"<em>Fonte normativa: {_esc(scr.get('fonte_normativa', ''))}</em></p>"
    )
    return intro + tabela_dividas + bloco_servico + tabela_rest + alert_html + fonte


def verificar_limite_pdf_basa_ambiental(
    pdf_bytes: bytes,
    nome: str = "documento.pdf",
) -> Dict[str, Any]:
    """Verifica se o PDF gerado respeita o teto de 3 MB do portal BASA Ambiental (GAP-07)."""
    res = socioambiental.validar_anexos_basa_ambiental([
        {"nome": nome, "tamanho_bytes": len(pdf_bytes or b""), "mime_type": "application/pdf"}
    ])
    item = (res.get("itens") or [{}])[0]
    return {
        "nome": nome,
        "tamanho_bytes": len(pdf_bytes or b""),
        "tamanho_mb": item.get("tamanho_mb", 0.0),
        "limite_mb": socioambiental.LIMITE_UPLOAD_PDF_MB,
        "limite_bytes": socioambiental.LIMITE_UPLOAD_PDF_BYTES,
        "conforme": bool(res.get("todos_conformes", True)),
        "alertas": list(res.get("alertas") or []),
    }


def _socioambiental_payload_from_inp(inp: Any) -> Dict[str, Any]:
    import dataclasses
    if dataclasses.is_dataclass(inp) and not isinstance(inp, type):
        payload = dataclasses.asdict(inp)
    elif isinstance(inp, dict):
        payload = dict(inp)
    else:
        payload = {}
    socio_decl = getattr(inp, "socioambiental", None)
    if isinstance(socio_decl, dict) and socio_decl:
        payload["socioambiental"] = socio_decl
    return payload


def _socioambiental_basa_html(result: Dict[str, Any], inp: Any) -> str:
    """Seção Conformidade BASA Ambiental 2026, Geodésia SIRGAS2000 (NP 440) e ASG (NP 415) (GAP-07)."""
    packet = socioambiental.build_pre_check_socioambiental(_socioambiental_payload_from_inp(inp))
    conf = packet.get("conformidade_basa_2026") or {}
    portal = conf.get("portal") or {}
    proto = conf.get("protocolo_basa_ambiental") or {}
    veg = conf.get("vegetacao_densa") or {}
    car_det = conf.get("car_detalhado") or {}
    lgpd = conf.get("lgpd") or {}
    geo = conf.get("geodesia_sirgas2000") or {}
    anexos = conf.get("anexos_pdf") or {}
    asg = conf.get("formulario_asg") or {}
    coprop = car_det.get("coproprietarios") or {}

    intro = _narrativa(
        f"Pré-enquadramento determinístico segundo as regras do portal BASA Ambiental "
        f"(obrigatório desde {portal.get('obrigatorio_desde', '2026-07-06')} em substituição ao TERRAS; "
        f"validade de {portal.get('validade_dias', 90)} dias no SICAR; upload exclusivo em PDF até "
        f"{portal.get('limite_upload_pdf_mb', 3.0):.0f} MB; trava Desmatamento Zero para vegetação densa "
        f"> {portal.get('limite_vegetacao_densa_ha', 0.5):.1f} ha), Declaração de Coordenadas Geodésicas "
        "SIRGAS2000 (NP 440 / MCR 2-1-2) e Formulário ASG (NP 415 — Apêndice G)."
    )

    proto_txt = (
        f"nº {proto.get('numero') or '—'} · Emissão {proto.get('data_emissao') or '—'} · "
        + ("VENCIDO (> 90d)" if proto.get("vencido") else f"Válido ({proto.get('dias_restantes')}d restantes)" if proto.get("dias_restantes") is not None else "Sem data informada")
        if proto.get("informado")
        else "Não protocolado no BASA Ambiental"
    )
    veg_txt = (
        "ACIMA DE 0,5 HA (bloqueio/contestação exigida)"
        if veg.get("acima_limite_05ha")
        else ("Conforme (<= 0,5 ha)" if veg.get("informado") else "Não declarada")
    )
    car_mod_txt = (
        f"Dispensa oficial: {car_det['dispensa_car_tipo']}"
        if car_det.get("dispensa_car_tipo")
        else (f"CAR Coletivo: {car_det['car_coletivo_tipo']}" if car_det.get("car_coletivo_tipo") else "Regra geral (Recibo CAR individual)")
    )
    coprop_txt = (
        f"{coprop.get('qtd_coproprietarios', 0)} coproprietário(s) — {'Conforme' if coprop.get('conforme') else 'Pendente/Bloqueado'}"
        if coprop.get("informado")
        else "Não informado (incluir todos os titulares listados no Recibo do CAR)"
    )
    lgpd_txt = (
        f"{lgpd.get('assinantes_ok_qtd', 0)}/{lgpd.get('total_obrigatorio', 4)} assinaturas "
        f"(faltantes: {', '.join(lgpd.get('faltantes') or []) or 'nenhuma'})"
        if lgpd.get("informado")
        else "Pendente (exige 4 assinaturas: proponente, projetista, proprietário do CAR e proprietário do imóvel)"
    )
    geo_txt = (
        f"{'CONFORME' if geo.get('valido') else 'INVÁLIDO'} — {geo.get('total_glebas', 0)} gleba(s), "
        f"{geo.get('total_vertices', 0)} vértice(s), SIRGAS2000 (>= 6 casas + altitude ortométrica + .shp)"
        if geo.get("informado")
        else "Não informado (exige SIRGAS2000, Grau Decimal >= 6 casas, altitude ortométrica e Shapefile .shp)"
    )
    asg_txt = (
        f"Ativo — Aderência global {asg.get('score_aderencia_pct', 0.0):.1f}% (7 pilares NP 415)"
        if asg.get("ativo")
        else "Bloco opt-in ASG não preenchido"
    )

    tabela_basa = _table(
        ["Dimensão BASA Ambiental / NP 440 / NP 415", "Situação Apurada"],
        [
            ["Portal BASA Ambiental (validade 90 dias)", proto_txt],
            ["Vegetação Densa (> 0,5 ha — Desmatamento Zero)", veg_txt],
            ["Regime de CAR (Geral / 3 Dispensas / 3 Coletivos)", car_mod_txt],
            ["Coproprietários do Recibo do CAR", coprop_txt],
            ["Declaração LGPD (LC 105/2001 + Lei 13.709/2018)", lgpd_txt],
            ["Geodésia SIRGAS2000 (NP 440 / MCR 2-1-2)", geo_txt],
            ["Anexos Digitais (PDF <= 3 MB)", f"{anexos.get('total_anexos', 0)} avaliado(s) · Rejeitados: {anexos.get('rejeitados_qtd', 0)}"],
            ["Formulário ASG (NP 415 — 7 Pilares)", asg_txt],
        ],
    )

    criterios_rows = [
        [c.get("codigo", ""), c.get("titulo", ""), c.get("classe", ""), c.get("status", ""), c.get("detalhe", "")]
        for c in (packet.get("criterios") or [])
    ]
    tabela_crit = "<h3>Pré-Check Socioambiental (10 Critérios)</h3>" + _table(
        ["Código", "Critério", "Classe", "Status", "Detalhe"],
        criterios_rows,
    )

    bloco_asg = ""
    if asg.get("ativo"):
        rows_asg = [
            [
                str(p.get("numero", "")),
                str(p.get("titulo", "")),
                str(p.get("status", "")),
                f"{p.get('conformes', 0)}/{p.get('total_itens', 0)}",
                str(p.get("base_legal", "")),
            ]
            for p in (asg.get("pilares") or [])
        ]
        bloco_asg = "<h3>Formulário ASG — 7 Pilares (NP 415 / Apêndice G)</h3>" + _table(
            ["#", "Pilar ASG", "Status", "Conformidade", "Base Legal"],
            rows_asg,
        )

    alerta_html = ""
    if conf.get("bloqueios"):
        alerta_html = (
            '<div class="alert" style="background:#FEF2F2;border-color:#B91C1C;color:#7F1D1D;">'
            f"<strong>BLOQUEIOS BASA AMBIENTAL / NP 440 / ASG:</strong> {_esc('; '.join(conf['bloqueios']))}</div>"
        )
    elif conf.get("alertas"):
        alerta_html = (
            '<div class="alert" style="background:#FFFBEB;border-color:#B45309;color:#78350F;">'
            f"<strong>Alertas BASA Ambiental:</strong> {_esc('; '.join(conf['alertas']))}</div>"
        )

    return intro + tabela_basa + tabela_crit + bloco_asg + alerta_html


def render_projeto_definitivo(result: Dict[str, Any], inp: Any) -> str:
    """HTML autocontido do Projeto Definitivo no formato oficial imprimível:
    capa formal (programa, empreendimento, instituição, local/data), sumário
    numerado e cada seção iniciando em página própria na impressão."""
    shared = _shared_sections(result, inp)
    checklist_body = _checklist_documental_html(result, inp)
    if checklist_body:
        # A seção de documentação de protocolo precede o enquadramento legal:
        # apresenta logo ao banco o que a proposta precisa juntar.
        shared = (
            shared[:5]
            + [("Documentação Obrigatória para Protocolo", checklist_body)]
            + shared[5:]
        )
    pairs = shared + [
        ("Projeção Anual (6 anos)", _projecao_html(result, inp)),
        ("DRE — Demonstrativo do Resultado do Exercício", _dre_html(result, inp)),
        ("Fluxo de Caixa do Projeto", _fluxo_caixa_html(result)),
        ("Capital de Giro — Composição (NCG/Fleuriet)", _ncg_html(result, inp)),
        ("Análise Vertical e Margem de Contribuição", _analise_vertical_html(result)),
        ("Cronograma Anual da Dívida", _cronograma_divida_html(result, inp)),
        ("Demonstrativo Mensal da Dívida", _demonstrativo_mensal_html(result)),
        ("Solvência Bancária — ICSD / DSCR", _solvencia_html(result)),
        ("Pontos de Equilíbrio (PEO e PEF)", _peo_pef_html(result)),
        ("Retorno por Horizonte — TIR e TIR Descontada", _tir_horizonte_html(result, inp)),
        ("Análise de Regimes Tributários (Consultivo)", _regime_tributario_html(result)),
        ("Reforma Tributária do Consumo — IVA Dual", _reforma_tributaria_html(result)),
        ("Análise de Estresse (Cenários Adversos)", _estresse_html(result)),
        ("Garantias do Projeto", _garantias_html(result, inp)),
        ("Auditoria do Grafo", _auditoria_html(result)),
        ("Revisão Trabalhista, Cofre de Arquivos e Despacho para Agências", _despacho_agencia_html(result, inp)),
        ("Check_up BASA — 12 Travas Oficiais de Crédito", _checkup_basa_html(result, inp)),
        ("Quadro de Endividamento — SCR e Restritivos", _endividamento_scr_html(result, inp)),
        ("Quadro Societário, Multi-Participantes e Grupo Econômico", _participantes_societario_html(result, inp)),
        ("Conformidade BASA Ambiental, Geodésia SIRGAS2000 e ASG", _socioambiental_basa_html(result, inp)),
        # FILA-MENSAL-01: seção aditiva ao fim — preserva a numeração legada
        # das seções 1..31 já pinadas em testes (Auditoria do Grafo = 26).
        ("Projeção Mensal Nativa — Reconciliação Anual↔Mensal", _projecao_mensal_html(result)),
        # FILA-CREDIT-01: idem — seção aditiva ao fim.
        ("Score de Prontidão 5Cs + Altman Z''", _score_5cs_html(result, inp)),
        ("Premissas do Modelo e Método", _transparencia_html(result, inp)),
    ]
    return _page_definitivo(
        "Projeto Definitivo — Análise de Viabilidade Econômico-Financeira",
        inp,
        _capa_html(result, inp),
        _sumario_html([t for t, _ in pairs]),
        "\n".join(_numbered_sections(pairs)),
        _guia_banco_html(result, inp, "Projeto Definitivo"),
    )


# ------------------------------------------------------------------------------
# PDF (fpdf2 — fontes core WinAnsi/cp1252, re-encodadas pelo FPDF em latin-1)
# ------------------------------------------------------------------------------

# Símbolos ausentes em cp1252 degradam para ASCII em vez de "?".
_PDF_SYMBOL_FALLBACK = str.maketrans({
    "→": "->", "←": "<-", "↔": "<->", "⇒": "=>",
    "≥": ">=", "≤": "<=", "≈": "~", "≠": "!=", "≡": "=", "−": "-", "‑": "-",
    "⁻": "^-", "⁷": "7", "✓": "v", "✔": "v", "✗": "x", "✘": "x",
    " ": " ", " ": " ", "﻿": "",
})


def _latin1(text: Any) -> str:
    # cp1252 cobre — – “ ” • … (ausentes em latin-1); decodificar como latin-1
    # preserva os mesmos bytes que o FPDF reemite na fonte WinAnsi (— = 0x97).
    return str(text).translate(_PDF_SYMBOL_FALLBACK).encode("cp1252", "replace").decode("latin-1")


def _equilibrio(value: Any, fmt: Any = None) -> str:
    """Ponto de equilíbrio. Negativo é margem por unidade negativa: vender mais só
    aumenta o prejuízo, e não existe volume que equilibre."""
    if isinstance(value, (int, float)) and value < 0:
        return "não há"
    return (fmt or _num)(value)


def _tir_pct(value: Any) -> str:
    return f"{_num(value)}%" if isinstance(value, (int, float)) else "indefinida"


def _num(value: Any) -> str:
    """Número no padrão brasileiro (``2.227.000,00``); ausente vira hífen."""
    try:
        return f"{float(value):,.2f}".translate(str.maketrans(",.", ".,"))
    except (TypeError, ValueError):
        return "-"


def _decimais_br(texto: Any) -> str:
    """``1.30`` vira ``1,30`` nos textos que chegam prontos do motor e do Check_up.
    Não toca em versão (``1.6.1``) nem em milhar."""
    return re.sub(r"(?<![\d.])(\d+)\.(\d{1,2})(?![\d.])", r"\1,\2", str(texto))


def _inteiro(value: Any) -> str:
    return "-" if _num(value) == "-" else _milhar(value)


_SETOR_LABEL = {
    "INDUSTRIA": "Indústria", "AGROPECUARIA": "Agropecuária", "COMERCIO": "Comércio",
    "SERVICOS": "Serviços", "INOVACAO_CTI": "Inovação (CT&I)",
}
_FASE_LABEL = {"contratacao": "contratação"}


def _oportunidades_linhas_texto(inp: Any) -> List[str]:
    """Bloco texto do radar de oportunidades para o pipeline PDF (M90)."""
    payload = {
        "municipio": getattr(inp, "municipio", "") or "",
        "produto_principal": getattr(inp, "produto_principal", "") or "",
        "subproduto_nome": getattr(inp, "subproduto_nome", "") or "",
        "setor": getattr(inp, "setor", "") or "",
    }
    try:
        match = opportunities.opportunities_for_project(payload, limite=8)
    except Exception:  # noqa: BLE001
        match = {"municipio": payload["municipio"], "total_municipio": 0,
                 "oportunidades": [], "indisponivel": True}
    lines = ["== OPORTUNIDADES DE FOMENTO CONVERGENTES =="]
    opps = match.get("oportunidades") or []
    if not opps:
        lines.append(
            "Radar de oportunidades indisponível no momento da emissão; "
            "consulte o Observatório Territorial da plataforma."
            if match.get("indisponivel")
            else f"Nenhuma oportunidade adicional mapeada para "
                 f"{match.get('municipio') or 'o município'}."
        )
        lines.append("")
        return lines
    lines.append(
        f"Radar mapeou {match.get('total_municipio', 0)} oportunidade(s) "
        f"elegível(is) em {match.get('municipio')} — confirmar situação e "
        "exigências na fonte oficial antes do protocolo."
    )
    for o in opps:
        valor = f"R$ {_num(o.get('valor_global'))}" if o.get("valor_global") else "—"
        lines.append(
            f"- {o.get('titulo')} [{o.get('id')}] | {o.get('fonte')} | "
            f"{valor} | {o.get('status')} | {o.get('prazo_submissao')}"
        )
    lines.append("")
    return lines


def _transparencia_linhas(result: Dict[str, Any], inp: Any) -> List[str]:
    t = premissas.bloco(result, inp)
    return ["", "== PREMISSAS DO MODELO E MÉTODO ==",
            "Valores que o cálculo usou sem campo na tela ou sem terem sido informados. O padrão do sistema é o do "
            "charque. Confira cada um antes do protocolo.",
            "Premissa | Valor usado | De onde veio e onde se muda",
            *(f"{p['nome']} | {p['valor']} | {p['origem']}; {p['onde_mudar']}" for p in t["premissas"]), "",
            *(f"- {n}" for n in t["metodo"]), ""]


def _transparencia_html(result: Dict[str, Any], inp: Any) -> str:
    t = premissas.bloco(result, inp)
    return (
        _narrativa("Valores que o cálculo usou sem campo na tela ou sem terem sido informados. O padrão do sistema é "
                   "o do charque. Confira cada um antes do protocolo.")
        + _table(["Premissa", "Valor usado", "De onde veio e onde se muda"],
                 [[p["nome"], p["valor"], f"{p['origem']}; {p['onde_mudar']}"] for p in t["premissas"]])
        + "".join(_narrativa(_esc(n)) for n in t["metodo"])
    )


def _pdf_lines(result: Dict[str, Any], inp: Any, definitivo: bool) -> List[str]:
    ind = result.get("indicadores_viabilidade", {})
    enq = result.get("enquadramento_e_financiadores", {})
    lines: List[str] = []
    # UX-8: capa "como usar no banco" abre o PDF (listada no sumário do
    # definitivo como primeira seção; na Carta é a folha de orientação).
    lines.append("== COMO USAR ESTE DOCUMENTO NO BANCO ==")
    lines += guia_banco.guia_banco_linhas(
        guia_banco.build_guia_banco(
            result, inp, "Projeto Definitivo" if definitivo else "Carta Consulta"
        )
    )
    lines.append("")
    lines.append("== IDENTIFICAÇÃO ==")
    lines.append(f"Razão social: {inp.razao_social}")
    lines.append(f"Município/UF: {inp.municipio}/{inp.uf} | Setor: {_SETOR_LABEL.get(inp.setor, inp.setor)}")
    lines.append(f"Produto: {inp.produto_principal} | Subproduto: {inp.subproduto_nome}")
    lines.append(f"CNPJ/CPF: {inp.cnpj_ou_cpf or '-'}")
    lines.append(f"Vetor estratégico: {inp.vetor_tocantins_2045_code}")
    lines.append(f"Regime tributário: {regimes.declaracao(result, inp)}")
    _meta = _metadados_documento(result, inp, "definitivo" if definitivo else "carta_consulta")
    lines.append(f"Run ID: {_meta['run_id']}")
    lines.append(f"SHA-256 (entradas + KPIs): {_meta['sha256']}")
    lines.append(f"Versão do motor: {_meta['engine_version']}")
    _seed = _alerta_seed_template(inp, result)
    if _seed:
        lines.append(_seed)
    est_soc = result.get("estrutura_societaria")
    if not isinstance(est_soc, dict):
        est_soc = participantes_societario.avaliar_estrutura_societaria(inp, result)
    if est_soc.get("ativo"):
        cap_soc = est_soc.get("capital_social") or {}
        grp = est_soc.get("grupo_economico") or {}
        lines.append("")
        lines.append("== CAPITAL SOCIAL, PARTICIPANTES E GRUPO ECONÔMICO ==")
        if cap_soc.get("informado"):
            lines.append(
                f"Capital Social — Autorizado: R$ {_num(cap_soc.get('autorizado_rs'))} | "
                f"Subscrito: R$ {_num(cap_soc.get('subscrito_rs'))} | "
                f"Integralizado: R$ {_num(cap_soc.get('integralizado_rs'))}"
            )
        for p in (est_soc.get("participantes") or []):
            lines.append(
                f"- [{p.get('papel')}] {p.get('nome')} ({p.get('cpf_cnpj') or '-'}) | "
                f"Part: {p.get('participacao_pct') if p.get('participacao_pct') is not None else '-'}% | "
                f"EC: {p.get('estado_civil') or '-'} | "
                f"Outorga conjugal: {p.get('outorga_conjugal_obtida')}"
            )
        for eg in (grp.get("empresas") or []):
            lines.append(
                f"- [Grupo >=10%/Ingerência] {eg.get('razao_social')} ({eg.get('cnpj') or '-'}) | "
                f"Part: {eg.get('pct_participacao')}% | Ingerência: {eg.get('ingerencia')} | "
                f"ROB: R$ {_num(eg.get('rob_anual_rs'))}"
            )
        for bloq in (est_soc.get("bloqueios") or []):
            lines.append(f"  [BLOQUEIO SOCIETÁRIO] {bloq}")
    lines.append("")
    lines.append("== USOS E FONTES ==")
    uf = result.get("usos_e_fontes", {})
    for label, key in [
        ("Usos totais", "usos_total_rs"),
        ("Financiamento de fomento", "financiamento_fomento_rs"),
        ("Recursos de terceiros (giro)", "recursos_terceiros_giro_rs"),
        ("Recursos próprios (aporte)", "recursos_proprios_rs"),
        ("Fontes totais", "fontes_total_rs"),
    ]:
        lines.append(f"{label}: R$ {_num(uf.get(key))}")
    split = result.get("usos_fontes_split_realizado") or {}
    if split:
        lines.append(
            f"Usos: realizado R$ {_num(split.get('usos_realizado_rs'))} | "
            f"a realizar R$ {_num(split.get('usos_a_realizar_rs'))}"
        )
        lines.append(
            f"Fontes: realizado R$ {_num(split.get('fontes_realizado_rs'))} | "
            f"a realizar R$ {_num(split.get('fontes_a_realizar_rs'))}"
        )
    lines.append("")
    lines.append("== QUADRO DE FINANCIAMENTO ==")
    resumo = result.get("resumo_investimento", {})
    for label, key in [
        ("Investimento fixo total", "inv_fixo_total_rs"),
        ("Investimento total do empreendimento", "inv_total_empreendimento_rs"),
        ("Financiamento de fomento", "financiamento_fomento_rs"),
        ("Itens financiáveis a realizar (fixo a realizar + projeto + giro associado)", "carta_consulta_total_rs"),
    ]:
        lines.append(f"{label}: R$ {_num(resumo.get(key))}")
    if split:
        lines.append(f"Usos a realizar (total do empreendimento): R$ {_num(split.get('usos_a_realizar_rs'))}")
    lines.append(
        f"Fomento financia {inp.pct_financiamento_fomento * 100:.0f}% dos itens financiáveis; "
        f"participação própria de {100.0 - inp.pct_financiamento_fomento * 100:.0f}%. "
        f"No 1º ano não há necessidade de inversões próprias em giro na empresa "
        f"(giro associado até {inp.pct_capital_giro_associado * 100:.0f}% dos itens fixos financiados)."
    )
    lines.append("")
    lines.append("== ENQUADRAMENTO E LINHAS DE FOMENTO ==")
    lines.append(
        f"O empreendimento enquadra-se como {enq.get('enquadramento_societario_tributario')}, "
        f"sendo competente para o financiamento o {enq.get('fundo_constitucional_competente')}, "
        f"operado pela {enq.get('instituicao_gestora_regional')}."
    )
    lines.append(f"Porte: {enq.get('enquadramento_societario_tributario')}")
    lines.append(f"Fundo constitucional: {enq.get('fundo_constitucional_competente')}")
    lines.append(f"Instituição gestora: {enq.get('instituicao_gestora_regional')}")
    lines.append(f"Classificação BNDES: {enq.get('classificacao_bndes')}")
    for linha in enq.get("linhas_elegiveis", []) or []:
        lines.append(
            f"- {linha.get('linha')} | teto {_num(linha.get('teto_financiavel_pct'))}% | "
            f"{linha.get('amparo_legal')}"
        )
    if enq.get("alerta_jurisdicao_planilha"):
        lines.append(f"Alerta: {enq.get('alerta_jurisdicao_planilha')}")
    lines.append("")
    lines += _oportunidades_linhas_texto(inp)
    lines.append("== INDICADORES DE VIABILIDADE (KPIs) ==")
    lines.append(f"VPL Líquido ({premissas.tma_usada_pct(result, inp)} a.a.): R$ {_num(ind.get('vpl_liquido_12aa_rs'))}")
    tir_txt = (
        f"{_num(ind.get('tir_interna_6_anos_pct'))}%"
        if isinstance(ind.get("tir_interna_6_anos_pct"), (int, float))
        else "indefinida"
    )
    lines.append(f"TIR (6 anos): {tir_txt}")
    if isinstance(ind.get("tir_modificada_6_anos_pct"), (int, float)):
        lines.append(
            f"TIRM (MIRR — taxa de financiamento e reinvestimento = TMA): "
            f"{_num(ind.get('tir_modificada_6_anos_pct'))}%"
        )
    payback_txt = (
        f"{_num(ind.get('payback_descontado_anos'))} anos"
        if isinstance(ind.get("payback_descontado_anos"), (int, float))
        else "não alcançado no horizonte"
    )
    lines.append(f"Payback descontado: {payback_txt}")
    for alerta in ind.get("alertas_viabilidade") or []:
        lines.append(f"Alerta: {alerta}")
    lines.append(f"VP dos fluxos descontados: R$ {_num(ind.get('vp_fluxos_descontados_rs'))}")
    lines.append(
        f"O valor atual do fluxo de caixa descontado, a {premissas.tma_usada_pct(result, inp)} a.a., "
        f"apresenta diferença de R$ {_num(ind.get('vpl_liquido_12aa_rs'))} para os investimentos do projeto."
    )
    lines += _transparencia_linhas(result, inp)
    if definitivo:
        chk = checklist_documental.aplicar_checklist(
            {"programa_fomento": getattr(inp, "programa_fomento", "") or ""},
            enq,
        )
        if chk.get("checklist"):
            lines.append("")
            lines.append("== DOCUMENTAÇÃO OBRIGATÓRIA PARA PROTOCOLO ==")
            lines.append(
                f"Fases que bloqueiam o protocolo: "
                f"{', '.join(chk['fases_que_bloqueiam_protocolo'])} | "
                f"total de documentos: {chk['total_documentos']} "
                f"({chk['total_bloqueantes_protocolo']} bloqueantes)."
            )
            for bloco in chk["checklist"]:
                lines.append(f"{bloco['nome']} - gestor: {bloco['gestor']}")
                for d in bloco["documentos"]:
                    marca = " (BLOQUEIA PROTOCOLO)" if d.get("bloqueia_protocolo") else ""
                    lines.append(
                        f"- [{_FASE_LABEL.get(d['fase'], d['fase'])}] {d['doc']} | obrigatório: "
                        f"{'Sim' if d['obrigatorio'] else 'Condicional'}{marca} | "
                        f"{d['orgao_emissor']} | {d['base_legal']}"
                    )
        lines.append("")
        lines.append("== PROJEÇÃO ANUAL ==")
        proj = result.get("projecao_anual", {})
        n_years = max((len(v) for v in proj.values() if isinstance(v, list)), default=0)
        lines.append("Ano | " + " | ".join(str(t + 1) for t in range(n_years)))
        for key, label in _PROJECTION_ROWS:
            valores = proj.get(key, []) or []
            lines.append(
                f"{label} | " + " | ".join(
                    f"{(_equilibrio(v) if key in ('peo_rs', 'pef_rs') else _num(v)):>12}" for v in valores)
            )
        emb = result.get("embalagem_detalhada") or {}
        if any(emb.get(k) for k in ("saco_vacuo_30kg_rs", "saco_1kg_rs", "caixa_papelao_rs", "custo_total_rs")):
            lines.append("")
            lines.append("== MEMÓRIA DE EMBALAGEM ==")
            lines.append("Custo anual dos materiais de acondicionamento (componente do CPV).")
            lines.append("Ano | " + " | ".join(str(t + 1) for t in range(n_years)))
            for key, label in [
                ("saco_vacuo_30kg_rs", "Saco vácuo 30kg"),
                ("saco_1kg_rs", "Saco 1kg"),
                ("caixa_papelao_rs", "Caixa papelão"),
                ("custo_total_rs", "Custo total emb."),
            ]:
                if emb.get(key):
                    lines.append(
                        f"{label} | " + " | ".join(f"{_num(v):>12}" for v in (emb.get(key) or []))
                    )
        dre = _dre_completa(result)
        if dre:
            lines.append("")
            lines.append("== DRE - DEMONSTRATIVO DO RESULTADO ==")
            lines.append("Ano | " + " | ".join(str(t + 1) for t in range(n_years)))
            for key, label in [*_DRE_ROWS, ("", _TITULO_CONFERENCIA), *_DRE_CONFERENCIA]:
                if not key:
                    lines.append(f"{label} | " + " | ".join([""] * n_years))
                    continue
                lines.append(
                    f"{label} | " + " | ".join(f"{_num(v):>12}" for v in (dre.get(key) or []))
                )
        fc = result.get("fluxo_caixa_detalhado") or {}
        if fc:
            lines.append("")
            lines.append("== FLUXO DE CAIXA DO PROJETO ==")
            lines.append("Ano | " + " | ".join(str(t + 1) for t in range(n_years)))
            for label, valores in _linhas_do_fluxo(fc):
                lines.append(f"{label} | " + " | ".join(f"{_num(v):>12}" for v in valores))
        _csll = _alerta_csll_zero(result)
        if _csll:
            lines.append(_csll)
        ncg = result.get("capital_giro_detalhado", {})
        if ncg:
            lines.append("")
            lines.append("== CAPITAL DE GIRO - COMPOSIÇÃO (NCG/FLEURIET) ==")
            lines.append(
                f"Memória (Fleuriet): caixa mínimo {inp.prazo_caixa_minimo_dias:.0f} dias; "
                f"vendas a prazo {inp.pct_vendas_a_prazo * 100:.0f}% x PM {inp.prazo_medio_vendas_dias:.0f} dias; "
                f"estoques MP {inp.prazo_estoque_mp_dias:.0f}d, MS {inp.prazo_estoque_ms_dias:.0f}d, "
                f"PA {inp.prazo_estoque_pa_dias:.0f}d; fornecedores {inp.prazo_fornecedores_dias:.0f}d."
            )
            lines.append("Ano | " + " | ".join(str(t + 1) for t in range(n_years)))
            for label, valores in _linhas_do_giro(ncg):
                lines.append(f"{label} | " + " | ".join(f"{_num(v):>12}" for v in valores))
        crono = result.get("cronograma_divida") or []
        if crono:
            lines.append("")
            lines.append("== CRONOGRAMA ANUAL DA DÍVIDA ==")
            lines.append("Ano | Saldo inicial | Amortização | Juros | Serviço da dívida | Saldo final")
            for x in crono:
                lines.append(f"{x.get('ano')} | " + " | ".join(_num(x.get(k)) for k in (
                    "saldo_devedor_inicial_rs", "amortizacao_principal_rs", "juros_fno_rs",
                    "servico_total_divida_rs", "saldo_devedor_final_rs")))
        cm = result.get("cronograma_mensal_divida") or []
        if cm:
            lines.append("")
            lines.append("== DEMONSTRATIVO MENSAL DA DÍVIDA (FASES) ==")
            # Prazos e número de desembolsos saem do próprio cronograma.
            fases: Dict[str, Dict[str, float]] = {}
            for x in cm:
                f = fases.setdefault(x["fase"], {"desembolso": 0.0, "parcelas": 0, "juros": 0.0,
                                                 "amortizacao": 0.0, "ini": x["mes"], "fim": x["mes"]})
                f["desembolso"] += x["desembolso_rs"]
                f["parcelas"] += x["desembolso_rs"] > 0
                f["juros"] += x["juros_rs"]
                f["amortizacao"] += x["amortizacao_rs"]
                f["fim"] = x["mes"]
            _fecha_centavos(fases)
            rotulo = {"implantacao": "Implantação", "carencia": "Carência",
                      "amortizacao_giro": "Amortização do giro", "amortizacao_fixo": "Amortização do fixo"}
            lines.append("Fase: | Meses | Desembolsos | Juros | Amortizações")
            for k, v in fases.items():
                duracao = v["fim"] - v["ini"] + 1
                detalhe = (f"{v['parcelas']} desembolso{'s' if v['parcelas'] != 1 else ''}" if v["parcelas"]
                           else f"{duracao} {'meses' if duracao != 1 else 'mês'}")
                lines.append(f"{rotulo.get(k, k)} ({detalhe}) | {v['ini']} a {v['fim']} | "
                             f"{_num(v['desembolso'])} | {_num(v['juros'])} | {_num(v['amortizacao'])}")
            nota = _nota_juros(result)
            if nota:
                lines.append(nota)
        sol = result.get("solvencia_bancaria") or {}
        if sol:
            lines.append("")
            lines.append("== SOLVÊNCIA BANCÁRIA (ICSD/DSCR) ==")
            series = [("ICSD", sol.get("icsd_ano_a_ano") or []), ("CFADS (R$)", sol.get("cfads_rs") or []),
                      ("ICSD-CFADS (DSCR)", sol.get("icsd_cfads_ano_a_ano") or [])]
            lines.append("Ano | " + " | ".join(str(t + 1) for t in range(max(len(v) for _, v in series))))
            for label, valores in series:
                lines.append(f"{label} | " + " | ".join(_num(v) if isinstance(v, (int, float)) else "-" for v in valores))
            lines.append(f"Média ICSD: {_num(sol.get('media_icsd'))}")
            lines.append(f"Média ICSD-CFADS (DSCR): {_num(sol.get('media_icsd_cfads'))}")
            pol = sol.get("politica") or {}
            if pol:
                anos_abaixo = pol.get("anos_abaixo_do_piso") or []
                ver_pol = pol.get("aprovado_politica_interna", pol.get("aprovado"))
                lines.append(
                    f"Política de crédito interna: piso DSCR {_num(pol.get('piso_dscr'))} | "
                    f"mínimo observado {_num(pol.get('dscr_minimo_observado'))} | "
                    f"anos abaixo do piso: {', '.join(str(a) for a in anos_abaixo) if anos_abaixo else 'nenhum'} | "
                    f"{'aprovado' if ver_pol else 'em análise'} na política interna"
                )
            lines.append(f"Margem EBIT média: {_num(sol.get('margem_ebitda_media_pct'))}% | "
                         f"Margem líquida média: {_num(sol.get('margem_liquida_media_pct'))}%")
            lines.append(f"Resíduo Usos = Fontes: R$ {_num(sol.get('invariante_usos_fontes_residuo_rs'))}")
            if sol.get("parecer_solvencia_comite"):
                lines.append(f"Parecer do comitê: {_decimais_br(sol.get('parecer_solvencia_comite'))}")
            if isinstance(sol.get("comprometimento_disponibilidade_bruta_pct"), (int, float)):
                lines.append(
                    f"Comprometimento BASA: {_num(sol.get('comprometimento_disponibilidade_bruta_pct'))}% "
                    f"(teto <= {_num(sol.get('comprometimento_basa_teto_pct', 70.0))}% / "
                    f"DSCR >= {_num(sol.get('dscr_minimo_basa_equivalente', 1.43))}x) | "
                    f"Veredito: {sol.get('comprometimento_basa_veredito', '-')}"
                )
                if "aprovado" in pol and "aprovado_checkup_basa" in pol:
                    lines.append(
                        f"Veredito consolidado (política interna + Check_up BASA): "
                        f"{_veredito_consolidado(result, pol)}"
                    )
        lines.append("")
        lines.append("== PONTOS DE EQUILÍBRIO E RETORNO ==")
        lines.append("PEO = custos fixos / margem de contribuição; PEF acresce a amortização da dívida.")
        lines.append("TIR mensura o retorno sem custo de oportunidade (VPL = 0); TIR descontada usa a TMA.")
        lines.append(f"PEO kg/mês (últ. ano): {_equilibrio((ind.get('peo_equivalente_kg_mes') or [None])[-1] if ind.get('peo_equivalente_kg_mes') else None)}")
        lines.append(f"PEF kg/mês (últ. ano): {_equilibrio((ind.get('pef_equivalente_kg_mes') or [None])[-1] if ind.get('pef_equivalente_kg_mes') else None)}")
        lines.append(f"TIR do projeto (FCFF, desalavancada): {_tir_pct(ind.get('tir_projeto_fcff_pct'))}")
        lines.append(f"TIR do acionista (FCFE, alavancada): {_tir_pct(ind.get('tir_acionista_fcfe_pct'))}")
        tirs = ind.get("tir_por_horizonte", []) or []
        if tirs:
            lines.append("TIR por horizonte: | Período | Anual | Mensal | Descontada período | Descontada anual | Descontada mensal")
            for t in tirs:
                lines.append(f"{t['horizonte_anos']} anos | " + " | ".join(_tir_pct(t.get(k)) for k in (
                    "tir_periodo_pct", "tir_anual_pct", "tir_mensal_pct", "tir_descontada_periodo_pct",
                    "tir_descontada_anual_pct", "tir_descontada_mensal_pct")))
        art = result.get("analise_regime_tributario") or {}
        if art:
            lines.append("")
            lines.append("== ANÁLISE DE REGIMES TRIBUTÁRIOS (CONSULTIVO) ==")
            lines.append("Ano | " + " | ".join(str(t + 1) for t in range(n_years)))
            for key, label in [
                ("irpj_csll_efetivo_rs", "IRPJ+CSLL efetivo"),
                ("carga_ir_csll_referencia_legado_rs", "Ref. planilha legada"),
                ("irpj_csll_lucro_real_rs", "Lucro Real"),
                ("irpj_csll_lucro_presumido_rs", "Lucro Presumido"),
                ("das_simples_anexo_ii_rs", "DAS Simples Anexo II"),
            ]:
                lines.append(
                    f"{label} | " + " | ".join(f"{_num(v):>12}" for v in (art.get(key) or []))
                )
            lines.append(
                f"Alíquota Simples % | " + " | ".join(
                    f"{_num(v):>12}" for v in (art.get("simples_anexo_ii_aliquota_efetiva_pct") or [])
                )
            )
            icms = art.get("icms_detalhado") or {}
            if icms:
                lines.append(f"Apuração ICMS (convenção {icms.get('convencao')}):")
                lines.append("Ano | " + " | ".join(str(t + 1) for t in range(len(icms.get("debito_vendas_rs") or []))))
                for key, label in [
                    ("debito_vendas_rs", "Débito vendas"),
                    ("credito_entradas_rs", "(-) Cred. entradas"),
                    ("credito_ciap_rs", "(-) Cred. CIAP"),
                    ("recolher_rs", "ICMS a recolher"),
                    ("saldo_credor_rs", "Saldo credor"),
                ]:
                    lines.append(
                        f"{label} | " + " | ".join(f"{_num(v):>12}" for v in (icms.get(key) or []))
                    )
            st = result.get("icms_st") or {}
            if st:
                lines.append("ICMS Substituição Tributária (consultivo):")
                lines.append(
                    f"  Vendas interestaduais {_num((st.get('pct_vendas_interestaduais') or 0.0) * 100)}% da ROB | "
                    f"MVA {_num((st.get('mva_utilizada') or 0.0) * 100)}% | "
                    f"aliq. interna destino {_num((st.get('aliquota_icms_interna_destino_efetiva') or 0.0) * 100)}% | "
                    f"aliq. interestadual {_num((st.get('aliquota_icms_interestadual') or 0.0) * 100)}%"
                )
                for key, label in [
                    ("rob_interestadual_rs", "ROB interestadual"),
                    ("base_st_rs", "Base ST (PVPA)"),
                    ("icms_proprio_interestadual_rs", "(-) ICMS próprio"),
                    ("icms_st_devido_rs", "ICMS-ST devido"),
                    ("icms_st_a_recolher_rs", "(=) ST a recolher"),
                ]:
                    lines.append(
                        f"{label} | " + " | ".join(f"{_num(v):>12}" for v in (st.get(key) or []))
                    )
                if st.get("observacao"):
                    lines.append(f"  Obs.: {st.get('observacao')}")
        rt = result.get("reforma_tributaria_consumo") or {}
        if rt:
            lines.append("")
            lines.append("== REFORMA TRIBUTÁRIA DO CONSUMO (IVA DUAL) ==")
            if rt.get("base_legal"):
                lines.append(f"Base legal: {rt.get('base_legal')}")
            lines.append(
                f"Cesta Básica Nacional: {'Sim' if rt.get('produto_cesta_basica_nacional') else 'Não'} | "
                f"{rt.get('regra_cesta_basica')}"
            )
            lines.append(
                f"Carga consumo atual: {_num(rt.get('carga_consumo_atual_pct_rob'))}% da ROB | "
                f"IVA dual estimado: {_num(rt.get('carga_iva_dual_estimada_pct'))}% | "
                f"impacto na dedução: {_num(rt.get('impacto_estimado_na_deducao_pct'))} p.p."
            )
            status = rt.get("aliquota_referencia_status") or {}
            lines.append(
                f"Alíquota de referência: trava legal {_num(status.get('trava_legal_pct'))}% | "
                f"{status.get('estimativas_recentes_pct')}"
            )
            for c in rt.get("cronograma_transicao") or []:
                lines.append(
                    f"- {c.get('periodo')}: CBS {c.get('cbs')} | IBS {c.get('ibs')} | ICMS/ISS {c.get('icms_iss')}"
                )
            fonte = rt.get("rtc_fonte") or {}
            if fonte:
                portaria = fonte.get("portaria") or {}
                lines.append("")
                lines.append(
                    f"Lastro oficial ({portaria.get('titulo', 'Portaria Cotec n. 342/2026')} — "
                    f"{portaria.get('publicacao_dou', '')}):"
                )
                for c in fonte.get("componentes") or []:
                    escopo = "em escopo" if c.get("em_escopo") else "fora de escopo"
                    lines.append(
                        f"- {c.get('nome')} v{c.get('versao')} ({escopo}) | repo {c.get('repositorio')} | "
                        f"commit SHA-1 {c.get('sha1_commit')}"
                    )
                    lines.append(f"  SHA-512 do pacote {c.get('pacote_zip')}: {c.get('sha512_zip')}")
                if fonte.get("ncm_produto"):
                    lines.append(
                        f"NCM do produto principal: {fonte.get('ncm_produto')} — "
                        f"{fonte.get('ncm_produto_observacao')}"
                    )
                elif fonte.get("ncm_produto_observacao"):
                    lines.append(str(fonte.get("ncm_produto_observacao")))
        est = result.get("analise_estresse") or {}
        if est:
            lines.append("")
            lines.append("== ANÁLISE DE ESTRESSE (CENÁRIOS ADVERSOS) ==")
            rotulo_est = {
                "receita_-10pct": "Receita -10%",
                "capex_+15pct": "CAPEX +15%",
                "mp_+10pct": "Matéria-prima +10%",
                "rampup_atrasado": "Ramp-up atrasado (1 ano)",
            }
            for k, v in est.items():
                if isinstance(v, dict) and "erro" not in v:
                    lines.append(
                        f"- {rotulo_est.get(k, k)}: VPL R$ {_num(v.get('vpl_liquido_rs'))} | "
                        f"TIR {_tir_pct(v.get('tir_pct'))} | "
                        f"payback {_num(v['payback_descontado_anos']) + ' anos' if isinstance(v.get('payback_descontado_anos'), (int, float)) else 'não recupera'} | "
                        f"{'viavel' if v.get('viavel') else 'inviavel'}"
                    )
                else:
                    lines.append(f"- {rotulo_est.get(k, k)}: erro na simulação")
        capa = result.get("capa_documento", {})
        gar_est_pdf = despacho_agencia.avaliar_cobertura_garantias_bancarias(inp, result)
        fases_pdf = gar_est_pdf.get("garantias_por_fase") or {}
        cob_ini_pdf = gar_est_pdf.get("cobertura_inicial") or {}
        cob_fin_pdf = gar_est_pdf.get("cobertura_final") or {}
        em_ser_pdf = gar_est_pdf.get("responsabilidades_em_ser_basa") or {}
        piso_pdf = gar_est_pdf.get("piso_por_linha") or {}
        escada_pdf = gar_est_pdf.get("avaliacao_imoveis_escada") or {}
        if capa.get("garantias_oferecidas") or gar_est_pdf:
            lines.append("")
            lines.append("== GARANTIAS DO PROJETO ==")
            for g in (capa.get("garantias_oferecidas") or []):
                lines.append(f"- {g}")
            lines.append(
                f"Piso normativo ({piso_pdf.get('modalidade_linha', 'FNO')}): "
                f"{_num(cob_fin_pdf.get('piso_pct', 130.0))}% | "
                f"Dedução 1,3x em ser BASA: R$ {_num(em_ser_pdf.get('garantias_comprometidas_130pct_rs', 0.0))}"
            )
            lines.append(
                f"Fases: Preexistentes R$ {_num(fases_pdf.get('preexistentes_brutas_rs', 0.0))} "
                f"(líquidas R$ {_num(fases_pdf.get('preexistentes_liquidas_rs', 0.0))}) | "
                f"A adquirir R$ {_num(fases_pdf.get('a_adquirir_rs', 0.0))} | "
                f"Progressivas R$ {_num(fases_pdf.get('progressivas_rs', 0.0))}"
            )
            lines.append(
                f"Garantia Inicial (sem obras): R$ {_num(cob_ini_pdf.get('valor_liquido_rs', 0.0))} "
                f"({_num(cob_ini_pdf.get('indice_pct', 0.0))}%) -> {cob_ini_pdf.get('veredito_checkup', '-')}"
            )
            lines.append(
                f"Garantia Final (com progressivas): R$ {_num(cob_fin_pdf.get('valor_liquido_rs', 0.0))} "
                f"({_num(cob_fin_pdf.get('indice_pct', 0.0))}%) -> {cob_fin_pdf.get('veredito_checkup', '-')}"
            )
            lines.append(
                f"Escada Avaliação Imóveis: {escada_pdf.get('exigencia_maxima', 'NAO_APLICAVEL')} "
                f"(maior imóvel R$ {_num(escada_pdf.get('maior_valor_imovel_rs', 0.0))} | "
                "ROV <= 500k rural | Laudo NBR 14653 > 500k | Validação BASA > 1M)"
            )
        det_capex = result.get("detalhamento_capex", {})
        if det_capex.get("itens"):
            lines.append("")
            lines.append("== ORÇAMENTO DISCRIMINADO DE INVESTIMENTOS ==")
            for it in det_capex["itens"]:
                tot = float(it.get("quantidade", 0) or 0) * float(it.get("valor_unitario", 0) or 0)
                lines.append(
                    f"- [{it.get('categoria')}] {it.get('descricao')} | "
                    f"{_num(it.get('quantidade'))} x R$ {_num(it.get('valor_unitario'))} = R$ {_num(tot)}"
                )
        lines.append("")
        lines.append("== AUDITORIA DO GRAFO ==")
        aud = result.get("auditoria_grafo", {})
        lines.append(f"Modo corrigido: {'Sim' if aud.get('modo_corrigido') else 'Não'}")
        lines.append(f"Regime tributário efetivo: {aud.get('regime_tributario_efetivo')}")
        lines.append(f"Regime de consumo efetivo: {aud.get('regime_consumo_efetivo')}")
        lines.append(f"TMA efetiva (a.a.): {_num(aud.get('tma_efetiva_aa'))}")
        lines.append(f"Nós calculados: {_inteiro(aud.get('nos_calculados'))}")
        lines.append(f"Arestas ativas: {_inteiro(aud.get('arestas_ativas'))}")
        trilha = result.get("trilha_auditoria") or []
        if trilha:
            lines.append("")
            lines.append("== TRILHA DE AUDITORIA ==")
            for passo in trilha:
                lines.append(f"- {passo}")
        ck = result.get("checkup_basa") or checkup_basa.build_checkup_basa(result, inp)
        if ck and ck.get("travas"):
            lines.append("")
            lines.append("== CHECK_UP BASA (12 TRAVAS OFICIAIS) ==")
            lines.append(
                f"Modalidade: {ck.get('modalidade')} | Teto comprometimento: <= {_num(ck.get('teto_comprometimento_pct'))}% "
                f"(DSCR >= {_num(ck.get('dscr_minimo_basa_equivalente'))}x) | Status geral: {ck.get('status_geral')}"
            )
            for tr in ck["travas"]:
                lines.append(
                    f"{tr.get('numero'):02d}. {tr.get('indicador')}: {tr.get('valor_formatado')} "
                    f"[{_decimais_br(tr.get('criterio_oficial'))}] -> {tr.get('veredito')}"
                )
        scr = result.get("endividamento_scr")
        if not isinstance(scr, dict):
            scr = endividamento_scr.avaliar_endividamento_scr(
                getattr(inp, "dividas_existentes_scr", None),
                getattr(inp, "restritivos", None),
                scr_data_base=getattr(inp, "scr_data_base", None),
                autorizacao_scr_assinada=getattr(inp, "autorizacao_scr_assinada", None),
                data_protocolo_ref=getattr(inp, "data_documento", None) or None,
                deduzir_divida_previa_cfads=bool(getattr(inp, "deduzir_divida_previa_cfads", True)),
            )
        scr_res = scr.get("resumo") or {}
        scr_rest = scr.get("restritivos") or {}
        lines.append("")
        lines.append("== QUADRO DE ENDIVIDAMENTO SCR E RESTRITIVOS ==")
        lines.append(
            f"Data-base SCR: {scr.get('scr_data_base') or '-'} | "
            f"Contratos: {scr_res.get('qtd_contratos', 0)} (BASA: {scr_res.get('qtd_contratos_basa', 0)}) | "
            f"Saldo Devedor Total: R$ {_num(scr_res.get('saldo_devedor_total_rs'))} | "
            f"Vencido+Prejuízo: R$ {_num(scr_res.get('soma_vencido_prejuizo_rs'))} | "
            f"Dedução CFADS: {'ATIVA' if scr.get('deduzir_divida_previa_cfads') else 'INATIVA'}"
        )
        for d in (scr.get("dividas") or []):
            lines.append(
                f"  - {d.get('banco') or '-'} | Contrato {d.get('num_contrato') or '-'} | "
                f"Valor R$ {_num(d.get('valor_contratado_rs'))} | Taxa {_num(d.get('taxa_juros'))}% | "
                f"Fin: {d.get('finalidade') or '-'} | Parc: {d.get('num_parcelas', 0)}x R$ {_num(d.get('valor_parcela_rs'))} | "
                f"Saldo R$ {_num(d.get('saldo_devedor_rs'))} | BASA: {'Sim' if d.get('basa_sn') else 'Não'} | "
                f"Venc: R$ {_num(d.get('vencido_rs'))} | Prej: R$ {_num(d.get('prejuizo_rs'))}"
            )
        lines.append(
            f"Restritivos (consulta {scr_rest.get('data_consulta') or '-'} vs protocolo {scr_rest.get('data_protocolo') or '-'}): "
            f"Rating BASA={scr_rest.get('rating_risco_basa') or '-'} | "
            f"SCR_SN={scr_rest.get('scr_sn', 'Não')} | "
            f"Status={'BLOQUEADO' if scr_rest.get('bloqueado_protocolo') else 'APTO'}"
        )
        for mot in (scr_rest.get("motivos_bloqueio") or []):
            lines.append(f"  [BLOQUEIO] {mot}")

        socio_pkt = socioambiental.build_pre_check_socioambiental(_socioambiental_payload_from_inp(inp))
        conf_2026 = socio_pkt.get("conformidade_basa_2026") or {}
        proto_2026 = conf_2026.get("protocolo_basa_ambiental") or {}
        veg_2026 = conf_2026.get("vegetacao_densa") or {}
        car_2026 = conf_2026.get("car_detalhado") or {}
        lgpd_2026 = conf_2026.get("lgpd") or {}
        geo_2026 = conf_2026.get("geodesia_sirgas2000") or {}
        asg_2026 = conf_2026.get("formulario_asg") or {}
        lines.append("")
        lines.append("== CONFORMIDADE BASA AMBIENTAL, GEODÉSIA SIRGAS2000 E ASG ==")
        lines.append(
            f"Portal BASA Ambiental: {socioambiental.PORTAL_BASA_AMBIENTAL_URL} | "
            f"Validade: 90d | Limite PDF: <= 3 MB | Vegetação densa: <= 0,5 há"
        )
        if proto_2026.get("informado"):
            lines.append(
                f"Protocolo: {proto_2026.get('numero') or '-'} | Emissão: {proto_2026.get('data_emissao') or '-'} | "
                f"Vencido: {'SIM' if proto_2026.get('vencido') else 'NÃO'} | "
                f"Dias restantes: {proto_2026.get('dias_restantes') if proto_2026.get('dias_restantes') is not None else '-'}"
            )
        lines.append(
            f"Vegetação densa > 0,5 há: {'SIM (BLOQUEIO/CONTESTAÇÃO)' if veg_2026.get('acima_limite_05ha') else 'Não'} | "
            f"CAR dispensa/coletivo: {car_2026.get('dispensa_car_tipo') or car_2026.get('car_coletivo_tipo') or 'Regra geral'} | "
            f"LGPD 4 assinaturas: {lgpd_2026.get('assinantes_ok_qtd', 0)}/4"
        )
        if geo_2026.get("informado"):
            lines.append(
                f"Geodésia SIRGAS2000 (NP 440): {'CONFORME' if geo_2026.get('valido') else 'INVÁLIDO'} | "
                f"Glebas: {geo_2026.get('total_glebas', 0)} | Vértices: {geo_2026.get('total_vertices', 0)}"
            )
        if asg_2026.get("ativo"):
            lines.append(
                f"Formulário ASG (NP 415 - 7 pilares): Ativo | Aderência: {_dec(asg_2026.get('score_aderencia_pct', 0.0), 1)}%"
            )
        for bl in (conf_2026.get("bloqueios") or []):
            lines.append(f"  [BLOQUEIO] {bl}")

    # Memorial Tecnico — narrativa auditavel da camada de IA (tokens ligados ao DAG)
    try:
        import dataclasses
        from src import ai_flows
        bundle = ai_flows.compose_narrative_tokens(
            kind="definitivo" if definitivo else "carta_consulta"
        )
        polished = ai_flows.polish_narrative_llm(bundle)
        used = polished or bundle
        rendered = ai_flows.render_narrative(used, result, dataclasses.asdict(inp), regime=regimes.declaracao(result, inp))
        unbound_markers: List[Dict[str, Any]] = []
        if polished is not None:
            unbound_markers = verify_rendered_number_lineage(rendered)
            if unbound_markers:
                # segunda barreira: cifra sem linhagem → bundle determinístico
                used = bundle
                polished = None
                rendered = ai_flows.render_narrative(used, result, dataclasses.asdict(inp), regime=regimes.declaracao(result, inp))
        secoes = rendered.get("secoes_renderizadas") or []
        if secoes:
            lines.append("")
            lines.append("== MEMORIAL TÉCNICO (IA) ==")
            lines.append(
                "Texto de leitura bancária gerado pela camada de IA; cada cifra "
                "vinculada ao nó do grafo de cálculo de onde foi lida."
            )
            for s in secoes:
                lines.append("")
                lines.append(str(s.get("titulo", "")).upper())
                lines.append(str(s.get("texto", "")))
            bindings = rendered.get("bindings") or []
            leaks = getattr(used, "leaks", []) or []
            unres = rendered.get("unresolved") or []
            rodape = f"Auditoria: {len(bindings)} cifras ligadas ao cálculo real"
            if polished is not None:
                # UXF-10: mesmo rótulo neutro do HTML — sem ID interno do modelo
                rodape = "prosa polida pelo assistente de análise | " + rodape
            if leaks:
                rodape += f" | {len(leaks)} cifra(s) fora do grafo"
            if unbound_markers:
                rodape += (f" | polimento revertido — {len(unbound_markers)} "
                           "cifra(s) fora do grafo bloqueada(s)")
            if unres:
                rodape += f" | tokens não resolvidos: {', '.join(unres)}"
            lines.append("")
            lines.append(rodape)
    except Exception:
        pass
    return lines


class _DocPDF(FPDF):
    """PDF com identidade Cerrado: faixa terra no topo com filete dourado,
    rodapé com paginação em tom papel."""

    show_decorations = True

    def header(self) -> None:
        if not self.show_decorations or self.page_no() == 1:
            return
        self.set_fill_color(44, 29, 20)          # terra #2C1D14
        self.rect(0, 0, 210, 12, "F")
        self.set_fill_color(212, 155, 42)        # capim dourado #D49B2A
        self.rect(0, 12, 210, 1.2, "F")
        self.set_y(3)
        self.set_font("helvetica", "B", 8)
        self.set_text_color(212, 155, 42)
        self.cell(0, 6, _latin1("DESENVOLVE TO · TOCANTINS 2045"), align="L", new_x="LMARGIN", new_y="NEXT")
        self.set_text_color(35, 27, 21)
        self.set_y(18)

    def footer(self) -> None:
        if not self.show_decorations or self.page_no() == 1:
            return
        self.set_y(-13)
        self.set_draw_color(230, 222, 200)       # borda papel #E6DEC8
        self.line(15, self.get_y(), 195, self.get_y())
        self.set_font("helvetica", "", 8)
        self.set_text_color(111, 102, 84)        # muted #6f6654
        self.cell(0, 8, _latin1(f"Plataforma Desenvolve TO — Página {self.page_no()}"), align="C")
        self.set_text_color(35, 27, 21)


def _pdf_capa(pdf: FPDF, result: Dict[str, Any], inp: Any) -> None:
    """Pagina de capa do PDF definitivo: programa, empreendimento, instituicao
    destinataria e local+data (espelho da capa HTML)."""
    capa = result.get("capa_documento", {}) or {}
    programa = _programa_fomento_label(capa)
    instituicao = _instituicao_destinataria(result, capa)
    if instituicao == "Instituição Financeira":
        destino = "Projeto apresentado a Instituição Financeira"
    else:
        destino = f"Projeto apresentado ao {instituicao}"
    local = capa.get("local_documento") or f"{inp.municipio}/{inp.uf}"
    data = capa.get("data_documento") or datas.hoje().strftime("%d/%m/%Y")
    # Moldura dupla da capa (terra externa + dourado interno)
    pdf.set_draw_color(44, 29, 20)
    pdf.set_line_width(1.2)
    pdf.rect(12, 12, 186, 273)
    pdf.set_draw_color(212, 155, 42)
    pdf.set_line_width(0.4)
    pdf.rect(15, 15, 180, 267)
    # Faixa terra do programa de fomento + filete dourado
    pdf.set_fill_color(44, 29, 20)
    pdf.rect(15, 15, 180, 20, "F")
    pdf.set_fill_color(212, 155, 42)
    pdf.rect(15, 35, 180, 1.2, "F")
    pdf.set_y(19)
    pdf.set_font("helvetica", "B", 12)
    pdf.set_text_color(253, 248, 234)
    pdf.multi_cell(0, 7, _latin1(programa.upper()), align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(35, 27, 21)
    pdf.ln(52)
    pdf.set_font("helvetica", "B", 10)
    pdf.set_text_color(138, 92, 14)
    pdf.cell(0, 6, _latin1("P R O J E T O   D E F I N I T I V O"), align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(6)
    pdf.set_font("times", "B", 18)
    pdf.set_text_color(44, 29, 20)
    pdf.multi_cell(0, 9, _latin1(inp.razao_social), align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("helvetica", "", 11)
    pdf.set_text_color(92, 78, 66)
    pdf.multi_cell(
        0, 6, _latin1(f"{inp.produto_principal} - {inp.municipio}/{inp.uf}"),
        align="C", new_x="LMARGIN", new_y="NEXT",
    )
    pdf.ln(50)
    pdf.set_font("helvetica", "B", 11)
    pdf.set_text_color(27, 77, 79)
    pdf.multi_cell(0, 6, _latin1(destino), align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(35, 27, 21)
    pdf.set_font("helvetica", "", 11)
    pdf.multi_cell(0, 6, _latin1(f"{local}, {data}"), align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(16)
    pdf.set_font("helvetica", "", 8)
    pdf.set_text_color(111, 102, 84)
    pdf.multi_cell(0, 5, _latin1("Plataforma Desenvolve TO — Tocantins 2045"), align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(35, 27, 21)


def _pdf_sumario(pdf: FPDF, lines: List[str]) -> None:
    """Sumario simples do PDF: lista numerada dos blocos '== SECAO =='."""
    headers = [
        line.replace("==", "").strip()
        for line in lines
        if line.startswith("==")
    ]
    pdf.set_font("times", "B", 14)
    pdf.set_text_color(44, 29, 20)
    pdf.multi_cell(0, 8, _latin1("SUMÁRIO"), align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.set_draw_color(212, 155, 42)
    pdf.set_line_width(0.6)
    pdf.line(87, pdf.get_y() + 1, 123, pdf.get_y() + 1)
    pdf.ln(6)
    pdf.set_font("helvetica", "", 10)
    pdf.set_text_color(35, 27, 21)
    for num, header in enumerate(headers, start=1):
        pdf.set_font("helvetica", "B", 10)
        pdf.set_text_color(27, 77, 79)
        pdf.cell(10, 5, f"{num}.", new_x="RIGHT")
        pdf.set_font("helvetica", "", 10)
        pdf.set_text_color(35, 27, 21)
        pdf.multi_cell(0, 5, _latin1(f" {header}"), new_x="LMARGIN", new_y="NEXT")


def render_pdf(result: Dict[str, Any], inp: Any, definitivo: bool = False) -> bytes:
    """PDF do documento (texto corrido + tabelas em linhas), com identidade
    visual: faixa de topo, rodapé paginado e títulos de seção em barra verde."""
    pdf = _DocPDF()
    pdf.set_auto_page_break(True, margin=16)
    title = (
        "Projeto Definitivo - Análise de Viabilidade" if definitivo else "Carta Consulta - Projeto de Investimento"
    )
    lines = _pdf_lines(result, inp, definitivo)
    if definitivo:
        pdf.show_decorations = False
        pdf.add_page()
        _pdf_capa(pdf, result, inp)
        pdf.show_decorations = True
        pdf.add_page()
        _pdf_sumario(pdf, lines)
        pdf.add_page()
    else:
        pdf.show_decorations = False
        pdf.add_page()
        pdf.show_decorations = True
        # Bloco de título em banda terra + filete dourado (Carta Consulta não tem capa)
        pdf.set_fill_color(44, 29, 20)
        pdf.rect(0, 0, 210, 34, "F")
        pdf.set_fill_color(212, 155, 42)
        pdf.rect(0, 34, 210, 1.4, "F")
        pdf.set_y(8)
        pdf.set_font("helvetica", "B", 8)
        pdf.set_text_color(212, 155, 42)
        pdf.cell(0, 5, _latin1("DESENVOLVE TO · TOCANTINS 2045"), new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("times", "B", 15)
        pdf.set_text_color(253, 248, 234)
        pdf.multi_cell(0, 8, _latin1(f"{title} - {inp.razao_social}"), new_x="LMARGIN", new_y="NEXT")
        pdf.set_text_color(35, 27, 21)
        pdf.set_y(40)
    pdf.set_font("helvetica", "", 9)
    pdf.set_text_color(92, 78, 66)
    pdf.multi_cell(
        0, 5,
        _latin1(f"{inp.municipio}/{inp.uf} - {_SETOR_LABEL.get(inp.setor, inp.setor)} - Vetor {inp.vetor_tocantins_2045_code}"),
        new_x="LMARGIN", new_y="NEXT",
    )
    pdf.set_text_color(35, 27, 21)
    pdf.ln(3)
    tbl_buf: List[tuple] = []
    zebra = 0

    def _wrap_lines(text: str, width: float) -> List[str]:
        """Quebra por largura real da fonte — nunca truncar (P0)."""
        words = _latin1(str(text)).split()
        if not words:
            return [""]
        out, cur = [], words[0]
        for w in words[1:]:
            if pdf.get_string_width(cur + " " + w) <= width - 2:
                cur += " " + w
            else:
                out.append(cur); cur = w
        out.append(cur)
        return out

    def flush_table() -> None:
        nonlocal zebra
        if not tbl_buf:
            return
        ncols = max(1 + len(vals) for _, vals, _ in tbl_buf)
        lab_w = 52.0
        col_w = (180.0 - lab_w) / max(ncols - 1, 1)
        fs = 6.8 if ncols > 5 else 8.0

        def linha(ri: int, label: str, vals: List[str], is_hdr: bool) -> None:
            def fonte() -> None:
                if is_hdr:
                    pdf.set_fill_color(44, 29, 20)
                    pdf.set_text_color(246, 241, 226)
                    pdf.set_font("helvetica", "B", fs)
                else:
                    pdf.set_font("helvetica", "B" if _e_total(label) else "", fs)
                    pdf.set_fill_color(*(250, 247, 238) if ri % 2 else (255, 255, 255))
                    pdf.set_text_color(35, 27, 21)

            fonte()
            cells = [_wrap_lines(label, lab_w)] + [
                _wrap_lines(vals[ci] if ci < len(vals) else "", col_w)
                for ci in range(ncols - 1)
            ]
            row_h = max(len(c) for c in cells) * 3.6 + 1.2
            if pdf.will_page_break(row_h):
                pdf.add_page()
                if tbl_buf[0][2] and ri:  # a tabela continua: repete o cabeçalho
                    linha(0, *tbl_buf[0])
                fonte()
            y = pdf.get_y()
            pdf.rect(pdf.l_margin, y, 180, row_h, "F")
            x = pdf.l_margin
            for ci, cell_lines in enumerate(cells):
                w = lab_w if ci == 0 else col_w
                val = vals[ci - 1] if 0 < ci <= len(vals) else ""
                neg = ci > 0 and (val.strip().startswith("-") or val.strip().startswith("(-"))
                if neg:
                    pdf.set_text_color(201, 120, 59)
                for li, txt in enumerate(cell_lines):
                    pdf.set_xy(x + 1, y + 0.6 + li * 3.6)
                    pdf.cell(w - 2, 3.6, txt, align="L" if ci == 0 else "R")
                if neg:
                    pdf.set_text_color(35, 27, 21)
                x += w
            pdf.set_y(y + row_h)

        for ri, (label, vals, is_hdr) in enumerate(tbl_buf):
            linha(ri, label, vals, is_hdr)
        pdf.ln(1.5)
        tbl_buf.clear()
        zebra = 0

    def kv_row(label: str, value: str) -> None:
        nonlocal zebra
        pdf.set_font("helvetica", "B", 7.8)
        lab_lines = _wrap_lines(label, 88)
        pdf.set_font("helvetica", "", 8.2)
        val_lines = _wrap_lines(value, 86)
        row_h = max(len(lab_lines), len(val_lines)) * 3.8 + 1.2
        if pdf.will_page_break(row_h):
            pdf.add_page()
            zebra = 0
        y = pdf.get_y()
        pdf.set_fill_color(*(250, 247, 238) if zebra % 2 else (255, 255, 255))
        pdf.rect(pdf.l_margin, y, 180, row_h, "F")
        pdf.set_font("helvetica", "B", 7.8)
        pdf.set_text_color(27, 77, 79)
        for li, txt in enumerate(lab_lines):
            pdf.set_xy(pdf.l_margin + 1.5, y + 0.6 + li * 3.8)
            pdf.cell(86, 3.8, txt)
        pdf.set_font("helvetica", "", 8.2)
        pdf.set_text_color(35, 27, 21)
        for li, txt in enumerate(val_lines):
            pdf.set_xy(pdf.l_margin + 92, y + 0.6 + li * 3.8)
            pdf.cell(86, 3.8, txt, align="R")
        pdf.set_y(y + row_h)
        zebra += 1

    for line in lines:
        if " | " in line:
            segs = [s.strip() for s in line.split("|")]
            head = re.split(r"\s{2,}", segs[0], maxsplit=1)
            if len(head) > 1 and re.match(r"^[-(]?[\d.,]", head[1].strip()):
                label = head[0].strip()
                vals = [head[1].strip()] + segs[1:]
            else:
                label = segs[0]
                vals = segs[1:]
            vals = [re.sub(r"^\w{2,14}:\s*", "", v) for v in vals if v]
            cabecalho = label.rstrip().endswith(":") or label.strip() == "Ano"
            tbl_buf.append((label.lstrip("- ").strip().removesuffix(":"), vals, cabecalho))
            continue
        flush_table()
        if line.startswith("=="):
            if pdf.will_page_break(24):  # título não fica sozinho no fim da página
                pdf.add_page()
            pdf.ln(2)
            pdf.set_fill_color(27, 77, 79)
            pdf.set_text_color(253, 248, 234)
            pdf.set_font("helvetica", "B", 10.5)
            pdf.multi_cell(0, 7, _latin1(" " + line.replace("==", "").strip()), fill=True, new_x="LMARGIN", new_y="NEXT")
            pdf.set_fill_color(212, 155, 42)
            pdf.rect(pdf.l_margin, pdf.get_y(), 180, 0.8, "F")
            pdf.set_text_color(35, 27, 21)
            pdf.ln(2)
            zebra = 0
        elif not line.strip():
            pdf.ln(1.5)
            zebra = 0
        else:
            m = re.match(r"^-?\s*([^:|]{4,64}?):\s+(.{1,80})$", line)
            if m and re.match(r"^(R\$|[-(]?\d|[A-Z]{2,}|\S+%|[A-ZÀ-Ú][\w ./()%-]{0,60}$)", m.group(2).strip()):
                kv_row(m.group(1).strip(), m.group(2).strip())
            else:
                zebra = 0
                pdf.set_font("helvetica", "", 8.6)
                pdf.set_text_color(60, 50, 40)
                pdf.multi_cell(0, 4.6, _latin1(line), new_x="LMARGIN", new_y="NEXT", align="J")
                pdf.set_text_color(35, 27, 21)
    flush_table()
    if definitivo:
        _pdf_assinaturas(pdf, inp)
    return bytes(pdf.output())


def _pdf_assinaturas(pdf: FPDF, inp: Any) -> None:
    """Fecho bancario do PDF definitivo: declaracao, local/data e linhas de
    assinatura (espelho do bloco .assinaturas do HTML)."""
    data = datas.hoje().strftime("%d/%m/%Y")
    pdf.ln(8)
    pdf.set_fill_color(27, 77, 79)
    pdf.set_text_color(253, 248, 234)
    pdf.set_font("helvetica", "B", 10.5)
    pdf.multi_cell(0, 7, _latin1(" DECLARAÇÃO E ASSINATURAS"), fill=True, new_x="LMARGIN", new_y="NEXT")
    pdf.set_fill_color(212, 155, 42)
    pdf.rect(pdf.l_margin, pdf.get_y(), 180, 0.8, "F")
    pdf.set_text_color(35, 27, 21)
    pdf.ln(4)
    pdf.set_font("helvetica", "", 9)
    pdf.multi_cell(
        0, 5,
        _latin1(
            f"{inp.municipio}/{inp.uf}, {data} — Declaro(amos) que as informações prestadas "
            "neste projeto são verdadeiras e assumo(amos) o compromisso de utilizá-lo "
            "para os fins a que se destina."
        ),
        new_x="LMARGIN", new_y="NEXT",
    )
    pdf.ln(18)
    y0 = pdf.get_y()
    pdf.set_draw_color(35, 27, 21)
    pdf.line(30, y0, 95, y0)
    pdf.line(115, y0, 180, y0)
    pdf.set_y(y0 + 1)
    pdf.set_font("helvetica", "B", 8.5)
    pdf.set_xy(30, y0 + 1)
    pdf.cell(65, 5, _latin1(inp.razao_social), align="C")
    pdf.set_xy(115, y0 + 1)
    pdf.cell(65, 5, _latin1("Responsável Técnico"), align="C")
    pdf.set_y(y0 + 6)
    pdf.set_font("helvetica", "", 8)
    pdf.set_text_color(111, 102, 84)
    pdf.set_xy(30, y0 + 6)
    pdf.cell(65, 5, _latin1("Proponente / Representante Legal"), align="C")
    pdf.set_xy(115, y0 + 6)
    pdf.cell(65, 5, _latin1("Registro profissional nº ____________"), align="C")
    pdf.set_text_color(35, 27, 21)
    pdf.ln(10)
    pdf.set_font("helvetica", "", 7.5)
    pdf.set_text_color(111, 102, 84)
    pdf.multi_cell(
        0, 4,
        _latin1(
            "Documento gerado eletronicamente pela Plataforma Desenvolve TO (Tocantins 2045). "
            "Os valores decorrem de cálculo auditável a partir dos dados declarados pelo "
            "proponente, das premissas do modelo listadas neste documento e de fontes oficiais. Instrumento de apresentação e análise "
            "preliminar — não constitui aprovação de crédito nem garantia de contratação."
        ),
        new_x="LMARGIN", new_y="NEXT",
    )
    pdf.set_text_color(35, 27, 21)


def _efno_itens_financiaveis(result: Dict[str, Any], inp: Any) -> List[Dict[str, Any]]:
    """Aba 'Itens Financiáveis' do e-FNO: orçamento discriminado do CAPEX.

    Usa ``detalhamento_capex.itens`` quando o orçamento foi informado item a
    item (``fonte='itemizado'``); caso contrário, sintetiza linhas únicas a
    partir dos agregados não-zero (máquinas/obras/móveis/pré-operacionais),
    com ``fonte='agregado'``.
    """
    det = result.get("detalhamento_capex", {}) or {}
    out: List[Dict[str, Any]] = []
    for it in det.get("itens") or []:
        qtd = float(it.get("quantidade", 0) or 0)
        vu = float(it.get("valor_unitario", 0) or 0)
        out.append({
            "descricao": it.get("descricao", "Item de investimento"),
            "categoria": it.get("categoria", "outros"),
            "quantidade": qtd,
            "valor_unitario": vu,
            "valor_total": round(qtd * vu, 2),
            "fonte": "itemizado",
        })
    if out:
        return out
    agregados = [
        ("Máquinas e equipamentos", "maquinas_equipamentos", getattr(inp, "maquinas_equipamentos_total_rs", 0.0)),
        ("Obras civis", "obras_civis", getattr(inp, "obras_civis_total_rs", 0.0)),
        ("Móveis e utensílios", "moveis_utensilios", getattr(inp, "moveis_utensilios_total_rs", 0.0)),
        ("Veículo", "veiculo", getattr(inp, "veiculo_total_rs", 0.0)),
        ("Instalações", "instalacoes", getattr(inp, "instalacoes_total_rs", 0.0)),
        ("Montagem e engenharia", "montagem_engenharia", getattr(inp, "montagem_engenharia_total_rs", 0.0)),
        ("Ensaios operacionais", "ensaios_operacionais", getattr(inp, "ensaios_operacionais_total_rs", 0.0)),
        ("Treinamento", "treinamento", getattr(inp, "treinamento_total_rs", 0.0)),
    ]
    for rotulo, categoria, valor in agregados:
        v = float(valor or 0)
        if v > 0:
            out.append({
                "descricao": f"{rotulo} (agregado)",
                "categoria": categoria,
                "quantidade": 1,
                "valor_unitario": round(v, 2),
                "valor_total": round(v, 2),
                "fonte": "agregado",
            })
    return out


def _efno_quadro_emprego(result: Dict[str, Any]) -> Dict[str, Any]:
    """Aba 'Geração de Emprego' do e-FNO: cargos de ``detalhamento_pessoal.itens``
    mais os totais anuais MOD/MOI (sempre presentes, mesmo sem quadro itemizado)."""
    det = result.get("detalhamento_pessoal", {}) or {}
    itens = [
        {
            "funcao": p.get("funcao", ""),
            "quantidade": p.get("quantidade", 0),
            "salario_mensal": p.get("salario_mensal", 0.0),
            "tipo": p.get("tipo", "MOD"),
        }
        for p in det.get("itens") or []
    ]
    return {
        "itens": itens,
        "totais": {
            "mod_anual": det.get("folha_direta_anual_rs", 0.0),
            "moi_anual": det.get("folha_indireta_anual_rs", 0.0),
        },
    }


def _efno_condicoes_financiamento(result: Dict[str, Any], inp: Any) -> Dict[str, Any]:
    """Prazo/carência/parcelas exigidos pelo e-FNO (carência 12m, giro em 12
    parcelas, fixo em 48 — convenção do ``cronograma_mensal_divida``), a taxa
    mensal equivalente (1+i_a.a.)^(1/12)-1 e os juros capitalizados na fase de
    implantação."""
    cm = result.get("cronograma_mensal_divida") or []
    juros_impl = round(
        sum(float(x.get("juros_rs", 0.0) or 0.0) for x in cm if x.get("fase") == "implantacao"),
        2,
    )
    taxa_mensal_eq = (1.0 + float(inp.taxa_juros_anual_pos_carencia)) ** (1.0 / 12.0) - 1.0
    return {
        "carencia_meses": 12,
        "parcelas_giro_meses": 12,
        "parcelas_fixo_meses": 48,
        "prazo_total_meses": len(cm) or 72,
        "taxa_mensal_equivalente": round(taxa_mensal_eq, 6),
        "juros_implantacao_total_rs": juros_impl,
    }


def _efno_indicadores_bancarios(result: Dict[str, Any]) -> Dict[str, Any]:
    """DSCR/ICSD confrontado ao piso da política de crédito
    (``solvencia_bancaria.politica`` — série ICSD-CFADS, padrão-ouro)."""
    solv = result.get("solvencia_bancaria", {}) or {}
    politica = solv.get("politica", {}) or {}
    return {
        "dscr_medio": solv.get("media_icsd_cfads") or solv.get("media_icsd") or 0.0,
        "dscr_minimo_observado": politica.get("dscr_minimo_observado", 0.0),
        "piso_dscr_politica": politica.get("piso_dscr", 1.30),
        "aprovado_politica": bool(politica.get("aprovado", False)),
        "parecer_solvencia_comite": solv.get("parecer_solvencia_comite"),
    }


# Documento de exemplo do caso-base (planilha legada — Duty Charque). É um
# CNPJ matematicamente válido (passa no dígito verificador) mas pertence a
# terceiros — carregá-lo num payload e-FNO gera protocolo inválido no BASA.
# (UXF-9 — auditoria UX de produção v2, docs/vault/24.)
CNPJ_PLACEHOLDER_MODELO = "00000000000191"


class EFNOPendenciaCadastral(ValueError):
    """Payload e-FNO bloqueado: documento do proponente ausente/inválido.

    Carrega ``pendencias`` — lista legível dos motivos — para a API devolver
    um 422 estruturado e a UI exibir o aviso antes da confirmação expressa.
    """

    def __init__(self, pendencias: List[str]) -> None:
        self.pendencias = list(pendencias)
        super().__init__(" ".join(self.pendencias))


def efno_pendencias_documento(cnpj_ou_cpf: Any) -> List[str]:
    """Pendências do documento do proponente que invalidam o protocolo e-FNO.

    Lista vazia = documento apto a protocolo. Regras (espelhadas no front em
    ``_efnoPendenciasLocais``): ausente, placeholder do modelo, dígito
    verificador inválido (CNPJ 14 / CPF 11) ou comprimento incompatível.
    """
    digits = documento_fiscal.normalizar(cnpj_ou_cpf)
    if not digits:
        return [
            "CNPJ/CPF do proponente não informado — o portal e-FNO exige "
            "o documento real para abrir o protocolo."
        ]
    if digits == CNPJ_PLACEHOLDER_MODELO:
        return [
            "Documento é o CNPJ de exemplo do modelo de referência "
            "(00.000.000/0001-91), não o do proponente — substitua pelo "
            "CNPJ/CPF real da empresa."
        ]
    if len(digits) == 14 and not documento_fiscal.cnpj_valido(digits):
        return ["CNPJ com dígitos verificadores inválidos — confira o número informado."]
    if len(digits) == 11 and not documento_fiscal.cpf_valido(digits):
        return ["CPF com dígitos verificadores inválidos — confira o número informado."]
    if len(digits) not in (11, 14):
        return ["Documento incompleto — CPF tem 11 números, CNPJ tem 14 caracteres."]
    return []


def generate_fip_controper_participantes(
    result: Dict[str, Any],
    inp: Any,
) -> Dict[str, Any]:
    """Gera o bloco de participantes no contrato JSON oficial ``FIP_CONTROPER``
    (``titularPrincipal``, ``proprietarios[]``, ``demaisParticipantes[]``)."""
    est = (result or {}).get("estrutura_societaria")
    if isinstance(est, dict) and isinstance(est.get("fip_controper_participantes"), dict):
        bloco = dict(est["fip_controper_participantes"])
    else:
        bloco = participantes_societario.build_fip_controper_participantes(inp)
    bloco.pop("_titular_nome_referencia", None)
    return bloco


def generate_efno_payload(
    result: Dict[str, Any],
    inp: Any,
    *,
    confirmar_pendencia_cnpj: bool = False,
) -> Dict[str, Any]:
    """
    Gera o espelho estruturado para protocolo e preenchimento digital no
    portal e-FNO do Banco da Amazônia (BASA) (Milestone M14).

    Versão 2.0 — aditiva: inclui itens financiáveis discriminados, quadro de
    emprego, garantias, condições de financiamento (carência/parcelas/taxa
    mensal equivalente) e indicadores bancários de solvência (DSCR).

    Gate cadastral (UXF-9): com pendência no documento do proponente
    (ausente, placeholder do modelo ou dígito inválido) a geração exige
    ``confirmar_pendencia_cnpj=True`` — confirmação expressa — e o payload
    sai marcado em ``validacao_cadastral.apto_protocolo=False``. Sem
    confirmação, levanta ``EFNOPendenciaCadastral``.
    """
    pendencias_doc = efno_pendencias_documento(getattr(inp, "cnpj_ou_cpf", ""))
    if pendencias_doc and not confirmar_pendencia_cnpj:
        raise EFNOPendenciaCadastral(pendencias_doc)
    _doc_digits = documento_fiscal.normalizar(getattr(inp, "cnpj_ou_cpf", ""))
    _tipo_doc = (
        "nao_informado" if not _doc_digits
        else "CNPJ" if len(_doc_digits) == 14
        else "CPF" if len(_doc_digits) == 11
        else "incompleto"
    )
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
        # --- Blocos v2.0 (aditivos): abas e exigências do portal e-FNO ---
        "versao_payload": "2.0",
        "gerado_em": datetime.now(timezone.utc).isoformat(),
        "itens_financiaveis": _efno_itens_financiaveis(result, inp),
        "quadro_emprego": _efno_quadro_emprego(result),
        "garantias": list((result.get("capa_documento", {}) or {}).get("garantias_oferecidas") or []),
        "garantias_estruturadas_basa": despacho_agencia.avaliar_cobertura_garantias_bancarias(inp, result),
        "endividamento_scr": result.get("endividamento_scr") or endividamento_scr.avaliar_endividamento_scr(
            getattr(inp, "dividas_existentes_scr", None),
            getattr(inp, "restritivos", None),
            scr_data_base=getattr(inp, "scr_data_base", None),
            autorizacao_scr_assinada=getattr(inp, "autorizacao_scr_assinada", None),
            data_protocolo_ref=getattr(inp, "data_documento", None) or None,
            deduzir_divida_previa_cfads=bool(getattr(inp, "deduzir_divida_previa_cfads", True)),
        ),
        "estrutura_societaria": result.get("estrutura_societaria") or participantes_societario.avaliar_estrutura_societaria(inp, result),
        "fip_controper_participantes": generate_fip_controper_participantes(result, inp),
        "conformidade_socioambiental_basa": socioambiental.build_pre_check_socioambiental(_socioambiental_payload_from_inp(inp)),
        "condicoes_financiamento": _efno_condicoes_financiamento(result, inp),
        "indicadores_bancarios": _efno_indicadores_bancarios(result),
        "usos_fontes_split_realizado": result.get("usos_fontes_split_realizado", {}),
        "embalagem_detalhada": result.get("embalagem_detalhada", {}),
        "parecer_politica_regional": regional_policies.evaluate_regional_policy_benefits(inp, result),
        # Gate cadastral UXF-9 — sempre presente (esquema aditivo): o
        # consumidor do JSON sabe se o documento sustenta protocolo real.
        "validacao_cadastral": {
            "documento_informado": bool(_doc_digits),
            "tipo_documento": _tipo_doc,
            "documento_valido": not pendencias_doc,
            "apto_protocolo": not pendencias_doc,
            "confirmacao_expressa": bool(confirmar_pendencia_cnpj and pendencias_doc),
            "pendencias": pendencias_doc,
        },
    }


