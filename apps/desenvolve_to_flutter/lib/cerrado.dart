/// Identidade visual do Desenvolve TO: cores, cantos, sombra, texto e as peças
/// comuns das telas. Só apresentação: nenhuma regra aqui.
library;

import 'dart:ui' show SemanticsRole;

import 'package:material_ui/material_ui.dart';

/// Cores do lugar: areia (fundo), solo, vereda e rio. O dourado é só fio.
/// Os pares texto/fundo em uso são medidos em `test/identidade_test.dart`.
abstract final class Cerrado {
  /// Areia: fundo da página.
  static const papel = Color(0xFFF3F2EC);
  static const cartao = Color(0xFFFFFFFF);

  /// Faixa de apoio e trilho das barras.
  static const territorial = Color(0xFFE9E7DD);
  static const campo = Color(0xFFFFFFFF);
  static const borda = Color(0xFFC7C3B4);
  static const bordaSutil = Color(0xFFDBD8CC);

  /// Contorno de campo e botão: pelo menos 3:1 com o fundo.
  static const contorno = Color(0xFF7F796A);

  /// Fio dourado: traço fino, nunca fundo nem texto sobre claro.
  static const dourado = Color(0xFFD49B2A);
  static const douradoSuave = Color(0xFFE9C568);

  /// Solo vermelho do cerrado.
  static const solo = Color(0xFF8A3F20);
  static const vereda = Color(0xFF1B4D4F);
  static const veredaEscura = Color(0xFF123638);
  static const floresta = Color(0xFF2A6239);

  /// Azul do rio Araguaia.
  static const rio = Color(0xFF1D5B7E);
  static const alerta = Color(0xFF7A4E0A);
  static const perigo = Color(0xFFA8321A);
  static const texto = Color(0xFF231B15);
  static const textoSuave = Color(0xFF4A443A);
  static const textoApagado = Color(0xFF5F594C);

  /// Texto claro sobre a faixa de vereda.
  static const claro = Color(0xFFF7F5EC);
  static const claroSuave = Color(0xFFCBD6D0);

  /// Contorno do foco do teclado sobre fundo claro.
  static const foco = solo;
}

/// Cantos: barra e marca usam `p`; campo, botão e superfície usam `m`.
abstract final class Raio {
  static const p = BorderRadius.all(Radius.circular(2));
  static const m = BorderRadius.all(Radius.circular(4));
}

/// Só o que passa por cima da página tem sombra. O resto se separa por fio.
abstract final class Sombra {
  static const flutua = [
    BoxShadow(color: Color(0x33123638), blurRadius: 16, offset: Offset(0, 6)),
  ];
}

TextStyle sans(
  double tamanho, {
  Color cor = Cerrado.textoApagado,
  FontWeight peso = FontWeight.w400,
  double altura = 1.6,
  double espaco = 0,
}) => TextStyle(
  fontFamily: 'PlusJakartaSans',
  fontSize: tamanho,
  color: cor,
  fontWeight: peso,
  height: altura,
  letterSpacing: espaco,
  leadingDistribution: TextLeadingDistribution.even,
);

TextStyle titulo(
  double tamanho, {
  Color cor = Cerrado.texto,
  FontWeight peso = FontWeight.w700,
  double altura = 1.6,
  double aperto = 0.015,
}) => TextStyle(
  fontFamily: 'Fraunces',
  fontSize: tamanho,
  color: cor,
  fontWeight: peso,
  height: altura,
  letterSpacing: -aperto * tamanho,
  leadingDistribution: TextLeadingDistribution.even,
);

TextStyle mono(
  double tamanho, {
  Color cor = Cerrado.texto,
  FontWeight peso = FontWeight.w500,
  double altura = 1.6,
}) => TextStyle(
  fontFamily: 'JetBrainsMono',
  fontSize: tamanho,
  color: cor,
  fontWeight: peso,
  height: altura,
  leadingDistribution: TextLeadingDistribution.even,
);

/// Números com algarismos da mesma largura, para alinhar em coluna.
TextStyle cifra(
  double tamanho, {
  Color cor = Cerrado.texto,
  FontWeight peso = FontWeight.w700,
  double altura = 1.35,
}) => sans(
  tamanho,
  cor: cor,
  peso: peso,
  altura: altura,
).copyWith(fontFeatures: const [FontFeature.tabularFigures()]);

