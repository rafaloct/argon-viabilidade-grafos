import 'package:flutter/foundation.dart' show kIsWeb;
import 'package:material_ui/material_ui.dart';
import 'package:url_launcher/url_launcher.dart';

import 'cerrado.dart';
import 'fno.dart';

/// Interface da equipe já aberta no login (`#gestao` em static_index.html).
const rotaEquipe = '/equipe#gestao';

void main() => runApp(const DesenvolveToApp());

class DesenvolveToApp extends StatelessWidget {
  const DesenvolveToApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Desenvolve TO — Viabilidade FNO',
      debugShowCheckedModeBanner: false,
      theme: temaCerrado(),
      home: const TrilhaPage(),
    );
  }
}

/// Trilha guiada: premissas → indicadores → memorial com hash.
/// Exemplo sintético rotulado; nenhum dado real.
class TrilhaPage extends StatefulWidget {
  const TrilhaPage({super.key});

  @override
  State<TrilhaPage> createState() => _TrilhaPageState();
}

class _TrilhaPageState extends State<TrilhaPage> {
  final _investimento = TextEditingController(text: '300000');
  final _receita = TextEditingController(text: '180000');
  final _custo = TextEditingController(text: '90000');
  final _anos = TextEditingController(text: '10');
  final _juros = TextEditingController(text: '8');
  final _carencia = TextEditingController(text: '2');

  final _resultadoKey = GlobalKey();

  String? _erro;
  ({ProjetoFno projeto, String memorial, String hash})? _resultado;

  @override
  void dispose() {
    for (final c in [
      _investimento,
      _receita,
      _custo,
      _anos,
      _juros,
      _carencia,
    ]) {
      c.dispose();
    }
    super.dispose();
  }

  double _num(TextEditingController c) =>
      double.parse(c.text.replaceAll(',', '.'));

