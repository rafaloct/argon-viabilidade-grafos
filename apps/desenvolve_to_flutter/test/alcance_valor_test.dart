// O valor de linha regional ou nacional não aparece como se fosse do Tocantins.
import 'package:desenvolve_to_triovia/analises/navegador.dart';
import 'package:desenvolve_to_triovia/analises/radar.dart';
import 'package:desenvolve_to_triovia/analises/radar_page.dart';
import 'package:desenvolve_to_triovia/analises/territorio.dart';
import 'package:desenvolve_to_triovia/cerrado.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

Map<String, dynamic> _linha(String id, double valor, Object? alcance) => {
  'id': id,
  'titulo': 'Linha $id',
  'categoria': 'Linha Constitucional FNO (BASA)',
  'status': 'Vigente',
  'valor_global': valor,
  'valor_alcance': ?alcance,
  'municipios_elegiveis': ['Todos os 139 municípios do Tocantins'],
  'detalhes': <String, dynamic>{},
};

final _norte = _linha('norte', 2.1e9, {
  'confirmado': true,
  'abrangencia': 'Região Norte',
  'aviso': 'A parte do Tocantins não foi publicada.',
});
final _semFonte = _linha('semfonte', 3.4e9, {
  'confirmado': false,
  'abrangencia': null,
  'aviso': 'O valor não foi confirmado na fonte.',
});
final _propria = _linha('propria', 1e6, null);

class _Nav extends Navegador {
  _Nav(this.consulta);

  @override
  final Map<String, String> consulta;
}

void main() {
  test('texto do valor traz a abrangência ou diz que falta confirmar', () {
    expect(valorOportunidade(_norte), endsWith(', Região Norte'));
    expect(valorOportunidade(_semFonte), startsWith('Valor a confirmar.'));
    expect(valorOportunidade(_semFonte), isNot(contains('3.400')));
    expect(valorOportunidade(_propria), r'R$ 1.000.000,00');
  });

  test('a confirmar fica fora da soma; o regional é separado', () {
    final r = ResumoRadar([_norte, _semFonte, _propria], const {});
    expect(r.valorTotal, 2.1e9 + 1e6);
    expect(r.valorNacional, 2.1e9);
  });

  for (final largura in [360.0, 1280.0]) {
    testWidgets('ficha e lista em $largura', (t) async {
      t.view
        ..devicePixelRatio = 1
        ..physicalSize = Size(largura, 3000);
      addTearDown(t.view.reset);
      Future<void> abrir(Map<String, String> q) async {
        await t.pumpWidget(
          MaterialApp(
            theme: temaCerrado(),
            home: RadarPage(
              key: UniqueKey(),
              esquecer: (_) {},
              navegador: _Nav(q),
              ler: (rota) async => switch (Uri.parse(rota).path) {
                '/territorial/municipalities' => {'municipalities': <Object>[]},
                '/territorial/opportunities' => {
                  'opportunities': [_norte, _semFonte, _propria],
                },
                _ => throw StateError(rota),
              },
            ),
          ),
        );
        await t.pumpAndSettle();
      }

      await abrir({'oportunidade': 'norte'});
      expect(find.textContaining('Região Norte'), findsWidgets);
      expect(
        find.text('A parte do Tocantins não foi publicada.'),
        findsOneWidget,
      );
      // O número grande sobre o mapa também não pode virar do Tocantins.
      expect(find.text('Todo o Tocantins'), findsOneWidget);
      await abrir({'oportunidade': 'semfonte'});
      expect(find.text('Valor a confirmar'), findsOneWidget);
      expect(find.textContaining('O cadastro cita'), findsOneWidget);
      expect(find.textContaining(RegExp(r'3,4\sbi')), findsOneWidget);
      await abrir({'lista': 'procurar'});
      expect(find.text('A confirmar'), findsOneWidget);
      expect(find.textContaining('Valor: Região Norte'), findsOneWidget);
      await abrir({'lista': 'procurar', 'ver': 'tabela'});
      if (largura > 700) {
        expect(find.textContaining(', Região Norte'), findsOneWidget);
      }
      expect(t.takeException(), isNull);
    });
  }
}
