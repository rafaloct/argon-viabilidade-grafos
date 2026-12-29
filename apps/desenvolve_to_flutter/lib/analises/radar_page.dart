/// Radar em tela cheia: o mapa é a tela, e um painel sobre ele troca de
/// conteúdo no mesmo lugar (lista, tabela, oportunidade, município, autor).
library;

import 'dart:async';
import 'dart:convert';

import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import '../cerrado.dart';
import 'blocos_view.dart';
import 'camada_fonte.dart';
import 'busca.dart';
import 'campos.dart';
import 'capag.dart';
import 'conab.dart';
import 'conab_view.dart';
import 'convenios.dart';
import 'decisao_municipio.dart';
import 'filtro_fixo.dart';
import 'folha_recorte.dart';
import 'fontes.dart';
import 'fontes_oficiais.dart';
import 'formato.dart';
import 'investimento.dart';
import 'leitura.dart';
import 'mapa_to.dart';
import 'marcas_mapa.dart';
import 'navegador.dart';
import 'painel.dart';
import 'painel_fontes.dart';
import 'parlamentares.dart';
import 'pauta.dart';
import 'pauta_view.dart';
import 'perguntas.dart';
import 'pontos_mapa.dart';
import 'radar.dart';
import 'radar_ferramentas.dart';
import 'radar_pecas.dart';
import 'radar_view.dart';
import 'recorte.dart';
import 'territorio.dart';
import 'transparencia.dart';
import 'visao.dart';

const _categorias = {
  '': 'Todas as categorias',
  'Emenda Parlamentar': 'Emenda Parlamentar Federal (Senado/Câmara)',
  'Transferência Especial': 'Transferegov / Estradas Vicinais',
  'Incentivo Fiscal': 'Incentivo Fiscal Estadual (DOE-TO)',
  'Linha Constitucional': 'Linhas FNO 2026 (BASA)',
  'Plano Safra': 'Plano Safra 2026/27 (Pronaf/Pronamp/Proirriga)',
  'FINEP': 'FINEP (Inovacred / Centelha / Tecnova)',
  'BNDES Finame': 'BNDES Finame',
  'CEF FINISA': 'CEF FINISA (Municípios)',
  'SUDAM': 'SUDAM (FDA e IRPJ)',
  'Sistema S': 'Sistema S (SENAR / SENAI / SENAC)',
  'Fomento Científico': 'Fomento científico (apoio ICT)',
  'FAPT-TO': 'FAPT-TO (FAP Estadual)',
};

const _geo = '/static/geo/to_municipios.geojson';
const _rotaOpps = '/territorial/opportunities';
const _rotaMuns = '/territorial/municipalities';

/// A partir daqui o painel flutua ao lado do mapa; antes, é uma folha.
const larguraFlutuante = 900.0;

/// Tudo o que não muda com os filtros.
class _Base {
  _Base(Map<String, dynamic> dados, Map<String, dynamic> muns)
    : opps = lista(dados['opportunities']).map(mapa).toList(),
      feed = mapa(dados['feed']),
      municipios = lista(muns['municipalities']).map(mapa).toList(),
      total = numero(mapa(muns['cobertura'])['total_ibge'])?.toInt() ?? 139,
      coberturaMuns = mapa(muns['cobertura']),
      vocacoes = {
        for (final v in lista(muns['vocacao_taxonomia']).map(mapa))
          texto(v['id']): texto(v['label']),
      } {
    resumo = ResumoRadar(opps, feed);
    inv = Investimento(opps);
  }

  final List<Map<String, dynamic>> opps;
  final Map<String, dynamic> feed;
  final List<Map<String, dynamic>> municipios;
  final int total;
  final Map<String, dynamic> coberturaMuns;
  final Map<String, String> vocacoes;
  late final ResumoRadar resumo;
  late final Investimento inv;

  Map<String, dynamic>? municipio(String nome) => municipios
      .where((m) => semAcento(m['nome']) == semAcento(nome))
      .firstOrNull;
}

class RadarPage extends StatefulWidget {
  const RadarPage({
    super.key,
    required this.ler,
    required this.esquecer,
    this.navegador = const Navegador(),
    this.aoProjeto,
    this.aoEquipe,
  });

  final Future<Map<String, dynamic>> Function(String) ler;
  final void Function(String) esquecer;
  final Navegador navegador;

  /// Vai para o formulário; com um município, já o deixa escolhido.
  final void Function([String municipio])? aoProjeto;
  final VoidCallback? aoEquipe;

  @override
  State<RadarPage> createState() => _RadarPageState();
}

class _RadarPageState extends State<RadarPage> {
  late var _v = VisaoRadar.doEndereco(widget.navegador.consulta);
  late final _favoritos = Favoritos(widget.navegador);
  late final _pautas = Pautas(widget.navegador);
  late final _titulos = Titulos(widget.navegador);
  late final _campoBusca = TextEditingController(text: _v.busca);
  final _folha = DraggableScrollableController();
  final _rolagem = ScrollController();

  /// Telas por onde a pessoa passou até a ficha aberta.
  final _passado = <VisaoRadar>[];

  Capag? _capag;

  /// Fontes oficiais ligadas; nulo quando a leitura falhou.
  List<Fonte>? _oficiais = const [];

  /// Fontes ligadas que pintam o mapa, e a que foi lida para isso.
  List<OpcaoCamada> _opcoesCamada = const [];
  CamadaFonte? _camadaFonte;
  var _camadaFalhou = false;

  /// Pontos das fontes, só do município aberto; vazio enquanto desligadas.
  List<CamadaPontos> _pontos = const [];
  var _pontosDe = '';
  var _pontoAtivo = '';
  MalhaMapa _malha = MalhaMapa(const []);
  _Base? _base;

  /// O que o servidor devolveu para os filtros de lugar, categoria e busca.
  ({List<Map<String, dynamic>> muns, List<Map<String, dynamic>> opps})? _lido;
  Recorte? _recorte;
  Object? _erro;
  var _pedido = 0;

  /// Texto da busca agrupada; vazio depois que a pessoa escolhe um resultado.
  var _procurado = '';
  var _filtros = false;

  // Ajustes do mapa, só desta visita.
  var _camadasAbertas = false;
  var _semCor = false;
  var _forca = 1.0;
  var _autoresNoMapa = true;
  Timer? _espera;

  @override
  void initState() {
    super.initState();
    widget.navegador.gravarConsulta(_v.endereco);
    unawaited(_carregarMalha());
    unawaited(_carregarCapag());
    unawaited(_carregarOficiais());
    unawaited(_carregar());
  }

  @override
  void dispose() {
    _espera?.cancel();
    _campoBusca.dispose();
    _favoritos.dispose();
    _pautas.dispose();
    _titulos.dispose();
    _folha.dispose();
    _rolagem.dispose();
    super.dispose();
  }

  Future<void> _carregarMalha() async {
    try {
      final m = MalhaMapa.deGeojson(await widget.ler(_geo));
      if (mounted) setState(() => _malha = m);
    } on Object {
      // Sem a malha, a lista e a tabela seguem inteiras.
      widget.esquecer(_geo);
    }
  }

  /// Sem a CAPAG, a coluna não aparece; a ficha é quem avisa a falha.
  Future<void> _carregarCapag() async {
    try {
      final c = Capag.de(await widget.ler(rotaCapag));
      if (mounted) setState(() => _capag = c);
    } on Object {
      widget.esquecer(rotaCapag);
    }
  }

  Future<void> _carregarOficiais() async {
    List<Fonte>? lidas;
    try {
      final d = await widget.ler(rotaFontesOficiais());
      lidas = estadoFontesOficiais(d);
      _opcoesCamada = opcoesCamada(d);
    } on Object {
      widget.esquecer(rotaFontesOficiais());
    }
    if (mounted) setState(() => _oficiais = lidas);
    await _carregarCamada();
  }

  /// Link com camada desligada ou fora do ar: o mapa volta à cor da pergunta e
  /// a tela diz por quê.
  Future<void> _carregarCamada() async {
    final id = _v.fonteDoMapa;
    if (id.isEmpty || _camadaFonte?.id == id) return;
    CamadaFonte? c;
    try {
      c = CamadaFonte.de(await widget.ler(rotaCamada(id)));
    } on Object {
      widget.esquecer(rotaCamada(id));
    }
    if (!mounted || _v.fonteDoMapa != id) return;
    setState(() {
      _camadaFonte = c;
      _camadaFalhou = c == null;
    });
  }

  /// Desligada, em falha ou sem dado, a ficha segue como era.
  Future<void> _carregarPontos() async {
    final nome = _v.municipio;
    final m = nome.isEmpty ? null : _base?.municipio(nome);
    if (nome == _pontosDe || (nome.isNotEmpty && m == null)) return;
    _pontosDe = nome;
    if (_pontos.isNotEmpty) setState(() => _pontos = const []);
    if (m == null) return;
    final rota = rotaPontos(m['codigo_ibge']);
    var lidos = const <CamadaPontos>[];
    try {
      lidos = CamadaPontos.de(await widget.ler(rota));
    } on Object {
      widget.esquecer(rota);
    }
    if (!mounted || _pontosDe != nome) return;
    setState(() {
      _pontos = lidos;
      // Começa pelo que pode travar; sem nada para desenhar, o mapa fica limpo.
      _pontoAtivo =
          lidos.where((c) => c.trava && c.itens.isNotEmpty).firstOrNull?.id ??
          '';
    });
  }

