import 'package:desenvolve_to_triovia/analises/banco.dart';
import 'package:desenvolve_to_triovia/analises/leitura.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('carta, investimento e crédito saem juntos, cada um com seu nome', () {
    expect(
      partesDaCarta({
        'resumo_investimento': {'carta_consulta_total_rs': 276419.43},
        'usos_e_fontes': {
          'usos_total_rs': 446342.65,
          'financiamento_fomento_rs': 224900.92,
        },
      }),
      'Itens a realizar que vão na carta: R\$ 276.419,43. Investimento total '
      'do projeto: R\$ 446.342,65. Crédito pedido: R\$ 224.900,92.',
    );
  });

  test('a tabela da dívida explica os dois totais de juros', () {
    Map<String, dynamic> r(double anual, {bool bonus = false}) => {
      'cronograma_divida': [
        {'ano': 1, 'juros_fno_rs': anual},
      ],
      'cronograma_mensal_divida': [
        {'mes': 1, 'fase': 'carencia', 'juros_rs': 56176.42},
      ],
      'fno_2026': {
        'bonus_adimplencia': {'aplicado': bonus},
      },
    };
    String nota(Map<String, dynamic> x) => (divida(x).last as Tabela).nota;
    expect(nota(r(65975.99)), contains('R\$ 65.975,99 na tabela por ano'));
    expect(nota(r(65975.99)), contains('R\$ 56.176,42 nesta'));
    expect(nota(r(65975.99)), contains('Nenhum bônus'));
    expect(nota(r(65975.99, bonus: true)), isNot(contains('Nenhum bônus')));
    expect(nota(r(56176.42)), isNot(contains('Juros:')));
  });
}
