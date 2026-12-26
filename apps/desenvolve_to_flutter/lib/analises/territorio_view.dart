/// Observatório dos 139 municípios: indicadores do recorte, mapa, catálogo,
/// ficha do município e oportunidades de fomento.
library;

import 'dart:async';
import 'dart:math' as math;

import 'package:material_ui/material_ui.dart';

import '../cerrado.dart';
import 'blocos_view.dart';
import 'campos.dart';
import 'formato.dart';
import 'leitura.dart';
import 'painel.dart';
import 'radar.dart';
import 'radar_view.dart';
import 'territorio.dart';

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
  const TerritorioView({super.key, required this.ler, required this.esquecer});

  final Future<Map<String, dynamic>> Function(String) ler;
  final void Function(String) esquecer;

  @override
  State<TerritorioView> createState() => _TerritorioViewState();
}

class _TerritorioViewState extends State<TerritorioView> {
  var _regiao = '';
  var _tag = '';
  var _busca = '';
  var _categoria = '';
  var _camada = 3;
  var _mostrarMun = 12;
  String? _municipio;
  Timer? _espera;
  final _campoBusca = TextEditingController();
  final _chaveFicha = GlobalKey();

  @override
  void dispose() {
    _espera?.cancel();
    _campoBusca.dispose();
    super.dispose();
  }

  /// A ficha abre entre o mapa e a lista: leva a tela até ela.
  void _escolher(String nome) {
    setState(() => _municipio = nome);
    WidgetsBinding.instance.addPostFrameCallback((_) {
      final c = _chaveFicha.currentContext;
      if (c != null) Scrollable.ensureVisible(c);
    });
  }

  String _rota(String base, Map<String, String> filtros) {
    final f = {
      for (final e in filtros.entries)
        if (e.value.isNotEmpty) e.key: e.value,
    };
    return f.isEmpty ? base : '$base?${Uri(queryParameters: f).query}';
  }

  void _filtrar(void Function() mudar) => setState(() {
    mudar();
    _mostrarMun = 12;
  });

  @override
  Widget build(BuildContext context) => Column(
    crossAxisAlignment: CrossAxisAlignment.stretch,
    children: [
      _carregar(
        '/territorial/opportunities',
        (d) => ResumoRadarView(
          ResumoRadar(
            lista(d['opportunities']).map(mapa).toList(),
            mapa(d['feed']),
          ),
        ),
      ),
      _filtrosEResultado(),
    ],
  );

