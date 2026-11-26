"""FILA-XLSX-01 — camada FAST Standard 02c + cache de fórmulas via soffice.

Cobre:
- presença/posição das abas Inputs/Workings/Outputs e bloco de Checks no topo;
- invariante "zero constantes de modelo hardcoded" nas fórmulas (toda
  constante de modelo mora na aba Inputs);
- fail-open da etapa soffice (binário ausente, timeout, saída inválida);
- aceite ao vivo: ``openpyxl.load_workbook(..., data_only=True)`` retorna
  VPL/TIR/ICSD/Usos==Fontes cacheados não-nulos e coerentes com o motor
  (teste gateado pela presença do binário soffice, no padrão docker-gated).
"""

import io
import re
import subprocess

import openpyxl
import pytest

from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs
from src.export_xlsx import generate_viability_xlsx
from src import xlsx_recalc


def _result_inputs():
    inp = MinimumViableProjectInputs(
        razao_social="Duty Indústria de Charque Ltda",
        municipio="Palmas",
    )
    return FinancialViabilityDAG(inp).evaluate(), inp


def _all_formulas(wb, sheet_name):
    ws = wb[sheet_name]
    for row in ws.iter_rows():
        for cell in row:
            if isinstance(cell.value, str) and cell.value.startswith("="):
                yield cell.value


_REF_RE = re.compile(
    r"(?:[A-Za-z_][A-Za-z0-9_ ]*!)?\$?[A-Z]{1,3}\$?[0-9]{1,7}(?::\$?[A-Z]{1,3}\$?[0-9]{1,7})?")
