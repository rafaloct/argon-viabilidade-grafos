// Fontes oficiais por município com dados sintéticos, sem servidor.
import 'package:desenvolve_to_triovia/analises/fontes.dart';
import 'package:desenvolve_to_triovia/analises/fontes_oficiais.dart';
import 'package:desenvolve_to_triovia/analises/navegador.dart';
import 'package:desenvolve_to_triovia/analises/radar_page.dart';
import 'package:desenvolve_to_triovia/cerrado.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

Map<String, dynamic> _fonte([Map<String, dynamic> m = const {}]) => {
  'id': 'teste',
  'nome': 'ANA',
  'titulo': 'Dado sintético',
  'pagina': 'https://exemplo.invalid',
  'licenca': 'Aberta, com crédito',
  'definicao': 'O que é.',
  'limite': 'O que não prova.',
  'vazio': 'Sem registro na base.',
  'situacao': 'lida',
  'motivo': '',
  'base': 'Até novembro de 2026',
  'lido_em': '2026-12-20T15:00:00+00:00',
  'intermediario': '',
  'pode_haver_mais_nova': false,
  'municipios_com_registro': 12,
  'linhas': [
    {'rotulo': 'Valor', 'valor': 1234.5, 'unidade': 'rs'},
    {'rotulo': 'Área', 'valor': 2100.4, 'unidade': 'ha'},
    {'rotulo': 'Total', 'valor': 3, 'unidade': 'n'},
    {'rotulo': 'Nomes', 'valor': 'Um; Dois', 'unidade': 'texto'},
  ],
  ...m,
};

Future<void> _abrir(WidgetTester t, Widget w, {double largura = 360}) async {
  t.view
    ..devicePixelRatio = 1
    ..physicalSize = Size(largura, 3200);
  addTearDown(t.view.reset);
  await t.pumpWidget(
    MaterialApp(
      theme: temaCerrado(),
      home: Scaffold(body: SingleChildScrollView(child: w)),
    ),
  );
  await t.pumpAndSettle();
}

Widget _ficha(List<Map<String, dynamic>> fontes) =>
    FichaFontesOficiais({'ativa': fontes.isNotEmpty, 'fontes': fontes});

class _NavegadorFalso extends Navegador {
  const _NavegadorFalso(this.consulta);

  @override
  final Map<String, String> consulta;

  @override
  void gravarConsulta(Map<String, String> q) {}
}

