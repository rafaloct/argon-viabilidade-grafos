/// Identidade visual Capim Dourado / Jalapão, com as mesmas medidas, cores e
/// desenhos de `src/static_index.html`. Só apresentação: nenhuma regra aqui.
library;

import 'package:material_ui/material_ui.dart';

abstract final class Cerrado {
  static const papel = Color(0xFFFBF9F1);
  static const cartao = Color(0xFFFFFFFF);
  static const territorial = Color(0xFFF6F1E2);
  static const campo = Color(0xFFFFFDF5);
  static const borda = Color(0xFFE6DEC8);
  static const bordaSutil = Color(0xFFEAE2CE);
  static const topo = Color(0xFF2C1D14);
  static const dourado = Color(0xFFD49B2A);
  static const douradoSuave = Color(0xFFE9C568);
  static const terra = Color(0xFFC9783B);
  static const vereda = Color(0xFF1B4D4F);
  static const veredaEscura = Color(0xFF123638);
  static const floresta = Color(0xFF2E6F40);
  static const texto = Color(0xFF231B15);
  static const textoSuave = Color(0xFF5C4E42);
  static const textoApagado = Color(0xFF6F6654);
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

ThemeData temaCerrado() {
  OutlineInputBorder borda(Color cor, [double largura = 1]) =>
      OutlineInputBorder(
        borderRadius: BorderRadius.circular(6),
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
        vertical: 11,
      ),
      enabledBorder: borda(Cerrado.borda),
      focusedBorder: borda(Cerrado.vereda, 2),
    ),
  );
}

/// Trançado de capim dourado (ladrilho de 24×8) da faixa do topo e divisores.
class Trancado extends StatelessWidget {
  const Trancado({super.key, this.escuro = false});

  final bool escuro;

  @override
  Widget build(BuildContext context) => ExcludeSemantics(
    child: Opacity(
      opacity: escuro ? 1 : 0.85,
      child: Container(
        height: 8,
        width: double.infinity,
        color: escuro ? Cerrado.topo : null,
        child: ClipRect(
          child: CustomPaint(
            painter: _TrancadoPainter(
              escuro ? Cerrado.terra : const Color(0xFFD3C49D),
            ),
          ),
        ),
      ),
    ),
  );
}

class _TrancadoPainter extends CustomPainter {
  const _TrancadoPainter(this.fundo);

  final Color fundo;

  @override
  void paint(Canvas canvas, Size size) {
    void ziguezague(double y1, double y2, Color cor, double largura) {
      final inicio = (size.width / 2 - 12) % 24 - 24;
      final p = Path()..moveTo(inicio, y1);
      var alto = false;
      for (var x = inicio + 6; x <= size.width + 6; x += 6) {
        p.lineTo(x, alto ? y1 : y2);
        alto = !alto;
      }
      canvas.drawPath(
        p,
        Paint()
          ..color = cor
          ..style = PaintingStyle.stroke
          ..strokeWidth = largura,
      );
    }

    ziguezague(6.5, 1.5, Cerrado.dourado, 1);
    ziguezague(1.5, 6.5, fundo, 0.75);
  }

  @override
  bool shouldRepaint(_TrancadoPainter old) => old.fundo != fundo;
}

/// Silhueta das serras e dos buritis atrás da chamada (viewBox 760×150).
class SerrasPainter extends CustomPainter {
  const SerrasPainter();

