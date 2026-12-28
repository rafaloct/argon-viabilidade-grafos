"""O que o cálculo usou sem ser informado aparece na tela, no PDF e na planilha. Nenhum valor muda."""

import re
import subprocess

import openpyxl
import pytest
from fastapi.testclient import TestClient

from src import api, documents, export_xlsx, premissas
from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs as Insumos


def _roda(**k):
    inp = Insumos(**k)
    return FinancialViabilityDAG(inp).evaluate(), inp


PREJUIZO = {"preco_venda_principal_kg": 1.8}


def test_api_lista_o_que_nao_veio_no_pedido():
    r = TestClient(api.app).post("/projects/evaluate", json={"inputs": {
        "produto_principal": "Queijo", "pro_labore_mensal_total_rs": 2400.0}}).json()
    nomes = {p["nome"]: p for p in r["transparencia"]["premissas"]}
    assert nomes["Quanto da quantidade anual é vendido em cada ano"]["valor"] == "50%, 60%, 70%, 80%, 90%, 90%"
    assert "Embalagem" in nomes and nomes["Transporte"]["onde_mudar"] == "fixa no cálculo"
    # Informado, mesmo igual ao modelo, é da pessoa.
    assert "Retirada mensal dos sócios" not in nomes
    assert r["indicadores_viabilidade"]["vpl_liquido_12aa_rs"] == 417339.34


def test_quadro_de_pessoal_tira_a_folha_do_modelo():
    _, inp = _roda(quadro_pessoal=[{"funcao": "x", "quantidade": 1, "salario_mensal": 2000, "tipo": "MOD"}])
    assert not [p for p in premissas.premissas_do_modelo(inp) if p["nome"].startswith("Folha")]


def test_notas_so_aparecem_quando_valem():
    base = " ".join(premissas.notas_do_metodo(*_roda()))
    assert "IRPJ de R$ 124.408,58" in base and "CSLL" not in base
    assert "0,643%" not in base and "prejuízo" not in base and "ainda por pagar" not in base
    assert "CSLL de R$ 41.464,97" in " ".join(premissas.notas_do_metodo(*_roda(csll_em_caixa=True)))
    assert "A taxa informada, de 10% ao ano" in " ".join(premissas.notas_do_metodo(*_roda(taxa_juros_anual_pos_carencia=0.10)))
    assert "imposto negativo" in " ".join(premissas.notas_do_metodo(*_roda(**PREJUIZO)))
    curto = " ".join(premissas.notas_do_metodo(*_roda(curva_ocupacao_capacidade=[0.5, 0.6, 0.7, 0.8])))
    assert "ainda por pagar ao banco" in curto


@pytest.mark.parametrize("k", [{}, {"taxa_juros_anual_pos_carencia": 0.1, "pct_financiamento_fomento": 0.5}])
def test_o_que_a_nota_diz_do_vpl_e_verdade(k):
    """O VPL da tela fica abaixo do VPL do projeto e do VPL do sócio, refeitos aqui por fora."""
    inp = Insumos(**k)
    dag = FinancialViabilityDAG(inp)
    vpl = dag.evaluate()["indicadores_viabilidade"]["vpl_liquido_12aa_rs"]
    v = dag.nodes
    def vp(inicio, fluxo):
        return -inicio + sum(x / 1.12 ** (t + 1) for t, x in enumerate(fluxo))
    saldo, div = v["saldo_caixa"], v["servico_divida"]
    assert vp(v["inv_total_empreendimento"], saldo) == pytest.approx(vpl, abs=0.01)
    projeto = vp(v["inv_total_empreendimento"], [s + d for s, d in zip(saldo, div)])
    socio = vp(v["aporte_proprio_total"], saldo)
    assert vpl < projeto and vpl < socio
    assert socio - vpl == pytest.approx(v["fin_total"], abs=0.01)


