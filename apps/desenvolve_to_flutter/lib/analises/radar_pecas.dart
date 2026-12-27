/// Peças do painel do Radar: linha de resultado, tabela, dado com rótulo,
/// marca de prazo e estados de espera e de falha.
library;

import 'package:material_ui/material_ui.dart';

import '../cerrado.dart';
import 'formato.dart';
import 'radar_ferramentas.dart';

/// Uma linha que se toca inteira: marca, nome, apoio e valor.
class LinhaResultado extends StatelessWidget {
  const LinhaResultado({
    super.key,
    required this.nome,
    required this.apoio,
    required this.aoTocar,
    this.marca,
    this.valor = '',
    this.lido,
  });

  final Widget? marca;
  final String nome;
  final String apoio;
  final String valor;
  final VoidCallback aoTocar;

  /// O que o leitor de tela fala, quando o texto à vista não basta.
  final String? lido;

  @override
  Widget build(BuildContext context) => Semantics(
    button: true,
    label: lido ?? [nome, apoio, valor].where((s) => s.isNotEmpty).join('\n'),
    onTap: aoTocar,
    excludeSemantics: true,
    child: TextButton(
      onPressed: aoTocar,
      style: linhaLista().merge(
        TextButton.styleFrom(
          minimumSize: const Size(48, 68),
          padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 10),
          shape: const RoundedRectangleBorder(borderRadius: Raio.m),
        ),
      ),
      child: Row(
        children: [
          if (marca case final m?) ...[m, const SizedBox(width: 12)],
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  nome,
                  style: sans(
                    14,
                    cor: Cerrado.texto,
                    peso: FontWeight.w700,
                    altura: 1.35,
                  ),
                ),
                if (apoio.isNotEmpty)
                  Text(
                    apoio,
                    style: sans(13, cor: Cerrado.textoApagado, altura: 1.4),
                  ),
              ],
            ),
          ),
          if (valor.isNotEmpty) ...[
            const SizedBox(width: 12),
            ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 108),
              child: Text(valor, textAlign: TextAlign.right, style: cifra(14)),
            ),
          ],
        ],
      ),
    ),
  );
}

/// Dias até o dia final. Quem não tem data completa mostra isso, e não zero.
class MarcaPrazo extends StatelessWidget {
  const MarcaPrazo(this.dias, {super.key});

  final int? dias;

  @override
  Widget build(BuildContext context) {
    final d = dias;
    final perto = d != null && d >= 0 && d <= 30;
    return Container(
      width: 44,
      height: 44,
      alignment: Alignment.center,
      decoration: BoxDecoration(
        color: perto ? Cerrado.douradoSuave : Cerrado.territorial,
        borderRadius: Raio.m,
      ),
      child: Text.rich(
        TextSpan(
          children: [
            TextSpan(
              text: switch (d) {
                null => 'sem',
                < 0 => 'já',
                _ => '$d',
              },
              style: d == null || d < 0
                  ? mono(12, altura: 1.1)
                  : titulo(17, altura: 1),
            ),
            TextSpan(
              text: switch (d) {
                null => '\ndia',
                < 0 => '\nfoi',
                1 => '\ndia',
                _ => '\ndias',
              },
            ),
          ],
        ),
        textAlign: TextAlign.center,
        textScaler: TextScaler.noScaling,
        style: mono(12, altura: 1.1),
      ),
    );
  }
}

/// Rótulo miúdo e o valor embaixo.
class Dado extends StatelessWidget {
  const Dado(this.nome, this.valor, {super.key});

  final String nome;
  final String valor;

  @override
  Widget build(BuildContext context) => MergeSemantics(
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(nome, style: rotulo()),
        const SizedBox(height: 2),
        Text(
          valor,
          style: sans(
            14,
            cor: Cerrado.texto,
            peso: FontWeight.w700,
            altura: 1.4,
          ),
        ),
      ],
    ),
  );
}

class GradeDados extends StatelessWidget {
  const GradeDados(this.dados, {super.key});

  /// Pares sem valor não aparecem.
  final List<(String, String)> dados;

  @override
  Widget build(BuildContext context) => Grade(
    colunas: 2,
    vao: 14,
    children: [
      for (final (n, v) in dados)
        if (v.isNotEmpty) Dado(n, v),
    ],
  );
}

/// Contornos no lugar do que está chegando.
class Esqueleto extends StatelessWidget {
  const Esqueleto(this.titulo, this.apoio, {super.key});

  final String titulo;
  final String apoio;

