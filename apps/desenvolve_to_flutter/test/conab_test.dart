// Referências da CONAB com dados sintéticos: ficha e simulador, sem servidor.
import 'package:desenvolve_to_triovia/analises/conab.dart';
import 'package:desenvolve_to_triovia/analises/conab_view.dart';
import 'package:desenvolve_to_triovia/analises/formulario_view.dart';
import 'package:desenvolve_to_triovia/analises/insumos.dart';
import 'package:desenvolve_to_triovia/cerrado.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

const _soja = {
  'id': '4744',
  'grupo': 'soja',
  'produto': 'Soja em grão',
  'praca': 'Região de Porto Nacional',
  'data': '2026-11',
  'valor': 120.0,
  'unidade': 'saca de 60 kg',
  'por_kg': 2.0,
  'aviso': '',
};
const _boi = {
  'id': '4193',
  'grupo': 'boi',
  'produto': 'Boi gordo',
  'praca': 'Média do Tocantins',
  'data': '2026-10',
  'valor': 25.0,
  'unidade': 'quilo',
  'por_kg': 25.0,
  'aviso': 'a CONAB pesquisa por arroba de 15 kg; o valor por quilo é o que ela publica, não o preço da carne desossada.',
};
const _dados = <String, dynamic>{
  'ativa': true,
  'precos': [_soja, _boi],
  'sugestoes': [_soja, _boi],
  'custos': [
    {
      'id': '4744',
      'produto': 'Soja',
      'praca': 'Pedro Afonso',
      'data': '2026-03',
      'safra': '',
      'unidade': 'saca de 60 kg',
      'operacional_ha': 5000.0,
      'operacional_unidade': 100.0,
    },
  ],
  'safras': [
    {
      'grupo': 'soja',
      'produto': 'Soja',
      'safra': '2026/27',
      'levantamento': '3º levantamento',
      'area_mil_ha': 1716.7,
      'producao_mil_t': 5946.6,
      'produtividade_kg_ha': 3464,
      'safra_anterior': '2025/26',
      'producao_anterior_mil_t': 5994.0,
    },
  ],
  'sem_preco': ['Gergelim'],
  'fontes': [
    {
      'id': 'precos_regiao',
      'data_base': '2026-11',
      'verificado_em': '2026-12-26T22:47:00+00:00',
    },
    {
      'id': 'custos',
      'data_base': '2026-03',
      'verificado_em': '2026-12-25T22:47:00+00:00',
    },
  ],
  'vencida': false,
  'credito': 'Fonte: Conab, Portal de Informações',
  'portal': 'https://exemplo.invalid/',
};

