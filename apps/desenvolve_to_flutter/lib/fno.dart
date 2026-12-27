/// DEMO SINTÉTICA offline — NÃO é o motor do produto (F04 motor único).
///
/// O motor canônico é o Python `src/engine.py`, acessado via HTTP pela UI
/// (`analises/motor.dart`). Este arquivo é uma regra simplificada de
/// demonstração (Price 100%, fluxo constante), com premissas diferentes do
/// motor canônico: seus VPL/TIR/ICSD NÃO reconciliam com a tela do produto
/// e não devem ser exibidos como resultado do Desenvolve TO.
///
/// Regra pura e determinística, sem Flutter, sem rede e sem relógio
/// escondido: premissas entram explícitas e o Monte Carlo usa semente
/// fixa, então o mesmo projeto gera sempre o mesmo memorial e o mesmo
/// hash. Preserva a regra descrita na ficha pública do portfólio
/// (triovia.org/portfolio/): ICSD, VPL, TIR, Monte Carlo 300 sims e
/// memorial com hash. Não promete aprovação de crédito: o resultado é
/// apoio à análise do agente financeiro FNO/BASA.
library;

import 'dart:convert';
import 'dart:math' as math;

import 'package:crypto/crypto.dart';

/// Premissas de um projeto de crédito rural. Valores em reais.
class ProjetoFno {
  const ProjetoFno({
    required this.investimento,
    required this.receitaAnual,
    required this.custoAnual,
    required this.anos,
    required this.taxaJurosAnual,
    required this.carenciaAnos,
    this.taxaDescontoAnual = 0.10,
  });

  final double investimento;
  final double receitaAnual;
  final double custoAnual;
  final int anos;
  final double taxaJurosAnual;
  final int carenciaAnos;
  final double taxaDescontoAnual;

  double get fluxoOperacionalAnual => receitaAnual - custoAnual;

  void validar() {
    if (investimento <= 0) throw ArgumentError('investimento deve ser > 0');
    if (anos <= 0) throw ArgumentError('anos deve ser > 0');
    if (carenciaAnos < 0 || carenciaAnos >= anos) {
      throw ArgumentError('carência deve ser >= 0 e < anos');
    }
    if (taxaJurosAnual < 0 || taxaDescontoAnual < 0) {
      throw ArgumentError('taxas não podem ser negativas');
    }
  }
}

/// Parcela anual pelo sistema Price após a carência.
double parcelaPrice(ProjetoFno p) {
  p.validar();
  final n = p.anos - p.carenciaAnos;
  final i = p.taxaJurosAnual;
  if (i == 0) return p.investimento / n;
  final f = math.pow(1 + i, n).toDouble();
  return p.investimento * i * f / (f - 1);
}

/// Serviço da dívida de cada ano: carência paga só juros.
List<double> servicoDivida(ProjetoFno p) {
  final parcela = parcelaPrice(p);
  return List.generate(
    p.anos,
    (ano) => ano < p.carenciaAnos ? p.investimento * p.taxaJurosAnual : parcela,
  );
}

/// ICSD ano a ano; >= 1 cobre a parcela do ano.
List<double> icsdPorAno(ProjetoFno p) =>
    servicoDivida(p)
        .map((s) => s == 0 ? double.infinity : p.fluxoOperacionalAnual / s)
        .toList();

double icsdMinimo(ProjetoFno p) =>
    icsdPorAno(p).reduce((a, b) => a < b ? a : b);

List<double> fluxoProjeto(ProjetoFno p) {
  p.validar();
  return [-p.investimento, ...List.filled(p.anos, p.fluxoOperacionalAnual)];
}

double vpl(ProjetoFno p) {
  final fluxo = fluxoProjeto(p);
  var soma = 0.0;
  for (var t = 0; t < fluxo.length; t++) {
    soma += fluxo[t] / math.pow(1 + p.taxaDescontoAnual, t);
  }
  return soma;
}

