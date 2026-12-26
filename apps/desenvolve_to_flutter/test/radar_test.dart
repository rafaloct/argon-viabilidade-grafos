import 'package:desenvolve_to_triovia/analises/formato.dart';
import 'package:desenvolve_to_triovia/analises/leitura.dart';
import 'package:desenvolve_to_triovia/analises/radar.dart';
import 'package:desenvolve_to_triovia/analises/radar_view.dart';
import 'package:desenvolve_to_triovia/analises/territorio.dart';
import 'package:desenvolve_to_triovia/analises/territorio_view.dart';
import 'package:desenvolve_to_triovia/cerrado.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

/// Base sintética: nenhum órgão, pessoa ou valor real.
Map<String, dynamic> _opp(
  String titulo,
  String categoria,
  String status, {
  Object? valor = 398000.0,
  String prazo = 'Exercício 2026',
  Map<String, dynamic> detalhes = const {},
  List<String> municipios = const ['Almas', 'Mateiros', 'Peixe', 'Lajeado'],
}) => {
  'titulo': titulo,
  'categoria': categoria,
  'status': status,
  'descricao': 'Texto da fonte sobre $titulo',
  'valor_global': valor,
  'prazo_submissao': prazo,
  'municipios_elegiveis': municipios,
  'orgao_concessor': 'Órgão sintético',
  'link_oficial': 'https://www.exemplo.invalid/pagina',
  'detalhes': detalhes,
};

final _linha = _opp(
  'Linha FNO sintética',
  'Linha Constitucional FNO (BASA)',
  'Recursos Disponíveis',
  prazo: 'Contínuo 2026',
  detalhes: {'publico_alvo': 'Pequenos produtores fictícios'},
)..['pendencias_verificacao'] = ['PEND-SINTETICA'];

final _opps = [
  _linha,
  _opp(
    'Safra',
    'Plano Safra 2026/2027',
    'Vigente',
    valor: 2e9,
    municipios: ['Todos os 139 municípios do Tocantins'],
  ),
  _opp(
    'Ponte',
    'Transferência Especial (Transferegov)',
    'IMPEDIDO',
    detalhes: {
      'motivo_impedimento': 'Faltou o plano de trabalho',
      'beneficiario': 'Almas',
    },
  ),
  _opp(
    'Escola',
    'Emenda Parlamentar Federal',
    'CIENTE',
    valor: null,
    detalhes: {'beneficiario': 'Peixe'},
  ),
  _opp(
    'Edição 1',
    'Publicação Oficial Estadual',
    'Verificar na fonte',
    valor: 5e8,
    prazo: 'Verificar na fonte',
  ),
];

const _feed = {
  'fontes': {
    'a': {'atualizado_em': '2026-12-27T01:30:00+00:00'},
    'b': {'atualizado_em': '2026-12-27T14:00:00+00:00'},
  },
};

Map<String, dynamic> _municipio(String nome) => {
  'nome': nome,
  'codigo_ibge': nome.hashCode,
  'regiao': 'Jalapão',
  'tipologia_pndr': 'Baixa Renda e Baixo Dinamismo',
  'prioritario_fno': true,
};

Future<Map<String, dynamic>> _servidor(String rota) async =>
    switch (Uri.parse(rota).path) {
      '/territorial/municipalities' => {
        'municipalities': [_municipio('Almas'), _municipio('Palmas')],
        'cobertura': {'total_ibge': 139},
      },
      '/territorial/opportunities' => {'opportunities': _opps, 'feed': _feed},
      '/static/geo/to_municipios.geojson' => {'features': []},
      _ => throw StateError('rota inesperada: $rota'),
    };

Future<void> _abrir(WidgetTester t, Widget w, double largura) async {
  t.view
    ..devicePixelRatio = 1
    ..physicalSize = Size(largura, 6000);
  addTearDown(t.view.reset);
  await t.pumpWidget(
    MaterialApp(
      theme: temaCerrado(),
      home: Scaffold(
        body: SingleChildScrollView(
          child: Padding(padding: const EdgeInsets.all(14), child: w),
        ),
      ),
    ),
  );
  await t.pumpAndSettle();
}

double _contraste(Color a, Color b) {
  final (x, y) = (a.computeLuminance(), b.computeLuminance());
  return (x > y ? x + 0.05 : y + 0.05) / (x > y ? y + 0.05 : x + 0.05);
}

