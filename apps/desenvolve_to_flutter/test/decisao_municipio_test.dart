// As três perguntas do topo da ficha, com dados sintéticos.
import 'package:desenvolve_to_triovia/analises/capag.dart';
import 'package:desenvolve_to_triovia/analises/decisao_municipio.dart';
import 'package:desenvolve_to_triovia/cerrado.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

const _mun = {'nome': 'Almas', 'codigo_ibge': 1};
final _hoje = DateTime.utc(2026, 12, 27, 9);

Map<String, dynamic> _linha(List<String> onde, {String prazo = ''}) => {
  'id': '$onde$prazo',
  'categoria': 'Linha de crédito',
  'status': 'Vigente',
  'prazo_submissao': prazo,
  'municipios_elegiveis': onde,
};

Map<String, dynamic> _parada(double valor) => {
  'id': 'p$valor',
  'categoria': 'Transferência Especial (Transferegov)',
  'status': 'IMPEDIDO',
  'valor_global': valor,
  'municipios_elegiveis': ['Almas'],
  'detalhes': {
    'parlamentar': 'Autoria sintética',
    'motivo_impedimento': 'Impedido por falta de plano',
  },
};

Capag _capag(Map<String, dynamic> municipios) => Capag.de({
  'ativa': true,
  'posicao': '2026-09-01',
  'ano_base': '2025',
  'municipios': municipios,
})!;

DecisaoMunicipio _decide({
  Capag? capag,
  List<Map<String, dynamic>> impedidas = const [],
  List<Map<String, dynamic>> opps = const [],
  bool ambienteLido = false,
}) => DecisaoMunicipio.de(
  municipio: _mun,
  capag: capag,
  impedidas: impedidas,
  opps: opps,
  dataBase: _hoje,
  ambienteLido: ambienteLido,
);

void main() {
  test('sem leitura, a nota não vira sim nem não', () {
    final d = _decide();
    expect(d.nota, 'Não dá para afirmar');
    expect(d.notaApoio, contains('não está ligada'));
    expect(d.notaLida, isFalse);
  });

  test('ligada: nota, sem nota e fora da base se distinguem', () {
    final c = _capag({
      '1': {'nota': 'C', 'leitura': 'Leitura sintética.'},
    });
    expect(_decide(capag: c).nota, 'Nota C no Tesouro');
    expect(
      _decide(capag: c).notaApoio,
      'Leitura sintética. Posição de 01/09/2026, contas de 2025.',
    );
    final sem = _decide(
      capag: _capag({
        '1': {'nota': 'n.d.', 'leitura': 'Sem cálculo.'},
      }),
    );
    expect(sem.nota, 'Não dá para afirmar');
    expect(sem.notaApoio, startsWith('Sem cálculo.'));
    expect(
      _decide(capag: _capag({})).notaApoio,
      contains('não está na base do Tesouro'),
    );
  });

  test('sem impedida, ausência de alerta não vira regularidade', () {
    expect(_decide().trava, 'Nenhuma emenda impedida na base');
    expect(_decide().travaApoio, contains('não quer dizer regular'));
    expect(_decide().travaApoio, contains('contas da prefeitura'));
    expect(
      _decide(capag: _capag({})).travaApoio,
      isNot(contains('contas da prefeitura')),
    );
    expect(
      _decide(ambienteLido: true).travaApoio,
      contains('“Dados por fonte”'),
    );
  });

  test('impedida traz valor e o motivo escrito na fonte', () {
    final d = _decide(impedidas: [_parada(1000)]);
    expect(d.trava, r'1 emenda impedida: R$ 1.000,00 sem poder seguir');
    expect(d.travaApoio, 'Motivo: falta de plano');
    expect(
      _decide(impedidas: [_parada(1000), _parada(500)]).trava,
      r'2 emendas impedidas: R$ 1.500,00 sem poder seguir',
    );
  });

  test('conta o que vale aqui, sem vencido e sem o de outro lugar', () {
    final d = _decide(
      opps: [
        _linha(['Todos os 139 municípios do Tocantins']),
        _linha(['Almas'], prazo: 'até 05/01/2027'),
        _linha(['Almas', 'Peixe'], prazo: 'até 30/06/2027'),
        _linha(['Peixe']),
        _linha(['Almas'], prazo: 'até 01/12/2026'),
        _parada(10),
      ],
    );
    expect(d.aberto, '3 linhas e programas');
    expect(
      d.abertoApoio,
      'Um fecha em até 30 dias. Um é só deste município. '
      'Contado de 27/12/2026.',
    );
    expect(_decide().aberto, 'Nada aberto na base');
  });

  for (final largura in [360.0, 1100.0]) {
    testWidgets('impedida vem primeiro e tudo é tocável em $largura', (
      t,
    ) async {
      t.view
        ..devicePixelRatio = 1
        ..physicalSize = Size(largura, 1200);
      addTearDown(t.view.reset);
      final s = t.ensureSemantics();
      final toques = <String>[];
      Future<void> abrir(DecisaoMunicipio d) => t.pumpWidget(
        MaterialApp(
          theme: temaCerrado(),
          home: Scaffold(
            body: SingleChildScrollView(
              child: DecisaoView(
                d,
                aoVerTrava: () => toques.add('trava'),
                aoVerAbertas: () => toques.add('abertas'),
              ),
            ),
          ),
        ),
      );
      double y(String q) => t.getTopLeft(find.text(q)).dy;
      const nota = 'A prefeitura pode tomar crédito com garantia da União?';
      await abrir(_decide(impedidas: [_parada(1000)]));
      expect(y('Tem trava agora?'), lessThan(y(nota)));
      await t.tap(find.text('Ver o que falta'));
      await t.tap(find.text('Ver a lista'));
      expect(toques, ['trava', 'abertas']);
      await expectLater(t, meetsGuideline(androidTapTargetGuideline));
      await expectLater(t, meetsGuideline(textContrastGuideline));
      await abrir(_decide());
      expect(y(nota), lessThan(y('Tem trava agora?')));
      expect(find.text('Ver o que falta'), findsNothing);
      expect(t.takeException(), isNull);
      s.dispose();
    });
  }
}
