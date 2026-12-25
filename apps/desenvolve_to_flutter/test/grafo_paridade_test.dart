// Regressão antigo × Flutter do grafo de rastreio (fatia 1 do Cytoscape).
// O fixture vem de tool/gerar_grafo_paridade.py, rodado sobre src/engine.py
// com as entradas sintéticas padrão. Nenhum dado real.
import 'dart:convert';
import 'dart:io';

import 'package:desenvolve_to_triovia/grafo.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  final fixture = jsonDecode(
    File('test/fixtures/grafo_paridade.json').readAsStringSync(),
  ) as Map<String, dynamic>;
  final nos = (fixture['nodes'] as List).cast<Map<String, dynamic>>();
  final arestas = [
    for (final e in (fixture['edges'] as List).cast<List>())
      (origem: e[0] as String, destino: e[1] as String),
  ];
  final chaves = nos.map((n) => n['node_key'] as String).toList();

  test('tabela de blocos em Dart é a mesma do motor antigo', () {
    expect(grafoBlocos, equals(fixture['blocks_catalog']));
    expect(grafoBlocoExato, equals(fixture['block_exact']));
    expect(
      grafoRegrasBloco.map((r) => [r.$1, r.$2]).toList(),
      equals(fixture['block_rules']),
    );
  });

  test('todo nó cai no mesmo bloco que no motor antigo', () {
    expect(nos, isNotEmpty);
    for (final n in nos) {
      expect(
        blocoDoNo(n['node_key'] as String),
        n['block'],
        reason: 'nó ${n['node_key']}',
      );
    }
  });

  test('rastreio ancestral de cada KPI terminal bate com o motor antigo', () {
    final rastreios = (fixture['traces'] as Map).cast<String, dynamic>();
    expect(rastreios, isNotEmpty);
    rastreios.forEach((chave, esperado) {
      final sub = subgrafoAncestral(chaves, arestas, chave);
      expect(
        sub.nos.toList()..sort(),
        equals(esperado['nodes']),
        reason: 'nós de $chave',
      );
      final pares =
          [
            for (final a in sub.arestas) [a.origem, a.destino],
          ]..sort(
            (a, b) => '${a[0]}\u0000${a[1]}'.compareTo('${b[0]}\u0000${b[1]}'),
          );
      expect(pares, equals(esperado['edges']), reason: 'arestas de $chave');
    });
  });

  test('nó inexistente devolve subgrafo vazio', () {
    final sub = subgrafoAncestral(chaves, arestas, 'nao_existe');
    expect(sub.nos, isEmpty);
    expect(sub.arestas, isEmpty);
  });

  test('agrupar por bloco segue a ordem do catálogo', () {
    final rastreios = (fixture['traces'] as Map).cast<String, dynamic>();
    final sub = subgrafoAncestral(chaves, arestas, rastreios.keys.first);
    final ordem = sub.porBloco().keys.toList();
    final catalogo = [...grafoBlocos.keys, 'outros'];
    expect(ordem, equals(catalogo.where(ordem.contains).toList()));
  });
}
