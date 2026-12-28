"""A DRE dos documentos e da tela soma linha a linha até o lucro líquido, e o EBIT tem o nome certo."""
import re
from pathlib import Path

import pytest

from src import documents
from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs

REGIMES = [
    {}, {"regime_tributario": "lucro_real"}, {"regime_tributario": "lucro_presumido"},
    {"regime_tributario": "simples_anexo_ii"}, {"preco_venda_principal_kg": 1.5},
    {"csll_em_caixa": True}, {"curva_ocupacao_capacidade": [.5, .6, .7, .8, .9, .9, .9, .9]},
]
NOVAS = ("lucro_operacional_liquido_rs", "ebit_lajir_rs", "ebitda_lajida_real_rs")


def _resultado(extra):
    inp = MinimumViableProjectInputs(**extra)
    return FinancialViabilityDAG(inp).evaluate(include_stress=False), inp


@pytest.mark.parametrize("extra", REGIMES, ids=lambda e: "-".join(e) or "padrao")
@pytest.mark.parametrize("salvo_antes", [False, True], ids=["novo", "projeto-antigo"])
def test_dre_soma_ate_o_lucro(extra, salvo_antes):
    result, _ = _resultado(extra)
    completa = documents._dre_completa(result)
    if salvo_antes:
        for k in NOVAS:
            result["dre_detalhada"].pop(k)
        antiga = documents._dre_completa(result)
        for k in NOVAS:
            assert antiga[k] == pytest.approx(completa[k], abs=0.02)
        assert not set(NOVAS) & set(result["dre_detalhada"])  # não altera o que está salvo
        completa = antiga
    for ano in range(len(completa["receita_bruta_rs"])):
        saldo = completa["receita_bruta_rs"][ano]
        for chave, rotulo in documents._DRE_ROWS[1:]:
            v = completa[chave][ano]
            if rotulo.startswith("(-)"):
                saldo -= v
            else:
                assert v == pytest.approx(saldo, abs=0.03), (rotulo, ano)
        assert completa["ebitda_lajida_real_rs"][ano] == pytest.approx(
            completa["ebit_lajir_rs"][ano] + completa["depreciacao_fiscal_rs"][ano], abs=0.02)


def test_depreciacao_e_juros_so_no_quadro_de_conferencia():
    result, inp = _resultado({})
    html = documents._dre_html(result, inp)
    conta, conferencia = html.split("Para conferência (já incluído acima)")
    assert "Depreciação fiscal" not in conta and "Juros do financiamento" not in conta
    assert "Depreciação fiscal (já no CPV)" in conferencia and "EBIT / LAJIR" in conferencia


def test_nenhum_texto_chama_ebit_de_ebitda():
    raiz = Path(__file__).resolve().parents[1]
    for arq in ("src/static_index.html", "src/documents.py", "src/export_xlsx.py", "src/sheet_sections.py",
                "apps/desenvolve_to_flutter/lib/analises/leitura.dart"):
        for linha in (raiz / arq).read_text(encoding="utf-8").splitlines():
            for m in re.finditer(r"EBITDA", linha):
                trecho = linha[max(0, m.start() - 70):m.end() + 260]
                assert re.search(r"EBIT \+ [Dd]epreciação|EBITDA real|_R_EBITDA|quadro de conferência|resultado antes do desgaste", trecho), (arq, trecho)
    assert "ICSD = (EBIT − IR pago)" in (raiz / "src/documents.py").read_text(encoding="utf-8")
