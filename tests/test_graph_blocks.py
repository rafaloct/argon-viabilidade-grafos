"""FILA-CYTO-01 — blocos contábeis do grafo (compound nodes Cytoscape +
CoSE) e upstream trace ("explique este número").

Contratos travados neste arquivo:

1. Todo nó do payload de ``build_graph_payload`` carrega ``block`` válido do
   catálogo ``GRAPH_BLOCKS``; o payload emite ``blocks`` somente com blocos
   usados, na ordem do catálogo.
2. ``upstream_subgraph`` devolve só o subgrafo ancestral (o nó + antecessores
   transitivos + arestas internas) — espelho backend do filtro JS.
3. ``POST /projects/graph/trace``: 200 com subgrafo coerente e contagens no
   summary; 404 em ``node_key`` inexistente.
4. Wiring JS do ``static_index.html``: modo ``grouped`` cria compound parent
   ``blk_*`` + layout ``cose``; ``renderTraceView``/``computeAncestors`` e o
   gatilho "Explique este número" existem e estão ligados.
"""

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.api import app
from src.engine import (
    FinancialViabilityDAG,
    GRAPH_BLOCKS,
    MinimumViableProjectInputs,
    graph_node_block,
    upstream_subgraph,
)

STATIC_INDEX = Path(__file__).resolve().parents[1] / "src" / "static_index.html"


@pytest.fixture(scope="module")
def client():
    return TestClient(app)


@pytest.fixture(scope="module")
def graph_payload():
    inp = MinimumViableProjectInputs()
    dag = FinancialViabilityDAG(inp)
    result = dag.evaluate()
    return dag.build_graph_payload(result)


@pytest.fixture(scope="module")
def html() -> str:
    return STATIC_INDEX.read_text(encoding="utf-8")


def _fn_body(html: str, name: str) -> str:
    """Extrai o corpo aproximado de ``function name(...) { ... }``."""
    m = re.search(rf"function {name}\s*\([^)]*\)\s*\{{", html)
    assert m, f"função {name} não encontrada no static_index.html"
    start = m.end()
    depth, i = 1, start
    while i < len(html) and depth:
        if html[i] == "{":
            depth += 1
        elif html[i] == "}":
            depth -= 1
        i += 1
    return html[start : i - 1]


# ---------------------------------------------------------------------------
# Bloco contábil por nó (compound nodes)
# ---------------------------------------------------------------------------


def test_todos_nos_tem_bloco_valido(graph_payload):
    for n in graph_payload["nodes"]:
        assert n["block"] in GRAPH_BLOCKS, (
            f"nó {n['node_key']} com block inválido: {n['block']}"
        )


def test_nenhum_no_fica_sem_classificacao(graph_payload):
    sem_bloco = [n["node_key"] for n in graph_payload["nodes"] if n["block"] == "outros"]
    assert sem_bloco == [], f"nós sem bloco contábil: {sem_bloco}"


def test_blocks_emitidos_so_os_usados_na_ordem_do_catalogo(graph_payload):
    used = {n["block"] for n in graph_payload["nodes"]}
    emitted = [b["id"] for b in graph_payload["blocks"]]
    assert emitted == [bid for bid in GRAPH_BLOCKS if bid in used]
    for b in graph_payload["blocks"]:
        assert b["titulo"] == GRAPH_BLOCKS[b["id"]]


def test_classificador_cobre_nos_opt_in_e_temas():
    # Nós que só existem em cenários opt-in (IVA dual / ICMS-ST) nunca podem
    # cair em 'outros' quando emitidos.
    for key in (
        "iva_debito",
        "iva_credito_entradas",
        "iva_credito_apropriar",
        "icms_st_a_recolher",
        "icms_transicao_part",
        "pis_cofins_part",
    ):
        assert graph_node_block(key) == "tributos_iva", key
    assert graph_node_block("enquadramento_banco") == "enquadramento"
    assert graph_node_block("vpl_liquido") == "indicadores_vpl_tir"
    assert graph_node_block("peo_rs") == "equilibrio_peo_pef"
    assert graph_node_block("servico_divida") == "financiamento_divida"
    assert graph_node_block("dividas_existentes_scr") == "societario_garantias"
    assert graph_node_block("obras_civis_total_rs") == "investimento_capex"
    assert graph_node_block("necessidades_giro") == "capital_giro"
    assert graph_node_block("folha_direta_anual_rs") == "pessoal_encargos"
    assert graph_node_block("lucro_liquido") == "dre_resultado"
    # Nome futuro desconhecido cai em 'outros' (visível, nunca mal alocado).
    assert graph_node_block("no_futuro_qualquer") == "outros"


# ---------------------------------------------------------------------------
# upstream_subgraph — filtro backend do modo "explique este número"
# ---------------------------------------------------------------------------


