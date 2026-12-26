/// Painel com todas as análises do projeto, uma por aba, na mesma divisão da
/// interface anterior. Cada aba calcula no servidor ao ser aberta.
library;

import 'dart:async';
import 'dart:convert';

import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import '../cerrado.dart';
import 'baixar.dart';
import 'banco.dart';
import 'blocos_view.dart';
import 'dependencias_view.dart';
import 'formato.dart';
import 'insumos.dart';
import 'leitura.dart';
import 'motor.dart';
import 'navegador.dart';
import 'territorio_view.dart';

enum Aba {
  resultado('Resultado'),
  demonstrativos('Demonstrativos'),
  sensibilidade('Sensibilidade'),
  risco('Risco'),
  cenarios('E se…?'),
  banco('Leitura pré-protocolo'),
  dependencias('Dependências'),
  planilha('Planilha 14 seções'),
  efno('Mapa e-FNO (interno)'),
  liberacao('Documentos & conferência'),
  municipios('139 Municípios');

  const Aba(this.rotulo);

  final String rotulo;
}

/// Cálculo concluído: os insumos enviados e a resposta do motor.
class Calculo {
  Calculo(this.insumos, this.resultado);

  final Map<String, dynamic> insumos;
  final Map<String, dynamic> resultado;

  /// Análises já pedidas para estes insumos (some junto com o cálculo).
  final Map<String, Future<Map<String, dynamic>>> pedidos = {};
}

ButtonStyle botaoCheio() => FilledButton.styleFrom(
  backgroundColor: Cerrado.vereda,
  foregroundColor: const Color(0xFFFDF8EA),
  side: const BorderSide(color: Cerrado.veredaEscura),
  shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(6)),
  minimumSize: const Size(0, 48),
  padding: const EdgeInsets.symmetric(horizontal: 18.4, vertical: 9),
  visualDensity: VisualDensity.standard,
  tapTargetSize: MaterialTapTargetSize.shrinkWrap,
  textStyle: sans(13.44, peso: FontWeight.w700, altura: 1.25),
);

/// Contorno forte no botão que está com o foco do teclado.
ButtonStyle focoVisivel(ButtonStyle s, {Color cor = const Color(0xFFA8501A)}) =>
    s.copyWith(
      side: WidgetStateProperty.resolveWith(
        (e) => e.contains(WidgetState.focused)
            ? BorderSide(color: cor, width: 3)
            : s.side?.resolve(e),
      ),
    );

ButtonStyle botaoLeve({bool ativo = false}) => focoVisivel(
  cor: ativo ? Cerrado.douradoSuave : const Color(0xFFA8501A),
  OutlinedButton.styleFrom(
    backgroundColor: ativo ? Cerrado.vereda : Cerrado.cartao,
    foregroundColor: ativo ? const Color(0xFFFDF8EA) : Cerrado.vereda,
    side: BorderSide(color: ativo ? Cerrado.veredaEscura : Cerrado.borda),
    shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(6)),
    minimumSize: const Size(0, 48),
    padding: const EdgeInsets.symmetric(horizontal: 13, vertical: 8),
    visualDensity: VisualDensity.standard,
    tapTargetSize: MaterialTapTargetSize.shrinkWrap,
    textStyle: sans(12.8, peso: FontWeight.w700, altura: 1.25),
  ),
);

class PainelAnalises extends StatefulWidget {
  const PainelAnalises({
    super.key,
    required this.motor,
    required this.calculo,
    required this.aoCalcular,
    required this.aoAplicar,
    required this.estreito,
    this.navegador = const Navegador(),
  });

  final Motor motor;
  final Calculo? calculo;
  final Navegador navegador;

  /// Calcula o projeto com os dados do formulário.
  final Future<void> Function() aoCalcular;

  /// Adota um cenário do "E se…?" como projeto.
  final Future<void> Function(Cenario) aoAplicar;
  final bool estreito;

  @override
  State<PainelAnalises> createState() => _PainelAnalisesState();
}

