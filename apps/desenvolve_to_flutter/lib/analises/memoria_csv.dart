/// Memória de cálculo em CSV: o que entrou, o que não foi informado, como a
/// conta foi feita e as séries ano a ano. Só repete o que o motor respondeu.
library;

import 'formato.dart';
import 'leitura.dart';
import 'memorial.dart';

/// Separador e vírgula decimal como o Excel em português espera.
String memoriaCsv(Map<String, dynamic> insumos, Map<String, dynamic> r) {
  String campo(Object? v) {
    var t = v is num ? cru(v) : '${v ?? ''}';
    // Texto digitado que começa como fórmula não pode rodar na planilha.
    if (v is! num && RegExp(r'^[=+\-@\t\r]').hasMatch(t)) t = "'$t";
    return RegExp('[;"\n\r]').hasMatch(t) ? '"${t.replaceAll('"', '""')}"' : t;
  }

  final m = memorialDoCalculo(insumos, r);
  final t = mapa(r['transparencia']);
  final linhas = <List<Object?>>[
    ['Desenvolve TO, memória de cálculo'],
    ['Apoio à análise. Não é parecer do banco nem promessa de crédito.'],
    ['SHA-256 do memorial', m.hash],
    [],
    ['Dados enviados ao cálculo'],
    for (final k in insumos.keys.toList()..sort())
      if (insumos[k] is! Map && insumos[k] is! List && k != 'cnpj_ou_cpf')
        [k, insumos[k]],
    [],
    ['O que entrou sem ser informado', 'Valor usado', 'Onde se muda'],
    for (final p in lista(t['premissas']).map(mapa))
      [p['nome'], p['valor'], p['onde_mudar']],
    [],
    ['Como foi calculado'],
    for (final n in lista(t['metodo'])) [n],
    for (final bloco in [...dre(r), ...fluxoDeCaixa(r), ...divida(r)])
      if (bloco is Tabela) ...[
        [],
        [bloco.titulo],
        bloco.colunas,
        for (final l in bloco.linhas) l.celulas,
      ],
  ];
  // O BOM faz o Excel ler os acentos.
  return '\ufeff${linhas.map((l) => l.map(campo).join(';')).join('\r\n')}\r\n';
}
