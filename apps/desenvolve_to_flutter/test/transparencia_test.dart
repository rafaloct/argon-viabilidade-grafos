import 'package:desenvolve_to_triovia/analises/transparencia.dart';
import 'package:desenvolve_to_triovia/cerrado.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

const _lido = '2026-12-29T19:00:00+00:00';

Map<String, dynamic> _portal(
  List<Map<String, dynamic>> recursos, {
  String situacao = 'confirmada',
  String api = 'NucleoGov',
  String motivo = '',
}) => {
  'ativa': true,
  'situacao': situacao,
  'motivo': motivo,
  'portal': 'https://portal.exemplo',
  'sistemas': [if (situacao != 'sem_adaptador') 'Megasoft'],
  'api': situacao == 'confirmada' ? api : '',
  'documentacao': situacao == 'confirmada' ? 'https://portal.exemplo/api' : '',
  'recursos': recursos,
};

Map<String, dynamic> _r(
  String id,
  String nome,
  int? total, {
  int? ano,
  String erro = '',
  bool antiga = false,
  Map<String, dynamic> mais = const {},
}) => {
  'id': id,
  'nome': nome,
  'total': total,
  'ano': ano,
  'erro': erro,
  'antiga': antiga,
  'lido_em': _lido,
  ...mais,
};

final _brejinho = _portal([
  _r(
    'licitacoes',
    'Licitações',
    1059,
    ano: 2026,
    mais: {
      'abertas': 6,
      'sessoes': [
        {
          'data': '2027-01-06',
          'numero': '12',
          'modalidade': 'CONCORRÊNCIA ELETRÔNICA',
          'objeto': 'CONSTRUÇÃO DE ESCOLA',
        },
      ],
    },
  ),
  _r('convenios', 'Convênios', 187),
  _r('contratos', 'Contratos', null, ano: 2026),
  _r('leis', 'Leis municipais', null, erro: 'o portal demorou demais'),
]);

Future<void> _abrir(
  WidgetTester t,
  Map<String, dynamic> d, {
  double largura = 360,
  double letra = 1,
}) async {
  t.view
    ..physicalSize = Size(largura, 1600)
    ..devicePixelRatio = 1;
  addTearDown(t.view.reset);
  await t.pumpWidget(
    MaterialApp(
      theme: temaCerrado(),
      home: MediaQuery(
        data: MediaQueryData(textScaler: TextScaler.linear(letra)),
        child: Scaffold(
          body: SingleChildScrollView(child: TransparenciaView(d)),
        ),
      ),
    ),
  );
  if (d['ativa'] == true) {
    await t.tap(find.byType(TextButton).first);
    await t.pumpAndSettle();
  }
  expect(t.takeException(), isNull);
}

void main() {
  testWidgets('desligado não ocupa a tela', (t) async {
    await _abrir(t, {'ativa': false});
    expect(find.byType(Text), findsNothing);
  });

  for (final (largura, letra) in [(360.0, 1.0), (360.0, 2.0), (1000.0, 1.0)]) {
    testWidgets('licitações do ano em $largura px, letra $letra', (t) async {
      await _abrir(t, _brejinho, largura: largura, letra: letra);
      for (final s in [
        '1.059 em 2026',
        '6 marcadas como abertas no portal.',
        'Próxima data no portal: 06/01/2027.',
        '06/01/2027 · Concorrência eletrônica · nº 12',
        'Construção de escola',
        'Convênios: 187. Um convênio pode aparecer em mais de um registro.',
        'Contratos: o portal respondeu sem registro.',
        'Leis municipais: não lido, o portal demorou demais.',
      ]) {
        expect(find.textContaining(s), findsWidgets, reason: s);
      }
    });
  }

  testWidgets('portal sem leitura diz o motivo e não mostra número', (t) async {
    await _abrir(
      t,
      _portal([], situacao: 'api_pendente', motivo: 'Exige um token.'),
    );
    expect(find.textContaining('sistema Megasoft'), findsOneWidget);
    expect(find.text('Exige um token.'), findsOneWidget);
    expect(find.textContaining('não lido'), findsOneWidget);
    expect(find.textContaining('em 2026'), findsNothing);
  });

  testWidgets('sistema desconhecido não inventa nome', (t) async {
    await _abrir(t, _portal([], situacao: 'sem_adaptador', motivo: 'x'));
    expect(find.textContaining('não reconhecemos o sistema'), findsOneWidget);
  });

  testWidgets('resposta vazia não vira zero', (t) async {
    await _abrir(t, _portal([_r('licitacoes', 'Licitações', null)]));
    expect(find.textContaining('respondeu sem licitação'), findsOneWidget);
    expect(find.text('0'), findsNothing);
  });

  testWidgets('total sem ano não entra no título', (t) async {
    await _abrir(t, _portal([_r('licitacoes', 'Licitações', 8)]));
    expect(find.textContaining('8 licitações na API'), findsOneWidget);
    expect(find.text('Licitações da prefeitura'), findsNothing);
  });

  testWidgets('portal que não publica licitação diz isso', (t) async {
    await _abrir(t, _portal([_r('estrutura', 'Órgãos e unidades', 30)]));
    expect(find.textContaining('não publica licitações'), findsOneWidget);
    expect(find.text('Órgãos e unidades: 30.'), findsOneWidget);
  });

  testWidgets('leitura velha avisa', (t) async {
    await _abrir(
      t,
      _portal([_r('licitacoes', 'Licitações', 3, ano: 2026, antiga: true)]),
    );
    expect(find.textContaining('base antiga'), findsOneWidget);
  });

  test('só a frase toda em maiúscula muda', () {
    expect(frase('PREGÃO ELETRÔNICO'), 'Pregão eletrônico');
    expect(frase('Obra do SENAI'), 'Obra do SENAI');
    expect(frase(''), '');
  });
}
