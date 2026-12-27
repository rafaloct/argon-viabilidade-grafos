"""P0 documentos sintéticos (Gemini): veredito, truncamento, CSLL, contrapartida, seed, metadados."""
from src import documents, guia_banco
from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs


def _sintetico():
    inp = MinimumViableProjectInputs(
        razao_social="EMPRESA SINTÉTICA GEMINI — SEM DADOS REAIS",
        produto_principal="Produto sintético Gemini (kg)",
    )
    return inp, FinancialViabilityDAG(inp).evaluate()


def test_veredito_reprovacao_basa_nunca_aprovado():
    inp, res = _sintetico()
    assert res["checkup_basa"]["status_geral"] == "REPROVACAO_BASA"
    linhas = "\n".join(documents._pdf_lines(res, inp, definitivo=True))
    assert "Veredito consolidado" in linhas
    assert "Reprovado no Check_up BASA" in linhas
    assert "Check_up BASA): aprovado" not in linhas


def test_contrapartida_inclui_terceiros_e_investimento_e_usos():
    inp, res = _sintetico()
    g = guia_banco.build_guia_banco(res, inp, "Projeto Definitivo")
    numeros = dict(g["numeros"])
    assert numeros["Investimento total do projeto"] == "R$ 446.342,65"
    assert numeros["Contrapartida (sua parte + terceiros)"] == "R$ 221.441,74"


def test_csll_zero_divulgada_e_seed_e_metadados():
    inp, res = _sintetico()
    linhas = "\n".join(documents._pdf_lines(res, inp, definitivo=True))
    assert "ALERTA CSLL" in linhas
    assert "ALERTA DE HERANÇA DO CASO-BASE (seed)" in linhas
    assert "subproduto_nome" in linhas
    assert "Run ID: run-" in linhas
    assert "SHA-256 (entradas + KPIs):" in linhas
    assert "Usos a realizar (total do empreendimento): R$ 428,342.65" in linhas
    assert "Carta Consulta (total a realizar)" not in linhas


def test_dre_colunas_sem_deslocamento_e_sem_truncar_rotulo():
    inp, res = _sintetico()
    linhas = documents._pdf_lines(res, inp, definitivo=True)
    dre = [l for l in linhas if l.startswith("Receita Operacional Bruta")]
    assert dre and dre[0].count("|") == 6
    assert "2,227,000.00" in dre[0].split("|")[1]
    pdf = documents.render_pdf(res, inp, definitivo=True)
    assert pdf[:4] == b"%PDF" and len(pdf) > 10000
