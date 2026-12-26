import 'package:desenvolve_to_triovia/analises/leitura.dart';
import 'package:desenvolve_to_triovia/analises/radar_view.dart';
import 'package:desenvolve_to_triovia/analises/territorio.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

Map<String, dynamic> _opp(String titulo, String categoria, String status) => {
  'titulo': titulo,
  'categoria': categoria,
  'status': status,
  'descricao': 'Texto da fonte sobre $titulo',
  'valor_global': 398000.0,
  'prazo_submissao': 'Exercício 2026',
  'municipios_elegiveis': ['Almas', 'Mateiros', 'Peixe', 'Lajeado'],
  'orgao_concessor': 'Órgão sintético',
  'link_oficial': 'https://exemplo.invalid',
  if (titulo == 'Linha') 'pendencias_verificacao': ['PEND-SINTETICA'],
  if (status == 'IMPEDIDO')
    'detalhes': {'motivo_impedimento': 'Faltou o plano de trabalho'},
};

void main() {
  final opps = [
    _opp('Ponte', 'Transferência Especial (Transferegov)', 'IMPEDIDO'),
    _opp('Edição 1', 'Publicação Oficial Estadual', 'Verificar na fonte'),
    _opp('Linha', 'Linha Constitucional FNO (BASA)', 'Recursos Disponíveis'),
    _opp('Escola', 'Emenda Parlamentar Federal', 'CIENTE'),
  ];

  test('agrupa sem perder nem reordenar dentro do grupo', () {
    final g = agruparOportunidades(opps);
    expect(g.keys, GrupoOportunidade.values);
    expect(g[GrupoOportunidade.emendas]!.map((o) => o['titulo']), [
      'Ponte',
      'Escola',
    ]);
    expect(g.values.expand((x) => x).length, opps.length);
  });

  test('situação impedida ou incerta nunca aparece como positiva', () {
    expect(tomSituacao('Impedido por Rejeição do Plano'), Tom.ruim);
    expect(tomSituacao('Ativo · orçamento pendente'), Tom.atencao);
    expect(tomSituacao('Verificar na fonte'), Tom.atencao);
    expect(tomSituacao('Aberto para Convênios'), Tom.bom);
    expect(tomSituacao('CIENTE'), Tom.neutro);
    expect(tomSituacao(null), Tom.neutro);
  });

  for (final largura in [360.0, 1100.0]) {
    testWidgets('mostra situação, valor, prazo e lugar em $largura', (t) async {
      t.view
        ..devicePixelRatio = 1
        ..physicalSize = Size(largura, 2400);
      addTearDown(t.view.reset);
      await t.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: SingleChildScrollView(child: RadarOportunidades(opps)),
          ),
        ),
      );
      expect(t.takeException(), isNull);
      expect(find.text('IMPEDIDO'), findsOneWidget);
      expect(find.text('2 · 1 com impedimento'), findsOneWidget);
      expect(find.textContaining('Faltou o plano'), findsOneWidget);
      expect(find.text(r'R$ 398.000,00'), findsNWidgets(4));
      expect(find.text('Pendência de verificação'), findsOneWidget);
      expect(find.text('4 municípios'), findsNWidgets(4));
      expect(find.textContaining('Órgão sintético'), findsNothing);
      await t.tap(find.text('Ver detalhes').first);
      await t.pump();
      expect(find.text('Órgão: Órgão sintético'), findsOneWidget);
      expect(
        find.text('Municípios: Almas, Mateiros, Peixe, Lajeado'),
        findsOneWidget,
      );
    });
  }
}
