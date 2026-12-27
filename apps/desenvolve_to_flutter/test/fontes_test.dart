import 'package:desenvolve_to_triovia/analises/fontes.dart';
import 'package:desenvolve_to_triovia/analises/mapa_to.dart';
import 'package:desenvolve_to_triovia/cerrado.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

Future<void> _abrir(WidgetTester t, Widget w) async {
  t.view
    ..devicePixelRatio = 1
    ..physicalSize = const Size(360, 2400);
  addTearDown(t.view.reset);
  await t.pumpWidget(
    MaterialApp(
      theme: temaCerrado(),
      home: Scaffold(
        backgroundColor: Cerrado.cartao,
        body: SingleChildScrollView(child: w),
      ),
    ),
  );
  await t.pumpAndSettle();
}

/// Resposta sintética no formato de `/credito-rural`.
Map<String, dynamic> _credito([Map<String, dynamic> m = const {}]) => {
  'ano_referencia': '2026',
  'disponivel': true,
  'dataset_url': 'https://exemplo.invalid/sicor',
  'total_custeio_rs': 1000.0,
  'total_investimento_rs': 500.0,
  'total_credito_rural_rs': 1500.0,
  'area_financiada_ha': 12.0,
  'qtd_registros_custeio': 2,
  'qtd_registros_investimento': 1,
  'principais_produtos': [
    {'produto': 'SOJA', 'valor_rs': 900.0},
  ],
  'atualizado_em': '2026-12-26T22:36:07+00:00',
  'stale_cache': false,
  ...m,
};

void main() {
  testWidgets('crédito rural traz valor, ano e data da leitura', (t) async {
    await _abrir(t, CreditoRuralView(_credito()));
    expect(find.text('R\$ 1.500,00'), findsOneWidget);
    expect(find.text('Fonte: Banco Central (SICOR)'), findsOneWidget);
    expect(find.text('Ano 2026 · lida em 26/12/2026 às 19:36'), findsOneWidget);
    expect(find.text('Mais crédito: Soja (R\$ 900,00)'), findsOneWidget);
  });

  testWidgets('parte que não respondeu não vira zero', (t) async {
    await _abrir(
      t,
      CreditoRuralView(
        _credito({'total_custeio_rs': null, 'qtd_registros_custeio': 0}),
      ),
    );
    expect(
      find.text('Custeio: esta parte da fonte não respondeu'),
      findsOneWidget,
    );
    expect(find.text('O total acima está incompleto.'), findsOneWidget);
    expect(find.textContaining('R\$ 0,00'), findsNothing);
  });

  testWidgets('fonte fora, sem registro e cópia antiga se distinguem', (
    t,
  ) async {
    await _abrir(
      t,
      CreditoRuralView(
        _credito({'disponivel': false, 'total_credito_rural_rs': null}),
      ),
    );
    expect(find.textContaining('não respondeu'), findsOneWidget);
    expect(find.textContaining('R\$'), findsNothing);
    await _abrir(
      t,
      CreditoRuralView(
        _credito({
          'total_custeio_rs': 0.0,
          'total_investimento_rs': 0.0,
          'total_credito_rural_rs': 0.0,
          'qtd_registros_custeio': 0,
          'qtd_registros_investimento': 0,
        }),
      ),
    );
    expect(find.text('Sem registro na fonte em 2026.'), findsOneWidget);
    expect(find.textContaining('R\$'), findsNothing);
    await _abrir(t, CreditoRuralView(_credito({'stale_cache': true})));
    expect(find.textContaining('esta é a cópia guardada'), findsOneWidget);
  });

  testWidgets('referência gravada nunca parece leitura ao vivo', (t) async {
    final d = {
      'references': [
        for (final (fonte, ibge) in [
          ('PNCP', '1'),
          ('CONAB', '1'),
          ('PNCP', '2'),
          ('SIDRA', '1'),
        ])
          {
            'fonte': fonte,
            'municipio_ibge': ibge,
            'indicador': 'Indicador sintético',
            'valor': 42.5,
            'unidade': 'R\$/t',
            'periodo': '2025-12',
            'fetched_at': '2026-11-19T00:00:00Z',
            'url': 'https://exemplo.invalid/',
          },
      ],
    };
    expect(referenciasDe(d, 1).map((r) => r['fonte']), ['PNCP']);
    await _abrir(t, ReferenciasView(referenciasDe(d, 1)));
    expect(find.text('R\$ 42,50 por tonelada'), findsOneWidget);
    expect(
      find.text(
        'Referência 12/2025 · gravado em 19/11/2026, não é leitura ao vivo',
      ),
      findsOneWidget,
    );
    await _abrir(t, ReferenciasView(referenciasDe(d, 9)));
    expect(find.textContaining('Sem registro do PNCP'), findsOneWidget);
  });

  test('cada fonte pedida tem estado, e só a lida aparece como lida', () {
    final f = {
      for (final x in fontesDoApp({
        'fontes': {
          'transferegov': {
            'status': 'ok',
            'itens': 116,
            'atualizado_em': '2026-12-26T19:55:28+00:00',
          },
          'doe_to': {'status': 'falha', 'itens': 0},
        },
      }))
        x.nome: x,
    };
    expect(f['Transferegov']!.datas, '116 itens · lida em 26/12/2026 às 16:55');
    expect(f['Diário Oficial do Estado']!.situacao, SituacaoFonte.semLeitura);
    expect(f['Banco Central (SICOR)']!.situacao, SituacaoFonte.lida);
    expect(f.keys.first, 'CONAB');
    expect(f['CONAB']!.mostra, startsWith('Fonte prioritária.'));
    expect(f['CONAB']!.situacao, SituacaoFonte.naoLigada);
    for (final n in ['PNCP', 'CODEVASF']) {
      expect(f[n]!.situacao, SituacaoFonte.gravada, reason: n);
    }
    expect(f['Embrapa']!.situacao, SituacaoFonte.soEquipe);
    for (final n in [
      'Obrasgov',
      'Siconfi',
      'CAPAG',
      'MapBiomas',
      'INPE',
      'ANA',
    ]) {
      expect(f[n]!.situacao, SituacaoFonte.naoLigada, reason: n);
    }
  });

  testWidgets('camadas: uma cor por vez, força, autores e teclado', (t) async {
    final s = t.ensureSemantics();
    var (ativa, forca, autores, fontes) = (0, 1.0, true, false);
    await _abrir(
      t,
      StatefulBuilder(
        builder: (context, mudar) => SeletorCamadas(
          ativa: ativa,
          aoEscolher: (i) => mudar(() => ativa = i),
          forca: forca,
          aoForca: (v) => mudar(() => forca = v),
          autores: autores,
          aoAutores: (v) => mudar(() => autores = v),
          aoFontes: () => fontes = true,
        ),
      ),
    );
    await expectLater(t, meetsGuideline(androidTapTargetGuideline));
    await expectLater(t, meetsGuideline(textContrastGuideline));
    await t.tap(find.text('PNDR'));
    await t.pumpAndSettle();
    expect(camadasBarra[ativa].$2, 'pndr');
    await t.tap(find.text('Autores das emendas'));
    expect(autores, isFalse);
    await t.drag(find.byType(Slider), const Offset(-120, 0));
    await t.pumpAndSettle();
    expect(forca, lessThan(1));
    await t.tap(find.text('Sem cor'));
    await t.pumpAndSettle();
    expect(find.byType(Slider), findsNothing);
    expect(find.textContaining('não existem no app'), findsOneWidget);
    await t.tap(find.text('De onde vêm os dados'));
    expect(fontes, isTrue);
    s.dispose();
  });
}
