import 'package:desenvolve_to_triovia/analises/insumos.dart';
import 'package:desenvolve_to_triovia/analises/leitura.dart';
import 'package:desenvolve_to_triovia/analises/memorial.dart';
import 'package:desenvolve_to_triovia/analises/opcoes.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('o exemplo abre sem regime e não calcula', () {
    final f = Formulario();
    expect(f['regimeTributario'], '');
    expect(f.pendencia(), pedeRegime);
    expect(f.insumos().containsKey('regime_tributario'), isFalse);
  });

  for (final MapEntry(key: codigo, value: nome)
      in opcoesCampo['regimeTributario']!.entries) {
    test('$codigo vai no pedido e é declarado', () {
      final f = Formulario()..['regimeTributario'] = codigo;
      expect(f.pendencia(), isNull);
      expect(f.insumos()['regime_tributario'], codigo);
      expect(regimeParaQuem[codigo], isNotEmpty);
      final r = <String, dynamic>{
        'regime_tributario': {'codigo': codigo, 'escolhido': true},
      };
      expect(nomeDoRegime(r), nome);
      expect(
        memorialDoCalculo(f.insumos(), r).memorial,
        contains('Regime tributário: $nome\n'),
      );
      expect(
        enquadramento(r).expand((b) => b.textos).join(),
        contains('Regime tributário: $nome'),
      );
    });
  }

  test('sem escolha, diz que ninguém escolheu', () {
    expect(
      nomeDoRegime({
        'regime_tributario': {'codigo': 'legado', 'escolhido': false},
      }),
      'Convenção da planilha de origem (não foi escolhido)',
    );
  });

  test('serviço e comércio são avisados do que o motor não tem', () {
    expect(avisoDoRegime('SERVICOS', 'simples_anexo_ii'), contains('ISS'));
    expect(avisoDoRegime('SERVICOS', 'lucro_presumido'), contains('32%'));
    expect(avisoDoRegime('SERVICOS', ''), contains('ISS'));
    expect(avisoDoRegime('COMERCIO', 'simples_anexo_ii'), contains('Anexo I'));
    expect(avisoDoRegime('INDUSTRIA', 'simples_anexo_ii'), isEmpty);
  });
}
