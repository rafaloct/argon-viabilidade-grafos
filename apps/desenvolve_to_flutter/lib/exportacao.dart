/// Exportação do memorial de viabilidade FNO (JSON/CSV).
///
/// Fatia seguinte da migração: o memorial com hash já existia em texto;
/// aqui ele ganha formatos de máquina para conferência e arquivo, sem
/// rede, sem dado real e sem prometer aprovação de crédito. A exportação
/// oficial e-FNO/BASA e o PDF seguem como fatia posterior [CONFIRMAR
/// layout oficial vigente].
library;

import 'dart:convert';

import 'fno.dart';

double _r2(double v) => double.parse(v.toStringAsFixed(2));

/// Memorial estruturado, determinístico: mesmo projeto, mesmo JSON.
Map<String, Object?> memorialJson(ProjetoFno p) {
  final mc = monteCarlo(p);
  final t = tir(p);
  final m = memorialComHash(p);
  return {
    'produto': 'Desenvolve TO — Viabilidade de Crédito Rural (FNO)',
    'versao': '0.1.0',
    'natureza': 'sintetico/demo',
    'premissas': {
      'investimento': _r2(p.investimento),
      'receita_anual': _r2(p.receitaAnual),
      'custo_anual': _r2(p.custoAnual),
      'anos': p.anos,
      'taxa_juros_anual': _r2(p.taxaJurosAnual),
      'carencia_anos': p.carenciaAnos,
      'taxa_desconto_anual': _r2(p.taxaDescontoAnual),
    },
    'indicadores': {
      'parcela_price': _r2(parcelaPrice(p)),
      'icsd_minimo': _r2(icsdMinimo(p)),
      'icsd_por_ano': icsdPorAno(p).map(_r2).toList(),
      'servico_divida_por_ano': servicoDivida(p).map(_r2).toList(),
      'vpl': _r2(vpl(p)),
      'tir': t == null ? null : _r2(t),
    },
    'monte_carlo': {
      'simulacoes': mc.simulacoes,
      'probabilidade_icsd_minimo_ok': _r2(mc.probabilidadeIcsdMinimoOk),
      'vpl_mediano': _r2(mc.vplMediano),
      'vpl_p10': _r2(mc.vplP10),
      'vpl_p90': _r2(mc.vplP90),
    },
    'memorial': m.memorial,
    'hash_sha256': m.hash,
    'aviso': 'Apoio à análise; não promete aprovação de crédito.',
  };
}

String memorialJsonTexto(ProjetoFno p) =>
    const JsonEncoder.withIndent('  ').convert(memorialJson(p));

/// CSV ano a ano (separador ;, decimal com ponto para máquina).
String fluxoCsv(ProjetoFno p) {
  final servico = servicoDivida(p);
  final icsd = icsdPorAno(p);
  final linhas = <String>[
    'ano;fluxo_operacional;servico_divida;icsd',
    for (var ano = 0; ano < p.anos; ano++)
      '${ano + 1};${_r2(p.fluxoOperacionalAnual)};'
          '${_r2(servico[ano])};${_r2(icsd[ano])}',
  ];
  return linhas.join('\n');
}
