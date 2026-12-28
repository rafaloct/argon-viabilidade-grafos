import 'package:desenvolve_to_triovia/analises/campos.dart';
import 'package:desenvolve_to_triovia/analises/formato.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

void main() {
  test('o aviso diz exatamente o que foi lido', () {
    const casos = {
      '18.000': (
        18000.0,
        'Lido como 18000, sem casas decimais. '
            'Se for decimal, use vírgula: 18,000.',
      ),
      '1.540': (
        1540.0,
        'Lido como 1540, sem casas decimais. '
            'Se for decimal, use vírgula: 1,540.',
      ),
      '2.20': (2.2, 'Lido como 2,2.'),
      '0.050': (0.05, 'Lido como 0,05.'),
      '134221.86': (134221.86, 'Lido como 134.221,86.'),
      '2.000.000': (2000000.0, 'Lido como 2.000.000.'),
      '18000': (18000.0, null),
      '18.000,00': (18000.0, null),
      '2,20': (2.2, null),
    };
    for (final MapEntry(key: digitado, value: (lido, aviso)) in casos.entries) {
      expect(lerNumero(digitado), lido, reason: digitado);
      expect(avisoDeLeitura(digitado), aviso, reason: digitado);
    }
    expect(avisoDeLeitura(''), isNull);
    expect(avisoDeLeitura('a.b'), isNull);
  });

  test('o que o sistema escreve no campo nunca gera aviso', () {
    for (final v in [2.2, 0.05, 1.54, 1.125, 18000.0, 134221.86, 2000000.0]) {
      expect(avisoDeLeitura(cru(v)), isNull);
    }
  });

  testWidgets('o aviso aparece e some no campo de número', (t) async {
    Future<void> mostrar({required bool numerico}) async {
      final controle = TextEditingController();
      addTearDown(controle.dispose);
      await t.pumpWidget(
        MaterialApp(
          home: Material(
            child: CampoTexto(
              key: UniqueKey(),
              controle: controle,
              rotulo: 'Terreno',
              numerico: numerico,
            ),
          ),
        ),
      );
      await t.enterText(find.byType(TextField), '18.000');
      await t.pumpAndSettle();
    }

    await mostrar(numerico: true);
    expect(
      find.textContaining('Lido como 18000, sem casas decimais.'),
      findsOneWidget,
    );
    await t.enterText(find.byType(TextField), '18000');
    await t.pumpAndSettle();
    expect(find.textContaining('Lido como'), findsNothing);
    await mostrar(numerico: false);
    expect(find.textContaining('Lido como'), findsNothing);
  });
}
