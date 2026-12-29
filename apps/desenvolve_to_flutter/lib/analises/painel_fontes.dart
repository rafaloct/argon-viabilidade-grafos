/// Serviços e captação na página “De onde vêm os dados”: o que está no ar, a
/// última leitura válida de cada fonte, a próxima, a versão e o histórico.
/// Só repete o que o servidor mediu: sem medida, não há selo bom.
library;

import 'package:material_ui/material_ui.dart';

import '../cerrado.dart';
import 'blocos_view.dart';
import 'fontes.dart';
import 'formato.dart';
import 'leitura.dart';
import 'radar.dart';

const rotaPainelFontes = '/territorial/fontes/painel';

/// Do melhor para o pior: a linha com várias leituras mostra a pior.
enum EstadoLeitura {
  emDia('em_dia', 'Em dia', Tom.bom),
  semPedido('sem_pedido', 'Sem pedido ainda', Tom.neutro),
  desligada('desligada', 'Não ligada', Tom.neutro),
  desatualizada('desatualizada', 'Desatualizada', Tom.atencao),
  semLeitura('sem_leitura', 'Sem leitura', Tom.ruim),
  falhando('falhando', 'Falhando', Tom.ruim);

  const EstadoLeitura(this.codigo, this.nome, this.tom);

  final String codigo;
  final String nome;
  final Tom tom;

  /// Estado que o app não conhece nunca vira “em dia”.
  static EstadoLeitura de(Object? v) =>
      values.where((e) => e.codigo == v).firstOrNull ?? semLeitura;
}

(String, Tom) _seloServico(Map<String, dynamic> s) => switch (s['estado']) {
  'no_ar' => ('No ar', Tom.bom),
  'desligada' when s['id'] == 'banco' => ('Não ligado', Tom.neutro),
  'desligada' => ('Não ligada', Tom.neutro),
  'fora' => ('Fora do ar', Tom.ruim),
  _ => ('Sem medida', Tom.atencao),
};

String _quando(Object? iso) {
  final d = DateTime.tryParse(texto(iso))?.toUtc();
  return d == null ? '' : dataHora(d.subtract(const Duration(hours: 3)));
}

class LeituraFonte {
  LeituraFonte(this._d);

  final Map<String, dynamic> _d;

  String get nome => texto(_d['nome']);
  String get titulo => texto(_d['titulo']);
  EstadoLeitura get estado => EstadoLeitura.de(_d['estado']);

  static String _contagem(Object? n, Object? unidade) {
    final v = numero(n)?.toInt();
    return v == null ? '' : '${inteiro(v)} ${texto(unidade)}'.trim();
  }

  /// O que foi medido, com nome. Vazio não aparece.
  List<(String, String)> get linhas => [
    if (estado != EstadoLeitura.desligada) ...[
      (
        'Última leitura válida',
        texto(_quando(_d['lida_em']), 'sem hora registrada'),
      ),
      (
        'Próxima tentativa',
        [
          if (_quando(_d['proxima']) case final q when q.isNotEmpty)
            'A partir de $q.',
          texto(_d['proxima_texto']),
        ].where((s) => s.isNotEmpty).join(' '),
      ),
      ('Registros', _contagem(_d['registros'], _d['unidade'])),
      ('Data-base', texto(_d['base'])),
      ('Versão do conteúdo', texto(_d['versao'])),
      ('O que houve', texto(_d['erro'])),
    ],
    ('Observação', texto(_d['aviso'])),
  ].where((l) => l.$2.isNotEmpty).toList();

  /// Desligada desde sempre não tem o que provar: a linha já diz tudo.
  bool get temProva =>
      estado != EstadoLeitura.desligada || lista(_d['historico']).length > 1;

  List<String> get historico => [
    for (final e in lista(_d['historico']).map(mapa))
      [
        _quando(e['em']),
        EstadoLeitura.de(e['estado']).nome.toLowerCase(),
        if (e['registros'] != null) _contagem(e['registros'], _d['unidade']),
        if (texto(e['versao']).isNotEmpty) 'versão ${texto(e['versao'])}',
        texto(e['erro']),
      ].where((s) => s.isNotEmpty).join(' · '),
  ];
}

class PainelFontes {
  PainelFontes(this._d);

  final Map<String, dynamic> _d;

  late final fontes = [
    for (final f in lista(_d['fontes']).map(mapa)) LeituraFonte(f),
  ];

  List<Map<String, dynamic>> get servicos =>
      lista(_d['servicos']).map(mapa).toList();

  String get conferido => _quando(_d['conferido_em']);

  String get historicoDesde => _d['historico_guardado'] == true
      ? 'Histórico guardado desde ${_quando(_d['historico_desde'])}.'
      : 'O histórico recomeça a cada publicação neste servidor.';

