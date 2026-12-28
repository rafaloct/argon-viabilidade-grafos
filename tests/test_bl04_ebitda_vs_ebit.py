"""Regressão BL-04: distinção EBIT × EBITDA real, Altman Z'' sem dupla depreciação e DRE fechada no XLSX."""
import openpyxl
import pytest

from src import export_xlsx
from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs
from src.score_credito_5cs import calcular_altman_z2_projeto


def _eval(**overrides):
    inp = MinimumViableProjectInputs(**overrides)
    return inp, FinancialViabilityDAG(inp).evaluate()


def test_bl04_dre_expoe_ebit_e_ebitda_real_preservando_golden():
    _, res = _eval()
    dre = res["dre_detalhada"]

    # Golden Master compatível preservado
    assert dre["ebitda_lajida_rs"][0] == 212090.98
    assert res["solvencia_bancaria"]["politica"]["dscr_minimo_observado"] == 2.97

    # Campos explícitos BL-04: EBIT = Lucro Bruto - (Com + Adm) e EBITDA real = EBIT + Depreciação
    for t in range(6):
        ebit = dre["ebit_lajir_rs"][t]
        dep = dre["depreciacao_fiscal_rs"][t]
        ebitda_real = dre["ebitda_lajida_real_rs"][t]
        assert abs(ebit - dre["ebitda_lajida_rs"][t]) < 0.02
        assert abs(ebitda_real - (ebit + dep)) < 0.02

    # Exato: arredonda a soma (226128.6084), não a soma das parcelas já arredondadas (…,60)
    assert dre["ebitda_lajida_real_rs"][0] == 226128.61


def test_bl04_altman_z2_nao_subtrai_depreciacao_duas_vezes():
    inp, res = _eval()
    dre = res["dre_detalhada"]
    alt = calcular_altman_z2_projeto(res, inp)
    ebit_esperado = dre["ebit_lajir_rs"][-1]
    assert alt["componentes_rs"]["ebit_rs"] == pytest.approx(ebit_esperado, abs=0.02)

    # Se payload futuro já trouxer ebitda_lajida_rs == ebitda_lajida_real_rs, deve deduzir dep 1 única vez
    res_futuro = dict(res)
    res_futuro["dre_detalhada"] = dict(dre, ebitda_lajida_rs=list(dre["ebitda_lajida_real_rs"]))
    alt_futuro = calcular_altman_z2_projeto(res_futuro, inp)
    assert alt_futuro["componentes_rs"]["ebit_rs"] == pytest.approx(ebit_esperado, abs=0.02)


def test_bl04_xlsx_dre_fecha_verticalmente_todos_os_anos():
    inp, res = _eval()
    buf = export_xlsx.generate_viability_xlsx(res, inp)
    wb = openpyxl.load_workbook(buf, data_only=False)
    ws = wb["3. DRE 6 Anos"]

    rows = {}
    for r in range(4, ws.max_row + 1):
        label = ws.cell(r, 1).value
        if label:
            rows[label] = [ws.cell(r, c).value for c in range(2, 8)]

    for idx in range(6):
        rob = rows["Receita Operacional Bruta (ROB)"][idx]
        ded = rows["(-) Deduções Tributárias sobre Vendas"][idx]
        rol = rows["(=) Receita Operacional Líquida (ROL)"][idx]
        cpv = rows["(-) Custo dos Produtos Vendidos (CPV, incl. Depreciação)"][idx]
        lb = rows["(=) Lucro Bruto"][idx]
        desp = rows["(-) Despesas Operacionais e Financeiras (incl. Juros FNO)"][idx]
        lol = rows["(=) Lucro Operacional Líquido (LAIR antes da CSLL)"][idx]
        csll = rows["(-) CSLL"][idx]
        irpj = rows["(-) IRPJ"][idx]
        ll = rows["(=) LUCRO LÍQUIDO DO EXERCÍCIO"][idx]

        assert rol == pytest.approx(rob - ded, abs=0.05)
        assert lb == pytest.approx(rol - cpv, abs=0.05)
        assert lol == pytest.approx(lb - desp, abs=0.05)
        assert ll == pytest.approx(lol - csll - irpj, abs=0.05)

    # Conciliação operacional (memo) presente e consistente
    ebit_memo = rows["(Memo) EBIT / LAJIR (Lucro Bruto − Desp. Comerciais e Adm.)"]
    dep_memo = rows["(Memo) Depreciação Fiscal (inclusa no CPV)"]
    ebitda_memo = rows["(Memo) EBITDA / LAJIDA Real (EBIT + Depreciação)"]
    for idx in range(6):
        assert ebitda_memo[idx] == pytest.approx(ebit_memo[idx] + dep_memo[idx], abs=0.05)
