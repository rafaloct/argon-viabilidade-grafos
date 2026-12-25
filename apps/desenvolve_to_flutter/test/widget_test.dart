import 'package:desenvolve_to_triovia/main.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  testWidgets('trilha calcula e mostra memorial com hash', (tester) async {
    await tester.pumpWidget(const DesenvolveToApp());
    expect(find.textContaining('SINTÉTICO'), findsOneWidget);
    await tester.scrollUntilVisible(find.text('Calcular viabilidade'), 200);
    await tester.tap(find.text('Calcular viabilidade'));
    await tester.pumpAndSettle();
    await tester.scrollUntilVisible(find.text('Indicadores'), 200);
    expect(find.text('Indicadores'), findsOneWidget);
    expect(find.textContaining('SHA-256:'), findsOneWidget);
  });
}
