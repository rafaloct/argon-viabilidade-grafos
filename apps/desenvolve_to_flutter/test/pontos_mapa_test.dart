// Pontos das fontes no mapa da ficha, com dados sintéticos e sem servidor.
import 'package:desenvolve_to_triovia/analises/mapa_to.dart';
import 'package:desenvolve_to_triovia/analises/navegador.dart';
import 'package:desenvolve_to_triovia/analises/pontos_mapa.dart';
import 'package:desenvolve_to_triovia/analises/radar_page.dart';
import 'package:desenvolve_to_triovia/cerrado.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

const _muns = [
  {'nome': 'Pium', 'codigo_ibge': 1717503},
  {'nome': 'Palmas', 'codigo_ibge': 1721000},
];

Map<String, dynamic> _camada(
  String id,
  String grupo,
  String forma,
  int total,
  List<Map<String, dynamic>> itens, {
  int minimo = 1,
}) => {
  'id': id,
  'grupo': grupo,
  'forma': forma,
  'titulo': 'Camada $id',
  'nome': 'Órgão sintético',
  'um': 'registro',
  'varios': 'registros',
  'pagina': 'https://www.exemplo.invalid/',
  'base': 'Base de teste',
  'lido_em': '2026-12-20T15:00:00+00:00',
  'escala': 'Escala escrita.',
  'limite': 'Limite escrito.',
  'minimo': minimo,
  'total': total,
  'itens': itens,
};

final _pontos = {
  'lado': 0.1,
  'camadas': [
    _camada('embargos', 'trava', 'quadricula', 9, [
      {'lon': -49.75, 'lat': -10.25, 'n': 6},
    ], minimo: 3),
    _camada('raros', 'trava', 'quadricula', 2, [], minimo: 3),
    _camada('estacoes', 'lugar', 'ponto', 7, [
      for (var i = 0; i < 6; i++)
        {
          'lon': -49.7 + i * 0.012,
          'lat': -10.3,
          'nome': 'Estação $i',
          'tipo': 'Chuva',
        },
    ]),
    _camada('obras', 'lugar', 'ponto', 0, []),
  ],
};

final _geo = {
  'features': [
    for (final (m, x) in [(_muns[0], -50.0), (_muns[1], -48.5)])
      {
        'properties': m,
        'geometry': {
          'type': 'Polygon',
          'coordinates': [
            [
              [x, -10.0],
              [x + 0.8, -10.0],
              [x + 0.8, -10.8],
              [x, -10.8],
              [x, -10.0],
            ],
          ],
        },
      },
  ],
};

class _Navegador extends Navegador {
  @override
  Map<String, String> consulta = {'municipio': 'Pium'};

  @override
  void gravarConsulta(Map<String, String> q) => consulta = q;
}

Future<void> _abrir(
  WidgetTester t, {
  Map<String, dynamic>? pontos,
  bool cai = false,
  double largura = 1400,
}) async {
  t.view
    ..devicePixelRatio = 1
    ..physicalSize = Size(largura, 1800);
  addTearDown(t.view.reset);
  Future<Map<String, dynamic>> ler(String r) async => switch (r) {
    '/territorial/pontos/1717503' =>
      cai ? throw Exception('sintética') : pontos ?? _pontos,
    '/territorial/municipalities' => {'municipalities': _muns},
    '/territorial/opportunities' => {
      'opportunities': <dynamic>[],
      'feed': {'fontes': <String, dynamic>{}},
    },
    _ when r.contains('geo') => _geo,
    _ => <String, dynamic>{},
  };
  await t.pumpWidget(
    MaterialApp(
      theme: temaCerrado(),
      home: Scaffold(
        body: RadarPage(ler: ler, esquecer: (_) {}, navegador: _Navegador()),
      ),
    ),
  );
  await t.pumpAndSettle();
}

CamadaPontos? _noMapa(WidgetTester t) =>
    t.widget<MapaTocantins>(find.byType(MapaTocantins)).pontos;