class _PainelAnalisesState extends State<PainelAnalises> {
  /// O link compartilhado do Radar abre direto na aba dele.
  late final _porLink = widget.navegador.consulta['aba'] == 'municipios';
  late var _aba = _porLink ? Aba.municipios : Aba.resultado;
  var _trocou = false;
  var _demonstrativo = 0;
  var _iteracoes = 2048;

  /// Consultas que não dependem do projeto (planilha, municípios).
  final Map<String, Future<Map<String, dynamic>>> _gerais = {};

  void _abrir(Aba a) {
    if (a == _aba) return;
    if (_aba == Aba.municipios) widget.navegador.gravarConsulta(const {});
    setState(() {
      _aba = a;
      _trocou = true;
    });
  }

  Calculo get _c => widget.calculo!;

  Future<Map<String, dynamic>> _pedir(
    String rota, {
    Map<String, dynamic> extras = const {},
    String chave = '',
  }) => _c.pedidos.putIfAbsent(
    '$rota$chave',
    () => widget.motor.calcular(rota, _c.insumos, extras),
  );

  Future<Map<String, dynamic>> _ler(String rota) =>
      _gerais.putIfAbsent(rota, () => widget.motor.ler(rota));

  Widget _analise(
    String rota,
    Widget Function(Map<String, dynamic>) construir, {
    Map<String, dynamic> extras = const {},
    String chave = '',
    String aguarde = 'Calculando…',
  }) => Carregando(
    key: ValueKey((_c, rota, chave)),
    pedir: () => _pedir(rota, extras: extras, chave: chave),
    esquecer: () => _c.pedidos.remove('$rota$chave'),
    aguarde: aguarde,
    construir: construir,
  );

  Widget _consulta(
    String rota,
    Widget Function(Map<String, dynamic>) construir,
  ) => Carregando(
    key: ValueKey(rota),
    pedir: () => _ler(rota),
    esquecer: () => _gerais.remove(rota),
    construir: construir,
  );

  @override
  Widget build(BuildContext context) {
    final precisaCalculo =
        widget.calculo == null &&
        _aba != Aba.municipios &&
        _aba != Aba.planilha;
    return CartaoTrilha(
      titulo: 'Análises do projeto',
      apoio:
          'Todas as contas são recalculadas pelo motor para a minuta de '
          'conferência. '
          'Escolha uma análise para ver os números.',
      estreito: widget.estreito,
      children: [
        Wrap(
          spacing: 7,
          runSpacing: 7,
          children: [
            for (final a in Aba.values)
              Semantics(
                selected: a == _aba,
                child: OutlinedButton(
                  onPressed: () => _abrir(a),
                  style: botaoLeve(ativo: a == _aba),
                  child: Text(a.rotulo),
                ),
              ),
          ],
        ),
        const SizedBox(height: 22),
        if (precisaCalculo)
          _semCalculo()
        else
          switch (_aba) {
            Aba.resultado => _resultado(),
            Aba.demonstrativos => _demonstrativos(),
            Aba.sensibilidade => _sensibilidade(),
            Aba.risco => _risco(),
            Aba.cenarios => CenariosView(
              key: ValueKey(_c),
              motor: widget.motor,
              calculo: _c,
              aoAplicar: widget.aoAplicar,
            ),
            Aba.banco => _banco(),
            Aba.dependencias => _analise(
              '/projects/graph',
              DependenciasView.new,
              aguarde: 'Carregando mapa de dependências…',
            ),
            Aba.planilha => _consulta('/sheet-sections', PlanilhaView.new),
            Aba.efno => EfnoView(
              key: ValueKey(_c),
              motor: widget.motor,
              insumos: _c.insumos,
            ),
            Aba.liberacao => _liberacao(),
            Aba.municipios => TerritorioView(
              ler: _ler,
              esquecer: _gerais.remove,
              navegador: widget.navegador,
              rolarAoAbrir: _porLink && !_trocou,
            ),
          },
      ],
    );
  }

