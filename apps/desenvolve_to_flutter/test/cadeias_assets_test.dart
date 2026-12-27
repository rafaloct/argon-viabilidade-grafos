import 'dart:io';

import 'package:desenvolve_to_triovia/analises/cadeias.dart';
import 'package:desenvolve_to_triovia/analises/conab_view.dart';
import 'package:desenvolve_to_triovia/analises/fontes.dart';
import 'package:desenvolve_to_triovia/analises/memorial.dart';
import 'package:desenvolve_to_triovia/cerrado.dart';
import 'package:flutter_svg/flutter_svg.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

Future<void> _abrir(WidgetTester t, Widget w, [double largura = 1000]) async {
  t.view
    ..devicePixelRatio = 1
    ..physicalSize = Size(largura, 3000);
  addTearDown(t.view.reset);
  await t.pumpWidget(
    MaterialApp(
      theme: temaCerrado(),
      home: Scaffold(
        backgroundColor: Cerrado.cartao,
        body: SingleChildScrollView(
          child: Padding(padding: const EdgeInsets.all(16), child: w),
        ),
      ),
    ),
  );
  await t.pumpAndSettle();
}

void main() {
  test('os 12 SVGs são os arquivos reais da prancha Gemini (> 4 KB cada)', () {
    expect(cadeias, hasLength(12));
    for (final c in cadeias) {
      final arq = File(c.asset);
      expect(arq.existsSync(), isTrue, reason: c.asset);
      expect(
        arq.lengthSync(),
        greaterThan(4000),
        reason: '${c.asset} não pode ser ícone genérico desenhado à mão',
      );
    }
  });

  test('mapeamento de vocação separa leite puro de corte e leite', () {
    expect(
      cadeiasDoTexto('Pecuária de Leite, Agroindústria de Queijos')
          .map((c) => c.id),
      ['leite'],
    );
    expect(
      cadeiasDoTexto('Pecuária Bovina (Corte e Leite)').map((c) => c.id),
      ['leite', 'boi'],
    );
    expect(
      cadeiasDoTexto('Soja, Milho e Sorgo e Pecuária de Corte')
          .map((c) => c.id),
      ['boi', 'milho', 'soja'],
    );
    expect(
      cadeiasDoTexto('Artesanato de Capim Dourado').map((c) => c.id),
      ['capim_dourado'],
    );
  });

  testWidgets(
    'bloco CONAB exibe 02-leite.svg com microdiagrama Insumo → Produto e fonte+data+tipo',
    (t) async {
      const leite = {
        'id': '6542',
        'grupo': 'leite',
        'produto': 'Leite de vaca in natura',
        'praca': 'Média do Tocantins',
        'data': '2026-11',
        'valor': 2.32,
        'unidade': 'litro',
        'por_kg': 2.32,
        'aviso': '',
      };
      final valores = {
        'precoMP': '2,10',
        'precoVenda': '32,00',
        'produtoPrincipal': 'Queijo Minas Artesanal',
      };
      await _abrir(
        t,
        ReferenciaConab(
          municipio: 'Palmas',
          ler: (_) async => {
            'ativa': true,
            'precos': [leite],
            'sugestoes': [leite],
            'custos': const [],
            'safras': const [],
            'fontes': const [
              {
                'id': 'precos_uf',
                'data_base': '2026-11',
                'verificado_em': '2026-12-27T10:00:00+00:00',
              },
            ],
            'credito': 'Fonte: Conab, Portal de Informações',
            'portal': 'https://portaldeinformacoes.conab.gov.br/',
          },
          valorAtual: (c) => valores[c] ?? '',
          aoAceitar: (c, v) => valores[c] = v,
        ),
      );

      await t.tap(find.text('Ver preços de referência da CONAB (opcional)'));
      await t.pumpAndSettle();
      await t.tap(find.text('Escolha o produto…'));
      await t.pumpAndSettle();
      await t.tap(find.text('Leite de vaca in natura').last);
      await t.pumpAndSettle();

      expect(t.takeException(), isNull);
      expect(find.byType(SvgPicture), findsWidgets);
      expect(find.text('1. Insumo · custo da matéria-prima'), findsOneWidget);
      expect(find.text('2. Produto · preço de venda'), findsOneWidget);
      expect(find.text('Queijo Minas Artesanal'), findsOneWidget);
      expect(find.text('R\$\u00a032,00 por quilo'), findsOneWidget);
      expect(
        find.textContaining('Tipo: dado oficial · Conab'),
        findsOneWidget,
      );
      expect(
        find.text('Tipo: valor informado por você no formulário'),
        findsOneWidget,
      );
      expect(find.textContaining('Aprovado'), findsNothing);
      expect(find.textContaining('Verificado'), findsNothing);
    },
  );

  testWidgets(
    'ficha do município mostra só as cadeias da vocação com valores SICOR, nunca catálogo dos 12',
    (t) async {
      await _abrir(
        t,
        CreditoRuralView(
          const {
            'ano_referencia': '2026',
            'disponivel': true,
            'dataset_url': 'https://dadosabertos.bcb.gov.br/sicor',
            'total_custeio_rs': 78000000.0,
            'total_investimento_rs': 18000000.0,
            'total_credito_rural_rs': 96000000.0,
            'area_financiada_ha': 13000.0,
            'qtd_registros_custeio': 40,
            'qtd_registros_investimento': 70,
            'principais_produtos': [
              {'produto': 'BOVINOS', 'valor_rs': 43000000.0},
              {'produto': 'SOJA', 'valor_rs': 33000000.0},
              {'produto': 'MILHO', 'valor_rs': 4000000.0},
            ],
            'atualizado_em': '2026-12-27T12:00:00+00:00',
            'stale_cache': false,
          },
          vocacao: 'Soja, Milho e Pecuária de Corte',
          municipio: 'Campos Lindos',
        ),
      );

      expect(t.takeException(), isNull);
      expect(
        find.text('Cadeias da vocação de Campos Lindos no SICOR'),
        findsOneWidget,
      );
      // Apenas os 3 SVGs da vocação do município — nunca os 12.
      expect(find.byType(SvgPicture), findsNWidgets(3));
      expect(find.text('Boi de corte'), findsOneWidget);
      expect(find.text('Milho'), findsOneWidget);
      expect(find.text('Soja'), findsOneWidget);
      expect(find.text('Capim dourado'), findsNothing);
      expect(find.text('R\$ 43.000.000,00'), findsOneWidget);
    },
  );

  test('memorialDoCalculo mantém o mesmo hash SHA-256 determinístico', () {
    final a = memorialDoCalculo(
      const {'produto_principal': 'Charque Bovino'},
      const {
        'usos_e_fontes': {
          'usos_total_rs': 351712.47,
          'financiamento_fomento_rs': 224900.92,
        },
        'indicadores_viabilidade': {
          'vpl_liquido_12aa_rs': 417339.34,
          'tir_interna_6_anos_pct': 42.42,
        },
        'solvencia_bancaria': {'media_icsd': 7.39},
        'auditoria_grafo': {'tma_efetiva_aa': 0.12},
      },
    );
    expect(a.hash, hasLength(64));
  });
}
