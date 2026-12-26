import 'dart:io';
import 'dart:math' as math;

import 'package:desenvolve_to_triovia/analises/blocos_view.dart';
import 'package:desenvolve_to_triovia/analises/leitura.dart';
import 'package:desenvolve_to_triovia/analises/motor.dart';
import 'package:desenvolve_to_triovia/cerrado.dart';
import 'package:desenvolve_to_triovia/main.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:material_ui/material_ui.dart';

double _contraste(Color a, Color b) {
  final (x, y) = (a.computeLuminance(), b.computeLuminance());
  return (math.max(x, y) + 0.05) / (math.min(x, y) + 0.05);
}

const _textos = {
  'texto': Cerrado.texto,
  'textoSuave': Cerrado.textoSuave,
  'textoApagado': Cerrado.textoApagado,
  'vereda': Cerrado.vereda,
  'solo': Cerrado.solo,
  'rio': Cerrado.rio,
  'floresta': Cerrado.floresta,
  'alerta': Cerrado.alerta,
  'perigo': Cerrado.perigo,
};

const _fundos = {
  'branco': Cerrado.cartao,
  'areia': Cerrado.papel,
  'faixa': Cerrado.territorial,
};

Widget _app(Widget corpo) => MaterialApp(
  theme: temaCerrado(),
  home: Scaffold(
    backgroundColor: Cerrado.cartao,
    body: SingleChildScrollView(child: corpo),
  ),
);

