"""O PDF que vai ao banco usa número e português brasileiros, sem mudar valor."""
import re

import pytest

from src import documents, guia_banco
from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs

COMPLETO = {
    "razao_social": "Projeto de exemplo", "aplicar_icms_st": True, "pct_vendas_interestaduais": 0.45,
    "itens_investimento": [{"categoria": "maquinas_equipamentos", "descricao": "Câmara fria",
                            "quantidade": 2, "valor_unitario": 35000.5}],
}
# Palavras que saíam sem acento. Código em maiúsculas com "_" (TO2045_…) não conta.
SEM_ACENTO = """aliquota amortizacao analise apresentacao aprovacao apuracao avaliacao bancaria basica calculo carencia
classificacao comite composicao contribuicao credito debito declaracao deducao divida documentacao economico elegivel
emissao equilibrio financiaveis geodesia identificacao imoveis imovel implantacao indisponivel informacoes instituicao
liquida liquido materia memoria minimo municipio nao numeros obrigatoria orcamento pagina papelao participacao politica
prejuizo projecao proprio proprios razao referencia residuo responsavel servico simulacao situacao societario solvencia
sumario tecnico tributaria tributario vacuo validacao vegetacao versao vertices conheca""".split()


@pytest.fixture(scope="module", params=[({}, True), (COMPLETO, True), ({"preco_venda_principal_kg": 1.5}, True), ({}, False)],
                ids=["padrao", "completo", "prejuizo", "carta"])
def caso(request):
    extra, definitivo = request.param
    inp = MinimumViableProjectInputs(**extra)
    result = FinancialViabilityDAG(inp).evaluate()
    return result, inp, documents._pdf_lines(result, inp, definitivo), definitivo


def test_nenhuma_palavra_sem_acento(caso):
    _, _, linhas, _ = caso
    achadas = {p for linha in linhas for p in re.findall(r"(?<![\w-])[A-Za-zÀ-ÿ]+(?![\w-])", linha) if p.lower() in SEM_ACENTO}
    assert achadas == set()


def test_nenhum_numero_no_formato_americano(caso):
    _, _, linhas, _ = caso
    texto = "\n".join(linhas)
    assert not re.search(r"\d,\d{3}\.\d", texto)
    assert not re.search(r"(R\$ |[<>=]=? ?)-?\d+\.\d{1,2}(?!\d)", texto), "decimal com ponto"
    assert not re.search(r"(?<![\d.])\d+\.\d{1,2} ?%", texto), "percentual com ponto"


def test_valores_continuam_os_do_motor(caso):
    result, _, linhas, definitivo = caso
    texto = "\n".join(linhas)
    ler = lambda s: float(s.replace(".", "").replace(",", "."))
    vpl = re.search(r"VPL Líquido \(12% a\.a\.\): R\$ (\S+)", texto).group(1)
    assert ler(vpl) == result["indicadores_viabilidade"]["vpl_liquido_12aa_rs"]
    if definitivo:
        linha = next(x for x in linhas if x.startswith("Lucro Líquido do exercício |"))
        assert [ler(v) for v in linha.split("|")[1:]] == result["dre_detalhada"]["lucro_liquido_rs"]
        assert f"Nós calculados: {result['auditoria_grafo']['nos_calculados']}" in texto


@pytest.mark.parametrize("valor, texto", [
    (2227000, "2.227.000,00"), (-114948.56, "-114.948,56"), (0, "0,00"), (None, "-"), ("x", "-")])
def test_num(valor, texto):
    assert documents._num(valor) == texto


def test_decimais_do_motor_sem_tocar_em_versao_e_milhar():
    assert documents._decimais_br("ICSD > 1.30, v1.6.1, R$ 2.227.000 e 0.8 a 1.2") == "ICSD > 1,30, v1.6.1, R$ 2.227.000 e 0,8 a 1,2"


@pytest.mark.parametrize("nome, artigo", [("Projeto Definitivo", "É o "), ("documento", "É o "), ("Carta Consulta", "É a "), ("planilha", "É a ")])
def test_artigo_do_guia(nome, artigo):
    inp = MinimumViableProjectInputs()
    guia = guia_banco.build_guia_banco(FinancialViabilityDAG(inp).evaluate(include_stress=False), inp, nome)
    assert f"{artigo}{nome} do seu projeto" in dict(guia["passos"])["O que é este documento"]
