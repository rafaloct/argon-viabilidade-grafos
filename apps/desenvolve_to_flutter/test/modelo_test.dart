import 'package:desenvolve_to_triovia/analises/insumos.dart';
import 'package:desenvolve_to_triovia/analises/leitura.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('trocar o modelo não deixa nada do projeto anterior', () {
    final f = Formulario();
    f['cnpjCpf'] = '00.000.000/0000-00';
    f['garantiasBancarias'] = 'Hipoteca do galpão';
    f['taxaJuros'] = '12';
    f['subprodutoNome'] = 'Soro';
    f.itens.add(ItemInvestimento());
    f.pessoal.add(ItemPessoal());
    f.aplicarModelo({
      'inputs': {
        'razao_social': 'Modelo solar',
        'municipio': 'Gurupi',
        'setor': 'SERVICOS',
        'produto_principal': 'Sistema fotovoltaico instalado (Wp)',
        'capacidade_instalada_anual_kg': 800000.0,
        'preco_venda_principal_kg': 3.8,
      },
    });
    expect(f['cnpjCpf'], '');
    expect(f['garantiasBancarias'], '');
    expect(f['taxaJuros'], '8');
    expect(f['subprodutoNome'], '');
    expect(f.itens, isEmpty);
    expect(f.pessoal, isEmpty);
    expect(f['municipio'], 'Gurupi');
    expect(f['capacidade'], '800000');
    expect(f['obras'], '0');
  });

  test('premissas não informadas e método aparecem; sem o bloco, nada', () {
    final b = transparencia({
      'transparencia': {
        'premissas': [
          {
            'nome': 'Energia elétrica',
            'valor': '57.440 kWh por ano',
            'onde_mudar': 'Custos do ano e ritmo de venda, no formulário',
          },
        ],
        'metodo': ['O financiamento é 50,4% do investimento total.'],
      },
    });
    final textos = b.expand((x) => x.textos).join('\n');
    expect(textos, contains('57.440 kWh por ano'));
    expect(textos, contains('50,4% do investimento total'));
    expect(transparencia({}), isEmpty);
  });

  const modelo = {
    'inputs': {
      'razao_social': 'Queijaria',
      'produto_principal': 'Queijo (kg)',
      'consumo_energia_cap_plena_kwh': 60000.0,
      'tarifa_energia_kwh': 0.85,
      'curva_ocupacao_capacidade': [0.4, 0.55, 0.7, 0.8, 0.85, 0.9],
      'quadro_pessoal': [
        {'tipo': 'MOD', 'quantidade': 1, 'salario_mensal': 2800.0},
        {'tipo': 'MOD', 'quantidade': 5, 'salario_mensal': 1900.0},
        {'tipo': 'MOI', 'quantidade': 2, 'salario_mensal': 2400.0},
      ],
    },
  };
  const chaves = [
    'folha_direta_anual_rs',
    'folha_indireta_anual_rs',
    'consumo_energia_cap_plena_kwh',
    'tarifa_energia_kwh',
    'curva_ocupacao_capacidade',
  ];

  test('folha, energia e ritmo: sem editar, o pedido é o de antes', () {
    final exemplo = Formulario().insumos();
    expect(exemplo.keys.where(chaves.contains), isEmpty);

    final f = Formulario()..aplicarModelo(modelo);
    expect(f['folhaProducao'], '159900'); // 13 x (2.800 + 5 x 1.900)
    expect(f['folhaAdm'], '62400');
    expect(f['energiaTarifa'], '0,85');
    expect(
      [for (var k = 1; k <= 6; k++) f['ritmo$k']],
      ['40', '55', '70', '80', '85', '90'],
    );
    final i = f.insumos(), antes = modelo['inputs']!;
    expect(i['quadro_pessoal'], antes['quadro_pessoal']);
    expect(i['curva_ocupacao_capacidade'], antes['curva_ocupacao_capacidade']);
    expect(i['consumo_energia_cap_plena_kwh'], 60000.0);
    expect(i.containsKey('folha_direta_anual_rs'), isFalse);
  });

  test('folha, energia e ritmo: o que a pessoa muda vai no pedido', () {
    final f = Formulario()..aplicarModelo(modelo);
    f['folhaProducao'] = '200.000,00';
    f['energiaTarifa'] = '0';
    f['ritmo1'] = '30';
    final i = f.insumos();
    expect(i.containsKey('quadro_pessoal'), isFalse);
    expect(i['folha_direta_anual_rs'], 200000);
    expect(i['folha_indireta_anual_rs'], 62400);
    expect(i['tarifa_energia_kwh'], 0);
    expect(i['curva_ocupacao_capacidade'], [0.3, 0.55, 0.7, 0.8, 0.85, 0.9]);
    expect(i['consumo_energia_cap_plena_kwh'], 60000.0);

    f['ritmo1'] = '130';
    f['regimeTributario'] = 'lucro_real';
    f['capacidade'] = '100';
    f['precoVenda'] = '10';
    expect(f.pendencia(), contains('passa de 100%'));
    f['ritmo1'] = '';
    expect(f.pendencia(), contains('digite 0'));
  });
}