  void _calcular() {
    try {
      final projeto = ProjetoFno(
        investimento: _num(_investimento),
        receitaAnual: _num(_receita),
        custoAnual: _num(_custo),
        anos: int.parse(_anos.text),
        taxaJurosAnual: _num(_juros) / 100,
        carenciaAnos: int.parse(_carencia.text),
      );
      final m = memorialComHash(projeto);
      setState(() {
        _erro = null;
        _resultado = (projeto: projeto, memorial: m.memorial, hash: m.hash);
      });
      WidgetsBinding.instance.addPostFrameCallback((_) {
        final alvo = _resultadoKey.currentContext;
        if (alvo != null) {
          Scrollable.ensureVisible(
            alvo,
            duration: const Duration(milliseconds: 250),
          );
        }
      });
    } catch (e) {
      setState(() {
        _erro = 'Confira as premissas: $e';
        _resultado = null;
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    // Mesmo ponto de quebra da interface anterior (560 px).
    final largura = MediaQuery.sizeOf(context).width;
    final estreito = largura <= 560;
    final r = _resultado;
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
                              _premissas(estreito),
                              if (r != null) ...[
                                _indicadores(r.projeto, estreito, largura),
                                _memorial(r.memorial, r.hash, estreito),
                              ],
                            ],
                          ),
                        ),
                      ),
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
          'FNO / Banco da Amazônia, BNDES, Pronampe e Plano Tocantins 2045.',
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
        minimumSize: const Size(0, 38),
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
                'Gratuito • Oficial Governo do Tocantins',
                style: sans(
                  12.16,
                  cor: Cerrado.floresta,
                  peso: FontWeight.w700,
                ),
              ),
            ),
            const SizedBox(height: 18),
            Text(
              'Da sua ideia no cerrado ao projeto pronto para o banco — '
              'em 3 passos.',
              textAlign: TextAlign.center,
              style: titulo(32, altura: 1.25, aperto: 0.02),
            ),
            const SizedBox(height: 8),
            ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 640),
              child: Text(
                'Você responde perguntas simples, do seu jeito. A plataforma '
                'calcula os indicadores de viabilidade para o Banco da '
                'Amazônia (FNO) e monta o memorial do projeto.',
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
    const rotulos = ['Suas premissas', 'Indicadores', 'Memorial com hash'];
    final ativo = _resultado == null ? 0 : 2;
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
    return CartaoTrilha(
      titulo: 'Quais são os números do projeto?',
      apoio:
          'Preencha as premissas com valores aproximados — dá para ajustar e '
          'calcular de novo quando quiser.',
      estreito: estreito,
      children: [
        Grade(
          colunas: estreito ? 1 : 2,
          vao: 17.6,
          children: [
            _campo(
              _investimento,
              'Investimento (R\$)',
              'é a base do financiamento e da parcela.',
            ),
            _campo(
              _receita,
              'Receita anual esperada (R\$)',
              'mostra se o negócio gera caixa para pagar o banco.',
            ),
            _campo(
              _custo,
              'Custo operacional anual (R\$)',
              'é descontado da receita para saber quanto sobra no ano.',
            ),
            _campo(
              _anos,
              'Horizonte (anos)',
              'é o prazo total da análise, já com a carência.',
            ),
            _campo(
              _juros,
              'Juros do financiamento (% ao ano)',
              'define o valor da parcela anual.',
            ),
            _campo(
              _carencia,
              'Carência (anos, só juros)',
              'nesses primeiros anos o projeto paga só os juros.',
            ),
          ],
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
        const SizedBox(height: 12),
        Align(
          alignment: Alignment.centerRight,
          child: FilledButton(
            onPressed: _calcular,
            style: FilledButton.styleFrom(
              backgroundColor: Cerrado.vereda,
              foregroundColor: const Color(0xFFFDF8EA),
              side: const BorderSide(color: Cerrado.veredaEscura),
              shape: RoundedRectangleBorder(
                borderRadius: BorderRadius.circular(6),
              ),
              minimumSize: const Size(0, 38),
              padding: const EdgeInsets.symmetric(
                horizontal: 18.4,
                vertical: 9,
              ),
              visualDensity: VisualDensity.standard,
              tapTargetSize: MaterialTapTargetSize.shrinkWrap,
              textStyle: sans(13.44, peso: FontWeight.w700, altura: 1.25),
            ),
            child: const Text('Calcular viabilidade →'),
          ),
        ),
      ],
    );
  }

  Widget _indicadores(ProjetoFno p, bool estreito, double largura) {
    final taxa = tir(p);
    return CartaoTrilha(
      key: _resultadoKey,
      titulo: 'Indicadores',
      apoio: 'Resumo calculado a partir das premissas informadas.',
      estreito: estreito,
      children: [
        Grade(
          colunas: largura <= 520
              ? 1
              : largura <= 860
              ? 2
              : 3,
          vao: 16,
          children: [
            _kpi('Parcela anual (Price)', _reais(parcelaPrice(p))),
            _kpi('ICSD mínimo', _decimal(icsdMinimo(p))),
            _kpi('VPL (desconto 10% a.a.)', _reais(vpl(p))),
            _kpi(
              'TIR',
              taxa == null ? 'indefinida' : '${_decimal(taxa * 100, 1)}% a.a.',
            ),
            _kpi(
              'Monte Carlo (300 sims): P(ICSD ≥ 1)',
              '${(monteCarlo(p).probabilidadeIcsdMinimoOk * 100).toStringAsFixed(0)}%',
            ),
          ],
        ),
      ],
    );
  }

  Widget _kpi(String rotulo, String valor) => Container(
    decoration: BoxDecoration(
      color: Cerrado.cartao,
      borderRadius: BorderRadius.circular(10),
    ),
    foregroundDecoration: BoxDecoration(
      border: Border.all(color: Cerrado.bordaSutil),
      borderRadius: BorderRadius.circular(10),
    ),
    clipBehavior: Clip.antiAlias,
    child: Container(
      decoration: const BoxDecoration(
        border: Border(top: BorderSide(color: Cerrado.dourado, width: 3)),
      ),
      padding: const EdgeInsets.fromLTRB(16, 15, 16, 15),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        mainAxisAlignment: MainAxisAlignment.spaceBetween,
        children: [
          Text(
            rotulo.toUpperCase(),
            style: sans(
              11.52,
              peso: FontWeight.w700,
              altura: 1.35,
              espaco: 0.46,
            ),
          ),
          const SizedBox(height: 8),
          FittedBox(
            fit: BoxFit.scaleDown,
            child: Text(
              valor,
              style: mono(
                21,
                cor: Cerrado.floresta,
                peso: FontWeight.w700,
              ).copyWith(letterSpacing: -0.45),
            ),
          ),
        ],
      ),
    ),
  );

  Widget _memorial(String memorial, String hash, bool estreito) {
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
                memorial,
                style: mono(13.12, cor: const Color(0xFFCDC3A3)),
              ),
              const SizedBox(height: 12),
              SelectableText(
                'SHA-256: $hash',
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
          'Desenvolve TO • Governo do Estado do Tocantins • Unitins • UFT • '
          'FAPTO',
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

  Widget _campo(TextEditingController c, String rotulo, String porque) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        // O rótulo visual fica fora do campo; o leitor de tela o recebe no
        // próprio campo.
        ExcludeSemantics(
          child: Text(
            rotulo,
            style: sans(13.44, cor: Cerrado.textoSuave, peso: FontWeight.w600),
          ),
        ),
        const SizedBox(height: 5.6),
        Semantics(
          label: rotulo,
          child: TextField(
            controller: c,
            keyboardType: const TextInputType.numberWithOptions(decimal: true),
            style: sans(14.72, cor: Cerrado.texto, altura: 1.25),
          ),
        ),
        const SizedBox(height: 7),
        Text.rich(
          TextSpan(
            children: [
              TextSpan(
                text: 'Por que perguntamos: ',
                style: sans(
                  11.84,
                  cor: Cerrado.terra,
                  peso: FontWeight.w700,
                  altura: 1.45,
                ),
              ),
              TextSpan(text: porque),
            ],
          ),
          style: sans(11.84, altura: 1.45),
        ),
      ],
    );
  }

  String _decimal(double v, [int casas = 2]) =>
      v.toStringAsFixed(casas).replaceAll('.', ',');

  /// Moeda no padrão brasileiro, como na interface anterior: R$ 1.234,56.
  String _reais(double v) {
    final partes = v.abs().toStringAsFixed(2).split('.');
    final inteiro = partes[0].replaceAllMapped(
      RegExp(r'(\d)(?=(\d{3})+$)'),
      (m) => '${m[1]}.',
    );
    return '${v < 0 ? '-' : ''}R\$ $inteiro,${partes[1]}';
  }
}
