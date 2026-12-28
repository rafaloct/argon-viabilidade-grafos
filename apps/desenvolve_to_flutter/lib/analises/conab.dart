/// Referências da CONAB que o motor já entrega prontas: aqui só vira texto.
library;

import 'formato.dart';

String rotaConab(String municipio) =>
    '/territorial/municipalities/${Uri.encodeComponent(municipio)}/conab';

const _meses = [
  'jan', 'fev', 'mar', 'abr', 'mai', 'jun', //
  'jul', 'ago', 'set', 'out', 'nov', 'dez',
];

/// `2026-11` vira `nov. 2026`, sem quebrar no meio; o que não é mês (safra) passa como veio.
String mesAno(Object? v) {
  final p = texto(v).split('-');
  final m = p.length == 2 ? int.tryParse(p[1]) ?? 0 : 0;
  return m < 1 || m > 12 ? texto(v) : '${_meses[m - 1]}.\u00a0${p[0]}';
}

/// Valor que não se separa do “R$” na quebra de linha.
String reais(Object? v) => brl(v).replaceFirst(' ', '\u00a0');

/// Uma linha da ficha: nome e origem à esquerda, valor e unidade à direita.
class LinhaConab {
  const LinhaConab(
    this.nome,
    this.origem,
    this.valor,
    this.unidade, {
    this.grupo = '',
  });

  final String nome;
  final String origem;
  final String valor;
  final String unidade;
  final String grupo;
}

List<LinhaConab> precosConab(Map<String, dynamic> d) => [
  for (final p in lista(d['precos']).map(mapa))
    LinhaConab(
      texto(p['produto']),
      '${texto(p['praca'])}, ${mesAno(p['data'])}',
      reais(p['valor']),
      'por ${texto(p['unidade'])}',
      grupo: texto(p['grupo']),
    ),
];

/// O que a linha de preço sozinha faria entender errado.
String notasPreco(Map<String, dynamic> d) {
  final sem = lista(d['sem_preco']);
  return [
    for (final p in lista(d['precos']).map(mapa))
      if (texto(p['aviso']).isNotEmpty)
        '${texto(p['produto'])}: ${texto(p['aviso'])}',
    if (sem.isNotEmpty)
      '${sem.join(', ')}: a CONAB não publica preço ao produtor no Tocantins.',
  ].join('\n');
}

List<LinhaConab> custosConab(Map<String, dynamic> d) => [
  for (final c in lista(d['custos']).map(mapa))
    LinhaConab(
      [
        texto(c['produto']),
        texto(c['safra']),
      ].where((s) => s.isNotEmpty).join(', '),
      '${texto(c['praca'])}, ${mesAno(c['data'])}. '
          '${reais(c['operacional_ha'])} por hectare',
      reais(c['operacional_unidade']),
      'por ${texto(c['unidade'])}',
      grupo: texto(c['grupo']),
    ),
];

/// 5946.6 mil t vira `5.946,6`.
String _mil(Object? v) {
  final p = dec(v, 1).split(',');
  return p.length < 2
      ? p.first
      : '${inteiro(int.parse(p[0]))}${p[1] == '0' ? '' : ',${p[1]}'}';
}

List<LinhaConab> safrasConab(Map<String, dynamic> d) => [
  for (final s in lista(d['safras']).map(mapa))
    LinhaConab(
      texto(s['produto']),
      [
        '${_mil(s['area_mil_ha'])} mil hectares',
        if (numero(s['producao_anterior_mil_t']) != null)
          '${texto(s['safra_anterior'])}: '
              '${_mil(s['producao_anterior_mil_t'])}\u00a0mil\u00a0t',
      ].join('. '),
      '${_mil(s['producao_mil_t'])}\u00a0mil\u00a0t',
      '${inteiro((numero(s['produtividade_kg_ha']) ?? 0).round())} kg por ha',
      grupo: texto(s['grupo']),
    ),
];

String tituloSafra(Map<String, dynamic> d) {
  final s = mapa(lista(d['safras']).firstOrNull);
  return 'Safra do Tocantins, ${texto(s['safra'])} '
      '(${texto(s['levantamento'])}, previsão)';
}

/// Linha única de fontes, com a data-base de cada série.
String fontesConab(Map<String, dynamic> d) {
  final f = {for (final x in lista(d['fontes']).map(mapa)) texto(x['id']): x};
  final preco = f['precos_regiao'] ?? f['precos_uf'];
  final conferido = [
    for (final x in f.values) texto(x['verificado_em']).split('T').first,
  ]..sort();
  final dia = conferido.isEmpty ? <String>[] : conferido.first.split('-');
  final ate = [
    if (preco != null) 'preços até ${mesAno(preco['data_base'])}',
    if (f['custos'] case final c?) 'custos até ${mesAno(c['data_base'])}',
    if (f['safras'] case final s?) 'safra ${texto(s['data_base'])}',
  ].join(', ');
  return [
    '${texto(d['credito'])}.',
    if (ate.isNotEmpty) '${ate[0].toUpperCase()}${ate.substring(1)}.',
    if (dia.length == 3) 'Conferido em ${dia[2]}/${dia[1]}/${dia[0]}.',
    if (d['vencida'] == true)
      'A última conferência passou do prazo: pode haver dado mais novo.',
    if (texto(d['aviso']) case final a when a.isNotEmpty) a,
  ].join(' ');
}

/// Sugestão por quilo para os campos do simulador, com a origem por extenso.
String origemSugestao(Map<String, dynamic> p) =>
    '${texto(p['produto'])}, ${texto(p['praca'])}, ${mesAno(p['data'])}'
    '${texto(p['unidade']) == 'quilo' ? '' : ', ${reais(p['valor'])} por ${texto(p['unidade'])}'}';

/// Valor no formato em que a pessoa digita: `2,11`.
String valorDigitado(Object? v) => dec(v, 2);
