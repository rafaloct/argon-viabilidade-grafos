/// Autores de emenda no mapa: marcadores com foto oficial ou iniciais, grupos
/// quando se encostam e a lista com os mesmos dados.
library;

import 'dart:math' as math;

import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import '../cerrado.dart';
import 'campos.dart';
import 'formato.dart';
import 'investimento.dart';
import 'parlamentares.dart';
import 'radar_ferramentas.dart';

const tamanhoMarca = 48.0;

/// O que a pessoa lê ou ouve sobre um autor em um município.
String resumoPar(ParInvestimento p) =>
    '${brl(p.valor)} em ${p.quantidade} '
    '${p.quantidade == 1 ? 'emenda' : 'emendas'}';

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
  });

  final List<ParInvestimento> pares;

  /// Lugar do município na tela; nulo quando a malha não o tem.
  final Offset? Function(String municipio) posicao;
  final Size tamanho;
  final ValueChanged<ParInvestimento> aoAbrir;
  final ValueChanged<Set<String>> aoAproximar;

  @override
  State<CamadaMarcas> createState() => _CamadaMarcasState();
}

class _CamadaMarcasState extends State<CamadaMarcas> {
  /// Município com o grupo aberto em roda.
  String? _aberto;

  /// Marcador com a dica à vista: lugar e linhas de texto.
  (Offset, String, List<String>)? _dica;

  void _mostrar(Offset? onde, [String titulo = '', List<String>? linhas]) {
    if (!mounted) return;
    setState(() => _dica = onde == null ? null : (onde, titulo, linhas ?? []));
  }

  void _recolher() => setState(() {
    _aberto = null;
    _dica = null;
  });

  @override
  Widget build(BuildContext context) {
    final por = <String, List<ParInvestimento>>{};
    for (final p in widget.pares) {
      por.putIfAbsent(p.municipio, () => []).add(p);
    }
    final roda = por.remove(_aberto);
    final grupos = agruparMarcas([
      for (final e in por.entries)
        if (widget.posicao(e.key) case final o?) GrupoMarcas(o, e.value),
    ])..sort((a, b) => a.centro.dy.compareTo(b.centro.dy));
    final area = Offset.zero & widget.tamanho;
    var raio = 0.0;
    Offset? centro;
    if (roda != null) {
      const passo = tamanhoMarca + 4;
      raio = math.max(passo, roda.length * passo / (2 * math.pi));
      // A roda inteira precisa caber no mapa.
      final folga = raio + tamanhoMarca / 2 + 2;
      final o = widget.posicao(_aberto!) ?? area.center;
      double dentro(double v, double max) =>
          max < folga * 2 ? max / 2 : v.clamp(folga, max - folga);
      centro = Offset(dentro(o.dx, area.width), dentro(o.dy, area.height));
      roda.sort((a, b) => b.valor.compareTo(a.valor));
    }
    return CallbackShortcuts(
      bindings: {
        const SingleActivator(LogicalKeyboardKey.escape): () =>
            _aberto != null ? _recolher() : _mostrar(null),
      },
      child: Stack(
        children: [
          for (final g in grupos)
            if (area.contains(g.centro) &&
                (centro == null ||
                    (g.centro - centro).distance > raio + tamanhoMarca))
              g.itens.length == 1
                  ? _pessoa(g.itens.single, g.centro)
                  : _grupo(g),
          if (roda != null) ...[
            _marca(
              centro!,
              'Recolher os ${roda.length} autores de $_aberto',
              _aberto!,
              const ['Recolher o grupo'],
              _recolher,
              const Icon(Icons.close, size: 22, color: Cerrado.texto),
              fundo: Cerrado.cartao,
            ),
            for (final (i, p) in roda.indexed)
              _pessoa(
                p,
                centro +
                    Offset.fromDirection(
                      -math.pi / 2 + i * 2 * math.pi / roda.length,
                      raio,
                    ),
                focar: i == 0,
              ),
          ],
          if (_dica case (final onde, final titulo, final linhas))
            _balao(onde, titulo, linhas),
        ],
      ),
    );
  }

  Widget _pessoa(ParInvestimento p, Offset onde, {bool focar = false}) {
    final cargo = cargoAutor(p.autor);
    return _marca(
      onde,
      '${p.autor}, $cargo, ${p.municipio}: ${resumoPar(p)}. Abrir a ficha',
      p.autor,
      [cargo, '${p.municipio}: ${resumoPar(p)}'],
      () => widget.aoAbrir(p),
      AvatarAutor(p.autor, tamanho: 40),
      focar: focar,
    );
  }

  Widget _grupo(GrupoMarcas g) {
    final um = g.municipios.length == 1;
    final onde = um ? g.municipios.single : '${g.municipios.length} municípios';
    final quem = '${g.autores} ${g.autores == 1 ? 'autor' : 'autores'}';
    final total =
        '${brl(g.valor)} em ${g.quantidade} '
        '${g.quantidade == 1 ? 'emenda' : 'emendas'}';
    return _marca(
      g.centro,
      'Grupo de ${g.itens.length} marcadores: $quem, $onde, $total. '
          'Abrir o grupo',
      '$quem, $onde',
      [total, um ? 'Toque para abrir o grupo' : 'Toque para aproximar'],
      () {
        if (um) {
          setState(() {
            _aberto = g.municipios.single;
            _dica = null;
          });
        } else {
          _recolher();
          widget.aoAproximar(g.municipios);
        }
      },
      Text(
        '${g.itens.length}',
        textScaler: TextScaler.noScaling,
        style: cifra(15, cor: Cerrado.claro, altura: 1),
      ),
      fundo: Cerrado.veredaEscura,
      aro: Cerrado.dourado,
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
    Color aro = Cerrado.veredaEscura,
    bool focar = false,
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
      focar: focar,
      child: face,
    ),
  );

