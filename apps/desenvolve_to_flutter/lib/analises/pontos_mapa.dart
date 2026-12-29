/// Os lugares por trás dos números da ficha, no mapa que já está na tela.
/// Uma camada por vez, depois do veredito: ajuda a ler a resposta, não decide.
/// Lugar público sai como ponto; o que pode apontar um imóvel ou uma
/// comunidade sai só como contagem em quadrados. A regra vem do servidor.
library;

import 'dart:math' as math;

import 'package:material_ui/material_ui.dart';

import '../cerrado.dart';
import 'fontes.dart';
import 'formato.dart';
import 'mapa_to.dart';
import 'radar_ferramentas.dart';

String rotaPontos(Object? codigoIbge) => '/territorial/pontos/$codigoIbge';

typedef ItemPonto = ({double lon, double lat, int n, String nome, String tipo});

class CamadaPontos {
  CamadaPontos._(this.dados, this.lado, this.itens);

  static List<CamadaPontos> de(Map<String, dynamic> d) => [
    for (final c in lista(d['camadas']).map(mapa))
      CamadaPontos._(c, (numero(d['lado']) ?? 0.1).toDouble(), [
        for (final i in lista(c['itens']).map(mapa))
          if ((numero(i['lon']), numero(i['lat'])) case (
            final num x,
            final num y,
          ))
            (
              lon: x.toDouble(),
              lat: y.toDouble(),
              n: (numero(i['n']) ?? 1).toInt(),
              nome: texto(i['nome']),
              tipo: texto(i['tipo']),
            ),
      ]),
  ];

  final Map<String, dynamic> dados;

  /// Lado do quadrado, em graus.
  final double lado;
  final List<ItemPonto> itens;

  String get id => texto(dados['id']);
  String get titulo => texto(dados['titulo']);
  bool get trava => dados['grupo'] == 'trava';
  bool get quadros => dados['forma'] == 'quadricula';
  int get total => (numero(dados['total']) ?? 0).toInt();
  int get minimo => (numero(dados['minimo']) ?? 1).toInt();
  int get noMapa => itens.fold(0, (t, i) => t + i.n);
  int get maior => itens.fold(0, (t, i) => math.max(t, i.n));

  /// Pontos a menos de uns 2 km são um lugar só: dividem o número, em vez de
  /// um esconder o outro.
  late final List<List<ItemPonto>> lugares = () {
    final l = <List<ItemPonto>>[];
    for (final i in itens) {
      final perto = l
          .where(
            (g) =>
                (g.first.lon - i.lon).abs() < 0.02 &&
                (g.first.lat - i.lat).abs() < 0.02,
          )
          .firstOrNull;
      perto == null ? l.add([i]) : perto.add(i);
    }
    return l;
  }();

  String conta(int n) =>
      '${inteiro(n)} ${texto(dados[n == 1 ? 'um' : 'varios'])}';

  /// O que o desenho mostra, em texto: serve a quem não vê o mapa.
  String get resumo {
    final fora = total - noMapa;
    if (itens.isEmpty) {
      return '${conta(total)} no município. '
          '${quadros && minimo > 1 ? 'São poucos em cada lugar, e desenhar poderia apontar alguém.' : 'O lugar no cadastro não confere com o município.'}';
    }
    return [
      if (quadros)
        '${conta(total)} no município, em ${itens.length} '
            '${itens.length == 1 ? 'quadrado' : 'quadrados'}. '
            '${itens.length == 1 ? 'Ele tem' : 'O maior tem'} ${inteiro(maior)}.'
      else
        '${conta(total)} no município.',
      if (fora > 0)
        '${inteiro(fora)} ${fora == 1 ? 'não aparece' : 'não aparecem'} no mapa: '
            '${quadros && minimo > 1 ? 'são poucos no lugar, ou o lugar não confere.' : 'o lugar no cadastro não confere com o município.'}',
    ].join(' ');
  }
}

/// Desenho por cima do município aberto, na mesma projeção da malha.
class PontosPainter extends CustomPainter {
  PontosPainter(this.camada, this.area, this.naTela, this.escala);

  final CamadaPontos camada;
  final AreaMapa area;

  /// Da projeção da malha para a tela.
  final Offset Function(Offset) naTela;
  final double escala;

  static final double _fx = math.cos(9.2 * math.pi / 180);

