"""Fluxo de caixa nos documentos: as linhas somam até os totais e o imposto não é descontado duas vezes."""
import re

import pytest
from openpyxl import load_workbook

from src import documents, export_xlsx
from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs

CENARIOS = {
    "padrao": {},
    "csll_no_caixa": {"csll_em_caixa": True},
    "simples": {"regime_tributario": "simples_anexo_ii"},
    "tarifas_do_basa": {"incluir_tarifas_basa": True},
}


def _avalia(dados):
    inp = MinimumViableProjectInputs(**dados)
    return inp, FinancialViabilityDAG(inp).evaluate(include_stress=False)


@pytest.mark.parametrize("dados", CENARIOS.values(), ids=CENARIOS)
def test_linhas_somam_ate_os_totais(dados):
    _, result = _avalia(dados)
    linhas = documents._linhas_do_fluxo(result["fluxo_caixa_detalhado"])
    v = dict(linhas)
    soma = lambda ano, *inicios: sum(s[ano] for r, s in linhas if r.startswith(inicios))  # noqa: E731
    (autogeracao,) = [s for r, s in linhas if r.startswith("Autogeração")]
    for ano in range(6):
        assert soma(ano, "A1.", "A2.", "A3.", "A3b.") == pytest.approx(autogeracao[ano], abs=0.05)
        assert soma(ano, "Autogeração", "A4.", "A5.", "A6.") == pytest.approx(v["Recebimentos totais"][ano], abs=0.05)
        assert soma(ano, "B") == pytest.approx(v["Pagamentos totais"][ano], abs=0.05)
        assert v["Recebimentos totais"][ano] - v["Pagamentos totais"][ano] == pytest.approx(v["Saldo líquido anual"][ano], abs=0.05)
    rotulos = [r for r, _ in linhas]
    assert rotulos[rotulos.index("Pagamentos totais") + 1:] == ["Saldo líquido anual", "Saldo acumulado"]
    csll = v.get("A3b. (+) CSLL provisionada")
    assert (csll is not None) is bool(dados.get("csll_em_caixa"))
    if csll:  # é a mesma CSLL da DRE
        assert csll == pytest.approx(result["dre_detalhada"]["csll_rs"], abs=0.05)
    assert ("B1b. (-) Tarifas do BASA" in rotulos) is bool(dados.get("incluir_tarifas_basa"))


def test_pdf_e_html_usam_as_mesmas_linhas_e_os_mesmos_anos():
    inp, result = _avalia({})
    esperadas = [r for r, _ in documents._linhas_do_fluxo(result["fluxo_caixa_detalhado"])]
    linhas = documents._pdf_lines(result, inp, True)
    i = linhas.index("== FLUXO DE CAIXA DO PROJETO ==")
    assert linhas[i + 1] == "Ano | 1 | 2 | 3 | 4 | 5 | 6"
    assert [x.split(" | ")[0] for x in linhas[i + 2:i + 2 + len(esperadas)]] == esperadas
    html = documents._fluxo_caixa_html(result)
    assert re.findall(r"Ano (\d)", html)[:6] == list("123456") and "Ano 0" not in html
    assert all(r in html for r in esperadas)


@pytest.mark.parametrize("dados", CENARIOS.values(), ids=CENARIOS)
def test_fluxo_da_planilha_soma_ate_os_totais(dados):
    inp, result = _avalia(dados)
    aba = load_workbook(export_xlsx.generate_viability_xlsx(result, inp))["4. Fluxo de Caixa"]
    linhas = [(str(r[0].value), [c.value for c in r[1:7]]) for r in aba.iter_rows(min_row=4) if r[0].value]
    soma = lambda ano, *inicios: sum(v[ano] for r, v in linhas if r.startswith(inicios))  # noqa: E731
    for ano in range(6):
        assert soma(ano, "A1.", "A2.", "A3.", "A3b.") == pytest.approx(soma(ano, "Geração Operacional"), abs=0.05)
        assert soma(ano, "Geração Operacional", "A4.", "A5.", "A6.") == pytest.approx(soma(ano, "Recebimentos Totais"), abs=0.05)
        assert soma(ano, "B1", "B2", "B3", "B4") == pytest.approx(soma(ano, "(-) Pagamentos Totais"), abs=0.05)
    assert any(r.startswith("A3b.") for r, _ in linhas) is bool(dados.get("csll_em_caixa"))


def test_planilha_mostra_as_tarifas_so_quando_existem():
    for dados, tem in (({}, False), ({"incluir_tarifas_basa": True}, True)):
        inp, result = _avalia(dados)
        aba = load_workbook(export_xlsx.generate_viability_xlsx(result, inp))["4. Fluxo de Caixa"]
        assert ("B1b. (-) Tarifas do BASA" in [c.value for c in aba["A"]]) is tem