  Widget _semCalculo() => Column(
    crossAxisAlignment: CrossAxisAlignment.stretch,
    children: [
      CaixaContexto(
        child: Text(
          'Calcule o projeto para ver ${_aba == Aba.resultado ? 'o resultado' : '“${_aba.rotulo}”'}. '
          'Pode usar os números de exemplo.',
          style: sans(13.6, cor: Cerrado.textoSuave),
        ),
      ),
      const SizedBox(height: 14),
      Align(
        alignment: Alignment.centerLeft,
        child: FilledButton(
          onPressed: widget.aoCalcular,
          style: botaoCheio(),
          child: const Text('Calcular agora'),
        ),
      ),
    ],
  );

  Widget _resultado() {
    final r = _c.resultado;
    final v = veredito(r);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        BlocosView([
          Paragrafo(v.texto, titulo: v.titulo, tom: v.tom),
          indicadores(r),
        ]),
        Carregando(
          key: ValueKey((_c, 'politica')),
          pedir: () => _pedir('/projects/regional-policy'),
          esquecer: () => _c.pedidos.remove('/projects/regional-policy'),
          construir: (p) => BlocosView(enquadramento(r, p)),
          // O enquadramento não espera nem depende da política regional.
          enquanto: BlocosView(enquadramento(r)),
        ),
        BlocosView(retornoAvancado(r)),
        _analise(
          '/coach/insights',
          (d) => BlocosView(orientacoes(d)),
          extras: {'result': r},
          aguarde: 'Conferindo os dados do projeto…',
        ),
      ],
    );
  }

  Widget _demonstrativos() {
    final r = _c.resultado;
    final abas = <(String, List<Bloco> Function())>[
      ('DRE', () => dre(r)),
      ('Fluxo de caixa', () => fluxoDeCaixa(r)),
      ('Dívida', () => divida(r)),
      ('Usos e fontes', () => usosEFontes(r)),
      ('Solvência', () => solvencia(r)),
      ('Capital de giro', () => capitalDeGiro(r)),
      ('Tributos', () => tributos(r)),
      if (orcamentoEPessoal(r).isNotEmpty)
        ('Orçamento e pessoal', () => orcamentoEPessoal(r)),
      ('Custo de capital e auditoria', () => auditoria(r)),
    ];
    final i = _demonstrativo.clamp(0, abas.length - 1);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Subabas(
          rotulos: [for (final a in abas) a.$1],
          ativa: i,
          aoTrocar: (n) => setState(() => _demonstrativo = n),
        ),
        const SizedBox(height: 18),
        BlocosView(abas[i].$2()),
      ],
    );
  }

  Widget _sensibilidade() => _analise(
    '/projects/sensitivity',
    aguarde: 'Variando cada premissa e recalculando o projeto…',
    (d) {
      final s = sensibilidade(d);
      return Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          const BlocosView([
            Paragrafo(
              'Mostra qual premissa mais mexe no resultado quando varia de '
              '−20% a +20%. Quanto maior a barra, mais cuidado ela pede.',
              titulo: 'Análise de Sensibilidade (Diagrama de Tornado)',
            ),
          ]),
          BlocosView([s.cartoes]),
          TornadoView(s.barras),
        ],
      );
    },
  );

  Widget _risco() => Column(
    crossAxisAlignment: CrossAxisAlignment.stretch,
    children: [
      const BlocosView([
        Paragrafo(
          'Sorteia milhares de futuros possíveis para preço, insumos e ritmo '
          'de produção e mede em quantos o projeto dá lucro.',
          titulo: 'Simulação de risco de preço e ocupação (Monte Carlo)',
        ),
      ]),
      Subabas(
        rotulos: [for (final n in _opcoes) '${_milhar(n)} cenários'],
        ativa: _opcoes.indexOf(_iteracoes),
        aoTrocar: (i) => setState(() => _iteracoes = _opcoes[i]),
      ),
      const SizedBox(height: 18),
      _analise(
        '/projects/monte-carlo',
        chave: '#$_iteracoes',
        extras: {'iterations': _iteracoes, 'seed': 42},
        aguarde: 'Simulando ${_milhar(_iteracoes)} cenários…',
        (d) {
          final s = risco(d);
          return Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              BlocosView([
                s.cartoes,
                const Secao('Histograma de frequências do VPL'),
              ]),
              HistogramaView(s.barras),
            ],
          );
        },
      ),
    ],
  );

  static const _opcoes = [128, 512, 1024, 2048, 4096];
  static String _milhar(int n) => brl(n).substring(3).replaceAll(',00', '');

  Widget _banco() => Column(
    crossAxisAlignment: CrossAxisAlignment.stretch,
    children: [
      _analise(
        '/projects/credit-review',
        (d) => BlocosView(parecerDoBanco(d)),
        aguarde: 'Fazendo a leitura interna pré-protocolo…',
      ),
      const SizedBox(height: 12),
      _analise(
        '/projects/socioambiental-pre-check',
        (d) => BlocosView(socioambiental(d)),
        aguarde: 'Avaliando os critérios socioambientais…',
      ),
      const SizedBox(height: 12),
      const BlocosView([Secao('Despacho para as agências competentes')]),
      _analise(
        '/projects/agency-dispatch',
        (d) => BlocosView(roteiroAgencias(d)),
        aguarde: 'Montando o roteiro de agências…',
      ),
      const SizedBox(height: 12),
      const BlocosView([Secao('Memorial do projeto')]),
      _analise(
        '/ai/narrative-preview',
        (d) => BlocosView(memorial(d)),
        extras: {'kind': 'carta_consulta'},
        aguarde: 'Escrevendo o memorial a partir do cálculo…',
      ),
    ],
  );

  Widget _liberacao() => Column(
    crossAxisAlignment: CrossAxisAlignment.stretch,
    children: [
      BlocosView(liberacao(_c.resultado, _c.insumos)),
      _consulta(
        '/documentos/checklist',
        (d) => BlocosView(documentosPorLinha(d, _c.resultado)),
      ),
    ],
  );
}

