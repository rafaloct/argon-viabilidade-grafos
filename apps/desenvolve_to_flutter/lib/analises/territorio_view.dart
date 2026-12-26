/// Observatório dos 139 municípios: indicadores do recorte, mapa, catálogo,
/// ficha do município e oportunidades de fomento.
library;

import 'dart:async';
import 'dart:math' as math;

import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import '../cerrado.dart';
import 'blocos_view.dart';
import 'busca.dart';
import 'campos.dart';
import 'conab.dart';
import 'conab_view.dart';
import 'formato.dart';
import 'investimento.dart';
import 'leitura.dart';
import 'marcas_mapa.dart';
import 'navegador.dart';
import 'painel.dart';
import 'parlamentares.dart';
import 'radar.dart';
import 'radar_ferramentas.dart';
import 'radar_view.dart';
import 'territorio.dart';
import 'visao.dart';

const _semDado = Color(0xFFCFC6B0);

const _coresRegiao = {
  'Bico do Papagaio': Color(0xFF2E6F40),
  'Norte': Color(0xFF1D4E89),
  'Meio Norte': Color(0xFF3B7A75),
  'Vale do Araguaia': Color(0xFFD49B2A),
  'Central': Color(0xFF1B4D4F),
  'Jalapão': Color(0xFFC9783B),
  'Sul': Color(0xFF7A5C3E),
  'Sudeste': Color(0xFF8E4A62),
};

const _coresPndr = {
  'Baixa Renda e Baixo Dinamismo': Color(0xFFB83B1D),
  'Baixa Renda e Médio Dinamismo': Color(0xFFD94E1F),
  'Baixa Renda e Alto Dinamismo': Color(0xFFE08A3C),
  'Média Renda e Baixo Dinamismo': Color(0xFFD49B2A),
  'Média Renda e Médio Dinamismo': Color(0xFF6B8E6E),
  'Média Renda e Alto Dinamismo': Color(0xFF2E6F40),
  'Alta Renda': Color(0xFF1D4E89),
};

/// Do sem registro à faixa mais alta, na ordem de `Investimento.faixa`.
const _coresInvestimento = [
  Color(0xFFE3E0D6),
  Color(0xFFC9A690),
  Color(0xFF8EB5CB),
  Color(0xFF5F94B2),
  Color(0xFF326C8A),
  Color(0xFF12425C),
];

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

class TerritorioView extends StatefulWidget {
  const TerritorioView({
    super.key,
    required this.ler,
    required this.esquecer,
    this.navegador = const Navegador(),
    this.rolarAoAbrir = false,
  });

  final Future<Map<String, dynamic>> Function(String) ler;
  final void Function(String) esquecer;
  final Navegador navegador;

  /// A pessoa chegou por um link: leva a página até o que ele mostra.
  final bool rolarAoAbrir;

  @override
  State<TerritorioView> createState() => _TerritorioViewState();
}

class _TerritorioViewState extends State<TerritorioView> {
  late var _v = VisaoRadar.doEndereco(widget.navegador.consulta);
  late final _favoritos = Favoritos(widget.navegador);
  late final _campoBusca = TextEditingController(text: _v.busca);
  late var _rolar = widget.rolarAoAbrir;

  /// Texto da busca agrupada; vazio depois que a pessoa escolhe um resultado.
  var _procurado = '';
  var _mostrarMun = 12;
  var _mostrarOutras = 6;
  var _verAutores = true;
  Timer? _espera;
  final _chaveExplorar = GlobalKey();

  @override
  void initState() {
    super.initState();
    widget.navegador.gravarConsulta(_v.endereco);
  }

  @override
  void dispose() {
    _espera?.cancel();
    _campoBusca.dispose();
    _favoritos.dispose();
    super.dispose();
  }

  void _mudar(VisaoRadar v) {
    _espera?.cancel();
    if (v.busca != _campoBusca.text.trim()) _campoBusca.text = v.busca;
    setState(() {
      _v = v;
      _procurado = '';
      _mostrarMun = 12;
      _mostrarOutras = 6;
    });
    widget.navegador.gravarConsulta(v.endereco);
  }

  /// Muda de nível (lista, município, oportunidade) e mostra o começo dele.
  void _ir(VisaoRadar v) {
    _mudar(v);
    _mostrarExplorar();
  }

  void _mostrarExplorar() => WidgetsBinding.instance.addPostFrameCallback((_) {
    final c = _chaveExplorar.currentContext;
    if (c != null) Scrollable.ensureVisible(c);
  });

  void _escolher(String nome) => _ir(_v.com(municipio: nome, oportunidade: ''));

  void _abrirOportunidade(Map<String, dynamic> o) =>
      _ir(_v.com(oportunidade: texto(o['id'])));

  Future<void> _copiarLink() async {
    await Clipboard.setData(
      ClipboardData(text: widget.navegador.link(_v.endereco)),
    );
    if (!mounted) return;
    ScaffoldMessenger.of(context)
      ..hideCurrentSnackBar()
      ..showSnackBar(
        const SnackBar(
          content: Text('Link copiado. Ele abre esta mesma tela.'),
          duration: Duration(seconds: 3),
        ),
      );
  }

