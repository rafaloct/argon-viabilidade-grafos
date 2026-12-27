/// O que a pessoa está vendo no Radar, escrito no endereço da página para o
/// link poder ser guardado ou enviado. Favoritos nunca entram aqui.
library;

import 'recorte.dart';

/// Camadas do mapa, na ordem dos botões.
const camadasMapa = {
  'investimento': 'Investimento',
  'oportunidades': 'Oportunidades',
  'regioes': 'Regiões',
  'pndr': 'PNDR',
  'fno': 'Prioridade FNO',
};

const ordensLista = {
  'nome': 'Nome do município',
  'valor': 'Maior valor em emendas',
  'quantidade': 'Mais emendas',
};

/// O que o painel lista, na ordem das abas.
const listasRadar = {
  'procurar': 'Procurar',
  'emendas': 'Emendas',
  'impedidas': 'Impedidas',
  'diario': 'Diário',
  'municipios': 'Municípios',
  'autores': 'Autores',
};

class VisaoRadar {
  const VisaoRadar({
    this.lista = 'procurar',
    this.tabela = false,
    this.regiao = '',
    this.vocacao = '',
    this.categoria = '',
    this.busca = '',
    this.orgao = '',
    this.quem = '',
    this.prazo = '',
    this.valor = '',
    this.situacao = '',
    this.autor = '',
    this.camada = '',
    this.medida = 'valor',
    this.ordem = 'nome',
    this.municipio = '',
    this.oportunidade = '',
    this.fontes = false,
  });

  /// Endereço adulterado ou antigo cai no padrão, sem quebrar a tela.
  factory VisaoRadar.doEndereco(Map<String, String> q) {
    String ler(String k) {
      final v = (q[k] ?? '').trim();
      return v.length > 200 ? '' : v;
    }

    String entre(String k, Iterable<String> aceitos) =>
        aceitos.contains(ler(k)) ? ler(k) : aceitos.first;
    return VisaoRadar(
      lista: entre('lista', listasRadar.keys),
      tabela: ler('ver') == 'tabela',
      regiao: ler('regiao'),
      vocacao: ler('vocacao'),
      categoria: ler('categoria'),
      busca: ler('busca'),
      orgao: ler('orgao'),
      quem: entre('quem', quemRadar.keys),
      prazo: entre('prazo', prazosRadar.keys),
      valor: entre('valor', valoresRadar.keys),
      situacao: situacoesLista.containsKey(entre('lista', listasRadar.keys))
          ? ''
          : entre('situacao', ['', ...situacoesLista.keys]),
      autor: ler('autor'),
      camada: RegExp(r'^fonte-[a-z]{1,20}$').hasMatch(ler('mapa'))
          ? ler('mapa')
          : entre('mapa', ['', ...camadasMapa.keys]),
      medida: entre('medida', const ['valor', 'quantidade']),
      ordem: entre('ordem', ordensLista.keys),
      municipio: ler('municipio'),
      oportunidade: ler('oportunidade'),
      fontes: ler('ver') == 'fontes',
    );
  }

  final String lista;

  /// Tabela larga no lugar do mapa.
  final bool tabela;
  final String regiao;
  final String vocacao;
  final String categoria;
  final String busca;
  final String orgao;
  final String quem;
  final String prazo;
  final String valor;

  /// Só em municípios e autores: nas outras listas, a lista é a situação.
  final String situacao;
  final String autor;

  /// Vazia segue a pergunta da tela.
  /// “fonte-ibama” pinta o mapa com uma fonte oficial ligada.
  final String camada;
  final String medida;
  final String ordem;
  final String municipio;
  final String oportunidade;

  /// De onde vêm os dados.
  final bool fontes;

  String get fonteDoMapa =>
      camada.startsWith('fonte-') ? camada.substring(6) : '';

