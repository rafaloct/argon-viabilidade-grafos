import 'package:desenvolve_to_triovia/analises/memoria_csv.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('traz dados, premissas e método; protege fórmula e documento', () {
    final csv = memoriaCsv(
      {
        'razao_social': '=1+1',
        'cnpj_ou_cpf': '00.000.000/0000-00',
        'produto_principal': 'Queijo; coalho',
        'preco_venda_principal_kg': 2.2,
      },
      {
        'transparencia': {
          'premissas': [
            {'nome': 'Energia', 'valor': 'x', 'onde_mudar': 'y'},
          ],
          'metodo': ['O VPL soma os saldos.'],
        },
      },
    );
    expect(csv, startsWith('\ufeff'));
    expect(csv, contains("razao_social;'=1+1"));
    expect(csv, contains('"Queijo; coalho"'));
    expect(csv, contains('preco_venda_principal_kg;2,2'));
    expect(csv, contains('Energia;x;y'));
    expect(csv, contains('O VPL soma os saldos.'));
    expect(csv, isNot(contains('00.000.000')));
  });
}