_FUNC_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_.]*\(")
_STR_RE = re.compile(r'"[^"]*"')


def _residual_literals(formula: str) -> str:
    """Fórmula menos refs de célula, nomes de função e strings literais.

    O que sobra são operadores e eventuais constantes embutidas — o alvo da
    regra FAST "zero constantes hardcoded em fórmulas".
    """
    rest = _STR_RE.sub("", formula)
    rest = _FUNC_RE.sub("(", rest)
    rest = _REF_RE.sub("", rest)
    return rest


def test_fast_sheets_structure_position_and_checks_topo():
    result, inp = _result_inputs()
    wb = openpyxl.load_workbook(generate_viability_xlsx(result, inp))

    # Separação explícita Inputs/Workings/Outputs logo após Capa + Guia
    assert wb.sheetnames[2:5] == ["Inputs", "Workings", "Outputs"]

    ws_out = wb["Outputs"]
    assert "CHECKS" in str(ws_out["A3"].value)
    rotulos_checks = [str(ws_out.cell(row=r, column=1).value) for r in range(5, 10)]
    assert any("Usos == Fontes" in t for t in rotulos_checks)
    assert any("VPL" in t and "motor" in t for t in rotulos_checks)
    assert any("TIR" in t and "motor" in t for t in rotulos_checks)
    assert any("ICSD" in t for t in rotulos_checks)

    # Workings e Outputs são 100% fórmulas nas células de cálculo
    formulas_wk = list(_all_formulas(wb, "Workings"))
    formulas_out = list(_all_formulas(wb, "Outputs"))
    assert len(formulas_wk) > 20 and len(formulas_out) > 10
    # Toda cadeia FAST parte da aba Inputs (ou de refs intra-aba já derivadas)
    assert any("Inputs!" in f for f in formulas_wk)
    assert any("Workings!" in f or "Inputs!" in f for f in formulas_out)


def test_fast_formulas_zero_constantes_hardcoded():
    """Nenhuma fórmula FAST embute constante de modelo (TMA, tolerâncias,
    piso DSCR, alíquotas, investimento) — tudo referencia a aba Inputs.

    Literais estruturais 0/1 em guardas (ex.: COUNT()=0, fallback IFERROR=0)
    são admitidos: não são parâmetros do modelo.
    """
    result, inp = _result_inputs()
    wb = openpyxl.load_workbook(generate_viability_xlsx(result, inp))
    for sheet in ("Workings", "Outputs"):
        for f in _all_formulas(wb, sheet):
            resto = _residual_literals(f)
            digitos = re.findall(r"\d+(?:\.\d+)?", resto)
            assert set(digitos) <= {"0", "1"}, (
                f"constante embutida em fórmula ({sheet}): {f} → literais {digitos}")


def test_recalc_fail_open_sem_soffice(monkeypatch):
    monkeypatch.setattr(xlsx_recalc, "soffice_binary", lambda: None)
    blob = b"PK-fake-xlsx"
    assert xlsx_recalc.recalculate_xlsx_bytes(blob) == blob


def test_recalc_fail_open_desligado_por_env(monkeypatch):
    monkeypatch.setenv(xlsx_recalc.ENV_RECALC_ENABLED, "0")
    monkeypatch.setattr(xlsx_recalc, "soffice_binary", lambda: "/usr/bin/soffice")
    blob = b"PK-fake-xlsx"
    assert xlsx_recalc.recalculate_xlsx_bytes(blob) == blob


def test_recalc_fail_open_timeout(monkeypatch):
    monkeypatch.setattr(xlsx_recalc, "soffice_binary", lambda: "/usr/bin/soffice")

    def _timeout(*a, **k):
        raise subprocess.TimeoutExpired(cmd="soffice", timeout=1)

    monkeypatch.setattr(subprocess, "run", _timeout)
    blob = b"PK-fake-xlsx"
    assert xlsx_recalc.recalculate_xlsx_bytes(blob) == blob


def test_recalc_fail_open_rc_nao_zero(monkeypatch, tmp_path):
    monkeypatch.setattr(xlsx_recalc, "soffice_binary", lambda: "/usr/bin/soffice")

    class _Proc:
        returncode = 3
        stdout = b""
        stderr = b"conversion failed"

    monkeypatch.setattr(subprocess, "run", lambda *a, **k: _Proc())
    blob = b"PK-fake-xlsx"
    assert xlsx_recalc.recalculate_xlsx_bytes(blob) == blob


@pytest.mark.skipif(
    xlsx_recalc.soffice_binary() is None,
    reason="soffice ausente — cache de fórmulas não é materializado (ver Dockerfile)",
)
def test_aceite_data_only_kpis_cacheados_coerentes():
    """ACEITE FILA-XLSX-01: data_only=True retorna VPL/TIR/ICSD/Usos==Fontes
    cacheados não-nulos e coerentes com engine.py."""
    result, inp = _result_inputs()
    ind = result["indicadores_viabilidade"]
    solv = result["solvencia_bancaria"]
    uf = result["usos_e_fontes"]

    buf = generate_viability_xlsx(result, inp)
    wb = openpyxl.load_workbook(io.BytesIO(buf.getvalue()), data_only=True)
    ws_out = wb["Outputs"]

    kpis = {ws_out.cell(row=r, column=1).value: ws_out.cell(row=r, column=2).value
            for r in range(12, 20)}
    vpl = kpis["Valor Presente Líquido — VPL (R$)"]
    tir = kpis["Taxa Interna de Retorno — TIR anual"]
    icsd_media = kpis["ICSD médio (x)"]
    usos = kpis["Usos totais do projeto (R$)"]
    fontes = kpis["Fontes totais do projeto (R$)"]
    residuo = kpis["Resíduo contábil Usos − Fontes (R$)"]

    for nome, val in [("VPL", vpl), ("TIR", tir), ("ICSD", icsd_media),
                      ("Usos", usos), ("Fontes", fontes), ("Resíduo", residuo)]:
        assert isinstance(val, (int, float)), f"{nome} sem valor cacheado (data_only)"

    assert abs(vpl - ind["vpl_liquido_12aa_rs"]) <= 1.0
    assert abs(tir - ind["tir_interna_6_anos_pct"] / 100.0) <= 0.005
    assert abs(icsd_media - solv["media_icsd"]) <= 0.05
    assert abs(usos - uf["usos_total_rs"]) <= 0.01
    assert abs(fontes - uf["fontes_total_rs"]) <= 0.05
    assert abs(residuo) <= 0.05

    # Bloco de Checks no topo: todo status cacheado é um veredito conhecido
    for r in range(5, 10):
        status = ws_out.cell(row=r, column=4).value
        assert status in {"OK", "DIVERGENTE", "ERRO", "SEM RAIZ", "ABAIXO DO PISO", "N/A"}, status
    assert ws_out.cell(row=5, column=4).value == "OK"  # Usos == Fontes

    # Fórmulas preservadas p/ auditoria (o cache não destrói a fórmula)
    wb_f = openpyxl.load_workbook(io.BytesIO(buf.getvalue()), data_only=False)
    assert str(wb_f["Outputs"].cell(row=12, column=2).value).startswith("=")


@pytest.mark.skipif(
    xlsx_recalc.soffice_binary() is None,
    reason="soffice ausente — cache de fórmulas não é materializado",
)
def test_pacote_zip_workbook_tem_cache():
    """O workbook dentro do ZIP do dossiê também sai com cache materializado."""
    from src import export_pacote
    import zipfile

    result, inp = _result_inputs()
    blob = export_pacote.build_pacote_zip(result, inp)
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        xlsx_blob = z.read("02_PROJETO/Planilha_Viabilidade.xlsx")
    wb = openpyxl.load_workbook(io.BytesIO(xlsx_blob), data_only=True)
    vpl = wb["Outputs"].cell(row=12, column=2).value
    assert isinstance(vpl, (int, float))
    assert abs(vpl - result["indicadores_viabilidade"]["vpl_liquido_12aa_rs"]) <= 1.0