ThemeData temaCerrado() {
  OutlineInputBorder borda(Color cor, [double largura = 1]) =>
      OutlineInputBorder(
        borderRadius: Raio.m,
        borderSide: BorderSide(color: cor, width: largura),
      );
  return ThemeData(
    useMaterial3: true,
    // Na web o padrão compacto encolhe os campos; a referência não encolhe.
    visualDensity: VisualDensity.standard,
    fontFamily: 'PlusJakartaSans',
    scaffoldBackgroundColor: Cerrado.papel,
    splashFactory: NoSplash.splashFactory,
    colorScheme: ColorScheme.fromSeed(
      seedColor: Cerrado.vereda,
      primary: Cerrado.vereda,
      surface: Cerrado.papel,
    ),
    inputDecorationTheme: InputDecorationThemeData(
      isDense: true,
      filled: true,
      fillColor: Cerrado.campo,
      hoverColor: Colors.transparent,
      contentPadding: const EdgeInsets.symmetric(
        horizontal: 13.6,
        vertical: 15,
      ),
      constraints: const BoxConstraints(minHeight: 48),
      enabledBorder: borda(Cerrado.contorno),
      focusedBorder: borda(Cerrado.foco, 3),
    ),
  );
}

/// Feixe de fios paralelos nas cores do lugar. É só linha reta: não cruza,
/// não forma trama e não reproduz peça, grafismo ou símbolo de ninguém.
class Fibras extends StatelessWidget {
  const Fibras({super.key});

  static const _fios = [
    (Cerrado.solo, 4.0, 2.0),
    (Cerrado.dourado, 1.0, 3.0),
    (Cerrado.vereda, 2.0, 2.0),
    (Cerrado.rio, 1.0, 0.0),
  ];

  @override
  Widget build(BuildContext context) => ExcludeSemantics(
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        for (final (cor, altura, vao) in _fios)
          Container(
            height: altura,
            margin: EdgeInsets.only(bottom: vao),
            color: cor,
          ),
      ],
    ),
  );
}

/// Ícone do prédio público da barra superior (viewBox 24×24).
class PredioPainter extends CustomPainter {
  const PredioPainter();

  @override
  void paint(Canvas canvas, Size size) {
    canvas.scale(size.width / 24);
    final p = Path()
      ..moveTo(4, 9)
      ..lineTo(12, 3)
      ..lineTo(20, 9)
      ..moveTo(3, 18)
      ..lineTo(21, 18);
    for (final (x, de, ate) in const [
      (5.0, 9.0, 18.0),
      (19.0, 9.0, 18.0),
      (8.0, 11.0, 16.0),
      (12.0, 11.0, 16.0),
      (16.0, 11.0, 16.0),
    ]) {
      p
        ..moveTo(x, de)
        ..lineTo(x, ate);
    }
    canvas.drawPath(
      p,
      Paint()
        ..color = Cerrado.douradoSuave
        ..style = PaintingStyle.stroke
        ..strokeWidth = 1.7
        ..strokeCap = StrokeCap.round
        ..strokeJoin = StrokeJoin.round,
    );
  }

  @override
  bool shouldRepaint(PredioPainter old) => false;
}

/// Linha institucional no alto da faixa de vereda.
class BarraGoverno extends StatelessWidget {
  const BarraGoverno({super.key});

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.symmetric(vertical: 12),
    child: Wrap(
      alignment: WrapAlignment.spaceBetween,
      crossAxisAlignment: WrapCrossAlignment.center,
      spacing: 20,
      runSpacing: 2,
      children: [
        Text.rich(
          TextSpan(
            children: [
              const WidgetSpan(
                alignment: PlaceholderAlignment.middle,
                child: Padding(
                  padding: EdgeInsets.only(right: 7),
                  child: CustomPaint(
                    size: Size.square(13),
                    painter: PredioPainter(),
                  ),
                ),
              ),
              TextSpan(
                text: 'TRIOVIA',
                style: sans(
                  12.5,
                  cor: Cerrado.douradoSuave,
                  peso: FontWeight.w700,
                  espaco: 0.6,
                ),
              ),
              const TextSpan(text: '  ferramenta de apoio à análise'),
            ],
          ),
          style: sans(12.5, cor: Cerrado.claro, peso: FontWeight.w600),
        ),
        Text(
          'Tocantins 2045 · Leitura interna pré-protocolo',
          style: sans(12.5, cor: Cerrado.claroSuave),
        ),
      ],
    ),
  );
}

/// Seção da página: título sobre um fio de vereda e conteúdo em fundo branco.
/// Fica rente à página, sem sombra.
class CartaoTrilha extends StatelessWidget {
  const CartaoTrilha({
    super.key,
    required this.titulo,
    required this.apoio,
    required this.estreito,
    required this.children,
  });

  final String titulo;
  final String apoio;
  final bool estreito;
  final List<Widget> children;

