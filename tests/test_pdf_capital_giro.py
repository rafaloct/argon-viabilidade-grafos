"""Capital de giro nos documentos: com os anos no cabeçalho e somando até o total."""
import re

import pytest

from src import documents
from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs

CENARIOS = {
    "padrao": {},
    "simples": {"regime_tributario": "simples_anexo_ii"},
    "vendas_a_vista": {"pct_vendas_a_prazo": 0.0},
    "prazos_longos": {"prazo_estoque_mp_dias": 45.0, "prazo_fornecedores_dias": 30.0},
}


def _avalia(dados):
    inp = MinimumViableProjectInputs(**dados)
    return inp, FinancialViabilityDAG(inp).evaluate(include_stress=False)


def _confere_soma(linhas):
    *parcelas, (nome, total) = linhas
    assert nome == "Capital de giro próprio"
    for ano, valor in enumerate(total):
        soma = sum(-v[ano] if rotulo.startswith("(-)") else v[ano] for rotulo, v in parcelas)
        assert soma == pytest.approx(valor, abs=0.06), ano  # cada parcela arredonda no centavo


@pytest.mark.parametrize("dados", CENARIOS.values(), ids=CENARIOS)
def test_parcelas_somam_ate_o_giro_proprio(dados):
    _, result = _avalia(dados)
    _confere_soma(documents._linhas_do_giro(result["capital_giro_detalhado"]))


def test_creditos_de_iva_entram_na_soma_so_quando_existem():
    _, result = _avalia({})
    giro = dict(result["capital_giro_detalhado"])
    assert "Créditos de IVA a apropriar" not in dict(documents._linhas_do_giro(giro))
    giro["iva_credito_apropriar_rs"] = [10.0] * 6
    giro["capital_giro_proprio_rs"] = [v + 10.0 for v in giro["capital_giro_proprio_rs"]]
    assert "Créditos de IVA a apropriar" in dict(documents._linhas_do_giro(giro))
    _confere_soma(documents._linhas_do_giro(giro))


def test_pdf_tem_os_anos_e_as_mesmas_linhas_do_html():
    inp, result = _avalia({})
    linhas = documents._pdf_lines(result, inp, True)
    i = next(k for k, v in enumerate(linhas) if v.startswith("== CAPITAL DE GIRO"))
    assert linhas[i + 2] == "Ano | 1 | 2 | 3 | 4 | 5 | 6"
    esperadas = documents._linhas_do_giro(result["capital_giro_detalhado"])
    tabela = linhas[i + 3:i + 3 + len(esperadas)]
    assert [v.split(" | ")[0] for v in tabela] == [r for r, _ in esperadas]
    assert re.sub(r"\s+", " ", tabela[-1]).startswith("Capital de giro próprio | 83.274,71 | 160.466,64")
    html = documents._ncg_html(result, inp)
    assert all(rotulo in html for rotulo, _ in esperadas)
