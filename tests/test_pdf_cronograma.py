"""Dívida e solvência no PDF: tabelas com cabeçalho e os números do motor."""
import pytest

from src import documents
from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs


@pytest.fixture(scope="module")
def pdf():
    inp = MinimumViableProjectInputs()
    result = FinancialViabilityDAG(inp).evaluate(include_stress=False)
    return result, documents._pdf_lines(result, inp, True)


def _secao(linhas, titulo):
    i = linhas.index(f"== {titulo} ==") + 1
    j = next((k for k in range(i, len(linhas)) if not linhas[k].strip()), len(linhas))
    return [[c.strip() for c in linha.split(" | ")] for linha in linhas[i:j]]


def _valor(texto):
    return float(texto.replace(".", "").replace(",", "."))


def test_cronograma_anual_e_uma_tabela_que_fecha(pdf):
    result, linhas = pdf
    cabecalho, *anos = _secao(linhas, "CRONOGRAMA ANUAL DA DÍVIDA")
    assert cabecalho == ["Ano", "Saldo inicial", "Amortização", "Juros", "Serviço da dívida", "Saldo final"]
    assert [a[0] for a in anos] == ["1", "2", "3", "4", "5", "6"] and all(len(a) == 6 for a in anos)
    for linha, motor in zip(anos, result["cronograma_divida"]):
        inicial, amortizacao, juros, servico, final = map(_valor, linha[1:])
        assert final == motor["saldo_devedor_final_rs"] and juros == motor["juros_fno_rs"]
        assert inicial - amortizacao == pytest.approx(final, abs=0.02)
        assert amortizacao + juros == pytest.approx(servico, abs=0.02)


def test_fases_trazem_prazos_e_desembolsos_do_cronograma(pdf):
    result, linhas = pdf
    cabecalho, *fases, _nota = _secao(linhas, "DEMONSTRATIVO MENSAL DA DÍVIDA (FASES)")
    assert cabecalho == ["Fase:", "Meses", "Desembolsos", "Juros", "Amortizações"]
    assert [f[0] for f in fases] == ["Implantação (3 desembolsos)", "Carência (1 mês)",
                                     "Amortização do giro (12 meses)", "Amortização do fixo (48 meses)"]
    assert [f[1] for f in fases] == ["1 a 11", "12 a 12", "13 a 24", "25 a 72"]
    # A amortização soma exatamente o que foi emprestado: os centavos de cada parcela fecham na última fase.
    for coluna, chave in ((2, "desembolso_rs"), (3, "juros_rs"), (4, "desembolso_rs")):
        total = sum(x[chave] for x in result["cronograma_mensal_divida"])
        assert sum(_valor(f[coluna]) for f in fases) == pytest.approx(total, abs=0.05 if coluna == 3 else 0.005)


def test_solvencia_tem_uma_coluna_por_ano(pdf):
    result, linhas = pdf
    tabela = _secao(linhas, "SOLVÊNCIA BANCÁRIA (ICSD/DSCR)")
    assert tabela[0] == ["Ano", "1", "2", "3", "4", "5", "6"]
    assert [t[0] for t in tabela[1:4]] == ["ICSD", "CFADS (R$)", "ICSD-CFADS (DSCR)"]
    assert [_valor(v) for v in tabela[2][1:]] == result["solvencia_bancaria"]["cfads_rs"]


def test_tir_por_horizonte_e_icms_tem_cabecalho(pdf):
    result, linhas = pdf
    i = next(k for k, v in enumerate(linhas) if v.startswith("TIR por horizonte: | Período | Anual"))
    for linha, motor in zip(linhas[i + 1:], result["indicadores_viabilidade"]["tir_por_horizonte"]):
        rotulo, periodo, *_ = linha.split(" | ")
        assert rotulo == f"{motor['horizonte_anos']} anos" and _valor(periodo.rstrip("%")) == motor["tir_periodo_pct"]
    i = next(k for k, v in enumerate(linhas) if v.startswith("Apuração ICMS"))
    assert linhas[i + 1] == "Ano | 1 | 2 | 3 | 4 | 5 | 6"


def test_nota_explica_os_dois_totais_de_juros(pdf):
    result, linhas = pdf
    nota = documents._nota_juros(result)
    assert nota in linhas and nota in documents._demonstrativo_mensal_html(result)
    assert "R$ 65.975,99" in nota and "R$ 56.176,42" in nota
    # O que a nota afirma: a DRE usa os juros do cronograma anual.
    anual = [x["juros_fno_rs"] for x in result["cronograma_divida"]]
    assert result["dre_detalhada"]["juros_financiamento_fno_rs"] == pytest.approx(anual, abs=0.01)


def test_sem_diferenca_ou_sem_divida_nao_ha_nota():
    assert documents._nota_juros({}) == ""
    assert documents._nota_juros({"cronograma_divida": [{"juros_fno_rs": 10.0}],
                                  "cronograma_mensal_divida": [{"juros_rs": 9.99}]}) == ""
