/// Desenho dos blocos de análise na identidade TrioVia.
library;

import 'package:flutter/foundation.dart' show kIsWeb;
import 'package:material_ui/material_ui.dart';
import 'package:url_launcher/url_launcher.dart';

import '../cerrado.dart';
import 'leitura.dart';
import 'motor.dart' show enderecoPublico;

Color corDoTom(Tom t) => switch (t) {
  Tom.bom => Cerrado.floresta,
  Tom.atencao => Cerrado.alerta,
  Tom.ruim => Cerrado.perigo,
  Tom.info => Cerrado.rio,
  Tom.neutro => Cerrado.textoSuave,
};

Future<void> abrirLink(String url) async {
  final uri = Uri.tryParse(url);
  // Rota do próprio servidor (folha de impressão da equipe).
  if (uri != null && !uri.hasScheme && url.startsWith('/')) {
    final base = kIsWeb ? Uri.base : Uri.parse(enderecoPublico);
    await launchUrl(base.resolveUri(uri), webOnlyWindowName: '_blank');
    return;
  }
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
              child: Text(b.titulo, style: titulo(17, altura: 1.35)),
            ),
          },
        ),
    ],
  );
}

/// Indicadores numa faixa única. Em uma coluna, o número vai para a direita e
/// alinha com os de cima e de baixo.
class CartoesView extends StatelessWidget {
  const CartoesView(this.cartoes, {super.key});

  final Cartoes cartoes;

  @override
  Widget build(BuildContext context) => LayoutBuilder(
    builder: (context, c) {
      final itens = cartoes.itens;
      final cabem = (c.maxWidth / 225).floor().clamp(1, 4);
      // Evita sobra de um item só na última linha (4 viram 2 e 2).
      final colunas = itens.length <= cabem
          ? itens.length.clamp(1, 4)
          : cabem > 2 && itens.length % cabem == 1
          ? cabem - 1
          : cabem;
      return FaixaEditorial(
        colunas: colunas,
        children: [
          for (final k in itens)
            MergeSemantics(child: colunas == 1 ? _emLinha(k) : _empilhado(k)),
        ],
      );
    },
  );

  // Valor curto cabe em uma linha; nome de variável pode quebrar.
  static bool _curto(Cartao k) => k.valor.length <= 22;

  Widget _emLinha(Cartao k) => _curto(k)
      ? Row(
          children: [
            Expanded(child: _legenda(k)),
            const SizedBox(width: 12),
            Expanded(
              child: FittedBox(
                fit: BoxFit.scaleDown,
                alignment: Alignment.centerRight,
                child: _valor(k, 19),
              ),
            ),
          ],
        )
      : _empilhado(k);

  Widget _empilhado(Cartao k) => Column(
    crossAxisAlignment: CrossAxisAlignment.start,
    children: [
      Text(
        k.rotulo,
        style: sans(
          13,
          cor: Cerrado.textoSuave,
          peso: FontWeight.w600,
          altura: 1.35,
        ),
      ),
      const SizedBox(height: 4),
      if (_curto(k))
        FittedBox(fit: BoxFit.scaleDown, child: _valor(k, 24))
      else
        _valor(k, 15),
      if (k.apoio.isNotEmpty) ...[const SizedBox(height: 2), _apoio(k)],
    ],
  );

  Widget _legenda(Cartao k) => Column(
    crossAxisAlignment: CrossAxisAlignment.start,
    children: [
      Text(
        k.rotulo,
        style: sans(
          13,
          cor: Cerrado.texto,
          peso: FontWeight.w600,
          altura: 1.35,
        ),
      ),
      if (k.apoio.isNotEmpty) _apoio(k),
    ],
  );

  Widget _apoio(Cartao k) => Text(k.apoio, style: sans(12, altura: 1.45));

  Widget _valor(Cartao k, double tamanho) =>
      Text(k.valor, style: cifra(tamanho, cor: corDoTom(k.tom)));
}