  @override
  Widget build(BuildContext context) => Container(
    margin: const EdgeInsets.only(bottom: 32),
    decoration: const BoxDecoration(
      color: Cerrado.cartao,
      border: Border(
        top: BorderSide(color: Cerrado.vereda, width: 3),
        bottom: BorderSide(color: Cerrado.borda),
      ),
    ),
    padding: estreito
        ? const EdgeInsets.fromLTRB(16, 20, 16, 24)
        : const EdgeInsets.fromLTRB(32, 28, 32, 32),
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Semantics(header: true, child: Text(titulo, style: _tituloCartao)),
        const SizedBox(height: 6),
        Text(apoio, style: sans(14, altura: 1.55)),
        const SizedBox(height: 24),
        ...children,
      ],
    ),
  );

  static const _tituloCartao = TextStyle(
    fontFamily: 'Fraunces',
    fontSize: 24,
    height: 1.25,
    letterSpacing: -0.4,
    fontWeight: FontWeight.w700,
    color: Cerrado.texto,
  );
}

/// Itens lado a lado numa faixa só, separados por fio em vez de cartão.
class FaixaEditorial extends StatelessWidget {
  const FaixaEditorial({
    super.key,
    required this.colunas,
    required this.children,
  });

  final int colunas;
  final List<Widget> children;

  static const _fio = BorderSide(color: Cerrado.borda);

  @override
  Widget build(BuildContext context) => Container(
    decoration: const BoxDecoration(
      border: Border(
        top: BorderSide(color: Cerrado.vereda, width: 2),
        bottom: _fio,
      ),
    ),
    child: Column(
      children: [
        for (var i = 0; i < children.length; i += colunas)
          Container(
            decoration: BoxDecoration(
              border: i == 0 ? null : const Border(top: _fio),
            ),
            child: IntrinsicHeight(
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  for (var c = 0; c < colunas; c++)
                    Expanded(
                      child: i + c < children.length
                          ? Container(
                              decoration: BoxDecoration(
                                border: c == 0
                                    ? null
                                    : const Border(left: _fio),
                              ),
                              padding: EdgeInsets.fromLTRB(
                                c == 0 ? 0 : 18,
                                14,
                                c == colunas - 1 ? 0 : 18,
                                14,
                              ),
                              child: children[i + c],
                            )
                          : const SizedBox(),
                    ),
                ],
              ),
            ),
          ),
      ],
    ),
  );
}

/// Volta um nível. Mesmo rótulo ("Voltar para …"), mesmo desenho e sempre no
/// alto, à esquerda do conteúdo aberto.
class BotaoVoltar extends StatelessWidget {
  const BotaoVoltar(this.destino, this.aoTocar, {super.key});

  final String destino;
  final VoidCallback aoTocar;

  @override
  Widget build(BuildContext context) => Align(
    alignment: Alignment.centerLeft,
    child: OutlinedButton.icon(
      onPressed: aoTocar,
      style: botaoLeve(),
      icon: const Icon(Icons.arrow_back, size: 18),
      label: Text('Voltar para $destino'),
    ),
  );
}

/// Contorno forte no botão que está com o foco do teclado.
ButtonStyle focoVisivel(ButtonStyle s, {Color cor = Cerrado.foco}) =>
    s.copyWith(
      side: WidgetStateProperty.resolveWith(
        (e) => e.contains(WidgetState.focused)
            ? BorderSide(color: cor, width: 3)
            : s.side?.resolve(e),
      ),
    );

ButtonStyle botaoCheio() => focoVisivel(
  cor: Cerrado.douradoSuave,
  FilledButton.styleFrom(
    backgroundColor: Cerrado.vereda,
    foregroundColor: Cerrado.claro,
    side: const BorderSide(color: Cerrado.veredaEscura),
    shape: const RoundedRectangleBorder(borderRadius: Raio.m),
    minimumSize: const Size(48, 48),
    padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 9),
    visualDensity: VisualDensity.standard,
    tapTargetSize: MaterialTapTargetSize.shrinkWrap,
    textStyle: sans(14, peso: FontWeight.w700, altura: 1.25),
  ),
);

/// Linha de lista que se toca inteira: sem caixa, só o fio de quem a contém.
ButtonStyle linhaLista() => focoVisivel(
  TextButton.styleFrom(
    foregroundColor: Cerrado.vereda,
    alignment: Alignment.centerLeft,
    shape: const RoundedRectangleBorder(borderRadius: Raio.p),
    minimumSize: const Size(48, 52),
    padding: const EdgeInsets.symmetric(horizontal: 4, vertical: 8),
    textStyle: sans(13.6, peso: FontWeight.w700, altura: 1.35),
  ),
);

ButtonStyle botaoLeve() => focoVisivel(
  OutlinedButton.styleFrom(
    backgroundColor: Cerrado.cartao,
    foregroundColor: Cerrado.vereda,
    side: const BorderSide(color: Cerrado.contorno),
    shape: const RoundedRectangleBorder(borderRadius: Raio.m),
    minimumSize: const Size(48, 48),
    padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 8),
    visualDensity: VisualDensity.standard,
    tapTargetSize: MaterialTapTargetSize.shrinkWrap,
    textStyle: sans(13.2, peso: FontWeight.w700, altura: 1.25),
  ),
);

