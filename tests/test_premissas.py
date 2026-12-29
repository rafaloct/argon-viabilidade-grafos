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
    # Informado, mesmo igual ao padrão, não é do sistema; sem campo na tela, continua à vista.
    assert nomes["Retirada mensal dos sócios"]["origem"].startswith("informado")
    assert nomes["Energia elétrica"]["origem"] == "padrão do sistema"
    assert r["indicadores_viabilidade"]["vpl_liquido_12aa_rs"] == 354310.08


def test_quadro_de_pessoal_tira_a_folha_do_modelo():
    _, inp = _roda(quadro_pessoal=[{"funcao": "x", "quantidade": 1, "salario_mensal": 2000, "tipo": "MOD"}])
    nomes = {p["nome"]: p["valor"] for p in premissas.premissas_do_modelo(inp)}
    assert not [n for n in nomes if n.startswith("Folha")]
    assert nomes["Equipe, sem encargos"] == "1 pessoa, R$ 2.000,00 por mês"


def test_notas_so_aparecem_quando_valem():
    base = " ".join(premissas.notas_do_metodo(*_roda()))
    assert "IRPJ de R$ 124.408,58" in base and "já foi descontado do VPL" in base and "IRPJ e CSLL de R$" not in base
    assert "ainda por pagar" not in base
    assert "IRPJ e CSLL de R$ 165.873,55" in " ".join(premissas.notas_do_metodo(*_roda(csll_em_caixa=True)))
    curto = " ".join(premissas.notas_do_metodo(*_roda(curva_ocupacao_capacidade=[0.5, 0.6, 0.7, 0.8])))
    assert "ainda por pagar ao banco" in curto


def test_diz_por_que_o_credito_nao_e_80_por_cento():
    r, inp = _roda()
    nota = premissas.notas_do_metodo(r, inp)[0]
    assert "R$ 224.900,92" in nota and "50,4%" in nota and "Os 80% informados" in nota
    # A conta que a frase descreve é a do motor.
    base = (inp.obras_civis_total_rs + inp.maquinas_equipamentos_total_rs) * 0.8 * 1.3
    assert base * (1 + 0.02 * 0.8) == pytest.approx(224900.92, abs=0.01)


def test_declara_o_imposto_aplicado():
    legado = " ".join(premissas.notas_do_metodo(*_roda()))
    assert "não é um regime da lei" in legado and "cobra 17% de ICMS" in legado and "ISS" not in legado
    assert "Lucro Real" in " ".join(premissas.notas_do_metodo(*_roda(regime_tributario="lucro_real")))
    servico = " ".join(premissas.notas_do_metodo(*_roda(setor="SERVICOS")))
    assert "Serviço paga ISS, que este cálculo não tem" in servico


def test_csll_ja_sai_do_caixa_no_padrao():
    """A opção "CSLL no caixa" só adia o pagamento para o ano seguinte; sem ela, a CSLL sai no próprio ano."""
    dag = FinancialViabilityDAG(Insumos())
    dag.evaluate()
    v = dag.nodes
    assert sum(v["csll"]) > 0
    for t, geracao in enumerate(v["auto_geracao_caixa"]):
        assert geracao == pytest.approx(
            v["lucro_op_liquido"][t] - v["csll"][t] + v["depreciacao"][t], abs=0.01)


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


@pytest.mark.parametrize("preco", [1.7, 1.8, 2.0])
def test_prejuizo_nao_gera_imposto_a_favor(preco):
    """A planilha devolvia dinheiro no ano de prejuízo; a lei não devolve."""
    r, inp = _roda(preco_venda_principal_kg=preco)
    dag = FinancialViabilityDAG(inp)
    dag.evaluate()
    for lucro, csll, irpj in zip(dag.nodes["lucro_op_liquido"], dag.nodes["csll"], dag.nodes["irpj"]):
        assert csll >= 0 and irpj >= 0
        if lucro <= 0:
            assert csll == irpj == 0
    assert min(r["analise_regime_tributario"]["carga_ir_csll_referencia_legado_rs"]) >= 0


def test_valores_apos_a_correcao_do_imposto():
    def vpl(**k):
        return _roda(**k)[0]["indicadores_viabilidade"]["vpl_liquido_12aa_rs"]
    assert vpl() == 354310.08
    assert vpl(preco_venda_principal_kg=1.8) == -953274.33


def test_giro_dentro_do_teto_do_fno_e_dito_com_a_fonte():
    from src import regional_policies
    r, inp = _roda()
    nota = premissas.notas_do_metodo(r, inp)[1]
    assert "R$ 51.082,89 (22,7% do financiamento)" in nota and "até 1/3 do financiamento total" in nota
    assert "está dentro" in nota and "Plano de Aplicação do FNO 2026, Banco da Amazônia, janeiro de 2026" in nota
    assert nota in regional_policies.evaluate_regional_policy_benefits(inp, r)["parecer_socioeconomico_formal"]
    assert not [a for a in r["indicadores_viabilidade"]["alertas_viabilidade"] if "Giro" in a]