  /// “8 em dia, 3 desatualizadas, 7 não ligadas”.
  String get resumo {
    const nomes = {
      'em_dia': ('em dia', 'em dia'),
      'desatualizada': ('desatualizada', 'desatualizadas'),
      'falhando': ('falhando', 'falhando'),
      'sem_leitura': ('sem leitura', 'sem leitura'),
      'sem_pedido': ('sem pedido ainda', 'sem pedido ainda'),
      'desligada': ('não ligada', 'não ligadas'),
    };
    final c = mapa(_d['contagem']);
    return [
      for (final MapEntry(:key, value: (um, varios)) in nomes.entries)
        if (numero(c[key])?.toInt() case final n? when n > 0)
          '$n ${n == 1 ? um : varios}',
    ].join(', ');
  }

  /// As leituras de uma linha da página, pelo nome e, se houver mais de uma
  /// com o mesmo nome, pelo título.
  List<LeituraFonte> de(Fonte f) {
    final dela = fontes.where((l) => l.nome == f.nome).toList();
    final exata = dela.where(
      (l) => l.titulo.isNotEmpty && f.mostra.startsWith(l.titulo),
    );
    return exata.isEmpty ? dela : exata.toList();
  }

  /// O que o servidor acompanha e a página ainda não lista.
  List<Fonte> faltam(List<Fonte> naPagina) => [
    for (final l in fontes)
      if (!naPagina.any(
        (f) =>
            f.nome == l.nome ||
            // “INPE”, não ligada, já responde por “INPE DETER”.
            (l.estado == EstadoLeitura.desligada &&
                l.nome.startsWith('${f.nome} ')),
      ))
        (
          nome: l.nome,
          mostra: l.titulo.isEmpty ? 'Na ficha do município.' : '${l.titulo}.',
          situacao: SituacaoFonte.semLeitura,
          datas: '',
        ),
  ];
}

EstadoLeitura piorDe(List<LeituraFonte> leituras) =>
    leituras.map((l) => l.estado).reduce((a, b) => a.index >= b.index ? a : b);

/// Pede o painel e entrega à página. Falha não esconde a lista de fontes.
class ComPainelFontes extends StatefulWidget {
  const ComPainelFontes({
    super.key,
    required this.ler,
    required this.esquecer,
    required this.construir,
  });

  final Future<Map<String, dynamic>> Function(String) ler;
  final void Function(String) esquecer;
  final Widget Function(PainelFontes?) construir;

  @override
  State<ComPainelFontes> createState() => _ComPainelFontesState();
}

class _ComPainelFontesState extends State<ComPainelFontes> {
  PainelFontes? _painel;
  var _falhou = false;
  var _lendo = false;

  @override
  void initState() {
    super.initState();
    _ler();
  }

  // Bloco, e não seta: `setState` recusa função que devolve Future.
  void _denovo() => setState(() {
    _ler();
  });

  /// A página mostra o estado de agora: a resposta nunca vem da memória.
  Future<void> _ler() async {
    _lendo = true;
    widget.esquecer(rotaPainelFontes);
    PainelFontes? novo;
    var falhou = false;
    try {
      final d = await widget.ler(rotaPainelFontes);
      if (d['ativa'] == true) novo = PainelFontes(d);
    } on Object {
      falhou = true;
    }
    if (!mounted) return;
    setState(() {
      _lendo = false;
      _falhou = falhou;
      // Depois de uma falha, o estado antigo não fica na tela como atual.
      _painel = novo;
    });
  }

  @override
  Widget build(BuildContext context) => Column(
    crossAxisAlignment: CrossAxisAlignment.stretch,
    children: [
      if (_painel case final p?) _Servicos(p, _lendo ? null : _denovo),
      if (_falhou)
        Padding(
          padding: const EdgeInsets.only(top: 8),
          child: Text(
            'A situação dos serviços não carregou agora.',
            style: sans(13, cor: Cerrado.textoSuave, altura: 1.5),
          ),
        ),
      widget.construir(_painel),
    ],
  );
}

class _Servicos extends StatelessWidget {
  const _Servicos(this.p, this.conferir);

  final PainelFontes p;
  final VoidCallback? conferir;

