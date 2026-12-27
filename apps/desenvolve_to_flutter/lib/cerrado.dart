/// Identidade visual do Desenvolve TO: cores, cantos, sombra, texto e as peças
/// comuns das telas. Só apresentação: nenhuma regra aqui.
library;

import 'dart:ui' show SemanticsRole;

import 'package:material_ui/material_ui.dart';

/// Cores oficiais da TrioVia (triovia.org/identidade-visual), no papel que
/// cada uma cumpre. Os nomes antigos do app foram mantidos. Os pares
/// texto/fundo em uso são medidos em `test/identidade_test.dart`.
abstract final class Cerrado {
  /// Fundo da tela: petróleo quase branco, sem brilho e sem peso.
  static const ceu = Color(0xFFE8F0EF);

  /// Branco nos painéis e alabastro nas faixas de apoio.
  static const papel = Color(0xFFF7F5F0);
  static const cartao = Color(0xFFFFFFFF);
  static const territorial = Color(0xFFF1EEE7);
  static const campo = Color(0xFFFFFFFF);
  static const borda = Color(0xFFDCE3E2);
  static const bordaSutil = Color(0xFFEBEFEE);

  /// Contorno de campo: pelo menos 3:1 com o fundo.
  static const contorno = Color(0xFF75848A);

  /// Golden Quartz: prazo perto e destaque sobre o escuro.
  static const dourado = Color(0xFFD99B26);
  static const douradoSuave = Color(0xFFF5B83D);

  /// Laterite Copper: o próximo passo. O tom do botão é um grau mais escuro
  /// que o da marca para a letra clara passar de 4,5:1.
  static const cobreMarca = Color(0xFFC85A17);
  static const cobre = Color(0xFFB44E12);
  static const solo = Color(0xFFA24209);

  /// Araguaia Petrole: ação comum e links; no tom mais fundo, o céu da tela.
  static const vereda = Color(0xFF0B4F59);
  static const veredaEscura = Color(0xFF041E22);
  static const veredaMedia = Color(0xFF062B31);
  static const rio = Color(0xFF116C79);

  /// Buriti Sage Green.
  static const floresta = Color(0xFF15523E);
  static const alerta = Color(0xFF7A4E0A);
  static const perigo = Color(0xFFA8321A);
  static const erro = Color(0xFFFDF0E9);
  static const texto = Color(0xFF141E22);
  static const textoSuave = Color(0xFF3A484D);
  static const textoApagado = Color(0xFF4A5A60);

  /// Texto claro sobre o céu.
  static const claro = Color(0xFFFBF9F5);
  static const claroSuave = Color(0xFFB4CDD0);

  /// Contorno do foco do teclado sobre fundo claro.
  static const foco = cobre;
}

/// Força da cor no mapa: de sem registro à faixa mais alta, na ordem de
/// `Investimento.faixa`. Um matiz só, do claro ao petróleo da marca.
abstract final class Luz {
  static const semRegistro = Color(0xFFD3DFDE);
  static const soImpedida = Color(0xFFE6C9B6);
  static const faixas = [
    semRegistro,
    soImpedida,
    Color(0xFFA5CBCB),
    Color(0xFF6CA8AC),
    Color(0xFF33808A),
    Color(0xFF0B4F59),
  ];
}

/// Cantos: marca usa `p`; campo e botão usam `m`; superfície usa `g`.
abstract final class Raio {
  static const p = BorderRadius.all(Radius.circular(6));
  static const m = BorderRadius.all(Radius.circular(12));
  static const g = BorderRadius.all(Radius.circular(20));
  static const folha = BorderRadius.vertical(top: Radius.circular(20));
}

/// Tela plana: só o que passa por cima de texto ganha uma sombra leve.
abstract final class Sombra {
  static const flutua = [
    BoxShadow(color: Color(0x1F0B4F59), blurRadius: 16, offset: Offset(0, 4)),
  ];
}

