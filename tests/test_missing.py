"""Testes do detector de nós-raiz faltantes (human-in-the-loop mínimo)."""

import pytest

from src.engine import detect_missing_human_inputs

FULL_PAYLOAD = {
    "cnpj_ou_cpf": "00.000.000/0001-00",
    "produto_principal": "Charque (kg)",
    "capacidade_instalada_anual_kg": 2_000_000.0,
    "preco_venda_principal_kg": 2.20,
    "coeficientes_insumos": {"mp": 1.54},
    "orcamento_capex": {"maquinas": 78_623.50},
    "quadro_pessoal": {"diretos": 5},
}


def test_empty_payload_returns_seven_missing():
    missing = detect_missing_human_inputs({})
    assert len(missing) == 7
    assert all("node_id" in m and "pergunta_ao_usuario" in m for m in missing)


def test_full_payload_returns_empty():
    assert detect_missing_human_inputs(FULL_PAYLOAD) == []


@pytest.mark.parametrize("falsy", ["", [], {}, None])
def test_falsy_values_count_as_missing(falsy):
    payload = dict(FULL_PAYLOAD)
    payload["cnpj_ou_cpf"] = falsy
    missing = detect_missing_human_inputs(payload)
    assert [m["node_id"] for m in missing] == ["cnpj_ou_cpf"]


def test_mvps_payload_derives_logical_composites():
    """dataclasses.asdict(MinimumViableProjectInputs) deve resolver os compostos."""
    import dataclasses

    from src.engine import MinimumViableProjectInputs

    mvps = dataclasses.asdict(MinimumViableProjectInputs())
    missing = detect_missing_human_inputs(mvps)
    # Somente cnpj_ou_cpf (default "") permanece pendente.
    assert [m["node_id"] for m in missing] == ["cnpj_ou_cpf"]


def test_partial_mvps_keeps_composites_missing():
    payload = {
        "cnpj_ou_cpf": "123",
        "produto_principal": "X",
        "capacidade_instalada_anual_kg": 1,
        "preco_venda_principal_kg": 1,
        "coef_materia_prima_por_kg": 1.5,  # demais componentes ausentes
    }
    missing = detect_missing_human_inputs(payload)
    assert [m["node_id"] for m in missing] == [
        "coeficientes_insumos",
        "orcamento_capex",
        "quadro_pessoal",
    ]