  String _rota(String base, Map<String, String> filtros) {
    final f = {
      for (final e in filtros.entries)
        if (e.value.isNotEmpty) e.key: e.value,
    };
    return f.isEmpty ? base : '$base?${Uri(queryParameters: f).query}';
  }

  @override
  Widget build(BuildContext context) =>
      _carregar('/territorial/opportunities', (d) {
        final base = lista(d['opportunities']).map(mapa).toList();
        final resumo = ResumoRadar(base, mapa(d['feed']));
        return Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            ResumoRadarView(
              resumo,
              aoAbrir: (o) =>
                  _ir(_v.com(municipio: '', oportunidade: texto(o['id']))),
            ),
            _carregar('/territorial/municipalities', (todos) {
              if (_rolar) {
                _rolar = false;
                _mostrarExplorar();
              }
              final rotulos = {
                for (final v in lista(todos['vocacao_taxonomia']).map(mapa))
                  texto(v['id']): texto(v['label']),
              };
              return KeyedSubtree(
                key: _chaveExplorar,
                child: _v.aberta
                    ? _detalhe(todos, base, rotulos)
                    : _explorar(todos, base, resumo, rotulos),
              );
            }),
          ],
        );
      });

  Widget _explorar(
    Map<String, dynamic> todos,
    List<Map<String, dynamic>> base,
    ResumoRadar resumo,
    Map<String, String> rotulos,
  ) => Column(
    crossAxisAlignment: CrossAxisAlignment.stretch,
    children: [
      const BlocosView([Secao('Ache a sua oportunidade')]),
      // Campos com 48 px de altura: alvo de toque confortável.
      Theme(
        data: _camposAltos(context),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Theme(
              data: _camposAltos(context, vertical: 17),
              child: CampoTexto(
                controle: _campoBusca,
                rotulo: 'Buscar',
                dica: 'Município, programa, órgão ou autor',
                aoMudar: (v) {
                  _espera?.cancel();
                  setState(() => _procurado = v.trim());
                  _espera = Timer(const Duration(milliseconds: 450), () {
                    final procurado = _procurado;
                    _mudar(_v.com(busca: v.trim()));
                    setState(() => _procurado = procurado);
                  });
                },
              ),
            ),
            if (_procurado.length >= 2)
              BuscaAgrupada(
                Achados(
                  _procurado,
                  lista(todos['municipalities']).map(mapa).toList(),
                  base,
                ),
                aoMunicipio: (n) => _ir(_v.com(busca: '', municipio: n)),
                aoPrograma: (o) =>
                    _ir(_v.com(busca: '', oportunidade: texto(o['id']))),
                aoOrgao: (n) => _mudar(_v.com(busca: '', orgao: n)),
                aoAutor: (n) => _mudar(_v.com(busca: '', autor: n)),
              ),
            const SizedBox(height: 12),
            LayoutBuilder(
              builder: (context, c) => Grade(
                colunas: c.maxWidth < 560 ? 1 : 3,
                vao: 12,
                children: [
                  CampoLista(
                    rotulo: 'Região',
                    valor: _v.regiao,
                    opcoes: {
                      '': 'Todas as regiões',
                      for (final r in _coresRegiao.keys) r: r,
                    },
                    aoMudar: (v) => _mudar(_v.com(regiao: v)),
                  ),
                  CampoLista(
                    rotulo: 'Vocação',
                    valor: _v.vocacao,
                    opcoes: {'': 'Todas as vocações', ...rotulos},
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
            ),
          ],
        ),
      ),
      const SizedBox(height: 8),
      Wrap(
        spacing: 14,
        children: [
          if (_v.orgao.isNotEmpty)
            AcaoTexto(
              'Órgão: ${_v.orgao}. Tirar',
              () => _mudar(_v.com(orgao: '')),
            ),
          if (_v.autor.isNotEmpty)
            AcaoTexto(
              'Autor da emenda: ${_v.autor}. Tirar',
              () => _mudar(_v.com(autor: '')),
            ),
          if (_v.filtrada)
            AcaoTexto('Limpar filtros', () => _mudar(_v.semFiltros())),
          AcaoTexto('Copiar link desta tela', _copiarLink),
        ],
      ),
      const SizedBox(height: 10),
      SalvosView(
        _favoritos,
        opps: base,
        aoMunicipio: _escolher,
        aoOportunidade: _abrirOportunidade,
      ),
      _carregar(
        _rota('/territorial/municipalities', {
          'region': _v.regiao,
          'vocacao_tag': _v.vocacao,
          'search': _v.busca,
        }),
        (recorte) => _carregar(
          _rota('/territorial/opportunities', {
            'categoria': _v.categoria,
            'regiao': _v.regiao,
            'vocacao_tag': _v.vocacao,
            'search': _v.busca,
          }),
          (opps) => _conteudo(
            todos,
            recorte,
            opps,
            Investimento(base),
            resumo,
            rotulos,
          ),
        ),
      ),
    ],
  );

  static ThemeData _camposAltos(BuildContext context, {double vertical = 13}) {
    final t = Theme.of(context);
    return t.copyWith(
      inputDecorationTheme: t.inputDecorationTheme.copyWith(
        contentPadding: EdgeInsets.symmetric(
          horizontal: 13.6,
          vertical: vertical,
        ),
        constraints: const BoxConstraints(minHeight: 50),
      ),
    );
  }

  /// Município ou oportunidade aberta, com o caminho de volta.
  Widget _detalhe(
    Map<String, dynamic> todos,
    List<Map<String, dynamic>> base,
    Map<String, String> rotulos,
  ) {
    final nome = _v.municipio;
    final mun = lista(todos['municipalities'])
        .map(mapa)
        .where((m) => semAcento(m['nome']) == semAcento(nome))
        .firstOrNull;
    final regiao = texto(mun?['regiao']);
    final o = base.where((o) => texto(o['id']) == _v.oportunidade).firstOrNull;
    final noMunicipio = _v.oportunidade.isEmpty;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        BotaoVoltar(
          'o Radar',
          () => _ir(_v.com(municipio: '', oportunidade: '')),
        ),
        const SizedBox(height: 4),
        Trilha([
          ('Radar', () => _ir(_v.com(municipio: '', oportunidade: ''))),
          if (nome.isNotEmpty) ...[
            if (regiao.isNotEmpty)
              (
                regiao,
                () => _ir(
                  _v.com(regiao: regiao, municipio: '', oportunidade: ''),
                ),
              ),
            (nome, noMunicipio ? null : () => _escolher(nome)),
          ],
          if (!noMunicipio)
            (texto(o?['titulo'], 'Oportunidade não encontrada'), null),
        ]),
        Wrap(
          spacing: 14,
          children: [
            if (noMunicipio && mun != null)
              BotaoSalvar(
                _favoritos,
                Favoritos.municipio(texto(mun['nome'])),
                texto(mun['nome']),
              ),
            if (noMunicipio && mun != null) _folha(texto(mun['nome'])),
            AcaoTexto('Copiar link desta tela', _copiarLink),
          ],
        ),
        const SizedBox(height: 8),
        if (noMunicipio && mun != null)
          Semantics(
            container: true,
            explicitChildNodes: true,
            liveRegion: true,
            label: 'Ficha de $nome',
            child: _ficha(texto(mun['nome']), Investimento(base), rotulos),
          )
        else if (!noMunicipio && o != null)
          CartaoOportunidade(
            o,
            key: ValueKey(o['id']),
            aberto: true,
            siglas: siglasEm(
              '${texto(o['titulo'])} ${texto(o['categoria'])} ${quemPode(o)}',
            ),
            favoritos: _favoritos,
          )
        else
          BlocosView([
            Paragrafo(
              noMunicipio
                  ? 'O Radar não encontrou “$nome” entre os 139 municípios.'
                  : 'Esta oportunidade não está mais na base. O link pode ser '
                        'antigo.',
              titulo: 'Não encontrado',
              tom: Tom.atencao,
            ),
          ]),
        const SizedBox(height: 14),
      ],
    );
  }

  Widget _carregar(
    String rota,
    Widget Function(Map<String, dynamic>) construir,
  ) => Carregando(
    key: ValueKey(rota),
    pedir: () => widget.ler(rota),
    esquecer: () => widget.esquecer(rota),
    construir: construir,
    aguarde: 'Carregando municípios e oportunidades…',
  );

  Widget _conteudo(
    Map<String, dynamic> todos,
    Map<String, dynamic> recorte,
    Map<String, dynamic> dadosOpp,
    Investimento inv,
    ResumoRadar resumo,
    Map<String, String> rotulos,
  ) {
    final muns = ordenarMunicipios(
      lista(recorte['municipalities']).map(mapa).toList(),
      inv,
      _v.ordem,
    );
    final opps = [
      for (final o in lista(dadosOpp['opportunities']).map(mapa))
        if ((_v.orgao.isEmpty || orgaoOportunidade(o) == _v.orgao) &&
            (_v.autor.isEmpty ||
                semAcento(autorEmenda(o)) == semAcento(_v.autor)))
          o,
    ];
    final total =
        numero(mapa(todos['cobertura'])['total_ibge'])?.toInt() ?? 139;
    final fontes = mapa(mapa(dadosOpp['feed'])['fontes']);
    final contagem = contagemPorMunicipio(opps);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Semantics(
          liveRegion: true,
          child: Text(
            opps.isEmpty
                ? 'Nenhuma oportunidade com esses filtros.'
                : !_v.filtrada
                ? 'Mostrando todas as ${inteiro(opps.length)}.'
                : '${inteiro(opps.length)} com os filtros escolhidos.',
            style: sans(14, cor: Cerrado.texto, peso: FontWeight.w700),
          ),
        ),
        const SizedBox(height: 14),
        RadarOportunidades(
          opps,
          key: ValueKey((dadosOpp, _v.orgao, _v.autor)),
          favoritos: _favoritos,
        ),
        const BlocosView([
          Secao('Mapa dos municípios'),
          Paragrafo(
            'Escolha o que as cores mostram. A lista abaixo do mapa traz a '
            'mesma informação em texto.',
          ),
        ]),
        FaixaAbas(
          nome: 'O que as cores do mapa mostram',
          rotulos: camadasMapa.values.toList(),
          ativa: camadasMapa.keys.toList().indexOf(_v.camada),
          aoTrocar: (i) =>
              _mudar(_v.com(camada: camadasMapa.keys.elementAt(i))),
        ),
        const SizedBox(height: 12),
        if (_v.camada == 'investimento') ...[
          ExplicacaoInvestimento(inv, resumo.dataBase),
          Text(
            'Pintar o mapa por:',
            style: sans(13, cor: Cerrado.texto, peso: FontWeight.w700),
          ),
          const SizedBox(height: 6),
          FaixaAbas(
            nome: 'Pintar o mapa por',
            rotulos: const ['Valor', 'Quantidade'],
            ativa: _v.medida == 'valor' ? 0 : 1,
            aoTrocar: (i) =>
                _mudar(_v.com(medida: i == 0 ? 'valor' : 'quantidade')),
          ),
          const SizedBox(height: 12),
        ],
        _carregar(_geo, (geo) => _mapa(geo, todos, muns, contagem, inv)),
        const SizedBox(height: 18),
        BlocosView([Secao('Lista dos municípios (${muns.length})')]),
        Theme(
          data: _camposAltos(context),
          child: Align(
            alignment: Alignment.centerLeft,
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 340),
              child: CampoLista(
                rotulo: 'Ordenar por',
                valor: _v.ordem,
                opcoes: ordensLista,
                aoMudar: (v) => _mudar(_v.com(ordem: v)),
              ),
            ),
          ),
        ),
        const SizedBox(height: 12),
        if (muns.isEmpty)
          Text('Nenhum município com esses filtros.', style: sans(13))
        else
          LayoutBuilder(
            builder: (context, c) => Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                _cabecalhoMunicipios(c.maxWidth >= 760),
                for (final m in muns.take(_mostrarMun))
                  _municipioLista(
                    m,
                    contagem,
                    inv,
                    rotulos,
                    largo: c.maxWidth >= 760,
                  ),
              ],
            ),
          ),
        const SizedBox(height: 8),
        if (muns.length > _mostrarMun)
          OutlinedButton(
            onPressed: () => setState(() => _mostrarMun += 60),
            style: botaoLeve(),
            child: Text(
              'Mostrar mais municípios (${muns.length - _mostrarMun} restantes)',
            ),
          ),
        const SizedBox(height: 22),
        BlocosView([
          const Secao('Indicadores dos municípios escolhidos'),
          indicadoresTerritorio(
            muns,
            opps,
            totalIbge: total,
            recorteCompleto: muns.length >= total,
            rotulosVocacao: rotulos,
          ),
          if (fontes.isNotEmpty)
            Paragrafo(faixaFontes(fontes), titulo: 'Fontes e data-base'),
        ]),
      ],
    );
  }

  static const _colunas = [5, 3, 4, 2, 2, 3];

  /// Colunas da tabela; no celular ficam as quatro que cabem.
  Widget _linhaTabela(List<Widget> celulas, bool largo) => Row(
    children: [
      for (final (i, c) in celulas.indexed)
        if (largo || (i != 1 && i != 2))
          Expanded(
            flex: largo ? _colunas[i] : const [9, 0, 0, 5, 5, 9][i],
            child: Padding(
              padding: EdgeInsets.only(left: i == 0 ? 0 : 8),
              child: c,
            ),
          ),
    ],
  );

  Widget _cabecalhoMunicipios(bool largo) => ExcludeSemantics(
    child: Container(
      padding: const EdgeInsets.symmetric(horizontal: 4, vertical: 8),
      decoration: const BoxDecoration(
        border: Border(bottom: BorderSide(color: Cerrado.vereda, width: 2)),
      ),
      child: _linhaTabela([
        for (final (i, t) in const [
          'Município',
          'Região',
          'PNDR',
          'FNO até',
          'Qtd.',
          'Emendas',
        ].indexed)
          Text(
            t,
            textAlign: i < 3 ? TextAlign.left : TextAlign.right,
            style: sans(12, cor: Cerrado.textoSuave, peso: FontWeight.w700),
          ),
      ], largo),
    ),
  );

  /// Uma linha por município. O rótulo lido traz as cinco camadas do mapa.
  Widget _municipioLista(
    Map<String, dynamic> m,
    Map<String, int> contagem,
    Investimento inv,
    Map<String, String> rotulos, {
    required bool largo,
  }) {
    final nome = texto(m['nome']);
    final parcial = m['dados_parciais'] == true;
    final reg = inv.de(nome);
    final n = contagem[semAcento(nome)] ?? 0;
    Text celula(String t, {bool direita = false}) => Text(
      t,
      textAlign: direita ? TextAlign.right : TextAlign.left,
      style: sans(13, cor: Cerrado.texto, altura: 1.35),
    );
    return Semantics(
      button: true,
      label: [
        nome,
        inv.linha(nome),
        ...linhasMunicipio(m, contagem),
      ].join('\n'),
      onTap: () => _abrirPainel(nome, inv, rotulos),
      excludeSemantics: true,
      child: DecoratedBox(
        decoration: const BoxDecoration(
          border: Border(bottom: BorderSide(color: Cerrado.bordaSutil)),
        ),
        child: TextButton(
          onPressed: () => _abrirPainel(nome, inv, rotulos),
          style: linhaLista(),
          child: _linhaTabela([
            Text(nome),
            celula(texto(m['regiao'], 'não informada')),
            celula(
              parcial
                  ? 'não auditado'
                  : texto(m['tipologia_pndr'], 'não informada'),
            ),
            celula(
              parcial
                  ? '—'
                  : m['prioritario_fno'] == true
                  ? '100%'
                  : '80%',
              direita: true,
            ),
            celula(n == 0 ? '—' : '$n', direita: true),
            celula(
              reg == null
                  ? 'Sem registro'
                  : reg.quantidade == 0
                  ? 'Impedida'
                  : reg.valor > 0
                  ? brl(reg.valor)
                        .replaceFirst(RegExp(r',\d\d$'), '')
                        .replaceFirst(' ', '\u00a0')
                  : 'Sem valor',
              direita: true,
            ),
          ], largo),
        ),
      ),
    );
  }

  Widget _folha(String nome) => AcaoTexto(
    'Resumo em 1 folha',
    () => abrirLink('/equipe#folha-municipio=${Uri.encodeComponent(nome)}'),
    lido: 'Imprimir resumo em 1 folha de $nome',
  );

  /// Ficha ao lado da tabela, sem perder o lugar na lista. Esc fecha.
  Future<void> _abrirPainel(
    String nome,
    Investimento inv,
    Map<String, String> rotulos,
  ) {
    _mostrarOutras = 6;
    return showGeneralDialog<void>(
      context: context,
      barrierDismissible: true,
      barrierLabel: 'Fechar a ficha',
      barrierColor: const Color(0x73201A10),
      transitionDuration: const Duration(milliseconds: 160),
      transitionBuilder: (_, a, _, filho) => SlideTransition(
        position: Tween(begin: const Offset(1, 0), end: Offset.zero).animate(a),
        child: filho,
      ),
      pageBuilder: (contexto, _, _) => Align(
        alignment: Alignment.centerRight,
        child: Material(
          color: Cerrado.cartao,
          child: SizedBox(
            width: math.min(560, MediaQuery.sizeOf(contexto).width),
            height: double.infinity,
            child: SafeArea(
              child: StatefulBuilder(
                builder: (contexto, refazer) => ListView(
                  padding: const EdgeInsets.fromLTRB(16, 12, 16, 24),
                  children: [
                    Row(
                      children: [
                        Expanded(
                          child: Semantics(
                            header: true,
                            child: Text(
                              '$nome / TO',
                              style: sans(
                                19,
                                cor: Cerrado.texto,
                                peso: FontWeight.w700,
                                altura: 1.3,
                              ),
                            ),
                          ),
                        ),
                        OutlinedButton(
                          autofocus: true,
                          onPressed: () => Navigator.pop(contexto),
                          style: botaoLeve(),
                          child: const Text('Fechar'),
                        ),
                      ],
                    ),
                    Wrap(
                      spacing: 14,
                      children: [
                        BotaoSalvar(
                          _favoritos,
                          Favoritos.municipio(nome),
                          nome,
                        ),
                        _folha(nome),
                        AcaoTexto('Abrir em página inteira', () {
                          Navigator.pop(contexto);
                          _escolher(nome);
                        }),
                      ],
                    ),
                    Semantics(
                      container: true,
                      explicitChildNodes: true,
                      label: 'Ficha de $nome',
                      child: _ficha(
                        nome,
                        inv,
                        rotulos,
                        refazer: () => refazer(() {}),
                      ),
                    ),
                  ],
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }

  Widget _ficha(
    String nome,
    Investimento inv,
    Map<String, String> rotulos, {
    VoidCallback? refazer,
  }) {
    final reg = inv.de(nome);
    final emendas = [...?reg?.emendas, ...?reg?.impedidas];
    final idsEmendas = {for (final o in emendas) o['id']};
    final base = '/territorial/municipalities/${Uri.encodeComponent(nome)}';
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        BlocosView([
          Secao('Emendas registradas para $nome (${emendas.length})'),
          Paragrafo(
            [
              if (reg == null)
                'A base não tem emenda com este município indicado. Isso não '
                    'quer dizer que ele não recebeu dinheiro.'
              else ...[
                if (reg.quantidade > 0)
                  'Valor registrado: ${brl(reg.valor)} em ${reg.quantidade} '
                      '${reg.quantidade == 1 ? 'emenda' : 'emendas'}.',
                if (reg.impedidas.isNotEmpty)
                  '${reg.impedidas.length} '
                      '${reg.impedidas.length == 1 ? 'impedida, fora' : 'impedidas, fora'} '
                      'da conta.',
                'Emenda indicada não é emenda paga, nem obra entregue.',
              ],
            ].join(' '),
          ),
        ]),
        for (final o in emendas)
          CartaoOportunidade(o, key: ValueKey(o['id']), favoritos: _favoritos),
        const SizedBox(height: 8),
        _carregar('$base/opportunities', (d) {
          final m = mapa(d['municipio']);
          final f = mapa(d['fomento_roteado']);
          final parcial = m['dados_parciais'] == true;
          ListaSelos linhas(String titulo, String chave) => ListaSelos(titulo, [
            for (final l in lista(f[chave]).map(mapa).take(6))
              ItemSelo(
                texto(l['titulo'], texto(l['programa'])),
                selo: texto(l['categoria']),
                tom: Tom.info,
                detalhes: [texto(l['orgao_operador'])],
                link: texto(l['url_oficial']),
              ),
          ]);
          final oport = [
            for (final o in lista(d['oportunidades']).map(mapa))
              if (!idsEmendas.contains(o['id'])) o,
          ];
          return Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              BlocosView([
                Paragrafo(
                  [
                    'Região: ${texto(m['regiao'], '—')} · PNDR: '
                        '${parcial ? 'não auditado' : texto(m['tipologia_pndr'], '—')}',
                    'FNO: ${parcial
                        ? 'apenas dados do IBGE'
                        : m['prioritario_fno'] == true
                        ? 'município prioritário'
                        : 'polo FNO'}',
                    if (lista(m['incentivos_estaduais']).isNotEmpty)
                      'Incentivos: ${lista(m['incentivos_estaduais']).join(', ')}',
                    inv.linha(nome),
                  ].join('\n'),
                  titulo: texto(m['nome'], nome),
                  tom: Tom.info,
                ),
                Paragrafo(
                  lista(m['vocacao_evidencias']).isEmpty
                      ? 'Sem registro acima da média nas fontes oficiais. Isso '
                            'não quer dizer que o município não tem atividade.'
                      : lista(m['vocacao_evidencias'])
                            .map((e) => evidenciaVocacao(mapa(e)))
                            .join('\n'),
                  titulo: 'Vocações com fonte oficial',
                ),
              ]),
              // Complemento: desligado, em falha ou sem dado, a ficha segue igual.
              Carregando(
                key: ValueKey(rotaConab(nome)),
                pedir: () => widget.ler(rotaConab(nome)),
                esquecer: () => widget.esquecer(rotaConab(nome)),
                enquanto: const SizedBox.shrink(),
                construir: FichaConab.new,
              ),
              BlocosView([
                if (lista(f['linhas_financeiras']).isNotEmpty)
                  linhas('Linhas financeiras indicadas', 'linhas_financeiras'),
                if (lista(f['capacitacao_sistema_s']).isNotEmpty)
                  linhas('Capacitação (Sistema S)', 'capacitacao_sistema_s'),
                if (oport.isNotEmpty)
                  Secao('Outras que valem para o município (${oport.length})'),
              ]),
              for (final o in oport.take(_mostrarOutras))
                CartaoOportunidade(
                  o,
                  key: ValueKey(o['id']),
                  favoritos: _favoritos,
                ),
              if (oport.length > _mostrarOutras)
                OutlinedButton(
                  onPressed: () {
                    setState(() => _mostrarOutras += 60);
                    refazer?.call();
                  },
                  style: botaoLeve(),
                  child: Text(
                    'Mostrar mais (${oport.length - _mostrarOutras} restantes)',
                  ),
                ),
              const SizedBox(height: 14),
            ],
          );
        }),
        _carregar('$base/credito-rural', (d) => BlocosView(creditoRural(d))),
      ],
    );
  }

  Widget _mapa(
    Map<String, dynamic> geo,
    Map<String, dynamic> todos,
    List<Map<String, dynamic>> recorte,
    Map<String, int> contagem,
    Investimento inv,
  ) {
    final porValor = _v.medida == 'valor';
    final porCodigo = {
      for (final m in lista(todos['municipalities']).map(mapa))
        '${m['codigo_ibge']}': m,
    };
    final noRecorte = {for (final m in recorte) '${m['codigo_ibge']}'};
    Color cor(Map<String, dynamic>? m) {
      if (m == null) return _semDado;
      final parcial = m['dados_parciais'] == true;
      return switch (_v.camada) {
        'investimento' =>
          _coresInvestimento[inv.faixa(m['nome'], porValor: porValor)],
        'regioes' => _coresRegiao[m['regiao']] ?? _semDado,
        'pndr' =>
          parcial ? _semDado : _coresPndr[m['tipologia_pndr']] ?? _semDado,
        'fno' =>
          parcial
              ? _semDado
              : m['prioritario_fno'] == true
              ? const Color(0xFF2E6F40)
              : const Color(0xFFD49B2A),
        _ => switch (contagem[semAcento(m['nome'])] ?? 0) {
          0 => const Color(0xFFE3E0D6),
          1 => const Color(0xFF8EB5CB),
          2 => const Color(0xFF4F87A5),
          _ => const Color(0xFF12425C),
        },
      };
    }

    final areas = [
      for (final f in lista(geo['features']).map(mapa))
        () {
          final p = mapa(f['properties']);
          final cod = '${p['codigo_ibge']}';
          return AreaMapa(
            texto(p['nome']),
            [
              for (final anel in lista(mapa(f['geometry'])['coordinates']))
                [
                  for (final xy in lista(anel))
                    Offset(
                      numero(lista(xy)[0]) ?? 0,
                      numero(lista(xy)[1]) ?? 0,
                    ),
                ],
            ],
            cor(porCodigo[cod]),
            apagada: !noRecorte.contains(cod),
          );
        }(),
    ];
    final nomes = {for (final m in recorte) semAcento(m['nome'])};
    final pares = [
      for (final p in inv.pares)
        if (nomes.contains(semAcento(p.municipio))) p,
    ];
    final porFaixa = List.filled(_coresInvestimento.length, 0);
    for (final m in porCodigo.values) {
      porFaixa[inv.faixa(m['nome'], porValor: porValor)]++;
    }
    final legenda = switch (_v.camada) {
      'investimento' => [
        for (final (i, cor) in _coresInvestimento.indexed)
          (
            '${(porValor ? rotulosValor : rotulosQuantidade)[i]}: '
                '${porFaixa[i]} ${porFaixa[i] == 1 ? 'município' : 'municípios'}',
            cor,
          ),
      ],
      'regioes' => [for (final e in _coresRegiao.entries) (e.key, e.value)],
      'pndr' => [
        for (final e in _coresPndr.entries) (e.key, e.value),
        ('Não auditado', _semDado),
      ],
      'fno' => const [
        ('Prioritário FNO (até 100%)', Color(0xFF2E6F40)),
        ('Polo FNO (80%)', Color(0xFFD49B2A)),
        ('Apenas IBGE', _semDado),
      ],
      _ => const [
        ('Nenhuma oportunidade própria', Color(0xFFE3E0D6)),
        ('1 oportunidade', Color(0xFF8EB5CB)),
        ('2 oportunidades', Color(0xFF4F87A5)),
        ('3 ou mais', Color(0xFF12425C)),
      ],
    };
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Semantics(
          container: true,
          child: MergeSemantics(
            child: InkWell(
              onTap: () => setState(() => _verAutores = !_verAutores),
              child: Row(
                children: [
                  Checkbox(
                    value: _verAutores,
                    onChanged: (v) => setState(() => _verAutores = v ?? false),
                    activeColor: Cerrado.vereda,
                    materialTapTargetSize: MaterialTapTargetSize.padded,
                  ),
                  Expanded(
                    child: Text(
                      'Mostrar autores das emendas no mapa',
                      style: sans(
                        14,
                        cor: Cerrado.texto,
                        peso: FontWeight.w600,
                      ),
                    ),
                  ),
                ],
              ),
            ),
          ),
        ),
        MapaMunicipios(
          areas: areas,
          selecionado: _v.municipio,
          aoTocar: _escolher,
          pares: _verAutores ? pares : const [],
        ),
        const SizedBox(height: 10),
        Text(switch (_v.camada) {
          'investimento' =>
            porValor
                ? 'Cor: valor das emendas registradas para o município.'
                : 'Cor: quantas emendas a base registra para o município.',
          'regioes' => 'Cor: região de planejamento do estado.',
          'pndr' =>
            'Cor: classe na Política Nacional de Desenvolvimento Regional '
                '(PNDR), por renda e crescimento.',
          'fno' =>
            'Cor: prioridade no Fundo Constitucional de Financiamento do '
                'Norte (FNO).',
          _ =>
            'Cor: quantas oportunidades citam o município, em qualquer '
                'situação. As que valem para todo o Tocantins não entram.',
        }, style: sans(13, cor: Cerrado.texto, altura: 1.5)),
        const SizedBox(height: 6),
        LegendaCores(legenda),
        const SizedBox(height: 10),
        if (_verAutores) const LegendaMarcas(),
        const SizedBox(height: 6),
        Text(
          'Mais claro: fora dos filtros. Toque em um município, ou escolha na '
          'lista, para ver a ficha.',
          style: sans(13, cor: Cerrado.textoSuave, altura: 1.5),
        ),
        if (pares.isNotEmpty) ...[
          const SizedBox(height: 16),
          BlocosView([Secao('Autores no mapa (${pares.length})')]),
          Theme(
            data: _camposAltos(context),
            child: ListaAutores(pares, aoAbrir: (p) => _escolher(p.municipio)),
          ),
        ],
      ],
    );
  }
}

