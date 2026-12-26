import 'dart:async';
import 'dart:convert';

import 'package:flutter/foundation.dart' show kIsWeb;
import 'package:material_ui/material_ui.dart';
import 'package:url_launcher/url_launcher.dart';

import 'analises/blocos_view.dart';
import 'analises/formato.dart';
import 'analises/formulario_view.dart';
import 'analises/insumos.dart';
import 'analises/leitura.dart' show Paragrafo, Tom;
import 'analises/memorial.dart';
import 'analises/motor.dart';
import 'analises/painel.dart';
import 'cerrado.dart';

/// Interface da equipe já aberta no login (`#gestao` em static_index.html).
const rotaEquipe = '/equipe#gestao';

void main() => runApp(const DesenvolveToApp());

class DesenvolveToApp extends StatelessWidget {
  const DesenvolveToApp({super.key, this.motor});

  /// Motor de cálculo; os testes passam um com respostas gravadas.
  final Motor? motor;

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Desenvolve TO — Viabilidade FNO',
      debugShowCheckedModeBanner: false,
      theme: temaCerrado(),
      home: TrilhaPage(motor: motor),
    );
  }
}

/// Trilha guiada: dados do projeto → análises do motor → memorial com hash.
/// Abre com um exemplo sintético rotulado; nenhum dado real.
class TrilhaPage extends StatefulWidget {
  const TrilhaPage({super.key, this.motor});

  final Motor? motor;

  @override
  State<TrilhaPage> createState() => _TrilhaPageState();
}

class _TrilhaPageState extends State<TrilhaPage> {
  late final _motor = widget.motor ?? Motor();
  final _formulario = Formulario();
  final _formularioKey = GlobalKey<FormularioViewState>();
  final _resultadoKey = GlobalKey();

