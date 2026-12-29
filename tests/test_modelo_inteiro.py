"""O modelo de referência escolhido na tela da equipe vai inteiro para o cálculo.

Antes, só 15 dos 42 dados chegavam; no lugar dos outros valiam os do charque, e nove dos
dez modelos saíam de 1,5 a 5,4 vezes melhores do que são.
"""

import json
import re

import pytest

from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs
from src.presets_to import PRESETS_TO
from test_login_equipe import HTML, _funcao, _roda_js

# O que a tela mostra e a pessoa pode mudar: preenchido como `applyTrilhaPreset` faz.
_CAMPOS = {
    "razaoSocial": "razao_social", "municipio": "municipio", "setor": "setor", "produtoPrincipal": "produto_principal",
    "subprodutoNome": "subproduto_nome", "precoVendaSubproduto": "preco_venda_subproduto_kg",
    "vetor2045": "vetor_tocantins_2045_code", "maquinas": "maquinas_equipamentos_total_rs",
    "obras": "obras_civis_total_rs", "moveis": "moveis_utensilios_total_rs", "terrenoRealizado": "terreno_realizado_rs",
    "capacidade": "capacidade_instalada_anual_kg", "precoVenda": "preco_venda_principal_kg",
    "precoMP": "preco_materia_prima_kg", "coefMP": "coef_materia_prima_por_kg",
}
_FIXOS = {"cnpjCpf": "", "pctFinanciamento": "80", "taxaJuros": "8", "pctGiroAssociado": "30", "aliquotaICMS": "17",
          "folhaProducao": "", "folhaAdm": "", "energiaKwh": "", "energiaTarifa": "",
          "aliquotaPIS": "2,65", "regimeTributario": "legado", "regimeConsumo": "legado", "metodoTma": "fixo"}


def _pedido(inputs, depois=""):
    campos = {**{i: inputs.get(k) if inputs.get(k) is not None else "" for i, k in _CAMPOS.items()}, **_FIXOS}
    return _roda_js(
        "let _doModelo = {}, ritmo = []; const socioDeclarado = () => ({});\n"
        # Os campos do ritmo de venda são criados pela tela: aqui, um por ano, com o valor escrito.
        + "const html = (_, ...v) => v.join('|') + ';';\n"
        + re.search(r"const _CUSTOS = .*?const _ritmoDoModelo = [^\n]*\n", HTML, re.S)[0]
        + "".join(_funcao(f) for f in ("_custoDoModelo", "_preencheCustos", "_custosEditados")) + re.search(r"const _MILHARES = .*?;", HTML)[0] + _funcao("lerNumero") + _funcao("numeroNoCampo") + _funcao("_pctCampo")
        + "const _escolheRegime = v => { els.regimeTributario.value = v; };\n"
        + "let _reaberto = null;\n" + _funcao("_usaDadosDoModelo") + _funcao("getSimulatorInputs") + _funcao("_lerFormulario")
        + f"const bruto = {json.dumps(campos)}, els = {{}};\n"
        "for (const k in bruto) els[k] = {value: k in %s ? bruto[k] : numeroNoCampo(bruto[k])};\n" % json.dumps(_FIXOS)
        + "els.ritmoCampos = {set innerHTML(t) { ritmo = t.split(';').filter(Boolean).map(x => ({value: x.split('|')[1]})); }};\n"
        "const document = {getElementById: i => els[i] || null, querySelectorAll: q => q.includes('ritmo-ano') ? ritmo : []};\n"
        "_preencheCustos();\n"
        f"_usaDadosDoModelo({json.dumps(inputs)}); {depois} console.log(JSON.stringify(getSimulatorInputs()));")


def _vpl(i):
    campos = MinimumViableProjectInputs.__dataclass_fields__
    r = FinancialViabilityDAG(MinimumViableProjectInputs(**{k: v for k, v in i.items() if k in campos})).evaluate(
        include_stress=False)
    return r["indicadores_viabilidade"]["vpl_liquido_12aa_rs"]