class TabelaView extends StatelessWidget {
  const TabelaView(this.t, {super.key});

  final Tabela t;

  @override
  Widget build(BuildContext context) => LayoutBuilder(
    builder: (context, c) {
      final estreito = c.maxWidth < 560;
      // O nome da conta quebra linha antes de empurrar o último ano para fora
      // da tela: cada coluna de valor ocupa até 128 px.
      final nome = estreito
          ? 150.0
          : (c.maxWidth - 128 * (t.colunas.length - 1) - 22).clamp(
              150.0,
              360.0,
            );
      return Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          if (t.titulo.isNotEmpty) _TituloBloco(t.titulo),
          Container(
            decoration: const BoxDecoration(
              border: Border(
                top: BorderSide(color: Cerrado.vereda, width: 2),
                bottom: BorderSide(color: Cerrado.borda),
              ),
            ),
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
                            nome,
                            sans(
                              12,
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
                          color: l.forte ? Cerrado.papel : null,
                          border: const Border(
                            top: BorderSide(color: Cerrado.bordaSutil),
                          ),
                        ),
                        children: [
                          for (var i = 0; i < t.colunas.length; i++)
                            _celula(
                              i < l.celulas.length ? l.celulas[i] : '',
                              i,
                              nome,
                              i == 0 || _textual
                                  ? sans(
                                      13,
                                      altura: 1.4,
                                      cor: l.forte
                                          ? Cerrado.vereda
                                          : Cerrado.textoSuave,
                                      peso: l.forte
                                          ? FontWeight.w700
                                          : FontWeight.w400,
                                    )
                                  : cifra(
                                      13,
                                      altura: 1.4,
                                      cor: l.celulas[i].startsWith('-')
                                          ? Cerrado.perigo
                                          : l.forte
                                          ? Cerrado.texto
                                          : Cerrado.textoSuave,
                                      peso: l.forte
                                          ? FontWeight.w700
                                          : FontWeight.w400,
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
              child: Text(t.nota, style: sans(12, altura: 1.5)),
            ),
        ],
      );
    },
  );

  /// Tabelas descritivas quebram linha em vez de alinhar números à direita.
  bool get _textual =>
      t.linhas.any((l) => l.celulas.skip(1).any((c) => c.length > 34));

  Widget _celula(String s, int i, double nome, TextStyle estilo) => Padding(
    padding: const EdgeInsets.symmetric(horizontal: 11, vertical: 8),
    child: i == 0
        ? ConstrainedBox(
            constraints: BoxConstraints(maxWidth: nome),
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
        style: sans(14, cor: Cerrado.texto, peso: FontWeight.w700, altura: 1.4),
      ),
    ),
  );
}

class _ParagrafoView extends StatelessWidget {
  const _ParagrafoView(this.p);

  final Paragrafo p;

  @override
  Widget build(BuildContext context) {
    final neutro = p.tom == Tom.neutro;
    final cor = corDoTom(p.tom);
    return Container(
      // Explicação comum é só texto; a faixa fica para o que tem um recado.
      decoration: neutro
          ? null
          : BoxDecoration(
              color: Cerrado.papel,
              border: Border(top: BorderSide(color: cor, width: 2)),
            ),
      padding: neutro
          ? EdgeInsets.zero
          : const EdgeInsets.symmetric(horizontal: 16, vertical: 13),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          if (p.titulo.isNotEmpty)
            Text(
              p.titulo,
              style: sans(
                14,
                cor: neutro ? Cerrado.texto : cor,
                peso: FontWeight.w700,
                altura: 1.45,
              ),
            ),
          if (p.titulo.isNotEmpty && p.texto.isNotEmpty)
            const SizedBox(height: 4),
          if (p.texto.isNotEmpty)
            ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 760),
              child: Text(
                p.texto,
                style: sans(14, cor: Cerrado.textoSuave, altura: 1.6),
              ),
            ),
          if (p.link.isNotEmpty)
            LinkTexto('Abrir fonte', p.link, contexto: p.titulo),
        ],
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
    child: MergeSemantics(
      child: TextButton(
        onPressed: () => abrirLink(url),
        style: focoVisivel(
          TextButton.styleFrom(
            foregroundColor: Cerrado.vereda,
            shape: const RoundedRectangleBorder(borderRadius: Raio.m),
            padding: const EdgeInsets.symmetric(horizontal: 4),
            minimumSize: const Size(48, 48),
            textStyle: sans(13, peso: FontWeight.w700),
          ),
        ),
        child: Text(
          '$rotulo →',
          semanticsLabel: contexto.isEmpty
              ? rotulo
              : 'Abrir fonte de $contexto',
        ),
      ),
    ),
  );
}

