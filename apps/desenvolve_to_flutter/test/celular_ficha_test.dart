// No celular, a ficha abre com a folha no alto; a lista divide com o mapa.
import 'package:desenvolve_to_triovia/analises/mapa_to.dart';
import 'package:desenvolve_to_triovia/analises/navegador.dart';
import 'package:desenvolve_to_triovia/analises/radar_page.dart';
import 'package:desenvolve_to_triovia/cerrado.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

class _Nav extends Navegador {
  _Nav(this.consulta);

  @override
  Map<String, String> consulta;

  @override
  void gravarConsulta(Map<String, String> q) => consulta = q;
}

Future<void> _abrir(WidgetTester t, Map<String, String> q) async {
  t.view
    ..devicePixelRatio = 1
    ..physicalSize = const Size(360, 780);
  addTearDown(t.view.reset);
  await t.pumpWidget(
    MaterialApp(
      theme: temaCerrado(),
      home: RadarPage(
        key: UniqueKey(),
        esquecer: (_) {},
        navegador: _Nav(q),
        ler: (rota) async => switch (Uri.parse(rota).path) {
          '/territorial/municipalities' => {
            'municipalities': [
              {'nome': 'Almas', 'codigo_ibge': 1, 'regiao': 'Sudeste'},
            ],
          },
          '/territorial/opportunities' => {'opportunities': <Object>[]},
          _ => throw StateError(rota),
        },
      ),
    ),
  );
  await t.pumpAndSettle();
}

void main() {
  double volta(WidgetTester t) =>
      t.getTopLeft(find.text('Voltar para a lista')).dy;

  testWidgets('link direto abre a ficha no alto', (t) async {
    await _abrir(t, {'municipio': 'Almas'});
    expect(volta(t), lessThan(160));
    expect(find.byType(MapaTocantins), findsOneWidget);
    expect(t.takeException(), isNull);
  });

  testWidgets('voltar para a lista devolve metade ao mapa', (t) async {
    await _abrir(t, {'municipio': 'Almas'});
    await t.tap(find.text('Voltar para a lista'));
    await t.pumpAndSettle();
    expect(t.getTopLeft(find.byType(TextField)).dy, greaterThan(300));
  });
}
