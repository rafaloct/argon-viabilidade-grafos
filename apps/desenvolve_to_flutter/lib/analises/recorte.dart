/// A pergunta da tela: quem, prazo, valor e situação. Lista, mapa, manchete e
/// folha impressa saem daqui, para o mesmo recorte nunca ter dois números.
library;

import 'busca.dart';
import 'formato.dart';
import 'investimento.dart';
import 'radar.dart';
import 'territorio.dart';
import 'visao.dart';

/// As listas que são uma situação; as outras duas agrupam por lugar e autor.
const situacoesLista = {
  'procurar': SituacaoRadar.procurar,
  'emendas': SituacaoRadar.destinada,
  'impedidas': SituacaoRadar.impedida,
  'diario': SituacaoRadar.diario,
};

/// A quem a fonte diz que o recurso serve. Uma linha pode servir a mais de um.
const quemRadar = {
  '': 'Todos',
  'prefeitura': 'Prefeituras',
  'produtor': 'Produtores',
  'empresa': 'Empresas',
  'associacao': 'Associações',
  'pesquisa': 'Pesquisa',
  'estado': 'Estado',
  'indicado': 'Já indicado',
  'outros': 'Outros',
  'naodiz': 'Fonte não diz',
};

const prazosRadar = {
  '': 'Todos',
  '7': 'Até 7 dias',
  '30': 'Até 30 dias',
  '60': 'Até 60 dias',
  'vencido': 'Já passou',
  'semdia': 'Sem dia final',
};

/// As mesmas faixas da legenda do mapa.
const valoresRadar = {
  '': 'Todos',
  'ate500mil': 'Até 500 mil',
  'ate1mi': '500 mil a 1 mi',
  'ate5mi': '1 a 5 milhões',
  'mais5mi': 'Mais de 5 mi',
  'semvalor': 'Sem valor',
};

/// Grupos de público lidos do texto da fonte. Sem texto, não se supõe nada.
Set<String> quemServe(Map<String, dynamic> o) {
  if (destinoOportunidade(o).isNotEmpty ||
      const {
        SituacaoRadar.destinada,
        SituacaoRadar.impedida,
      }.contains(situacaoRadar(o))) {
    return const {'indicado'};
  }
  var t = semAcento(mapa(o['detalhes'])['publico_alvo']);
  if (t.isEmpty) return const {'naodiz'};
  final publicas = t.contains('empresas publicas');
  t = t.replaceAll('empresas publicas', '');
  bool tem(String r) => RegExp(r).hasMatch(t);
  final r = {
    if (tem('prefeitura|orgaos municipais|entes publicos')) 'prefeitura',
    if (tem('produtor|agricult|aquicult|assentad|agropecuar')) 'produtor',
    if (tem('empresa|pessoas juridicas|industrias|startup|empreendedor'))
      'empresa',
    if (tem('cooperativa|associac|sociedade civil')) 'associacao',
    if (tem(r'pesquisador|\bicts?\b')) 'pesquisa',
    if (publicas || tem('governo do estado|orgaos estaduais|entes publicos'))
      'estado',
  };
  return r.isEmpty ? const {'outros'} : r;
}

/// O dia da última leitura, que é de onde se contam os prazos.
DateTime? diaBase(DateTime? d) =>
    d == null ? null : DateTime.utc(d.year, d.month, d.day);

bool _noPrazo(Map<String, dynamic> o, String prazo, DateTime? hoje) {
  if (prazo.isEmpty) return true;
  final fim = diaFinal(o);
  if (prazo == 'semdia') return fim == null;
  if (fim == null || hoje == null) return false;
  final dias = fim.difference(hoje).inDays;
  return prazo == 'vencido' ? dias < 0 : dias >= 0 && dias <= int.parse(prazo);
}

bool _noValor(Map<String, dynamic> o, String faixa) {
  if (faixa.isEmpty) return true;
  final v = numero(o['valor_global']) ?? 0;
  return faixa ==
      (v <= 0
          ? 'semvalor'
          : v <= 5e5
          ? 'ate500mil'
          : v <= 1e6
          ? 'ate1mi'
          : v <= 5e6
          ? 'ate5mi'
          : 'mais5mi');
}