def _texto_pdf(result, inp, tmp_path):
    p = tmp_path / "x.pdf"
    p.write_bytes(documents.render_pdf(result, inp, definitivo=True))
    try:
        return re.sub(r"\s+", " ", subprocess.run(["pdftotext", "-layout", str(p), "-"], capture_output=True, text=True).stdout)
    except FileNotFoundError:
        return "\n".join(documents._pdf_lines(result, inp, True))


def test_documentos_trazem_premissas_e_metodo(tmp_path):
    r, inp = _roda()
    for texto in (_texto_pdf(r, inp, tmp_path), documents.render_projeto_definitivo(r, inp), documents.render_carta_consulta(r, inp)):
        assert "50%, 60%, 70%, 80%, 90%, 90%" in texto and "das premissas do modelo" in texto
    aba = openpyxl.load_workbook(export_xlsx.generate_viability_xlsx(r, inp))["Premissas do Modelo"]
    conteudo = " ".join(str(c.value) for l in aba.iter_rows() for c in l if c.value)
    assert "Energia elétrica" in conteudo and "IRPJ de R$ 124.408,58" in conteudo


def test_sem_equilibrio_e_sem_tir_dizem_isso(tmp_path):
    r, inp = _roda(**PREJUIZO)
    pdf = "\n".join(documents._pdf_lines(r, inp, True))
    assert "PEO kg/mês (últ. ano): não há" in pdf and "TIR do projeto (FCFF, desalavancada): indefinida" in pdf
    assert "-%" not in pdf and "PEO (R$) | -" not in pdf.replace("  ", "")
    fc = openpyxl.load_workbook(export_xlsx.generate_viability_xlsx(r, inp))["4. Fluxo de Caixa"]
    linhas = {l[0].value: l[1].value for l in fc.iter_rows() if l[0].value}
    assert linhas["PEO equivalente (kg/mês)"] == "não há" and linhas["Ponto de Equilíbrio Operacional — PEO (R$)"] == "não há"
    assert "10??" not in _texto_pdf(r, inp, tmp_path)


def test_rotulo_usa_a_tma_do_calculo():
    r, inp = _roda(metodo_tma="wacc")
    tma = premissas.tma_usada_pct(r, inp)
    assert tma != "12%" and f"VPL Líquido ({tma} a.a.)" in "\n".join(documents._pdf_lines(r, inp, False))


def test_resumo_da_planilha_nao_afirma_o_que_nao_verificou():
    """TIR de 9%: acima dos 8,5% de antes, abaixo da TMA, como a tela já dizia."""
    r, inp = _roda()
    r["indicadores_viabilidade"]["tir_interna_6_anos_pct"] = 9.0
    aba = openpyxl.load_workbook(export_xlsx.generate_viability_xlsx(r, inp))["1. Resumo Executivo"]
    texto = " ".join(str(c.value) for l in aba.iter_rows() for c in l if c.value)
    assert "ABAIXO DA TMA" in texto
    for afirmacao in ("Excelente", "GARANTIDO", "CONFORME LIMITE"):
        assert afirmacao not in texto


def test_local_do_documento_vem_do_municipio():
    def capa(**i):
        return TestClient(api.app).post("/projects/evaluate", json={"inputs": i}).json()["capa_documento"]["local_documento"]
    assert capa(municipio="Gurupi") == "Gurupi/TO" and capa() == "Palmas/TO"
    assert capa(municipio="Gurupi", local_documento="Araguaína/TO") == "Araguaína/TO"


@pytest.mark.parametrize("k", [{}, {"maquinas_equipamentos_total_rs": 333333.33, "pct_financiamento_fomento": 0.77}])
def test_quadro_mensal_da_divida_soma_o_que_foi_emprestado(k):
    r, inp = _roda(**k)
    linhas = documents._pdf_lines(r, inp, True)
    i = linhas.index("== DEMONSTRATIVO MENSAL DA DÍVIDA (FASES) ==")
    quadro = [l.split(" | ") for l in linhas[i + 2:i + 6]]
    centavos = [[round(float(x.replace(".", "").replace(",", ".")) * 100) for x in l[2:]] for l in quadro]
    assert sum(l[2] for l in centavos) == sum(l[0] for l in centavos)