class Subabas extends StatelessWidget {
  const Subabas({
    super.key,
    required this.rotulos,
    required this.ativa,
    required this.aoTrocar,
  });

  final List<String> rotulos;
  final int ativa;
  final ValueChanged<int> aoTrocar;

  @override
  Widget build(BuildContext context) => Wrap(
    spacing: 6,
    runSpacing: 6,
    children: [
      for (var i = 0; i < rotulos.length; i++)
        Semantics(
          selected: i == ativa,
          child: TextButton(
            onPressed: () => aoTrocar(i),
            style: focoVisivel(
              TextButton.styleFrom(
                backgroundColor: i == ativa
                    ? const Color(0x2ED49B2A)
                    : Cerrado.territorial,
                foregroundColor: i == ativa
                    ? Cerrado.texto
                    : Cerrado.textoSuave,
                shape: const StadiumBorder(),
                minimumSize: const Size(0, 48),
                padding: const EdgeInsets.symmetric(
                  horizontal: 13,
                  vertical: 6,
                ),
                visualDensity: VisualDensity.standard,
                tapTargetSize: MaterialTapTargetSize.shrinkWrap,
                textStyle: sans(12.48, peso: FontWeight.w700, altura: 1.25),
              ),
            ),
            child: Text(rotulos[i]),
          ),
        ),
    ],
  );
}

/// Espera uma resposta do motor e mostra a análise, ou o erro com "tentar de
/// novo" — a aba nunca fica em branco.
class Carregando extends StatefulWidget {
  const Carregando({
    super.key,
    required this.pedir,
    required this.esquecer,
    required this.construir,
    this.aguarde = 'Carregando…',
    this.enquanto,
  });

  final Future<Map<String, dynamic>> Function() pedir;
  final void Function() esquecer;
  final Widget Function(Map<String, dynamic>) construir;
  final String aguarde;

  /// Conteúdo exibido enquanto carrega ou se falhar (análise complementar).
  final Widget? enquanto;

  @override
  State<Carregando> createState() => _CarregandoState();
}

class _CarregandoState extends State<Carregando> {
  late var _futuro = widget.pedir();

