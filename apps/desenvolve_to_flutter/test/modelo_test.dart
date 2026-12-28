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
            'onde_mudar': 'ainda sem campo na tela',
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
}
