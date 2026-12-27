/// Regras de leitura do Radar de Oportunidades: situação, números do topo,
/// prazo contado da data-base e siglas. Só organiza o que o servidor manda.
library;

import 'formato.dart';
import 'leitura.dart';
import 'territorio.dart';

/// Cada oportunidade fica em um só grupo, e a soma dos grupos é o total.
enum SituacaoRadar {
  procurar(
    'Você pode procurar',
    'Linhas, programas e incentivos. Confira na fonte se ainda recebem pedidos.',
  ),
  destinada(
    'Já têm destino definido',
    'Emendas e transferências já indicadas para um lugar. Servem para acompanhar.',
  ),
  impedida('Impedidas', 'Não podem seguir pelo motivo mostrado em cada uma.'),
  diario(
    'Publicações do Diário Oficial',
    'Leitura de apoio. Não são inscrições abertas.',
  );

  const SituacaoRadar(this.nome, this.apoio);

  final String nome;
  final String apoio;
}

SituacaoRadar situacaoRadar(Map<String, dynamic> o) {
  final c = semAcento(o['categoria']);
  if (c.contains('publicacao oficial') || c.contains('ato oficial')) {
    return SituacaoRadar.diario;
  }
  if (tomSituacao(o['status']) == Tom.ruim) return SituacaoRadar.impedida;
  // Emenda lida das fontes do governo já saiu com destino, mesmo sem o nome.
  final jaIndicada =
      destinoOportunidade(o).isNotEmpty ||
      (c.contains('emenda') || c.contains('transferencia especial')) &&
          o['cobertura'] == 'live';
  return jaIndicada ? SituacaoRadar.destinada : SituacaoRadar.procurar;
}

/// Quem a fonte já indicou para receber o recurso; vazio se ninguém.
String destinoOportunidade(Map<String, dynamic> o) {
  final d = mapa(o['detalhes']);
  return texto(d['beneficiario'], texto(d['localidade_gasto']));
}

Map<SituacaoRadar, List<Map<String, dynamic>>> agruparRadar(
  List<Map<String, dynamic>> opps,
) {
  final r = {for (final s in SituacaoRadar.values) s: <Map<String, dynamic>>[]};
  for (final o in opps) {
    r[situacaoRadar(o)]!.add(o);
  }
  // Primeiro o que tem dia final, do mais próximo ao mais distante; depois as
  // que já dizem quem pode. No resto, vale a ordem do servidor.
  final p = r[SituacaoRadar.procurar]!;
  final comDia = [
    for (final o in p)
      if (diaFinal(o) case final d?) (d, o),
  ]..sort((a, b) => a.$1.compareTo(b.$1));
  r[SituacaoRadar.procurar] = [
    for (final (_, o) in comDia) o,
    ...p.where((o) => diaFinal(o) == null && _publico(o).isNotEmpty),
    ...p.where((o) => diaFinal(o) == null && _publico(o).isEmpty),
  ];
  return r;
}

String _publico(Map<String, dynamic> o) =>
    texto(mapa(o['detalhes'])['publico_alvo']);

String quemPode(Map<String, dynamic> o) {
  if (situacaoRadar(o) == SituacaoRadar.diario) {
    return 'Não recebe inscrição: é uma publicação para consulta';
  }
  final destino = destinoOportunidade(o);
  if (destino.isEmpty && situacaoRadar(o) == SituacaoRadar.destinada) {
    return 'Só quem já foi indicado na fonte';
  }
  if (destino.isNotEmpty) return 'Só quem já foi indicado: $destino';
  final status = texto(o['status']);
  return texto(
    _publico(o),
    'O Radar não tem essa informação. '
    '${status.isEmpty ? 'Confira na fonte.' : 'Situação na fonte: $status.'}',
  );
}

/// De onde é o valor escrito à mão, segundo o servidor. Vazio na leitura
/// automática, em que o valor é o da própria linha.
({bool aConfirmar, String abrangencia, String aviso}) alcanceValor(
  Map<String, dynamic> o,
) {
  final a = mapa(o['valor_alcance']);
  return (
    aConfirmar: a['confirmado'] == false,
    abrangencia: texto(a['abrangencia']),
    aviso: texto(a['aviso']),
  );
}

/// Situação em linguagem simples; o texto da fonte continua nos detalhes.
(String, Tom) seloSituacao(Map<String, dynamic> o) {
  final tom = tomSituacao(o['status']);
  return switch (situacaoRadar(o)) {
    SituacaoRadar.impedida => ('Impedida', Tom.ruim),
    SituacaoRadar.destinada => ('Já tem destino', Tom.neutro),
    SituacaoRadar.diario => ('Só para consulta', Tom.neutro),
    SituacaoRadar.procurar => switch (tom) {
      Tom.bom => ('Aberta ou vigente', Tom.bom),
      Tom.atencao => ('Falta confirmar na fonte', Tom.atencao),
      _ => (texto(o['status'], 'Situação não informada'), Tom.neutro),
    },
  };
}

