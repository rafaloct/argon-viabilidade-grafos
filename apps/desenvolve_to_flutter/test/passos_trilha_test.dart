import 'dart:convert';
import 'dart:io';

import 'package:desenvolve_to_triovia/analises/motor.dart';
import 'package:desenvolve_to_triovia/main.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:material_ui/material_ui.dart';

final _dados = jsonDecode(
  utf8.decode(
    gzip.decode(
      File('test/fixtures/paridade_legado.json.gz').readAsBytesSync(),
    ),
  ),
) as Map<String, dynamic>;

Motor _motorSimulado() {
  return Motor(
    cliente: MockClient((q) async {
      final rota = q.url.path;
      final casos = _dados['casos'] as Map<String, dynamic>;
      Object? corpo;
      if (q.method == 'POST') {
        corpo = ((casos['base'] as Map)['respostas'] as Map)[rota];
      } else if (rota == '/presets/to') {
        corpo = {'presets': <Object>[]};
      } else if (rota == '/documentos/checklist') {
        corpo = _dados['checklist'];
      }
      return corpo == null
          ? http.Response('{"detail":"rota não gravada: $rota"}', 404)
          : http.Response.bytes(
              utf8.encode(jsonEncode(corpo)),
              200,
              headers: {'content-type': 'application/json'},
            );
    }),
    base: Uri.parse('https://teste.local/'),
    espera: Duration.zero,
  );
}

Future<void> _tocar(WidgetTester t, Finder alvo) async {
  await t.ensureVisible(alvo);
  await t.pumpAndSettle();
  await t.tap(alvo);
  await t.pumpAndSettle();
}

Finder _campo(String rotulo) => find.descendant(
  of: find.ancestor(of: find.text(rotulo), matching: find.byType(Column)).first,
  matching: find.byType(TextField),
);

void main() {
  testWidgets(
    'trilho de passos passa por Análises após calcular e permite ir ao Memorial e voltar a Dados',
    (t) async {
      t.view.physicalSize = const Size(1200, 2600);
      t.view.devicePixelRatio = 1;
      addTearDown(t.view.reset);

      await t.pumpWidget(
        DesenvolveToApp(key: UniqueKey(), motor: _motorSimulado()),
      );
      await t.pumpAndSettle();

      // Antes do cálculo: passo 1 ativo, passos 2 e 3 a seguir.
      expect(
        find.bySemanticsLabel('Passo 1 de 3: Dados do projeto, atual'),
        findsOneWidget,
      );
      expect(
        find.bySemanticsLabel('Passo 2 de 3: Análises, a seguir'),
        findsOneWidget,
      );
      expect(
        find.bySemanticsLabel('Passo 3 de 3: Memorial com hash, a seguir'),
        findsOneWidget,
      );

      // Após calcular: passo 1 feito, passo 2 (Análises) ATUAL, passo 3 a seguir.
      await _tocar(t, find.text('Calcular viabilidade →'));
      expect(
        find.bySemanticsLabel('Passo 1 de 3: Dados do projeto, feito'),
        findsOneWidget,
      );
      expect(
        find.bySemanticsLabel('Passo 2 de 3: Análises, atual'),
        findsOneWidget,
      );
      expect(
        find.bySemanticsLabel('Passo 3 de 3: Memorial com hash, a seguir'),
        findsOneWidget,
      );

      // Ao tocar no passo 3: Memorial com hash vira atual e Análises vira feito.
      await _tocar(t, find.text('3. Memorial com hash'));
      expect(
        find.bySemanticsLabel('Passo 2 de 3: Análises, feito'),
        findsOneWidget,
      );
      expect(
        find.bySemanticsLabel('Passo 3 de 3: Memorial com hash, atual'),
        findsOneWidget,
      );

      // Alterar uma premissa retorna o foco do trilho para o passo 1.
      await t.enterText(
        _campo('Preço de venda por quilo ou unidade (R\$)'),
        '10,00',
      );
      await t.pumpAndSettle();
      expect(
        find.bySemanticsLabel('Passo 1 de 3: Dados do projeto, atual'),
        findsOneWidget,
      );
      expect(
        find.bySemanticsLabel('Passo 2 de 3: Análises, a seguir'),
        findsOneWidget,
      );
    },
  );

  for (final largura in [360.0, 1200.0]) {
    testWidgets('passos têm 48 px e aceitam o toque do leitor de tela em '
        '${largura.toInt()} px', (t) async {
      t.view.physicalSize = Size(largura, 2600);
      t.view.devicePixelRatio = 1;
      addTearDown(t.view.reset);
      final leitor = t.ensureSemantics();

      await t.pumpWidget(
        DesenvolveToApp(key: UniqueKey(), motor: _motorSimulado()),
      );
      await t.pumpAndSettle();
      for (final rotulo in ['1. Dados do projeto', '3. Memorial com hash']) {
        final alvo = find.ancestor(
          of: find.text(rotulo),
          matching: find.byType(InkWell),
        );
        expect(t.getSize(alvo.first).height, greaterThanOrEqualTo(48));
      }

      await _tocar(t, find.text('Calcular viabilidade →'));
      t.semantics.tap(
        find.semantics.byLabel('Passo 3 de 3: Memorial com hash, a seguir'),
      );
      await t.pumpAndSettle();
      expect(
        find.bySemanticsLabel('Passo 3 de 3: Memorial com hash, atual'),
        findsOneWidget,
      );
      leitor.dispose();
    });
  }
}