  @override
  void paint(Canvas canvas, Size size) {
    final escala = size.width / 760;
    canvas
      ..save()
      ..translate(0, size.height - 150 * escala)
      ..scale(escala);
    final cor = Cerrado.vereda.withValues(alpha: 0.07);
    final linha = Paint()
      ..color = cor
      ..style = PaintingStyle.stroke
      ..strokeWidth = 2;
    canvas
      ..drawPath(
        Path()
          ..moveTo(0, 118)
          ..quadraticBezierTo(120, 82, 240, 108)
          ..quadraticBezierTo(360, 134, 520, 96)
          ..quadraticBezierTo(680, 58, 760, 110),
        linha,
      )
      ..drawPath(
        Path()
          ..moveTo(0, 132)
          ..quadraticBezierTo(160, 104, 320, 124)
          ..quadraticBezierTo(480, 144, 760, 128),
        linha,
      );

    final cheio = Paint()..color = cor;
    void palmeira(List<double> tronco, double x, double y, List<double> folha) {
      canvas.drawPath(
        Path()
          ..moveTo(tronco[0], tronco[1])
          ..relativeLineTo(tronco[2], -tronco[3])
          ..relativeLineTo(tronco[2], tronco[3])
          ..close(),
        cheio,
      );
      for (final lado in const [1.0, -1.0]) {
        final p = Path()..moveTo(x, y);
        for (var i = 0; i < folha.length; i += 4) {
          p.relativeQuadraticBezierTo(
            lado * folha[i],
            folha[i + 1],
            lado * folha[i + 2],
            folha[i + 3],
          );
        }
        canvas.drawPath(p..close(), cheio);
      }
    }

    palmeira(
      const [560, 118, 4, 46],
      568,
      80,
      const [
        -30, -24, -46, -22, 18, 4, 24, 12, -20, -6, -34, 2, //
        14, -2, 26, 6, -18, -2, -30, 8, 22, 0, 32, -2,
      ],
    );
    palmeira(
      const [628, 120, 3, 34],
      634,
      92,
      const [
        -22, -16, -34, -14, 13, 3, 18, 9, -15, -4, -25, 1, //
        10, -1, 20, 5, -14, -1, -22, 6, 16, 0, 24, -2,
      ],
    );
    canvas.restore();
  }

  @override
  bool shouldRepaint(SerrasPainter old) => false;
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

/// Barra governamental escura, com o trançado em cima e o filete dourado.
class BarraGoverno extends StatelessWidget {
  const BarraGoverno({super.key, required this.estreita});

  final bool estreita;

  @override
  Widget build(BuildContext context) {
    final marca = sans(
      12.48,
      cor: const Color(0xFFFDF8EA),
      peso: FontWeight.w700,
      altura: 1.35,
      espaco: 0.5,
    );
    final selo = Container(
      width: estreita ? double.infinity : null,
      padding: const EdgeInsets.symmetric(horizontal: 8.8, vertical: 2.9),
      decoration: BoxDecoration(
        color: const Color(0x1FE0C878),
        border: Border.all(color: const Color(0x47E0C878)),
        borderRadius: BorderRadius.circular(6),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Container(
            width: 7,
            height: 7,
            margin: const EdgeInsets.only(right: 5.6),
            decoration: const BoxDecoration(
              color: Cerrado.douradoSuave,
              shape: BoxShape.circle,
            ),
          ),
          Flexible(
            child: Text(
              'HOMOLOGADO FNO (BASA) • FCO • BNDES',
              style: sans(
                11.52,
                cor: const Color(0xFFE9DFBD),
                peso: FontWeight.w600,
              ),
            ),
          ),
        ],
      ),
    );
    return Column(
      children: [
        const Trancado(escuro: true),
        Container(
          width: double.infinity,
          color: Cerrado.topo,
          padding: EdgeInsets.symmetric(
            horizontal: estreita ? 13.6 : 20,
            vertical: 8,
          ),
          child: Wrap(
            alignment: WrapAlignment.spaceBetween,
            crossAxisAlignment: WrapCrossAlignment.center,
            spacing: 8,
            runSpacing: estreita ? 5.6 : 8,
            children: [
              Wrap(
                crossAxisAlignment: WrapCrossAlignment.center,
                spacing: 8,
                runSpacing: 5.6,
                children: [
                  Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      const CustomPaint(
                        size: Size.square(12.5),
                        painter: PredioPainter(),
                      ),
                      const SizedBox(width: 6),
                      Flexible(
                        child: Text(
                          'GOVERNO DO ESTADO DO TOCANTINS',
                          style: marca.copyWith(color: Cerrado.douradoSuave),
                        ),
                      ),
                    ],
                  ),
                  Text('• SICS • TOCANTINS 2045', style: marca),
                ],
              ),
              Text.rich(
                TextSpan(
                  text: 'Consórcio Tripartite: ',
                  children: [
                    TextSpan(
                      text: 'Unitins • UFT • FAPTO',
                      style: sans(
                        12,
                        cor: const Color(0xFFBFAE83),
                        peso: FontWeight.w700,
                      ),
                    ),
                  ],
                ),
                style: sans(12, cor: const Color(0xFFBFAE83)),
              ),
              selo,
            ],
          ),
        ),
        Container(
          height: 3,
          decoration: const BoxDecoration(
            gradient: LinearGradient(colors: [Cerrado.dourado, Cerrado.terra]),
          ),
        ),
      ],
    );
  }
}

