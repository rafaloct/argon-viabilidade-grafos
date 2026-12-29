import 'dart:convert';

import 'package:desenvolve_to_triovia/analises/filtro_fixo.dart';
import 'package:desenvolve_to_triovia/analises/folha_recorte.dart';
import 'package:desenvolve_to_triovia/analises/formato.dart';
import 'package:desenvolve_to_triovia/analises/mapa_to.dart';
import 'package:desenvolve_to_triovia/analises/navegador.dart';
import 'package:desenvolve_to_triovia/analises/pauta.dart';
import 'package:desenvolve_to_triovia/analises/radar_ferramentas.dart';
import 'package:desenvolve_to_triovia/analises/radar_page.dart';
import 'package:desenvolve_to_triovia/analises/recorte.dart';
import 'package:desenvolve_to_triovia/analises/visao.dart';
import 'package:desenvolve_to_triovia/cerrado.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

/// Base sintética: nomes, órgãos e valores fictícios.
Map<String, dynamic> _emenda(
  String id,
  String municipio,
  double valor, {
  String autor = 'Fulana Fictícia',
  String? motivo,
}) => {
  'id': id,
  'titulo': 'Emenda $id',
  'categoria': 'Transferência Especial (Transferegov)',
  'orgao_concessor': autor,
  'status': motivo == null ? 'CIENTE' : 'IMPEDIDO',
  'cobertura': 'live',
  'valor_global': valor,
  'prazo_submissao': 'Exercício 2026',
  'municipios_elegiveis': [municipio],
  'link_oficial': 'https://exemplo.invalid/$id',
  'detalhes': {
    'parlamentar': autor,
    'beneficiario': municipio,
    if (motivo != null && motivo.isNotEmpty) 'motivo_impedimento': motivo,
  },
};

Map<String, dynamic> _linha(
  String id,
  String prazo,
  double valor, [
  String publico = '',
]) => {
  'id': id,
  'titulo': 'Linha $id',
  'categoria': 'FINEP',
  'orgao_concessor': 'Órgão Sintético',
  'status': 'Vigente',
  'valor_global': valor,
  'prazo_submissao': prazo,
  'municipios_elegiveis': ['Todos os 139 municípios do Tocantins'],
  'link_oficial': 'https://exemplo.invalid/$id',
  'detalhes': {if (publico.isNotEmpty) 'publico_alvo': publico},
};

final _opps = [
  _emenda('A1', 'Almas', 4e5),
  _emenda('A2', 'Almas', 2e6, autor: 'Beltrano Fictício'),
  _emenda('P1', 'Palmas', 6e6),
  _emenda('X1', 'Peixe', 9e5, motivo: 'Impedido por Rejeição do Plano'),
  _emenda('X2', 'Mateiros', 1e5, motivo: ''),
  _linha('L1', 'Até 31/12/2026', 1e6, 'Prefeituras e órgãos municipais'),
  _linha('L2', 'Até 10/02/2027', 8e6, 'Empresas de todos os portes'),
  _linha('L3', 'Contínuo', 0),
];

const _feed = {
  'fontes': {
    'transferegov': {
      'status': 'ok',
      'itens': 5,
      'atualizado_em': '2026-12-26T14:00:00+00:00',
    },
  },
};

final _base = DateTime.utc(2026, 12, 26, 11);

Map<String, dynamic> _mun(String nome) => {
  'nome': nome,
  'codigo_ibge': nome.hashCode,
  'regiao': 'Jalapão',
  'tipologia_pndr': 'Baixa Renda e Baixo Dinamismo',
  'prioritario_fno': true,
  'teto_fno': {'curto': '100%'},
};

final _muns = [
  for (final n in ['Almas', 'Mateiros', 'Palmas', 'Peixe']) _mun(n),
];

Recorte _recorte(VisaoRadar v) =>
    Recorte(v, _muns, _opps, _base, totalBase: _opps.length);