  @override
  Widget build(BuildContext context) => Semantics(
    liveRegion: true,
    label: '$titulo $apoio',
    excludeSemantics: true,
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Text(
          titulo,
          style: sans(15, cor: Cerrado.texto, peso: FontWeight.w700),
        ),
        Text(apoio, style: sans(13)),
        const SizedBox(height: 16),
        for (var i = 0; i < 5; i++)
          Padding(
            padding: const EdgeInsets.only(bottom: 20),
            child: Row(
              children: [
                _bloco(44, 44),
                const SizedBox(width: 12),
                Expanded(child: _bloco(null, 14)),
                const SizedBox(width: 48),
              ],
            ),
          ),
      ],
    ),
  );

  static Widget _bloco(double? largura, double altura) => Container(
    width: largura,
    height: altura,
    decoration: const BoxDecoration(
      color: Cerrado.territorial,
      borderRadius: Raio.m,
    ),
  );
}

/// Vazio ou falha: o que houve e uma saída.
class EstadoPainel extends StatelessWidget {
  const EstadoPainel({
    super.key,
    required this.nome,
    required this.texto,
    required this.acoes,
    this.erro = false,
  });

  final String nome;
  final String texto;
  final List<(String, VoidCallback)> acoes;
  final bool erro;

  @override
  Widget build(BuildContext context) => Semantics(
    liveRegion: true,
    container: true,
    explicitChildNodes: true,
    child: CaixaContexto(
      erro: erro,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(nome, style: titulo(17, altura: 1.35)),
          const SizedBox(height: 4),
          Text(texto, style: sans(14, cor: Cerrado.textoSuave, altura: 1.5)),
          const SizedBox(height: 12),
          Wrap(
            spacing: 8,
            runSpacing: 8,
            children: [
              for (final (i, (r, f)) in acoes.indexed)
                i == 0
                    ? FilledButton(
                        onPressed: f,
                        style: botaoCheio(),
                        child: Text(r),
                      )
                    : OutlinedButton(
                        onPressed: f,
                        style: botaoLeve(),
                        child: Text(r),
                      ),
            ],
          ),
        ],
      ),
    ),
  );
}

class ColunaRadar<T> {
  const ColunaRadar(
    this.nome,
    this.texto, {
    this.ordem,
    this.peso = 3,
    this.direita = false,
  });

  final String nome;
  final String Function(T) texto;

  /// Chave de ordenação; nula usa o texto. Um item sem valor vai para o fim
  /// quando a chave devolve nulo.
  final Comparable<Object?>? Function(T)? ordem;
  final int peso;
  final bool direita;
}

/// Lista paginada: tabela com colunas ordenáveis quando há largura, e linhas
/// de resultado quando não há. A ordem inicial é a que chega.
class ListaRadar<T> extends StatefulWidget {
  const ListaRadar({
    super.key,
    required this.nome,
    required this.itens,
    required this.colunas,
    required this.linha,
    required this.aoAbrir,
    this.lido,
  });

  final String nome;
  final List<T> itens;
  final List<ColunaRadar<T>> colunas;
  final Widget Function(T) linha;
  final ValueChanged<T> aoAbrir;
  final String Function(T)? lido;

  static const porPagina = 20;

  @override
  State<ListaRadar<T>> createState() => _ListaRadarState<T>();
}

class _ListaRadarState<T> extends State<ListaRadar<T>> {
  var _pagina = 0;
  int? _coluna;
  var _crescente = true;

  List<T> get _ordenados {
    final i = _coluna;
    if (i == null) return widget.itens;
    final c = widget.colunas[i];
    Comparable<Object?>? chave(T x) =>
        c.ordem == null ? semAcento(c.texto(x)) : c.ordem!(x);
    final comChave = [
      for (final (n, x) in widget.itens.indexed) (n, x, chave(x)),
    ];
    return [
      for (final (_, x, _)
          in comChave..sort((a, b) {
            final (ka, kb) = (a.$3, b.$3);
            if (ka == null || kb == null) {
              return ka == kb ? a.$1 - b.$1 : (ka == null ? 1 : -1);
            }
            final r = _crescente ? ka.compareTo(kb) : kb.compareTo(ka);
            return r != 0 ? r : a.$1 - b.$1;
          }))
        x,
    ];
  }

  void _ordenar(int i) => setState(() {
    _pagina = 0;
    if (_coluna == i) {
      _crescente = !_crescente;
    } else {
      _coluna = i;
      // Número começa do maior; texto, do A.
      _crescente = !widget.colunas[i].direita;
    }
  });

