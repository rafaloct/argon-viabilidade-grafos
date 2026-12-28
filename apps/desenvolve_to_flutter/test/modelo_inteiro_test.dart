import 'package:desenvolve_to_triovia/analises/insumos.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  final modelo = <String, dynamic>{
    'razao_social': 'Modelo tilápia',
    'municipio': 'Lajeado',
    'uf': 'TO',
    'setor': 'AGROPECUARIA',
    'produto_principal': 'Tilápia (kg)',
    'capacidade_instalada_anual_kg': 120000.0,
    'preco_venda_principal_kg': 11.5,
    'preco_materia_prima_kg': 3.2,
    'coef_materia_prima_por_kg': 1.6,
    'obras_civis_total_rs': 300000.0,
    'maquinas_equipamentos_total_rs': 180000.0,
    'moveis_utensilios_total_rs': 0.0,
    'terreno_realizado_rs': 60000.0,
    'pct_financiamento_fomento': 0.8,
    'taxa_juros_anual_pos_carencia': 0.1,
    'pct_capital_giro_associado': 0.3,
    'aliquota_icms_vendas': 0.0,
    'aliquota_pis_cofins_vendas': 0.0265,
    'regime_tributario': 'simples_anexo_ii',
    'tarifa_energia_kwh': 0.62,
    'curva_ocupacao_capacidade': [0.5, 0.7, 0.8, 0.9, 0.9, 0.9],
    'quadro_pessoal': [
      {'funcao': 'Tratador', 'quantidade': 2, 'salario_mensal': 1900.0},
    ],
  };

  test('o modelo vai inteiro, com ICMS zero e tudo', () {
    final f = Formulario()..aplicarModelo({'inputs': modelo});
    // Menos o regime: nem o modelo escolhe pela pessoa.
    expect(f.insumos().containsKey('regime_tributario'), isFalse);
    expect(f.pendencia(), pedeRegime);
    f['regimeTributario'] = 'simples_anexo_ii';
    expect(f.pendencia(), isNull);
    final i = f.insumos();
    for (final MapEntry(:key, :value) in modelo.entries) {
      expect(i[key], value, reason: key);
    }
    expect(f.zerosTrocadosPeloPadrao(), isEmpty);
  });

  test('o que a pessoa muda vale mais; outro modelo não herda nada', () {
    final f = Formulario()..aplicarModelo({'inputs': modelo});
    f['aliquotaICMS'] = '12';
    f['regimeTributario'] = 'lucro_real';
    expect(f.insumos()['aliquota_icms_vendas'], closeTo(0.12, 1e-12));
    expect(f.insumos()['regime_tributario'], 'lucro_real');
    f.aplicarModelo({
      'inputs': {'razao_social': 'Outro', 'capacidade_instalada_anual_kg': 1},
    });
    expect(f.insumos().containsKey('tarifa_energia_kwh'), isFalse);
    expect(f.insumos().containsKey('quadro_pessoal'), isFalse);
  });
}