  Offset _lugar(double lon, double lat) => naTela(Offset(lon * _fx, -lat));

  @override
  void paint(Canvas canvas, Size size) {
    if (camada.quadros) {
      final meio = camada.lado / 2;
      // O quadrado passa da divisa; o registro é só deste município.
      final m = naTela(Offset.zero);
      final divisa = area.forma.transform(
        (Matrix4.identity()
              ..translateByDouble(m.dx, m.dy, 0, 1)
              ..scaleByDouble(escala, escala, 1, 1))
            .storage,
      );
      canvas
        ..save()
        ..clipPath(divisa);
      for (final i in camada.itens) {
        final r = Rect.fromPoints(
          _lugar(i.lon - meio, i.lat + meio),
          _lugar(i.lon + meio, i.lat - meio),
        ).deflate(0.75);
        final forte = i.n / camada.maior;
        canvas.drawRRect(
          RRect.fromRectAndRadius(r, const Radius.circular(3)),
          Paint()..color = Color.lerp(Luz.faixas[2], Luz.faixas[5], forte)!,
        );
        // Na divisa, o número vai para o meio da parte que aparece.
        final v = Path.combine(
          PathOperation.intersect,
          Path()..addRect(r),
          divisa,
        ).getBounds();
        if (v.width >= 18 && v.height >= 13) {
          _escrever(
            canvas,
            v.center,
            inteiro(i.n),
            forte > 0.45 ? Cerrado.claro : Cerrado.texto,
          );
        }
      }
      canvas.restore();
      return;
    }
    for (final (k, g) in camada.lugares.indexed) {
      final p = _lugar(g.first.lon, g.first.lat);
      canvas
        ..drawCircle(p, 11, Paint()..color = Cerrado.cartao)
        ..drawCircle(p, 9.5, Paint()..color = Cerrado.vereda);
      _escrever(canvas, p, '${k + 1}', Cerrado.claro);
    }
  }

  void _escrever(Canvas canvas, Offset p, String s, Color cor) {
    final t = TextPainter(
      text: TextSpan(
        text: s,
        style: cifra(12, cor: cor).copyWith(height: 1),
      ),
      textDirection: TextDirection.ltr,
    )..layout();
    t.paint(canvas, p - Offset(t.width / 2, t.height / 2));
    t.dispose();
  }

  @override
  bool shouldRepaint(PontosPainter old) =>
      old.camada != camada ||
      old.area != area ||
      old.escala != escala ||
      old.naTela(Offset.zero) != naTela(Offset.zero);
}

/// O que o desenho mostra, com fonte, data e escala junto do mapa.
class LegendaPontos extends StatelessWidget {
  const LegendaPontos(this.c, {super.key});

  final CamadaPontos c;

  @override
  Widget build(BuildContext context) => Semantics(
    container: true,
    child: MergeSemantics(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        mainAxisSize: MainAxisSize.min,
        children: [
          Text(
            c.titulo,
            style: sans(
              13,
              cor: Cerrado.texto,
              peso: FontWeight.w700,
              altura: 1.4,
            ),
          ),
          Text(
            c.quadros
                ? 'Quadrados de cerca de 11 km. Mais escuro, mais '
                      '${texto(c.dados['varios'])}: o maior tem '
                      '${inteiro(c.maior)}.'
                : 'O número é o da lista na ficha. No mesmo lugar, o mesmo '
                      'número.',
            style: sans(12, cor: Cerrado.texto, altura: 1.4),
          ),
          Text(
            '${texto(c.dados['nome'])}. ${texto(c.dados['base'])}.',
            style: sans(12, cor: Cerrado.textoSuave, altura: 1.4),
          ),
        ],
      ),
    ),
  );
}

/// A escolha da camada na ficha, com o mesmo conteúdo do desenho em texto.
class PontosView extends StatefulWidget {
  const PontosView(
    this.camadas,
    this.municipio, {
    super.key,
    required this.ativa,
    required this.aoEscolher,
    this.mapa,
  });

  final List<CamadaPontos> camadas;
  final String municipio;

  /// Vazio não desenha nada.
  final String ativa;
  final ValueChanged<String> aoEscolher;

  /// O mapa da tela, quando a ficha o cobre.
  final Widget? mapa;

  @override
  State<PontosView> createState() => _PontosViewState();
}

class _PontosViewState extends State<PontosView> {
  static const _poucos = 5;
  var _todos = false;

