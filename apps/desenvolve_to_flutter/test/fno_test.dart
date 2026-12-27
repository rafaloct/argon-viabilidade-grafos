import 'package:desenvolve_to_triovia/fno.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  const exemplo = ProjetoFno(
    investimento: 300000,
    receitaAnual: 180000,
    custoAnual: 90000,
    anos: 10,
    taxaJurosAnual: 0.08,
    carenciaAnos: 2,
  );

  test('parcela Price e carência só juros', () {
    final servico = servicoDivida(exemplo);
    expect(servico.length, 10);
    expect(servico[0], closeTo(24000, 0.01));
    expect(servico[1], closeTo(24000, 0.01));
    expect(servico[2], closeTo(parcelaPrice(exemplo), 0.01));
    expect(parcelaPrice(exemplo), greaterThan(300000 / 8));
  });

  test('ICSD mínimo é o ano da parcela cheia', () {
    expect(icsdMinimo(exemplo), closeTo(90000 / parcelaPrice(exemplo), 1e-9));
    expect(icsdMinimo(exemplo), greaterThan(1));
  });

  test('VPL e TIR coerentes', () {
    expect(vpl(exemplo), greaterThan(0));
    final t = tir(exemplo);
    expect(t, isNotNull);
    expect(t!, greaterThan(0.10));
  });

  test('Monte Carlo determinístico com semente fixa', () {
    final a = monteCarlo(exemplo);
    final b = monteCarlo(exemplo);
    expect(a.simulacoes, 300);
    expect(a.probabilidadeIcsdMinimoOk, b.probabilidadeIcsdMinimoOk);
    expect(a.vplMediano, b.vplMediano);
    expect(a.probabilidadeIcsdMinimoOk, inInclusiveRange(0, 1));
    expect(a.vplP10, lessThanOrEqualTo(a.vplMediano));
    expect(a.vplMediano, lessThanOrEqualTo(a.vplP90));
  });

  test('memorial com hash estável e sensível à premissa', () {
    final a = memorialComHash(exemplo);
    final b = memorialComHash(exemplo);
    expect(a.hash, b.hash);
    expect(a.hash.length, 64);
    const outro = ProjetoFno(
      investimento: 300001,
      receitaAnual: 180000,
      custoAnual: 90000,
      anos: 10,
      taxaJurosAnual: 0.08,
      carenciaAnos: 2,
    );
    expect(memorialComHash(outro).hash, isNot(a.hash));
  });

  test('premissas inválidas são recusadas', () {
    expect(
      () => parcelaPrice(
        const ProjetoFno(
          investimento: 0,
          receitaAnual: 1,
          custoAnual: 0,
          anos: 10,
          taxaJurosAnual: 0.08,
          carenciaAnos: 2,
        ),
      ),
      throwsArgumentError,
    );
  });
}
