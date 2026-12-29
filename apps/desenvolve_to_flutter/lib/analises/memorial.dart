/// Memorial curto com SHA-256: mesmas premissas e mesmo resultado do motor
/// geram sempre o mesmo texto e o mesmo hash.
library;

import 'dart:convert';

import 'package:crypto/crypto.dart';

import 'formato.dart';
import 'leitura.dart' show nomeDoRegime;

({String memorial, String hash}) memorialDoCalculo(
  Map<String, dynamic> insumos,
  Map<String, dynamic> r,
) {
  final ind = mapa(r['indicadores_viabilidade']);
  final uf = mapa(r['usos_e_fontes']);
  final solv = mapa(r['solvencia_bancaria']);
  final tma =
      (numero(mapa(r['auditoria_grafo'])['tma_efetiva_aa']) ?? 0.12) * 100;
  final chaves = insumos.keys.toList()..sort();
  final memorial = [
    'DESENVOLVE TO — MEMORIAL DE VIABILIDADE',
    'Premissas: ${chaves.where((k) => texto(insumos[k]).isNotEmpty).map((k) => '$k=${jsonEncode(insumos[k])}').join(' · ')}',
    'Regime tributário: ${nomeDoRegime(r)}',
    'Investimento total: ${brl(uf['usos_total_rs'])} · Financiamento: '
        '${brl(uf['financiamento_fomento_rs'])}',
    'VPL (${cru(double.parse(tma.toStringAsFixed(2)))}% a.a.): ${brl(ind['vpl_liquido_12aa_rs'])} · TIR: '
        '${pct(ind['tir_interna_6_anos_pct'])} · ICSD médio: '
        '${dec(solv['media_icsd'])}x',
    if (texto(mapa(r['giro_fno'])['texto']).isNotEmpty)
      texto(mapa(r['giro_fno'])['texto']),
    'Apoio à análise; não promete aprovação de crédito.',
  ].join('\n');
  return (
    memorial: memorial,
    hash: sha256.convert(utf8.encode(memorial)).toString(),
  );
}