  @override
  Widget build(BuildContext context) => FutureBuilder(
    future: _futuro,
    builder: (context, s) {
      if (s.connectionState != ConnectionState.done) {
        return widget.enquanto ?? Aguarde(widget.aguarde);
      }
      if (s.hasData) return widget.construir(s.data!);
      if (widget.enquanto case final reserva?) return reserva;
      return ErroComRetentativa('${s.error}', () {
        widget.esquecer();
        // Bloco, e não seta: `setState` recusa função que devolve Future.
        setState(() {
          _futuro = widget.pedir();
        });
      });
    },
  );
}

class Aguarde extends StatelessWidget {
  const Aguarde(this.texto, {super.key});

  final String texto;

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.symmetric(vertical: 18),
    child: Row(
      children: [
        const SizedBox.square(
          dimension: 18,
          child: CircularProgressIndicator(
            strokeWidth: 2.4,
            color: Cerrado.dourado,
          ),
        ),
        const SizedBox(width: 12),
        Expanded(child: Text(texto, style: sans(13.44))),
      ],
    ),
  );
}

class ErroComRetentativa extends StatelessWidget {
  const ErroComRetentativa(this.mensagem, this.tentar, {super.key});

  final String mensagem;
  final VoidCallback tentar;

  @override
  Widget build(BuildContext context) => CaixaContexto(
    erro: true,
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(mensagem, style: sans(13.44, cor: const Color(0xFF7C2B10))),
        const SizedBox(height: 10),
        OutlinedButton(
          onPressed: tentar,
          style: botaoLeve(),
          child: const Text('Tentar de novo'),
        ),
      ],
    ),
  );
}

// ---------------------------------------------------------------------------
// E se…?
// ---------------------------------------------------------------------------

class Cenario {
  const Cenario(
    this.preco,
    this.capacidade,
    this.custoMp,
    this.capex,
    this.financiamento,
  );

  final double preco;
  final double capacidade;
  final double custoMp;
  final double capex;
  final double financiamento;

  Map<String, dynamic> aplicar(Map<String, dynamic> base) => cenarioESe(
    base,
    preco: preco,
    capacidade: capacidade,
    custoMp: custoMp,
    capex: capex,
    financiamento: financiamento,
  );
}

class CenariosView extends StatefulWidget {
  const CenariosView({
    super.key,
    required this.motor,
    required this.calculo,
    required this.aoAplicar,
  });

  final Motor motor;
  final Calculo calculo;
  final Future<void> Function(Cenario) aoAplicar;

  @override
  State<CenariosView> createState() => _CenariosViewState();
}

class _CenariosViewState extends State<CenariosView> {
  static const _controles = [
    ('Preço de venda', 60.0, 150.0),
    ('Quantidade vendida', 50.0, 160.0),
    ('Custo da matéria-prima', 60.0, 160.0),
    ('Investimento (obras, máquinas, móveis)', 50.0, 170.0),
    ('Parte financiada pelo banco', 0.0, 100.0),
  ];

  late final _base = [
    100.0,
    100.0,
    100.0,
    100.0,
    ((numero(widget.calculo.insumos['pct_financiamento_fomento']) ?? 0.8) * 100)
        .roundToDouble(),
  ];
  late var _valores = [..._base];
  Timer? _espera;
  int _pedido = 0;
  Map<String, dynamic>? _resultado;
  String? _erro;
  bool _calculando = false;

  @override
  void dispose() {
    _espera?.cancel();
    super.dispose();
  }

  Cenario get _cenario =>
      Cenario(_valores[0], _valores[1], _valores[2], _valores[3], _valores[4]);

  void _mudar(int i, double v) {
    setState(() => _valores[i] = v);
    _espera?.cancel();
    _espera = Timer(const Duration(milliseconds: 500), _calcular);
  }

  Future<void> _calcular() async {
    final n = ++_pedido;
    setState(() {
      _calculando = true;
      _erro = null;
    });
    try {
      final r = await widget.motor.calcular(
        '/projects/evaluate',
        _cenario.aplicar(widget.calculo.insumos),
      );
      if (!mounted || n != _pedido) return;
      setState(() {
        _resultado = r;
        _calculando = false;
      });
    } on Object catch (e) {
      if (!mounted || n != _pedido) return;
      setState(() {
        _erro = 'Não foi possível simular este cenário: $e';
        _calculando = false;
        _resultado = null;
      });
    }
  }