Future<void> _abrir(WidgetTester t, Widget w, [double largura = 360]) async {
  t.view
    ..devicePixelRatio = 1
    ..physicalSize = Size(largura, 5000);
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

Future<void> _tocar(WidgetTester t, Finder f) async {
  await t.ensureVisible(f);
  await t.tap(f);
  await t.pumpAndSettle();
}

Future<void> _escolherSoja(WidgetTester t) async {
  await _tocar(t, find.text('Ver preços de referência da CONAB (opcional)'));
  await _tocar(t, find.text('Escolha o produto…'));
  await _tocar(t, find.text('Soja em grão').last);
}

void main() {
  test('datas, milhar e fonte por extenso', () {
    expect(mesAno('2026-11'), 'nov.\u00a02026');
    expect(mesAno('2026/27'), '2026/27');
    expect(safrasConab(_dados).single.valor, '5.946,6\u00a0mil\u00a0t');
    expect(
      safrasConab(_dados).single.origem,
      '1.716,7 mil hectares. 2025/26: 5.994\u00a0mil\u00a0t',
    );
    expect(
      fontesConab(_dados),
      'Fonte: Conab, Portal de Informações. Preços até nov.\u00a02026, custos até '
      'mar.\u00a02026. Conferido em 25/12/2026.',
      reason: 'vale a conferência mais antiga',
    );
    expect(
      fontesConab({..._dados, 'vencida': true}),
      contains('pode haver dado mais novo'),
    );
    expect(
      fontesConab({..._dados, 'aviso': 'Em teste: uso interno.'}),
      endsWith('Conferido em 25/12/2026. Em teste: uso interno.'),
    );
    expect(
      origemSugestao(_boi),
      'Boi gordo, Média do Tocantins, out.\u00a02026',
    );
  });

  for (final largura in [360.0, 1000.0]) {
    testWidgets('ficha mostra praça, mês e unidade em $largura px', (t) async {
      await _abrir(t, const FichaConab(_dados), largura);
      expect(t.takeException(), isNull);
      expect(
        find.text('Região de Porto Nacional, nov.\u00a02026'),
        findsOneWidget,
      );
      expect(find.text('R\$\u00a0120,00'), findsOneWidget);
      expect(find.text('por saca de 60 kg'), findsNWidgets(2));
      expect(find.textContaining('Gergelim: a CONAB não'), findsOneWidget);
      expect(
        find.textContaining('Boi gordo: a CONAB pesquisa por arroba'),
        findsOneWidget,
      );
      expect(
        find.textContaining('Pedro Afonso, mar.\u00a02026'),
        findsOneWidget,
      );
    });
  }

  testWidgets('desligada ou sem dado, a ficha não ganha nada', (t) async {
    await _abrir(t, const FichaConab({'ativa': false}));
    expect(find.byType(Text), findsNothing);
    await _abrir(t, const FichaConab({'ativa': true, 'precos': []}));
    expect(find.byType(Text), findsNothing);
  });

  testWidgets('sem a chave do servidor, o simulador não oferece a CONAB', (
    t,
  ) async {
    await _abrir(
      t,
      FormularioView(
        formulario: Formulario(),
        modelos: const [],
        aoMudar: () {},
      ),
    );
    expect(find.textContaining('CONAB'), findsNothing);
  });

  testWidgets('sugestão só entra com aceite, mostra a origem e desfaz', (
    t,
  ) async {
    final f = Formulario()..['precoMP'] = '1,37';
    var mudancas = 0;
    final rotas = <String>[];
    await _abrir(
      t,
      FormularioView(
        formulario: f,
        modelos: const [],
        aoMudar: () => mudancas++,
        lerConab: (rota) async {
          rotas.add(rota);
          return _dados;
        },
      ),
    );
    expect(rotas, isEmpty, reason: 'só busca quando a pessoa abre');
    await _escolherSoja(t);
    expect(rotas, ['/territorial/municipalities/Palmas/conab']);
    expect(find.textContaining('Custo operacional, só para'), findsOneWidget);
    expect(f['precoMP'], '1,37', reason: 'ver não troca o valor declarado');
    expect(mudancas, 0);

    await _tocar(t, find.textContaining('no custo da matéria-prima (hoje'));
    expect(f['precoMP'], '2,00');
    expect(f['precoVenda'], '2,20', reason: 'o outro campo não muda');
    expect(mudancas, 1);
    expect(
      find.text(
        'No custo da matéria-prima: R\$\u00a02,00 por quilo. Fonte: Conab '
        '(Soja em grão, Região de Porto Nacional, nov.\u00a02026, '
        'R\$\u00a0120,00 por saca de 60 kg). Antes: R\$\u00a01,37.',
      ),
      findsOneWidget,
    );

    await _tocar(t, find.text('Desfazer'));
    expect(f['precoMP'], '1,37');
    expect(find.text('Desfazer'), findsNothing);
    expect(t.takeException(), isNull);
  });

  testWidgets('valor digitado depois do aceite deixa de ser da CONAB', (
    t,
  ) async {
    final f = Formulario();
    await _abrir(
      t,
      FormularioView(
        formulario: f,
        modelos: const [],
        aoMudar: () {},
        lerConab: (_) async => _dados,
      ),
    );
    await _escolherSoja(t);
    await _tocar(t, find.textContaining('no preço de venda (hoje'));
    expect(find.textContaining('Fonte: Conab (Soja'), findsOneWidget);
    f['precoVenda'] = '9,00';
    t.state<FormularioViewState>(find.byType(FormularioView)).sincronizar();
    await t.pumpAndSettle();
    expect(find.textContaining('Fonte: Conab (Soja'), findsNothing);
    expect(f['precoVenda'], '9,00');
  });
}