/// Filtros que valem para qualquer situação. Região, vocação, categoria e
/// busca já vêm filtradas pelo servidor.
bool passaNoFiltro(Map<String, dynamic> o, VisaoRadar v, DateTime? hoje) =>
    (v.orgao.isEmpty || orgaoOportunidade(o) == v.orgao) &&
    (v.quem.isEmpty || quemServe(o).contains(v.quem)) &&
    _noPrazo(o, v.prazo, hoje) &&
    _noValor(o, v.valor);

class Recorte {
  Recorte(
    this.visao,
    this.munsLidos,
    this.lidas,
    this.dataBase, {
    required this.totalBase,
  }) : opps = [
         for (final o in lidas)
           if (passaNoFiltro(o, visao, diaBase(dataBase))) o,
       ] {
    grupos = agruparRadar(opps);
    final s = situacoesLista[visao.situacaoAtiva];
    pergunta = s == null ? opps : grupos[s]!;
    contagem = contagemPorMunicipio(pergunta);
    inv = Investimento(pergunta);
    final todos = pergunta.any(estadual);
    muns = [
      for (final m in munsLidos)
        if (!visao.estreita || todos || contagem.containsKey(_k(m))) m,
    ];
    nomes = {for (final m in muns) _k(m)};
    autores = _porAutor();
  }

  static String _k(Map<String, dynamic> m) => semAcento(m['nome']);

  final VisaoRadar visao;

  /// O que o servidor devolveu, antes de quem, prazo e valor.
  final List<Map<String, dynamic>> munsLidos;
  final List<Map<String, dynamic>> lidas;
  final DateTime? dataBase;

  /// Quantos registros a base inteira tem.
  final int totalBase;

  final List<Map<String, dynamic>> opps;
  late final Map<SituacaoRadar, List<Map<String, dynamic>>> grupos;

  /// Os registros que respondem à pergunta, já na situação escolhida.
  late final List<Map<String, dynamic>> pergunta;
  late final List<Map<String, dynamic>> muns;
  late final Set<String> nomes;
  late final Map<String, int> contagem;

  /// O que pinta o mapa: só as emendas da pergunta.
  late final Investimento inv;
  late final List<AutorRecorte> autores;

  List<AutorRecorte> _porAutor() {
    final por = <String, AutorRecorte>{};
    for (final p in inv.pares) {
      if (nomes.contains(semAcento(p.municipio))) {
        por
            .putIfAbsent(semAcento(p.autor), () => AutorRecorte(p.autor))
            .pares
            .add(p);
      }
    }
    return por.values.toList()..sort((a, b) => b.valor.compareTo(a.valor));
  }

  int get n => switch (visao.lista) {
    'municipios' => muns.length,
    'autores' => autores.length,
    _ => pergunta.length,
  };

  /// O que a pessoa vai achar ao trocar só a lista.
  late final Map<String, int> contas = {
    for (final k in listasRadar.keys)
      k: k == visao.lista
          ? n
          : situacoesLista[k] != null
          ? grupos[situacoesLista[k]]!.length
          : Recorte(
              visao.com(lista: k),
              munsLidos,
              lidas,
              dataBase,
              totalBase: totalBase,
            ).n,
  };

  /// Soma do que a fonte informa. Em linhas e programas não se soma: o valor é
  /// o tamanho do programa, às vezes do país todo.
  double get valor => visao.lista == 'municipios' || visao.lista == 'autores'
      ? autores.fold(0, (t, a) => t + a.valor)
      : const {'emendas', 'impedidas'}.contains(visao.lista)
      ? pergunta.fold(0, (t, o) => t + (numero(o['valor_global']) ?? 0))
      : 0;

  int get emendasNoMapa => autores.fold(0, (t, a) => t + a.quantidade);

  int get municipiosComEmenda => {
    for (final a in autores)
      for (final p in a.pares) semAcento(p.municipio),
  }.length;

  /// Quantos registros sobrariam trocando só um filtro.
  int contaCom(VisaoRadar v) {
    final hoje = diaBase(dataBase);
    final s = situacoesLista[v.situacaoAtiva];
    return lidas
        .where(
          (o) =>
              passaNoFiltro(o, v, hoje) && (s == null || situacaoRadar(o) == s),
        )
        .length;
  }

