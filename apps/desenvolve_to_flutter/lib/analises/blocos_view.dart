/// Desenho dos blocos de análise na identidade Capim Dourado.
library;

import 'package:material_ui/material_ui.dart';
import 'package:url_launcher/url_launcher.dart';

import '../cerrado.dart';
import 'leitura.dart';

const _ruim = Color(0xFFB83B1D);

Color corDoTom(Tom t) => switch (t) {
  Tom.bom => Cerrado.floresta,
  Tom.atencao => const Color(0xFF8A5C0E),
  Tom.ruim => _ruim,
  Tom.info => const Color(0xFF1D4E89),
  Tom.neutro => Cerrado.textoSuave,
};

Future<void> abrirLink(String url) async {
  final uri = Uri.tryParse(url);
  if (uri != null && (uri.scheme == 'https' || uri.scheme == 'http')) {
    await launchUrl(uri, mode: LaunchMode.externalApplication);
  }
}

class BlocosView extends StatelessWidget {
  const BlocosView(this.blocos, {super.key});

  final List<Bloco> blocos;

  @override
  Widget build(BuildContext context) => Column(
    crossAxisAlignment: CrossAxisAlignment.stretch,
    children: [
      for (final b in blocos)
        Padding(
          padding: const EdgeInsets.only(bottom: 18),
          child: switch (b) {
            Cartoes() => CartoesView(b),
            Tabela() => TabelaView(b),
            Paragrafo() => _ParagrafoView(b),
            ListaSelos() => _ListaView(b),
            Secao() => Semantics(
              header: true,
              child: Text(b.titulo, style: titulo(17.6, altura: 1.35)),
            ),
          },
        ),
    ],
  );
}

class CartoesView extends StatelessWidget {
  const CartoesView(this.cartoes, {super.key});

  final Cartoes cartoes;

  @override
  Widget build(BuildContext context) => LayoutBuilder(
    builder: (context, c) => Grade(
      colunas: (c.maxWidth / 225).floor().clamp(1, 4),
      vao: 14,
      children: [for (final k in cartoes.itens) _cartao(k)],
    ),
  );

  Widget _cartao(Cartao k) => Container(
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
      padding: const EdgeInsets.fromLTRB(16, 13, 16, 13),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            k.rotulo.toUpperCase(),
            style: sans(11.2, peso: FontWeight.w700, altura: 1.35, espaco: 0.4),
          ),
          const SizedBox(height: 7),
          // Valor curto cabe em uma linha; nome de variável pode quebrar.
          if (k.valor.length <= 22)
            FittedBox(
              fit: BoxFit.scaleDown,
              child: Text(k.valor, style: _valor(k, 20)),
            )
          else
            Text(k.valor, style: _valor(k, 14.5)),
          if (k.apoio.isNotEmpty) ...[
            const SizedBox(height: 4),
            Text(k.apoio, style: sans(11.84, altura: 1.45)),
          ],
        ],
      ),
    ),
  );

  TextStyle _valor(Cartao k, double tamanho) => mono(
    tamanho,
    cor: corDoTom(k.tom),
    peso: FontWeight.w700,
    altura: 1.35,
  ).copyWith(letterSpacing: -0.4);
}

class TabelaView extends StatelessWidget {
  const TabelaView(this.t, {super.key});

  final Tabela t;