  Widget _filtrosEResultado() =>
      _carregar('/territorial/municipalities', (todos) {
        final rotulos = {
          for (final v in lista(todos['vocacao_taxonomia']).map(mapa))
            texto(v['id']): texto(v['label']),
        };
        return Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            const BlocosView([Secao('Ache a sua oportunidade')]),
            // Campos com 48 px de altura: alvo de toque confortável.
            Theme(
              data: Theme.of(context).copyWith(
                inputDecorationTheme: Theme.of(context).inputDecorationTheme
                    .copyWith(
                      contentPadding: const EdgeInsets.symmetric(
                        horizontal: 13.6,
                        vertical: 13,
                      ),
                      constraints: const BoxConstraints(minHeight: 50),
                    ),
              ),
              child: LayoutBuilder(
                builder: (context, c) => Grade(
                  colunas: c.maxWidth < 560 ? 1 : 2,
                  vao: 12,
                  children: [
                    CampoLista(
                      rotulo: 'Região',
                      valor: _regiao,
                      opcoes: {
                        '': 'Todas as regiões',
                        for (final r in _coresRegiao.keys) r: r,
                      },
                      aoMudar: (v) => _filtrar(() => _regiao = v),
                    ),
                    CampoLista(
                      rotulo: 'Vocação',
                      valor: _tag,
                      opcoes: {'': 'Todas as vocações', ...rotulos},
                      aoMudar: (v) => _filtrar(() => _tag = v),
                    ),
                    CampoTexto(
                      controle: _campoBusca,
                      rotulo: 'Buscar',
                      dica: 'Município ou palavra-chave',
                      aoMudar: (v) {
                        _espera?.cancel();
                        _espera = Timer(
                          const Duration(milliseconds: 450),
                          () => _filtrar(() => _busca = v.trim()),
                        );
                      },
                    ),
                    CampoLista(
                      rotulo: 'Categoria da oportunidade',
                      valor: _categoria,
                      opcoes: _categorias,
                      aoMudar: (v) => _filtrar(() => _categoria = v),
                    ),
                  ],
                ),
              ),
            ),
            const SizedBox(height: 18),
            _carregar(
              _rota('/territorial/municipalities', {
                'region': _regiao,
                'vocacao_tag': _tag,
                'search': _busca,
              }),
              (recorte) => _carregar(
                _rota('/territorial/opportunities', {
                  'categoria': _categoria,
                  'regiao': _regiao,
                  'vocacao_tag': _tag,
                  'search': _busca,
                }),
                (opps) => _conteudo(todos, recorte, opps, rotulos),
              ),
            ),
          ],
        );
      });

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
    Map<String, String> rotulos,
  ) {
    final muns = lista(recorte['municipalities']).map(mapa).toList();
    final opps = lista(dadosOpp['opportunities']).map(mapa).toList();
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
                : [_regiao, _tag, _busca, _categoria].every((f) => f.isEmpty)
                ? 'Mostrando todas as ${inteiro(opps.length)}.'
                : '${inteiro(opps.length)} com os filtros escolhidos.',
            style: sans(13.6, cor: Cerrado.texto, peso: FontWeight.w700),
          ),
        ),
        const SizedBox(height: 14),
        RadarOportunidades(opps, key: ObjectKey(dadosOpp)),
        const BlocosView([
          Secao('Mapa dos municípios'),
          Paragrafo(
            'Escolha o que as cores mostram. A lista abaixo do mapa traz a '
            'mesma informação em texto.',
          ),
        ]),
        Subabas(
          rotulos: const ['Regiões', 'PNDR', 'Prioridade FNO', 'Oportunidades'],
          ativa: _camada,
          aoTrocar: (i) => setState(() => _camada = i),
        ),
        const SizedBox(height: 12),
        _carregar(_geo, (geo) => _mapa(geo, todos, muns, contagem)),
        const SizedBox(height: 18),
        if (_municipio case final nome?)
          Semantics(
            key: _chaveFicha,
            container: true,
            liveRegion: true,
            label: 'Ficha de $nome',
            child: _ficha(nome, rotulos),
          ),
        BlocosView([Secao('Lista dos municípios (${muns.length})')]),
        if (muns.isEmpty)
          Text('Nenhum município com esses filtros.', style: sans(13.12)),
        LayoutBuilder(
          builder: (context, c) => Grade(
            colunas: (c.maxWidth / 300).floor().clamp(1, 3),
            vao: 8,
            children: [
              for (final m in muns.take(_mostrarMun))
                _municipioLista(m, contagem),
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
            Paragrafo(
              [
                for (final f in fontes.entries)
                  '${f.key.replaceAll('_', ' ')}: '
                      '${texto(mapa(f.value)['status']).replaceAll('_', ' ')} '
                      '(${cru(mapa(f.value)['itens'] ?? 0)} itens)',
              ].join(' · '),
              titulo: 'Fontes das oportunidades',
            ),
        ]),
      ],
    );
  }

  /// Mesma informação das quatro camadas do mapa, em texto e por teclado.
  Widget _municipioLista(Map<String, dynamic> m, Map<String, int> contagem) {
    final nome = texto(m['nome']);
    final ativo = nome == _municipio;
    return MergeSemantics(
      child: Semantics(
        selected: ativo,
        child: OutlinedButton(
          onPressed: () => _escolher(nome),
          style: botaoLeve(ativo: ativo),
          child: Align(
            alignment: Alignment.centerLeft,
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(nome),
                for (final l in linhasMunicipio(m, contagem))
                  Text(
                    l,
                    style: const TextStyle(
                      fontSize: 12.4,
                      fontWeight: FontWeight.w400,
                      height: 1.45,
                    ),
                  ),
              ],
            ),
          ),
        ),
      ),
    );
  }

  Widget _ficha(String nome, Map<String, String> rotulos) {
    final base = '/territorial/municipalities/${Uri.encodeComponent(nome)}';
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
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
          final oport = lista(d['oportunidades']).map(mapa).toList();
          return Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              BlocosView([
                Paragrafo(
                  [
                    'Região: ${texto(m['regiao'], '—')} · PNDR: '
                        '${parcial ? 'não auditado' : texto(m['tipologia_pndr'], '—')}',
                    'Vocação: ${texto(m['vocacao_principal'], '—')}',
                    if (lista(m['vocacao_tags']).isNotEmpty)
                      'Cadeias: ${lista(m['vocacao_tags']).map((t) => rotulos[t] ?? t).join(', ')}',
                    'FNO: ${parcial
                        ? 'apenas dados do IBGE'
                        : m['prioritario_fno'] == true
                        ? 'município prioritário'
                        : 'polo FNO'}',
                    if (lista(m['incentivos_estaduais']).isNotEmpty)
                      'Incentivos: ${lista(m['incentivos_estaduais']).join(', ')}',
                    '${cru(d['total_oportunidades'] ?? oport.length)} '
                        'oportunidade(s) para o município',
                  ].join('\n'),
                  titulo: texto(m['nome'], nome),
                  tom: Tom.info,
                ),
                if (lista(f['linhas_financeiras']).isNotEmpty)
                  linhas('Linhas financeiras indicadas', 'linhas_financeiras'),
                if (lista(f['capacitacao_sistema_s']).isNotEmpty)
                  linhas('Capacitação (Sistema S)', 'capacitacao_sistema_s'),
                if (oport.isNotEmpty) const Secao('Oportunidades do município'),
              ]),
              for (final o in oport.take(6)) CartaoOportunidade(o),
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
  ) {
    final porCodigo = {
      for (final m in lista(todos['municipalities']).map(mapa))
        '${m['codigo_ibge']}': m,
    };
    final noRecorte = {for (final m in recorte) '${m['codigo_ibge']}'};
    Color cor(Map<String, dynamic>? m) {
      if (m == null) return _semDado;
      final parcial = m['dados_parciais'] == true;
      return switch (_camada) {
        0 => _coresRegiao[m['regiao']] ?? _semDado,
        1 => parcial ? _semDado : _coresPndr[m['tipologia_pndr']] ?? _semDado,
        2 =>
          parcial
              ? _semDado
              : m['prioritario_fno'] == true
              ? const Color(0xFF2E6F40)
              : const Color(0xFFD49B2A),
        _ => switch (contagem[semAcento(m['nome'])] ?? 0) {
          0 => const Color(0xFFEAE2CE),
          1 => const Color(0xFF9CC5B3),
          2 => const Color(0xFF4A897A),
          _ => const Color(0xFF1B4D4F),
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
    final legenda = switch (_camada) {
      0 => [for (final e in _coresRegiao.entries) (e.key, e.value)],
      1 => [
        for (final e in _coresPndr.entries) (e.key, e.value),
        ('Não auditado', _semDado),
      ],
      2 => const [
        ('Prioritário FNO (até 100%)', Color(0xFF2E6F40)),
        ('Polo FNO (80%)', Color(0xFFD49B2A)),
        ('Apenas IBGE', _semDado),
      ],
      _ => const [
        ('Nenhuma oportunidade própria', Color(0xFFEAE2CE)),
        ('1 oportunidade', Color(0xFF9CC5B3)),
        ('2 oportunidades', Color(0xFF4A897A)),
        ('3 ou mais', Color(0xFF1B4D4F)),
      ],
    };
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        MapaMunicipios(
          areas: areas,
          selecionado: _municipio,
          aoTocar: _escolher,
        ),
        const SizedBox(height: 10),
        Text(switch (_camada) {
          0 => 'Cor: região de planejamento do estado.',
          1 =>
            'Cor: classe na Política Nacional de Desenvolvimento Regional '
                '(PNDR), por renda e crescimento.',
          2 =>
            'Cor: prioridade no Fundo Constitucional de Financiamento do '
                'Norte (FNO).',
          _ =>
            'Cor: quantas oportunidades citam o município, em qualquer '
                'situação. As que valem para todo o Tocantins não entram.',
        }, style: sans(12.8, cor: Cerrado.texto, altura: 1.5)),
        const SizedBox(height: 6),
        LegendaCores(legenda),
        const SizedBox(height: 6),
        Text(
          'Mais claro: fora dos filtros. Toque em um município, ou escolha na '
          'lista, para ver a ficha.',
          style: sans(12.4, cor: Cerrado.textoSuave, altura: 1.5),
        ),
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

class MapaMunicipios extends StatelessWidget {
  const MapaMunicipios({
    super.key,
    required this.areas,
    required this.selecionado,
    required this.aoTocar,
  });

  final List<AreaMapa> areas;
  final String? selecionado;
  final ValueChanged<String> aoTocar;

  @override
  Widget build(BuildContext context) => LayoutBuilder(
    builder: (context, c) {
      final pontos = areas.expand((a) => a.aneis).expand((r) => r);
      if (pontos.isEmpty) return const SizedBox();
      var x0 = double.infinity, y0 = double.infinity;
      var x1 = -double.infinity, y1 = -double.infinity;
      for (final p in pontos) {
        x0 = math.min(x0, p.dx);
        x1 = math.max(x1, p.dx);
        y0 = math.min(y0, p.dy);
        y1 = math.max(y1, p.dy);
      }
      // Graus de longitude encolhem com a latitude (Tocantins ≈ 9° S).
      final fx = math.cos((y0 + y1) / 2 * math.pi / 180);
      final altura = math.min(560.0, c.maxWidth * 1.35);
      final escala = math.min(
        (c.maxWidth - 16) / ((x1 - x0) * fx),
        (altura - 16) / (y1 - y0),
      );
      final margem = (c.maxWidth - (x1 - x0) * fx * escala) / 2;
      final formas = [
        for (final a in areas)
          Path()
            ..fillType = PathFillType.evenOdd
            ..addPolygons([
              for (final anel in a.aneis)
                [
                  for (final p in anel)
                    Offset(
                      margem + (p.dx - x0) * fx * escala,
                      8 + (y1 - p.dy) * escala,
                    ),
                ],
            ]),
      ];
      return Semantics(
        label:
            'Mapa dos municípios do Tocantins. A lista abaixo traz a mesma '
            'informação.',
        child: Container(
          height: altura,
          decoration: BoxDecoration(
            color: Cerrado.papel,
            border: Border.all(color: Cerrado.borda),
            borderRadius: BorderRadius.circular(8),
          ),
          clipBehavior: Clip.antiAlias,
          child: GestureDetector(
            onTapUp: (d) {
              for (var i = 0; i < areas.length; i++) {
                if (formas[i].contains(d.localPosition)) {
                  aoTocar(areas[i].nome);
                  return;
                }
              }
            },
            child: CustomPaint(
              size: Size(c.maxWidth, altura),
              painter: _TerritorioPainter(areas, formas, selecionado),
            ),
          ),
        ),
      );
    },
  );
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
          Paint()..color = a.cor.withValues(alpha: a.apagada ? 0.15 : 0.9),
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