/// Tempo das passagens; zero quando o aparelho pede menos movimento.
Duration passagem(BuildContext context) =>
    MediaQuery.disableAnimationsOf(context)
    ? Duration.zero
    : const Duration(milliseconds: 350);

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
  double aperto = 0.02,
}) => TextStyle(
  fontFamily: 'SpaceGrotesk',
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

/// Rótulo de dado: JetBrains Mono miúda.
TextStyle rotulo({Color cor = Cerrado.textoApagado}) =>
    mono(12, cor: cor, altura: 1.4);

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
    scaffoldBackgroundColor: Cerrado.ceu,
    splashFactory: NoSplash.splashFactory,
    colorScheme: ColorScheme.fromSeed(
      seedColor: Cerrado.vereda,
      primary: Cerrado.vereda,
      surface: Cerrado.cartao,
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

/// Símbolo oficial da TrioVia: três vias entrelaçadas. Traçado e cores vêm
/// de `triovia-symbol.svg`; não redesenhar nem recolorir.
class SimboloPainter extends CustomPainter {
  const SimboloPainter();

  static const _partes = [
    (
      'M 96 168 C 94 186 102 206 114 218 C 122 226 134 230 142 228 '
          'C 140 220 134 208 126 198 C 114 184 104 172 96 168 Z',
      [Color(0xFFF5B83D), Color(0xFFD99B26), Color(0xFFB8821B)],
    ),
    (
      'M 88 126 C 96 108 116 88 142 80 C 168 72 192 78 204 88 '
          'C 214 96 218 106 212 118 C 204 134 184 156 162 186 '
          'C 146 208 136 226 138 238 C 140 248 150 252 162 250 '
          'C 182 246 208 214 224 182 C 230 170 236 156 238 148 L 254 154 '
          'C 250 168 240 188 228 206 C 206 242 172 268 144 266 '
          'C 122 264 108 248 108 226 C 108 206 120 184 136 162 '
          'C 158 132 178 112 184 104 C 188 98 186 94 178 92 '
          'C 160 88 138 98 116 116 C 102 128 92 144 88 156 L 72 150 '
          'C 76 138 82 126 88 126 Z',
      [Color(0xFF116C79), Color(0xFF0B4F59), Color(0xFF062B31)],
    ),
    (
      'M 62 82 C 78 72 104 68 132 74 C 160 80 186 96 208 112 L 202 126 '
          'C 180 110 156 96 130 92 C 104 88 82 92 70 102 '
          'C 60 110 56 122 60 134 C 64 148 76 160 92 170 L 84 184 '
          'C 62 170 48 152 42 132 C 36 112 44 94 62 82 Z',
      [Color(0xFFE06D27), Color(0xFFC85A17), Color(0xFFA24209)],
    ),
    (
      'M 218 80 L 252 80 C 262 108 268 140 266 172 C 264 204 252 232 238 248 '
          'L 222 234 C 234 220 244 196 246 168 C 248 142 242 114 232 94 '
          'L 218 80 Z',
      [Color(0xFF2A9471), Color(0xFF1F7A5C), Color(0xFF15523E)],
    ),
  ];

  static Path _ler(String d) {
    final t = d.split(' ');
    final p = Path();
    double n(int i) => double.parse(t[i]);
    for (var i = 0; i < t.length;) {
      switch (t[i]) {
        case 'M':
          p.moveTo(n(i + 1), n(i + 2));
          i += 3;
        case 'L':
          p.lineTo(n(i + 1), n(i + 2));
          i += 3;
        case 'C':
          p.cubicTo(n(i + 1), n(i + 2), n(i + 3), n(i + 4), n(i + 5), n(i + 6));
          i += 7;
        default:
          p.close();
          i++;
      }
    }
    return p;
  }

  static final _desenho = [for (final (d, cores) in _partes) (_ler(d), cores)];

  @override
  void paint(Canvas canvas, Size size) {
    // O desenho ocupa de 36 a 268 e de 66 a 268 na área original.
    final k = size.width / 240;
    canvas
      ..scale(k)
      ..translate(-32, -47);
    for (final (forma, cores) in _desenho) {
      final invertido = cores.first == const Color(0xFF2A9471);
      canvas.drawPath(
        forma,
        Paint()
          ..shader = LinearGradient(
            begin: invertido ? Alignment.topRight : Alignment.topLeft,
            end: invertido ? Alignment.bottomLeft : Alignment.bottomRight,
            colors: cores,
            stops: const [0, 0.55, 1],
          ).createShader(forma.getBounds()),
      );
    }
  }

  @override
  bool shouldRepaint(SimboloPainter old) => false;
}

/// Símbolo e nome do produto.
class MarcaApp extends StatelessWidget {
  const MarcaApp({super.key});

  @override
  Widget build(BuildContext context) => Row(
    mainAxisSize: MainAxisSize.min,
    children: [
      const ExcludeSemantics(
        child: CustomPaint(size: Size.square(32), painter: SimboloPainter()),
      ),
      const SizedBox(width: 9),
      Flexible(child: Text('Desenvolve TO', style: titulo(17, altura: 1.2))),
    ],
  );
}

/// Assinatura oficial (Opção B do guia): símbolo, TrioVia e o subtítulo da
/// marca, na variante para fundo claro.
class AssinaturaTrioVia extends StatelessWidget {
  const AssinaturaTrioVia({super.key});

  @override
  Widget build(BuildContext context) => MergeSemantics(
    child: Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        const CustomPaint(size: Size.square(40), painter: SimboloPainter()),
        const SizedBox(width: 10),
        Flexible(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text.rich(
                TextSpan(
                  text: 'Trio',
                  children: [
                    TextSpan(
                      text: 'Via',
                      style: titulo(19, cor: Cerrado.cobreMarca, altura: 1.1),
                    ),
                  ],
                ),
                style: titulo(19, altura: 1.1),
              ),
              Text(
                'DESENVOLVEDORA DE APLICAÇÕES',
                semanticsLabel: 'Desenvolvedora de Aplicações',
                style: mono(
                  12,
                  cor: Cerrado.solo,
                  peso: FontWeight.w700,
                  altura: 1.35,
                ),
              ),
            ],
          ),
        ),
      ],
    ),
  );
}