  List<Map<String, dynamic>> _modelos = const [];
  Calculo? _calculo;
  Map<String, dynamic>? _previa;
  String? _erro;
  bool _calculando = false;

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
      setState(() => _modelos = lista(d['presets']).map(mapa).toList());
    } on Object {
      // Sem os modelos o formulário continua completo; a lista só não aparece.
    }
  }

  void _mudou() {
    setState(() {
      _erro = null;
      _desatualizado = _calculo != null;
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
      setState(() {
        _calculo = Calculo(insumos, r);
        _previa = r;
        _calculando = false;
        // Campo alterado enquanto o servidor calculava.
        _desatualizado =
            jsonEncode(insumos) != jsonEncode(_formulario.insumos());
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

  void _mostrarResultado() => WidgetsBinding.instance.addPostFrameCallback((_) {
    final alvo = _resultadoKey.currentContext;
    if (alvo != null) {
      Scrollable.ensureVisible(
        alvo,
        duration: const Duration(milliseconds: 250),
      );
    }
  });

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
    final largura = MediaQuery.sizeOf(context).width;
    final estreito = largura <= 560;
    return Scaffold(
      body: SafeArea(
        child: SingleChildScrollView(
          child: Column(
            children: [
              BarraGoverno(estreita: estreito),
              ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 1200),
                child: Padding(
                  padding: estreito
                      ? const EdgeInsets.fromLTRB(10.4, 13.6, 10.4, 62)
                      : const EdgeInsets.fromLTRB(20, 24, 20, 72),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      _cabecalho(emLinha: largura >= 860),
                      const SizedBox(height: 24),
                      Center(
                        child: ConstrainedBox(
                          constraints: const BoxConstraints(maxWidth: 780),
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.stretch,
                            children: [
                              _chamada(),
                              const SizedBox(height: 28),
                              _passos(),
                              const SizedBox(height: 32),
                            ],
                          ),
                        ),
                      ),
                      _premissas(estreito),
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
                          calculo: _calculo,
                          aoCalcular: () => _calcular(rolar: false),
                          aoAplicar: _aplicarCenario,
                          estreito: estreito,
                        ),
                      ),
                      if (_calculo case final c?) _memorial(c, estreito),
                      _rodape(),
                    ],
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _cabecalho({required bool emLinha}) {
    final marca = Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text.rich(
          TextSpan(
            text: 'Desenvolve TO ',
            children: [
              TextSpan(
                text: '— Argon Viabilidade',
                style: titulo(
                  25.6,
                  cor: Cerrado.textoApagado,
                  peso: FontWeight.w600,
                ),
              ),
            ],
          ),
          style: titulo(25.6),
        ),
        Text(
          'Viabilidade econômico-financeira de projetos para o Tocantins — '
          'FNO / Banco da Amazônia, BNDES, Pronampe e Tocantins 2045.',
          style: sans(14.72),
        ),
      ],
    );
    final equipe = OutlinedButton(
      onPressed: _abrirEquipe,
      style: OutlinedButton.styleFrom(
        foregroundColor: Cerrado.vereda,
        side: const BorderSide(color: Color(0x471B4D4F)),
        shape: const StadiumBorder(),
        minimumSize: const Size(0, 48),
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
        visualDensity: VisualDensity.standard,
        tapTargetSize: MaterialTapTargetSize.shrinkWrap,
        textStyle: sans(13.12, peso: FontWeight.w700),
      ),
      child: const Text('Acesso da equipe →'),
    );
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        if (emLinha)
          Row(
            children: [
              Expanded(child: marca),
              const SizedBox(width: 16),
              equipe,
            ],
          )
        else ...[
          marca,
          const SizedBox(height: 16),
          equipe,
        ],
        const SizedBox(height: 22.4),
        const Trancado(),
      ],
    );
  }

  Widget _chamada() {
    return CustomPaint(
      painter: const SerrasPainter(),
      child: Padding(
        padding: const EdgeInsets.fromLTRB(8, 34, 8, 8),
        child: Column(
          children: [
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 8.8, vertical: 3),
              decoration: BoxDecoration(
                color: const Color(0x1A2E6F40),
                border: Border.all(color: const Color(0x402E6F40)),
                borderRadius: BorderRadius.circular(6),
              ),
              child: Text(
                'Gratuito • TrioVia — ferramenta de apoio à análise',
                style: sans(
                  12.16,
                  cor: Cerrado.floresta,
                  peso: FontWeight.w700,
                ),
              ),
            ),
            const SizedBox(height: 18),
            Text(
              'Da sua ideia no cerrado ao projeto organizado para conferência — '
              'em 3 passos.',
              textAlign: TextAlign.center,
              style: titulo(32, altura: 1.25, aperto: 0.02),
            ),
            const SizedBox(height: 8),
            ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 640),
              child: Text(
                'Você responde perguntas simples, do seu jeito. A plataforma '
                'recalcula os indicadores pelo motor e monta a minuta do '
                'memorial para conferência, sem promessa de aprovação.',
                textAlign: TextAlign.center,
                style: sans(16),
              ),
            ),
            const SizedBox(height: 16),
            Row(
              mainAxisAlignment: MainAxisAlignment.center,
              children: [
                for (final cor in const [
                  Cerrado.terra,
                  Cerrado.dourado,
                  Cerrado.vereda,
                ])
                  Container(
                    width: 42,
                    height: 5,
                    margin: const EdgeInsets.symmetric(horizontal: 3.2),
                    decoration: BoxDecoration(
                      color: cor,
                      borderRadius: BorderRadius.circular(3),
                    ),
                  ),
              ],
            ),
          ],
        ),
      ),
    );
  }

  /// Trilho de progresso: antes do cálculo o passo 1 está ativo; depois, os
  /// dois primeiros ficam concluídos e o memorial é o passo ativo.
  Widget _passos() {
    const rotulos = ['Dados do projeto', 'Análises', 'Memorial com hash'];
    final ativo = _calculo == null ? 0 : 2;
    return Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        for (var i = 0; i < rotulos.length; i++)
          Expanded(
            child: Column(
              children: [
                Row(
                  children: [
                    Expanded(
                      child: _trilho(visivel: i > 0, feito: i <= ativo),
                    ),
                    _bolinha(i, ativo),
                    Expanded(
                      child: _trilho(
                        visivel: i < rotulos.length - 1,
                        feito: i < ativo,
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 6.4),
                Text(
                  rotulos[i],
                  textAlign: TextAlign.center,
                  style: sans(
                    11.84,
                    peso: FontWeight.w700,
                    cor: i == ativo ? Cerrado.vereda : Cerrado.textoApagado,
                  ),
                ),
              ],
            ),
          ),
      ],
    );
  }

  Widget _trilho({required bool visivel, required bool feito}) => Container(
    height: 2,
    color: !visivel
        ? Colors.transparent
        : feito
        ? Cerrado.terra
        : Cerrado.borda,
  );

  Widget _bolinha(int i, int ativo) {
    final feito = i < ativo;
    final cor = i == ativo
        ? Cerrado.vereda
        : feito
        ? Cerrado.terra
        : Cerrado.borda;
    return Container(
      width: 32,
      height: 32,
      alignment: Alignment.center,
      decoration: BoxDecoration(
        color: feito ? Cerrado.terra : Cerrado.cartao,
        shape: BoxShape.circle,
        border: Border.all(color: cor, width: 2),
        boxShadow: [
          if (i == ativo)
            const BoxShadow(color: Color(0x73D49B2A), spreadRadius: 3),
        ],
      ),
      child: Text(
        '${i + 1}',
        style: sans(
          13.6,
          altura: 1,
          peso: FontWeight.w700,
          cor: feito
              ? Colors.white
              : i == ativo
              ? Cerrado.vereda
              : Cerrado.textoApagado,
        ),
      ),
    );
  }

  Widget _premissas(bool estreito) {
    final padroes = _formulario.zerosTrocadosPeloPadrao();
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
        ),
        const SizedBox(height: 20),
        CaixaContexto(
          child: Text.rich(
            TextSpan(
              children: [
                TextSpan(
                  text: 'Exemplo SINTÉTICO. ',
                  style: sans(
                    13.6,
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
            style: sans(13.6, cor: Cerrado.textoSuave),
          ),
        ),
        if (padroes.isNotEmpty) ...[
          const SizedBox(height: 12),
          CaixaContexto(
            child: Text(
              'Zero não é aceito nestes campos; o cálculo usa o valor padrão: '
              '${padroes.join(', ')}.',
              style: sans(13.44, cor: Cerrado.textoSuave),
            ),
          ),
        ],
        if (_erro != null) ...[
          const SizedBox(height: 12),
          CaixaContexto(
            erro: true,
            child: Text(
              _erro!,
              style: sans(13.44, cor: const Color(0xFF7C2B10)),
            ),
          ),
        ],
        const SizedBox(height: 16),
        Wrap(
          alignment: WrapAlignment.spaceBetween,
          crossAxisAlignment: WrapCrossAlignment.center,
          spacing: 16,
          runSpacing: 12,
          children: [
            if (_previa case final p?) _previaAoVivo(p) else const SizedBox(),
            FilledButton(
              onPressed: _calculando ? null : _calcular,
              style: botaoCheio(),
              child: Text(
                _calculando ? 'Calculando…' : 'Calcular viabilidade →',
              ),
            ),
          ],
        ),
      ],
    );
  }

  Widget _previaAoVivo(Map<String, dynamic> r) {
    final ind = mapa(r['indicadores_viabilidade']);
    final uf = mapa(r['usos_e_fontes']);
    final icsd = numero(mapa(r['solvencia_bancaria'])['media_icsd']) ?? 0;
    return Text(
      'Prévia: crédito ${brl(uf['financiamento_fomento_rs'])} · VPL '
      '${brl(ind['vpl_liquido_12aa_rs'])} · TIR '
      '${pct(ind['tir_interna_6_anos_pct'] ?? 0, 1)} · ICSD '
      '${icsd == 0 ? '—' : '${dec(icsd)}x'}',
      style: sans(12.8, cor: Cerrado.vereda, peso: FontWeight.w600),
    );
  }

  Widget _memorial(Calculo c, bool estreito) {
    final m = memorialDoCalculo(c.insumos, c.resultado);
    return CartaoTrilha(
      titulo: 'Memorial com hash',
      apoio:
          'As mesmas premissas geram sempre o mesmo memorial e o mesmo hash.',
      estreito: estreito,
      children: [
        Container(
          padding: const EdgeInsets.all(16),
          decoration: BoxDecoration(
            color: const Color(0xFF342916),
            border: Border.all(color: const Color(0xFFD9CDAA)),
            borderRadius: BorderRadius.circular(8),
          ),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              SelectableText(
                m.memorial,
                style: mono(13.12, cor: const Color(0xFFCDC3A3)),
              ),
              const SizedBox(height: 12),
              SelectableText(
                'SHA-256: ${m.hash}',
                style: mono(13.12, cor: Cerrado.douradoSuave),
              ),
            ],
          ),
        ),
      ],
    );
  }

  Widget _rodape() {
    return Column(
      children: [
        const SizedBox(height: 35),
        Container(height: 1, color: Cerrado.borda),
        const SizedBox(height: 50),
        const Trancado(),
        const SizedBox(height: 19),
        Text(
          'Desenvolve TO • TrioVia • ferramenta de apoio à análise • '
          'Tocantins 2045',
          textAlign: TextAlign.center,
          style: sans(13.6),
        ),
        const SizedBox(height: 6.4),
        Text(
          'Feito no cerrado, para o cerrado — identidade Capim Dourado / '
          'Jalapão.',
          textAlign: TextAlign.center,
          style: sans(12.48),
        ),
      ],
    );
  }

  Future<void> _abrirEquipe() async {
    // Na web, /equipe é a interface completa (login/processos/proposals)
    // servida pelo mesmo FastAPI; fora da web não há rota relativa.
    final uri = kIsWeb
        ? Uri.base.resolve(rotaEquipe)
        : Uri.parse(
            'https://desenvolveto.ipexdesenvolvimento.cloud$rotaEquipe',
          );
    await launchUrl(uri, webOnlyWindowName: '_self');
  }
}
