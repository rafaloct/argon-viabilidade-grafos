"""Testes da biblioteca de casos-base do Tocantins (GET /presets/to)."""

import dataclasses

import pytest
from fastapi.testclient import TestClient
from pydantic import TypeAdapter

from src.api import app
from src.engine import MinimumViableProjectInputs
from src.presets_to import PRESETS_TO

# Campos MVPS mínimos que todo preset deve trazer para uma avaliação plausível.
REQUIRED_INPUT_FIELDS = {
    "produto_principal",
    "capacidade_instalada_anual_kg",
    "preco_venda_principal_kg",
    "subproduto_nome",
    "preco_venda_subproduto_kg",
    "curva_ocupacao_capacidade",
    "coef_materia_prima_por_kg",
    "preco_materia_prima_kg",
    "coef_mat_secundario_por_kg",
    "preco_mat_secundario_kg",
    "consumo_energia_cap_plena_kwh",
    "tarifa_energia_kwh",
    "obras_civis_total_rs",
    "maquinas_equipamentos_total_rs",
    "moveis_utensilios_total_rs",
    "aliquota_icms_vendas",
    "pct_financiamento_fomento",
    "pct_vendas_a_prazo",
    "prazo_medio_vendas_dias",
    "prazo_estoque_mp_dias",
    "prazo_estoque_ms_dias",
    "prazo_estoque_pa_dias",
    "prazo_caixa_minimo_dias",
    "prazo_fornecedores_dias",
    "municipio",
    "uf",
    "setor",
}

REQUIRED_META_FIELDS = {
    "id",
    "nome",
    "produto_principal",
    "subproduto_nome",
    "vocacao",
    "municipios_tipicos",
    "setor",
    "inputs",
    "descricao",
    "fontes",
}

_MVPS_FIELD_NAMES = {f.name for f in dataclasses.fields(MinimumViableProjectInputs)}
_ADAPTER = TypeAdapter(MinimumViableProjectInputs)


@pytest.fixture()
def client():
    return TestClient(app)


@pytest.fixture()
def presets(client):
    res = client.get("/presets/to")
    assert res.status_code == 200
    return res.json()


def test_presets_endpoint_200(client):
    res = client.get("/presets/to")
    assert res.status_code == 200
    body = res.json()
    assert body["fonte"] == "biblioteca_de_casos_base_v1"
    assert isinstance(body["presets"], list)


def test_min_presets_count(presets):
    assert len(presets["presets"]) >= 8


def test_ids_unicos(presets):
    ids = [p["id"] for p in presets["presets"]]
    assert len(ids) == len(set(ids))


def test_cada_preset_tem_metadados(presets):
    for p in presets["presets"]:
        assert REQUIRED_META_FIELDS <= set(p), p["id"]
        assert isinstance(p["municipios_tipicos"], list) and p["municipios_tipicos"]
        assert isinstance(p["fontes"], list) and p["fontes"]
        for f in p["fontes"]:
            assert {"titulo", "orgao", "url"} <= set(f)


def test_cada_preset_tem_inputs_necessarios(presets):
    for p in presets["presets"]:
        assert REQUIRED_INPUT_FIELDS <= set(p["inputs"]), p["id"]


def test_inputs_sao_campos_mvps_validos(presets):
    """Todo campo do dict 'inputs' deve existir na dataclass MVPS e validar."""
    for p in presets["presets"]:
        unknown = set(p["inputs"]) - _MVPS_FIELD_NAMES
        assert not unknown, f"{p['id']}: campos desconhecidos {unknown}"
        inp = _ADAPTER.validate_python(p["inputs"])
        assert isinstance(inp, MinimumViableProjectInputs)


def test_consistencia_preco_maior_que_custo_mp(presets):
    """Preço de venda deve cobrir o custo unitário de matéria-prima."""
    for p in presets["presets"]:
        inp = p["inputs"]
        custo_mp = inp["coef_materia_prima_por_kg"] * inp["preco_materia_prima_kg"]
        assert inp["preco_venda_principal_kg"] > custo_mp, p["id"]


def test_capex_escala_pequena_industria(presets):
    """Investimento fixo total coerente com micro/pequena indústria (~R$ 100k-1M)."""
    for p in presets["presets"]:
        inp = p["inputs"]
        capex = (
            inp.get("terreno_realizado_rs", 0)
            + inp["obras_civis_total_rs"]
            + inp["maquinas_equipamentos_total_rs"]
            + inp["moveis_utensilios_total_rs"]
            + inp.get("veiculo_total_rs", 0)
            + inp.get("instalacoes_total_rs", 0)
        )
        assert 100_000 <= capex <= 1_000_000, f"{p['id']}: CAPEX {capex:.0f}"


def test_charque_reproduz_golden_master(presets):
    """O preset charque deve reproduzir os inputs 'golden' do caso Duty Charque."""
    charque = next(p for p in presets["presets"] if p["id"] == "charque_bovino")
    inp = charque["inputs"]
    golden = MinimumViableProjectInputs()  # defaults = caso golden da planilha
    assert inp["capacidade_instalada_anual_kg"] == 2_000_000.0
    assert inp["preco_venda_principal_kg"] == 2.20
    assert inp["coef_materia_prima_por_kg"] == 1.54
    assert inp["preco_materia_prima_kg"] == 1.00
    assert inp["obras_civis_total_rs"] == golden.obras_civis_total_rs
    assert inp["maquinas_equipamentos_total_rs"] == golden.maquinas_equipamentos_total_rs
    assert inp["moveis_utensilios_total_rs"] == golden.moveis_utensilios_total_rs
    assert inp["terreno_realizado_rs"] == golden.terreno_realizado_rs
    assert inp["folha_direta_anual_rs"] == golden.folha_direta_anual_rs
    # O preset deve ser equivalente aos defaults do motor ao ser instanciado.
    inst = _ADAPTER.validate_python(inp)
    assert inst.capacidade_instalada_anual_kg == golden.capacidade_instalada_anual_kg
    assert inst.preco_venda_principal_kg == golden.preco_venda_principal_kg
    assert inst.coef_materia_prima_por_kg == golden.coef_materia_prima_por_kg


def test_preset_avalia_via_api(client, presets):
    """Cada preset deve rodar o motor (/projects/evaluate) sem erro 4xx/5xx."""
    for p in presets["presets"]:
        res = client.post("/projects/evaluate", json={"inputs": p["inputs"]})
        assert res.status_code == 200, f"{p['id']}: {res.text[:300]}"
        body = res.json()
        assert body["indicadores_viabilidade"], p["id"]
        assert body["usos_e_fontes"], p["id"]