  @override
  Widget build(BuildContext context) => LayoutBuilder(
    builder: (context, c) {
      final estreito = c.maxWidth < 560;
      return Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          if (t.titulo.isNotEmpty) _TituloBloco(t.titulo),
          Container(
            decoration: BoxDecoration(
              color: Cerrado.cartao,
              borderRadius: BorderRadius.circular(8),
            ),
            foregroundDecoration: BoxDecoration(
              border: Border.all(color: Cerrado.borda),
              borderRadius: BorderRadius.circular(8),
            ),
            clipBehavior: Clip.antiAlias,
            child: _Rolagem(
              child: ConstrainedBox(
                constraints: BoxConstraints(minWidth: c.maxWidth),
                child: Table(
                  defaultVerticalAlignment: TableCellVerticalAlignment.middle,
                  columnWidths: {
                    0: IntrinsicColumnWidth(flex: 1),
                    if (_textual)
                      for (var i = 1; i < t.colunas.length; i++)
                        i: FixedColumnWidth(estreito ? 190 : 230),
                  },
                  defaultColumnWidth: const IntrinsicColumnWidth(),
                  children: [
                    TableRow(
                      decoration: const BoxDecoration(
                        color: Cerrado.territorial,
                      ),
                      children: [
                        for (var i = 0; i < t.colunas.length; i++)
                          _celula(
                            t.colunas[i],
                            i,
                            estreito,
                            sans(
                              11.84,
                              cor: Cerrado.textoSuave,
                              peso: FontWeight.w700,
                              altura: 1.35,
                            ),
                          ),
                      ],
                    ),
                    for (final l in t.linhas)
                      TableRow(
                        decoration: BoxDecoration(
                          color: l.forte ? const Color(0x081B4D4F) : null,
                          border: const Border(
                            top: BorderSide(color: Cerrado.bordaSutil),
                          ),
                        ),
                        children: [
                          for (var i = 0; i < t.colunas.length; i++)
                            _celula(
                              i < l.celulas.length ? l.celulas[i] : '',
                              i,
                              estreito,
                              i == 0 || _textual
                                  ? sans(
                                      12.48,
                                      altura: 1.4,
                                      cor: l.forte
                                          ? Cerrado.vereda
                                          : Cerrado.textoSuave,
                                      peso: l.forte
                                          ? FontWeight.w700
                                          : FontWeight.w400,
                                    )
                                  : mono(
                                      12.16,
                                      altura: 1.4,
                                      cor: l.celulas[i].startsWith('-')
                                          ? _ruim
                                          : l.forte
                                          ? Cerrado.texto
                                          : Cerrado.textoSuave,
                                      peso: l.forte
                                          ? FontWeight.w700
                                          : FontWeight.w500,
                                    ),
                            ),
                        ],
                      ),
                  ],
                ),
              ),
            ),
          ),
          if (t.nota.isNotEmpty)
            Padding(
              padding: const EdgeInsets.only(top: 7),
              child: Text(t.nota, style: sans(12.16, altura: 1.5)),
            ),
        ],
      );
    },
  );

  /// Tabelas descritivas quebram linha em vez de alinhar números à direita.
  bool get _textual =>
      t.linhas.any((l) => l.celulas.skip(1).any((c) => c.length > 34));

  Widget _celula(String s, int i, bool estreito, TextStyle estilo) => Padding(
    padding: const EdgeInsets.symmetric(horizontal: 11, vertical: 8),
    child: i == 0
        ? ConstrainedBox(
            constraints: BoxConstraints(maxWidth: estreito ? 150 : 360),
            child: Text(s, style: estilo),
          )
        : Text(
            s,
            textAlign: _textual ? TextAlign.left : TextAlign.right,
            softWrap: _textual,
            style: estilo,
          ),
  );
}

/// Rolagem lateral com barra visível: no celular a tabela é mais larga.
class _Rolagem extends StatefulWidget {
  const _Rolagem({required this.child});

  final Widget child;

  @override
  State<_Rolagem> createState() => _RolagemState();
}

class _RolagemState extends State<_Rolagem> {
  final _controle = ScrollController();

  @override
  void dispose() {
    _controle.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => Scrollbar(
    controller: _controle,
    thumbVisibility: true,
    child: SingleChildScrollView(
      controller: _controle,
      scrollDirection: Axis.horizontal,
      // A barra fica abaixo da última linha, não por cima dela.
      padding: const EdgeInsets.only(bottom: 10),
      child: widget.child,
    ),
  );
}

class _TituloBloco extends StatelessWidget {
  const _TituloBloco(this.texto);

  final String texto;

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.only(bottom: 8),
    child: Semantics(
      header: true,
      child: Text(
        texto,
        style: sans(
          13.6,
          cor: Cerrado.texto,
          peso: FontWeight.w700,
          altura: 1.4,
        ),
      ),
    ),
  );
}

class _ParagrafoView extends StatelessWidget {
  const _ParagrafoView(this.p);

  final Paragrafo p;