  /// Só o que difere do padrão, para o link ficar curto.
  Map<String, String> get endereco {
    const p = VisaoRadar();
    return {
      'aba': 'municipios',
      for (final (k, v, padrao) in [
        ('lista', lista, p.lista),
        (
          'ver',
          fontes
              ? 'fontes'
              : tabela
              ? 'tabela'
              : '',
          '',
        ),
        ('regiao', regiao, p.regiao),
        ('vocacao', vocacao, p.vocacao),
        ('categoria', categoria, p.categoria),
        ('busca', busca, p.busca),
        ('orgao', orgao, p.orgao),
        ('quem', quem, p.quem),
        ('prazo', prazo, p.prazo),
        ('valor', valor, p.valor),
        ('situacao', situacao, p.situacao),
        ('autor', autor, p.autor),
        ('mapa', camada, p.camada),
        ('medida', medida, p.medida),
        ('ordem', ordem, p.ordem),
        ('municipio', municipio, p.municipio),
        ('oportunidade', oportunidade, p.oportunidade),
      ])
        if (v != padrao) k: v,
    };
  }

  /// Filtros que o servidor aplica por lugar.
  bool get filtraLugar => [regiao, vocacao, busca].any((v) => v != '');

  /// Filtros que tiram municípios da lista quando nada os alcança.
  bool get estreita =>
      [categoria, orgao, quem, prazo, valor, situacao].any((v) => v != '');

  bool get filtrada => filtraLugar || estreita;

  String get situacaoAtiva =>
      situacoesLista.containsKey(lista) ? lista : situacao;

  /// O mapa responde à pergunta: emenda mostra dinheiro; linha, programa e
  /// Diário mostram onde valem.
  /// Vale também enquanto a camada da fonte não chega.
  String get camadaMapa => camada.isNotEmpty && fonteDoMapa.isEmpty
      ? camada
      : const {'procurar', 'diario'}.contains(situacaoAtiva)
      ? 'alcance'
      : 'investimento';

  /// Valor ou quantidade escolhidos numa lista que não tem emenda. Contar só a
  /// lista deixaria o mapa todo sem cor.
  bool get emendasDaBase =>
      camadaMapa == 'investimento' &&
      const {'procurar', 'diario'}.contains(situacaoAtiva);

  bool get aberta =>
      fontes ||
      municipio.isNotEmpty ||
      oportunidade.isNotEmpty ||
      autor.isNotEmpty;

  VisaoRadar com({
    String? lista,
    bool? tabela,
    String? regiao,
    String? vocacao,
    String? categoria,
    String? busca,
    String? orgao,
    String? quem,
    String? prazo,
    String? valor,
    String? situacao,
    String? autor,
    String? camada,
    String? medida,
    String? ordem,
    String? municipio,
    String? oportunidade,
    bool? fontes,
  }) => VisaoRadar(
    lista: lista ?? this.lista,
    tabela: tabela ?? this.tabela,
    regiao: regiao ?? this.regiao,
    vocacao: vocacao ?? this.vocacao,
    categoria: categoria ?? this.categoria,
    busca: busca ?? this.busca,
    orgao: orgao ?? this.orgao,
    quem: quem ?? this.quem,
    prazo: prazo ?? this.prazo,
    valor: valor ?? this.valor,
    situacao: situacoesLista.containsKey(lista ?? this.lista)
        ? ''
        : situacao ?? this.situacao,
    autor: autor ?? this.autor,
    camada: camada ?? this.camada,
    medida: medida ?? this.medida,
    ordem: ordem ?? this.ordem,
    municipio: municipio ?? this.municipio,
    oportunidade: oportunidade ?? this.oportunidade,
    fontes: fontes ?? this.fontes,
  );

  VisaoRadar semFiltros() => VisaoRadar(
    lista: lista,
    tabela: tabela,
    camada: camada,
    medida: medida,
    ordem: ordem,
  );

  /// A lista de onde a ficha foi aberta.
  VisaoRadar fechada() =>
      com(municipio: '', oportunidade: '', autor: '', fontes: false);
}