/// Título que se lê. A fonte manda "202241860014-Fulana" em parte das emendas:
/// ali o destino diz mais, e o número continua nos detalhes.
String tituloClaro(Map<String, dynamic> o) {
  final t = texto(o['titulo']);
  final destino = destinoCurto(o);
  return RegExp(r'^\d{6,}').hasMatch(t) && destino.isNotEmpty
      ? 'Emenda para $destino'
      : t;
}

/// Município de destino como a base o escreve; sem ele, o texto da fonte.
String destinoCurto(Map<String, dynamic> o) {
  final m = lista(o['municipios_elegiveis']);
  return m.length == 1 && !estadual(o)
      ? texto(m.first)
      : destinoOportunidade(o);
}

String motivoImpedimento(Map<String, dynamic> o) => texto(
  mapa(o['detalhes'])['motivo_impedimento'],
  'a fonte não informa o motivo',
);

final _dataNoTexto = RegExp(
  r'(?<!\d)(?:(\d{4})-(\d{2})-(\d{2})|(\d{2})/(\d{2})/(\d{4}))(?!\d)',
);

/// Dia final do prazo, só quando a fonte traz a data completa. "Exercício
/// 2026" ou "contínuo" não viram data: seria inventar um vencimento.
DateTime? diaFinal(Map<String, dynamic> o) {
  DateTime? ultimo;
  for (final m in _dataNoTexto.allMatches(texto(o['prazo_submissao']))) {
    final (a, me, d) = m[1] != null
        ? (int.parse(m[1]!), int.parse(m[2]!), int.parse(m[3]!))
        : (int.parse(m[6]!), int.parse(m[5]!), int.parse(m[4]!));
    final dia = DateTime.utc(a, me, d);
    if (dia.month != me || dia.day != d) continue;
    if (ultimo == null || dia.isAfter(ultimo)) ultimo = dia;
  }
  return ultimo;
}

String prazoOportunidade(Map<String, dynamic> o) {
  final p = texto(o['prazo_submissao']);
  if (p.isEmpty || semAcento(p).contains('verificar na fonte')) {
    return 'Não informado. Confira na fonte.';
  }
  final ano = RegExp(r'^Exercício (\d{4})$').firstMatch(p);
  return ano == null ? p : 'Sem dia final (orçamento de ${ano[1]})';
}

/// Endereço do site oficial, para a pessoa saber aonde o botão leva.
String siteOficial(Map<String, dynamic> o) {
  final host =
      Uri.tryParse(texto(o['link_oficial'], texto(o['url_oficial'])))?.host ??
      '';
  return host.replaceFirst(RegExp(r'^www\.'), '');
}

enum FaixaPrazo {
  ate7('Até 7 dias'),
  ate30('De 8 a 30 dias'),
  ate60('De 31 a 60 dias'),
  depois('Mais de 60 dias'),
  vencido('Já passou do dia final'),
  semDia('Sem dia final na fonte');

  const FaixaPrazo(this.nome);

  final String nome;
}

/// Os números do topo, sempre da base inteira (sem os filtros da tela).
class ResumoRadar {
  ResumoRadar(this.opps, Map<String, dynamic> feed)
    : grupos = agruparRadar(opps),
      dataBase = _dataBase(feed);

  final List<Map<String, dynamic>> opps;
  final Map<SituacaoRadar, List<Map<String, dynamic>>> grupos;

  /// Horário de Brasília da leitura mais antiga entre as fontes automáticas.
  final DateTime? dataBase;

  static DateTime? _dataBase(Map<String, dynamic> feed) {
    DateTime? r;
    for (final f in mapa(feed['fontes']).values.map(mapa)) {
      final lido = DateTime.tryParse(texto(f['atualizado_em']))?.toUtc();
      if (lido != null && (r == null || lido.isBefore(r))) r = lido;
    }
    return r?.subtract(const Duration(hours: 3));
  }

  int quantas(SituacaoRadar s) => grupos[s]!.length;

  int get total => opps.length;

  /// Publicações do Diário Oficial ficam fora: o valor citado nelas pode ser
  /// meta ou contrato, e não recurso disponível.
  Iterable<Map<String, dynamic>> get _semDiario =>
      opps.where((o) => situacaoRadar(o) != SituacaoRadar.diario);

  Iterable<double> get _valores => _semDiario
      .where((o) => !alcanceValor(o).aConfirmar)
      .map((o) => numero(o['valor_global']) ?? 0)
      .where((v) => v > 0);

  double get valorTotal => _valores.fold(0, (a, b) => a + b);

  int get comValor => _valores.length;

  /// Parte do valor que é do país ou da Região Norte, e não do Tocantins.
  double get valorNacional => _semDiario
      .where(
        (o) =>
            alcanceValor(o).abrangencia.isNotEmpty ||
            semAcento(o['categoria']).contains('plano safra'),
      )
      .fold(0, (a, o) => a + (numero(o['valor_global']) ?? 0));