void main() {
  test('cada oportunidade fica em um grupo só e a soma é o total', () {
    final g = agruparRadar(_opps);
    expect(
      {for (final e in g.entries) e.key: e.value.length},
      {
        SituacaoRadar.procurar: 2,
        SituacaoRadar.destinada: 1,
        SituacaoRadar.impedida: 1,
        SituacaoRadar.diario: 1,
      },
    );
    expect(g.values.expand((x) => x).toSet(), _opps.toSet());
    // Emenda ao vivo sem nome do beneficiário não vira inscrição aberta.
    final semNome = _opp('X', 'Emenda Parlamentar Federal', 'CIENTE')
      ..['cobertura'] = 'live';
    expect(situacaoRadar(semNome), SituacaoRadar.destinada);
    expect(quemPode(semNome), 'Só quem já foi indicado na fonte');
  });

  test('quem pode vem primeiro; sem a informação, mostra a situação', () {
    final sem = _opp('S', 'FINEP', 'Aberto para Cooperativas');
    final g = agruparRadar([sem, _linha])[SituacaoRadar.procurar]!;
    expect(g, [_linha, sem]);
    expect(
      quemPode(sem),
      'O Radar não tem essa informação. Situação na fonte: Aberto para '
      'Cooperativas.',
    );
  });

  test('quem tem dia final vem antes, do mais próximo ao mais distante', () {
    Map<String, dynamic> com(String id, String prazo) => {
      ..._opp(id, 'Programa federal com prazo', 'Aberto para propostas'),
      'cobertura': 'live',
      'prazo_submissao': prazo,
    };
    final (longe, perto) = (
      com('L', 'Até 15/02/2027'),
      com('P', 'Até 31/12/2026'),
    );
    final g = agruparRadar([_linha, longe, perto]);
    expect(g[SituacaoRadar.procurar], [perto, longe, _linha]);
  });

  test('situação impedida ou incerta nunca aparece como positiva', () {
    expect(tomSituacao('Impedido por Rejeição do Plano'), Tom.ruim);
    expect(tomSituacao('Ativo · orçamento pendente'), Tom.atencao);
    expect(tomSituacao('Verificar na fonte'), Tom.atencao);
    expect(tomSituacao('Aberto para Convênios'), Tom.bom);
    expect(tomSituacao('CIENTE'), Tom.neutro);
    expect(tomSituacao(null), Tom.neutro);
  });

  test('números do topo conferem com a base', () {
    final r = ResumoRadar(_opps, _feed);
    expect(r.total, _opps.length);
    // Safra + linha + ponte; a escola não tem valor e o Diário fica fora.
    expect(r.valorTotal, 2e9 + 398000 * 2);
    expect(r.comValor, 3);
    expect(r.valorNacional, 2e9);
    expect(valorCurto(r.valorTotal), 'R\$\u00a02 bilhões');
    expect(valorCurto(305301120809), 'R\$\u00a0305,30 bilhões');
    // A leitura mais antiga, já no dia certo de Brasília.
    expect(dataHora(r.dataBase!), '26/12/2026 às 22:30');
  });

  test('vencem em 30 dias: contado da data-base, com os dois extremos', () {
    ResumoRadar com(List<String> prazos, [Map<String, dynamic> feed = _feed]) =>
        ResumoRadar([
          for (final p in prazos) _opp(p, 'FINEP', 'Vigente', prazo: p),
        ], feed);
    // Data-base 26/12/2026; o limite é 25/01/2027.
    final r = com([
      'até 25/12/2026',
      'até 26/12/2026',
      '2027-01-25',
      'de 01/12/2026 a 26/01/2027',
      'Exercício 2026',
      '31/02/2027',
    ]);
    expect(r.comDiaFinal, 4);
    expect(r.vencemEm30Dias, 2);
    // Sem data completa não é zero: é "não dá para saber".
    expect(com(['Exercício 2026', 'Contínuo 2026']).vencemEm30Dias, isNull);
    expect(com(['26/12/2026'], const {}).vencemEm30Dias, isNull);
    // Impedida não conta como prazo a cumprir.
    final impedida = _opp('I', 'FINEP', 'IMPEDIDO', prazo: '27/12/2026');
    expect(ResumoRadar([impedida], _feed).vencemEm30Dias, isNull);
  });

  test('sigla só é explicada quando está no glossário', () {
    expect(siglasEm('Linha FNO (BASA) e FNO Verde, XYZ'), ['FNO', 'BASA']);
    expect(siglasEm('FAPTO'), ['FAPTO']);
    expect(glossarioRadar.keys, containsAll(['FNO', 'DOE', 'DOU', 'PNDR']));
  });

  for (final largura in [360.0, 1100.0]) {
    testWidgets('topo: conclusão, três números e três passos em $largura', (
      t,
    ) async {
      await _abrir(t, ResumoRadarView(ResumoRadar(_opps, _feed)), largura);
      expect(t.takeException(), isNull);
      expect(
        find.text('Hoje há 2 linhas e programas que você pode procurar.'),
        findsOneWidget,
      );
      expect(find.textContaining('1 está impedida'), findsOneWidget);
      expect(
        find.textContaining('Nenhuma das 2 informa o dia final do prazo'),
        findsOneWidget,
      );
      expect(find.text('5'), findsOneWidget);
      expect(find.text('R\$\u00a02 bilhões'), findsOneWidget);
      expect(find.text('Sem data'), findsOneWidget);
      expect(find.textContaining('Isso não quer dizer'), findsOneWidget);
      expect(find.textContaining('26/12/2026 às 22:30'), findsOneWidget);
      for (final p in ['1. Ache', '2. Confira se pode', '3. Prepare e envie']) {
        expect(find.text(p), findsOneWidget);
      }
      await t.tap(find.text('O que cada sigla quer dizer'));
      await t.pump();
      expect(
        find.textContaining('Este Radar ainda não lê o DOU'),
        findsOneWidget,
      );
      expect(t.takeException(), isNull);
    });

    testWidgets('cartão: quem pode, valor, prazo e fonte em $largura', (
      t,
    ) async {
      await _abrir(t, RadarOportunidades(_opps), largura);
      expect(t.takeException(), isNull);
      for (final r in ['Quem pode', 'Prazo']) {
        expect(find.text(r), findsNWidgets(_opps.length));
      }
      expect(find.text('Pequenos produtores fictícios'), findsOneWidget);
      expect(find.text('Só quem já foi indicado: Almas'), findsOneWidget);
      expect(find.text('Abrir exemplo.invalid'), findsNWidgets(_opps.length));
      expect(find.text('Impedida'), findsOneWidget);
      expect(
        find.text('Por que está impedida: Faltou o plano de trabalho'),
        findsOneWidget,
      );
      expect(find.text('Valor citado no texto'), findsOneWidget);
      expect(find.text('Valor não informado na fonte'), findsOneWidget);
      expect(find.text('Não informado. Confira na fonte.'), findsOneWidget);
      expect(find.text('Pendência de verificação'), findsOneWidget);
      // Primeira ocorrência da sigla traduzida, uma vez só.
      expect(
        find.textContaining('FNO: Fundo Constitucional', findRichText: true),
        findsOneWidget,
      );
      // O texto da fonte continua inteiro nos detalhes.
      expect(
        find.text('Situação na fonte: Recursos Disponíveis'),
        findsNothing,
      );
      await t.tap(find.text('Ver detalhes').first);
      await t.pump();
      expect(
        find.text('Situação na fonte: Recursos Disponíveis'),
        findsOneWidget,
      );
      expect(
        find.text('Texto da fonte sobre Linha FNO sintética'),
        findsOneWidget,
      );
      expect(
        find.text('Municípios: Almas, Mateiros, Peixe, Lajeado'),
        findsOneWidget,
      );
    });

    testWidgets('página: alvos, rótulos e contraste em $largura', (t) async {
      final s = t.ensureSemantics();
      await _abrir(
        t,
        TerritorioView(ler: _servidor, esquecer: (_) {}),
        largura,
      );
      expect(t.takeException(), isNull);
      await expectLater(t, meetsGuideline(androidTapTargetGuideline));
      await expectLater(t, meetsGuideline(labeledTapTargetGuideline));
      await expectLater(t, meetsGuideline(textContrastGuideline));
      s.dispose();
    });
  }

  testWidgets('lista traz em texto as cinco camadas do mapa', (t) async {
    final s = t.ensureSemantics();
    await _abrir(t, TerritorioView(ler: _servidor, esquecer: (_) {}), 360);
    final contagem = contagemPorMunicipio(_opps);
    expect(contagem['almas'], 4);
    expect(contagem['palmas'], isNull);
    expect(
      t.getSemantics(find.text('Almas')),
      isSemantics(
        isButton: true,
        hasTapAction: true,
        label:
            'Almas\nInvestimento: sem registro na base\nRegião: Jalapão\nPNDR: Baixa Renda e Baixo Dinamismo\n'
            'FNO: prioritário (até 100%)\n4 oportunidades',
      ),
    );
    expect(
      linhasMunicipio(_municipio('Palmas'), contagem).last,
      'Nenhuma oportunidade própria',
    );
    expect(linhasMunicipio({'nome': 'X', 'dados_parciais': true}, {}), [
      'Região: não informada',
      'PNDR: não auditado',
      'FNO: apenas dados do IBGE',
      'Nenhuma oportunidade própria',
    ]);
    s.dispose();
  });

  testWidgets('região filtra também as oportunidades e a ficha abre', (
    t,
  ) async {
    final pedidas = <String>[];
    Future<Map<String, dynamic>> ler(String rota) {
      pedidas.add(Uri.decodeFull(rota));
      return rota.contains('municipalities/')
          ? Future.value(const {
              'municipio': {'nome': 'Almas'},
            })
          : _servidor(rota);
    }

    await _abrir(t, TerritorioView(ler: ler, esquecer: (_) {}), 360);
    await t.tap(find.text('Todas as regiões'));
    await t.pumpAndSettle();
    await t.tap(find.text('Jalapão').last);
    await t.pumpAndSettle();
    expect(pedidas, contains('/territorial/opportunities?regiao=Jalapão'));
    expect(find.text('5 com os filtros escolhidos.'), findsOneWidget);
    await t.ensureVisible(find.text('Almas'));
    await t.tap(find.text('Almas'));
    await t.pumpAndSettle();
    expect(find.bySemanticsLabel(RegExp('^Ficha de Almas')), findsOneWidget);
    expect(find.text('Vocações com fonte oficial'), findsOneWidget);
    expect(
      find.textContaining('Sem registro acima da média nas fontes oficiais'),
      findsOneWidget,
    );
    // O painel abre por cima e a lista continua no mesmo lugar.
    await t.sendKeyEvent(LogicalKeyboardKey.escape);
    await t.pumpAndSettle();
    expect(find.bySemanticsLabel(RegExp('^Ficha de Almas')), findsNothing);
    expect(find.text('5 com os filtros escolhidos.'), findsOneWidget);
    expect(t.takeException(), isNull);
  });

  testWidgets('teclado chega aos botões e o foco fica visível', (t) async {
    await _abrir(t, RadarOportunidades([_linha]), 360);
    BorderSide? borda(String rotulo) => t
        .widget<Material>(
          find
              .ancestor(of: find.text(rotulo), matching: find.byType(Material))
              .first,
        )
        .shape
        .let((s) => s is OutlinedBorder ? s.side : null);
    expect(borda('Abrir exemplo.invalid')?.width ?? 0, lessThan(3));
    await t.sendKeyEvent(LogicalKeyboardKey.tab);
    await t.pumpAndSettle();
    final foco = borda('Abrir exemplo.invalid')!;
    expect(foco.width, 3);
    expect(_contraste(foco.color, Cerrado.cartao), greaterThan(3));
    await t.sendKeyEvent(LogicalKeyboardKey.tab);
    await t.sendKeyEvent(LogicalKeyboardKey.enter);
    await t.pumpAndSettle();
    expect(find.text('Fechar detalhes'), findsOneWidget);
  });

  test('vocação traz medida, comparação e fonte', () {
    expect(
      evidenciaVocacao({
        'rotulo': 'Grãos',
        'indicador': 'Valor da produção de grãos',
        'valor': 155444.0,
        'unidade': 'mil reais',
        'vezes_media': 1.6,
        'fonte': 'IBGE, tabela 5457',
        'ano': 2025,
      }),
      'Grãos. Valor da produção de grãos: R\$ 155.444.000; '
      '1,6 vez a média do estado; IBGE, tabela 5457, 2025',
    );
    expect(
      evidenciaVocacao({
        'rotulo': 'Turismo',
        'indicador': 'Consta no Mapa do Turismo',
        'valor': null,
        'unidade': 'categoria D',
        'fonte': 'MTur',
        'ano': 2019,
      }),
      'Turismo. Consta no Mapa do Turismo: categoria D; MTur, 2019',
    );
  });

  test('zero e código contábil corrido não vão para a tela', () {
    expect(
      fichaOportunidade({
        'detalhes': {
          'valor_investimento': 2000.0,
          'valor_custeio': 0.0,
          'programacao_orcamentaria': 'ESPAÇOS PÚBLICOS , 44905100000000',
        },
      }),
      [
        'Programação orçamentária: ESPAÇOS PÚBLICOS',
        'Valor investimento: R\$ 2.000,00',
      ],
    );
    expect(
      semCodigoCru('RECURSOS: 1.700.0000.000000 –X'),
      'RECURSOS: 1.700 –X',
    );
    // Valor em reais não é código.
    expect(
      semCodigoCru('R\$ 1.000.000,00 e 1000000'),
      'R\$ 1.000.000,00 e 1000000',
    );
  });

  test('fontes ficam em uma linha, com a data de cada leitura', () {
    final linha = faixaFontes({
      'transferegov': {
        'status': 'ok',
        'itens': 116,
        'atualizado_em': '2026-12-26T17:07:12Z',
      },
      'doe_to': {'status': 'falha', 'itens': 0},
    });
    expect(linha, contains('Transferegov: 116 itens, 26/12/2026'));
    expect(linha, contains('Diário Oficial do Estado: fonte indisponível'));
    expect(linha, isNot(contains('0 itens')));
  });

  test('valor ausente nunca vira zero', () {
    expect(
      valorOportunidade({'valor_global': null}),
      contains('não informado'),
    );
    expect(numero(null), isNull);
  });
}

extension<T> on T {
  R let<R>(R Function(T) f) => f(this);
}
