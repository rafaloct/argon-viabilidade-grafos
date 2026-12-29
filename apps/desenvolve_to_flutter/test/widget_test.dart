import 'dart:convert';
import 'dart:io';

import 'package:desenvolve_to_triovia/analises/blocos_view.dart';
import 'package:desenvolve_to_triovia/analises/cadeias.dart';
import 'package:desenvolve_to_triovia/analises/insumos.dart';
import 'package:desenvolve_to_triovia/analises/motor.dart';
import 'package:desenvolve_to_triovia/analises/opcoes.dart';
import 'package:desenvolve_to_triovia/cerrado.dart';
import 'package:desenvolve_to_triovia/main.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:material_ui/material_ui.dart';

final _dados = jsonDecode(
  utf8.decode(
    gzip.decode(
      File('test/fixtures/paridade_legado.json.gz').readAsBytesSync(),
    ),
  ),
) as Map<String, dynamic>;

/// Motor que responde com as gravações do legado: o caso-base, ou o de
/// prejuízo quando o preço de venda enviado é o dele.
class _Servidor {
  final pedidos = <http.Request>[];
  final falhas = <String, http.Response>{};

  late final motor = Motor(
    cliente: MockClient(_responder),
    base: Uri.parse('https://teste.local/'),
    espera: Duration.zero,
  );

  Future<http.Response> _responder(http.Request q) async {
    pedidos.add(q);
    final rota = q.url.path;
    if (falhas.remove(rota) case final f?) return f;
    final casos = _dados['casos'] as Map<String, dynamic>;
    Object? corpo;
    if (q.method == 'POST') {
      final insumos = (jsonDecode(q.body) as Map)['inputs'] as Map;
      final caso = insumos['preco_venda_principal_kg'] == 1.5
          ? 'prejuizo'
          : 'base';
      corpo = ((casos[caso] as Map)['respostas'] as Map)[rota];
    } else {
      corpo = switch (rota) {
        '/presets/to' => {'presets': <Object>[]},
        '/documentos/checklist' => _dados['checklist'],
        '/sheet-sections' => {
          'celulas_ancora': <String, Object>{},
          'secoes': [
            {'numero': 1, 'titulo': 'Identificação', 'nome_aba_virtual': '01'},
          ],
        },
        _ => null,
      };
    }
    return corpo == null
        ? http.Response('{"detail":"rota não gravada: $rota"}', 404)
        : http.Response.bytes(
            utf8.encode(jsonEncode(corpo)),
            200,
            headers: {'content-type': 'application/json'},
          );
  }

  List<String> get rotas => [for (final p in pedidos) p.url.path];
}

Future<void> _tocar(WidgetTester t, Finder alvo) async {
  await t.ensureVisible(alvo);
  await t.pumpAndSettle();
  await t.tap(alvo);
  await t.pumpAndSettle();
}

/// A tela não calcula sem regime; aqui vale o da gravação.
Future<void> _calcular(WidgetTester t) async {
  final regime = find.text('Convenção da planilha de origem').first;
  await _tocar(t, regime);
  await _tocar(t, find.text('Calcular viabilidade →'));
}

Finder _campo(String rotulo) => find.descendant(
  of: find.ancestor(of: find.text(rotulo), matching: find.byType(Column)).first,
  matching: find.byType(TextField),
);

Future<_Servidor> _abrir(WidgetTester t, [double largura = 1200]) async {
  t.view.physicalSize = Size(largura, 2600);
  t.view.devicePixelRatio = 1;
  addTearDown(t.view.reset);
  final s = _Servidor();
  await t.pumpWidget(DesenvolveToApp(key: UniqueKey(), motor: s.motor));
  await t.pumpAndSettle();
  return s;
}

