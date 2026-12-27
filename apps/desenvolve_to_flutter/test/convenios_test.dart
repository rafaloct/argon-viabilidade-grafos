import 'package:desenvolve_to_triovia/analises/convenios.dart';
import 'package:desenvolve_to_triovia/analises/motor.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

Map<String, dynamic> _item(int n, String situacao, String nome) => {
  'proposta': '$n/2026',
  'convenio': situacao == 'analise' ? null : '90000$n',
  'ano': 2026,
  'orgao': 'MINISTERIO SINTETICO',
  'objeto': 'OBRA SINTETICA $n',
  'situacao': situacao,
  'situacao_nome': nome,
  'situacao_fonte': 'Convênio Anulado',
  'repasse_rs': 1000.0 * n,
  'pago_rs': null,
  'vigencia_fim': '2028-01-31',
};

Map<String, dynamic> _pronta(List<Map<String, dynamic>> itens) => {
  'ativo': true,
  'situacao': 'pronta',
  'fonte': 'Transferegov',
  'pagina': 'https://exemplo.invalid',
  'licenca': 'ODbL',
  'base': '2026-12-26T11:23:51',
  'lido_em': '2026-12-27T01:00:00+00:00',
  'desde': 2023,
  'sem_resposta': 0,
  'copia_antiga': false,
  'itens': itens,
};

void main() {
  Future<void> abrir(WidgetTester t, Map<String, dynamic> d) async {
    t.view.physicalSize = const Size(360, 2400);
    t.view.devicePixelRatio = 1;
    addTearDown(t.view.reset);
    await t.pumpWidget(
      MaterialApp(
        home: Scaffold(body: SingleChildScrollView(child: ConveniosView(d))),
      ),
    );
  }

  testWidgets('desligado não mostra nada', (t) async {
    await abrir(t, {'ativo': false});
    expect(find.byType(Text), findsNothing);
  });

  testWidgets('mostra valor, situação e fonte, e esconde o excesso', (t) async {
    await abrir(
      t,
      _pronta([
        _item(1, 'andamento', 'Em andamento'),
        _item(2, 'encerrado', 'Encerrado'),
        for (var n = 3; n < 9; n++) _item(n, 'analise', 'Em análise'),
      ]),
    );
    expect(find.text('8'), findsOneWidget);
    expect(find.text('Em andamento, até 31/01/2028'), findsNothing);
    await t.tap(find.text('Convênios da prefeitura'));
    await t.pumpAndSettle();
    expect(find.text('Em andamento, até 31/01/2028'), findsOneWidget);
    // Anulado não pode aparecer só como "encerrado".
    expect(find.text('Convênio Anulado'), findsOneWidget);
    expect(find.text('A fonte não informa pagamento.'), findsNWidgets(2));
    expect(find.textContaining('não some os dois'), findsOneWidget);
    expect(find.text('Proposta 8/2026'), findsNothing);
    await t.tap(find.text('Ver mais 3'));
    await t.pumpAndSettle();
    expect(find.text('Proposta 8/2026'), findsOneWidget);
    expect(t.takeException(), isNull);
  });

  testWidgets('vazio e fonte fora são ditos de forma diferente', (t) async {
    await abrir(t, _pronta([]));
    expect(find.text('Sem registro na base desde 2023.'), findsOneWidget);
    await abrir(t, {
      'ativo': true,
      'situacao': 'indisponivel',
      'fonte': 'Transferegov',
      'pagina': 'https://exemplo.invalid',
    });
    expect(find.textContaining('não respondeu'), findsOneWidget);
    expect(find.textContaining('Sem registro'), findsNothing);
  });

  test('resumo conta cada situação no singular e no plural', () {
    expect(
      resumoConvenios([
        _item(1, 'andamento', ''),
        _item(2, 'recusado', ''),
        _item(3, 'encerrado', ''),
        _item(4, 'encerrado', ''),
      ], '2023'),
      '4 pedidos feitos desde 2023 ou ainda no prazo: 1 em andamento, '
      '1 recusado, 2 encerrados.',
    );
  });

  test('maiúsculas viram frase sem estragar nome e sigla', () {
    expect(
      semMaiusculas(
        'RECAPEAMENTO EM CBUQ NO MUNICÍPIO DE PORTO NACIONAL - TO.',
        'Porto Nacional',
      ),
      'Recapeamento em CBUQ no município de Porto Nacional - TO.',
    );
  });

  test('insiste enquanto a fonte é lida e desiste com aviso', () async {
    var n = 0;
    final esquecidas = <String>[];
    final d = await lerConvenios(
      (_) async => {'situacao': ++n < 3 ? 'buscando' : 'pronta'},
      esquecidas.add,
      '/r',
      espera: Duration.zero,
    );
    expect((d['situacao'], esquecidas.length), ('pronta', 2));
    await expectLater(
      lerConvenios(
        (_) async => {'situacao': 'buscando'},
        (_) {},
        '/r',
        espera: Duration.zero,
        vezes: 2,
      ),
      throwsA(isA<FalhaDoMotor>()),
    );
  });
}
