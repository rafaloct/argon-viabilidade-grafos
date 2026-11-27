"""Testes do payload de persistência do grafo (FinancialViabilityDAG.build_graph_payload)."""

import dataclasses
import json

from src.engine import (
    GRAPH_DEP_ALIASES,
    FinancialViabilityDAG,
    MinimumViableProjectInputs,
)


def _dag_and_payload(corrigido: bool = True):
    dag = FinancialViabilityDAG(
        MinimumViableProjectInputs(corrigir_bugs_planilha_legada=corrigido)
    )
    result = dag.evaluate()
    return dag, dag.build_graph_payload(result)


def _by_key(payload):
    return {n["node_key"]: n for n in payload["nodes"]}


def test_payload_topology_sanity():
    dag, payload = _dag_and_payload()
    nodes, edges = payload["nodes"], payload["edges"]
    keys = {n["node_key"] for n in nodes}

    assert len(keys) == len(nodes), "node_key duplicado no payload"
    assert all(e["source_node_key"] in keys and e["target_node_key"] in keys for e in edges)
    assert all(e["source_node_key"] != e["target_node_key"] for e in edges)
    edge_pairs = {(e["source_node_key"], e["target_node_key"]) for e in edges}
    assert len(edge_pairs) == len(edges), "aresta duplicada no payload"
    assert all(e["edge_relation"] == "FEEDS_INTO" for e in edges)
    assert len(nodes) > 100
    assert len(edges) > 200


def test_payload_node_types():
    dag, payload = _dag_and_payload()
    by_key = _by_key(payload)

    input_roots = {k for k, n in by_key.items() if n["node_type"] == "INPUT_ROOT"}
    field_names = {f.name for f in dataclasses.fields(MinimumViableProjectInputs)}
    non_node_deps = {dep for dep, _ in dag.edges} - set(dag.nodes)
    expected_roots = field_names | non_node_deps
    assert input_roots == expected_roots
    assert len(input_roots) == len(field_names) + len(
        {d for d in non_node_deps if d not in field_names}
    )

    legal = {k for k, n in by_key.items() if n["node_type"] == "LEGAL_RULE"}
    assert legal == {"enquadramento_porte", "enquadramento_fundo", "enquadramento_banco"}

    terminals = {k for k, n in by_key.items() if n["node_type"] == "TERMINAL_KPI"}
    # FILA-MENSAL-01: projecao_mensal passa a consumir vpl_liquido e
    # tir_periodo_6y na reconciliação — eles viram INTERMEDIATE e a camada
    # mensal é o novo sumidouro terminal.
    assert {"peo_rs", "pef_rs", "projecao_mensal"} <= terminals
    assert by_key["vpl_liquido"]["node_type"] == "INTERMEDIATE"

    # INPUT_ROOTs nunca são TERMINAL_KPI e raiz de campo carrega valor real
    assert not (input_roots & terminals)
    assert by_key["uf"]["node_value"]["value"] == "TO"
    assert by_key["razao_social"]["node_value"]["value"]
    alias_root = next(iter({d for d in non_node_deps if d in GRAPH_DEP_ALIASES}))
    assert by_key[alias_root]["node_value"] == {"value": None}


def test_payload_node_value_shape_and_json():
    _, payload = _dag_and_payload()
    for node in payload["nodes"]:
        assert isinstance(node["node_value"], dict)
        assert set(node["node_value"]) == {"value"}
        assert node["node_type"] in {"INPUT_ROOT", "INTERMEDIATE", "TERMINAL_KPI", "LEGAL_RULE"}
    json.dumps(payload)  # deve ser serializável para jsonb


def test_payload_intermediate_values_match_engine():
    dag, payload = _dag_and_payload()
    by_key = _by_key(payload)
    assert by_key["rob"]["node_value"]["value"] == dag.nodes["rob"]
    assert by_key["vpl_liquido"]["node_value"]["value"] == dag.nodes["vpl_liquido"]
    assert by_key["enquadramento_porte"]["node_value"]["value"]


def test_payload_legacy_mode_also_builds():
    _, payload = _dag_and_payload(corrigido=False)
    assert len(payload["nodes"]) > 100
    assert len(payload["edges"]) > 200