void main() {
  test('letra sai de uma escala só, com piso de 12', () {
    const escala = {12, 13, 14, 15, 16, 17, 19, 22, 24, 28, 34};
    final fora = <String>[];
    for (final f in Directory('lib').listSync(recursive: true)) {
      if (f is! File || !f.path.endsWith('.dart')) continue;
      for (final m in RegExp(
        r'\b(?:sans|cifra|titulo|mono)\(\s*(\d+(?:\.\d+)?)',
      ).allMatches(f.readAsStringSync())) {
        if (!escala.contains(num.parse(m[1]!))) fora.add('${f.path}: ${m[0]}');
      }
    }
    expect(fora, isEmpty);
  });

  test('texto tem contraste AA (4,5:1) em todos os fundos', () {
    void par(String nome, Color texto, Color fundo, double minimo) {
      final c = _contraste(texto, fundo);
      // Aparece no log do CI: é a medição citada no PR.
      // ignore: avoid_print
      print('$nome: ${c.toStringAsFixed(2)}:1');
      expect(c, greaterThanOrEqualTo(minimo), reason: nome);
    }

    for (final f in _fundos.entries) {
      for (final t in _textos.entries) {
        par('${t.key} em ${f.key}', t.value, f.value, 4.5);
      }
      par('contorno de campo em ${f.key}', Cerrado.contorno, f.value, 3);
      par('foco em ${f.key}', Cerrado.foco, f.value, 3);
    }
    par('claro em vereda', Cerrado.claro, Cerrado.vereda, 4.5);
    par('claro na faixa', Cerrado.claro, Cerrado.veredaEscura, 4.5);
    par('claroSuave na faixa', Cerrado.claroSuave, Cerrado.veredaEscura, 4.5);
    par('dourado na faixa', Cerrado.douradoSuave, Cerrado.veredaEscura, 4.5);
    par('foco dourado em vereda', Cerrado.douradoSuave, Cerrado.vereda, 3);
    par('perigo em erro', Cerrado.perigo, const Color(0xFFFBEFEA), 4.5);
  });

  test('cantos e sombra só saem dos tokens', () {
    final soltos = [
      for (final f in Directory('lib').listSync(recursive: true))
        if (f is File && f.path.endsWith('.dart'))
          for (final l in f.readAsLinesSync())
            if (!f.path.endsWith('cerrado.dart') &&
                RegExp(r'BorderRadius\.circular|BoxShadow\(|StadiumBorder')
                    .hasMatch(l))
              '${f.path}: ${l.trim()}',
    ];
    expect(soltos, isEmpty);
  });

  testWidgets('selo escreve a situação, sem fundo colorido', (t) async {
    await t.pumpWidget(_app(const Selo('Aberta ou vigente', Tom.bom)));
    expect(find.textContaining('Aberta ou vigente'), findsOneWidget);
    expect(
      find.descendant(
        of: find.byType(Selo),
        matching: find.byType(DecoratedBox),
      ),
      findsNothing,
    );
  });

  for (final largura in [360.0, 1280.0]) {
    testWidgets('abas em uma linha, com papel e teclado, em $largura', (
      t,
    ) async {
      t.view.physicalSize = Size(largura, 800);
      t.view.devicePixelRatio = 1;
      addTearDown(t.view.reset);
      final s = t.ensureSemantics();
      final nomes = [for (var i = 1; i <= 11; i++) 'Análise número $i'];
      var ativa = 0;
      await t.pumpWidget(
        _app(
          StatefulBuilder(
            builder: (context, mudar) => FaixaAbas(
              nome: 'Análises',
              rotulos: nomes,
              ativa: ativa,
              aoTrocar: (i) => mudar(() => ativa = i),
            ),
          ),
        ),
      );
      await t.pumpAndSettle();
      expect({
        for (final n in nomes) t.getCenter(find.text(n)).dy,
      }, hasLength(1));
      expect(
        t.getSemantics(find.text(nomes.first)),
        isSemantics(
          label: nomes.first,
          isSelected: true,
          hasTapAction: true,
          isFocusable: true,
        ),
      );
      // Do teclado se chega à última, que estava fora da tela.
      for (var i = 0; i < nomes.length; i++) {
        await t.sendKeyEvent(LogicalKeyboardKey.tab);
        await t.pumpAndSettle();
      }
      await t.sendKeyEvent(LogicalKeyboardKey.enter);
      await t.pumpAndSettle();
      expect(ativa, nomes.length - 1);
      final alvo = t.getRect(find.text(nomes.last));
      expect(alvo.left, greaterThanOrEqualTo(0));
      expect(alvo.right, lessThanOrEqualTo(largura));
      await expectLater(t, meetsGuideline(androidTapTargetGuideline));
      await expectLater(t, meetsGuideline(textContrastGuideline));
      s.dispose();
    });

    testWidgets('início em $largura: alvos, rótulos e contraste', (t) async {
      t.view.physicalSize = Size(largura, 3200);
      t.view.devicePixelRatio = 1;
      addTearDown(t.view.reset);
      final s = t.ensureSemantics();
      await t.pumpWidget(
        DesenvolveToApp(
          motor: Motor(
            cliente: MockClient((_) async => http.Response('{}', 404)),
            base: Uri.parse('https://teste.local/'),
            espera: Duration.zero,
          ),
        ),
      );
      await t.pumpAndSettle();
      expect(t.takeException(), isNull);
      await expectLater(t, meetsGuideline(androidTapTargetGuideline));
      await expectLater(t, meetsGuideline(labeledTapTargetGuideline));
      await expectLater(t, meetsGuideline(textContrastGuideline));
      s.dispose();
    });
  }

  testWidgets('voltar tem um rótulo só, alvo de 48 e foco à vista', (t) async {
    var voltou = false;
    await t.pumpWidget(_app(BotaoVoltar('o Radar', () => voltou = true)));
    final alvo = find.byType(BotaoVoltar);
    expect(find.text('Voltar para o Radar'), findsOneWidget);
    expect(t.getSize(alvo).height, greaterThanOrEqualTo(48));
    await t.sendKeyEvent(LogicalKeyboardKey.tab);
    await t.pumpAndSettle();
    final material = t.widget<Material>(
      find.descendant(of: alvo, matching: find.byType(Material)).first,
    );
    final borda = (material.shape! as OutlinedBorder).side;
    expect(borda, const BorderSide(color: Cerrado.foco, width: 3));
    await t.sendKeyEvent(LogicalKeyboardKey.enter);
    expect(voltou, isTrue);
  });
}
