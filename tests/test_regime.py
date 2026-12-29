"""O regime tributário é escolha da pessoa: sem ela não há cálculo na tela nem projeto salvo,
e todo documento diz qual foi. Nenhuma conta muda por causa disto."""

import json
import re
from pathlib import Path

import openpyxl
import pytest
from fastapi.testclient import TestClient
from test_login_equipe import HTML, _funcao, _roda_js

from src import ai_flows, api, documents, export_xlsx, regimes
from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs as Insumos

APP = (Path(__file__).resolve().parents[1] / "apps/desenvolve_to_flutter/lib/analises/opcoes.dart").read_text(encoding="utf-8")
cliente = TestClient(api.app)
VPL = {"legado": 417339.34, "lucro_real": 527800.83, "lucro_presumido": 538300.24, "simples_anexo_ii": 326792.65}


def _calcula(**inputs):
    r = cliente.post("/projects/evaluate", json={"inputs": inputs})
    assert r.status_code == 200, r.text
    return r.json()


@pytest.mark.parametrize("codigo", list(regimes.NOMES))
def test_cada_regime_calcula_como_antes_e_e_declarado(codigo):
    r = _calcula(regime_tributario=codigo)
    assert r["indicadores_viabilidade"]["vpl_liquido_12aa_rs"] == VPL[codigo]
    assert r["regime_tributario"] == {"codigo": codigo, "nome": regimes.NOMES[codigo], "escolhido": True}
    assert any(regimes.NOMES[codigo] in n for n in r["transparencia"]["metodo"])
    inp = api._parse_inputs({"regime_tributario": codigo})
    declarado = f"Regime tributário: {regimes.NOMES[codigo]}"
    for definitivo in (False, True):
        assert declarado in documents._pdf_lines(r, inp, definitivo)
    for pagina in (documents.render_carta_consulta(r, inp), documents.render_projeto_definitivo(r, inp)):
        assert regimes.NOMES[codigo] in pagina and "não foi escolhido" not in pagina
    aba = openpyxl.load_workbook(export_xlsx.generate_viability_xlsx(r, inp))["1. Resumo Executivo"]
    assert regimes.NOMES[codigo] in [c.value for l in aba.iter_rows() for c in l]
    memorial = cliente.post("/ai/narrative-preview", json={"inputs": {"regime_tributario": codigo}, "kind": "carta_consulta"})
    assert f"Regime tributário usado no cálculo: {regimes.NOMES[codigo]}." in memorial.text


def test_sem_escolha_o_calculo_diz_que_ninguem_escolheu():
    r = _calcula()
    assert r["regime_tributario"]["escolhido"] is False
    assert "o regime não foi escolhido" in " ".join(r["transparencia"]["metodo"])


def test_projeto_antigo_declara_o_padrao_e_mantem_o_resultado():
    """Salvo antes: o resultado guardado não tem o bloco, e o documento não finge que houve escolha."""
    inp = Insumos()
    antigo = FinancialViabilityDAG(inp).evaluate()
    pdf = "\n".join(documents._pdf_lines(antigo, api._hydrate_stored_inputs({"regime_tributario": "legado"}), False))
    assert "o regime não foi escolhido" in pdf and "417.339,34" in pdf


@pytest.mark.parametrize("inputs", [{}, {"regime_tributario": ""}, {"regime_tributario": "outro"}])
def test_salvar_e_atualizar_exigem_o_regime(inputs, monkeypatch):
    gravou = []
    monkeypatch.setattr(api.db, "get_client", lambda: gravou.append(1))
    with pytest.raises(api.HTTPException) as e:
        api.projects_evaluate(api.EvaluateRequest(inputs=inputs), persist=True, persist_graph=False, ctx=None)
    assert e.value.status_code == 422 and "Escolha o regime tributário" in e.value.detail and gravou == []
    assert "_exige_regime(body)" in Path(api.__file__).read_text(encoding="utf-8").split("def atualizar_projeto(")[1].split("\n@app.")[0]


def test_salvo_guarda_o_regime():
    corpo = api.EvaluateRequest(inputs={"regime_tributario": "lucro_presumido"})
    inp, _, result = api._avaliar(corpo)
    linha = api._linha_do_projeto(corpo, inp, result)
    assert linha["mvps_inputs"]["regime_tributario"] == "lucro_presumido"
    assert linha["calculated_kpis"]["regime_tributario"]["escolhido"] is True


@pytest.mark.parametrize("inputs,trecho", [
    ({"regime_tributario": "simples_anexo_ii", "setor": "SERVICOS"}, "Serviço usa o Anexo III, IV ou V"),
    ({"regime_tributario": "simples_anexo_ii", "setor": "COMERCIO"}, "Comércio usa o Anexo I"),
    ({"regime_tributario": "simples_anexo_ii", "preco_venda_principal_kg": 4}, "acima do limite de R$ 4,8 milhões"),
    ({"regime_tributario": "lucro_presumido", "setor": "SERVICOS"}, "sobre 32% da receita, a base dos serviços em geral"),
    ({"regime_tributario": "lucro_presumido", "preco_venda_principal_kg": 4}, "a base do Presumido sobe 10%"),
    ({"regime_tributario": "lucro_presumido", "preco_venda_principal_kg": 60}, "acima do limite de R$ 78 milhões"),
    ({"regime_tributario": "lucro_real", "setor": "SERVICOS"}, "Serviço paga ISS, que este cálculo não tem"),
])
def test_diz_o_que_o_motor_nao_tem(inputs, trecho):
    assert trecho in " ".join(_calcula(**inputs)["transparencia"]["metodo"])
    assert trecho not in " ".join(_calcula(regime_tributario=inputs["regime_tributario"])["transparencia"]["metodo"])