@pytest.mark.parametrize("modelo", PRESETS_TO, ids=lambda m: m["id"])
def test_modelo_da_o_mesmo_vpl_na_tela_e_no_motor(modelo):
    # O regime do modelo não passa: a tela espera a escolha da pessoa.
    assert "regime_tributario" not in _pedido(modelo["inputs"])
    regime = modelo["inputs"].get("regime_tributario", "legado")
    pedido = _pedido(modelo["inputs"], f"els.regimeTributario.value = '{regime}';")
    assert _vpl(pedido) == _vpl(modelo["inputs"])


def test_o_que_a_pessoa_muda_vale_mais_que_o_modelo():
    tilapia = next(m["inputs"] for m in PRESETS_TO if m["id"] == "piscicultura_tilapia")
    assert _pedido(tilapia)["aliquota_icms_vendas"] == 0
    assert _pedido(tilapia, "els.aliquotaICMS.value = '12';")["aliquota_icms_vendas"] == 0.12
    solto = _pedido(tilapia, "_usaDadosDoModelo(null);")
    assert "quadro_pessoal" not in solto and solto["aliquota_icms_vendas"] == 0.17


def test_folha_energia_e_ritmo_so_vao_no_pedido_quando_mudam():
    queijo = next(m["inputs"] for m in PRESETS_TO if m["id"] == "queijo_coalho")
    igual = _pedido(queijo)
    assert igual["quadro_pessoal"] == queijo["quadro_pessoal"] and "folha_direta_anual_rs" not in igual
    assert igual["curva_ocupacao_capacidade"] == queijo["curva_ocupacao_capacidade"]
    muda = _pedido(queijo, "els.folhaProducao.value = '200.000,00'; els.energiaTarifa.value = '0'; ritmo[0].value = '30';")
    assert "quadro_pessoal" not in muda and muda["folha_direta_anual_rs"] == 200000
    assert muda["folha_indireta_anual_rs"] == 13 * 2 * 2400
    assert muda["tarifa_energia_kwh"] == 0 and muda["curva_ocupacao_capacidade"][:2] == [0.3, 0.55]
    assert _vpl({**igual, "regime_tributario": "legado"}) != _vpl({**muda, "regime_tributario": "legado"})


def test_projeto_reaberto_mantem_o_que_ninguem_mexeu_e_aceita_o_que_mudou():
    """O pedido sai do que foi salvo, até o que não tem campo; só muda o que a pessoa mudou."""
    salvo = {**next(m["inputs"] for m in PRESETS_TO if m["id"] == "queijo_coalho"), "uf": "GO", "encargos_sociais_pct": 0.55,
             "regime_tributario": "legado", "pct_financiamento_fomento": 0.777777777}
    abre = "_reaberto = {salvo: %s, foto: _lerFormulario()}; " % json.dumps(salvo)
    assert _pedido(salvo, abre) == salvo
    muda = _pedido(salvo, abre + "els.precoVenda.value = '40'; els.regimeTributario.value = 'lucro_real';")
    assert muda == {**salvo, "preco_venda_principal_kg": 40, "regime_tributario": "lucro_real"}


def test_subproduto_sem_valor_no_modelo_continua_zero():
    """Na tilápia, zero virava R$ 0,05 no passo a passo e o VPL subia R$ 13.505."""
    precos = _roda_js(
        re.search(r"const _MILHARES = .*?;", HTML)[0] + _funcao("lerNumero") + _funcao("numeroNoCampo")
        + _funcao("_precoSubproduto")
        + "console.log(JSON.stringify(['0', numeroNoCampo(0), '0,15', '', undefined].map(_precoSubproduto)));")
    assert precos == [0, 0, 0.15, 0.05, 0.05]
    assert "_precoSubproduto((precoSubEl || {}).value)" in _funcao("trilhaSyncToEngine")
