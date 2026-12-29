import 'dart:async';
import 'dart:convert';

import 'package:flutter/foundation.dart' show kIsWeb;
import 'package:material_ui/material_ui.dart';
import 'package:url_launcher/url_launcher.dart';

import 'analises/baixar.dart';
import 'analises/banco.dart' show situacaoPreProtocolo;
import 'analises/blocos_view.dart';
import 'analises/cadeias.dart';
import 'analises/formato.dart';
import 'analises/formulario_view.dart';
import 'analises/insumos.dart';
import 'analises/leitura.dart' show Paragrafo, Tom, tirTexto, tmaPct;
import 'analises/memoria_csv.dart';
import 'analises/memorial.dart';
import 'analises/motor.dart';
import 'analises/navegador.dart';
import 'analises/painel.dart';
import 'analises/radar_page.dart';
import 'cerrado.dart';

/// Interface da equipe já aberta no login (`#gestao` em static_index.html).
const rotaEquipe = '/equipe#gestao';

void main() => runApp(const DesenvolveToApp());

class DesenvolveToApp extends StatelessWidget {
  const DesenvolveToApp({
    super.key,
    this.motor,
    this.navegador = const Navegador(),
  });

  /// Motor de cálculo; os testes passam um com respostas gravadas.
  final Motor? motor;
  final Navegador navegador;

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Desenvolve TO — Viabilidade FNO',
      debugShowCheckedModeBanner: false,
      theme: temaCerrado(),
      home: _Inicio(motor: motor, navegador: navegador),
    );
  }
}

/// As duas telas públicas: o projeto e o Radar. O formulário fica vivo
/// enquanto a pessoa olha o mapa, para nada digitado se perder.
class _Inicio extends StatefulWidget {
  const _Inicio({required this.motor, required this.navegador});

  final Motor? motor;
  final Navegador navegador;

  @override
  State<_Inicio> createState() => _InicioState();
}

class _InicioState extends State<_Inicio> {
  late final _motor = widget.motor ?? Motor();
  final _trilha = GlobalKey<_TrilhaPageState>();
  final _consultas = <String, Future<Map<String, dynamic>>>{};

  /// O link compartilhado do Radar abre direto nele.
  late var _radar = widget.navegador.consulta['aba'] == 'municipios';

  void _aoProjeto([String municipio = '']) {
    widget.navegador.gravarConsulta(const {});
    setState(() => _radar = false);
    if (municipio.isNotEmpty) {
      _trilha.currentState?.escolherMunicipio(municipio);
    }
  }

  @override
  Widget build(BuildContext context) => Stack(
    children: [
      Visibility(
        visible: !_radar,
        maintainState: true,
        child: ExcludeFocus(
          excluding: _radar,
          child: TrilhaPage(
            key: _trilha,
            motor: _motor,
            aoRadar: () => setState(() => _radar = true),
          ),
        ),
      ),
      if (_radar)
        RadarPage(
          ler: (rota) => _consultas.putIfAbsent(rota, () => _motor.ler(rota)),
          esquecer: _consultas.remove,
          navegador: widget.navegador,
          aoProjeto: _aoProjeto,
          aoEquipe: _abrirEquipe,
        ),
    ],
  );
}

Future<void> _abrirEquipe() async {
  // Na web, /equipe é a interface completa (login/processos/proposals)
  // servida pelo mesmo FastAPI; fora da web não há rota relativa.
  final uri = kIsWeb
      ? Uri.base.resolve(rotaEquipe)
      : Uri.parse('https://desenvolveto.ipexdesenvolvimento.cloud$rotaEquipe');
  await launchUrl(uri, webOnlyWindowName: '_self');
}

/// Trilha guiada: dados do projeto → análises do motor → memorial com hash.
/// Abre com um exemplo sintético rotulado; nenhum dado real.
class TrilhaPage extends StatefulWidget {
  const TrilhaPage({super.key, required this.motor, required this.aoRadar});

  final Motor motor;
  final VoidCallback aoRadar;

  @override
  State<TrilhaPage> createState() => _TrilhaPageState();
}