Future<Map<String, dynamic>> _servidor(String rota) async =>
    switch (Uri.parse(rota).path) {
      '/territorial/municipalities' => {
        'municipalities': _muns,
        'cobertura': {'total_ibge': 139},
      },
      '/territorial/opportunities' => {'opportunities': _opps, 'feed': _feed},
      '/static/geo/to_municipios.geojson' => {'features': []},
      _ => {'disponivel': false},
    };

class _Aparelho implements Navegador {
  _Aparelho([this.consulta = const {}]);

  @override
  Map<String, String> consulta;
  final local = <String, String>{};
  var guarda = true;

  @override
  void gravarConsulta(Map<String, String> q) => consulta = q;

  @override
  String link(Map<String, String> q) =>
      'https://exemplo.invalid/?${Uri(queryParameters: q).query}';

  @override
  String? lerLocal(String chave) => local[chave];

  @override
  bool gravarLocal(String chave, String valor) {
    if (guarda) local[chave] = valor;
    return guarda;
  }
}

Future<void> _abrir(
  WidgetTester t,
  Navegador n, {
  double largura = 360,
  double altura = 4000,
}) async {
  t.view
    ..devicePixelRatio = 1
    ..physicalSize = Size(largura, altura);
  addTearDown(t.view.reset);
  await t.pumpWidget(
    MaterialApp(
      theme: temaCerrado(),
      home: RadarPage(
        key: UniqueKey(),
        ler: _servidor,
        esquecer: (_) {},
        navegador: n,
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

Finder _campo(String nome) =>
    find.descendant(of: find.byType(FiltroFixo), matching: find.text(nome));

MapaTocantins _mapa(WidgetTester t) =>
    t.widget<MapaTocantins>(find.byType(MapaTocantins));

void main() {
  group('1. uma verdade, com escopo e data', () {
    test('lista, mapa, manchete, contagem do filtro e folha concordam', () {
      for (final lista in listasRadar.keys) {
        for (final quem in quemRadar.keys) {
          for (final valor in valoresRadar.keys) {
            final v = VisaoRadar(lista: lista, quem: quem, valor: valor);
            final r = _recorte(v);
            final f = folhaDoRecorte(
              r,
              titulo: manchete(r),
              link: '',
              fontes: const {},
              pautas: Pautas(_Aparelho()),
            );
            final caso = '$lista/$quem/$valor';
            expect(f['total'], r.n, reason: caso);
            expect(r.contas[lista], r.n, reason: caso);
            expect(r.contaCom(v), r.pergunta.length, reason: caso);
            expect(
              manchete(r),
              startsWith(r.n == 0 ? 'Nenhum' : '${r.n} '),
              reason: caso,
            );
            // Trocar de lista mostra o número que a aba prometeu.
            for (final outra in listasRadar.keys) {
              expect(
                _recorte(v.com(lista: outra)).n,
                r.contas[outra],
                reason: '$caso para $outra',
              );
            }
          }
        }
      }
    });

    test('a soma das emendas é a mesma na lista, no mapa e por autor', () {
      final r = _recorte(const VisaoRadar(lista: 'emendas'));
      expect(r.valor, 8.4e6);
      expect(r.inv.valorTotal, r.valor);
      expect(r.autores.fold(0.0, (t, a) => t + a.valor), r.valor);
      expect(_recorte(const VisaoRadar(lista: 'municipios')).valor, r.valor);
    });

    testWidgets('escopo e data ficam embaixo da manchete', (t) async {
      await _abrir(t, _Aparelho({'lista': 'emendas', 'valor': 'mais5mi'}));
      expect(
        find.text(
          '1 emenda com destino definido de mais de R\$\u00a05 milhões',
        ),
        findsOneWidget,
      );
      expect(
        find.text('1 de 8 registros da base, lidos em 26/12/2026 às 11:00.'),
        findsOneWidget,
      );
    });
  });

  group('2. a manchete é o filtro', () {
    test('diz quem, prazo, valor, situação e lugar', () {
      String m(VisaoRadar v) => manchete(_recorte(v));
      expect(
        m(const VisaoRadar(quem: 'prefeitura', prazo: '30')),
        '1 linha ou programa para prefeituras com prazo em até 30 dias',
      );
      expect(m(const VisaoRadar(lista: 'impedidas')), '2 emendas impedidas');
      expect(
        m(const VisaoRadar(lista: 'municipios', situacao: 'impedidas')),
        '2 municípios com emenda impedida',
      );
      expect(
        m(const VisaoRadar(lista: 'autores', valor: 'ate500mil')),
        '1 autor de emenda de até R\$\u00a0500 mil',
      );
      expect(
        m(const VisaoRadar(lista: 'diario', regiao: 'Jalapão')),
        'Nenhuma publicação do Diário Oficial na região Jalapão',
      );
    });

    testWidgets('compartilhar leva título, escopo e link', (t) async {
      String? copiado;
      t.binding.defaultBinaryMessenger.setMockMethodCallHandler(
        SystemChannels.platform,
        (c) async {
          if (c.method == 'Clipboard.setData') {
            copiado = (c.arguments as Map)['text'] as String;
          }
          return null;
        },
      );
      await _abrir(t, _Aparelho({'lista': 'impedidas'}));
      await _tocar(t, find.text('Compartilhar'));
      final [titulo, base, link] = copiado!.split('\n');
      expect(titulo, '2 emendas impedidas');
      expect(base, startsWith('2 de 8 registros da base, lidos em'));
      expect(Uri.parse(link).queryParameters['lista'], 'impedidas');
      await t.pumpAndSettle(const Duration(seconds: 4));
    });
  });

  group('3. quem, prazo, valor e situação sempre à vista', () {
    test('público sai do texto da fonte, sem supor', () {
      expect(quemServe(_opps[5]), {'prefeitura'});
      expect(quemServe(_opps[7]), {'naodiz'});
      expect(quemServe(_opps[0]), {'indicado'});
      Set<String> q(String s) => quemServe(_linha('Z', '', 0, s));
      expect(q('Empresas públicas e sociedades de economia mista'), {'estado'});
      expect(q('Produtores rurais e cooperativas'), {'produtor', 'associacao'});
      // "139 municípios" diz o lugar, não que a prefeitura pode pedir.
      expect(q('Startups inovadoras dos 139 municípios do Tocantins'), {
        'empresa',
      });
      expect(q('Consórcios'), {'outros'});
    });

    test('prazo conta da leitura e não inventa dia', () {
      List<String> ids(String p) => [
        for (final o in _recorte(VisaoRadar(prazo: p)).pergunta) '${o['id']}',
      ];
      expect(ids('7'), ['L1']);
      expect(ids('60'), ['L1', 'L2']);
      expect(ids('vencido'), isEmpty);
      expect(ids('semdia'), ['L3']);
    });

    test('endereço adulterado não vira filtro', () {
      final v = VisaoRadar.doEndereco(const {
        'quem': 'x',
        'prazo': '31',
        'valor': '1',
        'situacao': 'impedidas',
      });
      expect(v.endereco, {'aba': 'municipios'});
    });

    for (final largura in [360.0, 1280.0]) {
      testWidgets('rola a lista e a barra fica, em $largura', (t) async {
        await _abrir(
          t,
          _Aparelho({'lista': 'impedidas', 'valor': 'ate500mil'}),
          largura: largura,
          altura: 760,
        );
        expect(find.text('0 a 500 mil'), findsOneWidget);
        expect(find.text('1 na lista, com 1 filtro'), findsOneWidget);
        final x = largura == 360 ? 180.0 : 220.0;
        for (var i = 0; i < 6; i++) {
          await t.dragFrom(Offset(x, 650), const Offset(0, -260));
          await t.pumpAndSettle();
        }
        expect(find.textContaining('na base inteira'), findsNothing);
        for (final n in ['Quem', 'Prazo', 'Valor', 'Situação']) {
          expect(_campo(n).hitTestable(), findsOneWidget, reason: n);
        }
        expect(t.takeException(), isNull);
        await t.tap(find.text('Limpar filtros'));
        await t.pumpAndSettle();
        expect(find.text('Limpar filtros'), findsNothing);
      });

      testWidgets('alvos, rótulos e contraste, em $largura', (t) async {
        final s = t.ensureSemantics();
        await _abrir(
          t,
          _Aparelho({'lista': 'impedidas', 'valor': 'ate500mil'}),
          largura: largura,
        );
        await expectLater(t, meetsGuideline(androidTapTargetGuideline));
        await expectLater(t, meetsGuideline(labeledTapTargetGuideline));
        await expectLater(t, meetsGuideline(textContrastGuideline));
        s.dispose();
      });
    }

    testWidgets('escolher no menu filtra e vai para o endereço', (t) async {
      final n = _Aparelho();
      await _abrir(t, n);
      await _tocar(t, _campo('Prazo'));
      await t.tap(find.text('Até 60 dias'));
      await t.pumpAndSettle();
      expect(n.consulta['prazo'], '60');
      expect(find.text('Procurar 2'), findsOneWidget);
      await _tocar(t, _campo('Situação'));
      await t.tap(find.text('Impedidas').last);
      await t.pumpAndSettle();
      expect(n.consulta['lista'], 'impedidas');
      expect(n.consulta['prazo'], '60');
      expect(find.text('Nada com essa escolha.'), findsOneWidget);
    });
  });

  group('4. o mapa responde à pergunta', () {
    testWidgets('sem emenda na pergunta, nenhum rosto', (t) async {
      await _abrir(t, _Aparelho());
      expect(_mapa(t).pares, isEmpty);
      // As linhas valem no estado todo: ninguém fica apagado.
      expect(_mapa(t).acesos, isNull);
    });

    testWidgets('emendas filtradas: só autores e lugares da lista', (t) async {
      await _abrir(t, _Aparelho({'lista': 'emendas', 'valor': 'ate5mi'}));
      expect(_mapa(t).acesos, {'almas'});
      expect([for (final p in _mapa(t).pares) p.autor], ['Beltrano Fictício']);
      expect(_mapa(t).pares.single.valor, 2e6);
    });

    testWidgets('impedidas acendem onde estão', (t) async {
      await _abrir(t, _Aparelho({'lista': 'impedidas'}));
      expect(_mapa(t).acesos, {'peixe', 'mateiros'});
    });
  });

  group('5. resumo em uma folha', () {
    testWidgets('guarda os números da tela para a impressão', (t) async {
      final n = _Aparelho({'lista': 'impedidas'});
      await _abrir(t, n);
      await _tocar(t, find.text('Resumo em 1 folha'));
      final f = mapa(jsonDecode(n.local[chaveFolha]!));
      expect(f['titulo'], '2 emendas impedidas');
      expect(
        f['escopo'],
        '2 de 8 registros da base, lidos em 26/12/2026 às 11:00',
      );
      expect(f['numeros'][1], ['Valor parado', brl(1e6)]);
      expect(f['linhas'], hasLength(2));
      expect(f['fontes'], contains('Transferegov'));
      expect(f['link'], contains('lista=impedidas'));
    });

    test('lista longa para no limite e diz o total', () {
      final muitas = [
        for (var i = 0; i < 90; i++) _emenda('E$i', 'Almas', 1000),
      ];
      const v = VisaoRadar(lista: 'emendas');
      final f = folhaDoRecorte(
        Recorte(v, _muns, muitas, _base, totalBase: 90),
        titulo: '',
        link: '',
        fontes: const {},
        pautas: Pautas(_Aparelho()),
      );
      expect(f['linhas'], hasLength(linhasFolha));
      expect(f['total'], 90);
    });
  });

  group('6. impedida vira pauta', () {
    test('a próxima ação sai do motivo da fonte', () {
      String a(String m) => proximaAcao(_emenda('Z', 'Almas', 1, motivo: m));
      expect(
        a('Impedido por Rejeição do Plano de Trabalho'),
        contains('parecer'),
      );
      expect(a('Conforme solicitação do autor da Emenda'), contains('Fulana'));
      expect(a('não envio do plano de trabalho'), contains('nova janela'));
      expect(a('falta de complementação/ajuste do plano'), contains('ajuste'));
      expect(
        a('mínima de 70% em despesas de capital'),
        contains('investimento'),
      );
      expect(a('falta de análise conclusiva'), contains('retomada'));
      expect(a('outro motivo'), contains('o que falta'));
      expect(a(''), contains('por escrito, o motivo'));
    });

    testWidgets('responsável e prazo: a definir até alguém definir', (t) async {
      final n = _Aparelho({'lista': 'impedidas'});
      await _abrir(t, n);
      expect(find.text('Responsável: a definir'), findsNWidgets(2));
      expect(find.text('Prazo: a definir'), findsNWidgets(2));
      await _tocar(t, find.text('Definir responsável e prazo').first);
      await t.enterText(find.byType(TextField).at(1), 'Setor de Convênios');
      await t.enterText(find.byType(TextField).at(2), '31/02/2027');
      await t.tap(find.text('Guardar pauta'));
      await t.pumpAndSettle();
      expect(find.textContaining('Escreva o dia assim'), findsOneWidget);
      await t.enterText(find.byType(TextField).at(2), '15/01/2027');
      await t.tap(find.text('Guardar pauta'));
      await t.pumpAndSettle();
      expect(find.text('Responsável: Setor de Convênios'), findsOneWidget);
      expect(find.text('Prazo: 15/01/2027'), findsOneWidget);
      // Fica no aparelho, nunca no endereço.
      expect(n.consulta.toString(), isNot(contains('Setor')));
      expect(Pautas(n).de('X1').responsavel, 'Setor de Convênios');
      await _tocar(t, find.text('Resumo em 1 folha'));
      expect(n.local[chaveFolha], contains('15/01/2027'));
    });

    test('guarda estragada ou recusada não derruba', () {
      final n = _Aparelho()..local[Pautas.chave] = '{x';
      final p = Pautas(n);
      n.guarda = false;
      expect(p.definir('X1', const Pauta(responsavel: 'Setor')), isFalse);
      expect(p.de('X1').responsavel, 'Setor');
    });
  });

  group('7. títulos salvos', () {
    testWidgets('salva, sai, volta com filtro e manchete, e apaga', (t) async {
      final n = _Aparelho({'lista': 'emendas', 'valor': 'ate5mi'});
      await _abrir(t, n);
      final endereco = n.consulta;
      await _tocar(t, find.text('Salvar título'));
      await t.enterText(find.byType(TextField).at(1), 'Emendas médias');
      await t.tap(find.widgetWithText(FilledButton, 'Salvar título'));
      await t.pumpAndSettle();
      await _tocar(t, find.text('Procurar 0'));
      await _tocar(t, find.text('Limpar filtros'));
      expect(n.consulta, {'aba': 'municipios'});
      await _tocar(t, find.text('Emendas médias'));
      expect(n.consulta, endereco);
      expect(
        find.text(
          '1 emenda com destino definido de R\$\u00a01 milhão a '
          'R\$\u00a05 milhões',
        ),
        findsOneWidget,
      );
      await _tocar(t, find.widgetWithText(AcaoTexto, 'Apagar título'));
      expect(find.text('Emendas médias'), findsNothing);
      expect(n.local[Titulos.chave], '[]');
    });

    test('mesmo nome ou mesmo recorte substitui; estragado começa vazio', () {
      final n = _Aparelho();
      final t = Titulos(n)
        ..salvar('A', const {'lista': 'emendas'})
        ..salvar('a', const {'lista': 'diario'})
        ..salvar('B', const {'lista': 'diario'});
      expect([for (final x in t.salvos) x.nome], ['B']);
      expect(Titulos(n).de(const {'lista': 'diario'})?.nome, 'B');
      n.local[Titulos.chave] = '[{';
      expect(Titulos(n).salvos, isEmpty);
    });
  });
}