/// Superfície branca e plana sobre o fundo claro.
BoxDecoration superficie({BorderRadius canto = Raio.g}) =>
    BoxDecoration(color: Cerrado.cartao, borderRadius: canto);

/// Seção da página: título, apoio e conteúdo em uma superfície clara.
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
    decoration: superficie(),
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
    fontFamily: 'SpaceGrotesk',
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

ButtonStyle botaoCheio({bool proximo = false}) => focoVisivel(
  cor: Cerrado.douradoSuave,
  FilledButton.styleFrom(
    backgroundColor: proximo ? Cerrado.cobre : Cerrado.vereda,
    foregroundColor: Cerrado.claro,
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
    textStyle: sans(14, peso: FontWeight.w700, altura: 1.35),
  ),
);

ButtonStyle botaoLeve() => focoVisivel(
  OutlinedButton.styleFrom(
    backgroundColor: Cerrado.territorial,
    foregroundColor: Cerrado.vereda,
    side: BorderSide.none,
    shape: const RoundedRectangleBorder(borderRadius: Raio.m),
    minimumSize: const Size(48, 48),
    padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 8),
    visualDensity: VisualDensity.standard,
    tapTargetSize: MaterialTapTargetSize.shrinkWrap,
    textStyle: sans(13, peso: FontWeight.w700, altura: 1.25),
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
    this.solta = false,
  });

  /// Barra solta sobre o mapa, sem trilho de rolagem.
  final bool solta;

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
    thumbVisibility: !widget.solta,
    child: SingleChildScrollView(
      controller: _rolagem,
      scrollDirection: Axis.horizontal,
      padding: EdgeInsets.only(bottom: widget.solta ? 0 : 10),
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

  Widget _aba(int i, String rotulo, bool ativa) => Padding(
    key: ativa ? _chaveAtiva : null,
    padding: const EdgeInsets.only(right: 4),
    child: MergeSemantics(
      child: Semantics(
        role: SemanticsRole.tab,
        selected: ativa,
        child: TextButton(
          onPressed: () => widget.aoTrocar(i),
          style: estiloAba(ativa: ativa),
          child: Text(rotulo),
        ),
      ),
    ),
  );
}

/// A escolha ativa é uma peça cheia; as outras são só texto.
ButtonStyle estiloAba({required bool ativa}) => focoVisivel(
  TextButton.styleFrom(
    backgroundColor: ativa ? Cerrado.vereda : null,
    foregroundColor: ativa ? Cerrado.claro : Cerrado.textoSuave,
    shape: const RoundedRectangleBorder(borderRadius: Raio.m),
    minimumSize: const Size(48, 48),
    padding: const EdgeInsets.symmetric(horizontal: 14),
    visualDensity: VisualDensity.standard,
    tapTargetSize: MaterialTapTargetSize.shrinkWrap,
    textStyle: sans(13, peso: FontWeight.w700, altura: 1.25),
  ),
);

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

/// Aviso ou contexto em fundo de apoio (ou de erro).
class CaixaContexto extends StatelessWidget {
  const CaixaContexto({super.key, required this.child, this.erro = false});

  final Widget child;
  final bool erro;

  @override
  Widget build(BuildContext context) => Container(
    decoration: BoxDecoration(
      color: erro ? Cerrado.erro : Cerrado.papel,
      borderRadius: Raio.m,
      border: erro ? Border.all(color: Cerrado.perigo) : null,
    ),
    padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
    child: child,
  );
}