  @override
  Widget build(BuildContext context) => Container(
    margin: const EdgeInsets.only(top: 12, bottom: 4),
    padding: const EdgeInsets.fromLTRB(16, 14, 16, 6),
    decoration: const BoxDecoration(color: Cerrado.papel, borderRadius: Raio.m),
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Semantics(
          header: true,
          child: Text('Como está agora', style: titulo(17, altura: 1.35)),
        ),
        const SizedBox(height: 4),
        Text(
          'Fontes: ${p.resumo}.',
          style: sans(14, cor: Cerrado.texto, altura: 1.5),
        ),
        const SizedBox(height: 4),
        for (final s in p.servicos) _linha(s),
        Wrap(
          spacing: 12,
          crossAxisAlignment: WrapCrossAlignment.center,
          children: [
            Text('Conferido em ${p.conferido}.', style: rotulo()),
            TextButton(
              onPressed: conferir,
              style: focoVisivel(
                TextButton.styleFrom(
                  foregroundColor: Cerrado.vereda,
                  minimumSize: const Size(48, 48),
                ),
              ),
              child: Text(
                conferir == null ? 'Conferindo…' : 'Conferir de novo',
              ),
            ),
          ],
        ),
      ],
    ),
  );

  Widget _linha(Map<String, dynamic> s) {
    final (nome, tom) = _seloServico(s);
    final ms = numero(s['ms'])?.toInt();
    final desde = _quando(s['desde']);
    return MergeSemantics(
      child: Padding(
        padding: const EdgeInsets.symmetric(vertical: 8),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    texto(s['nome']),
                    style: sans(14, cor: Cerrado.texto, peso: FontWeight.w700),
                  ),
                  Text(
                    [
                      texto(s['detalhe']),
                      if (ms != null) 'Resposta em ${inteiro(ms)} ms.',
                      if (desde.isNotEmpty) 'No ar desde $desde.',
                    ].join(' '),
                    style: sans(13, cor: Cerrado.textoSuave, altura: 1.5),
                  ),
                ],
              ),
            ),
            const SizedBox(width: 12),
            Selo(nome, tom),
          ],
        ),
      ),
    );
  }
}

/// A prova de cada leitura, fechada até alguém pedir.
class ProvaLeitura extends StatefulWidget {
  const ProvaLeitura(this.nome, this.leituras, {super.key});

  final String nome;
  final List<LeituraFonte> leituras;

  @override
  State<ProvaLeitura> createState() => _ProvaLeituraState();
}

class _ProvaLeituraState extends State<ProvaLeitura> {
  var _aberta = false;

  @override
  Widget build(BuildContext context) => Column(
    crossAxisAlignment: CrossAxisAlignment.start,
    children: [
      Semantics(
        expanded: _aberta,
        label: 'Captação de ${widget.nome}',
        excludeSemantics: true,
        button: true,
        onTap: _trocar,
        child: TextButton.icon(
          onPressed: _trocar,
          style: focoVisivel(
            TextButton.styleFrom(
              foregroundColor: Cerrado.vereda,
              padding: const EdgeInsets.only(right: 8),
              minimumSize: const Size(48, 48),
            ),
          ),
          icon: Icon(_aberta ? Icons.expand_less : Icons.expand_more, size: 20),
          label: Text(_aberta ? 'Fechar a captação' : 'Ver a captação'),
        ),
      ),
      if (_aberta)
        for (final l in widget.leituras) _leitura(l),
    ],
  );

  void _trocar() => setState(() => _aberta = !_aberta);

  Widget _leitura(LeituraFonte l) => Container(
    width: double.infinity,
    margin: const EdgeInsets.only(bottom: 8),
    padding: const EdgeInsets.fromLTRB(12, 10, 12, 10),
    decoration: const BoxDecoration(color: Cerrado.papel, borderRadius: Raio.m),
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        if (widget.leituras.length > 1)
          Padding(
            padding: const EdgeInsets.only(bottom: 4),
            child: Text(
              '${l.titulo}: ${l.estado.nome.toLowerCase()}',
              style: sans(13, cor: Cerrado.texto, peso: FontWeight.w700),
            ),
          ),
        for (final (nome, valor) in l.linhas) _par(nome, valor),
        if (l.historico.isNotEmpty) ...[
          const SizedBox(height: 6),
          Text(
            'Histórico',
            style: sans(13, cor: Cerrado.texto, peso: FontWeight.w700),
          ),
          for (final h in l.historico)
            Text(h, style: sans(13, cor: Cerrado.textoSuave, altura: 1.5)),
        ],
      ],
    ),
  );

  Widget _par(String nome, String valor) => Padding(
    padding: const EdgeInsets.only(bottom: 4),
    child: Text.rich(
      TextSpan(
        children: [
          TextSpan(
            text: '$nome: ',
            style: sans(13, cor: Cerrado.textoSuave, altura: 1.5),
          ),
          TextSpan(
            text: valor,
            style: sans(13, cor: Cerrado.texto, altura: 1.5),
          ),
        ],
      ),
    ),
  );
}
