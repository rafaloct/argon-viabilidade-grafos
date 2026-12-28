/// Formatação idêntica à da interface anterior (`fmtBRL`, `fmtNum`, `fmtPct`
/// em `src/static_index.html`), para os números saírem iguais nas duas telas.
library;

double? numero(Object? v) => switch (v) {
  final num n => n.isFinite ? n.toDouble() : null,
  final String s => double.tryParse(s),
  _ => null,
};

/// Moeda brasileira; ausente vira R$ 0,00, como no legado.
String brl(Object? v) {
  final n = numero(v) ?? 0;
  final partes = n.abs().toStringAsFixed(2).split('.');
  final inteiro = partes[0].replaceAllMapped(
    RegExp(r'(\d)(?=(\d{3})+$)'),
    (m) => '${m[1]}.',
  );
  return '${n < 0 ? '-' : ''}R\$ $inteiro,${partes[1]}';
}

/// Casas fixas com vírgula; ausente vira travessão.
String dec(Object? v, [int casas = 2]) {
  final n = numero(v);
  return n == null ? '—' : n.toStringAsFixed(casas).replaceAll('.', ',');
}

String pct(Object? v, [int casas = 2]) =>
    numero(v) == null ? '—' : '${dec(v, casas)}%';

/// Fração (0,17) exibida como percentual (17,0%).
String fracaoPct(Object? v, [int casas = 2]) =>
    pct((numero(v) ?? 0) * 100, casas);

/// Número como veio do servidor, com vírgula e sem casas inventadas.
String cru(Object? v) {
  if (v == null) return '—';
  final n = v is num ? v : null;
  if (n == null) return '$v';
  final s = n == n.roundToDouble() ? n.toStringAsFixed(0) : '$n';
  return s.replaceAll('.', ',');
}

/// 18.000, 200.000, 2.000.000: ponto separando milhares, como se escreve no
/// Brasil. 0.050 e 2.20 continuam decimais.
final _milhares = RegExp(r'^-?[1-9]\d{0,2}(\.\d{3})+$');

/// Lê um número digitado. Aceita 2.20, 2,20, 1.234,56, 18.000 e 2.000.000.
double? lerNumero(String texto) {
  var t = texto.trim().replaceAll(' ', '');
  if (t.isEmpty) return null;
  if (t.contains(',')) {
    t = t.replaceAll('.', '').replaceAll(',', '.');
  } else if (_milhares.hasMatch(t) || '.'.allMatches(t).length > 1) {
    t = t.replaceAll('.', '');
  }
  final n = double.tryParse(t);
  return n == null || !n.isFinite ? null : n;
}

/// Como um número com ponto e sem vírgula foi lido, para a pessoa conferir:
/// o ponto pode ser milhar ou decimal. `null` quando não há dúvida.
/// Só informa; quem lê é [lerNumero].
String? avisoDeLeitura(String texto) {
  if (!texto.contains('.') || texto.contains(',')) return null;
  final n = lerNumero(texto);
  if (n == null) return null;
  final partes = cru(n).split(',');
  final inteiro = partes[0].replaceAllMapped(
    RegExp(r'(\d)(?=(\d{3})+$)'),
    (m) => '${m[1]}.',
  );
  final lido = [inteiro, ...partes.skip(1)].join(',');
  // "1.540" lido como "1.540" não responde nada: diz o número sem ponto e
  // mostra como escrever o decimal.
  if (lido == texto.trim() && '.'.allMatches(lido).length == 1) {
    return 'Lido como ${cru(n)}, sem casas decimais. '
        'Se for decimal, use vírgula: ${lido.replaceFirst('.', ',')}.';
  }
  return 'Lido como $lido.';
}

Map<String, dynamic> mapa(Object? v) =>
    v is Map ? v.cast<String, dynamic>() : const {};

List<dynamic> lista(Object? v) => v is List ? v : const [];

String texto(Object? v, [String vazio = '']) {
  final s = v == null ? '' : '$v'.trim();
  return s.isEmpty ? vazio : s;
}

/// Sem acento e em minúsculas, para comparar nomes de municípios.
/// Contagem com ponto de milhar: 2.019.
String inteiro(int n) =>
    '$n'.replaceAllMapped(RegExp(r'(\d)(?=(\d{3})+$)'), (m) => '${m[1]}.');

String semAcento(Object? v) {
  const de = 'áàâãäéèêëíìîïóòôõöúùûüçñ';
  const para = 'aaaaaeeeeiiiiooooouuuucn';
  return '${v ?? ''}'.toLowerCase().trim().split('').map((c) {
    final i = de.indexOf(c);
    return i < 0 ? c : para[i];
  }).join();
}
