/// Emendas no mapa: um número por município, grupos quando se encostam. Quem
/// indicou aparece na lista e na ficha, nunca sobre o território.
library;

import 'dart:math' as math;

import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import '../cerrado.dart';
import 'formato.dart';
import 'investimento.dart';

const tamanhoMarca = 48.0;

class GrupoMarcas {
  GrupoMarcas(this.centro, this.itens);

  final Offset centro;
  final List<ParInvestimento> itens;

  Set<String> get municipios => {for (final p in itens) p.municipio};
  int get autores => {for (final p in itens) semAcento(p.autor)}.length;
  double get valor => itens.fold(0, (t, p) => t + p.valor);
  int get quantidade => itens.fold(0, (t, p) => t + p.quantidade);
}

/// Junta, do par mais próximo ao mais distante, o que fica a menos de
/// [distancia] na tela.
List<GrupoMarcas> agruparMarcas(
  List<GrupoMarcas> pontos, [
  double distancia = tamanhoMarca,
]) {
  final g = [...pontos];
  while (true) {
    var menor = distancia;
    (int, int)? par;
    for (var i = 0; i < g.length; i++) {
      for (var j = i + 1; j < g.length; j++) {
        final d = (g[i].centro - g[j].centro).distance;
        if (d < menor) {
          menor = d;
          par = (i, j);
        }
      }
    }
    if (par == null) return g;
    final (i, j) = par;
    final a = g[i], b = g[j];
    final na = a.itens.length, nb = b.itens.length;
    g[i] = GrupoMarcas(
      (a.centro * na.toDouble() + b.centro * nb.toDouble()) /
          (na + nb).toDouble(),
      [...a.itens, ...b.itens],
    );
    g.removeAt(j);
  }
}

/// Camada de marcadores sobre o mapa já desenhado.
class CamadaMarcas extends StatefulWidget {
  const CamadaMarcas({
    super.key,
    required this.pares,
    required this.posicao,
    required this.tamanho,
    required this.aoAbrir,
    required this.aoAproximar,
    this.limites,
  });

  /// Parte livre da tela, onde a dica precisa caber.
  final Rect? limites;

  final List<ParInvestimento> pares;

  /// Lugar do município na tela; nulo quando a malha não o tem.
  final Offset? Function(String municipio) posicao;
  final Size tamanho;
  final ValueChanged<String> aoAbrir;
  final ValueChanged<Set<String>> aoAproximar;

  @override
  State<CamadaMarcas> createState() => _CamadaMarcasState();
}

class _CamadaMarcasState extends State<CamadaMarcas> {
  /// Marcador com a dica à vista: lugar e linhas de texto.
  (Offset, String, List<String>)? _dica;

  void _mostrar(Offset? onde, [String titulo = '', List<String>? linhas]) {
    if (!mounted) return;
    setState(() => _dica = onde == null ? null : (onde, titulo, linhas ?? []));
  }

  @override
  Widget build(BuildContext context) {
    final por = <String, List<ParInvestimento>>{};
    for (final p in widget.pares) {
      por.putIfAbsent(p.municipio, () => []).add(p);
    }
    final grupos = agruparMarcas([
      for (final e in por.entries)
        if (widget.posicao(e.key) case final o?) GrupoMarcas(o, e.value),
    ])..sort((a, b) => a.centro.dy.compareTo(b.centro.dy));
    final area = widget.limites ?? Offset.zero & widget.tamanho;
    return CallbackShortcuts(
      bindings: {
        const SingleActivator(LogicalKeyboardKey.escape): () => _mostrar(null),
      },
      child: Stack(
        children: [
          for (final g in grupos)
            if (area.inflate(12).contains(g.centro)) _numero(g),
          if (_dica case (final onde, final titulo, final linhas))
            _balao(onde, titulo, linhas),
        ],
      ),
    );
  }

  Widget _numero(GrupoMarcas g) {
    final um = g.municipios.length == 1;
    final onde = um ? g.municipios.single : '${g.municipios.length} municípios';
    final quem = 'de ${g.autores} ${g.autores == 1 ? 'autor' : 'autores'}';
    final total =
        '${g.quantidade} ${g.quantidade == 1 ? 'emenda' : 'emendas'} $quem, '
        '${brl(g.valor)}';
    return _marca(
      g.centro,
      '$onde: $total. ${um ? 'Abrir a ficha' : 'Aproximar'}',
      onde,
      [total, um ? 'Toque para abrir a ficha' : 'Toque para aproximar'],
      () {
        _mostrar(null);
        um
            ? widget.aoAbrir(g.municipios.single)
            : widget.aoAproximar(g.municipios);
      },
      Text(
        '${g.quantidade}',
        textScaler: TextScaler.noScaling,
        style: cifra(15, cor: um ? Cerrado.vereda : Cerrado.claro, altura: 1),
      ),
      fundo: um ? Cerrado.cartao : Cerrado.vereda,
      aro: um ? Cerrado.vereda : Cerrado.cartao,
    );
  }