class AreaMapa {
  const AreaMapa(this.nome, this.aneis, this.cor, {this.apagada = false});

  final String nome;
  final List<List<Offset>> aneis;
  final Color cor;
  final bool apagada;
}

class MapaMunicipios extends StatefulWidget {
  const MapaMunicipios({
    super.key,
    required this.areas,
    required this.selecionado,
    required this.aoTocar,
    this.pares = const [],
  });

  final List<AreaMapa> areas;
  final String? selecionado;
  final ValueChanged<String> aoTocar;

  /// Autores a marcar sobre as cores.
  final List<ParInvestimento> pares;

  @override
  State<MapaMunicipios> createState() => _MapaMunicipiosState();
}

class _MapaMunicipiosState extends State<MapaMunicipios> {
  /// Municípios aproximados; vazio mostra o estado inteiro.
  var _perto = <String>{};

  @override
  Widget build(BuildContext context) => Column(
    crossAxisAlignment: CrossAxisAlignment.start,
    children: [
      if (_perto.isNotEmpty)
        Padding(
          padding: const EdgeInsets.only(bottom: 8),
          child: BotaoVoltar(
            'o mapa inteiro',
            () => setState(() => _perto = {}),
          ),
        ),
      LayoutBuilder(builder: _mapa),
    ],
  );