def test_giro_acima_do_teto_diz_quanto_passa_e_o_que_ajustar_sem_cortar():
    from src import fno2026
    r, inp = _roda(pct_capital_giro_associado=0.8)
    g = fno2026.giro_do_resultado(r, inp)
    giro, total = r["capital_giro_detalhado"]["fco_capital_giro_associado_rs"][0], r["usos_e_fontes"]["financiamento_fomento_rs"]
    assert giro == pytest.approx(136221.03, abs=0.01)  # 80% de 170.276,29: o cálculo não cortou
    assert g["acima_do_teto"] and g["excede_rs"] == pytest.approx(giro - total / 3, abs=0.02)
    assert "O cálculo não foi cortado" in g["texto"] and "de 80% para até 51%" in g["texto"]
    assert g["alerta"] in r["indicadores_viabilidade"]["alertas_viabilidade"]
    # O ajuste sugerido resolve, e um ponto a mais não.
    for campo, acima in ((g["campo_max_pct"], False), (g["campo_max_pct"] + 1, True)):
        r2, inp2 = _roda(pct_capital_giro_associado=campo / 100)
        assert fno2026.giro_do_resultado(r2, inp2)["acima_do_teto"] is acima
        trava = r2["checkup_basa"]["travas_por_codigo"]["capital_giro_financiamento"]
        assert trava["status"] == ("NAO_CONFORME" if acima else "OK") and "1/3" in trava["criterio_oficial"]


def test_teto_do_giro_nao_depende_do_municipio_e_a_linha_rural_e_ressalvada():
    from src import fno2026
    tetos = {fno2026.giro_do_resultado(*_roda(municipio=m))["teto_pct"] for m in ("Palmas", "Araguatins", "Gurupi")}
    assert tetos == {33.33}
    assert "Em linha rural a regra é outra" in fno2026.giro_do_resultado(*_roda(setor="AGROPECUARIA"))["texto"]
    assert fno2026.giro_do_resultado(*_roda(programa_fomento="BNDES FINAME")) is None



def test_garantia_padrao_nao_passa_por_informada():
    _, inp = _roda()
    nomes = [p["nome"] for p in premissas.premissas_do_modelo(inp, {})]
    assert "Garantias citadas nos documentos" in nomes
    assert "Garantias citadas nos documentos" not in [
        p["nome"] for p in premissas.premissas_do_modelo(inp, {"garantias_oferecidas": ["Hipoteca"]})]


@pytest.mark.parametrize("taxa,juros", [(0.05, 8368.07), (0.08, 13220.32), (0.10, 16386.61), (0.15, 24076.19)])
def test_juros_do_primeiro_ano_seguem_a_taxa_do_contrato(taxa, juros):
    """Antes, 0,643% ao mês (8% ao ano) com qualquer taxa."""
    r, _ = _roda(taxa_juros_anual_pos_carencia=taxa)
    assert r["cronograma_divida"][0]["juros_fno_rs"] == juros
    mensal = sum(x["juros_rs"] for x in r["cronograma_mensal_divida"] if x["mes"] <= 12)
    assert mensal == pytest.approx(juros, abs=0.1)
    assert r["projecao_mensal"]["parametros"]["taxa_implantacao_mes"] == round((1 + taxa) ** (1 / 12) - 1, 5)


def test_folha_energia_e_ritmo_tem_campo_nas_duas_telas_com_os_valores_do_motor():
    """O valor inicial dos campos é o do motor: sem editar, o cálculo é o mesmo."""
    from pathlib import Path
    raiz = Path(__file__).resolve().parents[1]
    dart = (raiz / "apps/desenvolve_to_flutter/lib/analises/insumos.dart").read_text(encoding="utf-8")
    html = (raiz / "src/static_index.html").read_text(encoding="utf-8")
    base = Insumos()
    for campo, chave in (("folhaProducao", "folha_direta_anual_rs"), ("folhaAdm", "folha_indireta_anual_rs"),
                         ("energiaKwh", "consumo_energia_cap_plena_kwh"), ("energiaTarifa", "tarifa_energia_kwh")):
        valor = f"{getattr(base, chave):g}"
        assert f"('{campo}', '{chave}', {valor})" in dart and f"['{campo}', '{chave}', {valor}]" in html
        assert f"'{campo}': '{valor.replace('.', ',')}'" in dart and f'id="{campo}" value="{valor.replace(".", ",")}"' in html
    ritmo = ", ".join(f"{x:g}" for x in base.curva_ocupacao_capacidade)
    assert f"ritmoPadrao = <double>[{ritmo}]" in dart and f"_RITMO = [{ritmo}]" in html
    listadas = {p["nome"]: p for p in premissas.premissas_do_modelo(base, {"tarifa_energia_kwh": 0.9})}
    for nome in ("Folha de pagamento por ano, sem encargos", "Energia elétrica", "Quanto da quantidade anual é vendido em cada ano"):
        assert "Custos do ano" in listadas[nome]["onde_mudar"]