  void _voltar() {
    _espera?.cancel();
    _pedido++;
    setState(() {
      _valores = [..._base];
      _resultado = null;
      _erro = null;
      _calculando = false;
    });
  }

  double _vpl(Map<String, dynamic> r) =>
      numero(mapa(r['indicadores_viabilidade'])['vpl_liquido_12aa_rs']) ?? 0;

  @override
  Widget build(BuildContext context) {
    final r = _resultado;
    final v = veredito(r ?? widget.calculo.resultado);
    final delta = r == null ? 0.0 : _vpl(r) - _vpl(widget.calculo.resultado);
    // O motor troca 0% pelo padrão de 80% quando vem do formulário.
    final semFinanciamento = _valores[4] == 0;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        const BlocosView([
          Paragrafo(
            'Mexa nos controles e veja o projeto recalculado. Nada muda no '
            'seu projeto até tocar em “Aplicar cenário”.',
            titulo: 'E se os números mudarem?',
          ),
        ]),
        for (var i = 0; i < _controles.length; i++) _controle(i),
        const SizedBox(height: 6),
        if (_calculando)
          const Aguarde('Recalculando cenário…')
        else if (_erro != null)
          ErroComRetentativa(_erro!, _calcular)
        else if (r != null)
          BlocosView([
            Paragrafo(
              '${delta >= 0 ? '+' : ''}${brl(delta)}',
              titulo: 'Diferença no VPL em relação ao seu projeto',
              tom: delta >= 0 ? Tom.bom : Tom.ruim,
            ),
          ]),
        BlocosView([
          Paragrafo(
            v.texto,
            titulo: r == null
                ? 'Seu projeto hoje: ${v.titulo}'
                : 'Cenário simulado: ${v.titulo}',
            tom: v.tom,
          ),
          indicadores(r ?? widget.calculo.resultado),
        ]),
        if (r != null && semFinanciamento)
          const BlocosView([
            Paragrafo(
              'Um cenário sem financiamento serve para comparar, mas não pode '
              'ser aplicado: no projeto, 0% é tratado como o padrão de 80%.',
              tom: Tom.atencao,
            ),
          ]),
        Wrap(
          spacing: 10,
          runSpacing: 10,
          children: [
            FilledButton(
              onPressed: r == null || _calculando || semFinanciamento
                  ? null
                  : () => widget.aoAplicar(_cenario),
              style: botaoCheio(),
              child: const Text('Aplicar cenário'),
            ),
            OutlinedButton(
              onPressed: _voltar,
              style: botaoLeve(),
              child: const Text('Voltar ao original'),
            ),
          ],
        ),
      ],
    );
  }

  Widget _controle(int i) {
    final (rotulo, min, max) = _controles[i];
    return Padding(
      padding: const EdgeInsets.only(bottom: 6),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Row(
            children: [
              Expanded(
                child: Text(
                  rotulo,
                  style: sans(
                    13.12,
                    cor: Cerrado.textoSuave,
                    peso: FontWeight.w600,
                  ),
                ),
              ),
              Text(
                '${_valores[i].round()}%',
                style: mono(13.6, peso: FontWeight.w700, cor: Cerrado.vereda),
              ),
            ],
          ),
          Slider(
            value: _valores[i].clamp(min, max),
            min: min,
            max: max,
            semanticFormatterCallback: (v) => '$rotulo: ${v.round()}%',
            activeColor: Cerrado.terra,
            inactiveColor: Cerrado.borda,
            onChanged: (v) => _mudar(i, v.roundToDouble()),
          ),
        ],
      ),
    );
  }
}

// ---------------------------------------------------------------------------
// Planilha e e-FNO
// ---------------------------------------------------------------------------

class PlanilhaView extends StatefulWidget {
  const PlanilhaView(this.dados, {super.key});