  static Rect? _caixa(Iterable<Offset> pontos) {
    if (pontos.isEmpty) return null;
    var x0 = double.infinity, y0 = double.infinity;
    var x1 = -double.infinity, y1 = -double.infinity;
    for (final p in pontos) {
      x0 = math.min(x0, p.dx);
      x1 = math.max(x1, p.dx);
      y0 = math.min(y0, p.dy);
      y1 = math.max(y1, p.dy);
    }
    return Rect.fromLTRB(x0, y0, x1, y1);
  }

  Widget _mapa(BuildContext context, BoxConstraints c) {
    final areas = widget.areas;
    final estado = _caixa(areas.expand((a) => a.aneis).expand((r) => r));
    if (estado == null) return const SizedBox();
    final centros = {
      for (final a in areas)
        if (a.aneis.isNotEmpty) semAcento(a.nome): _centro(a.aneis.first),
    };
    var vista = _caixa([for (final m in _perto) ?centros[semAcento(m)]]);
    // Municípios vizinhos ainda precisam de contexto em volta.
    vista = vista == null
        ? estado
        : Rect.fromCenter(
            center: vista.center,
            width: math.max(vista.width * 1.5, 0.5),
            height: math.max(vista.height * 1.5, 0.5),
          );
    // Graus de longitude encolhem com a latitude (Tocantins ≈ 9° S).
    final fx = math.cos(estado.center.dy * math.pi / 180);
    final altura = math.min(600.0, c.maxWidth * 1.45);
    // Folga para o marcador da borda (48 px) caber inteiro na moldura.
    final folga = widget.pares.isEmpty ? 16 : tamanhoMarca + 8;
    final escala = math.min(
      (c.maxWidth - folga) / (vista.width * fx),
      (altura - folga) / vista.height,
    );
    final meio = vista.center;
    Offset naTela(Offset p) => Offset(
      c.maxWidth / 2 + (p.dx - meio.dx) * fx * escala,
      altura / 2 - (p.dy - meio.dy) * escala,
    );
    final formas = [
      for (final a in areas)
        Path()
          ..fillType = PathFillType.evenOdd
          ..addPolygons([
            for (final anel in a.aneis) [for (final p in anel) naTela(p)],
          ]),
    ];
    final tamanho = Size(c.maxWidth, altura);
    return Container(
      height: altura,
      decoration: BoxDecoration(
        color: Cerrado.papel,
        border: Border.all(color: Cerrado.borda),
        borderRadius: Raio.m,
      ),
      clipBehavior: Clip.antiAlias,
      child: Stack(
        children: [
          Semantics(
            image: true,
            label:
                'Mapa dos municípios do Tocantins. A lista abaixo traz a mesma '
                'informação.',
            child: MouseRegion(
              cursor: SystemMouseCursors.click,
              child: GestureDetector(
                excludeFromSemantics: true,
                onTapUp: (d) {
                  for (var i = 0; i < areas.length; i++) {
                    if (formas[i].contains(d.localPosition)) {
                      widget.aoTocar(areas[i].nome);
                      return;
                    }
                  }
                },
                child: CustomPaint(
                  size: tamanho,
                  painter: _TerritorioPainter(
                    areas,
                    formas,
                    widget.selecionado,
                  ),
                ),
              ),
            ),
          ),
          if (widget.pares.isNotEmpty)
            Positioned.fill(
              child: CamadaMarcas(
                // Aproximar ou voltar recomeça sem grupo aberto.
                key: ValueKey(_perto.join('|')),
                pares: widget.pares,
                tamanho: tamanho,
                posicao: (m) => switch (centros[semAcento(m)]) {
                  final p? => naTela(p),
                  _ => null,
                },
                aoAbrir: (p) => widget.aoTocar(p.municipio),
                aoAproximar: (m) => setState(() => _perto = m),
              ),
            ),
        ],
      ),
    );
  }

