import 'dart:ui' show Size;

import 'package:flutter/foundation.dart' show ValueKey;

import 'package:desenvolve_to_triovia/main.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  testWidgets('trilha calcula e mostra memorial com hash', (tester) async {
    tester.view.physicalSize = const Size(1200, 2400);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(tester.view.reset);
    await tester.pumpWidget(const DesenvolveToApp());
    expect(find.textContaining('SINTÉTICO'), findsOneWidget);
    expect(find.textContaining('Acesso da equipe'), findsOneWidget);
    await tester.tap(find.text('Calcular viabilidade →'));
    await tester.pumpAndSettle();
    expect(find.text('R\$ 52.204,43'), findsOneWidget);
    expect(find.textContaining('SHA-256:'), findsOneWidget);
  });

  testWidgets('mantém a identidade da interface anterior sem estourar a tela', (
    tester,
  ) async {
    addTearDown(tester.view.reset);
    tester.view.devicePixelRatio = 1.0;
    for (final largura in [320.0, 390.0, 768.0, 1280.0]) {
      tester.view.physicalSize = Size(largura, 2600);
      await tester.pumpWidget(DesenvolveToApp(key: ValueKey(largura)));
      expect(find.text('GOVERNO DO ESTADO DO TOCANTINS'), findsOneWidget);
      expect(find.textContaining('Argon Viabilidade'), findsOneWidget);
      expect(find.textContaining('Da sua ideia no cerrado'), findsOneWidget);
      await tester.ensureVisible(find.text('Calcular viabilidade →'));
      await tester.tap(find.text('Calcular viabilidade →'));
      await tester.pumpAndSettle();
      expect(find.textContaining('SHA-256:'), findsOneWidget);
      expect(tester.takeException(), isNull);
    }
  });
}
