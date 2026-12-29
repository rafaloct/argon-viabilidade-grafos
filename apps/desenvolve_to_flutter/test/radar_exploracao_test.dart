import 'dart:io';

import 'package:crypto/crypto.dart';
import 'package:desenvolve_to_triovia/analises/busca.dart';
import 'package:desenvolve_to_triovia/analises/investimento.dart';
import 'package:desenvolve_to_triovia/analises/mapa_to.dart';
import 'package:desenvolve_to_triovia/analises/navegador.dart';
import 'package:desenvolve_to_triovia/analises/parlamentares.dart';
import 'package:desenvolve_to_triovia/analises/radar.dart';
import 'package:desenvolve_to_triovia/analises/radar_ferramentas.dart';
import 'package:desenvolve_to_triovia/analises/territorio.dart';
import 'package:desenvolve_to_triovia/analises/radar_page.dart';
import 'package:desenvolve_to_triovia/analises/visao.dart';
import 'package:desenvolve_to_triovia/cerrado.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

/// Base sintética: autores, órgãos e valores fictícios.
Map<String, dynamic> _emenda(
  String id,
  Object? municipio,
  double valor, {
  String autor = 'Fulana Fictícia',
  String status = 'CIENTE',
  Map<String, dynamic> detalhes = const {},
}) => {
  'id': id,
  'titulo': 'Emenda $id',
  'categoria': 'Transferência Especial (Transferegov)',
  'orgao_concessor': autor,
  'status': status,
  'cobertura': 'live',
  'valor_global': valor,
  'prazo_submissao': 'Exercício 2026',
  'municipios_elegiveis': municipio is List ? municipio : [?municipio],
  'link_oficial': 'https://exemplo.invalid/$id',
  'detalhes': {if (autor.isNotEmpty) 'parlamentar': autor, ...detalhes},
};

Map<String, dynamic> _programa(String id, String prazo) => {
  'id': id,
  'titulo': 'Programa $id',
  'categoria': 'FINEP',
  'orgao_concessor': 'Órgão Sintético',
  'status': 'Vigente',
  'valor_global': 1000.0,
  'prazo_submissao': prazo,
  'municipios_elegiveis': ['Todos os 139 municípios do Tocantins'],
  'link_oficial': 'https://exemplo.invalid/$id',
};

final _base = [
  _emenda('A1', 'Almas', 400000, detalhes: {'valor_custeio': 100000.0}),
  _emenda('A2', 'Almas', 200000.55),
  _emenda(
    'P1',
    'Palmas',
    6e6,
    autor: 'BANCADA SINTÉTICA',
    detalhes: {'valor_empenhado_rs': 6e6, 'valor_pago_rs': 250000.0},
  ),
  _emenda('X1', 'Peixe', 900000, status: 'IMPEDIDO'),
  _emenda('E1', null, 7e6),
  _emenda('V1', ['Almas', 'Palmas'], 5e6, autor: ''),
  _programa('F1', 'até 28/12/2026'),
  _programa('F2', 'Contínuo'),
];

const _feed = {
  'fontes': {
    'a': {'atualizado_em': '2026-12-26T14:00:00+00:00'},
  },
};

Map<String, dynamic> _mun(String nome, [String regiao = 'Jalapão']) => {
  'nome': nome,
  'codigo_ibge': nome.hashCode,
  'regiao': regiao,
  'tipologia_pndr': 'Baixa Renda e Baixo Dinamismo',
  'prioritario_fno': true,
  'teto_fno': {'curto': '100%'},
};

final _muns = [
  _mun('Almas'),
  _mun('Mateiros'),
  _mun('Palmas', 'Central'),
  _mun('Peixe'),
];

Future<Map<String, dynamic>> _servidor(String rota) async {
  final u = Uri.parse(rota);
  return switch (u.path) {
    '/territorial/municipalities' => {
      'municipalities': _muns,
      'cobertura': {'total_ibge': 139},
    },
    '/territorial/opportunities' => {'opportunities': _base, 'feed': _feed},
    '/static/geo/to_municipios.geojson' => {'features': []},
    _ when u.path.endsWith('/opportunities') => {
      'municipio': _mun('Almas'),
      'oportunidades': [_base[0], _base[6]],
    },
    _ => {'disponivel': false},
  };
}