/// TIR por bisseção; null sem troca de sinal.
double? tir(ProjetoFno p) {
  final fluxo = fluxoProjeto(p);
  double npv(double r) {
    var s = 0.0;
    for (var t = 0; t < fluxo.length; t++) {
      s += fluxo[t] / math.pow(1 + r, t);
    }
    return s;
  }

  var lo = -0.99, hi = 10.0;
  if (npv(lo) * npv(hi) > 0) return null;
  for (var i = 0; i < 200; i++) {
    final mid = (lo + hi) / 2;
    if (npv(lo) * npv(mid) <= 0) {
      hi = mid;
    } else {
      lo = mid;
    }
  }
  return (lo + hi) / 2;
}

class MonteCarlo {
  const MonteCarlo({
    required this.simulacoes,
    required this.probabilidadeIcsdMinimoOk,
    required this.vplMediano,
    required this.vplP10,
    required this.vplP90,
  });

  final int simulacoes;
  final double probabilidadeIcsdMinimoOk;
  final double vplMediano;
  final double vplP10;
  final double vplP90;
}

/// Monte Carlo determinístico (semente fixa), 300 simulações por padrão,
/// receita e custo variando ±20% triangular, como na ficha pública.
MonteCarlo monteCarlo(ProjetoFno p, {int simulacoes = 300, int semente = 42}) {
  p.validar();
  final rng = math.Random(semente);
  double triangular() => 0.8 + 0.2 * (rng.nextDouble() + rng.nextDouble());

  var ok = 0;
  final vpls = <double>[];
  for (var s = 0; s < simulacoes; s++) {
    final cenario = ProjetoFno(
      investimento: p.investimento,
      receitaAnual: p.receitaAnual * triangular(),
      custoAnual: p.custoAnual * triangular(),
      anos: p.anos,
      taxaJurosAnual: p.taxaJurosAnual,
      carenciaAnos: p.carenciaAnos,
      taxaDescontoAnual: p.taxaDescontoAnual,
    );
    if (icsdMinimo(cenario) >= 1) ok++;
    vpls.add(vpl(cenario));
  }
  vpls.sort();
  double percentil(double q) =>
      vpls[((vpls.length - 1) * q).round().clamp(0, vpls.length - 1)];
  return MonteCarlo(
    simulacoes: simulacoes,
    probabilidadeIcsdMinimoOk: ok / simulacoes,
    vplMediano: percentil(0.5),
    vplP10: percentil(0.1),
    vplP90: percentil(0.9),
  );
}

/// Memorial canônico + SHA-256: mesmo projeto, mesmo hash.
({String memorial, String hash}) memorialComHash(ProjetoFno p) {
  final mc = monteCarlo(p);
  final t = tir(p);
  String r(double v) => v.toStringAsFixed(2);
  final memorial = [
    'DESENVOLVE TO — MEMORIAL DE VIABILIDADE FNO (SINTÉTICO/DEMO)',
    'investimento=${r(p.investimento)} receita_anual=${r(p.receitaAnual)} '
        'custo_anual=${r(p.custoAnual)} anos=${p.anos} '
        'juros=${r(p.taxaJurosAnual)} carencia=${p.carenciaAnos} '
        'desconto=${r(p.taxaDescontoAnual)}',
    'parcela_price=${r(parcelaPrice(p))} icsd_minimo=${r(icsdMinimo(p))} '
        'vpl=${r(vpl(p))} tir=${t == null ? 'indefinida' : r(t)}',
    'monte_carlo=${mc.simulacoes} prob_icsd_ok='
        '${r(mc.probabilidadeIcsdMinimoOk)} vpl_mediano=${r(mc.vplMediano)} '
        'vpl_p10=${r(mc.vplP10)} vpl_p90=${r(mc.vplP90)}',
    'Apoio à análise; não promete aprovação de crédito.',
  ].join('\n');
  return (
    memorial: memorial,
    hash: sha256.convert(utf8.encode(memorial)).toString(),
  );
}