def test_upstream_subgraph_unitario():
    payload = {
        "nodes": [{"node_key": k} for k in "abcdef"],
        "edges": [
            {"source_node_key": "a", "target_node_key": "b"},
            {"source_node_key": "b", "target_node_key": "c"},
            {"source_node_key": "d", "target_node_key": "c"},
            {"source_node_key": "c", "target_node_key": "e"},
            {"source_node_key": "e", "target_node_key": "f"},
        ],
    }
    sub = upstream_subgraph(payload, "c")
    keys = {n["node_key"] for n in sub["nodes"]}
    # a→b→c←d: e e f são a jusante e ficam fora.
    assert keys == {"a", "b", "c", "d"}
    assert all(
        e["source_node_key"] in keys and e["target_node_key"] in keys
        for e in sub["edges"]
    )
    assert len(sub["edges"]) == 3

    sub_leaf = upstream_subgraph(payload, "a")
    assert {n["node_key"] for n in sub_leaf["nodes"]} == {"a"}
    assert sub_leaf["edges"] == []


def test_trace_endpoint_vpl_so_ancestrais(client):
    resp = client.post(
        "/projects/graph/trace", json={"inputs": {}, "node_key": "vpl_liquido"}
    )
    assert resp.status_code == 200
    data = resp.json()
    anc = {n["node_key"] for n in data["graph"]["nodes"]}
    # Linhagem do VPL presente…
    for esperado in ("vpl_liquido", "vp_fluxos_descontados", "fluxo_descontado", "saldo_caixa"):
        assert esperado in anc, esperado
    # …e nada a jusante/paralelo: TIR, ponto de equilíbrio e enquadramentos
    # não alimentam o VPL.
    for ausente in ("tir_anual_6y", "peo_rs", "enquadramento_banco"):
        assert ausente not in anc, ausente
    # Arestas internas: os dois extremos pertencem ao subgrafo.
    for e in data["graph"]["edges"]:
        assert e["source_node_key"] in anc
        assert e["target_node_key"] in anc
    s = data["summary"]
    assert s["ancestor_nodes"] == len(anc)
    assert s["ancestor_edges"] == len(data["graph"]["edges"])
    assert 0 < s["ancestor_nodes"] < s["total_nodes"]
    # Bloco contábil acompanha cada nó do subgrafo (compound no trace/JS).
    for n in data["graph"]["nodes"]:
        assert n["block"] in GRAPH_BLOCKS


def test_trace_endpoint_input_root_retorna_so_o_proprio_no(client):
    resp = client.post(
        "/projects/graph/trace", json={"inputs": {}, "node_key": "uf"}
    )
    assert resp.status_code == 200
    data = resp.json()
    assert {n["node_key"] for n in data["graph"]["nodes"]} == {"uf"}
    assert data["graph"]["edges"] == []


def test_trace_endpoint_no_inexistente_e_404(client):
    resp = client.post(
        "/projects/graph/trace",
        json={"inputs": {}, "node_key": "no_que_nao_existe"},
    )
    assert resp.status_code == 404


def test_trace_endpoint_respeita_inputs(client):
    # O trace usa os inputs do request (grafo de outro projeto → mesma
    # topologia; valida que o endpoint não serve grafo cacheado/global).
    resp = client.post(
        "/projects/graph/trace",
        json={"inputs": {"municipio": "Araguaína"}, "node_key": "enquadramento_banco"},
    )
    assert resp.status_code == 200
    data = resp.json()
    anc = {n["node_key"] for n in data["graph"]["nodes"]}
    assert anc == {"enquadramento_banco", "uf"}


# ---------------------------------------------------------------------------
# Wiring JS — modo grouped (compound + CoSE) e "explique este número"
# ---------------------------------------------------------------------------


def test_js_botao_e_layout_grouped(html):
    assert 'id="btnGraphGrouped"' in html
    assert "renderGraphView('grouped')" in html
    body = _fn_body(html, "renderGraphView")
    assert "name: 'cose'" in body
    assert "node:parent" in body


def test_js_compound_parents_por_bloco(html):
    body = _fn_body(html, "buildCyElements")
    assert "blk_" in body
    assert "data.parent" in body
    assert "blocks" in body or "blockTitulo" in body


def test_js_trace_upstream_e_banner(html):
    assert 'id="traceBanner"' in html
    assert "exitTraceView" in html
    body = _fn_body(html, "renderTraceView")
    assert "computeAncestors" in body
    assert "trace-target" in body
    assert "traceBanner" in body


def test_js_gatilho_explique_este_numero(html):
    body = _fn_body(html, "showNodeDetails")
    assert "Explique este número" in body
    assert "renderTraceView(" in body
    # Guarda: toque numa caixa de bloco não abre detalhes de nó.
    render = _fn_body(html, "renderGraphView")
    assert "isParent()" in render


def test_js_busca_nao_apaga_caixas_de_bloco(html):
    body = _fn_body(html, "filterGraphNodes")
    assert "ancestors()" in body
    assert "isParent()" in body