  @override
  void didUpdateWidget(PontosView old) {
    super.didUpdateWidget(old);
    if (old.ativa != widget.ativa) _todos = false;
  }

  @override
  Widget build(BuildContext context) {
    final com = [
      for (final c in widget.camadas)
        if (c.total > 0) c,
    ];
    final sem = [
      for (final c in widget.camadas)
        if (c.total == 0) c.titulo,
    ];
    if (widget.camadas.isEmpty) return const SizedBox.shrink();
    final desenhada = com
        .where((c) => c.id == widget.ativa && c.itens.isNotEmpty)
        .firstOrNull;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Semantics(
          header: true,
          child: Text(
            'Onde fica, em ${widget.municipio}',
            style: titulo(17, altura: 1.35),
          ),
        ),
        const SizedBox(height: 4),
        Text(
          'O mapa mostra de onde vêm os números das fontes. Ajuda a ler as '
          'respostas acima; não muda nenhuma delas.',
          style: sans(13, cor: Cerrado.textoSuave, altura: 1.5),
        ),
        if (widget.mapa case final m? when desenhada != null) ...[
          const SizedBox(height: 10),
          // Toque e rolagem ficam com a ficha.
          IgnorePointer(
            child: ClipRRect(
              borderRadius: Raio.m,
              child: SizedBox(
                height: 280,
                child: ColoredBox(color: Cerrado.ceu, child: m),
              ),
            ),
          ),
          const SizedBox(height: 8),
          LegendaPontos(desenhada),
        ],
        for (final (nome, trava) in const [
          ('Pode travar um projeto', true),
          ('O que há no lugar', false),
        ])
          if (com.any((c) => c.trava == trava)) ...[
            const SizedBox(height: 12),
            Text(nome, style: rotulo()),
            for (final c in com)
              if (c.trava == trava) ...[
                OpcaoUnica(
                  '${c.titulo} (${inteiro(c.total)})',
                  c.id == widget.ativa,
                  () => widget.aoEscolher(c.id),
                ),
                if (c.id == widget.ativa) _detalhe(c),
              ],
          ],
        if (com.isNotEmpty) ...[
          const SizedBox(height: 4),
          OpcaoUnica(
            'Nenhum ponto no mapa',
            widget.ativa.isEmpty,
            () => widget.aoEscolher(''),
          ),
        ],
        if (sem.isNotEmpty)
          Padding(
            padding: const EdgeInsets.only(top: 6),
            child: Text(
              'Sem registro deste município em: ${sem.join(', ')}. Não quer '
              'dizer que não exista.',
              style: sans(13, cor: Cerrado.textoSuave, altura: 1.5),
            ),
          ),
      ],
    );
  }

  Widget _detalhe(CamadaPontos c) {
    final nomeados = [
      if (!c.quadros)
        for (final (k, g) in c.lugares.indexed)
          for (final i in g) (k + 1, i),
    ];
    final d = c.dados;
    return Padding(
      padding: const EdgeInsets.only(left: 36, bottom: 10),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text(c.resumo, style: sans(14, cor: Cerrado.texto, altura: 1.5)),
          for (final (k, i) in nomeados.take(
            _todos ? nomeados.length : _poucos,
          ))
            Padding(
              padding: const EdgeInsets.only(top: 4),
              child: MergeSemantics(
                child: Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    SizedBox(
                      width: 28,
                      child: Text('$k', style: cifra(14, cor: Cerrado.vereda)),
                    ),
                    Expanded(
                      child: Text(
                        '${i.nome} (${i.tipo.toLowerCase()})',
                        style: sans(13, cor: Cerrado.texto, altura: 1.5),
                      ),
                    ),
                  ],
                ),
              ),
            ),
          if (nomeados.length > _poucos)
            AcaoTexto(
              _todos ? 'Ver menos' : 'Ver os ${nomeados.length}',
              () => setState(() => _todos = !_todos),
              expandido: _todos,
            ),
          const SizedBox(height: 4),
          Text(
            '${texto(d['escala'])} ${texto(d['limite'])}',
            style: sans(13, cor: Cerrado.textoSuave, altura: 1.5),
          ),
          SeloFonte(
            texto(d['nome']),
            datas: [texto(d['base']), lidaEm(d['lido_em'])],
            link: texto(d['pagina']),
          ),
        ],
      ),
    );
  }
}
