// Fonte oficial como cor do mapa, com dados sintéticos e sem servidor.
import 'package:desenvolve_to_triovia/analises/camada_fonte.dart';
import 'package:desenvolve_to_triovia/analises/mapa_to.dart';
import 'package:desenvolve_to_triovia/analises/navegador.dart';
import 'package:desenvolve_to_triovia/analises/radar_page.dart';
import 'package:desenvolve_to_triovia/analises/visao.dart';
import 'package:desenvolve_to_triovia/cerrado.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

const _muns = [
  {'nome': 'Pium', 'codigo_ibge': 1717503},
  {'nome': 'Palmas', 'codigo_ibge': 1721000},
  {'nome': 'Combinado', 'codigo_ibge': 1705557},
];

Map<String, dynamic> _camada([Map<String, dynamic> m = const {}]) => {
  'id': 'queimadas',
  'nome': 'INPE Queimadas',
  'titulo': 'Focos de queimada',
  'medida': 'Focos em 2026',
  'definicao': 'O que é.',
  'limite': 'O que não prova.',
  'base': 'Até novembro',
  'lido_em': '2026-12-20T15:00:00+00:00',
  'pode_haver_mais_nova': false,
  'valores': {'1717503': 1457, '1721000': 40},
  'faixas': [
    {'de': 40, 'ate': 40},
    {'de': 41, 'ate': 1457},
  ],
  ...m,
};

class _Navegador extends Navegador {
  _Navegador(this.consulta);

  @override
  Map<String, String> consulta;

  @override
  void gravarConsulta(Map<String, String> q) => consulta = q;
}

Future<_Navegador> _abrir(
  WidgetTester t, {
  Map<String, String> endereco = const {},
  bool ligada = true,
  bool cai = false,
}) async {
  t.view
    ..devicePixelRatio = 1
    ..physicalSize = const Size(1400, 1800);
  addTearDown(t.view.reset);
  final nav = _Navegador(endereco);
  Future<Map<String, dynamic>> ler(String r) async => switch (r) {
    '/territorial/fontes-oficiais' => {
      'fontes': [
        if (ligada) {..._camada(), 'situacao': 'lida', 'camada': true},
        if (ligada)
          {
            ..._camada(),
            'id': 'funai',
            'titulo': 'Terras indígenas',
            'situacao': 'lida',
            'camada': false,
          },
      ],
    },
    '/territorial/fontes-oficiais/camadas/queimadas' =>
      cai || !ligada ? throw Exception('sintética') : _camada(),
    '/territorial/municipalities' => {'municipalities': _muns},
    '/territorial/opportunities' => {
      'opportunities': <dynamic>[],
      'feed': {'fontes': <String, dynamic>{}},
    },
    _ => <String, dynamic>{},
  };
  await t.pumpWidget(
    MaterialApp(
      theme: temaCerrado(),
      home: Scaffold(
        body: RadarPage(ler: ler, esquecer: (_) {}, navegador: nav),
      ),
    ),
  );
  await t.pumpAndSettle();
  return nav;
}

void main() {
  test('cores e legenda: quem não tem registro não vira zero', () {
    final c = CamadaFonte.de(_camada())!;
    final p = c.pintar(_muns);
    expect(p.cores['1705557'], Luz.semRegistro);
    expect(p.cores['1721000'], Luz.faixas[2]);
    expect(p.cores['1717503'], Luz.faixas[5]);
    expect(
      [for (final l in p.legenda) l.$1],
      ['Sem registro na base', '40', '41 ou mais'],
    );
    expect(c.total, 1497);
  });

  test('resposta sem valor não pinta o mapa', () {
    expect(CamadaFonte.de(_camada({'valores': <String, dynamic>{}})), isNull);
    expect(CamadaFonte.de(const {}), isNull);
  });

  test('endereço aceita só nome de fonte', () {
    VisaoRadar de(String m) => VisaoRadar.doEndereco({'mapa': m});
    expect(de('fonte-ibama').fonteDoMapa, 'ibama');
    expect(de('fonte-ibama').endereco['mapa'], 'fonte-ibama');
    for (final ruim in ['fonte-', 'fonte-../x', 'fonte-A', 'nada']) {
      expect(de(ruim).camada, '', reason: ruim);
    }
  });

  testWidgets('escolher a fonte pinta, mostra a lista e grava no link', (
    t,
  ) async {
    final nav = await _abrir(t);
    await t.tap(find.text('Camadas').first);
    await t.pumpAndSettle();
    expect(find.text('Terras indígenas'), findsNothing);
    await t.ensureVisible(find.text('Focos de queimada').first);
    await t.tap(find.text('Focos de queimada').first);
    await t.pumpAndSettle();
    expect(nav.consulta['mapa'], 'fonte-queimadas');
    expect(find.text('1.497 no estado'), findsWidgets);
    expect(find.text('Focos em 2026, em 2 de 3 municípios.'), findsWidgets);
    expect(find.text('O que não prova.'), findsWidgets);
    expect(find.text('1.497'), findsOneWidget);
    final mapa = t.widget<MapaTocantins>(find.byType(MapaTocantins));
    expect(mapa.cores['1717503'], Luz.faixas[5]);
    expect(t.takeException(), isNull);
  });

  testWidgets('link com fonte desligada avisa e volta à cor da pergunta', (
    t,
  ) async {
    for (final ligada in [true, false]) {
      await t.pumpWidget(const SizedBox());
      await _abrir(
        t,
        endereco: {'mapa': 'fonte-queimadas'},
        ligada: ligada,
        cai: true,
      );
      final mapa = t.widget<MapaTocantins>(find.byType(MapaTocantins));
      expect(mapa.cores['1717503'], Luz.semRegistro);
      await t.tap(find.text('Camadas').first);
      await t.pumpAndSettle();
      expect(find.byType(AvisoCamada), findsWidgets);
    }
  });

  testWidgets('sem fonte ligada, o seletor fica como era', (t) async {
    await _abrir(t, ligada: false);
    await t.tap(find.text('Camadas').first);
    await t.pumpAndSettle();
    expect(find.text('Fontes oficiais'), findsNothing);
    expect(
      find.textContaining('Obrasgov, MapBiomas, INPE nem ANA'),
      findsWidgets,
    );
  });
}
