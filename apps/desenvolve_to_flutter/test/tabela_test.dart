import 'package:desenvolve_to_triovia/analises/blocos_view.dart';
import 'package:desenvolve_to_triovia/analises/insumos.dart';
import 'package:desenvolve_to_triovia/analises/leitura.dart';
import 'package:desenvolve_to_triovia/cerrado.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

void main() {
  // Sem a letra real, o teste mede quadrados e não a tabela.
  setUpAll(() async {
    final letra = FontLoader('PlusJakartaSans');
    for (final peso in ['Regular', 'SemiBold', 'Bold']) {
      letra.addFont(rootBundle.load('fonts/PlusJakartaSans-$peso.ttf'));
    }
    await letra.load();
  });

  testWidgets('seis anos cabem em 1096 px, sem cortar o último', (t) async {
    t.view.physicalSize = const Size(1096, 800);
    t.view.devicePixelRatio = 1;
    addTearDown(t.view.reset);
    await t.pumpWidget(
      MaterialApp(
        theme: temaCerrado(),
        home: Scaffold(
          body: BlocosView([
            Tabela(
              'DRE',
              const [
                'Conta',
                'Ano 1',
                'Ano 2',
                'Ano 3',
                'Ano 4',
                'Ano 5',
                'Ano 6',
              ],
              [
                Linha([
                  '(-) Custos dos Produtos Vendidos (CPV, com depreciação)',
                  for (var i = 0; i < 6; i++) 'R\$ 3.051.973,2$i',
                ], forte: true),
              ],
            ),
          ]),
        ),
      ),
    );
    expect(t.takeException(), isNull);
    final rolagem = t.state<ScrollableState>(find.byType(Scrollable).last);
    expect(rolagem.position.maxScrollExtent, 0);
  });

  test('diz quais números ainda são do exemplo', () {
    final f = Formulario();
    expect(iguaisAoExemplo(f.insumos()), hasLength(7));
    f['precoVenda'] = '18';
    f['obras'] = '90000';
    expect(iguaisAoExemplo(f.insumos()), isNot(contains('preço de venda')));
    expect(iguaisAoExemplo(f.insumos()), isNot(contains('obras')));
    expect(iguaisAoExemplo(f.insumos()), contains('máquinas'));
  });
}