class _TrilhaPageState extends State<TrilhaPage> {
  Motor get _motor => widget.motor;
  final _formulario = Formulario();
  final _formularioKey = GlobalKey<FormularioViewState>();
  final _premissasKey = GlobalKey();
  final _resultadoKey = GlobalKey();
  final _memorialKey = GlobalKey();

  List<Map<String, dynamic>> _modelos = const [];
  var _temConab = false;
  Calculo? _calculo;
  Map<String, dynamic>? _previa;
  String? _erro;
  bool _calculando = false;

  /// Passo ativo do trilho (0 = Dados, 1 = Análises, 2 = Memorial com hash).
  int _passoAtivo = 0;

  /// A página está indo para um passo tocado; a rolagem não muda o destaque.
  bool _rolandoSozinho = false;

  /// As premissas mudaram depois do último cálculo.
  bool _desatualizado = false;
  Timer? _espera;
  int _pedidoPrevia = 0;
  int _pedidoCalculo = 0;

  @override
  void initState() {
    super.initState();
    unawaited(_carregarModelos());
  }

  @override
  void dispose() {
    _espera?.cancel();
    super.dispose();
  }

  Future<void> _carregarModelos() async {
    try {
      final d = await _motor.ler('/presets/to');
      if (!mounted) return;
      setState(() {
        _modelos = lista(d['presets']).map(mapa).toList();
        _temConab = d['referencias_conab'] == true;
      });
    } on Object {
      // Sem os modelos o formulário continua completo; a lista só não aparece.
    }
  }

  /// Município escolhido no Radar.
  void escolherMunicipio(String nome) {
    _formulario['municipio'] = nome;
    _formularioKey.currentState?.sincronizar();
    _mudou();
  }

  void _mudou() {
    setState(() {
      _erro = null;
      _desatualizado = _calculo != null;
      _passoAtivo = 0;
    });
    _espera?.cancel();
    _espera = Timer(const Duration(milliseconds: 700), _atualizarPrevia);
  }

  Future<void> _atualizarPrevia() async {
    final n = ++_pedidoPrevia;
    if (_formulario.pendencia() != null) {
      setState(() => _previa = null);
      return;
    }
    Map<String, dynamic>? r;
    try {
      r = await _motor.calcular('/projects/evaluate', _formulario.insumos());
    } on Object {
      r = null; // A prévia some; o erro aparece ao calcular.
    }
    if (mounted && n == _pedidoPrevia) setState(() => _previa = r);
  }

  Future<void> _calcular({bool rolar = true}) async {
    _espera?.cancel();
    final pendencia = _formulario.pendencia();
    if (pendencia != null) {
      setState(() => _erro = pendencia);
      // “Calcular agora” fica longe do formulário: leva até o que falta.
      if (_premissasKey.currentContext case final onde?) {
        unawaited(
          Scrollable.ensureVisible(
            onde,
            alignment: 1,
            duration: const Duration(milliseconds: 300),
          ),
        );
      }
      return;
    }
    final n = ++_pedidoCalculo;
    final insumos = _formulario.insumos();
    setState(() {
      _calculando = true;
      _erro = null;
      _desatualizado = false;
    });
    try {
      final r = await _motor.calcular('/projects/evaluate', insumos);
      if (!mounted || n != _pedidoCalculo) return;
      _pedidoPrevia++;
      final mudouEnquantoCalculava =
          jsonEncode(insumos) != jsonEncode(_formulario.insumos());
      setState(() {
        _calculo = Calculo(insumos, r);
        _previa = r;
        _calculando = false;
        // Campo alterado enquanto o servidor calculava.
        _desatualizado = mudouEnquantoCalculava;
        _passoAtivo = mudouEnquantoCalculava ? 0 : 1;
      });
      if (rolar) _mostrarResultado();
    } on Object catch (e) {
      if (!mounted || n != _pedidoCalculo) return;
      setState(() {
        _erro = 'Não foi possível calcular: $e';
        _calculando = false;
        _desatualizado = _calculo != null;
      });
    }
  }

  void _rolarPara(GlobalKey chave) =>
      WidgetsBinding.instance.addPostFrameCallback((_) async {
        final alvo = chave.currentContext;
        if (alvo == null) return;
        _rolandoSozinho = true;
        await Scrollable.ensureVisible(
          alvo,
          duration: const Duration(milliseconds: 250),
        );
        _rolandoSozinho = false;
      });