void main() {
  testWidgets('calcula no motor do servidor e mostra memorial com hash', (
    t,
  ) async {
    final s = await _abrir(t);
    expect(find.textContaining('SINTÉTICO'), findsOneWidget);
    expect(find.text('Equipe'), findsOneWidget);
    expect(s.rotas, ['/presets/to'], reason: 'abrir a tela não calcula');

    await _calcular(t);
    expect(find.text('R\$ 354.310,08'), findsOneWidget);
    expect(find.text('40,3% a.a.'), findsOneWidget);
    // Na prévia do topo (que já rolou para fora) e na análise, o mesmo número.
    expect(find.text('7,39x', skipOffstage: false), findsNWidgets(2));
    expect(find.textContaining('SHA-256:'), findsOneWidget);
    // Cálculo público: nenhum pedido manda gravar o projeto.
    expect(s.pedidos.where((p) => p.url.hasQuery), isEmpty);
  });

  testWidgets('sem regime escolhido o botão não calcula; com ele, declara', (
    t,
  ) async {
    final s = await _abrir(t);
    FilledButton botao() => t.widget(
      find.ancestor(
        of: find.text('Calcular viabilidade →'),
        matching: find.byType(FilledButton),
      ),
    );
    expect(botao().onPressed, isNull);
    expect(find.text(pedeRegime), findsOneWidget);
    for (final frase in regimeParaQuem.values) {
      expect(find.text(frase), findsOneWidget);
    }
    await _tocar(t, find.text('Lucro Real'));
    expect(botao().onPressed, isNotNull);
    expect(find.text(pedeRegime), findsNothing);
    await _tocar(t, find.text('Calcular viabilidade →'));
    final pedido = s.pedidos.lastWhere((p) => p.url.path.endsWith('evaluate'));
    expect(
      (jsonDecode(pedido.body) as Map)['inputs'],
      containsPair('regime_tributario', 'lucro_real'),
    );
  });

  testWidgets('cada análise abre e mostra o resultado do motor', (t) async {
    final s = await _abrir(t);
    // Abrir uma análise antes de calcular orienta, em vez de ficar em branco.
    await _tocar(t, find.text('Risco'));
    await _tocar(t, find.text('Calcular agora'));
    expect(s.rotas, ['/presets/to'], reason: 'sem regime não calcula');
    expect(find.text(pedeRegime), findsNWidgets(2));
    await _tocar(t, find.text('Convenção da planilha de origem').first);
    await _tocar(t, find.text('Calcular agora'));

    expect(find.text('98,34%'), findsOneWidget);
    expect(find.text('R\$ 349.106,95'), findsOneWidget);
    expect(find.text('521'), findsOneWidget);
    final mc = s.pedidos.lastWhere((p) => p.url.path.endsWith('monte-carlo'));
    expect(jsonDecode(mc.body), containsPair('iterations', 2048));
    expect(jsonDecode(mc.body), containsPair('seed', 42));

    for (final (aba, esperado) in const [
      ('Sensibilidade', 'R\$ 2.443.093,59'),
      ('Demonstrativos', 'Demonstração do Resultado (DRE)'),
      ('E se…?', 'Aplicar cenário'),
      (
        'Leitura pré-protocolo',
        'Pré-check socioambiental (referência interna)',
      ),
      ('Planilha 14 seções', 'Seção 1 de 14 — Identificação'),
      ('Documentos & conferência', 'Documentos pendentes'),
      ('Resultado', 'Teste de estresse'),
    ]) {
      await _tocar(t, find.text(aba));
      if (aba == 'Documentos & conferência') {
        expect(find.text(esperado), findsOneWidget);
      } else {
        expect(find.text(esperado), findsOneWidget, reason: aba);
      }
      expect(t.takeException(), isNull, reason: aba);
    }

    await _tocar(t, find.text('Demonstrativos'));
    for (final sub in const [
      'Fluxo de caixa',
      'Dívida',
      'Usos e fontes',
      'Capital de giro',
      'Tributos',
      'Custo de capital e auditoria',
    ]) {
      await _tocar(t, find.text(sub));
      expect(t.takeException(), isNull, reason: sub);
      final conteudo = t
          .widgetList<BlocosView>(find.byType(BlocosView))
          .expand((v) => v.blocos)
          .expand((b) => b.textos);
      expect(conteudo.where((x) => x.contains(',')), isNotEmpty, reason: sub);
    }
  });

  testWidgets('solvência mostra o índice e o parecer', (t) async {
    await _abrir(t);
    await _calcular(t);
    await _tocar(t, find.text('Demonstrativos'));
    await _tocar(t, find.text('Solvência'));
    // Na prévia do topo (que já rolou para fora) e na análise, o mesmo número.
    expect(find.text('7,39x', skipOffstage: false), findsNWidgets(2));
    expect(find.text('Piso interno de ICSD'), findsOneWidget);
  });

  testWidgets('mudar premissa avisa e o novo cálculo troca as análises', (
    t,
  ) async {
    final s = await _abrir(t);
    await _calcular(t);
    await _tocar(t, find.text('Sensibilidade'));
    expect(find.text('R\$ 354.310,08'), findsOneWidget);

    await t.enterText(
      _campo('Preço de venda por quilo ou unidade (R\$)'),
      '1,50',
    );
    await t.pumpAndSettle(const Duration(seconds: 1));
    expect(find.text('Você mudou as premissas'), findsOneWidget);

    await _calcular(t);
    expect(find.text('Você mudou as premissas'), findsNothing);
    expect(find.text('R\$ 354.310,08'), findsNothing);
    final n = s.rotas.where((r) => r == '/projects/sensitivity').length;
    expect(n, 2, reason: 'a análise aberta é refeita com os novos números');
  });

  testWidgets('cenário do "E se" recalcula e só muda o projeto ao aplicar', (
    t,
  ) async {
    final s = await _abrir(t);
    await _calcular(t);
    await _tocar(t, find.text('E se…?'));
    await t.ensureVisible(find.byType(Slider).at(1));
    await t.pumpAndSettle();
    await t.drag(find.byType(Slider).at(1), const Offset(150, 0));
    await t.pumpAndSettle(const Duration(seconds: 1));
    final enviado = (jsonDecode(s.pedidos.last.body) as Map)['inputs'] as Map;
    final capacidade = enviado['capacidade_instalada_anual_kg'] as num;
    expect(capacidade, greaterThan(2000000));
    expect(
      find.text('Diferença no VPL em relação ao seu projeto'),
      findsOneWidget,
    );
    expect(find.text('2000000'), findsOneWidget);

    await _tocar(t, find.text('Aplicar cenário'));
    expect(find.text('2000000'), findsNothing);
    final aplicado = s.pedidos.lastWhere(
      (p) => p.url.path == '/projects/evaluate',
    );
    expect(
      ((jsonDecode(aplicado.body) as Map)['inputs']
          as Map)['capacidade_instalada_anual_kg'],
      closeTo(capacidade, 1),
    );
  });

  testWidgets('falha do servidor aparece e dá para tentar de novo', (t) async {
    final s = await _abrir(t);
    await _calcular(t);
    s.falhas['/projects/sensitivity'] = http.Response(
      '{"detail":"motor ocupado"}',
      503,
    );
    await _tocar(t, find.text('Sensibilidade'));
    expect(find.textContaining('motor ocupado'), findsOneWidget);
    await _tocar(t, find.text('Tentar de novo'));
    expect(find.text('R\$ 2.443.093,59'), findsOneWidget);
  });

  testWidgets('dado que falta é avisado sem chamar o motor', (t) async {
    final s = await _abrir(t);
    await t.enterText(
      _campo('Quanto consegue vender por ano? (kg ou unidades)'),
      '0',
    );
    await _calcular(t);
    expect(find.textContaining('Informe a quantidade vendida'), findsOneWidget);
    expect(s.rotas, isNot(contains('/projects/evaluate')));
  });

  testWidgets('memorial mostra a cadeia do projeto sem mudar o hash', (
    t,
  ) async {
    await _abrir(t);
    Finder noMemorial(Finder f) => find.descendant(
      of: find.ancestor(
        of: find.textContaining('SHA-256:'),
        matching: find.byType(CartaoTrilha),
      ),
      matching: f,
    );
    String hash() => t
        .widgetList<SelectableText>(find.byType(SelectableText))
        .map((w) => w.data ?? '')
        .firstWhere((x) => x.startsWith('SHA-256:'));

    await _calcular(t);
    expect(noMemorial(find.byType(IconeCadeia)), findsOneWidget);
    expect(noMemorial(find.text('Charque (kg)')), findsOneWidget);
    expect(
      noMemorial(find.text('Cadeia do projeto: Boi de corte')),
      findsOneWidget,
    );
    expect(noMemorial(find.text('VPL R\$ 354.310,08')), findsOneWidget);
    // O desenho não entra no hash; o regime escolhido e o limite do giro, sim.
    expect(
      hash(),
      'SHA-256: fffdeb0219beb0f6f8daae7f419923a782ac559a7fd34f9ad7287b63afd73776',
    );

    // Produto fora das cadeias: só o texto.
    await t.enterText(
      _campo('O que você produz (ou quer produzir)?'),
      'Camisetas',
    );
    await _calcular(t);
    expect(noMemorial(find.byType(IconeCadeia)), findsNothing);
    expect(hash(), startsWith('SHA-256: '));
  });

  testWidgets('a página fica no centro em qualquer largura', (t) async {
    for (final largura in [390.0, 1280.0, 1440.0, 1920.0]) {
      await _abrir(t, largura);
      final passos = t.getRect(find.text('1. Dados do projeto'));
      final botao = t.getRect(find.text('Equipe'));
      final esquerda = t.getRect(find.byType(Scaffold)).left + passos.left;
      if (largura > 1200) {
        // Conteúdo de 1200 px com 20 px de respiro de cada lado.
        expect(esquerda, closeTo((largura - 1200) / 2 + 20, 1));
        expect(largura - botao.right, closeTo((largura - 1200) / 2 + 30, 2));
      }
      expect(t.takeException(), isNull);
    }
  });

  testWidgets('mantém a identidade da interface anterior sem estourar a tela', (
    t,
  ) async {
    for (final largura in [320.0, 390.0, 768.0, 1280.0]) {
      await _abrir(t, largura);
      expect(
        find.textContaining('ferramenta de apoio à análise'),
        findsWidgets,
      ); // F01: sem selo institucional sem lastro
      expect(find.text('Desenvolve TO'), findsOneWidget);
      expect(find.textContaining('Seu projeto fica de pé?'), findsOneWidget);
      await _calcular(t);
      expect(find.textContaining('SHA-256:'), findsOneWidget);
      for (final aba in const [
        'Demonstrativos',
        'Sensibilidade',
        'Risco',
        'E se…?',
        'Leitura pré-protocolo',
        'Documentos & conferência',
      ]) {
        await _tocar(t, find.text(aba));
        expect(t.takeException(), isNull, reason: '$aba em $largura');
      }
      await _tocar(t, find.textContaining('Ajustes técnicos'));
      await _tocar(t, find.text('Adicionar item'));
      await _tocar(t, find.text('Adicionar função'));
      expect(t.takeException(), isNull, reason: 'ajustes em $largura');
    }
  });

  testWidgets('o Radar abre em tela própria e o projeto continua digitado', (
    t,
  ) async {
    await _abrir(t);
    await t.enterText(_campo('Como se chama o projeto ou a empresa?'), 'Teste');
    // Em foco, o campo puxa a página de volta e o botão sai da tela.
    FocusManager.instance.primaryFocus?.unfocus();
    await t.pumpAndSettle();
    await _tocar(t, find.text('139 Municípios'));
    // As gravações não têm o Radar: a tela diz isso e a volta funciona.
    expect(find.text('O Radar não respondeu.'), findsOneWidget);
    await _tocar(t, find.text('Meu projeto'));
    expect(find.text('Teste'), findsOneWidget);
  });
}
