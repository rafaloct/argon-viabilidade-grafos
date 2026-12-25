/// Grafo de rastreio do Desenvolve TO — fatia 1 da migração do Cytoscape.
///
/// Porta para Dart, sem I/O e sem dependências, duas regras do motor antigo
/// (`src/engine.py`, FILA-CYTO-01):
/// - classificação de cada nó no seu bloco contábil (exato → primeira regra
///   de substring → `outros`);
/// - subgrafo ancestral de um nó ("explique este número").
/// A paridade é travada por `test/grafo_paridade_test.dart` contra o fixture
/// gerado do motor antigo.
library;

import 'grafo_regras.g.dart';

export 'grafo_regras.g.dart';

/// Uma aresta dirigida `origem → destino` ("alimenta").
typedef ArestaGrafo = ({String origem, String destino});

/// Bloco contábil de um nó, com a mesma regra do motor antigo.
String blocoDoNo(String chave) {
  final key = chave.trim();
  final exato = grafoBlocoExato[key];
  if (exato != null) return exato;
  for (final (bloco, trecho) in grafoRegrasBloco) {
    if (key.contains(trecho)) return bloco;
  }
  return 'outros';
}

/// Resultado do rastreio: o nó, todos os seus antecessores transitivos e as
/// arestas com os dois extremos dentro desse conjunto.
class SubgrafoAncestral {
  const SubgrafoAncestral(this.nos, this.arestas);

  final Set<String> nos;
  final List<ArestaGrafo> arestas;

  /// Nós agrupados por bloco, na ordem do catálogo; dentro do bloco, em ordem
  /// alfabética. Base da visão "Agrupar por bloco".
  Map<String, List<String>> porBloco() {
    final grupos = <String, List<String>>{};
    for (final no in nos) {
      grupos.putIfAbsent(blocoDoNo(no), () => []).add(no);
    }
    final ordem = [...grafoBlocos.keys, 'outros'];
    return {
      for (final b in ordem)
        if (grupos.containsKey(b)) b: (grupos[b]!..sort()),
    };
  }
}

/// Subgrafo ancestral de [chave] dentro de [nosExistentes] e [arestas].
///
/// Nó inexistente devolve subgrafo vazio, como no motor antigo.
SubgrafoAncestral subgrafoAncestral(
  Iterable<String> nosExistentes,
  Iterable<ArestaGrafo> arestas,
  String chave,
) {
  final existentes = nosExistentes.toSet();
  if (!existentes.contains(chave)) {
    return const SubgrafoAncestral(<String>{}, []);
  }
  final pais = <String, List<String>>{};
  for (final a in arestas) {
    pais.putIfAbsent(a.destino, () => []).add(a.origem);
  }
  final vistos = <String>{chave};
  final pilha = [...?pais[chave]];
  while (pilha.isNotEmpty) {
    final atual = pilha.removeLast();
    if (!vistos.add(atual)) continue;
    pilha.addAll(pais[atual] ?? const []);
  }
  final nos = vistos.where(existentes.contains).toSet();
  final internas = [
    for (final a in arestas)
      if (nos.contains(a.origem) && nos.contains(a.destino)) a,
  ];
  return SubgrafoAncestral(nos, internas);
}