  Widget _balao(Offset onde, String titulo, List<String> linhas) {
    final largura = math.min(250.0, widget.tamanho.width - 16);
    final embaixo = onde.dy < widget.tamanho.height * 0.6;
    const vao = tamanhoMarca / 2 + 6;
    return Positioned(
      left: (onde.dx - largura / 2).clamp(
        8.0,
        math.max(8.0, widget.tamanho.width - largura - 8),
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
              border: Border.all(color: Cerrado.contorno),
              borderRadius: Raio.m,
              boxShadow: Sombra.flutua,
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  titulo,
                  style: sans(
                    13.6,
                    cor: Cerrado.texto,
                    peso: FontWeight.w700,
                    altura: 1.35,
                  ),
                ),
                for (final l in linhas)
                  Text(
                    l,
                    style: sans(12.4, cor: Cerrado.textoSuave, altura: 1.45),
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
    required this.focar,
    required this.child,
  });

  final String rotulo;
  final VoidCallback aoTocar;
  final ValueChanged<bool> aoDestacar;
  final Color fundo;
  final Color aro;
  final bool focar;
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
        autofocus: widget.focar,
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
                  width: _foco ? 4 : 2,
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
          'AB',
          Cerrado.territorial,
          Cerrado.vereda,
          Cerrado.veredaEscura,
          'Foto oficial ou iniciais: autor de emenda registrada para o '
              'município.',
        ),
        (
          '3',
          Cerrado.veredaEscura,
          Cerrado.claro,
          Cerrado.dourado,
          'Número: marcadores juntos. Toque para aproximar ou abrir.',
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
                    style: cifra(11, cor: cor, altura: 1),
                  ),
                ),
              ),
              const SizedBox(width: 9),
              Expanded(
                child: Text(
                  texto,
                  style: sans(12.4, cor: Cerrado.textoSuave, altura: 1.45),
                ),
              ),
            ],
          ),
        ),
      Text(
        'O marcador mostra investimento registrado na base, não a presença '
        'física da pessoa.',
        style: sans(12.4, cor: Cerrado.textoSuave, altura: 1.5),
      ),
    ],
  );
}

const _ordens = {
  'valor': 'Maior valor',
  'quantidade': 'Mais emendas',
  'autor': 'Autor, de A a Z',
  'municipio': 'Município, de A a Z',
};

/// Os mesmos dados dos marcadores, em texto e na ordem escolhida.
class ListaAutores extends StatefulWidget {
  const ListaAutores(this.pares, {super.key, required this.aoAbrir});

  final List<ParInvestimento> pares;
  final ValueChanged<ParInvestimento> aoAbrir;

  @override
  State<ListaAutores> createState() => _ListaAutoresState();
}

class _ListaAutoresState extends State<ListaAutores> {
  var _ordem = 'valor';
  var _mostrar = 8;

  @override
  Widget build(BuildContext context) {
    final l = [...widget.pares]
      ..sort((a, b) {
        final c = switch (_ordem) {
          'quantidade' => b.quantidade.compareTo(a.quantidade),
          'autor' => semAcento(a.autor).compareTo(semAcento(b.autor)),
          'municipio' => semAcento(
            a.municipio,
          ).compareTo(semAcento(b.municipio)),
          _ => 0,
        };
        return c != 0 ? c : b.valor.compareTo(a.valor);
      });
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Align(
          alignment: Alignment.centerLeft,
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 340),
            child: CampoLista(
              rotulo: 'Ordenar os autores por',
              valor: _ordem,
              opcoes: _ordens,
              aoMudar: (v) => setState(() => _ordem = v),
            ),
          ),
        ),
        const SizedBox(height: 8),
        for (final p in l.take(_mostrar)) _linha(p),
        if (l.length > _mostrar)
          Padding(
            padding: const EdgeInsets.only(top: 10),
            child: OutlinedButton(
              onPressed: () => setState(() => _mostrar = l.length),
              style: botaoLeve(),
              child: Text(
                'Mostrar todos os autores (${l.length - _mostrar} restantes)',
              ),
            ),
          ),
      ],
    );
  }

  Widget _linha(ParInvestimento p) => MergeSemantics(
    child: DecoratedBox(
      decoration: const BoxDecoration(
        border: Border(bottom: BorderSide(color: Cerrado.bordaSutil)),
      ),
      child: TextButton(
        onPressed: () => widget.aoAbrir(p),
        style: linhaLista(),
        child: Row(
          children: [
            ExcludeSemantics(child: AvatarAutor(p.autor, tamanho: 36)),
            const SizedBox(width: 10),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(p.autor),
                  Text(
                    p.municipio,
                    style: sans(12.4, cor: Cerrado.textoSuave, altura: 1.4),
                  ),
                ],
              ),
            ),
            const SizedBox(width: 10),
            Column(
              crossAxisAlignment: CrossAxisAlignment.end,
              children: [
                Text(brl(p.valor), style: cifra(13.2)),
                Text(
                  '${p.quantidade} ${p.quantidade == 1 ? 'emenda' : 'emendas'}',
                  style: cifra(
                    12.2,
                    cor: Cerrado.textoSuave,
                    peso: FontWeight.w400,
                  ),
                ),
              ],
            ),
          ],
        ),
      ),
    ),
  );
}