/// Abas em uma linha só. Quando não cabem, a faixa rola para o lado, com a
/// barra à mostra, e a aba ativa aparece sozinha.
class FaixaAbas extends StatefulWidget {
  const FaixaAbas({
    super.key,
    required this.nome,
    required this.rotulos,
    required this.ativa,
    required this.aoTrocar,
  });

  /// O que o leitor de tela diz sobre o conjunto.
  final String nome;
  final List<String> rotulos;
  final int ativa;
  final ValueChanged<int> aoTrocar;

  @override
  State<FaixaAbas> createState() => _FaixaAbasState();
}

class _FaixaAbasState extends State<FaixaAbas> {
  final _rolagem = ScrollController();
  final _chaveAtiva = GlobalKey();

  @override
  void initState() {
    super.initState();
    _mostrarAtiva();
  }

  @override
  void didUpdateWidget(FaixaAbas old) {
    super.didUpdateWidget(old);
    if (old.ativa != widget.ativa) _mostrarAtiva();
  }

  @override
  void dispose() {
    _rolagem.dispose();
    super.dispose();
  }

  /// Rola só a faixa; a página fica onde está.
  void _mostrarAtiva() => WidgetsBinding.instance.addPostFrameCallback((_) {
    final alvo = _chaveAtiva.currentContext?.findRenderObject();
    if (alvo != null && _rolagem.hasClients) {
      _rolagem.position.ensureVisible(alvo, alignment: 0.5);
    }
  });

  @override
  Widget build(BuildContext context) => Scrollbar(
    controller: _rolagem,
    thumbVisibility: true,
    child: SingleChildScrollView(
      controller: _rolagem,
      scrollDirection: Axis.horizontal,
      padding: const EdgeInsets.only(bottom: 10),
      child: Semantics(
        container: true,
        explicitChildNodes: true,
        role: SemanticsRole.tabBar,
        label: widget.nome,
        child: Row(
          children: [
            for (final (i, rotulo) in widget.rotulos.indexed)
              _aba(i, rotulo, i == widget.ativa),
          ],
        ),
      ),
    ),
  );

  Widget _aba(int i, String rotulo, bool ativa) => Container(
    key: ativa ? _chaveAtiva : null,
    decoration: BoxDecoration(
      border: Border(
        bottom: BorderSide(
          color: ativa ? Cerrado.vereda : Cerrado.borda,
          width: 3,
        ),
      ),
    ),
    child: MergeSemantics(
      child: Semantics(
        role: SemanticsRole.tab,
        selected: ativa,
        child: TextButton(
          onPressed: () => widget.aoTrocar(i),
          style: focoVisivel(
            TextButton.styleFrom(
              foregroundColor: ativa ? Cerrado.vereda : Cerrado.textoSuave,
              shape: const RoundedRectangleBorder(borderRadius: Raio.m),
              minimumSize: const Size(48, 48),
              padding: const EdgeInsets.symmetric(horizontal: 14),
              visualDensity: VisualDensity.standard,
              tapTargetSize: MaterialTapTargetSize.shrinkWrap,
              textStyle: sans(
                13.6,
                peso: ativa ? FontWeight.w700 : FontWeight.w600,
                altura: 1.25,
              ),
            ),
          ),
          child: Text(rotulo),
        ),
      ),
    ),
  );
}

/// Grade de colunas iguais, como o `grid` da interface anterior.
class Grade extends StatelessWidget {
  const Grade({
    super.key,
    required this.colunas,
    required this.vao,
    required this.children,
  });

  final int colunas;
  final double vao;
  final List<Widget> children;

  @override
  Widget build(BuildContext context) => Column(
    children: [
      for (var i = 0; i < children.length; i += colunas)
        Padding(
          padding: EdgeInsets.only(top: i == 0 ? 0 : vao),
          child: IntrinsicHeight(
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                for (var c = 0; c < colunas; c++) ...[
                  if (c > 0) SizedBox(width: vao),
                  Expanded(
                    child: i + c < children.length
                        ? children[i + c]
                        : const SizedBox(),
                  ),
                ],
              ],
            ),
          ),
        ),
    ],
  );
}

/// Aviso ou contexto: fio no alto e fundo de areia (ou de alerta, em erro).
class CaixaContexto extends StatelessWidget {
  const CaixaContexto({super.key, required this.child, this.erro = false});

  final Widget child;
  final bool erro;

  @override
  Widget build(BuildContext context) => Container(
    decoration: BoxDecoration(
      color: erro ? const Color(0xFFFBEFEA) : Cerrado.papel,
      border: Border(
        top: BorderSide(
          color: erro ? Cerrado.perigo : Cerrado.vereda,
          width: 2,
        ),
      ),
    ),
    padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
    child: child,
  );
}