  /// Centro de massa do contorno.
  static Offset _centro(List<Offset> anel) {
    var area = 0.0, x = 0.0, y = 0.0;
    for (var i = 0; i < anel.length; i++) {
      final a = anel[i], b = anel[(i + 1) % anel.length];
      final k = a.dx * b.dy - b.dx * a.dy;
      area += k;
      x += (a.dx + b.dx) * k;
      y += (a.dy + b.dy) * k;
    }
    return area.abs() < 1e-9 ? anel.first : Offset(x, y) / (3 * area);
  }
}

extension on Path {
  void addPolygons(List<List<Offset>> aneis) {
    for (final a in aneis) {
      addPolygon(a, true);
    }
  }
}

class _TerritorioPainter extends CustomPainter {
  _TerritorioPainter(this.areas, this.formas, this.selecionado);

  final List<AreaMapa> areas;
  final List<Path> formas;
  final String? selecionado;

  @override
  void paint(Canvas canvas, Size size) {
    final linha = Paint()
      ..style = PaintingStyle.stroke
      ..strokeWidth = 0.7
      ..color = const Color(0xFFFFFDF5);
    Path? realce;
    for (var i = 0; i < areas.length; i++) {
      final a = areas[i];
      canvas
        ..drawPath(
          formas[i],
          Paint()..color = a.cor.withValues(alpha: a.apagada ? 0.15 : 1),
        )
        ..drawPath(formas[i], linha);
      if (a.nome == selecionado) realce = formas[i];
    }
    if (realce != null) {
      canvas.drawPath(
        realce,
        Paint()
          ..style = PaintingStyle.stroke
          ..strokeWidth = 2.6
          ..color = Cerrado.texto,
      );
    }
  }

  @override
  bool shouldRepaint(_TerritorioPainter old) => true;
}