  @override
  Widget build(BuildContext context) {
    final cor = p.tom == Tom.neutro ? Cerrado.vereda : corDoTom(p.tom);
    return Container(
      decoration: BoxDecoration(
        color: Cerrado.territorial,
        borderRadius: BorderRadius.circular(8),
      ),
      clipBehavior: Clip.antiAlias,
      child: Container(
        decoration: BoxDecoration(
          border: Border(left: BorderSide(color: cor, width: 4)),
        ),
        padding: const EdgeInsets.symmetric(horizontal: 15, vertical: 12),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            if (p.titulo.isNotEmpty)
              Text(
                p.titulo,
                style: sans(
                  13.6,
                  cor: p.tom == Tom.neutro ? Cerrado.texto : cor,
                  peso: FontWeight.w700,
                  altura: 1.45,
                ),
              ),
            if (p.titulo.isNotEmpty && p.texto.isNotEmpty)
              const SizedBox(height: 4),
            if (p.texto.isNotEmpty)
              Text(
                p.texto,
                style: sans(12.8, cor: Cerrado.textoSuave, altura: 1.6),
              ),
            if (p.link.isNotEmpty)
              LinkTexto('Abrir fonte', p.link, contexto: p.titulo),
          ],
        ),
      ),
    );
  }
}

class LinkTexto extends StatelessWidget {
  const LinkTexto(this.rotulo, this.url, {super.key, this.contexto = ''});

  final String rotulo;
  final String url;

  /// Assunto da fonte, para o rótulo acessível ser contextual.
  final String contexto;

  @override
  Widget build(BuildContext context) => Align(
    alignment: Alignment.centerLeft,
    child: Semantics(
      button: true,
      label: contexto.isEmpty ? rotulo : 'Abrir fonte de $contexto',
      onTap: () => abrirLink(url),
      child: ExcludeSemantics(
        child: TextButton(
          onPressed: () => abrirLink(url),
          style: TextButton.styleFrom(
            foregroundColor: Cerrado.vereda,
            padding: EdgeInsets.zero,
            minimumSize: const Size(48, 48),
            textStyle: sans(12.48, peso: FontWeight.w700),
          ),
          child: Text('$rotulo →'),
        ),
      ),
    ),
  );
}

class Selo extends StatelessWidget {
  const Selo(this.texto, this.tom, {super.key});

  final String texto;
  final Tom tom;

  @override
  Widget build(BuildContext context) {
    final cor = corDoTom(tom);
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 7, vertical: 2),
      decoration: BoxDecoration(
        color: cor.withValues(alpha: 0.1),
        border: Border.all(color: cor.withValues(alpha: 0.3)),
        borderRadius: BorderRadius.circular(5),
      ),
      child: Text(
        texto,
        style: sans(10.6, cor: cor, peso: FontWeight.w700, altura: 1.4),
      ),
    );
  }
}

class _ListaView extends StatelessWidget {
  const _ListaView(this.l);

  final ListaSelos l;

  @override
  Widget build(BuildContext context) => Column(
    crossAxisAlignment: CrossAxisAlignment.stretch,
    children: [
      if (l.titulo.isNotEmpty) _TituloBloco(l.titulo),
      for (final i in l.itens)
        Container(
          margin: const EdgeInsets.only(bottom: 8),
          padding: const EdgeInsets.symmetric(horizontal: 13, vertical: 10),
          decoration: BoxDecoration(
            color: Cerrado.cartao,
            border: Border.all(color: Cerrado.bordaSutil),
            borderRadius: BorderRadius.circular(8),
          ),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Wrap(
                spacing: 8,
                runSpacing: 4,
                crossAxisAlignment: WrapCrossAlignment.center,
                children: [
                  if (i.selo.isNotEmpty) Selo(i.selo, i.tom),
                  Text(
                    i.titulo,
                    style: sans(
                      12.96,
                      cor: Cerrado.texto,
                      peso: FontWeight.w600,
                      altura: 1.45,
                    ),
                  ),
                ],
              ),
              for (final d in i.detalhes)
                if (d.isNotEmpty)
                  Padding(
                    padding: const EdgeInsets.only(top: 3),
                    child: Text(d, style: sans(12.16, altura: 1.5)),
                  ),
              if (i.link.isNotEmpty)
                LinkTexto('Abrir fonte', i.link, contexto: i.titulo),
            ],
          ),
        ),
    ],
  );
}