class _NavegadorFalso implements Navegador {
  _NavegadorFalso([this.consulta = const {}]);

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

Future<void> _abrir(WidgetTester t, Widget w, [double largura = 360]) async {
  t.view
    ..devicePixelRatio = 1
    ..physicalSize = Size(largura, 9000);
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

Widget _tela(
  Navegador n, {
  Future<Map<String, dynamic>> Function(String) ler = _servidor,
}) => SizedBox(
  height: 8900,
  child: RadarPage(ler: ler, esquecer: (_) {}, navegador: n),
);

Future<void> _tocar(WidgetTester t, String rotulo) async {
  await t.ensureVisible(find.text(rotulo).last);
  await t.tap(find.text(rotulo).last);
  await t.pumpAndSettle();
}

void main() {
  group('mapa de investimento', () {
    final inv = Investimento(_base);

    test('valores e quantidades conferem com a base', () {
      expect(inv.de('ALMAS')!.valor, closeTo(600000.55, 0.001));
      expect(inv.de('Almas')!.quantidade, 2);
      expect(inv.linha('Almas'), 'Investimento: R\$ 600.000,55 em 2 emendas');
      expect(inv.contadas.length, 3);
      expect(inv.valorTotal, closeTo(6600000.55, 0.001));
      expect(inv.custeio, 100000);
      // Tudo o que é emenda está na conta ou em um motivo de exclusão.
      expect(
        inv.contadas.length +
            inv.impedidas +
            inv.semMunicipio.length +
            inv.semDivisao.length,
        _base.where(emendaOuTransferencia).length,
      );
    });

    test('empenhado e pago só vêm de quem informa', () {
      expect((inv.doTransferegov, inv.doPortal), (2, 1));
      expect((inv.empenhado, inv.pago), (6e6, 250000));
    });

    test('sem registro e só impedida nunca viram zero', () {
      expect(inv.linha('Mateiros'), 'Investimento: sem registro na base');
      expect(
        inv.linha('Peixe'),
        'Investimento: só emenda impedida (1), fora da conta',
      );
      expect(inv.faixa('Mateiros', porValor: true), 0);
      expect(inv.faixa('Peixe', porValor: true), 1);
    });

    test('faixas: o limite pertence à faixa de baixo', () {
      int faixa(double v) =>
          Investimento([_emenda('L', 'Almas', v)])
              .faixa('Almas', porValor: true);
      expect([5e5, 500000.01, 1e6, 1000000.01, 5e6, 5000000.01].map(faixa), [
        2,
        3,
        3,
        4,
        4,
        5,
      ]);
      int qtd(int n) =>
          Investimento([for (var i = 0; i < n; i++) _emenda('$i', 'Almas', 1)])
              .faixa('Almas', porValor: false);
      expect([1, 2, 3, 4, 5, 9].map(qtd), [2, 3, 4, 4, 5, 5]);
    });

    test('lista ordena pelos mesmos números, sem registro no fim', () {
      List<String> nomes(String ordem) => [
        for (final m in ordenarMunicipios(_muns, inv, ordem)) '${m['nome']}',
      ];
      expect(nomes('nome'), ['Almas', 'Mateiros', 'Palmas', 'Peixe']);
      expect(nomes('valor'), ['Palmas', 'Almas', 'Peixe', 'Mateiros']);
      expect(nomes('quantidade'), ['Almas', 'Palmas', 'Peixe', 'Mateiros']);
    });
  });

  group('autoria e foto', () {
    test('foto exige o nome da base igual ao do cadastro oficial', () {
      expect(fotoDoAutor('TIAGO DIMAS')?.nome, 'Tiago Dimas');
      expect(fotoDoAutor('VICENTINHO JUNIOR')?.nome, 'Vicentinho Júnior');
      expect(fotoDoAutor('Tiago'), isNull);
      expect(fotoDoAutor('BANCADA DE TOCANTINS'), isNull);
      expect(fotoDoAutor(''), isNull);
    });

    test('cada foto tem fonte oficial e o arquivo original', () {
      for (final f in fotosOficiais) {
        expect(Uri.parse(f.urlFoto).host, 'www.camara.leg.br');
        final bytes = File(f.arquivo).readAsBytesSync();
        expect('${sha256.convert(bytes)}', f.sha256, reason: f.nome);
      }
      final arquivos = Directory('assets/parlamentares').listSync();
      expect(arquivos.length, fotosOficiais.length);
      expect(termosFoto, startsWith('https://www2.camara.leg.br/'));
    });

    test('iniciais', () {
      expect(iniciais('Fulana de Tal'), 'FT');
      expect(iniciais('BANCADA DE TOCANTINS'), 'BT');
      expect(iniciais('Irajá'), 'I');
      expect(iniciais(' '), '?');
    });

    testWidgets('sem foto oficial aparecem as iniciais', (t) async {
      await _abrir(t, const RetratoAutor('Fulana Fictícia'));
      expect(find.text('FF'), findsOneWidget);
      expect(find.byType(Image), findsNothing);
    });

    testWidgets('com foto oficial aparece a descrição', (t) async {
      final s = t.ensureSemantics();
      await _abrir(t, const RetratoAutor('TIAGO DIMAS'));
      expect(
        find.bySemanticsLabel(RegExp('Foto oficial de Tiago Dimas')),
        findsOneWidget,
      );
      s.dispose();
    });

    testWidgets('ficha sem autoria na base não mostra autor', (t) async {
      for (final (id, n) in [('F1', findsNothing), ('A1', findsOneWidget)]) {
        await _abrir(
          t,
          KeyedSubtree(
            key: UniqueKey(),
            child: _tela(_NavegadorFalso({'oportunidade': id})),
          ),
        );
        expect(find.byType(RetratoAutor), n, reason: id);
        expect(find.text('Autoria da emenda, segundo a fonte'), n);
      }
    });
  });

  group('prazos', () {
    ResumoRadar com(List<String> p) =>
        ResumoRadar([for (final x in p) _programa(x, x)], _feed);
    Map<FaixaPrazo, int> conta(ResumoRadar r) => {
      for (final (f, l) in r.linhaDoTempo!) f: l.length,
    };

    test('cada prazo cai em uma faixa contada da data-base', () {
      final r = com([
        '25/12/2026',
        '26/12/2026',
        '02/01/2027',
        '03/01/2027',
        '25/01/2027',
        '26/01/2027',
        '24/02/2027',
        '25/02/2027',
        'Exercício 2026',
      ]);
      expect(conta(r), {
        FaixaPrazo.ate7: 2,
        FaixaPrazo.ate30: 2,
        FaixaPrazo.ate60: 2,
        FaixaPrazo.depois: 1,
        FaixaPrazo.vencido: 1,
        FaixaPrazo.semDia: 1,
      });
      // As duas primeiras faixas são o número do topo.
      expect(r.vencemEm30Dias, 4);
      expect(ResumoRadar([_base[6]], const {}).linhaDoTempo, isNull);
    });

    testWidgets('sem nenhuma data a tela diz isso, sem zero', (t) async {
      await _abrir(t, LinhaDoTempo(com(['Contínuo']), aoAbrir: (_) {}));
      expect(find.textContaining('Nenhuma das 1'), findsOneWidget);
      expect(
        find.text('Até 7 dias: nenhuma com data', findRichText: true),
        findsOneWidget,
      );
    });

    testWidgets('títulos iguais se distinguem por quem pode', (t) async {
      Map<String, dynamic> igual(String quem) => {
        ..._base[6],
        'titulo': 'Ação repetida',
        'prazo_submissao': 'Até 30/12/2026',
        'detalhes': {'publico_alvo': quem},
      };
      final r = ResumoRadar([igual('Prefeituras'), igual('Consórcios')], _feed);
      await _abrir(t, LinhaDoTempo(r, aoAbrir: (_) {}));
      for (final quem in ['Prefeituras', 'Consórcios']) {
        expect(find.text('30/12/2026 · Ação repetida · $quem'), findsOneWidget);
      }
    });
  });

  group('busca agrupada', () {
    test('separa por tipo e não trata autor como órgão', () {
      expect(orgaoOportunidade(_base[0]), '');
      expect(orgaoOportunidade(_base[6]), 'Órgão Sintético');
      final a = Achados('ficticia', _muns, _base);
      expect(a.autores, ['Fulana Fictícia']);
      expect(a.orgaos, isEmpty);
      expect(Achados('orgao', _muns, _base).orgaos, ['Órgão Sintético']);
      expect(Achados('programa', _muns, _base).programas.length, 2);
      expect(Achados('PEI', _muns, _base).municipios, ['Peixe']);
      expect(Achados('p', _muns, _base).total, 0);
    });

    test('quem começa com o texto vem antes', () {
      final m = [_mun('Palmas'), _mun('Almas')];
      expect(Achados('alm', m, const []).municipios, ['Almas', 'Palmas']);
    });
  });

  group('endereço da tela', () {
    test('vai e volta sem perder nada, e só leva o que mudou', () {
      const v = VisaoRadar(
        regiao: 'Jalapão',
        busca: 'pão & mel',
        camada: 'fno',
        medida: 'quantidade',
        ordem: 'valor',
        municipio: 'São Félix do Tocantins',
      );
      final volta = VisaoRadar.doEndereco(
        Uri.parse('/?${Uri(queryParameters: v.endereco).query}')
            .queryParameters,
      );
      expect(volta.endereco, v.endereco);
      expect(const VisaoRadar().endereco, {'aba': 'municipios'});
    });

    test('endereço adulterado cai no padrão', () {
      final v = VisaoRadar.doEndereco({
        'mapa': 'xyz',
        'medida': '',
        'ordem': '1',
        'busca': 'a' * 500,
      });
      expect(v.endereco, {'aba': 'municipios'});
    });

    testWidgets('link abre o município, e voltar leva à lista', (t) async {
      final n = _NavegadorFalso({'aba': 'municipios', 'municipio': 'Almas'});
      await _abrir(t, _tela(n));
      expect(find.text('Emendas para Almas (2)'), findsOneWidget);
      expect(
        find.text('R\$ 600.000,55 em 2 emendas registradas.'),
        findsOneWidget,
      );
      // A emenda já listada não se repete entre as outras.
      expect(
        find.text('Outras que valem para o município (1)'),
        findsOneWidget,
      );
      await _tocar(t, 'Voltar para a lista');
      expect(n.consulta, {'aba': 'municipios'});
      expect(find.text('Procurar 2'), findsOneWidget);
    });

    testWidgets('link antigo explica em vez de quebrar', (t) async {
      for (final q in [
        {'municipio': 'Lugar Nenhum'},
        {'oportunidade': 'SUMIU'},
      ]) {
        await _abrir(
          t,
          KeyedSubtree(key: UniqueKey(), child: _tela(_NavegadorFalso(q))),
        );
        expect(find.text('Não encontrado'), findsOneWidget);
        expect(t.takeException(), isNull);
      }
    });
  });

  testWidgets('buscar, abrir o município, salvar e reencontrar', (t) async {
    final n = _NavegadorFalso();
    await _abrir(t, _tela(n));
    expect(t.getSize(find.byType(TextField)).height, greaterThanOrEqualTo(48));
    await t.enterText(find.byType(TextField), 'peix');
    await t.pump();
    expect(find.text('Municípios (1)'), findsOneWidget);
    await t.tap(find.text('Peixe').first);
    await t.pumpAndSettle();
    // A ficha é a da busca, e o texto digitado não fica como filtro.
    expect(n.consulta, {'aba': 'municipios', 'municipio': 'Peixe'});
    expect(find.textContaining('1 impedida, fora da conta'), findsOneWidget);
    // O que está parado vem no topo e marcado na lista, não só na conta.
    expect(find.textContaining('1 emenda impedida: '), findsOneWidget);
    expect(find.text('Ver o que falta'), findsOneWidget);
    expect(find.textContaining(RegExp('^Impedida')), findsWidgets);
    await t.tap(find.text('Salvar').first);
    await t.pumpAndSettle();
    expect(n.local[Favoritos.chave], '["m:Peixe"]');
    expect(n.consulta.toString(), isNot(contains('salv')));
    await _tocar(t, 'Voltar para a lista');
    expect(find.text('Salvos neste aparelho (1)'), findsOneWidget);
    await _tocar(t, 'Apagar todos os salvos');
    expect(n.local[Favoritos.chave], '[]');
    expect(find.textContaining('Salvos neste aparelho'), findsNothing);
  });

  test('salvos resistem a conteúdo estragado e a navegador restrito', () {
    final n = _NavegadorFalso()..local[Favoritos.chave] = '{quebrado';
    final f = Favoritos(n);
    expect(f.ids, isEmpty);
    n.guarda = false;
    expect(f.alternar('m:Almas'), isFalse);
    expect(f.tem('m:Almas'), isTrue);
  });

  testWidgets('mapa: definição, limites, legenda e troca de medida', (t) async {
    final n = _NavegadorFalso();
    n.consulta = {'lista': 'municipios'};
    await _abrir(t, _tela(n));
    await _tocar(t, 'Camadas do mapa');
    await _tocar(t, 'Entenda os números');
    expect(
      find.textContaining('Presença = investimento registrado na base'),
      findsOneWidget,
    );
    expect(
      find.textContaining('Não mostra presença física de parlamentar'),
      findsOneWidget,
    );
    expect(
      find.textContaining('Emenda indicada não é emenda paga'),
      findsOneWidget,
    );
    expect(find.text('Sem registro na base: 1 município'), findsOneWidget);
    expect(
      find.text('Mais de R\$\u00a05 milhões: 1 município'),
      findsOneWidget,
    );
    await _tocar(t, 'Quantidade de emendas');
    expect(n.consulta['medida'], 'quantidade');
    expect(find.text('2 emendas: 1 município'), findsOneWidget);
  });

  testWidgets('valor numa lista sem emenda conta as emendas da base', (
    t,
  ) async {
    const nota = 'Emendas de toda a base';
    for (final lista in ['procurar', 'diario']) {
      for (final (medida, faixa) in [
        ('valor', 'Mais de R\$\u00a05 milhões: 1 município'),
        ('quantidade', '2 emendas: 1 município'),
      ]) {
        final n = _NavegadorFalso({
          'lista': lista,
          'mapa': 'investimento',
          'medida': medida,
        });
        await _abrir(t, _tela(n));
        await _tocar(t, 'Camadas do mapa');
        expect(find.text(faixa), findsOneWidget, reason: '$lista $medida');
        expect(find.textContaining('esta lista não tem emendas'), findsOne);
        await t.pumpWidget(const SizedBox());
      }
    }
    // Na lista de emendas, continua contando só a lista.
    const v = VisaoRadar(lista: 'emendas', camada: 'investimento');
    expect(v.emendasDaBase, isFalse);
    expect(const VisaoRadar(lista: 'procurar').emendasDaBase, isFalse);
    await _abrir(
      t,
      const ReguaLuz([
        ('A', Luz.semRegistro),
        ('B', Luz.semRegistro),
      ], nota: nota),
    );
    expect(find.text(nota), findsOneWidget);
  });

  testWidgets('copiar link leva a tela atual', (t) async {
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
    final n = _NavegadorFalso({'regiao': 'Jalapão'});
    await _abrir(t, _tela(n));
    await _tocar(t, 'Compartilhar');
    final linhas = copiado!.split('\n');
    expect(linhas.first, contains('na região Jalapão'));
    expect(linhas[1], contains('8 registros da base, lidos em 26/12/2026'));
    expect(Uri.parse(linhas.last).queryParameters['regiao'], 'Jalapão');
    await t.pumpAndSettle(const Duration(seconds: 4));
  });

  for (final (largura, q) in [
    (360.0, {'municipio': 'Almas'}),
    (1100.0, {'municipio': 'Almas'}),
    (360.0, {'oportunidade': 'P1'}),
  ]) {
    testWidgets('ficha em $largura $q: alvos, rótulos e contraste', (t) async {
      final s = t.ensureSemantics();
      final n = _NavegadorFalso(q)..local[Favoritos.chave] = '["m:Almas"]';
      await _abrir(t, _tela(n), largura);
      expect(t.takeException(), isNull);
      await expectLater(t, meetsGuideline(androidTapTargetGuideline));
      await expectLater(t, meetsGuideline(labeledTapTargetGuideline));
      await expectLater(t, meetsGuideline(textContrastGuideline));
      s.dispose();
    });
  }

  testWidgets('as seis listas, com contagem, tabela e autores', (t) async {
    final n = _NavegadorFalso();
    await _abrir(t, _tela(n), 1280);
    for (final a in ['Procurar 2', 'Impedidas 1', 'Diário 0', 'Municípios 4']) {
      expect(find.text(a), findsOneWidget, reason: a);
    }
    await _tocar(t, 'Diário 0');
    expect(find.text('Nada com essa escolha.'), findsOneWidget);
    await _tocar(t, 'Ver 2 em Procurar');
    expect(n.consulta, {'aba': 'municipios'});

    await _tocar(t, 'Autores 2');
    await _tocar(t, 'Ver em tabela');
    expect(n.consulta['ver'], 'tabela');
    List<double> ordem() => [
      for (final a in ['BANCADA SINTÉTICA', 'Fulana Fictícia'])
        t.getTopLeft(find.text(a)).dy,
    ];
    expect(ordem()[0], lessThan(ordem()[1]), reason: 'maior valor primeiro');
    await _tocar(t, 'Emendas');
    expect(ordem()[0], greaterThan(ordem()[1]), reason: 'mais emendas');
    await _tocar(t, 'Fulana Fictícia');
    expect(
      find.text('R\$ 600.000,55 em 2 emendas em 1 município.'),
      findsOneWidget,
    );
    // Impedida e sem município continuam à vista, fora da conta.
    expect(find.textContaining('Fora do mapa ('), findsOneWidget);
    expect(t.takeException(), isNull);
  });

  testWidgets('voltar refaz o caminho, e Esc faz o mesmo', (t) async {
    final n = _NavegadorFalso({'oportunidade': 'P1'});
    await _abrir(t, _tela(n), 1280);
    await _tocar(t, 'Ver Palmas');
    expect(n.consulta['municipio'], 'Palmas');
    expect(find.text('Voltar para a oportunidade'), findsOneWidget);
    await t.sendKeyEvent(LogicalKeyboardKey.escape);
    await t.pumpAndSettle();
    expect(n.consulta, {'aba': 'municipios', 'oportunidade': 'P1'});
    await _tocar(t, 'Voltar para a lista');
    expect(n.consulta, {'aba': 'municipios'});
  });

  testWidgets('falha do servidor explica e deixa tentar de novo', (t) async {
    var falha = true;
    await _abrir(
      t,
      SizedBox(
        height: 3000,
        child: RadarPage(
          ler: (r) => falha ? Future.error('Sem conexão.') : _servidor(r),
          esquecer: (_) {},
          navegador: _NavegadorFalso(),
        ),
      ),
    );
    expect(find.text('O Radar não respondeu.'), findsOneWidget);
    falha = false;
    await _tocar(t, 'Tentar de novo');
    expect(find.text('Procurar 2'), findsOneWidget);
  });

  testWidgets('metodologia abre e cita os limites', (t) async {
    await _abrir(t, MetodologiaRadar(ResumoRadar(_base, _feed)));
    await _tocar(t, 'Como os números são feitos');
    expect(
      find.textContaining('Não há reconhecimento de rosto'),
      findsOneWidget,
    );
    expect(
      find.textContaining('não quer dizer que o lugar não recebeu dinheiro'),
      findsOneWidget,
    );
  });

  testWidgets('uma fonte fora não derruba a ficha e diz qual falhou', (
    t,
  ) async {
    var fora = true;
    final n = _NavegadorFalso({'municipio': 'Almas'});
    await _abrir(
      t,
      _tela(
        n,
        ler: (r) => fora && r.endsWith('/credito-rural')
            ? Future.error('Sem conexão.')
            : _servidor(r),
      ),
    );
    expect(
      find.text('Crédito rural não carregou. Sem conexão.'),
      findsOneWidget,
    );
    expect(find.text('Preços e custos de referência'), findsOneWidget);
    fora = false;
    await _tocar(t, 'Tentar de novo');
    expect(find.text('Crédito rural não carregou. Sem conexão.'), findsNothing);
  });

  testWidgets('fontes: endereço próprio, lacunas e volta', (t) async {
    final n = _NavegadorFalso({'ver': 'fontes'});
    await _abrir(t, _tela(n));
    expect(find.text('De onde vêm os dados'), findsWidgets);
    expect(find.text('Não ligada'), findsNWidgets(13));
    await _tocar(t, 'Voltar para a lista');
    expect(n.consulta['ver'], isNull);
  });

  testWidgets(
    'ficha mostra o PNCP do código IBGE, e a CONAB só na seção dela',
    (t) async {
      // O servidor já usou 1718207, que não existe no IBGE.
      for (final (codigo, aparece) in [(1718204, true), (1718207, false)]) {
        Future<Map<String, dynamic>> ler(String r) async => switch (r) {
          '/territorial/municipalities' => {
            'municipalities': [
              {..._mun('Porto Nacional'), 'codigo_ibge': 1718204},
            ],
            'cobertura': {'total_ibge': 139},
          },
          '/costs/references' => {
            'references': [
              for (final fonte in ['CONAB', 'PNCP'])
                {
                  'fonte': fonte,
                  'municipio_ibge': '$codigo',
                  'indicador': 'Indicador sintético',
                  'valor': 42.5,
                  'unidade': 'R\$/t',
                  'periodo': '2025-12',
                },
            ],
          },
          _ => _servidor(r),
        };
        await t.pumpWidget(const SizedBox());
        await _abrir(
          t,
          _tela(_NavegadorFalso({'municipio': 'Porto Nacional'}), ler: ler),
        );
        expect(
          find.text('Fonte: PNCP'),
          aparece ? findsOneWidget : findsNothing,
          reason: '$codigo',
        );
        expect(find.text('Fonte: CONAB'), findsNothing);
      }
    },
  );

  testWidgets('leitura da CONAB: ligada aparece, desligada não muda nada', (
    t,
  ) async {
    for (final ligada in [true, false]) {
      Future<Map<String, dynamic>> ler(String r) async => switch (r) {
        '/presets/to' => {'presets': [], 'referencias_conab': ligada},
        _ when r.endsWith('/conab') =>
          ligada
              ? {
                  'ativa': true,
                  'precos': [
                    {
                      'id': '4744',
                      'produto': 'Soja em grão',
                      'praca': 'Praça sintética',
                      'data': '2026-11',
                      'valor': 120.0,
                      'unidade': 'saca de 60 kg',
                    },
                  ],
                  'credito': 'Fonte: Conab',
                }
              : {'ativa': false},
        _ => _servidor(r),
      };
      final n = ligada ? findsOneWidget : findsNothing;
      await t.pumpWidget(const SizedBox());
      await _abrir(t, _tela(_NavegadorFalso({'municipio': 'Almas'}), ler: ler));
      expect(find.text('Preço, custo e safra (CONAB)'), n);
      expect(find.text('Praça sintética, nov.\u00a02026'), n);
      expect(find.text('Preços e custos de referência'), findsOneWidget);

      await t.pumpWidget(const SizedBox());
      await _abrir(t, _tela(_NavegadorFalso({'ver': 'fontes'}), ler: ler));
      expect(find.textContaining('Lida dos arquivos da CONAB'), n);
      expect(find.text('CONAB'), findsOneWidget);
    }
  });
}
