import 'package:desenvolve_to_triovia/analises/fontes.dart';
import 'package:desenvolve_to_triovia/analises/painel_fontes.dart';
import 'package:desenvolve_to_triovia/analises/perguntas.dart';
import 'package:desenvolve_to_triovia/cerrado.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

Map<String, dynamic> _f(
  String nome,
  String estado, [
  Map<String, dynamic> mais = const {},
]) => {'id': nome, 'nome': nome, 'estado': estado, 'titulo': '', ...mais};

final _painel = <String, dynamic>{
  'ativa': true,
  'conferido_em': '2026-12-29T17:32:00+00:00',
  'historico_desde': '2026-12-29T15:00:00+00:00',
  'historico_guardado': true,
  'contagem': {'em_dia': 1, 'desatualizada': 1, 'falhando': 2, 'desligada': 3},
  'servicos': [
    {
      'nome': 'Banco de dados',
      'estado': 'no_ar',
      'detalhe': 'Respondeu a uma leitura de teste.',
      'ms': 41,
    },
    {
      'nome': 'Guarda de arquivos',
      'estado': 'fora',
      'detalhe': 'Não respondeu.',
    },
    {
      'nome': 'Fila de captação',
      'estado': 'desligada',
      'detalhe': 'Não ligada.',
    },
  ],
  'fontes': [
    _f('Transferegov', 'falhando', {
      'lida_em': '2026-12-28T14:33:00+00:00',
      'proxima': '2026-12-29T18:00:00+00:00',
      'proxima_texto': 'Conferida de hora em hora.',
      'registros': 1234,
      'unidade': 'itens na tela',
      'versao': 'abc123def456',
      'erro': 'a fonte demorou demais',
      'historico': [
        {'em': '2026-12-29T17:00:00+00:00', 'estado': 'falhando'},
        {
          'em': '2026-12-28T14:33:00+00:00',
          'estado': 'em_dia',
          'registros': 1234,
          'versao': 'abc123def456',
        },
      ],
    }),
    _f('CONAB', 'em_dia', {'titulo': 'Preços'}),
    _f('CONAB', 'falhando', {'titulo': 'Safras'}),
    _f('INPE DETER', 'desligada'),
    _f('Obras da CODEVASF', 'desligada', {
      'titulo': 'Só na tela da equipe',
      'aviso': 'Não ligada neste servidor.',
    }),
  ],
};

Future<void> _abrir(
  WidgetTester t,
  Future<Map<String, dynamic>> Function(String) ler, {
  double largura = 360,
}) async {
  t.view
    ..physicalSize = Size(largura, 800)
    ..devicePixelRatio = 1;
  addTearDown(t.view.reset);
  await t.pumpWidget(
    MaterialApp(
      theme: temaCerrado(),
      home: Scaffold(
        body: SingleChildScrollView(
          child: ComPainelFontes(
            ler: ler,
            esquecer: (_) {},
            construir: (p) =>
                FontesPorPergunta(todasFontes(const {}), painel: p),
          ),
        ),
      ),
    ),
  );
  await t.pumpAndSettle();
}

void main() {
  test('estado desconhecido nunca vira bom', () {
    expect(EstadoLeitura.de('novidade'), EstadoLeitura.semLeitura);
    expect(EstadoLeitura.de(null), EstadoLeitura.semLeitura);
  });

  test('linha com várias leituras mostra a pior', () {
    final p = PainelFontes(_painel);
    final conab = todasFontes(
      const {},
      conabLida: true,
    ).firstWhere((f) => f.nome == 'CONAB');
    expect(p.de(conab), hasLength(2));
    expect(piorDe(p.de(conab)), EstadoLeitura.falhando);
  });

  test('duas fontes com o mesmo nome não trocam de leitura', () {
    final p = PainelFontes({
      'fontes': [
        _f('ANA', 'desatualizada', {'titulo': 'Área irrigada'}),
        _f('ANA', 'em_dia', {'titulo': 'Estações'}),
      ],
    });
    Fonte ana(String titulo) => (
      nome: 'ANA',
      mostra: '$titulo, na ficha do município.',
      situacao: SituacaoFonte.lida,
      datas: '',
    );
    expect(p.de(ana('Estações')).single.estado, EstadoLeitura.emDia);
    expect(
      p.de(ana('Área irrigada')).single.estado,
      EstadoLeitura.desatualizada,
    );
  });

  test('fonte que a página não lista entra; a já citada não repete', () {
    final nomes = PainelFontes(_painel)
        .faltam(todasFontes(const {}))
        .map((f) => f.nome);
    expect(nomes, ['Obras da CODEVASF']);
  });

  test('desligada não mostra leitura, versão nem registro', () {
    final l = LeituraFonte(
      _f('X', 'desligada', {
        'registros': 9,
        'versao': 'abc',
        'aviso': 'Não ligada.',
      }),
    );
    expect(l.linhas, [('Observação', 'Não ligada.')]);
  });

  for (final largura in [360.0, 1000.0]) {
    testWidgets('serviços e prova da leitura cabem em $largura px', (t) async {
      final s = t.ensureSemantics();
      await _abrir(t, (_) async => _painel, largura: largura);
      expect(find.text('Como está agora'), findsOneWidget);
      expect(
        find.text(
          'Fontes: 1 em dia, 1 desatualizada, 2 falhando, 3 não ligadas.',
        ),
        findsOneWidget,
      );
      expect(find.text('Fora do ar'), findsOneWidget);
      // Transferegov e CONAB; as desligadas não têm o que provar.
      expect(find.text('Ver a captação'), findsNWidgets(2));
      expect(find.textContaining('Resposta em 41 ms.'), findsOneWidget);

      final botao = find.bySemanticsLabel('Captação de Transferegov');
      await t.ensureVisible(botao);
      await t.tap(botao);
      await t.pumpAndSettle();
      expect(t.takeException(), isNull);
      for (final trecho in [
        'Última leitura válida: ',
        'A partir de ',
        '1.234 itens na tela',
        'abc123def456',
        'a fonte demorou demais',
      ]) {
        expect(find.textContaining(trecho), findsWidgets, reason: trecho);
      }
      expect(find.textContaining('Histórico guardado desde'), findsOneWidget);
      s.dispose();
    });
  }

  testWidgets('painel desligado deixa a página como era', (t) async {
    await _abrir(t, (_) async => {'ativa': false});
    expect(find.text('Como está agora'), findsNothing);
    expect(find.text('Ver a captação'), findsNothing);
    expect(find.text('Que recurso está aberto?'), findsOneWidget);
    expect(find.textContaining('não carregou'), findsNothing);
  });

  testWidgets('conferir de novo que falha não deixa o estado velho', (t) async {
    var vez = 0;
    await _abrir(
      t,
      (_) async => ++vez == 1 ? _painel : throw Exception('fora'),
    );
    await t.ensureVisible(find.text('Conferir de novo'));
    await t.tap(find.text('Conferir de novo'));
    await t.pumpAndSettle();
    expect(vez, 2);
    expect(find.text('No ar'), findsNothing);
    expect(
      find.text('A situação dos serviços não carregou agora.'),
      findsOneWidget,
    );
    expect(find.text('Que recurso está aberto?'), findsOneWidget);
  });
}
