"""Gera a tabela de blocos do grafo em Dart e o fixture de paridade antigo × Flutter.

Fonte única: ``src/engine.py`` (motor Python antigo, FILA-CYTO-01). Saídas:

- ``lib/grafo_regras.g.dart``: catálogo de blocos, atribuições exatas e regras
  de substring, na mesma ordem do motor antigo.
- ``test/fixtures/grafo_paridade.json``: estrutura do grafo (nós, tipo, bloco,
  arestas) para as entradas sintéticas padrão e o subgrafo ancestral de cada
  KPI terminal, calculado por ``upstream_subgraph`` do motor antigo.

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

SAIDA_DART = APP / "lib" / "grafo_regras.g.dart"
SAIDA_FIXTURE = APP / "test" / "fixtures" / "grafo_paridade.json"


def _dart_str(s: str) -> str:
    return "'" + s.replace("\\", "\\\\").replace("'", "\\'").replace("$", "\\$") + "'"


def gerar_dart() -> str:
    linhas = [
        "// GERADO por tool/gerar_grafo_paridade.py a partir de src/engine.py.",
        "// Não editar à mão: rode o gerador e o teste de paridade.",
        "",
        "/// Catálogo de blocos contábeis (id → título), na ordem do motor antigo.",
        "const Map<String, String> grafoBlocos = {",
    ]
    linhas += [
        f"  {_dart_str(k)}: {_dart_str(v)}," for k, v in engine.GRAPH_BLOCKS.items()
    ]
    linhas += [
        "};",
        "",
        "/// Atribuições exatas nó → bloco.",
        "const Map<String, String> grafoBlocoExato = {",
    ]
    linhas += [
        f"  {_dart_str(k)}: {_dart_str(v)},"
        for k, v in engine._GRAPH_BLOCK_EXACT.items()
    ]
    linhas += [
        "};",
        "",
        "/// Regras (bloco, trecho) avaliadas em ordem; a primeira que casa vence.",
        "const List<(String, String)> grafoRegrasBloco = [",
    ]
    linhas += [
        f"  ({_dart_str(b)}, {_dart_str(n)})," for b, n in engine._GRAPH_BLOCK_RULES
    ]
    linhas += ["];", ""]
    return "\n".join(linhas)


def gerar_fixture() -> str:
    dag = engine.FinancialViabilityDAG(engine.MinimumViableProjectInputs())
    payload = dag.build_graph_payload(dag.evaluate())
    nos = [
        {"node_key": n["node_key"], "node_type": n["node_type"], "block": n["block"]}
        for n in payload["nodes"]
    ]
    arestas = [[e["source_node_key"], e["target_node_key"]] for e in payload["edges"]]
    terminais = sorted(n["node_key"] for n in nos if n["node_type"] == "TERMINAL_KPI")
    rastreios = {}
    for chave in terminais:
        sub = engine.upstream_subgraph(payload, chave)
        rastreios[chave] = {
            "nodes": sorted(n["node_key"] for n in sub["nodes"]),
            "edges": sorted(
                [e["source_node_key"], e["target_node_key"]] for e in sub["edges"]
            ),
        }
    dados = {
        "_origem": "src/engine.py build_graph_payload + upstream_subgraph, entradas sintéticas padrão",
        "blocks_catalog": engine.GRAPH_BLOCKS,
        "block_exact": engine._GRAPH_BLOCK_EXACT,
        "block_rules": [list(r) for r in engine._GRAPH_BLOCK_RULES],
        "nodes": nos,
        "edges": arestas,
        "blocks_used": [b["id"] for b in payload["blocks"]],
        "traces": rastreios,
    }
    return (
        json.dumps(dados, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        + "\n"
    )


def main() -> int:
    alvos = {SAIDA_DART: gerar_dart(), SAIDA_FIXTURE: gerar_fixture()}
    if "--check" in sys.argv:
        diferentes = [
            str(p.relative_to(RAIZ))
            for p, txt in alvos.items()
            if not p.exists() or p.read_text(encoding="utf-8") != txt
        ]
        if diferentes:
            print("Desatualizado em relação ao motor antigo:", ", ".join(diferentes))
            return 1
        print("Paridade do grafo em dia.")
        return 0
    for p, txt in alvos.items():
        p.write_text(txt, encoding="utf-8")
        print("escrito", p.relative_to(RAIZ))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
