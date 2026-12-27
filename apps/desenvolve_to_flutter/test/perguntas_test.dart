import 'package:desenvolve_to_triovia/analises/fontes.dart';
import 'package:desenvolve_to_triovia/analises/perguntas.dart';
import 'package:desenvolve_to_triovia/cerrado.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

Fonte _f(String nome, [SituacaoFonte s = SituacaoFonte.lida]) =>
    (nome: nome, mostra: 'Dado de $nome.', situacao: s, datas: 'Base de teste');

void main() {
  test('toda fonte do app tem pergunta, e nenhuma some ou repete', () {
    final todas = todasFontes(const {});
    final grupos = fontesPorPergunta(todas);
    expect(grupos.map((g) => g.$1), isNot(contains('Outras fontes')));
    final nomes = [for (final g in grupos) ...g.$2.map((f) => f.nome)];
    expect(nomes.toSet().length, nomes.length);
    expect(nomes.toSet(), todas.map((f) => f.nome).toSet());
  });

  test('fonte ligada substitui a linha genérica; a nova vai para o fim', () {
    final todas = todasFontes(
      const {},
      oficiais: [_f('INPE DETER'), _f('INPE Queimadas'), _f('Fonte Nova')],
    );
    final grupos = {for (final g in fontesPorPergunta(todas)) g.$1: g.$2};
    final lugar = grupos['O que conferir no lugar do projeto?']!;
    expect(lugar.where((f) => f.nome.startsWith('INPE')).map((f) => f.nome), [
      'INPE DETER',
      'INPE Queimadas',
    ]);
    expect(grupos['Outras fontes']!.single.nome, 'Fonte Nova');
  });

  test('busca pelo nome da fonte explica por que não achou', () {
    final desligadas = todasFontes(const {});
    final r = buscaDeFonte('ibama', desligadas)!;
    expect(r.nome, 'A fonte IBAMA ainda não está ligada ao Radar.');
    expect(r.texto, contains('Não quer dizer que não exista registro'));

    final ligada = todasFontes(const {}, oficiais: [_f('IBAMA')]);
    expect(buscaDeFonte(' Ibama ', ligada)!.nome, contains('não um item'));
    final muda = todasFontes(
      const {},
      oficiais: [_f('ANA', SituacaoFonte.semLeitura)],
    );
    expect(
      buscaDeFonte('ana', muda)!.nome,
      'A fonte ANA está sem leitura agora.',
    );
    // Não afirma se a CONAB está ligada: aqui não dá para saber.
    expect(buscaDeFonte('conab', desligadas)!.nome, isNot(contains('ligada')));
  });

  test('busca comum não vira aviso de fonte', () {
    final todas = todasFontes(const {});
    for (final q in ['', '  ', 'anan', 'Ananás', 'estado', 'zzz']) {
      expect(buscaDeFonte(q, todas), isNull, reason: q);
    }
  });

  for (final largura in [360.0, 1000.0]) {
    testWidgets('página por pergunta cabe em $largura px', (t) async {
      final s = t.ensureSemantics();
      t.view
        ..physicalSize = Size(largura, 800)
        ..devicePixelRatio = 1;
      addTearDown(t.view.reset);
      await t.pumpWidget(
        MaterialApp(
          theme: temaCerrado(),
          home: Scaffold(
            body: SingleChildScrollView(
              child: FontesPorPergunta(todasFontes(const {})),
            ),
          ),
        ),
      );
      expect(t.takeException(), isNull);
      expect(find.text('Que recurso está aberto?'), findsOneWidget);
      expect(
        find.bySemanticsLabel('Como estão as contas da prefeitura?'),
        findsOneWidget,
      );
      expect(find.text('Não ligada'), findsWidgets);
      s.dispose();
    });
  }
}