  final Map<String, dynamic> dados;

  @override
  State<PlanilhaView> createState() => _PlanilhaViewState();
}

class _PlanilhaViewState extends State<PlanilhaView> {
  var _secao = 0;

  @override
  Widget build(BuildContext context) {
    final secoes = lista(widget.dados['secoes']).map(mapa).toList();
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        BlocosView(ancorasPlanilha(widget.dados)),
        const BlocosView([Secao('Navegador das 14 seções da planilha')]),
        Subabas(
          rotulos: [for (final s in secoes) texto(s['nome_aba_virtual'])],
          ativa: _secao,
          aoTrocar: (i) => setState(() => _secao = i),
        ),
        const SizedBox(height: 16),
        if (secoes.isNotEmpty) BlocosView(secaoPlanilha(secoes[_secao])),
      ],
    );
  }
}

class EfnoView extends StatefulWidget {
  const EfnoView({super.key, required this.motor, required this.insumos});

  final Motor motor;
  final Map<String, dynamic> insumos;

  @override
  State<EfnoView> createState() => _EfnoViewState();
}

class _EfnoViewState extends State<EfnoView> {
  bool _ocupado = false;
  bool _confirmado = false;
  FalhaDoMotor? _pendencia;
  String? _aviso;
  Map<String, dynamic>? _campos;
  String? _json;

  Future<void> _executar(Future<void> Function() acao) async {
    setState(() {
      _ocupado = true;
      _aviso = null;
      _pendencia = null;
    });
    try {
      await acao();
    } on FalhaDoMotor catch (e) {
      if (!mounted) return;
      setState(() {
        if (e.codigo == 'EFNO_CNPJ_PENDENTE') {
          _pendencia = e;
        } else {
          _aviso = e.mensagem;
        }
      });
    } finally {
      if (mounted) setState(() => _ocupado = false);
    }
  }

  String _rota(String r) => _confirmado ? '$r?confirmar_sem_cnpj=true' : r;

  Future<void> _gerar() => _executar(() async {
    final campos = await widget.motor.calcular(
      _rota('/projects/export/e-fno/campos'),
      widget.insumos,
    );
    final proposta = await widget.motor.calcular(
      _rota('/projects/export/e-fno'),
      widget.insumos,
    );
    if (!mounted) return;
    setState(() {
      _campos = campos;
      _json = const JsonEncoder.withIndent('  ').convert(proposta);
    });
  });

  void _entregar(String nome, List<int> bytes, String tipo) {
    if (!baixarArquivo(nome, bytes, tipo)) {
      setState(
        () => _aviso =
            'Neste aparelho o arquivo não é baixado pelo app. Abra o Desenvolve '
            'TO no navegador para baixar.',
      );
    }
  }