  static String _rota(String base, Map<String, String> filtros) {
    final f = {
      for (final e in filtros.entries)
        if (e.value.isNotEmpty) e.key: e.value,
    };
    return f.isEmpty ? base : '$base?${Uri(queryParameters: f).query}';
  }

  Future<void> _carregar() async {
    final n = ++_pedido;
    final muns = _rota(_rotaMuns, {
      'region': _v.regiao,
      'vocacao_tag': _v.vocacao,
      'search': _v.busca,
    });
    final opps = _rota(_rotaOpps, {
      'categoria': _v.categoria,
      'regiao': _v.regiao,
      'vocacao_tag': _v.vocacao,
      'search': _v.busca,
    });
    setState(() {
      _erro = null;
      _lido = null;
      _recorte = null;
    });
    try {
      final r = await Future.wait([
        widget.ler(_rotaOpps),
        widget.ler(_rotaMuns),
        widget.ler(opps),
        widget.ler(muns),
      ]);
      if (!mounted || n != _pedido) return;
      setState(() {
        _base ??= _Base(r[0], r[1]);
        _lido = (
          muns: lista(r[3]['municipalities']).map(mapa).toList(),
          opps: lista(r[2]['opportunities']).map(mapa).toList(),
        );
        _recortar();
      });
      unawaited(_carregarPontos());
    } on Object catch (e) {
      for (final rota in {_rotaOpps, _rotaMuns, opps, muns}) {
        widget.esquecer(rota);
      }
      if (mounted && n == _pedido) setState(() => _erro = e);
    }
  }

  void _recortar() {
    final (b, l) = (_base, _lido);
    if (b == null || l == null) return;
    _recorte = Recorte(
      _v,
      l.muns,
      l.opps,
      b.resumo.dataBase,
      totalBase: b.opps.length,
    );
  }

  // ---------- Navegação ----------

  void _mudar(VisaoRadar v) {
    _espera?.cancel();
    if (v.busca != _campoBusca.text.trim()) _campoBusca.text = v.busca;
    final antes = _v;
    setState(() {
      _v = v;
      _procurado = '';
      if (!v.aberta) _passado.clear();
      _recortar();
    });
    widget.navegador.gravarConsulta(v.endereco);
    unawaited(_carregarPontos());
    if (v.fonteDoMapa != antes.fonteDoMapa) {
      _camadaFalhou = false;
      unawaited(_carregarCamada());
    }
    if ([v.regiao, v.vocacao, v.categoria, v.busca].join('|') !=
        [antes.regiao, antes.vocacao, antes.categoria, antes.busca].join('|')) {
      unawaited(_carregar());
    }
  }

  /// Abre uma ficha e guarda de onde a pessoa veio.
  void _abrir({
    String municipio = '',
    String oportunidade = '',
    String autor = '',
    bool fontes = false,
  }) {
    final alvo = _v.com(
      busca: _procurado.isEmpty ? _v.busca : '',
      municipio: municipio,
      oportunidade: oportunidade,
      autor: autor,
      fontes: fontes,
    );
    if (alvo.endereco.toString() == _v.endereco.toString()) return;
    _passado.add(_v);
    _mudar(alvo);
    _aoComeco();
  }

  void _voltar() {
    if (!_v.aberta) return;
    _mudar(_passado.isEmpty ? _v.fechada() : _passado.removeLast());
    _aoComeco();
  }

  String get _nomeVolta {
    final p = _passado.lastOrNull;
    if (p == null || !p.aberta) return 'a lista';
    if (p.fontes) return 'as fontes';
    if (p.oportunidade.isNotEmpty) return 'a oportunidade';
    return p.municipio.isNotEmpty ? p.municipio : p.autor;
  }

  void _aoComeco() => WidgetsBinding.instance.addPostFrameCallback((_) {
    if (_rolagem.hasClients) _rolagem.jumpTo(0);
    if (mounted && _folha.isAttached) _levarFolha(_alturaInicial);
  });

  static const _meia = 0.58;
  static const _cheia = 0.92;

  /// No celular, a ficha abre com a resposta à vista; o mapa vem depois, ao
  /// baixar a folha. Na lista, metade para cada um.
  double get _alturaInicial =>
      _v.municipio.isNotEmpty || _v.oportunidade.isNotEmpty ? _cheia : _meia;

  void _levarFolha(double altura) {
    final t = passagem(context);
    if (t == Duration.zero) {
      _folha.jumpTo(altura);
    } else {
      unawaited(
        _folha.animateTo(altura, duration: t, curve: Curves.easeOutCubic),
      );
    }
  }

  Future<void> _copiarLink() =>
      _copiar(widget.navegador.link(_v.endereco), 'Link copiado.');

  /// A manchete, o escopo e o link: quem recebe entende antes de abrir.
  Future<void> _compartilhar(Recorte r) => _copiar(
    [
      _manchete(r),
      '${escopo(r)}.',
      widget.navegador.link(_v.endereco),
    ].join('\n'),
    'Título e link copiados.',
  );

  String _manchete(Recorte r) =>
      manchete(r, vocacoes: _base!.vocacoes, categorias: _categorias);

  void _imprimir(_Base b, Recorte r) {
    final folha = folhaDoRecorte(
      r,
      titulo: _manchete(r),
      link: widget.navegador.link(_v.endereco),
      fontes: mapa(b.feed['fontes']),
      pautas: _pautas,
      municipios: ordenarMunicipios(r.muns, r.inv, _v.ordem),
    );
    if (widget.navegador.gravarLocal(chaveFolha, jsonEncode(folha))) {
      unawaited(abrirLink('/equipe#folha-recorte'));
    } else {
      avisarSeNaoGuardou(context, false);
    }
  }

  Future<void> _salvarTitulo(Recorte r) async {
    final nome = await pedirTitulo(context, _manchete(r));
    if (nome == null || !mounted) return;
    avisarSeNaoGuardou(context, _titulos.salvar(nome, _v.endereco));
  }

  Future<void> _copiar(String texto, String aviso) async {
    await Clipboard.setData(ClipboardData(text: texto));
    if (!mounted) return;
    ScaffoldMessenger.of(context)
      ..hideCurrentSnackBar()
      ..showSnackBar(
        SnackBar(
          content: Text('$aviso Ele abre esta mesma tela.'),
          duration: const Duration(seconds: 3),
        ),
      );
  }

  // ---------- Tela ----------

  @override
  Widget build(BuildContext context) => CallbackShortcuts(
    bindings: {const SingleActivator(LogicalKeyboardKey.escape): _voltar},
    child: Focus(
      autofocus: true,
      skipTraversal: true,
      child: Title(
        title: _tituloAba,
        color: Cerrado.vereda,
        child: Scaffold(
          backgroundColor: Cerrado.ceu,
          body: SafeArea(
            child: LayoutBuilder(
              builder: (context, c) => c.maxWidth >= larguraFlutuante
                  ? _computador(c.biggest)
                  : _celular(c.biggest),
            ),
          ),
        ),
      ),
    ),
  );

  /// O nome da aba do navegador acompanha a pergunta.
  String get _tituloAba {
    final r = _recorte;
    final nome = _v.fontes
        ? 'De onde vêm os dados'
        : _v.aberta
        ? [_v.municipio, _v.autor].join()
        : r == null
        ? ''
        : _manchete(r);
    return [if (nome.isNotEmpty) nome, 'Desenvolve TO'].join(' | ');
  }

  bool get _larga => _v.tabela && !_v.aberta;

