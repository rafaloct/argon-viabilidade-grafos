import 'dart:ui' show Size;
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
    await tester.tap(find.text('Calcular viabilidade'));
    await tester.pumpAndSettle();
    expect(find.text('Indicadores'), findsOneWidget);
    expect(find.textContaining('SHA-256:'), findsOneWidget);
  });
}