/// Tornado da sensibilidade: uma barra por variável, da que mais pesa à que
/// menos pesa. Vermelho quando a variável sozinha leva o VPL abaixo de zero.
class TornadoView extends StatelessWidget {
  const TornadoView(this.barras, {super.key});

  final List<Barra> barras;

  @override
  Widget build(BuildContext context) => Column(
    crossAxisAlignment: CrossAxisAlignment.stretch,
    children: [
      for (final b in barras)
        Padding(
          padding: const EdgeInsets.only(bottom: 12),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Row(
                children: [
                  Expanded(
                    child: Text(
                      b.rotulo,
                      style: sans(
                        12.8,
                        cor: Cerrado.textoSuave,
                        peso: FontWeight.w600,
                        altura: 1.4,
                      ),
                    ),
                  ),
                  const SizedBox(width: 10),
                  Text(
                    b.valor,
                    style: mono(
                      12.8,
                      peso: FontWeight.w700,
                      cor: b.negativa ? _ruim : Cerrado.floresta,
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 4),
              Container(
                height: 16,
                decoration: BoxDecoration(
                  color: Cerrado.territorial,
                  borderRadius: BorderRadius.circular(4),
                ),
                alignment: Alignment.centerLeft,
                child: FractionallySizedBox(
                  widthFactor: b.fracao.clamp(0.005, 1),
                  child: Container(
                    decoration: BoxDecoration(
                      color: b.negativa ? _ruim : Cerrado.vereda,
                      borderRadius: BorderRadius.circular(4),
                    ),
                  ),
                ),
              ),
            ],
          ),
        ),
      const _LegendaSinal(
        'a variação derruba o VPL abaixo de zero',
        'o VPL continua positivo em toda a faixa',
      ),
    ],
  );
}

/// Histograma do VPL simulado, com a quantidade de cenários em cada faixa.
class HistogramaView extends StatelessWidget {
  const HistogramaView(this.barras, {super.key});

  final List<Barra> barras;

  @override
  Widget build(BuildContext context) => Column(
    crossAxisAlignment: CrossAxisAlignment.stretch,
    children: [
      _Rolagem(
        child: Padding(
          padding: EdgeInsets.zero,
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.end,
            children: [
              for (final b in barras)
                SizedBox(
                  width: 72,
                  child: Column(
                    children: [
                      Text(b.valor, style: mono(11.52, peso: FontWeight.w700)),
                      const SizedBox(height: 3),
                      Container(
                        height: 150 * b.fracao + 2,
                        margin: const EdgeInsets.symmetric(horizontal: 4),
                        decoration: BoxDecoration(
                          color: b.negativa ? _ruim : Cerrado.vereda,
                          borderRadius: const BorderRadius.vertical(
                            top: Radius.circular(4),
                          ),
                        ),
                      ),
                      const SizedBox(height: 5),
                      SizedBox(
                        height: 30,
                        child: Text(
                          b.rotulo,
                          textAlign: TextAlign.center,
                          style: sans(9.6, altura: 1.3),
                        ),
                      ),
                    ],
                  ),
                ),
            ],
          ),
        ),
      ),
      const SizedBox(height: 6),
      const _LegendaSinal('faixa com prejuízo', 'faixa com lucro'),
    ],
  );
}

class _LegendaSinal extends StatelessWidget {
  const _LegendaSinal(this.negativo, this.positivo);

  final String negativo;
  final String positivo;

  @override
  Widget build(BuildContext context) =>
      LegendaCores([(positivo, Cerrado.vereda), (negativo, _ruim)]);
}

class LegendaCores extends StatelessWidget {
  const LegendaCores(this.itens, {super.key});

  final List<(String, Color)> itens;

  @override
  Widget build(BuildContext context) => Wrap(
    spacing: 14,
    runSpacing: 5,
    children: [
      for (final (rotulo, cor) in itens)
        Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            Container(
              width: 11,
              height: 11,
              decoration: BoxDecoration(
                color: cor,
                borderRadius: BorderRadius.circular(3),
              ),
            ),
            const SizedBox(width: 6),
            Flexible(child: Text(rotulo, style: sans(11.84, altura: 1.4))),
          ],
        ),
    ],
  );
}