  /// O destaque do trilho acompanha a seção que a pessoa está lendo.
  bool _aoRolar(ScrollUpdateNotification n) {
    // Premissa mudada: o passo é "Dados" até calcular de novo.
    if (n.depth != 0 || _rolandoSozinho || _calculo == null || _desatualizado) {
      return false;
    }
    // Linha de leitura: um pouco abaixo do trilho fixo.
    final linha = n.metrics.viewportDimension * .35;
    var passo = 0;
    for (final (i, chave) in [_resultadoKey, _memorialKey].indexed) {
      final caixa = chave.currentContext?.findRenderObject();
      if (caixa is RenderBox &&
          caixa.attached &&
          caixa.localToGlobal(Offset.zero).dy <= linha) {
        passo = i + 1;
      }
    }
    if (n.metrics.extentAfter < 1 && n.metrics.extentBefore > 0) passo = 2;
    if (passo != _passoAtivo) setState(() => _passoAtivo = passo);
    return false;
  }

  void _mostrarResultado() => _rolarPara(_resultadoKey);

  void _irParaPasso(int passo) {
    if (passo > 0 && _calculo == null) return;
    setState(() => _passoAtivo = passo);
    switch (passo) {
      case 0:
        _rolarPara(_premissasKey);
      case 1:
        _rolarPara(_resultadoKey);
      case 2:
        _rolarPara(_memorialKey);
    }
  }

  Future<void> _aplicarCenario(Cenario c) async {
    _formulario.aplicarCenario(
      preco: c.preco,
      capacidade: c.capacidade,
      custoMp: c.custoMp,
      capex: c.capex,
      financiamento: c.financiamento,
    );
    _formularioKey.currentState?.sincronizar();
    await _calcular();
  }

