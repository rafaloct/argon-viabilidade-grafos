"""Testes do endpoint de Grafo Topológico para o visualizador Cytoscape.js (Milestone M12)."""

from fastapi.testclient import TestClient
from src.api import app


def test_projects_graph_endpoint():
    client = TestClient(app)
    resp = client.post("/projects/graph", json={"inputs": {}})
    assert resp.status_code == 200
    data = resp.json()

    assert "summary" in data
    assert data["summary"]["total_nodes"] > 100
    assert data["summary"]["total_edges"] > 100
    assert data["summary"]["vpl_liquido_rs"] > 0

    assert "graph" in data
    graph = data["graph"]
    assert "nodes" in graph
    assert "edges" in graph
    assert len(graph["nodes"]) == data["summary"]["total_nodes"]
    assert len(graph["edges"]) == data["summary"]["total_edges"]

    # Validação dos tipos de nós
    node_types = {n["node_type"] for n in graph["nodes"]}
    assert "INPUT_ROOT" in node_types
    assert "INTERMEDIATE" in node_types
    assert "TERMINAL_KPI" in node_types
    assert "LEGAL_RULE" in node_types
