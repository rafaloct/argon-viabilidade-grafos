"""Gera o fixture de paridade antigo × Flutter do mapa de dependências.

Fonte: ``src/engine.py`` (motor Python antigo, FILA-CYTO-01). Saída:
``test/fixtures/grafo_paridade.json`` com o grafo (nós, tipo, bloco, arestas,
blocos usados) das entradas sintéticas padrão e o subgrafo ancestral de cada
KPI terminal, calculado por ``upstream_subgraph`` do motor antigo. O teste
``test/grafo_paridade_test.dart`` compara isso com ``Dependencias.linhagem``.

Uso, na raiz do repositório:  python apps/desenvolve_to_flutter/tool/gerar_grafo_paridade.py
Com ``--check`` só compara e sai com código 1 se algo mudou.
Dados: somente as entradas sintéticas padrão de ``MinimumViableProjectInputs``.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]
APP = RAIZ / "apps" / "desenvolve_to_flutter"
sys.path.insert(0, str(RAIZ))

from src import engine

SAIDA_FIXTURE = APP / "test" / "fixtures" / "grafo_paridade.json"


def gerar_fixture() -> str:
    dag = engine.FinancialViabilityDAG(engine.MinimumViableProjectInputs())
    payload = dag.build_graph_payload(dag.evaluate())
    nos = [
        {"node_key": n["node_key"], "node_type": n["node_type"], "block": n["block"]}
        for n in payload["nodes"]
    ]
    arestas = [
        {
            "source_node_key": e["source_node_key"],
            "target_node_key": e["target_node_key"],
        }
        for e in payload["edges"]
    ]
    terminais = sorted(n["node_key"] for n in nos if n["node_type"] == "TERMINAL_KPI")
    rastreios = {
        chave: sorted(
            n["node_key"] for n in engine.upstream_subgraph(payload, chave)["nodes"]
        )
        for chave in terminais
    }
    dados = {
        "_origem": "src/engine.py build_graph_payload + upstream_subgraph, entradas sintéticas padrão",
        "graph": {"nodes": nos, "edges": arestas, "blocks": payload["blocks"]},
        "traces": rastreios,
    }
    return (
        json.dumps(dados, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        + "\n"
    )


def main() -> int:
    texto = gerar_fixture()
    if "--check" in sys.argv:
        if (
            not SAIDA_FIXTURE.exists()
            or SAIDA_FIXTURE.read_text(encoding="utf-8") != texto
        ):
            print(
                "Fixture desatualizado em relação ao motor antigo:",
                SAIDA_FIXTURE.relative_to(RAIZ),
            )
            return 1
        print("Paridade do grafo em dia.")
        return 0
    SAIDA_FIXTURE.write_text(texto, encoding="utf-8")
    print("escrito", SAIDA_FIXTURE.relative_to(RAIZ))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
