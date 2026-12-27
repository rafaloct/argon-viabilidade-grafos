// Regressão antigo × Flutter do mapa de dependências ("Explique este número").
// O fixture vem de tool/gerar_grafo_paridade.py, rodado sobre src/engine.py
// com as entradas sintéticas padrão. Nenhum dado real.
import 'dart:convert';
import 'dart:io';

import 'package:desenvolve_to_triovia/analises/dependencias.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  final fixture = jsonDecode(
    File('test/fixtures/grafo_paridade.json').readAsStringSync(),
  ) as Map<String, dynamic>;
  final grafo = fixture['graph'] as Map<String, dynamic>;
  final deps = Dependencias({'graph': grafo});
  final titulos = {
    for (final b in (grafo['blocks'] as List).cast<Map<String, dynamic>>())
      b['id'] as String: b['titulo'] as String,
  };

  test('todo nó do motor antigo vira ponto com o mesmo bloco', () {
    final nos = (grafo['nodes'] as List).cast<Map<String, dynamic>>();
    expect(nos, isNotEmpty);
    expect(deps.pontos.length, nos.length);
    for (final n in nos) {
      final ponto = deps.pontos[n['node_key']];
      expect(ponto, isNotNull, reason: 'nó ${n['node_key']}');
      expect(
        ponto!.bloco,
        titulos[n['block']],
        reason: 'bloco de ${n['node_key']}',
      );
      expect(ponto.tipo, n['node_type'], reason: 'tipo de ${n['node_key']}');
    }
  });

  test('linhagem de cada KPI terminal bate com o upstream do motor antigo', () {
    final rastreios = (fixture['traces'] as Map).cast<String, dynamic>();
    expect(rastreios, isNotEmpty);
    rastreios.forEach((chave, esperado) {
      final linhagem = deps.linhagem(chave).toList()..sort();
      expect(linhagem, equals(esperado), reason: 'linhagem de $chave');
    });
  });

  test('ligações entre os pontos de uma linhagem são as do motor antigo', () {
    final rastreios = (fixture['traces'] as Map).cast<String, dynamic>();
    final chave = rastreios.keys.first;
    final visiveis = deps.linhagem(chave);
    final esperadas = {
      for (final e in (grafo['edges'] as List).cast<Map<String, dynamic>>())
        if (visiveis.contains(e['source_node_key']) &&
            visiveis.contains(e['target_node_key']))
          '${e['source_node_key']}->${e['target_node_key']}',
    };
    final obtidas = {
      for (final l in deps.entre(visiveis)) '${l.de}->${l.para}',
    };
    expect(obtidas, equals(esperadas));
  });
}