  /// Municípios citados pela pergunta; nulo quando ela vale no estado todo.
  Set<String>? get alcance {
    if (pergunta.any(estadual)) return visao.filtraLugar ? nomes : null;
    return visao.filtrada || visao.situacaoAtiva == 'impedidas'
        ? contagem.keys.toSet()
        : null;
  }
}

/// Um autor com a soma do que ele indicou, pela mesma conta do mapa.
class AutorRecorte {
  AutorRecorte(this.nome);

  final String nome;
  final pares = <ParInvestimento>[];

  double get valor => pares.fold(0, (t, p) => t + p.valor);
  int get quantidade => pares.fold(0, (t, p) => t + p.quantidade);
}

/// O título da tela, escrito a partir dos filtros.
String manchete(
  Recorte r, {
  Map<String, String> vocacoes = const {},
  Map<String, String> categorias = const {},
}) {
  final v = r.visao;
  final n = r.n;
  final (um, varios) = switch (v.lista) {
    // Com público escolhido, "para procurar para prefeituras" tropeça.
    'procurar' when v.quem.isEmpty => (
      'linha ou programa para procurar',
      'linhas e programas para procurar',
    ),
    'procurar' => ('linha ou programa', 'linhas e programas'),
    'emendas' => (
      'emenda com destino definido',
      'emendas com destino definido',
    ),
    'impedidas' => ('emenda impedida', 'emendas impedidas'),
    'diario' => (
      'publicação do Diário Oficial',
      'publicações do Diário Oficial',
    ),
    'municipios' => ('município', 'municípios'),
    _ => ('autor de emenda', 'autores de emenda'),
  };
  final partes = [
    if (!situacoesLista.containsKey(v.lista))
      switch (v.situacao) {
        'procurar' => 'com linha ou programa para procurar',
        'emendas' => 'com emenda de destino definido',
        'impedidas' => 'com emenda impedida',
        'diario' => 'em publicação do Diário Oficial',
        _ => '',
      },
    switch (v.quem) {
      'prefeitura' => 'para prefeituras',
      'produtor' => 'para produtores rurais',
      'empresa' => 'para empresas',
      'associacao' => 'para cooperativas e associações',
      'pesquisa' => 'para pesquisa',
      'estado' => 'para órgãos e empresas do estado',
      'indicado' => 'só para quem já foi indicado',
      'outros' => 'para outros públicos',
      'naodiz' => 'sem dizer quem pode',
      _ => '',
    },
    switch (v.prazo) {
      'vencido' => 'com prazo que já passou',
      'semdia' => 'sem dia final',
      '' => '',
      final d => 'com prazo em até $d dias',
    },
    switch (v.valor) {
      'ate500mil' => 'de até R\$\u00a0500 mil',
      'ate1mi' => 'de R\$\u00a0500 mil a R\$\u00a01 milhão',
      'ate5mi' => 'de R\$\u00a01 milhão a R\$\u00a05 milhões',
      'mais5mi' => 'de mais de R\$\u00a05 milhões',
      'semvalor' => 'sem valor informado',
      _ => '',
    },
    if (v.regiao.isNotEmpty) 'na região ${v.regiao}',
    if (v.vocacao.isNotEmpty) 'com vocação ${vocacoes[v.vocacao] ?? v.vocacao}',
    if (v.categoria.isNotEmpty)
      'na categoria ${categorias[v.categoria] ?? v.categoria}',
    if (v.orgao.isNotEmpty) 'do órgão ${v.orgao}',
    if (v.busca.isNotEmpty) 'com “${v.busca}”',
  ].where((s) => s.isNotEmpty);
  final feminino = const {'emendas', 'impedidas', 'diario', 'procurar'};
  return [
    if (n == 0)
      feminino.contains(v.lista) ? 'Nenhuma' : 'Nenhum'
    else
      inteiro(n),
    n > 1 ? varios : um,
    ...partes,
  ].join(' ');
}

/// De que parte da base é o número, e de quando.
String escopo(Recorte r) => [
  // Em autores, só entram as emendas com autor e um município.
  '${inteiro(r.visao.lista == 'autores' ? r.emendasNoMapa : r.pergunta.length)} '
      'de ${inteiro(r.totalBase)} registros da base',
  if (r.dataBase case final d?)
    'lidos em ${dataHora(d)}'
  else
    'data da leitura não informada',
].join(', ');
