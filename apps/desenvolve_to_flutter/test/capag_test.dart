import 'package:desenvolve_to_triovia/analises/capag.dart';
import 'package:desenvolve_to_triovia/analises/fontes.dart';
import 'package:desenvolve_to_triovia/analises/navegador.dart';
import 'package:desenvolve_to_triovia/analises/radar_page.dart';
import 'package:desenvolve_to_triovia/cerrado.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

Map<String, dynamic> _indicador(double? v, String nota) => {
  'valor': v,
  'nota': nota,
};

/// Notas sintéticas no formato de `/territorial/capag`.
final _dados = <String, dynamic>{
  'ativa': true,
  'licenca': 'ODbL',
  'posicao': '2026-09-01',
  'ano_base': '2025',
  'definicao': 'Definição da nota.',
  'limite': 'Não avalia a sua empresa.',
  'pagina': 'https://exemplo.invalid/capag',
  'regra_url': 'https://exemplo.invalid/portaria',
  'pode_haver_mais_nova': false,
  'municipios': {
    '1': {
      'nota': 'B+',
      'leitura': 'Leitura da nota.',
      'endividamento': _indicador(0.2127, 'A'),
      'poupanca_corrente': _indicador(0.8735, 'B'),
      'liquidez_relativa': _indicador(-0.013, 'C'),
      'icf': 'Aicf',
      'observacao': null,
    },
    '2': {
      'nota': 'n.d.',
      'leitura': 'Sem cálculo.',
      'endividamento': _indicador(0, 'A'),
      'poupanca_corrente': _indicador(0.9, 'B'),
      'liquidez_relativa': _indicador(null, 'n.d.'),
      'icf': 'Dicf',
      'observacao': 'Caixa negativo.',
    },
  },
};

Map<String, dynamic> _municipio(String nome, int codigo) => {
  'nome': nome,
  'codigo_ibge': codigo,
  'regiao': 'Centro',
};

class _Endereco extends Navegador {
  _Endereco(this.consulta);

  @override
  final Map<String, String> consulta;
}

Future<void> _radar(
  WidgetTester t,
  double largura,
  Map<String, String> q,
  Map<String, dynamic> capag,
) async {
  t.view
    ..devicePixelRatio = 1
    ..physicalSize = Size(largura, 6000);
  addTearDown(t.view.reset);
  await t.pumpWidget(
    MaterialApp(
      theme: temaCerrado(),
      home: RadarPage(
        key: UniqueKey(),
        esquecer: (_) {},
        navegador: _Endereco(q),
        ler: (rota) async => switch (Uri.parse(rota).path) {
          rotaCapag => capag,
          '/territorial/municipalities' => {
            'municipalities': [
              _municipio('Almas', 1),
              _municipio('Bandeirantes', 2),
              _municipio('Colméia', 3),
            ],
          },
          '/territorial/opportunities' => {'opportunities': <Object>[]},
          _ => throw StateError('rota inesperada: $rota'),
        },
      ),
    ),
  );
  await t.pumpAndSettle();
}

void main() {
  test('nota, sem nota e sem registro não se confundem', () {
    final c = Capag.de(_dados)!;
    expect([1, 2, 3].map(c.curta), ['B+', 'Sem nota', 'Sem registro']);
    expect([1, 2, 3].map(c.posicao), [2, null, null]);
    expect(Capag.de({'ativa': false}), isNull);
  });

  test('indicador que o Tesouro não calculou não vira zero', () {
    final m = Capag.de(_dados)!.municipio(2)!;
    final l = indicadoresCapag(m);
    expect(l[0], contains('equivale a 0,0% da receita'));
    expect(l[2], 'Liquidez: o Tesouro não calculou.');
    expect(
      indicadoresCapag(Capag.de(_dados)!.municipio(1)!)[2],
      contains('falta caixa livre, o equivalente a 1,3%'),
    );
  });

  test('ligada, sai da lista das fontes não ligadas', () {
    Iterable<Fonte> capag(List<Fonte> l) =>
        fontesDoApp(const {}, ligadas: l).where((f) => f.nome == 'CAPAG');
    expect(capag(const []).single.situacao, SituacaoFonte.naoLigada);
    expect(
      capag([Capag.de(_dados)!.fonte]).single.situacao,
      SituacaoFonte.lida,
    );
  });

  for (final largura in [360.0, 1280.0]) {
    testWidgets('ficha traz nota, data-base e limite em $largura', (t) async {
      await _radar(t, largura, {'municipio': 'Almas'}, _dados);
      expect(find.text('Nota B+'), findsOneWidget);
      expect(
        find.text('Tesouro Nacional · Posição de 01/09/2026, contas de 2025'),
        findsOneWidget,
      );
      expect(find.text('Não avalia a sua empresa.'), findsNothing);
      await t.tap(find.text('Contas da prefeitura (CAPAG)'));
      await t.pumpAndSettle();
      expect(find.text('Não avalia a sua empresa.'), findsOneWidget);
      expect(find.textContaining('Licença: ODbL.'), findsOneWidget);
      expect(t.takeException(), isNull);
      await _radar(t, largura, {'municipio': 'Colméia'}, _dados);
      expect(find.text('Sem registro na base.'), findsOneWidget);
      expect(t.takeException(), isNull);
    });
  }

  testWidgets('desligada, nada muda na ficha nem na lista', (t) async {
    await _radar(t, 360, {'municipio': 'Almas'}, {'ativa': false});
    expect(find.text('Contas da prefeitura (CAPAG)'), findsNothing);
    expect(find.textContaining('Siconfi, CAPAG, MapBiomas'), findsOneWidget);
    await _radar(t, 360, {'lista': 'municipios'}, {'ativa': false});
    expect(find.textContaining('CAPAG'), findsNothing);
  });

  testWidgets('lista do celular mostra a nota de cada município', (t) async {
    await _radar(t, 360, {'lista': 'municipios'}, _dados);
    expect(find.text('Centro · CAPAG: B+'), findsOneWidget);
    expect(find.text('Centro · CAPAG: Sem registro'), findsOneWidget);
    expect(t.takeException(), isNull);
  });
}