  /// Só o que ainda pode ser procurado tem prazo que interessa.
  Iterable<DateTime> get _dias =>
      grupos[SituacaoRadar.procurar]!.map(diaFinal).nonNulls;

  int get comDiaFinal => _dias.length;

  /// Prazos contados da data-base, cada oportunidade em uma só faixa.
  /// `null` sem data-base; "sem dia final" nunca vira zero dias.
  List<(FaixaPrazo, List<Map<String, dynamic>>)>? get linhaDoTempo {
    final base = dataBase;
    if (base == null) return null;
    final hoje = DateTime.utc(base.year, base.month, base.day);
    final r = {for (final f in FaixaPrazo.values) f: <Map<String, dynamic>>[]};
    for (final o in grupos[SituacaoRadar.procurar]!) {
      final dias = diaFinal(o)?.difference(hoje).inDays;
      r[switch (dias) {
            null => FaixaPrazo.semDia,
            < 0 => FaixaPrazo.vencido,
            <= 7 => FaixaPrazo.ate7,
            <= 30 => FaixaPrazo.ate30,
            <= 60 => FaixaPrazo.ate60,
            _ => FaixaPrazo.depois,
          }]!
          .add(o);
    }
    for (final l in r.values) {
      l.sort((a, b) => (diaFinal(a) ?? hoje).compareTo(diaFinal(b) ?? hoje));
    }
    return [for (final e in r.entries) (e.key, e.value)];
  }

  /// Vencem entre a data-base e 30 dias depois, contando os dois extremos.
  /// `null` quando não dá para saber: zero aqui passaria falsa segurança.
  int? get vencemEm30Dias {
    final base = dataBase;
    if (base == null || comDiaFinal == 0) return null;
    final hoje = DateTime.utc(base.year, base.month, base.day);
    final limite = hoje.add(const Duration(days: 30));
    return _dias.where((d) => !d.isBefore(hoje) && !d.isAfter(limite)).length;
  }
}

String _dois(int n) => '$n'.padLeft(2, '0');

String diaMesAno(DateTime d) => '${_dois(d.day)}/${_dois(d.month)}/${d.year}';

String dataHora(DateTime d) =>
    '${diaMesAno(d)} às ${_dois(d.hour)}:${_dois(d.minute)}';

/// R$ 305,30 bilhões ou R$ 2 bilhões: o número do topo precisa caber no olho.
String valorCurto(double v) {
  final (div, nome) = v >= 1e9
      ? (1e9, 'bilhões')
      : v >= 1e6
      ? (1e6, 'milhões')
      : (1.0, '');
  // Espaço que não quebra linha, para o número não se separar do R$.
  final n = dec(v / div).replaceFirst(',00', '');
  return nome.isEmpty
      ? brl(v).replaceFirst(' ', '\u00a0')
      : 'R\$\u00a0$n $nome';
}

/// Siglas que aparecem no Radar, em português comum.
const glossarioRadar = {
  'BASA': 'Banco da Amazônia, que opera o FNO.',
  'BNDES': 'Banco Nacional de Desenvolvimento Econômico e Social.',
  'CAF': 'Cadastro Nacional da Agricultura Familiar.',
  'DOE': 'Diário Oficial do Estado do Tocantins, lido por este Radar.',
  'DOU': 'Diário Oficial da União. Este Radar ainda não lê o DOU.',
  'FAPT': 'Fundação de Amparo à Pesquisa do Tocantins.',
  'FAPTO': 'Fundação de Apoio Científico e Tecnológico do Tocantins.',
  'FDA': 'Fundo de Desenvolvimento da Amazônia.',
  'FINEP': 'Financiadora de Estudos e Projetos, que apoia inovação.',
  'FINISA': 'Financiamento da Caixa para infraestrutura e saneamento.',
  'FNO': 'Fundo Constitucional de Financiamento do Norte.',
  'ICMS': 'Imposto estadual sobre circulação de mercadorias e serviços.',
  'MAPA': 'Ministério da Agricultura e Pecuária.',
  'MDA': 'Ministério do Desenvolvimento Agrário e Agricultura Familiar.',
  'MIDR': 'Ministério da Integração e do Desenvolvimento Regional.',
  'PNDR':
      'Política Nacional de Desenvolvimento Regional, que classifica os '
      'municípios por renda e crescimento.',
  'SENAC': 'Serviço Nacional de Aprendizagem Comercial.',
  'SENAI': 'Serviço Nacional de Aprendizagem Industrial.',
  'SENAR': 'Serviço Nacional de Aprendizagem Rural.',
  'SUDAM': 'Superintendência do Desenvolvimento da Amazônia.',
};

/// Siglas do glossário citadas no texto, na ordem em que aparecem.
List<String> siglasEm(String s) => {
  for (final m in RegExp(r'[A-Z]{3,}').allMatches(s))
    if (glossarioRadar.containsKey(m[0])) m[0]!,
}.toList();
