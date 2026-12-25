import 'dart:convert';

import 'package:desenvolve_to_triovia/exportacao.dart';
import 'package:desenvolve_to_triovia/fno.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  const projeto = ProjetoFno(
    investimento: 100000,
    receitaAnual: 80000,
    custoAnual: 45000,
    anos: 8,
    taxaJurosAnual: 0.08,
    carenciaAnos: 2,
  );

  test('memorial JSON determinístico com hash do memorial', () {
    final a = memorialJsonTexto(projeto);
    final b = memorialJsonTexto(projeto);
    expect(a, b);
    final json = jsonDecode(a) as Map<String, Object?>;
    expect(json['hash_sha256'], memorialComHash(projeto).hash);
    expect(json['natureza'], 'sintetico/demo');
    final indicadores = json['indicadores'] as Map<String, Object?>;
    expect((indicadores['icsd_por_ano'] as List).length, 8);
  });

  test('CSV ano a ano com cabeçalho e uma linha por ano', () {
    final linhas = fluxoCsv(projeto).split('\n');
    expect(linhas.first, 'ano;fluxo_operacional;servico_divida;icsd');
    expect(linhas.length, 9);
    expect(linhas[1].startsWith('1;35000.0;8000.0;'), isTrue);
  });
}