/// Cartão branco com o filete terra → dourado → vereda no topo.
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
    margin: const EdgeInsets.only(bottom: 21.6),
    decoration: BoxDecoration(
      color: Cerrado.cartao,
      borderRadius: BorderRadius.circular(14),
      boxShadow: const [
        BoxShadow(
          color: Color(0x0F2C1D14),
          blurRadius: 8,
          offset: Offset(0, 2),
        ),
        BoxShadow(
          color: Color(0x0A2C1D14),
          blurRadius: 2,
          offset: Offset(0, 1),
        ),
      ],
    ),
    foregroundDecoration: BoxDecoration(
      border: Border.all(color: Cerrado.bordaSutil),
      borderRadius: BorderRadius.circular(14),
    ),
    clipBehavior: Clip.antiAlias,
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Container(
          height: 4,
          decoration: const BoxDecoration(
            gradient: LinearGradient(
              colors: [Cerrado.terra, Cerrado.dourado, Cerrado.vereda],
              stops: [0, 0.52, 1],
            ),
          ),
        ),
        Padding(
          padding: estreito
              ? const EdgeInsets.fromLTRB(14.4, 14.4, 14.4, 18.4)
              : const EdgeInsets.fromLTRB(29.6, 25.6, 29.6, 28),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Text(titulo, style: _tituloCartao),
              const SizedBox(height: 5.6),
              Text(apoio, style: sans(13.44, altura: 1.55)),
              const SizedBox(height: 21.6),
              ...children,
            ],
          ),
        ),
      ],
    ),
  );

  static final _tituloCartao = TextStyle(
    fontFamily: 'Fraunces',
    fontSize: 19.84,
    height: 1.3,
    letterSpacing: -0.3,
    fontWeight: FontWeight.w700,
    color: Cerrado.texto,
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

/// Caixa de contexto com filete lateral vereda (ou alerta, em erro).
class CaixaContexto extends StatelessWidget {
  const CaixaContexto({super.key, required this.child, this.erro = false});

  final Widget child;
  final bool erro;

  @override
  Widget build(BuildContext context) => Container(
    decoration: BoxDecoration(
      color: erro ? const Color(0xFFFDF3EE) : Cerrado.territorial,
      borderRadius: BorderRadius.circular(10),
    ),
    foregroundDecoration: BoxDecoration(
      border: Border.all(color: erro ? const Color(0x59D94E1F) : Cerrado.borda),
      borderRadius: BorderRadius.circular(10),
    ),
    clipBehavior: Clip.antiAlias,
    child: Container(
      decoration: BoxDecoration(
        border: Border(
          left: BorderSide(
            color: erro ? const Color(0xFFD94E1F) : Cerrado.vereda,
            width: 4,
          ),
        ),
      ),
      padding: const EdgeInsets.symmetric(horizontal: 17, vertical: 14.4),
      child: child,
    ),
  );
}