  Widget _marca(
    Offset onde,
    String rotulo,
    String titulo,
    List<String> linhas,
    VoidCallback aoTocar,
    Widget face, {
    Color fundo = Cerrado.cartao,
    Color aro = Cerrado.cartao,
  }) => Positioned(
    key: ValueKey(rotulo),
    left: onde.dx - tamanhoMarca / 2,
    top: onde.dy - tamanhoMarca / 2,
    width: tamanhoMarca,
    height: tamanhoMarca,
    child: _BotaoMarca(
      rotulo: rotulo,
      aoTocar: aoTocar,
      aoDestacar: (v) => _mostrar(v ? onde : null, titulo, linhas),
      fundo: fundo,
      aro: aro,
      child: face,
    ),
  );

  Widget _balao(Offset onde, String titulo, List<String> linhas) {
    final area = widget.limites ?? Offset.zero & widget.tamanho;
    final largura = math.min(250.0, area.width - 16);
    final embaixo = onde.dy < area.top + area.height * 0.6;
    const vao = tamanhoMarca / 2 + 6;
    return Positioned(
      left: (onde.dx - largura / 2).clamp(
        area.left + 8,
        math.max(area.left + 8, area.right - largura - 8),
      ),
      top: embaixo ? onde.dy + vao : null,
      bottom: embaixo ? null : widget.tamanho.height - onde.dy + vao,
      width: largura,
      // O botão já diz tudo isto ao leitor de tela.
      child: IgnorePointer(
        child: ExcludeSemantics(
          child: Container(
            padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 9),
            decoration: BoxDecoration(
              color: Cerrado.cartao,
              borderRadius: Raio.m,
              boxShadow: Sombra.flutua,
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  titulo,
                  style: sans(
                    14,
                    cor: Cerrado.texto,
                    peso: FontWeight.w700,
                    altura: 1.35,
                  ),
                ),
                for (final l in linhas)
                  Text(
                    l,
                    style: sans(13, cor: Cerrado.textoSuave, altura: 1.45),
                  ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

class _BotaoMarca extends StatefulWidget {
  const _BotaoMarca({
    required this.rotulo,
    required this.aoTocar,
    required this.aoDestacar,
    required this.fundo,
    required this.aro,
    required this.child,
  });

  final String rotulo;
  final VoidCallback aoTocar;
  final ValueChanged<bool> aoDestacar;
  final Color fundo;
  final Color aro;
  final Widget child;

  @override
  State<_BotaoMarca> createState() => _BotaoMarcaState();
}

class _BotaoMarcaState extends State<_BotaoMarca> {
  var _foco = false;

  @override
  Widget build(BuildContext context) => Semantics(
    container: true,
    button: true,
    label: widget.rotulo,
    onTap: widget.aoTocar,
    child: ExcludeSemantics(
      child: FocusableActionDetector(
        mouseCursor: SystemMouseCursors.click,
        onFocusChange: (v) {
          setState(() => _foco = v);
          widget.aoDestacar(v);
        },
        onShowHoverHighlight: widget.aoDestacar,
        actions: {
          ActivateIntent: CallbackAction<ActivateIntent>(
            onInvoke: (_) {
              widget.aoTocar();
              return null;
            },
          ),
        },
        child: GestureDetector(
          behavior: HitTestBehavior.opaque,
          onTap: widget.aoTocar,
          child: Center(
            child: Container(
              width: _foco ? 48 : 44,
              height: _foco ? 48 : 44,
              alignment: Alignment.center,
              decoration: BoxDecoration(
                color: widget.fundo,
                shape: BoxShape.circle,
                border: Border.all(
                  color: _foco ? Cerrado.foco : widget.aro,
                  width: _foco ? 4 : 3,
                ),
              ),
              child: widget.child,
            ),
          ),
        ),
      ),
    ),
  );
}

/// Explica o marcador e o número, e o que a presença no mapa quer dizer.
class LegendaMarcas extends StatelessWidget {
  const LegendaMarcas({super.key});

  @override
  Widget build(BuildContext context) => Column(
    crossAxisAlignment: CrossAxisAlignment.stretch,
    children: [
      for (final (sinal, fundo, cor, aro, texto) in const [
        (
          '2',
          Cerrado.cartao,
          Cerrado.vereda,
          Cerrado.vereda,
          'Número: emendas registradas para o município. Toque para abrir a '
              'ficha e ver quem indicou.',
        ),
        (
          '9',
          Cerrado.vereda,
          Cerrado.claro,
          Cerrado.vereda,
          'Número cheio: municípios vizinhos somados. Toque para aproximar.',
        ),
      ])
        Padding(
          padding: const EdgeInsets.only(bottom: 6),
          child: Row(
            children: [
              ExcludeSemantics(
                child: Container(
                  width: 28,
                  height: 28,
                  alignment: Alignment.center,
                  decoration: BoxDecoration(
                    color: fundo,
                    shape: BoxShape.circle,
                    border: Border.all(color: aro, width: 1.5),
                  ),
                  child: Text(
                    sinal,
                    textScaler: TextScaler.noScaling,
                    style: cifra(12, cor: cor, altura: 1),
                  ),
                ),
              ),
              const SizedBox(width: 9),
              Expanded(
                child: Text(
                  texto,
                  style: sans(13, cor: Cerrado.textoSuave, altura: 1.45),
                ),
              ),
            ],
          ),
        ),
    ],
  );
}