void main() {
  testWidgets('fechada mostra número, medida, origem e data', (t) async {
    await _abrir(t, _ficha([_fonte()]));
    for (final s in [
      '1 fonte de ambiente, terra e economia: 1 em dia.',
      'Outras fontes',
      'Dado sintético',
      'R\$ 1.234,50',
      'Valor. Área: 2.100 ha. Total: 3. Nomes: Um; Dois.',
      'ANA · Até novembro de 2026',
    ]) {
      expect(find.text(s), findsOneWidget, reason: s);
    }
    expect(find.text('O que não prova.'), findsNothing);
    expect(t.takeException(), isNull);
  });

  testWidgets('aberta diz o que não prova, a leitura e a licença', (t) async {
    final leitor = t.ensureSemantics();
    await _abrir(t, _ficha([_fonte()]));
    final linha = find.byType(TextButton).first;
    expect(t.getSize(linha).height, greaterThanOrEqualTo(48));
    expect(
      t.getSemantics(linha),
      isSemantics(isButton: true, hasExpandedState: true, isExpanded: false),
    );
    await t.tap(linha);
    await t.pumpAndSettle();
    expect(
      t.getSemantics(find.byType(TextButton).first),
      isSemantics(isExpanded: true),
    );
    for (final s in [
      'Área: 2.100 ha',
      'O que é.',
      'O que não prova.',
      'lida em 20/12/2026 às 12:00; licença: Aberta, com crédito',
      'Conferir em ANA →',
    ]) {
      expect(find.text(s), findsOneWidget, reason: s);
    }
    leitor.dispose();
  });

  testWidgets('agrupa por assunto e conta as situações', (t) async {
    await _abrir(
      t,
      _ficha([
        _fonte({'id': 'rfb', 'titulo': 'Empresas'}),
        _fonte({
          'id': 'ana',
          'titulo': 'Área irrigada',
          'situacao': 'sem_leitura',
          'motivo': 'Caiu.',
          'linhas': <dynamic>[],
        }),
        _fonte({
          'id': 'incra',
          'titulo': 'Assentamentos',
          'pode_haver_mais_nova': true,
        }),
        _fonte({'id': 'ibama', 'titulo': 'Embargos'}),
      ]),
    );
    expect(
      find.text(
        '4 fontes de ambiente, terra e economia: 2 em dia, 1 com base antiga e 1 sem leitura.',
      ),
      findsOneWidget,
    );
    double y(String s) => t.getTopLeft(find.text(s)).dy;
    final ordem = [
      'Ambiente',
      'Embargos',
      'Área irrigada',
      'Terra',
      'Assentamentos',
      'Economia e crédito',
      'Empresas',
    ].map(y).toList();
    expect(ordem, [...ordem]..sort());
    expect(find.text('Outras fontes'), findsNothing);
    expect(find.text('Caiu. Não quer dizer zero.'), findsOneWidget);
    expect(
      find.text('ANA · Até novembro de 2026 · base antiga'),
      findsOneWidget,
    );
  });

  test('número da linha: ano corrente nas queimadas e contagem de nomes', () {
    final q = resumoFonte(
      _fonte({
        'id': 'queimadas',
        'linhas': [
          {'rotulo': 'Focos em 2025', 'valor': 171, 'unidade': 'n'},
          {'rotulo': 'Focos em 2026', 'valor': 172, 'unidade': 'n'},
        ],
      }),
    );
    expect(q.valor, '172');
    expect(q.apoio, 'Focos em 2026. Focos em 2025: 171.');
    final n = resumoFonte(
      _fonte({
        'linhas': [
          {'rotulo': 'Terras', 'valor': 'Uma; Outra', 'unidade': 'texto'},
        ],
      }),
    );
    expect(n.valor, '2');
    expect(n.apoio, 'Uma; Outra.');
  });

  testWidgets('letra a 200% não corta a linha', (t) async {
    t.platformDispatcher.textScaleFactorTestValue = 2;
    addTearDown(t.platformDispatcher.clearTextScaleFactorTestValue);
    await _abrir(
      t,
      _ficha([
        _fonte({'titulo': 'Avisos de desmatamento (DETER)'}),
      ]),
    );
    expect(t.takeException(), isNull);
    expect(find.text('R\$ 1.234,50'), findsOneWidget);
  });

  testWidgets('sem registro não vira zero', (t) async {
    await _abrir(
      t,
      _ficha([
        _fonte({'linhas': <dynamic>[]}),
      ]),
    );
    expect(find.text('Sem registro na base.'), findsOneWidget);
    expect(find.text('0'), findsNothing);
  });

  testWidgets('fonte sem leitura diz o motivo e não mostra número', (t) async {
    await _abrir(
      t,
      _ficha([
        _fonte({
          'situacao': 'sem_leitura',
          'motivo': 'O serviço recusou a consulta.',
          'linhas': <dynamic>[],
          'base': '',
          'lido_em': '',
        }),
      ]),
    );
    expect(find.textContaining('ainda sem leitura'), findsOneWidget);
    expect(find.textContaining('não informou a data'), findsNothing);
    expect(
      find.textContaining('O serviço recusou a consulta.'),
      findsOneWidget,
    );
    expect(find.text('Sem registro na base.'), findsNothing);
  });

  testWidgets('desligadas não ocupam a tela', (t) async {
    await _abrir(t, _ficha([]));
    expect(find.byType(SecaoDados), findsNothing);
  });

  test('estado na página de fontes', () {
    Fonte de(Map<String, dynamic> f) => estadoFontesOficiais({
      'fontes': [f],
    }).single;
    expect(de(_fonte()).situacao, SituacaoFonte.lida);
    expect(de(_fonte()).datas, contains('12 municípios com registro'));
    final velha = de(_fonte({'pode_haver_mais_nova': true}));
    expect(velha.situacao, SituacaoFonte.copiaAntiga);
    expect(velha.datas, contains('pode haver dado mais novo na fonte'));
    final sem = de(_fonte({'situacao': 'sem_leitura', 'motivo': 'Caiu.'}));
    expect(sem.situacao, SituacaoFonte.semLeitura);
    expect(sem.datas, 'Caiu.');
  });

  test('fonte ligada sai da lista do que falta', () {
    List<Fonte> com(String nome) => estadoFontesOficiais({
      'fontes': [
        _fonte({'nome': nome}),
      ],
    });
    // A ficha e a página de fontes dizem o mesmo.
    for (final (nome, _) in naoLigadas) {
      expect(avisoNaoLidas(null), contains(nome));
    }
    expect(avisoNaoLidas(null), endsWith('BNDES e ANA.'));
    expect(avisoNaoLidas(com('INPE Queimadas')), isNot(contains('INPE')));
    expect(avisoNaoLidas(com('INPE Queimadas')), contains('IBAMA'));
    expect(jaLigada('INPE', com('INPE Queimadas')), isTrue);
    expect(jaLigada('ANA', com('ANAC')), isFalse);
  });

  testWidgets('a página de fontes não repete a fonte e avisa a falha', (
    t,
  ) async {
    for (final (falha, ligada) in [
      (false, true),
      (false, false),
      (true, false),
    ]) {
      Future<Map<String, dynamic>> ler(String r) async => switch (r) {
        '/territorial/fontes-oficiais' =>
          falha
              ? throw Exception('sintética')
              : {
                  'fontes': [if (ligada) _fonte()],
                },
        '/territorial/municipalities' => {'municipalities': <dynamic>[]},
        '/territorial/opportunities' => {
          'opportunities': <dynamic>[],
          'feed': {'fontes': <String, dynamic>{}},
        },
        _ => <String, dynamic>{},
      };
      await t.pumpWidget(const SizedBox());
      await _abrir(
        t,
        SizedBox(
          height: 3000,
          child: RadarPage(
            ler: ler,
            esquecer: (_) {},
            navegador: const _NavegadorFalso({'ver': 'fontes'}),
          ),
        ),
      );
      expect(find.text('ANA'), findsOneWidget);
      expect(
        find.textContaining('12 municípios com registro'),
        ligada ? findsOneWidget : findsNothing,
      );
      expect(
        find.text('O estado das outras fontes oficiais não carregou.'),
        falha ? findsOneWidget : findsNothing,
      );
    }
  });
}
