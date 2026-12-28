import 'package:desenvolve_to_triovia/analises/formato.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('ponto de milhar sem centavos não divide o valor por mil', () {
    const casos = {
      '18.000': 18000.0,
      '200.000': 200000.0,
      '1.540': 1540.0,
      '2.000.000': 2000000.0,
      '18.000,50': 18000.5,
      '-18.000': -18000.0,
      // Continuam decimais.
      '2.20': 2.2,
      '1.54': 1.54,
      '0.050': 0.05,
      '0.125': 0.125,
      '2,205': 2.205,
      '134221.86': 134221.86,
      '1234.500': 1234.5,
      '18000': 18000.0,
    };
    for (final c in casos.entries) {
      expect(lerNumero(c.key), c.value, reason: c.key);
    }
    expect(lerNumero('abc'), isNull);
  });

  test('o que o sistema escreve no campo é lido igual', () {
    for (final v in [2.2, 0.05, 1.54, 1.125, 18000.0, 134221.86, 2000000.0]) {
      expect(lerNumero(cru(v)), v);
    }
  });
}
