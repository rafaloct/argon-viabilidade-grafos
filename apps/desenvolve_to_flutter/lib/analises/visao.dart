/// O que a pessoa está vendo no Radar, escrito no endereço da página para o
/// link poder ser guardado ou enviado. Favoritos nunca entram aqui.
library;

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

class VisaoRadar {
  const VisaoRadar({
    this.regiao = '',
    this.vocacao = '',
    this.categoria = '',
    this.busca = '',
    this.orgao = '',
    this.autor = '',
    this.camada = 'investimento',
    this.medida = 'valor',
    this.ordem = 'nome',
    this.municipio = '',
    this.oportunidade = '',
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
      regiao: ler('regiao'),
      vocacao: ler('vocacao'),
      categoria: ler('categoria'),
      busca: ler('busca'),
      orgao: ler('orgao'),
      autor: ler('autor'),
      camada: entre('mapa', camadasMapa.keys),
      medida: entre('medida', const ['valor', 'quantidade']),
      ordem: entre('ordem', ordensLista.keys),
      municipio: ler('municipio'),
      oportunidade: ler('oportunidade'),
    );
  }

  final String regiao;
  final String vocacao;
  final String categoria;
  final String busca;
  final String orgao;
  final String autor;
  final String camada;
  final String medida;
  final String ordem;
  final String municipio;
  final String oportunidade;

  /// Só o que difere do padrão, para o link ficar curto.
  Map<String, String> get endereco {
    const p = VisaoRadar();
    return {
      'aba': 'municipios',
      for (final (k, v, padrao) in [
        ('regiao', regiao, p.regiao),
        ('vocacao', vocacao, p.vocacao),
        ('categoria', categoria, p.categoria),
        ('busca', busca, p.busca),
        ('orgao', orgao, p.orgao),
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

  bool get filtrada =>
      [regiao, vocacao, categoria, busca, orgao, autor].any((v) => v != '');

  bool get aberta => municipio.isNotEmpty || oportunidade.isNotEmpty;

  VisaoRadar com({
    String? regiao,
    String? vocacao,
    String? categoria,
    String? busca,
    String? orgao,
    String? autor,
    String? camada,
    String? medida,
    String? ordem,
    String? municipio,
    String? oportunidade,
  }) => VisaoRadar(
    regiao: regiao ?? this.regiao,
    vocacao: vocacao ?? this.vocacao,
    categoria: categoria ?? this.categoria,
    busca: busca ?? this.busca,
    orgao: orgao ?? this.orgao,
    autor: autor ?? this.autor,
    camada: camada ?? this.camada,
    medida: medida ?? this.medida,
    ordem: ordem ?? this.ordem,
    municipio: municipio ?? this.municipio,
    oportunidade: oportunidade ?? this.oportunidade,
  );

  VisaoRadar semFiltros() =>
      VisaoRadar(camada: camada, medida: medida, ordem: ordem);
}