  Future<void> _planilha() => _executar(() async {
    final bytes = await widget.motor.arquivo(
      '/projects/export/xlsx',
      widget.insumos,
    );
    if (!mounted) return;
    final nome = texto(
      widget.insumos['razao_social'],
      'Projeto',
    ).replaceAll(RegExp('[^a-zA-Z0-9_-]'), '_');
    _entregar(
      'Viabilidade_DesenvolveTO_$nome.xlsx',
      bytes,
      'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    );
  });

  Future<void> _copiar(String valor, String oQue) async {
    await Clipboard.setData(ClipboardData(text: valor));
    if (!mounted) return;
    ScaffoldMessenger.of(context)
      ..hideCurrentSnackBar()
      ..showSnackBar(
        SnackBar(
          content: Text('$oQue copiado.'),
          duration: const Duration(seconds: 2),
        ),
      );
  }

  @override
  Widget build(BuildContext context) {
    final campos = lista(mapa(_campos)['campos']).map(mapa).toList();
    final abas = <String, List<Map<String, dynamic>>>{};
    for (final c in campos) {
      abas.putIfAbsent(texto(c['aba']), () => []).add(c);
    }
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        const BlocosView([
          Paragrafo(
            'Mapa de campos interno, layout não homologado: confira campo a '
            'campo antes de copiar qualquer valor para o portal e-FNO.',
            titulo: 'Mapa de campos interno (e-FNO)',
          ),
        ]),
        Wrap(
          spacing: 10,
          runSpacing: 10,
          children: [
            FilledButton(
              onPressed: _ocupado ? null : _gerar,
              style: botaoCheio(),
              child: const Text('Gerar mapa de campos'),
            ),
            if (_json case final json?)
              OutlinedButton(
                onPressed: () => _entregar(
                  'proposta_e_fno_${texto(widget.insumos['municipio'])}.json',
                  utf8.encode(json),
                  'application/json',
                ),
                style: botaoLeve(),
                child: const Text('Baixar arquivo JSON'),
              ),
            OutlinedButton(
              onPressed: _ocupado ? null : _planilha,
              style: botaoLeve(),
              child: const Text('Baixar planilha XLSX'),
            ),
          ],
        ),
        const SizedBox(height: 16),
        if (_ocupado) const Aguarde('Gerando…'),
        if (_aviso case final aviso?)
          BlocosView([Paragrafo(aviso, tom: Tom.ruim)]),
        if (_pendencia case final p?) ...[
          BlocosView([
            Paragrafo(
              [
                ...p.pendencias.map((x) => '• $x'),
                'Sem o documento real, o Banco da Amazônia recusa a proposta. '
                    'Informe o CNPJ/CPF nos ajustes técnicos ou gere só para '
                    'conferência — o arquivo sai marcado como não apto a '
                    'protocolo.',
              ].join('\n'),
              titulo: 'CNPJ/CPF pendente — risco de protocolo inválido',
              tom: Tom.atencao,
            ),
          ]),
          Align(
            alignment: Alignment.centerLeft,
            child: OutlinedButton(
              onPressed: () {
                _confirmado = true;
                _gerar();
              },
              style: botaoLeve(),
              child: const Text('Gerar só para conferência'),
            ),
          ),
        ],
        if (_campos != null) ...[
          BlocosView(checklistEfno(mapa(_campos!['checklist']))),
          BlocosView([Secao('Campos do portal (${campos.length})')]),
          for (final a in abas.entries) _abaCampos(a.key, a.value),
          if (_json case final json?) ...[
            const SizedBox(height: 10),
            Container(
              constraints: const BoxConstraints(maxHeight: 320),
              padding: const EdgeInsets.all(14),
              decoration: BoxDecoration(
                color: const Color(0xFF342916),
                borderRadius: BorderRadius.circular(8),
              ),
              child: SingleChildScrollView(
                child: Text(
                  json,
                  style: mono(11.52, cor: const Color(0xFFCDC3A3), altura: 1.5),
                ),
              ),
            ),
          ],
        ],
      ],
    );
  }

  Widget _abaCampos(String aba, List<Map<String, dynamic>> campos) => Padding(
    padding: const EdgeInsets.only(bottom: 12),
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Text(
          aba,
          style: sans(13.12, cor: Cerrado.texto, peso: FontWeight.w700),
        ),
        for (final c in campos)
          Container(
            decoration: const BoxDecoration(
              border: Border(bottom: BorderSide(color: Cerrado.bordaSutil)),
            ),
            padding: const EdgeInsets.symmetric(vertical: 5),
            child: Row(
              children: [
                Expanded(
                  child: Text(
                    texto(c['rotulo']),
                    style: sans(12.16, altura: 1.4),
                  ),
                ),
                const SizedBox(width: 10),
                Expanded(
                  child: Text(
                    texto(c['valor'], '—'),
                    style: mono(12, altura: 1.4),
                  ),
                ),
                IconButton(
                  constraints: const BoxConstraints(
                    minWidth: 48,
                    minHeight: 48,
                  ),
                  tooltip: 'Copiar ${texto(c['rotulo'])}',
                  onPressed: () =>
                      _copiar(texto(c['valor']), texto(c['rotulo'])),
                  icon: const Icon(Icons.copy, size: 16),
                  color: Cerrado.vereda,
                ),
              ],
            ),
          ),
      ],
    ),
  );
}