  Widget _computador(Size tela) {
    final largura = _larga
        ? tela.width - 44
        : _v.fontes
        ? 760.0
        : 440.0;
    return Stack(
      children: [
        Positioned.fill(
          child: _mapa(const EdgeInsets.fromLTRB(478, 16, 16, 92)),
        ),
        if (!_larga && !_v.fontes) ...[
          if (_pintura case final p? when !_semCor && tela.width < 1360)
            Positioned(right: 32, bottom: 96, width: 250, child: _regua(p)),
          Positioned(right: 32, top: 28, width: 264, child: _numero(56)),
          Positioned(
            left: 494,
            right: 32,
            bottom: 18,
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.end,
              children: [
                Flexible(child: _camadas()),
                const SizedBox(width: 24),
                if (_pintura case final p? when !_semCor && tela.width >= 1360)
                  SizedBox(width: 280, child: _regua(p)),
              ],
            ),
          ),
        ],
        if (_camadasAbertas && !_larga && !_v.fontes)
          Positioned(
            left: 494,
            bottom: 90,
            width: 360,
            child: ConstrainedBox(
              constraints: BoxConstraints(maxHeight: tela.height - 110),
              child: DecoratedBox(
                decoration: superficie(),
                child: Material(
                  type: MaterialType.transparency,
                  child: SingleChildScrollView(
                    padding: const EdgeInsets.all(18),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.stretch,
                      children: [
                        Row(
                          children: [
                            Expanded(child: _secao('Camadas do mapa')),
                            AcaoTexto(
                              'Fechar',
                              () => setState(() => _camadasAbertas = false),
                              lido: 'Fechar camadas do mapa',
                            ),
                          ],
                        ),
                        _seletor(),
                      ],
                    ),
                  ),
                ),
              ),
            ),
          ),
        AnimatedPositioned(
          duration: passagem(context),
          curve: Curves.easeOutCubic,
          left: 18,
          top: 18,
          bottom: 22,
          width: largura,
          child: DecoratedBox(
            decoration: superficie(),
            child: Material(
              type: MaterialType.transparency,
              child: Column(
                children: [
                  Padding(
                    padding: const EdgeInsets.fromLTRB(18, 14, 18, 0),
                    child: _topo(),
                  ),
                  Expanded(child: _painel(_rolagem, 18, 24)),
                ],
              ),
            ),
          ),
        ),
      ],
    );
  }

  Widget _celular(Size tela) => Stack(
    children: [
      Positioned.fill(
        child: _mapa(EdgeInsets.fromLTRB(4, 58, 4, tela.height * _meia)),
      ),
      Positioned(
        left: 0,
        right: 0,
        top: 0,
        child: ColoredBox(
          color: Cerrado.ceu,
          child: Padding(
            padding: const EdgeInsets.fromLTRB(16, 4, 8, 4),
            child: _topo(),
          ),
        ),
      ),
      DraggableScrollableSheet(
        controller: _folha,
        initialChildSize: _alturaInicial,
        minChildSize: 0.24,
        maxChildSize: _cheia,
        snap: true,
        snapSizes: const [_meia],
        builder: (context, rolagem) => DecoratedBox(
          decoration: const BoxDecoration(
            color: Cerrado.cartao,
            borderRadius: Raio.folha,
          ),
          child: Material(
            type: MaterialType.transparency,
            borderRadius: Raio.folha,
            clipBehavior: Clip.antiAlias,
            child: _painel(rolagem, 16, 32, antes: _alca()),
          ),
        ),
      ),
    ],
  );

  /// O conteúdo rola e a barra de filtros fica presa no alto.
  Widget _painel(
    ScrollController rolagem,
    double lado,
    double fim, {
    Widget? antes,
  }) => CustomScrollView(
    controller: rolagem,
    slivers: [
      if (antes != null) SliverToBoxAdapter(child: antes),
      if (_base != null && _erro == null && !_v.aberta)
        PinnedHeaderSliver(
          child: ColoredBox(
            color: Cerrado.cartao,
            child: Padding(
              padding: EdgeInsets.symmetric(horizontal: lado),
              child: FiltroFixo(_v, recorte: _recorte, aoMudar: _mudar),
            ),
          ),
        ),
      SliverPadding(
        padding: EdgeInsets.fromLTRB(lado, 0, lado, fim),
        sliver: SliverList.list(children: _conteudo()),
      ),
    ],
  );

  /// Alça da folha: arrasta com o dedo e também abre e recolhe por toque ou
  /// teclado.
  Widget _alca() => Center(
    child: Semantics(
      button: true,
      label: 'Abrir ou recolher a lista sobre o mapa',
      onTap: _alternarFolha,
      excludeSemantics: true,
      child: InkWell(
        onTap: _alternarFolha,
        borderRadius: Raio.m,
        child: SizedBox(
          width: 88,
          height: 48,
          child: Center(
            child: Container(
              width: 44,
              height: 5,
              decoration: const BoxDecoration(
                color: Cerrado.contorno,
                borderRadius: Raio.p,
              ),
            ),
          ),
        ),
      ),
    ),
  );

  void _alternarFolha() {
    if (_folha.isAttached) {
      _levarFolha(_folha.size > _meia + 0.05 ? _meia : _cheia);
    }
  }

  Widget _topo() {
    Widget ir(String nome, VoidCallback? f) => TextButton(
      onPressed: f,
      style: focoVisivel(
        TextButton.styleFrom(
          foregroundColor: Cerrado.vereda,
          minimumSize: const Size(48, 48),
          padding: const EdgeInsets.symmetric(horizontal: 8),
          shape: const RoundedRectangleBorder(borderRadius: Raio.m),
          visualDensity: VisualDensity.standard,
          textStyle: sans(13, peso: FontWeight.w700, altura: 1.25),
        ),
      ),
      child: Text(nome),
    );
    return Row(
      children: [
        const Expanded(child: MarcaApp()),
        if (widget.aoProjeto case final f?) ir('Meu projeto', () => f()),
        if (widget.aoEquipe case final f?) ir('Equipe', f),
      ],
    );
  }

  // ---------- Mapa ----------

  static final _semEmenda = Investimento(const []);

  /// A camada escolhida, quando já foi lida.
  CamadaFonte? get _fonteNoMapa =>
      _v.fonteDoMapa.isNotEmpty && _camadaFonte?.id == _v.fonteDoMapa
      ? _camadaFonte
      : null;

  PinturaMapa? get _pintura {
    final b = _base;
    if (b == null) return null;
    final r = _recorte;
    if (_fonteNoMapa case final c?) return c.pintar(b.municipios);
    return PinturaMapa.camada(
      camada: _v.camadaMapa,
      porValor: _v.medida == 'valor',
      municipios: b.municipios,
      contagem: r?.contagem ?? const {},
      inv: _v.emendasDaBase ? b.inv : r?.inv ?? _semEmenda,
      daBase: _v.emendasDaBase,
      noEstado: r?.pergunta.where(estadual).length ?? 0,
      nomes: r?.nomes,
    );
  }

  Map<String, dynamic>? get _aberta => _v.oportunidade.isEmpty
      ? null
      : _base?.opps.where((o) => texto(o['id']) == _v.oportunidade).firstOrNull;

  /// A camada de pontos escolhida, quando há o que desenhar.
  CamadaPontos? get _pontosNoMapa => _v.municipio.isEmpty
      ? null
      : _pontos
            .where((c) => c.id == _pontoAtivo && c.itens.isNotEmpty)
            .firstOrNull;

  /// Com pontos no mapa, a legenda explica os pontos, não a cor de fundo.
  Widget _regua(PinturaMapa p) => _pontosNoMapa == null
      ? ReguaLuz(p.legenda, nota: p.nota)
      : LegendaPontos(_pontosNoMapa!);

  Widget _mapa(EdgeInsets margem) {
    final b = _base;
    final pronto = b != null && _erro == null;
    var aberto = _v.municipio;
    if (_aberta case final o? when !estadual(o)) {
      final m = lista(o['municipios_elegiveis']);
      if (m.length == 1) aberto = texto(m.first);
    }
    Set<String>? acesos;
    var pares = const <ParInvestimento>[];
    if (pronto) {
      if (aberto.isNotEmpty) {
        acesos = {semAcento(aberto)};
      } else if (_aberta case final o? when !estadual(o)) {
        acesos = {
          for (final m in lista(o['municipios_elegiveis'])) semAcento(m),
        };
      } else if (_v.autor.isNotEmpty) {
        pares = _autor(_v.autor).pares;
        acesos = {for (final p in pares) semAcento(p.municipio)};
      } else if (_aberta == null) {
        // Só conta emenda da lista. Com as emendas da base, a lista não apaga
        // município nenhum.
        acesos = _v.emendasDaBase ? null : _recorte?.alcance;
        pares = [
          for (final a in _recorte?.autores ?? const <AutorRecorte>[])
            ...a.pares,
        ];
      }
    }
    return MapaTocantins(
      malha: _malha,
      cores: pronto ? _pintura!.cores : const {},
      margem: margem,
      acesos: acesos,
      aberto: aberto,
      pares: _autoresNoMapa ? pares : const [],
      forca: _semCor ? 0 : _forca,
      pontos: _pontosNoMapa,
      aoTocar: (n) => _abrir(municipio: n),
    );
  }

  Widget _seletor() => SeletorCamadas(
    ativa: _semCor ? -1 : _camadaAtiva,
    aoEscolher: _pintar,
    forca: _forca,
    aoForca: (v) => setState(() => _forca = v),
    autores: _autoresNoMapa,
    aoAutores: (v) => setState(() => _autoresNoMapa = v),
    aoFontes: () => _abrir(fontes: true),
    fontes: _opcoesCamada,
    fonteAtiva: _semCor ? '' : _v.fonteDoMapa,
    aoFonte: (id) {
      setState(() => _semCor = false);
      _mudar(_v.com(camada: 'fonte-$id'));
    },
    detalhe: _camadaFalhou
        ? const AvisoCamada()
        : _semCor || _fonteNoMapa == null
        ? null
        : CamadaFonteView(
            _fonteNoMapa!,
            _base?.municipios ?? const [],
            aoAbrir: (nome) => _abrir(municipio: nome),
          ),
  );

  void _pintar(int i) {
    setState(() => _semCor = i < 0);
    if (i >= 0) {
      _mudar(
        _v.com(
          camada: camadasBarra[i].$2,
          medida: camadasBarra[i].$3.isEmpty ? null : camadasBarra[i].$3,
        ),
      );
    }
  }

  int get _camadaAtiva => camadasBarra.indexWhere(
    (c) => c.$2 == _v.camada && (c.$2 != 'investimento' || c.$3 == _v.medida),
  );

  /// Troca rápida da cor, com o painel completo no primeiro botão.
  Widget _camadas() => Container(
    padding: const EdgeInsets.fromLTRB(4, 4, 0, 4),
    decoration: const BoxDecoration(
      color: Cerrado.cartao,
      borderRadius: Raio.m,
    ),
    child: Material(
      type: MaterialType.transparency,
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Padding(
            padding: const EdgeInsets.only(left: 8, right: 8),
            child: AcaoTexto(
              'Camadas',
              () => setState(() => _camadasAbertas = !_camadasAbertas),
              lido: 'Camadas do mapa',
              expandido: _camadasAbertas,
            ),
          ),
          Flexible(
            child: FaixaAbas(
              nome: 'O que as cores do mapa mostram',
              rotulos: [for (final c in camadasBarra) c.$1],
              ativa: _semCor ? -1 : _camadaAtiva,
              solta: true,
              aoTrocar: _pintar,
            ),
          ),
        ],
      ),
    ),
  );

  /// O número do que está à vista. Sai da base, nunca de texto fixo.
  (String, String)? get _destaque {
    final b = _base;
    if (b == null || _erro != null) return null;
    if (_aberta case final o?) {
      final v = numero(o['valor_global']) ?? 0;
      final a = alcanceValor(o);
      if (v <= 0 || a.aConfirmar) return null;
      return (
        _curto(v),
        a.abrangencia.isEmpty
            ? ondeOportunidade(o)
            : '${a.abrangencia}. ${a.aviso}',
      );
    }
    String emendas(int n) => '$n ${n == 1 ? 'emenda' : 'emendas'}';
    if (_v.municipio.isNotEmpty) {
      final m = b.inv.de(_v.municipio);
      if (m == null || m.valor <= 0) return null;
      final autores = {for (final o in m.emendas) semAcento(autorEmenda(o))};
      return (
        _curto(m.valor),
        '${m.nome}, ${emendas(m.quantidade)} de ${autores.length} '
            '${autores.length == 1 ? 'autor' : 'autores'}',
      );
    }
    if (_v.autor.isNotEmpty) {
      final a = _autor(_v.autor);
      return a.valor > 0
          ? (_curto(a.valor), '${a.nome}, ${emendas(a.quantidade)}')
          : null;
    }
    if (_fonteNoMapa case final c? when !_semCor) {
      return (inteiro(c.total), '${c.medida}. ${c.origem}.');
    }
    final r = _recorte;
    if (r == null) return null;
    if (_v.lista == 'procurar') {
      final n = _v.prazo.isEmpty ? r.contaCom(_v.com(prazo: '30')) : 0;
      if (n > 0) {
        return (
          '$n',
          '${n == 1 ? 'chamada fecha' : 'chamadas fecham'} em até 30 dias, '
              'contados de ${diaMesAno(r.dataBase!)}.',
        );
      }
    }
    if (r.valor <= 0) return ('${r.n}', _semNumero(_manchete(r)));
    return (
      _curto(r.valor),
      switch (_v.lista) {
        'emendas' => 'em ${r.n} emendas da lista. Indicada não é paga.',
        'impedidas' =>
          'parados em ${r.n} ${r.n == 1 ? 'emenda impedida' : 'emendas impedidas'}.',
        _ =>
          'em ${emendas(r.emendasNoMapa)} com autor e município, em '
              '${r.municipiosComEmenda} municípios. Indicada não é paga.',
      },
    );
  }

  /// "17 linhas para procurar" vira "linhas para procurar", ao lado do 17.
  static String _semNumero(String s) => s.substring(s.indexOf(' ') + 1);

  Widget _numero(double tamanho) {
    final d = _destaque;
    return AnimatedSwitcher(
      duration: passagem(context),
      layoutBuilder: (atual, antes) =>
          Stack(alignment: Alignment.topRight, children: [...antes, ?atual]),
      child: d == null
          ? const SizedBox()
          : IgnorePointer(
              key: ValueKey(d),
              child: MergeSemantics(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.end,
                  children: [
                    FittedBox(
                      fit: BoxFit.scaleDown,
                      child: Text(
                        d.$1,
                        style: titulo(
                          tamanho,
                          cor: Cerrado.vereda,
                          altura: 1.1,
                          aperto: 0.03,
                        ),
                      ),
                    ),
                    const SizedBox(height: 4),
                    Text(
                      d.$2,
                      textAlign: TextAlign.right,
                      style: sans(14, cor: Cerrado.textoApagado, altura: 1.45),
                    ),
                  ],
                ),
              ),
            ),
    );
  }

  // ---------- Painel ----------

  List<Widget> _conteudo() {
    if (_erro != null) {
      return [
        const SizedBox(height: 8),
        EstadoPainel(
          erro: true,
          nome: 'O Radar não respondeu.',
          texto: '$_erro Sua busca continua aqui.',
          acoes: [('Tentar de novo', () => unawaited(_carregar()))],
        ),
      ];
    }
    final b = _base;
    if (b == null) {
      return const [
        SizedBox(height: 8),
        Esqueleto('Abrindo o mapa…', 'Lendo a base do Radar.'),
      ];
    }
    return _v.aberta ? _ficha(b) : _listas(b);
  }

  List<Widget> _listas(_Base b) {
    final r = _recorte;
    int conta(String k) => r?.contas[k] ?? 0;
    final n = conta(_v.lista);
    return [
      const SizedBox(height: 12),
      TextField(
        controller: _campoBusca,
        onChanged: _procurar,
        style: sans(15, cor: Cerrado.texto, altura: 1.25),
        decoration: InputDecoration(
          hintText: 'Município, programa, órgão ou autor',
          hintStyle: sans(14, cor: Cerrado.textoApagado, altura: 1.25),
          prefixIcon: const Icon(Icons.search, color: Cerrado.textoApagado),
        ),
      ),
      if (_procurado.length >= 2)
        BuscaAgrupada(
          Achados(_procurado, b.municipios, b.opps),
          aoMunicipio: (m) => _abrir(municipio: m),
          aoPrograma: (o) => _abrir(oportunidade: texto(o['id'])),
          aoOrgao: (o) => _mudar(_v.com(busca: '', orgao: o)),
          aoAutor: (a) => _abrir(autor: a),
        ),
      const SizedBox(height: 10),
      ListenableBuilder(
        listenable: _titulos,
        builder: (context, _) {
          final salvos = _titulos.salvos;
          final atual = _titulos.de(_v.endereco);
          return FaixaAbas(
            nome: 'Títulos',
            rotulos: [
              for (final e in listasRadar.entries)
                r == null ? e.value : '${e.value} ${conta(e.key)}',
              for (final t in salvos) t.nome,
            ],
            ativa: atual != null
                ? listasRadar.length + salvos.indexOf(atual)
                : listasRadar.keys.toList().indexOf(_v.lista),
            aoTrocar: (i) => _mudar(
              i < listasRadar.length
                  ? _v.com(lista: listasRadar.keys.elementAt(i))
                  : VisaoRadar.doEndereco(
                      salvos[i - listasRadar.length].endereco,
                    ),
            ),
          );
        },
      ),
      const SizedBox(height: 6),
      if (r == null)
        const Esqueleto('Procurando…', 'Lendo a base do Radar.')
      else ...[
        Semantics(
          header: true,
          liveRegion: true,
          child: Text(_manchete(r), style: titulo(22, altura: 1.25)),
        ),
        Padding(
          padding: const EdgeInsets.only(top: 4),
          child: Text('${escopo(r)}.', style: sans(13, altura: 1.5)),
        ),
        if (_apoio() case final s when s.isNotEmpty)
          Padding(
            padding: const EdgeInsets.only(top: 4),
            child: Text(s, style: sans(13, altura: 1.5)),
          ),
        Wrap(
          spacing: 14,
          children: [
            AcaoTexto(_v.tabela ? 'Ver no mapa' : 'Ver em tabela', () {
              _mudar(_v.com(tabela: !_v.tabela));
              if (_folha.isAttached) {
                _levarFolha(_v.tabela ? _cheia : _meia);
              }
            }),
            AcaoTexto(
              _filtros ? 'Fechar mais filtros' : 'Mais filtros',
              () => setState(() => _filtros = !_filtros),
              expandido: _filtros,
            ),
            AcaoTexto(
              'Compartilhar',
              () => unawaited(_compartilhar(r)),
              lido: 'Copiar o título e o link desta tela',
            ),
            if (n > 0)
              AcaoTexto(
                'Resumo em 1 folha',
                () => _imprimir(b, r),
                lido: 'Imprimir esta lista em 1 folha',
              ),
            ListenableBuilder(
              listenable: _titulos,
              builder: (context, _) => switch (_titulos.de(_v.endereco)) {
                final t? => AcaoTexto(
                  'Apagar título',
                  () => _titulos.apagar(t),
                  lido: 'Apagar o título ${t.nome}',
                ),
                _ => AcaoTexto(
                  'Salvar título',
                  () => unawaited(_salvarTitulo(r)),
                ),
              },
            ),
          ],
        ),
        if (_filtros) _camposFiltro(b),
        _filtrosAtivos(b),
        SalvosView(
          _favoritos,
          opps: b.opps,
          aoMunicipio: (m) => _abrir(municipio: m),
          aoOportunidade: (o) => _abrir(oportunidade: texto(o['id'])),
        ),
        if (n == 0)
          _vazio(r, conta)
        else
          switch (_v.lista) {
            'municipios' => _listaMunicipios(b, r),
            'autores' => _listaAutores(r),
            _ => _listaOpps(b, r.grupos[situacoesLista[_v.lista]]!),
          },
        const SizedBox(height: 18),
        _sobre(b, r),
      ],
    ];
  }

  void _procurar(String v) {
    _espera?.cancel();
    setState(() => _procurado = v.trim());
    _espera = Timer(const Duration(milliseconds: 450), () {
      final procurado = _procurado;
      _mudar(_v.com(busca: v.trim()));
      setState(() => _procurado = procurado);
    });
  }

  String _apoio() => switch (_v.lista) {
    'autores' =>
      'Mostra investimento registrado na base, não a presença da pessoa.',
    'municipios' => '',
    _ => situacoesLista[_v.lista]!.apoio,
  };

  Widget _vazio(Recorte r, int Function(String) conta) {
    final outras = [
      for (final e in listasRadar.entries)
        if (e.key != _v.lista && conta(e.key) > 0) e,
    ];
    final fonte = outras.isEmpty && _base != null
        ? buscaDeFonte(
            _v.busca,
            todasFontes(_base!.feed, capag: _capag?.fonte, oficiais: _oficiais),
          )
        : null;
    return EstadoPainel(
      nome: fonte?.nome ?? 'Nada com essa escolha.',
      texto:
          fonte?.texto ??
          (outras.isEmpty
              ? 'Tire um filtro ou busque de outro jeito.'
              : 'Há resultado em outra lista.'),
      acoes: [
        if (fonte != null) ('Ver as fontes', () => _abrir(fontes: true)),
        if (_v.filtrada)
          ('Limpar busca e filtros', () => _mudar(_v.semFiltros())),
        for (final e in outras.take(2))
          (
            'Ver ${conta(e.key)} em ${e.value}',
            () => _mudar(_v.com(lista: e.key)),
          ),
      ],
    );
  }

  Widget _camposFiltro(_Base b) => Padding(
    padding: const EdgeInsets.only(top: 6, bottom: 10),
    child: LayoutBuilder(
      builder: (context, c) => Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Grade(
            colunas: c.maxWidth < 700 ? 1 : 3,
            vao: 12,
            children: [
              CampoLista(
                rotulo: 'Região',
                valor: _v.regiao,
                opcoes: {
                  '': 'Todas as regiões',
                  for (final r in coresRegiao.keys) r: r,
                },
                aoMudar: (v) => _mudar(_v.com(regiao: v)),
              ),
              CampoLista(
                rotulo: 'Vocação',
                valor: _v.vocacao,
                opcoes: {'': 'Todas as vocações', ...b.vocacoes},
                aoMudar: (v) => _mudar(_v.com(vocacao: v)),
              ),
              CampoLista(
                rotulo: 'Categoria da oportunidade',
                valor: _v.categoria,
                opcoes: _categorias,
                aoMudar: (v) => _mudar(_v.com(categoria: v)),
              ),
            ],
          ),
        ],
      ),
    ),
  );

  Widget _filtrosAtivos(_Base b) => Wrap(
    spacing: 14,
    children: [
      for (final (nome, valor, tirar) in [
        ('Busca', _v.busca, _v.com(busca: '')),
        ('Região', _v.regiao, _v.com(regiao: '')),
        ('Vocação', b.vocacoes[_v.vocacao] ?? _v.vocacao, _v.com(vocacao: '')),
        (
          'Categoria',
          _categorias[_v.categoria] ?? _v.categoria,
          _v.com(categoria: ''),
        ),
        ('Órgão', _v.orgao, _v.com(orgao: '')),
      ])
        if (valor.isNotEmpty && valor != _categorias[''])
          AcaoTexto('$nome: $valor. Tirar', () => _mudar(tirar)),
    ],
  );

  // ---------- Listas ----------

  int? _dias(_Base b, Map<String, dynamic> o) {
    final base = b.resumo.dataBase;
    if (base == null) return null;
    return diaFinal(o)
        ?.difference(DateTime.utc(base.year, base.month, base.day))
        .inDays;
  }

  static String _ano(Map<String, dynamic> o) =>
      texto(mapa(o['detalhes'])['exercicio']);

  Widget _linhaOpp(_Base b, Map<String, dynamic> o, {bool noLugar = false}) {
    final autor = autorEmenda(o);
    final valor = numero(o['valor_global']) ?? 0;
    final emenda = autor.isNotEmpty;
    final destino = destinoCurto(o);
    final titulo = tituloClaro(o);
    final ano = _ano(o);
    return LinhaResultado(
      marca: emenda
          ? AvatarAutor(autor)
          : situacaoRadar(o) == SituacaoRadar.procurar
          ? MarcaPrazo(_dias(b, o))
          : null,
      nome: !emenda
          ? titulo
          : noLugar || destino.isEmpty
          ? autor
          : destino,
      apoio: emenda
          ? [
              if (!noLugar && destino.isNotEmpty) autor,
              if (noLugar && situacaoRadar(o) == SituacaoRadar.impedida)
                'Impedida',
              if (ano.isNotEmpty) ano,
              if (!titulo.startsWith('Emenda ')) titulo,
            ].join(' · ')
          : situacaoRadar(o) == SituacaoRadar.diario
          ? 'Só para consulta'
          : [
              if (alcanceValor(o).abrangencia case final a when a.isNotEmpty)
                'Valor: $a',
              quemPode(o),
            ].join(' · '),
      valor: valor <= 0
          ? ''
          : alcanceValor(o).aConfirmar
          ? 'A confirmar'
          // Na ficha, o total vem logo acima: com uma casa, 4,95 virava 5 e a
          // soma da lista não batia com ele.
          : _curto(valor, noLugar ? 2 : 1),
      lido: [
        titulo,
        if (emenda) 'Autoria: $autor',
        seloSituacao(o).$1,
        'Prazo: ${prazoOportunidade(o)}',
        valorOportunidade(o),
      ].join('\n'),
      aoTocar: () => _abrir(oportunidade: texto(o['id'])),
    );
  }

  Widget _listaOpps(
    _Base b,
    List<Map<String, dynamic>> opps,
  ) => ListaRadar<Map<String, dynamic>>(
    key: ValueKey((opps, _v.lista)),
    nome: listasRadar[_v.lista]!,
    itens: opps,
    aoAbrir: (o) => _abrir(oportunidade: texto(o['id'])),
    linha: (o) => _v.lista != 'impedidas'
        ? _linhaOpp(b, o)
        : Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [_linhaOpp(b, o), PautaView(o, _pautas, recuo: 8)],
          ),
    colunas: [
      const ColunaRadar<Map<String, dynamic>>(
        'Oportunidade',
        tituloClaro,
        peso: 5,
      ),
      if (_v.lista == 'impedidas') ...[
        const ColunaRadar<Map<String, dynamic>>(
          'Próxima ação',
          proximaAcao,
          peso: 5,
        ),
        ColunaRadar<Map<String, dynamic>>(
          'Responsável',
          (o) => texto(_pautas.de(o['id']).responsavel, 'A definir'),
        ),
      ] else
        const ColunaRadar<Map<String, dynamic>>('Quem pode', quemPode, peso: 4),
      if (opps.any((o) => autorEmenda(o).isNotEmpty))
        ColunaRadar<Map<String, dynamic>>(
          'Autoria',
          (o) => texto(autorEmenda(o), 'Não informada'),
          peso: 3,
        ),
      ColunaRadar<Map<String, dynamic>>(
        'Prazo',
        prazoOportunidade,
        peso: 3,
        ordem: (o) => diaFinal(o)?.millisecondsSinceEpoch,
      ),
      ColunaRadar<Map<String, dynamic>>(
        'Valor',
        (o) => alcanceValor(o).aConfirmar
            ? 'A confirmar'
            : (numero(o['valor_global']) ?? 0) > 0
            ? [
                _curto(numero(o['valor_global'])!),
                if (alcanceValor(o).abrangencia case final a when a.isNotEmpty)
                  a,
              ].join(', ')
            : 'Não informado',
        peso: 2,
        direita: true,
        ordem: (o) =>
            !alcanceValor(o).aConfirmar && (numero(o['valor_global']) ?? 0) > 0
            ? numero(o['valor_global'])
            : null,
      ),
    ],
  );

  Widget _listaMunicipios(_Base b, Recorte r) {
    String valor(Map<String, dynamic> m) {
      final i = r.inv.de(m['nome']);
      return i == null
          ? 'Sem registro'
          : i.quantidade == 0
          ? 'Impedida'
          : i.valor > 0
          ? _curto(i.valor)
          : 'Sem valor';
    }

    String lido(Map<String, dynamic> m) => [
      texto(m['nome']),
      r.inv.linha(m['nome']),
      ...linhasMunicipio(m, r.contagem),
      if (_capag case final c?) 'CAPAG: ${c.curta(m['codigo_ibge'])}',
    ].join('\n');
    int quantas(Map<String, dynamic> m) =>
        r.contagem[semAcento(m['nome'])] ?? 0;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        CampoLista(
          rotulo: 'Ordenar por',
          valor: _v.ordem,
          opcoes: ordensLista,
          aoMudar: (v) => _mudar(_v.com(ordem: v)),
        ),
        const SizedBox(height: 8),
        ListaRadar<Map<String, dynamic>>(
          key: ValueKey((r, _v.ordem)),
          nome: 'municípios',
          itens: ordenarMunicipios(r.muns, r.inv, _v.ordem),
          aoAbrir: (m) => _abrir(municipio: texto(m['nome'])),
          lido: lido,
          linha: (m) => LinhaResultado(
            nome: texto(m['nome']),
            apoio: [
              texto(m['regiao'], 'Região não informada'),
              if (_capag case final c?) 'CAPAG: ${c.curta(m['codigo_ibge'])}',
            ].join(' · '),
            valor: valor(m),
            lido: lido(m),
            aoTocar: () => _abrir(municipio: texto(m['nome'])),
          ),
          colunas: [
            ColunaRadar<Map<String, dynamic>>(
              'Município',
              (m) => texto(m['nome']),
              peso: 4,
            ),
            ColunaRadar<Map<String, dynamic>>(
              'Região',
              (m) => texto(m['regiao'], 'Não informada'),
            ),
            ColunaRadar<Map<String, dynamic>>(
              'PNDR',
              (m) => m['dados_parciais'] == true
                  ? 'Não auditado'
                  : texto(m['tipologia_pndr'], 'Não informada'),
              peso: 4,
            ),
            ColunaRadar<Map<String, dynamic>>(
              'FNO até',
              (m) => m['dados_parciais'] == true ? '—' : fnoCurto(m),
              peso: 2,
              direita: true,
              ordem: (m) => m['dados_parciais'] == true
                  ? null
                  : fnoCurto(m) == '100%'
                  ? 100
                  : 60,
            ),
            if (_capag case final c?)
              ColunaRadar<Map<String, dynamic>>(
                'CAPAG',
                (m) => c.curta(m['codigo_ibge']),
                peso: 2,
                direita: true,
                ordem: (m) => c.posicao(m['codigo_ibge']),
              ),
            ColunaRadar<Map<String, dynamic>>(
              'Oportunidades',
              (m) => '${quantas(m)}',
              peso: 2,
              direita: true,
              ordem: quantas,
            ),
            ColunaRadar<Map<String, dynamic>>(
              'Emendas',
              valor,
              direita: true,
              ordem: (m) => r.inv.de(m['nome'])?.valor,
            ),
          ],
        ),
      ],
    );
  }

  /// O autor com todos os seus municípios, sem os filtros da lista.
  AutorRecorte _autor(String nome) =>
      AutorRecorte(fotoDoAutor(nome)?.nome ?? nome)
        ..pares.addAll(
          _base!.inv.pares.where((p) => semAcento(p.autor) == semAcento(nome)),
        )
        ..pares.sort((a, b) => b.valor.compareTo(a.valor));

  Widget _listaAutores(Recorte r) => ListaRadar<AutorRecorte>(
    key: ValueKey(r),
    nome: 'autores',
    itens: r.autores,
    aoAbrir: (a) => _abrir(autor: a.nome),
    linha: (a) => LinhaResultado(
      marca: AvatarAutor(a.nome),
      nome: a.nome,
      apoio: _emendasEm(a.quantidade, a.pares.length),
      valor: _curto(a.valor),
      aoTocar: () => _abrir(autor: a.nome),
    ),
    colunas: [
      ColunaRadar<AutorRecorte>('Autoria', (a) => a.nome, peso: 4),
      ColunaRadar<AutorRecorte>(
        'Cargo na fonte',
        (a) => cargoAutor(a.nome),
        peso: 5,
      ),
      ColunaRadar<AutorRecorte>(
        'Municípios',
        (a) => '${a.pares.length}',
        peso: 2,
        direita: true,
        ordem: (a) => a.pares.length,
      ),
      ColunaRadar<AutorRecorte>(
        'Emendas',
        (a) => '${a.quantidade}',
        peso: 2,
        direita: true,
        ordem: (a) => a.quantidade,
      ),
      ColunaRadar<AutorRecorte>(
        'Valor',
        (a) => _curto(a.valor),
        direita: true,
        ordem: (a) => a.valor,
      ),
    ],
  );

  static String _emendasEm(int emendas, int municipios) =>
      '$emendas ${emendas == 1 ? 'emenda' : 'emendas'} em $municipios '
      '${municipios == 1 ? 'município' : 'municípios'}';

  /// Cores, contas, prazos, siglas e limites: tudo o que explica os números.
  Widget _sobre(_Base b, Recorte r) {
    final fontes = mapa(b.feed['fontes']);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Recolhivel(
          abrir: 'Camadas do mapa',
          fechar: 'Fechar camadas do mapa',
          children: [
            const SizedBox(height: 12),
            _seletor(),
            const SizedBox(height: 8),
            Text(
              _pintura!.explicacao,
              style: sans(13, cor: Cerrado.texto, altura: 1.5),
            ),
            const SizedBox(height: 6),
            LegendaCores(_pintura!.legenda),
            const SizedBox(height: 10),
            const LegendaMarcas(),
          ],
        ),
        AcaoTexto('De onde vêm os dados', () => _abrir(fontes: true)),
        Recolhivel(
          abrir: 'Entenda os números',
          fechar: 'Fechar entenda os números',
          children: [
            const SizedBox(height: 14),
            ResumoRadarView(
              b.resumo,
              aoAbrir: (o) => _abrir(oportunidade: texto(o['id'])),
            ),
            ExplicacaoInvestimento(r.inv, r.dataBase),
            BlocosView([
              const Secao('Indicadores dos municípios escolhidos'),
              indicadoresTerritorio(
                r.muns,
                r.opps,
                totalIbge: b.total,
                recorteCompleto: !_v.filtrada && r.muns.length >= b.total,
                rotulosVocacao: b.vocacoes,
              ),
              if (fontes.isNotEmpty)
                Paragrafo(faixaFontes(fontes), titulo: 'Fontes e data-base'),
            ]),
          ],
        ),
      ],
    );
  }

  // ---------- Fichas ----------

  List<Widget> _ficha(_Base b) => [
    BotaoVoltar(_nomeVolta, _voltar),
    const SizedBox(height: 16),
    // A troca de ficha entra no lugar da anterior.
    TweenAnimationBuilder<double>(
      key: ValueKey(_v.endereco.toString()),
      tween: Tween(begin: 0, end: 1),
      duration: passagem(context),
      curve: Curves.easeOutCubic,
      builder: (context, t, filho) => Opacity(
        opacity: t,
        child: Transform.translate(
          offset: Offset(0, 14 * (1 - t)),
          child: filho,
        ),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: _v.fontes
            ? _fichaFontes(b)
            : _v.oportunidade.isNotEmpty
            ? _fichaOportunidade(b)
            : _v.municipio.isNotEmpty
            ? _fichaMunicipio(b)
            : _fichaAutor(b),
      ),
    ),
  ];

  List<Widget> _fichaFontes(_Base b) => [
    _nome('De onde vêm os dados', 24),
    const SizedBox(height: 4),
    Text(
      'As fontes pela pergunta que ajudam a responder, com a situação e a '
      'data de cada uma. Fonte não ligada não mostra número.',
      style: sans(14, cor: Cerrado.textoSuave, altura: 1.5),
    ),
    const SizedBox(height: 8),
    ComPainelFontes(
      ler: widget.ler,
      esquecer: widget.esquecer,
      // O motor diz aqui se a leitura da CONAB está ligada.
      construir: (painel) => Carregando(
        pedir: () => widget.ler('/presets/to'),
        esquecer: () => widget.esquecer('/presets/to'),
        enquanto: _linhasFontes(b, painel, conabLida: false),
        construir: (d) =>
            _linhasFontes(b, painel, conabLida: d['referencias_conab'] == true),
      ),
    ),
  ];

  Widget _linhasFontes(
    _Base b,
    PainelFontes? painel, {
    required bool conabLida,
  }) => Column(
    crossAxisAlignment: CrossAxisAlignment.stretch,
    children: [
      FontesPorPergunta(
        todasFontes(
          b.feed,
          capag: _capag?.fonte,
          oficiais: _oficiais,
          conabLida: conabLida,
        ),
        painel: painel,
      ),
      if (_oficiais == null)
        Text(
          'O estado das outras fontes oficiais não carregou.',
          style: sans(13, cor: Cerrado.textoSuave, altura: 1.5),
        ),
    ],
  );

  Widget _nome(String s, [double tamanho = 28]) => Semantics(
    header: true,
    liveRegion: true,
    child: Text(s, style: titulo(tamanho, altura: 1.2)),
  );

  Widget _naoEncontrado(String s) => EstadoPainel(
    nome: 'Não encontrado',
    texto: s,
    acoes: [('Ver a lista', () => _mudar(_v.fechada()))],
  );

  Widget _acoes(List<Widget> l) => Wrap(
    spacing: 10,
    runSpacing: 10,
    crossAxisAlignment: WrapCrossAlignment.center,
    children: l,
  );

  Widget _leve(String nome, VoidCallback f, {String? lido}) => OutlinedButton(
    onPressed: f,
    style: botaoLeve(),
    child: Text(nome, semanticsLabel: lido),
  );

  Widget _botaoProximo(String nome, VoidCallback f, {String? lido}) =>
      FilledButton(
        onPressed: f,
        style: botaoCheio(proximo: true),
        child: Text(nome, semanticsLabel: lido),
      );

  List<Widget> _fichaOportunidade(_Base b) {
    final o = _aberta;
    if (o == null) {
      return [
        _naoEncontrado(
          'Esta oportunidade não está mais na base. O link pode ser antigo.',
        ),
      ];
    }
    final d = mapa(o['detalhes']);
    final id = texto(o['id']);
    final autor = autorEmenda(o);
    final destino = destinoCurto(o);
    final nome = tituloClaro(o);
    final (situacao, tom) = seloSituacao(o);
    final valor = numero(o['valor_global']) ?? 0;
    final link = texto(o['link_oficial'], texto(o['url_oficial']));
    final descricao = semCodigoCru(texto(o['descricao']));
    final aceite = RegExp(r'^(\d{4})-(\d{2})-(\d{2})')
        .firstMatch(texto(d['data_aceite']));
    final diario = situacaoRadar(o) == SituacaoRadar.diario;
    final alcance = alcanceValor(o);
    final impedida = tom == Tom.ruim;
    return [
      if (impedida) ...[
        AvisoImpedimento(
          'Impedida: ${semImpedido(motivoImpedimento(o))}',
          'Próxima ação: ${proximaAcao(o)}',
        ),
        const SizedBox(height: 14),
      ],
      if (autor.isNotEmpty) ...[_retrato(autor), const SizedBox(height: 14)],
      Wrap(
        spacing: 16,
        runSpacing: 4,
        children: [
          if (!impedida) Selo(situacao, tom),
          if (tom != Tom.atencao &&
              lista(o['pendencias_verificacao']).isNotEmpty)
            const Selo('Pendência de verificação', Tom.atencao),
        ],
      ),
      const SizedBox(height: 6),
      _nome(
        autor.isNotEmpty && destino.isNotEmpty
            ? '$autor indicou para $destino'
            : nome,
        22,
      ),
      const SizedBox(height: 6),
      if (valor > 0 && alcance.aConfirmar)
        Text(
          'Valor a confirmar',
          style: titulo(28, cor: corDoTom(Tom.atencao), altura: 1.15),
        )
      else if (valor > 0)
        Text(
          alcance.abrangencia.isEmpty
              ? _curto(valor)
              : '${_curto(valor)}, ${alcance.abrangencia}',
          semanticsLabel: diario ? 'Valor citado: ${brl(valor)}' : brl(valor),
          style: titulo(36, altura: 1.15, aperto: 0.03),
        )
      else
        Text(
          'Valor não informado na fonte',
          style: sans(14, cor: Cerrado.textoSuave, peso: FontWeight.w600),
        ),
      if (alcance.aviso.isNotEmpty)
        Text(
          alcance.aConfirmar
              ? '${alcance.aviso} O cadastro cita ${_curto(valor)}.'
              : alcance.aviso,
          style: sans(
            14,
            cor: Cerrado.texto,
            peso: FontWeight.w600,
            altura: 1.45,
          ),
        ),
      if (diario && valor > 0)
        Text('Valor citado no texto da publicação.', style: sans(13)),
      const SizedBox(height: 8),
      if (autor.isNotEmpty && destino.isNotEmpty && !nome.startsWith('Emenda '))
        Text(
          nome,
          style: sans(
            14,
            cor: Cerrado.texto,
            peso: FontWeight.w600,
            altura: 1.45,
          ),
        ),
      Text(
        '${quemPode(o)}.'.replaceAll('..', '.'),
        style: sans(14, cor: Cerrado.textoSuave, altura: 1.5),
      ),
      if (impedida) ...[
        const SizedBox(height: 12),
        _secao('Pauta'),
        PautaView(o, _pautas, soQuemCuida: true),
      ],
      const SizedBox(height: 16),
      GradeDados([
        ('Prazo', prazoOportunidade(o)),
        ('Onde', ondeOportunidade(o)),
        ('Órgão', orgaoOportunidade(o)),
        ('Tipo', texto(o['categoria'])),
        ('Situação na fonte', texto(o['status'])),
        (
          'Data de aceite',
          aceite == null ? '' : '${aceite[3]}/${aceite[2]}/${aceite[1]}',
        ),
        ('Conta', texto(d['situacao_conta'])),
        ('Emenda nº', texto(d['numero_emenda'])),
        ('Valor exato', valor > 0 && !alcance.aConfirmar ? brl(valor) : ''),
      ]),
      const SizedBox(height: 6),
      seloOportunidade(o, b.feed),
      const SizedBox(height: 18),
      _acoes([
        if (link.isNotEmpty)
          _botaoProximo(
            'Abrir fonte oficial',
            () => abrirLink(link),
            lido: 'Abrir fonte oficial de $nome, em ${siteOficial(o)}',
          ),
        _leve(
          'Resumo em 1 folha',
          () => abrirLink(
            '/equipe#folha-oportunidade=${Uri.encodeComponent(id)}',
          ),
          lido: 'Imprimir resumo em 1 folha de $nome',
        ),
        BotaoSalvar(_favoritos, Favoritos.oportunidade(id), nome),
        AcaoTexto('Copiar link', _copiarLink, lido: 'Copiar link desta tela'),
      ]),
      const SizedBox(height: 6),
      Wrap(
        spacing: 14,
        children: [
          if (destino.isNotEmpty && b.municipio(destino) != null)
            AcaoTexto(
              'Ver $destino',
              () => _abrir(municipio: texto(b.municipio(destino)!['nome'])),
            ),
          if (autor.isNotEmpty)
            AcaoTexto('Ver tudo de $autor', () => _abrir(autor: autor)),
        ],
      ),
      if (situacaoRadar(o) == SituacaoRadar.destinada)
        Text(
          'Emenda indicada não é emenda paga, nem obra entregue.',
          style: sans(13, altura: 1.5),
        ),
      const SizedBox(height: 12),
      Recolhivel(
        abrir: 'Todos os dados da fonte',
        fechar: 'Fechar os dados da fonte',
        children: [
          const SizedBox(height: 10),
          for (final s in [
            if (descricao.isNotEmpty && descricao != nome) descricao,
            ...detalhesOportunidade(o),
            for (final s in siglasEm('$nome ${texto(o['categoria'])}'))
              '$s: ${glossarioRadar[s]}',
          ])
            Padding(
              padding: const EdgeInsets.only(bottom: 6),
              child: Text(
                s,
                style: sans(13, cor: Cerrado.textoSuave, altura: 1.5),
              ),
            ),
        ],
      ),
    ];
  }

  Widget _retrato(String autor) {
    final foto = fotoDoAutor(autor);
    return Row(
      crossAxisAlignment: CrossAxisAlignment.end,
      children: [
        RetratoAutor(autor),
        const SizedBox(width: 14),
        Expanded(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              if (_v.oportunidade.isNotEmpty)
                Text(
                  'Autoria da emenda, segundo a fonte',
                  style: sans(12, altura: 1.4),
                ),
              Text(
                cargoAutor(autor),
                style: sans(13, cor: Cerrado.textoSuave, altura: 1.4),
              ),
              Text(
                foto == null
                    ? 'Sem foto oficial com termos registrados. Aparecem as '
                          'iniciais.'
                    : creditoFoto,
                style: sans(12, altura: 1.45),
              ),
            ],
          ),
        ),
      ],
    );
  }

  List<Widget> _fichaMunicipio(_Base b) {
    final m = b.municipio(_v.municipio);
    if (m == null) {
      return [
        _naoEncontrado(
          'O Radar não encontrou “${_v.municipio}” entre os 139 municípios.',
        ),
      ];
    }
    final nome = texto(m['nome']);
    final reg = b.inv.de(nome);
    final parcial = m['dados_parciais'] == true;
    final emendas = [...?reg?.emendas, ...?reg?.impedidas]
      ..sort(
        (x, y) => (numero(y['valor_global']) ?? 0).compareTo(
          numero(x['valor_global']) ?? 0,
        ),
      );
    // O que está parado vem primeiro: é o que pede ação.
    final paradas = [
      for (final o in emendas)
        if (situacaoRadar(o) == SituacaoRadar.impedida) o,
    ];
    emendas
      ..removeWhere(paradas.contains)
      ..insertAll(0, paradas);
    final ids = {for (final o in emendas) o['id']};
    final rota = '$_rotaMuns/${Uri.encodeComponent(nome)}';
    return [
      Semantics(
        container: true,
        explicitChildNodes: true,
        label: 'Ficha de $nome',
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            _nome(nome),
            const SizedBox(height: 4),
            Text(
              reg == null
                  ? 'A base não tem emenda com este município indicado. Isso '
                        'não quer dizer que ele não recebeu dinheiro.'
                  : [
                      if (reg.quantidade > 0)
                        '${brl(reg.valor)} em ${reg.quantidade} '
                            '${reg.quantidade == 1 ? 'emenda registrada' : 'emendas registradas'}.',
                      if (reg.impedidas.isNotEmpty)
                        '${reg.impedidas.length} '
                            '${reg.impedidas.length == 1 ? 'impedida, fora' : 'impedidas, fora'} '
                            'da conta.',
                    ].join(' '),
              style: sans(
                14,
                cor: Cerrado.texto,
                peso: FontWeight.w600,
                altura: 1.5,
              ),
            ),
            const SizedBox(height: 14),
            DecisaoView(
              DecisaoMunicipio.de(
                municipio: m,
                capag: _capag,
                impedidas: paradas,
                opps: b.opps,
                dataBase: b.resumo.dataBase,
                ambienteLido: _oficiais?.isNotEmpty ?? false,
              ),
              aoVerTrava: () => paradas.length == 1
                  ? _abrir(oportunidade: texto(paradas.single['id']))
                  : _mudar(const VisaoRadar(lista: 'impedidas')),
              aoVerAbertas: () => _mudar(const VisaoRadar()),
            ),
            const SizedBox(height: 6),
            _acoes([
              if (widget.aoProjeto case final f?)
                _botaoProximo('Montar projeto aqui', () => f(nome)),
              _leve(
                'Resumo em 1 folha',
                () => abrirLink(
                  '/equipe#folha-municipio=${Uri.encodeComponent(nome)}',
                ),
                lido: 'Imprimir resumo em 1 folha de $nome',
              ),
              BotaoSalvar(_favoritos, Favoritos.municipio(nome), nome),
              AcaoTexto(
                'Copiar link',
                _copiarLink,
                lido: 'Copiar link desta tela',
              ),
            ]),
            if (_pontos.isNotEmpty) ...[
              const SizedBox(height: 18),
              PontosView(
                _pontos,
                nome,
                ativa: _pontoAtivo,
                aoEscolher: (id) => setState(() => _pontoAtivo = id),
                // No celular, a ficha cobre o mapa: ele vem para dentro dela.
                mapa: MediaQuery.sizeOf(context).width >= larguraFlutuante
                    ? null
                    : _mapa(const EdgeInsets.all(8)),
              ),
            ],
            const SizedBox(height: 14),
            GradeDados([
              ('Região', texto(m['regiao'], 'Não informada')),
              (
                'FNO financia até',
                parcial ? 'Não auditado' : '${fnoCurto(m)} dos itens',
              ),
              (
                'PNDR',
                parcial
                    ? 'Não auditado'
                    : texto(m['tipologia_pndr'], 'Não informada'),
              ),
              (
                'Incentivos do estado',
                lista(m['incentivos_estaduais']).join(', '),
              ),
              ('Vocação no cadastro', texto(m['vocacao_principal'])),
            ]),
            SeloFonte(
              'IBGE e cadastro do Desenvolve TO',
              datas: [lidaEm(b.coberturaMuns['atualizado_em'])],
              situacao: b.coberturaMuns['atualizado_em'] == null
                  ? SituacaoFonte.gravada
                  : SituacaoFonte.lida,
            ),
            if (emendas.isNotEmpty) ...[
              const SizedBox(height: 18),
              _secao('Emendas para $nome (${emendas.length})'),
              for (final o in emendas) _linhaOpp(b, o, noLugar: true),
              for (final s in {
                for (final o in emendas) texto(o['fonte']): o,
              }.values)
                seloOportunidade(s, b.feed),
              Text(
                'Emenda indicada não é emenda paga, nem obra entregue.',
                style: sans(13, altura: 1.5),
              ),
            ],
            const SizedBox(height: 18),
            _secao('Dados por fonte'),
            // Desligadas, não ocupam a tela nem enquanto carregam.
            Carregando(
              key: ValueKey(rotaFontesOficiais(m['codigo_ibge'])),
              pedir: () => widget.ler(rotaFontesOficiais(m['codigo_ibge'])),
              esquecer: () =>
                  widget.esquecer(rotaFontesOficiais(m['codigo_ibge'])),
              enquanto: const SizedBox.shrink(),
              falha: 'As fontes oficiais não carregaram. ',
              construir: FichaFontesOficiais.new,
            ),
            _pedir(rotaCapag, (d) {
              final c = Capag.de(d);
              return c == null
                  ? const SizedBox.shrink()
                  : CapagView(c, m['codigo_ibge']);
            }, 'CAPAG'),
            _pedir(
              '$rota/convenios',
              (d) => ConveniosView(d, comAssunto: _capag == null),
              'Convênios da prefeitura',
              ler: (r) => lerConvenios(widget.ler, widget.esquecer, r),
            ),
            // Desligado ou fora do ar, não ocupa a tela.
            Carregando(
              key: ValueKey('$rota/transparencia'),
              pedir: () => widget.ler('$rota/transparencia'),
              esquecer: () => widget.esquecer('$rota/transparencia'),
              enquanto: const SizedBox.shrink(),
              construir: TransparenciaView.new,
            ),
            _pedir(
              '$rota/credito-rural',
              (d) =>
                  CreditoRuralView(d, vocacao: texto(m['vocacao_principal'])),
              'Crédito rural',
            ),
            // Fonte prioritária. Desligada, em falha ou sem dado, não ocupa a tela.
            Carregando(
              key: ValueKey(rotaConab(nome)),
              pedir: () => widget.ler(rotaConab(nome)),
              esquecer: () => widget.esquecer(rotaConab(nome)),
              enquanto: const SizedBox.shrink(),
              construir: FichaConab.new,
            ),
            _pedir(
              '/costs/references',
              (d) => ReferenciasView(referenciasDe(d, m['codigo_ibge'])),
              'Preços e custos de referência',
            ),
            SecaoDados(
              'Obras, contas, ambiente e água',
              children: [
                Text(
                  avisoNaoLidas([...?_oficiais, ?_capag?.fonte]),
                  style: sans(13, cor: Cerrado.textoSuave, altura: 1.5),
                ),
                AcaoTexto('Ver todas as fontes', () => _abrir(fontes: true)),
              ],
            ),
            const SizedBox(height: 18),
            _pedir(
              '$rota/opportunities',
              (d) => _outras(b, d, ids),
              'Linhas e programas',
            ),
          ],
        ),
      ),
    ];
  }

  Widget _secao(String s) => Padding(
    padding: const EdgeInsets.only(bottom: 4),
    child: Semantics(
      header: true,
      child: Text(s, style: titulo(17, altura: 1.35)),
    ),
  );

  /// Cada seção carrega e falha sozinha.
  Widget _pedir(
    String rota,
    Widget Function(Map<String, dynamic>) f,
    String nome, {
    Future<Map<String, dynamic>> Function(String)? ler,
  }) => Carregando(
    key: ValueKey(rota),
    pedir: () => (ler ?? widget.ler)(rota),
    esquecer: () => widget.esquecer(rota),
    aguarde: 'Lendo: $nome…',
    falha: '$nome não carregou. ',
    construir: f,
  );

  /// Linhas de crédito, capacitação e o que mais vale para o município.
  Widget _outras(_Base b, Map<String, dynamic> d, Set<Object?> ids) {
    final f = mapa(d['fomento_roteado']);
    ListaSelos linhas(String nome, String chave) => ListaSelos(nome, [
      for (final l in lista(f[chave]).map(mapa).take(6))
        ItemSelo(
          texto(l['titulo'], texto(l['programa'])),
          selo: texto(l['categoria']),
          tom: Tom.info,
          detalhes: [texto(l['orgao_operador'])],
          link: texto(l['url_oficial']),
        ),
    ]);
    final outras = [
      for (final o in lista(d['oportunidades']).map(mapa))
        if (!ids.contains(o['id'])) o,
    ];
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        BlocosView([
          if (lista(f['linhas_financeiras']).isNotEmpty)
            linhas('Linhas financeiras indicadas', 'linhas_financeiras'),
          if (lista(f['capacitacao_sistema_s']).isNotEmpty)
            linhas('Capacitação (Sistema S)', 'capacitacao_sistema_s'),
        ]),
        if (outras.isNotEmpty) ...[
          _secao('Outras que valem para o município (${outras.length})'),
          ListaRadar<Map<String, dynamic>>(
            nome: 'outras oportunidades',
            itens: outras,
            aoAbrir: (o) => _abrir(oportunidade: texto(o['id'])),
            linha: (o) => _linhaOpp(b, o),
            colunas: const [ColunaRadar('Oportunidade', tituloClaro)],
          ),
          const SizedBox(height: 14),
        ],
      ],
    );
  }

  List<Widget> _fichaAutor(_Base b) {
    final a = _autor(_v.autor);
    final todas = [
      for (final o in b.opps)
        if (semAcento(autorEmenda(o)) == semAcento(_v.autor)) o,
    ];
    if (todas.isEmpty) {
      return [
        _naoEncontrado('A base não tem emenda com autoria de “${_v.autor}”.'),
      ];
    }
    final noMapa = {for (final o in b.inv.contadas) o['id']};
    final fora = [
      for (final o in todas)
        if (!noMapa.contains(o['id'])) o,
    ];
    final foto = fotoDoAutor(a.nome);
    return [
      _retrato(a.nome),
      const SizedBox(height: 14),
      _nome(a.nome),
      const SizedBox(height: 4),
      Text(
        a.quantidade == 0
            ? 'Nenhuma emenda deste autor traz um município só na fonte.'
            : '${brl(a.valor)} em ${_emendasEm(a.quantidade, a.pares.length)}.',
        style: sans(14, cor: Cerrado.texto, peso: FontWeight.w600, altura: 1.5),
      ),
      Wrap(
        spacing: 14,
        children: [
          AcaoTexto('Copiar link', _copiarLink, lido: 'Copiar link desta tela'),
          if (foto != null)
            AcaoTexto(
              'Perfil na Câmara',
              () => abrirLink(foto.urlPerfil),
              lido: 'Abrir o perfil de ${a.nome} na Câmara',
            ),
        ],
      ),
      for (final p in a.pares)
        LinhaResultado(
          marca: _contagem(p.quantidade),
          nome: p.municipio,
          apoio: '${p.quantidade} ${p.quantidade == 1 ? 'emenda' : 'emendas'}',
          valor: _curto(p.valor),
          aoTocar: () => _abrir(municipio: p.municipio),
        ),
      if (fora.isNotEmpty) ...[
        const SizedBox(height: 14),
        _secao('Fora do mapa (${fora.length})'),
        Text(
          'Impedidas, do estado inteiro ou sem o município na fonte.',
          style: sans(13, altura: 1.5),
        ),
        for (final o in fora) _linhaOpp(b, o),
      ],
      const SizedBox(height: 12),
      Text(
        'Mostra investimento registrado na base, não a presença da pessoa.',
        style: sans(13, altura: 1.5),
      ),
      if (foto != null)
        AcaoTexto('Termos de uso da foto', () => abrirLink(termosFoto)),
    ];
  }

  static Widget _contagem(int n) => Container(
    width: 44,
    height: 44,
    alignment: Alignment.center,
    decoration: const BoxDecoration(
      shape: BoxShape.circle,
      color: Cerrado.territorial,
    ),
    child: Text(
      '$n',
      textScaler: TextScaler.noScaling,
      style: titulo(15, altura: 1),
    ),
  );
}

/// R$ 12,4 mi: cabe na linha e no céu. O valor exato fica na ficha.
String _curto(num v, [int casas = 1]) {
  final x = v.toDouble();
  // Espaço que não quebra linha, para o número não se separar do R$.
  String n(double d, String s) =>
      'R\$\u00a0${dec(d, casas).replaceFirst(RegExp(r',0+$'), '')}\u00a0$s';
  if (x >= 999.95e6) return n(x / 1e9, 'bi');
  if (x >= 999.95e3) return n(x / 1e6, 'mi');
  if (x >= 1e3) return n(x / 1e3, 'mil');
  return brl(x).replaceFirst(' ', '\u00a0');
}