  @override
  Widget build(BuildContext context) {
    final todos = _ordenados;
    const n = ListaRadar.porPagina;
    final paginas = (todos.length / n).ceil();
    final p = _pagina.clamp(0, paginas == 0 ? 0 : paginas - 1);
    final visiveis = todos.skip(p * n).take(n).toList();
    return LayoutBuilder(
      builder: (context, c) => Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          if (c.maxWidth >= 760) ...[
            _cabecalho(),
            for (final x in visiveis) _linhaTabela(x),
          ] else
            for (final x in visiveis) widget.linha(x),
          if (paginas > 1) _paginacao(p, paginas, todos.length),
        ],
      ),
    );
  }

  Widget _celulas(List<Widget> l) => Row(
    children: [
      for (final (i, c) in l.indexed)
        Expanded(
          flex: widget.colunas[i].peso,
          child: Padding(
            padding: EdgeInsets.only(left: i == 0 ? 0 : 12),
            child: c,
          ),
        ),
    ],
  );

  Widget _cabecalho() => Container(
    padding: const EdgeInsets.symmetric(horizontal: 8),
    decoration: const BoxDecoration(
      border: Border(bottom: BorderSide(color: Cerrado.contorno)),
    ),
    child: _celulas([
      for (final (i, c) in widget.colunas.indexed)
        Align(
          alignment: c.direita ? Alignment.centerRight : Alignment.centerLeft,
          child: TextButton(
            onPressed: () => _ordenar(i),
            style: focoVisivel(
              TextButton.styleFrom(
                foregroundColor: Cerrado.texto,
                minimumSize: const Size(48, 48),
                padding: EdgeInsets.zero,
                shape: const RoundedRectangleBorder(borderRadius: Raio.p),
                visualDensity: VisualDensity.standard,
                textStyle: rotulo().copyWith(fontWeight: FontWeight.w700),
              ),
            ),
            child: Text(
              '${c.nome}${_coluna != i
                  ? ''
                  : _crescente
                  ? ' ↑'
                  : ' ↓'}',
              semanticsLabel:
                  'Ordenar por ${c.nome}${_coluna != i
                      ? ''
                      : _crescente
                      ? ', em ordem crescente'
                      : ', em ordem decrescente'}',
            ),
          ),
        ),
    ]),
  );

  Widget _linhaTabela(T x) => Semantics(
    button: true,
    label:
        widget.lido?.call(x) ??
        [for (final c in widget.colunas) '${c.nome}: ${c.texto(x)}'].join('\n'),
    onTap: () => widget.aoAbrir(x),
    excludeSemantics: true,
    child: DecoratedBox(
      decoration: const BoxDecoration(
        border: Border(bottom: BorderSide(color: Cerrado.bordaSutil)),
      ),
      child: TextButton(
        onPressed: () => widget.aoAbrir(x),
        style: linhaLista().merge(
          TextButton.styleFrom(
            padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 8),
          ),
        ),
        child: _celulas([
          for (final (i, c) in widget.colunas.indexed)
            Text(
              c.texto(x),
              textAlign: c.direita ? TextAlign.right : TextAlign.left,
              style: c.direita
                  ? cifra(14)
                  : sans(
                      13,
                      cor: i == 0 ? Cerrado.texto : Cerrado.textoSuave,
                      peso: i == 0 ? FontWeight.w700 : FontWeight.w400,
                      altura: 1.35,
                    ),
            ),
        ]),
      ),
    ),
  );

  Widget _paginacao(int p, int paginas, int total) => Padding(
    padding: const EdgeInsets.only(top: 12),
    child: Wrap(
      alignment: WrapAlignment.spaceBetween,
      crossAxisAlignment: WrapCrossAlignment.center,
      spacing: 12,
      runSpacing: 4,
      children: [
        Semantics(
          liveRegion: true,
          child: Text(
            '${p * ListaRadar.porPagina + 1} a '
            '${((p + 1) * ListaRadar.porPagina).clamp(0, total)} de $total',
            style: rotulo(),
          ),
        ),
        Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            if (p > 0)
              AcaoTexto(
                'Anteriores',
                () => setState(() => _pagina = p - 1),
                lido: 'Página anterior de ${widget.nome}',
              ),
            if (p < paginas - 1)
              AcaoTexto(
                'Próximos',
                () => setState(() => _pagina = p + 1),
                lido: 'Próxima página de ${widget.nome}',
              ),
          ],
        ),
      ],
    ),
  );
}