  @override
  Widget build(BuildContext context) {
    // Mesmo ponto de quebra da interface anterior (560 px).
    final Size(width: largura, height: altura) = MediaQuery.sizeOf(context);
    final estreito = largura <= 560;
    final margem = estreito ? 8.0 : 20.0;
    // Largura toda para o fundo; conteúdo de até 1200 px no centro.
    Widget centro(Widget filho) => Align(
      alignment: Alignment.topCenter,
      heightFactor: 1,
      child: ConstrainedBox(
        constraints: const BoxConstraints(maxWidth: 1200),
        child: filho,
      ),
    );
    final trilho = ColoredBox(
      color: Cerrado.ceu,
      child: centro(
        Padding(
          padding: EdgeInsets.symmetric(
            horizontal: estreito ? 16 : 20,
            vertical: 8,
          ),
          child: _passos(),
        ),
      ),
    );
    return Scaffold(
      body: SafeArea(
        child: NotificationListener<ScrollUpdateNotification>(
          onNotification: _aoRolar,
          child: CustomScrollView(
            slivers: [
              SliverToBoxAdapter(
                child: centro(
                  Padding(
                    padding: EdgeInsets.only(bottom: estreito ? 16 : 32),
                    child: _abertura(
                      estreito: estreito,
                      emLinha: largura >= 860,
                    ),
                  ),
                ),
              ),
              // Em tela baixa (celular deitado) o trilho rola com a página,
              // para não tirar espaço do formulário.
              if (altura >= 480)
                PinnedHeaderSliver(child: trilho)
              else
                SliverToBoxAdapter(child: trilho),
              SliverToBoxAdapter(
                child: centro(
                  Padding(
                    padding: EdgeInsets.fromLTRB(margem, 20, margem, 64),
                    child: _conteudo(estreito),
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _conteudo(bool estreito) => Column(
    crossAxisAlignment: CrossAxisAlignment.stretch,
    children: [
      KeyedSubtree(key: _premissasKey, child: _premissas(estreito)),
      if (_desatualizado && _calculo != null)
        const BlocosView([
          Paragrafo(
            'As análises abaixo ainda são do último cálculo. '
            'Toque em “Calcular viabilidade” para atualizar.',
            titulo: 'Você mudou as premissas',
            tom: Tom.atencao,
          ),
        ]),
      KeyedSubtree(
        key: _resultadoKey,
        child: PainelAnalises(
          motor: _motor,
          aoRadar: widget.aoRadar,
          calculo: _calculo,
          aoCalcular: () => _calcular(rolar: false),
          aoAplicar: _aplicarCenario,
          estreito: estreito,
        ),
      ),
      if (_calculo case final c?)
        KeyedSubtree(key: _memorialKey, child: _memorial(c, estreito)),
      _rodape(),
    ],
  );

  /// Marca, caminho para o Radar e a equipe, chamada e prévia do motor.
  Widget _abertura({required bool estreito, required bool emLinha}) {
    Widget ir(String nome, VoidCallback f) => TextButton(
      onPressed: f,
      style: focoVisivel(
        TextButton.styleFrom(
          foregroundColor: Cerrado.vereda,
          shape: const RoundedRectangleBorder(borderRadius: Raio.m),
          minimumSize: const Size(48, 48),
          padding: const EdgeInsets.symmetric(horizontal: 10),
          visualDensity: VisualDensity.standard,
          textStyle: sans(14, peso: FontWeight.w700, altura: 1.25),
        ),
      ),
      child: Text(nome),
    );
    final chamada = Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Semantics(
          header: true,
          child: Text(
            'Seu projeto fica de pé?',
            style: titulo(estreito ? 36 : 56, altura: 1.08, aperto: 0.03),
          ),
        ),
        const SizedBox(height: 14),
        ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 560),
          child: Text(
            'Preencha os números. O motor recalcula enquanto você digita e '
            'monta a minuta do memorial. É uma ferramenta de apoio à análise '
            'e não promete aprovação.',
            style: sans(16, cor: Cerrado.textoSuave, altura: 1.55),
          ),
        ),
      ],
    );
    return ConstrainedBox(
      constraints: const BoxConstraints(maxWidth: 1200),
      child: Padding(
        padding: EdgeInsets.fromLTRB(
          estreito ? 16 : 20,
          estreito ? 8 : 20,
          estreito ? 16 : 20,
          0,
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Row(
              children: [
                const Expanded(child: MarcaApp()),
                ir('Radar', widget.aoRadar),
                ir('Equipe', _abrirEquipe),
              ],
            ),
            SizedBox(height: estreito ? 24 : 48),
            if (emLinha)
              Row(
                crossAxisAlignment: CrossAxisAlignment.end,
                children: [
                  Expanded(flex: 3, child: chamada),
                  const SizedBox(width: 48),
                  Expanded(flex: 2, child: _previaAoVivo()),
                ],
              )
            else ...[
              chamada,
              const SizedBox(height: 24),
              _previaAoVivo(),
            ],
          ],
        ),
      ),
    );
  }

  /// Trilho de progresso: acompanha o passo ativo da jornada (Dados do projeto
  /// → Análises → Memorial com hash). Após o cálculo, Análises (passo 2) fica
  /// ativo e os três passos tornam-se navegáveis.
  Widget _passos() {
    const rotulos = ['Dados do projeto', 'Análises', 'Memorial com hash'];
    final ativo = _calculo == null
        ? 0
        : _passoAtivo.clamp(0, rotulos.length - 1);
    return Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        for (final (i, rotulo) in rotulos.indexed) ...[
          if (i > 0) const SizedBox(width: 10),
          Expanded(
            child: Builder(
              builder: (_) {
                final habilitado = i == 0 || _calculo != null;
                final estado = i < ativo
                    ? 'feito'
                    : i == ativo
                    ? 'atual'
                    : 'a seguir';
                return Semantics(
                  button: habilitado,
                  selected: i == ativo,
                  onTap: habilitado ? () => _irParaPasso(i) : null,
                  label:
                      'Passo ${i + 1} de ${rotulos.length}: $rotulo, $estado',
                  excludeSemantics: true,
                  child: InkWell(
                    onTap: habilitado ? () => _irParaPasso(i) : null,
                    borderRadius: Raio.m,
                    child: Container(
                      constraints: const BoxConstraints(minHeight: 48),
                      padding: const EdgeInsets.only(top: 8, bottom: 4),
                      decoration: BoxDecoration(
                        border: Border(
                          top: BorderSide(
                            color: i < ativo
                                ? Cerrado.floresta
                                : i == ativo
                                ? Cerrado.vereda
                                : Cerrado.contorno,
                            width: 4,
                          ),
                        ),
                      ),
                      child: Text(
                        '${i + 1}. $rotulo',
                        style: sans(
                          13,
                          altura: 1.35,
                          peso: i == ativo ? FontWeight.w700 : FontWeight.w600,
                          cor: i == ativo
                              ? Cerrado.vereda
                              : Cerrado.textoApagado,
                        ),
                      ),
                    ),
                  ),
                );
              },
            ),
          ),
        ],
      ],
    );
  }

  Widget _premissas(bool estreito) {
    final padroes = _formulario.zerosTrocadosPeloPadrao();
    final doExemplo = iguaisAoExemplo(_formulario.insumos());
    return CartaoTrilha(
      titulo: 'Quais são os números do projeto?',
      apoio:
          'Preencha com valores aproximados — dá para ajustar e calcular de '
          'novo quando quiser.',
      estreito: estreito,
      children: [
        FormularioView(
          key: _formularioKey,
          formulario: _formulario,
          modelos: _modelos,
          aoMudar: _mudou,
          lerConab: _temConab ? _motor.ler : null,
        ),
        const SizedBox(height: 20),
        CaixaContexto(
          child: Text.rich(
            TextSpan(
              children: [
                TextSpan(
                  text: doExemplo.isEmpty
                      ? 'Modelo da lista é exemplo SINTÉTICO. '
                      : 'Exemplo SINTÉTICO. Ainda são do exemplo, e não do '
                            'seu projeto: ${doExemplo.join(', ')}. ',
                  style: sans(
                    14,
                    cor: Cerrado.textoSuave,
                    peso: FontWeight.w700,
                  ),
                ),
                const TextSpan(
                  text:
                      'O resultado apoia a análise do agente financeiro '
                      'FNO/BASA e não promete aprovação de crédito.',
                ),
              ],
            ),
            style: sans(14, cor: Cerrado.textoSuave),
          ),
        ),
        if (padroes.isNotEmpty) ...[
          const SizedBox(height: 12),
          CaixaContexto(
            child: Text(
              'Zero não é aceito nestes campos; o cálculo usa o valor padrão: '
              '${padroes.join(', ')}.',
              style: sans(14, cor: Cerrado.textoSuave),
            ),
          ),
        ],
        if (_erro != null) ...[
          const SizedBox(height: 12),
          CaixaContexto(
            erro: true,
            child: Text(_erro!, style: sans(14, cor: Cerrado.perigo)),
          ),
        ],
        const SizedBox(height: 16),
        Align(
          alignment: Alignment.centerLeft,
          child: FilledButton(
            onPressed: _calculando || _formulario['regimeTributario'].isEmpty
                ? null
                : _calcular,
            style: botaoCheio(proximo: true),
            child: Text(_calculando ? 'Calculando…' : 'Calcular viabilidade →'),
          ),
        ),
        if (_formulario['regimeTributario'].isEmpty) ...[
          const SizedBox(height: 8),
          Text(pedeRegime, style: sans(14, cor: Cerrado.textoSuave)),
        ],
      ],
    );
  }

  /// Números do motor para o que está digitado agora. Antes da primeira
  /// resposta não há número nenhum na tela.
  Widget _previaAoVivo() {
    final r = _previa;
    if (r == null) {
      return Text(
        _formulario['regimeTributario'].isEmpty
            ? 'O valor do projeto aparece aqui depois que você escolher o '
                  'regime tributário, no fim do formulário.'
            : 'O valor do projeto aparece aqui quando você muda um número ou '
                  'toca em calcular.',
        style: sans(14, cor: Cerrado.textoSuave, altura: 1.5),
      );
    }
    final ind = mapa(r['indicadores_viabilidade']);
    final uf = mapa(r['usos_e_fontes']);
    final icsd = numero(mapa(r['solvencia_bancaria'])['media_icsd']) ?? 0;
    Widget dado(String nome, String valor) => Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(nome, style: rotulo()),
        Text(valor, style: cifra(15, altura: 1.4)),
      ],
    );
    return MergeSemantics(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            tmaPct(r) == null
                ? 'Prévia do VPL'
                : 'Prévia do VPL a ${dec(tmaPct(r), 0)}% ao ano',
            style: rotulo(),
          ),
          FittedBox(
            fit: BoxFit.scaleDown,
            child: Text(
              brl(ind['vpl_liquido_12aa_rs'])
                  .replaceFirst(RegExp(r',\d\d$'), ''),
              style: titulo(36, cor: Cerrado.vereda, altura: 1.2),
            ),
          ),
          const SizedBox(height: 10),
          Wrap(
            spacing: 24,
            runSpacing: 8,
            children: [
              dado('Crédito', brl(uf['financiamento_fomento_rs'])),
              dado('TIR', tirTexto(ind)),
              dado('ICSD', icsd == 0 ? '—' : '${dec(icsd)}x'),
            ],
          ),
        ],
      ),
    );
  }

  Widget _memorial(Calculo c, bool estreito) {
    final m = memorialDoCalculo(c.insumos, c.resultado);
    final produto = texto(c.insumos['produto_principal']);
    final vpl = mapa(
      c.resultado['indicadores_viabilidade'],
    )['vpl_liquido_12aa_rs'];
    return CartaoTrilha(
      titulo: 'Memorial com hash',
      apoio:
          'As mesmas premissas geram sempre o mesmo memorial e o mesmo hash.',
      estreito: estreito,
      children: [
        // Identifica o projeto; o memorial e o hash continuam só em texto.
        if (cadeiaDoProduto(produto) case final cadeia?) ...[
          MergeSemantics(
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                IconeCadeia(cadeia, tamanho: 48),
                const SizedBox(width: 12),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        produto,
                        style: sans(
                          16,
                          cor: Cerrado.texto,
                          peso: FontWeight.w700,
                          altura: 1.35,
                        ),
                      ),
                      Text(
                        'Cadeia do projeto: ${cadeia.nome}',
                        style: sans(13, cor: Cerrado.textoSuave, altura: 1.4),
                      ),
                      Text(
                        numero(vpl) == null ? 'VPL —' : 'VPL ${brl(vpl)}',
                        style: cifra(14),
                      ),
                    ],
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(height: 12),
        ],
        // Fora do texto com hash: a situação muda com os documentos juntados.
        Carregando(
          key: ValueKey((c, 'situacao')),
          pedir: () => c.pedidos.putIfAbsent(
            '/projects/credit-review',
            () => _motor.calcular('/projects/credit-review', c.insumos),
          ),
          esquecer: () => c.pedidos.remove('/projects/credit-review'),
          aguarde: 'Conferindo a situação pré-protocolo…',
          construir: (d) => BlocosView([situacaoPreProtocolo(d)]),
        ),
        Container(
          padding: const EdgeInsets.all(16),
          decoration: BoxDecoration(
            color: Cerrado.veredaEscura,
            borderRadius: Raio.m,
          ),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              SelectableText(m.memorial, style: mono(13, cor: Cerrado.claro)),
              const SizedBox(height: 12),
              SelectableText(
                'SHA-256: ${m.hash}',
                style: mono(13, cor: Cerrado.douradoSuave),
              ),
            ],
          ),
        ),
        const SizedBox(height: 12),
        Align(
          alignment: Alignment.centerLeft,
          child: OutlinedButton(
            onPressed: () => baixarArquivo(
              'memoria-de-calculo.csv',
              utf8.encode(memoriaCsv(c.insumos, c.resultado)),
              'text/csv;charset=utf-8',
            ),
            child: const Text('Baixar memória de cálculo (CSV)'),
          ),
        ),
      ],
    );
  }

  Widget _rodape() => Padding(
    padding: const EdgeInsets.fromLTRB(16, 24, 16, 0),
    child: Wrap(
      alignment: WrapAlignment.spaceBetween,
      crossAxisAlignment: WrapCrossAlignment.center,
      spacing: 24,
      runSpacing: 14,
      children: [
        const AssinaturaTrioVia(),
        Text(
          'Desenvolve TO, ferramenta de apoio à análise. Tocantins 2045.',
          style: sans(13),
        ),
      ],
    ),
  );
}