void main() {
  test('resumo em texto diz total, maior quadrado e o que ficou fora', () {
    final c = CamadaPontos.de(_pontos);
    expect(
      c[0].resumo,
      '9 registros no município, em 1 quadrado. Ele tem 6. 3 não aparecem no '
      'mapa: são poucos no lugar, ou o lugar não confere.',
    );
    expect(
      c[1].resumo,
      '2 registros no município. São poucos em cada lugar, e desenhar poderia '
      'apontar alguém.',
    );
    expect(
      c[2].resumo,
      '7 registros no município. 1 não aparece no mapa: o lugar no cadastro '
      'não confere com o município.',
    );
    expect(CamadaPontos.de(const {}), isEmpty);
    // Seis estações a 1 km umas das outras: três lugares, nenhuma some.
    expect([for (final l in c[2].lugares) l.length], [2, 2, 2]);
  });

  testWidgets('começa pelo que pode travar e vem depois do veredito', (
    t,
  ) async {
    await _abrir(t);
    expect(_noMapa(t)?.id, 'embargos');
    final veredito = t.getTopLeft(find.text('Tem trava agora?')).dy;
    expect(
      t.getTopLeft(find.text('Onde fica, em Pium')).dy,
      greaterThan(veredito),
    );
    expect(find.text('Escala escrita. Limite escrito.'), findsOneWidget);
    expect(find.text('Órgão sintético. Base de teste.'), findsOneWidget);
    expect(find.textContaining('Base de teste'), findsWidgets);
    expect(
      find.text(
        'Sem registro deste município em: Camada obras. Não quer dizer que '
        'não exista.',
      ),
      findsOneWidget,
    );
    expect(t.takeException(), isNull);
  });

  testWidgets('trocar de camada troca o desenho; nenhuma limpa o mapa', (
    t,
  ) async {
    await _abrir(t);
    Future<void> tocar(String s) async {
      await t.ensureVisible(find.text(s));
      await t.tap(find.text(s));
      await t.pumpAndSettle();
    }

    await tocar('Camada estacoes (7)');
    expect(_noMapa(t)?.id, 'estacoes');
    expect(find.text('Estação 0 (chuva)'), findsOneWidget);
    expect(find.text('Estação 5 (chuva)'), findsNothing);
    await tocar('Ver os 6');
    expect(find.text('Estação 5 (chuva)'), findsOneWidget);
    // Poucos registros: a conta aparece, o lugar não.
    await tocar('Camada raros (2)');
    expect(_noMapa(t), isNull);
    expect(find.textContaining('poderia apontar alguém'), findsOneWidget);
    await tocar('Nenhum ponto no mapa');
    expect(_noMapa(t), isNull);
    expect(t.takeException(), isNull);
  });

  for (final (nome, pontos, cai) in [
    ('desligada', const {'lado': 0.1, 'camadas': <dynamic>[]}, false),
    ('fora do ar', null, true),
  ]) {
    testWidgets('$nome: a ficha segue como era', (t) async {
      await _abrir(t, pontos: pontos, cai: cai);
      expect(find.text('Tem trava agora?'), findsOneWidget);
      expect(find.textContaining('Onde fica'), findsNothing);
      expect(_noMapa(t), isNull);
      expect(t.takeException(), isNull);
    });
  }

  testWidgets('em 360 cabe, com alvo de toque e contraste', (t) async {
    await _abrir(t, largura: 360);
    expect(
      find.text('Onde fica, em Pium', skipOffstage: false),
      findsOneWidget,
    );
    // A ficha cobre o mapa no celular: o desenho e a legenda vêm para dentro.
    expect(
      find.descendant(
        of: find.byType(PontosView, skipOffstage: false),
        matching: find.byType(MapaTocantins, skipOffstage: false),
        skipOffstage: false,
      ),
      findsOneWidget,
    );
    expect(find.byType(LegendaPontos, skipOffstage: false), findsWidgets);
    await expectLater(t, meetsGuideline(androidTapTargetGuideline));
    await expectLater(t, meetsGuideline(textContrastGuideline));
    expect(t.takeException(), isNull);
  });
}