/// Situação escrita, com uma marca quadrada na cor dela. Sem fundo colorido:
/// a palavra informa, a cor só reforça.
class Selo extends StatelessWidget {
  const Selo(this.texto, this.tom, {super.key});

  final String texto;
  final Tom tom;

  @override
  Widget build(BuildContext context) => Row(
    mainAxisSize: MainAxisSize.min,
    children: [
      Container(
        width: 9,
        height: 9,
        margin: const EdgeInsets.only(right: 7),
        color: corDoTom(tom),
      ),
      Flexible(
        child: Text(
          texto,
          style: sans(
            13,
            cor: corDoTom(tom),
            peso: FontWeight.w700,
            altura: 1.4,
          ),
        ),
      ),
    ],
  );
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
          padding: const EdgeInsets.symmetric(vertical: 10),
          decoration: const BoxDecoration(
            border: Border(top: BorderSide(color: Cerrado.borda)),
          ),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              if (i.selo.isNotEmpty) Selo(i.selo, i.tom),
              Text(
                i.titulo,
                style: sans(
                  14,
                  cor: Cerrado.texto,
                  peso: FontWeight.w600,
                  altura: 1.45,
                ),
              ),
              for (final d in i.detalhes)
                if (d.isNotEmpty)
                  Padding(
                    padding: const EdgeInsets.only(top: 3),
                    child: Text(d, style: sans(13, altura: 1.5)),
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
                        13,
                        cor: Cerrado.textoSuave,
                        peso: FontWeight.w600,
                        altura: 1.4,
                      ),
                    ),
                  ),
                  const SizedBox(width: 10),
                  Text(
                    b.valor,
                    style: cifra(
                      13,
                      cor: b.negativa ? Cerrado.perigo : Cerrado.floresta,
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 4),
              Container(
                height: 16,
                decoration: BoxDecoration(
                  color: Cerrado.territorial,
                  borderRadius: Raio.p,
                ),
                alignment: Alignment.centerLeft,
                child: FractionallySizedBox(
                  widthFactor: b.fracao.clamp(0.005, 1),
                  child: Container(
                    decoration: BoxDecoration(
                      color: b.negativa ? Cerrado.perigo : Cerrado.vereda,
                      borderRadius: Raio.p,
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
                      Text(b.valor, style: cifra(12)),
                      const SizedBox(height: 3),
                      Container(
                        height: 150 * b.fracao + 2,
                        margin: const EdgeInsets.symmetric(horizontal: 4),
                        decoration: BoxDecoration(
                          color: b.negativa ? Cerrado.perigo : Cerrado.vereda,
                          borderRadius: const BorderRadius.vertical(
                            top: Radius.circular(2),
                          ),
                        ),
                      ),
                      const SizedBox(height: 5),
                      SizedBox(
                        height: 30,
                        child: Text(
                          b.rotulo,
                          textAlign: TextAlign.center,
                          style: sans(12, altura: 1.25),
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
      LegendaCores([(positivo, Cerrado.vereda), (negativo, Cerrado.perigo)]);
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
              decoration: BoxDecoration(color: cor, borderRadius: Raio.p),
            ),
            const SizedBox(width: 6),
            Flexible(child: Text(rotulo, style: sans(12, altura: 1.4))),
          ],
        ),
    ],
  );
}
