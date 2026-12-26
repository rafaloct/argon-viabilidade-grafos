import 'package:desenvolve_to_triovia/analises/campos.dart';
import 'package:desenvolve_to_triovia/analises/investimento.dart';
import 'package:desenvolve_to_triovia/analises/marcas_mapa.dart';
import 'package:desenvolve_to_triovia/analises/parlamentares.dart';
import 'package:desenvolve_to_triovia/analises/radar_ferramentas.dart';
import 'package:desenvolve_to_triovia/analises/territorio_view.dart';
import 'package:desenvolve_to_triovia/cerrado.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

Map<String, dynamic> _emenda(
  String autor,
  String mun,
  double valor, {
  String status = 'CIENTE',
}) => {
  'id': '$autor$mun$valor',
  'categoria': 'Transferência Especial (Transferegov)',
  'status': status,
  'valor_global': valor,
  'municipios_elegiveis': [mun],
  'detalhes': {'parlamentar': autor},
};

final _inv = Investimento([
  _emenda('TIAGO DIMAS', 'Almas', 1000),
  _emenda('Tiago Dimas', 'Almas', 500),
  _emenda('Eduardo Fictício', 'Almas', 300),
  _emenda('BANCADA DE TOCANTINS', 'Palmas', 700),
  _emenda('Eli Borges', 'Mateiros', 900, status: 'Impedida'),
]);

AreaMapa _quadrado(String nome, double x, double y) => AreaMapa(nome, [
  [Offset(x, y), Offset(x + 1, y), Offset(x + 1, y + 1), Offset(x, y + 1)],
], Cerrado.territorial);

Future<List<String>> _abrir(WidgetTester t, double largura) async {
  t.view
    ..physicalSize = Size(largura, 1000)
    ..devicePixelRatio = 1;
  addTearDown(t.view.reset);
  final tocados = <String>[];
  await t.pumpWidget(
    MaterialApp(
      home: Scaffold(
        body: SingleChildScrollView(
          child: MapaMunicipios(
            areas: [
              _quadrado('Almas', -48, -12),
              _quadrado('Palmas', -47.9, -11),
              _quadrado('Mateiros', -46, -6),
            ],
            selecionado: null,
            aoTocar: tocados.add,
            pares: _inv.pares,
          ),
        ),
      ),
    ),
  );
  await t.pumpAndSettle();
  return tocados;
}

void main() {
  test('cada marcador soma um autor em um município, sem as impedidas', () {
    expect(
      [for (final p in _inv.pares) (p.autor, p.municipio, p.quantidade)],
      [
        ('Tiago Dimas', 'Almas', 2),
        ('Eduardo Fictício', 'Almas', 1),
        ('BANCADA DE TOCANTINS', 'Palmas', 1),
      ],
    );
    // A soma dos marcadores é o número que pinta o mapa.
    expect(_inv.pares.fold<double>(0, (s, p) => s + p.valor), _inv.valorTotal);
  });

  test('cargo só aparece com registro', () {
    expect(cargoAutor('TIAGO DIMAS'), contains('cadastro da Câmara'));
    expect(cargoAutor('BANCADA DE TOCANTINS'), contains('bancada'));
    expect(cargoAutor('Eduardo Fictício'), 'Cargo não informado na fonte');
  });

  test('agrupa só o que se encosta e não perde ninguém', () {
    GrupoMarcas em(double x) => GrupoMarcas(Offset(x, 0), [_inv.pares.first]);
    final g = agruparMarcas([em(0), em(30), em(200)]);
    expect([for (final x in g) x.itens.length], [2, 1]);
    expect(g.first.centro.dx, 15);
    final muitos = agruparMarcas([for (var i = 0; i < 139; i++) em(i * 7.0)]);
    expect(muitos.fold<int>(0, (s, x) => s + x.itens.length), 139);
  });

  for (final largura in [360.0, 1100.0]) {
    testWidgets('grupo abre, foto aparece e Escape recolhe em $largura', (
      t,
    ) async {
      final s = t.ensureSemantics();
      final tocados = await _abrir(t, largura);
      final grupo = find.bySemanticsLabel(RegExp('^Grupo de .*Almas'));
      if (grupo.evaluate().isEmpty) {
        // No celular os dois municípios vizinhos vêm juntos: aproxima antes.
        await t.tap(find.bySemanticsLabel(RegExp('^Grupo de .*2 municípios')));
        await t.pumpAndSettle();
        expect(find.text('Voltar para o mapa inteiro'), findsOneWidget);
      }
      await t.tap(grupo);
      await t.pumpAndSettle();
      final foto = find.bySemanticsLabel(
        RegExp(r'^Tiago Dimas, .*, Almas: R\$ 1\.500,00 em 2 emendas'),
      );
      expect(foto, findsOneWidget);
      expect(find.byType(Image), findsOneWidget);
      expect(find.text('EF'), findsOneWidget);
      // O primeiro da roda recebe o foco e mostra a dica.
      expect(find.text('Tiago Dimas'), findsOneWidget);
      await expectLater(t, meetsGuideline(androidTapTargetGuideline));
      await expectLater(t, meetsGuideline(labeledTapTargetGuideline));
      await t.sendKeyEvent(LogicalKeyboardKey.enter);
      expect(tocados, ['Almas']);
      await t.sendKeyEvent(LogicalKeyboardKey.escape);
      await t.pumpAndSettle();
      expect(foto, findsNothing);
      expect(t.takeException(), isNull);
      s.dispose();
    });
  }

  testWidgets('lista dos autores traz os mesmos dados e ordena', (t) async {
    t.view
      ..physicalSize = const Size(360, 1000)
      ..devicePixelRatio = 1;
    addTearDown(t.view.reset);
    final abertos = <String>[];
    await t.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: SingleChildScrollView(
            child: ListaAutores(
              _inv.pares,
              aoAbrir: (p) => abertos.add(p.municipio),
            ),
          ),
        ),
      ),
    );
    List<String> ordem() => [
      for (final a in t.widgetList<AvatarAutor>(find.byType(AvatarAutor)))
        a.nome,
    ];
    expect(ordem(), [
      'Tiago Dimas',
      'BANCADA DE TOCANTINS',
      'Eduardo Fictício',
    ]);
    await t.tap(find.text('Maior valor'));
    await t.pumpAndSettle();
    await t.tap(find.text('Autor, de A a Z').last);
    await t.pumpAndSettle();
    expect(ordem().first, 'BANCADA DE TOCANTINS');
    await t.tap(find.text('Eduardo Fictício'));
    expect(abertos, ['Almas']);
    expect(t.takeException(), isNull);
  });

  testWidgets('escolha comprida aparece inteira no campo estreito', (t) async {
    const longa = 'Escolha um modelo de referência sintético para começar';
    await t.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: Center(
            child: SizedBox(
              width: 220,
              child: CampoLista(
                rotulo: 'Modelo',
                valor: 'a',
                opcoes: const {'a': longa, 'b': 'Curta'},
                aoMudar: (_) {},
              ),
            ),
          ),
        ),
      ),
    );
    final texto = t.getRect(find.text(longa).first);
    final campo = t.getRect(find.byType(InputDecorator));
    expect(texto.height, greaterThan(30), reason: 'quebrou em linhas');
    expect(campo.top, lessThanOrEqualTo(texto.top));
    expect(campo.bottom, greaterThanOrEqualTo(texto.bottom));
    expect(t.takeException(), isNull);
  });
}