def test_simples_nao_diz_que_cobra_icms_por_fora():
    assert "de ICMS sobre a venda" not in " ".join(_calcula(regime_tributario="simples_anexo_ii")["transparencia"]["metodo"])


def test_as_duas_telas_usam_as_mesmas_frases_sem_recomendar():
    app = re.sub(r"'\s*\n\s*'", "", APP).replace("\\$", "$")
    for codigo, nome in regimes.NOMES.items():
        assert app.count(nome) == 1 and HTML.count(f'<option value="{codigo}">{nome}</option>') == 1
        assert regimes.PARA_QUEM[codigo] in app and HTML.count(regimes.PARA_QUEM[codigo]) == 2
    textos = " ".join([*regimes.NOMES.values(), *regimes.PARA_QUEM.values()]).lower()
    assert not re.search(r"recomend|melhor|ideal|vantaj", textos)


def test_resultado_da_equipe_declara_o_regime():
    corpo = _funcao("renderTrilhaResult")
    assert "<b>Regime tributário:</b> ${regime.nome}" in corpo and "não foi escolhido" in corpo


def test_equipe_abre_sem_regime_e_nao_calcula():
    assert '<option value="" selected>Escolha o regime…</option>' in HTML
    assert not re.search(r'name="trilhaRegime"[^>]*checked', HTML)
    abertura = HTML.split("window.addEventListener('DOMContentLoaded', () => {")[-1].split("\n    });")[0]
    assert "evaluateProject" not in abertura and "_escolheRegime('')" in abertura
    r = _roda_js("""
    const pedidos = [], avisos = []; let regime = '';
    const alert = m => avisos.push(m), PEDE_REGIME = 'Escolha o regime', _regime = () => regime;
    const fetch = async u => { pedidos.push(u); return {ok: false}; }, fetchJsonWithRetry = fetch;
    const document = {querySelectorAll: () => [], getElementById: () => ({value: '1'})};
    let graphDataCache = null, lastEvaluatedResult; const getSimulatorInputs = () => ({}), _recusaNumeroIlegivel = () => false;
    """ + "".join(_funcao(f) for f in ("_recusaSemRegime", "evaluateProject", "trilhaFinish", "runSensitivityAnalysis",
                                        "runMonteCarlo", "ensureGraphData", "exportXLSXFromSimulator", "exportGoogleDoc",
                                        "requestAgencyDispatch")) + """
    (async () => {
      for (const f of [evaluateProject, trilhaFinish, runSensitivityAnalysis, runMonteCarlo, exportXLSXFromSimulator,
                       () => exportGoogleDoc('x'), requestAgencyDispatch]) await f();
      const erro = await ensureGraphData().catch(e => e.message);
      console.log(JSON.stringify({pedidos, avisos: avisos.length, erro}));
    })();""")
    assert r == {"pedidos": [], "avisos": 7, "erro": "Escolha o regime"}


@pytest.mark.parametrize("preco,trecho", [
    (2.20, "Alta Solvência"), (2.05, "paga a dívida, mas sem a folga exigida"), (1.80, "Em Análise de Risco")])
def test_solvencia_olha_o_pior_ano(preco, trecho):
    s = _calcula(preco_venda_principal_kg=preco)["solvencia_bancaria"]
    assert trecho in s["parecer_solvencia_comite"]
    if "Alta Solvência" in s["parecer_solvencia_comite"]:
        assert s["politica"]["dscr_minimo_observado"] >= s["politica"]["piso_dscr"]


def test_capim_dourado_nao_e_elogiado_com_ano_que_nao_paga():
    modelo = next(m["inputs"] for m in cliente.get("/presets/to").json()["presets"] if m["id"] == "capim_dourado_artesanato")
    r = _calcula(**modelo)
    assert "não paga a dívida" in r["solvencia_bancaria"]["parecer_solvencia_comite"]
    assert r["indicadores_viabilidade"]["vpl_liquido_12aa_rs"] == 304154.75


def test_presumido_em_servico_usa_a_base_de_32_por_cento():
    """Lei nº 9.249/1995, arts. 15 e 20. Antes, 8% e 12%, as bases de comércio e indústria."""
    r = _calcula(regime_tributario="lucro_presumido", setor="SERVICOS")
    dre = r["dre_detalhada"]
    receita = r["projecao_anual"]["rob_rs"][0]
    assert dre["csll_rs"][0] == round(receita * 0.32 * 0.09, 2)
    assert dre["irpj_rs"][0] == round(receita * 0.32 * 0.15 + (receita * 0.32 - 240000) * 0.10, 2)
    assert r["analise_regime_tributario"]["irpj_csll_lucro_presumido_rs"][0] == pytest.approx(
        dre["csll_rs"][0] + dre["irpj_rs"][0], abs=0.02)
    for setor in ("INDUSTRIA", "COMERCIO", "AGROPECUARIA"):
        outro = _calcula(regime_tributario="lucro_presumido", setor=setor)["dre_detalhada"]
        assert outro["csll_rs"][0] == round(receita * 0.12 * 0.09, 2)
    assert "escolha o setor Serviços" in " ".join(
        _calcula(regime_tributario="lucro_presumido", setor="INOVACAO_CTI")["transparencia"]["metodo"])
