/// Desenho do mapa de dependências, com busca, detalhe do ponto e linhagem.
library;

import 'dart:math' as math;

import 'package:material_ui/material_ui.dart';

import '../cerrado.dart';
import 'blocos_view.dart';
import 'dependencias.dart';
import 'leitura.dart';

Color _cor(String tipo) => switch (tipo) {
  'INPUT_ROOT' => Cerrado.vereda,
  'LEGAL_RULE' => Cerrado.rio,
  'TERMINAL_KPI' => Cerrado.floresta,
  _ => Cerrado.dourado,
};

class DependenciasView extends StatefulWidget {
  const DependenciasView(this.resposta, {super.key});

  final Map<String, dynamic> resposta;

  @override
  State<DependenciasView> createState() => _DependenciasViewState();
}

class _DependenciasViewState extends State<DependenciasView> {
  late final _d = Dependencias(widget.resposta);
  final _busca = TextEditingController();
  final _zoom = TransformationController();
  var _modo = 0;
  String? _ponto;
  String? _rastreado;

  /// O desenho só é encaixado de novo quando muda o conteúdo ou a largura.
  Object? _encaixe;
  bool _ampliado = false;

  @override
  void dispose() {
    _busca.dispose();
    _zoom.dispose();
    super.dispose();
  }

  Set<String> get _visiveis => _rastreado != null
      ? _d.linhagem(_rastreado!)
      : _modo == 0
      ? {
          for (final k in _d.pontos.keys)
            if (pontosChave.contains(k)) k,
        }
      : _d.pontos.keys.toSet();

  @override
  Widget build(BuildContext context) {
    final q = _busca.text.trim().toLowerCase();
    final achados = {
      for (final k in _d.pontos.keys)
        if (q.isNotEmpty && k.toLowerCase().contains(q)) k,
    };
    final visiveis = _visiveis;
    final agrupado = _modo == 2 && _rastreado == null;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        FaixaAbas(
          nome: 'Modo do mapa',
          rotulos: const [
            'Visão Executiva',
            'Mapa Completo',
            'Agrupar por Bloco',
          ],
          ativa: _rastreado == null ? _modo : -1,
          aoTrocar: (i) => setState(() {
            _modo = i;
            _rastreado = null;
          }),
        ),
        const SizedBox(height: 14),
        TextField(
          controller: _busca,
          onChanged: (_) => setState(() {}),
          style: sans(14, cor: Cerrado.texto, altura: 1.25),
          decoration: const InputDecoration(
            hintText: 'Buscar um número (ex.: vpl, obras)',
          ),
        ),
        const SizedBox(height: 10),
        if (q.isNotEmpty)
          Padding(
            padding: const EdgeInsets.only(bottom: 10),
            child: achados.isEmpty
                ? Text('Nenhum ponto com “$q”.', style: sans(13))
                : _chips(achados.take(30)),
          ),
        Text(
          _rastreado != null
              ? 'Explique este número — só o que alimenta $_rastreado: '
                    '${visiveis.length} ponto(s) e '
                    '${_d.entre(visiveis).length} conexão(ões).'
              : switch (_modo) {
                  0 =>
                    'Espinha dorsal da decisão: ${visiveis.length} '
                        'pontos-chave de ${_d.pontos.length} (tracejado = '
                        'passa por contas intermediárias).',
                  1 =>
                    '${_d.pontos.length} pontos e ${_d.ligacoes.length} '
                        'conexões. Aproxime para ler os nomes.',
                  _ =>
                    '${_d.pontos.length} pontos separados por seção da '
                        'planilha.',
                },
          style: sans(13),
        ),
        if (_rastreado != null)
          Align(
            alignment: Alignment.centerLeft,
            child: TextButton(
              onPressed: () => setState(() => _rastreado = null),
              child: const Text('Sair do rastreio'),
            ),
          ),
        const SizedBox(height: 10),
        if (agrupado) _blocos() else _mapa(visiveis, achados),
        const SizedBox(height: 10),
        LegendaCores([
          ('Entrada', _cor('INPUT_ROOT')),
          ('Cálculo', _cor('INTERMEDIATE')),
          ('Regra Legal', _cor('LEGAL_RULE')),
          ('KPI Final', _cor('TERMINAL_KPI')),
        ]),
        const SizedBox(height: 14),
        if (_ponto != null) _detalhe(_d.pontos[_ponto]!),
      ],
    );
  }

  Widget _chips(Iterable<String> chaves) => Wrap(
    spacing: 6,
    runSpacing: 6,
    children: [
      for (final k in chaves)
        ActionChip(
          materialTapTargetSize: MaterialTapTargetSize.padded,
          shape: const RoundedRectangleBorder(borderRadius: Raio.m),
          label: Text(k, style: mono(12, altura: 1.3)),
          backgroundColor: k == _ponto ? Cerrado.territorial : Cerrado.cartao,
          side: BorderSide(color: _cor(_d.pontos[k]!.tipo)),
          onPressed: () => setState(() => _ponto = k),
        ),
    ],
  );

  Widget _blocos() {
    final grupos = <String, List<String>>{};
    for (final p in _d.pontos.values) {
      grupos.putIfAbsent(p.bloco, () => []).add(p.chave);
    }
    final nomes = grupos.keys.toList()..sort();
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        for (final g in nomes)
          Container(
            margin: const EdgeInsets.only(bottom: 10),
            padding: const EdgeInsets.all(12),
            decoration: BoxDecoration(
              color: Cerrado.papel,
              border: Border.all(color: Cerrado.borda),
              borderRadius: Raio.m,
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  '$g (${grupos[g]!.length})',
                  style: sans(
                    13,
                    cor: Cerrado.textoSuave,
                    peso: FontWeight.w700,
                  ),
                ),
                const SizedBox(height: 7),
                _chips(grupos[g]!),
              ],
            ),
          ),
      ],
    );
  }

  Widget _mapa(Set<String> visiveis, Set<String> achados) {
    final ligacoes = _d.entre(
      visiveis,
      condensar: _modo == 0 && _rastreado == null,
    );
    return LayoutBuilder(
      builder: (context, c) => _desenho(c.maxWidth, ligacoes, achados, [
        // Camada larga demais vira mais de uma fileira, conforme a tela.
        for (final camada in _d.camadas(visiveis, ligacoes))
          ..._fatias(camada, (c.maxWidth / 112).floor().clamp(3, 14)),
      ]),
    );
  }

  Widget _desenho(
    double largura,
    List<Ligacao> ligacoes,
    Set<String> achados,
    List<List<String>> fileiras,
  ) {
    final colunas = fileiras.fold(1, (m, f) => math.max(m, f.length));
    final tamanho = Size(colunas * 150.0, fileiras.length * 84.0 + 20);
    final posicoes = {
      for (var y = 0; y < fileiras.length; y++)
        for (var x = 0; x < fileiras[y].length; x++)
          fileiras[y][x]: Offset(
            tamanho.width * (x + 0.5) / fileiras[y].length,
            y * 84.0 + 28,
          ),
    };
    final escala = math.min(1.0, largura / tamanho.width);
    final altura = math.min(720.0, tamanho.height * escala);
    final chave = (largura, _modo, _rastreado);
    if (_encaixe != chave) {
      _encaixe = chave;
      _ampliado = false;
      _zoom.value = Matrix4.identity()
        ..translateByDouble((largura - tamanho.width * escala) / 2, 0, 0, 1)
        ..scaleByDouble(escala, escala, 1, 1);
    }
    final movel = _ampliado || tamanho.height * escala > altura;
    return Container(
      height: altura,
      decoration: BoxDecoration(
        color: Cerrado.papel,
        border: Border.all(color: Cerrado.borda),
        borderRadius: Raio.m,
      ),
      clipBehavior: Clip.antiAlias,
      child: Stack(
        children: [
          InteractiveViewer(
            transformationController: _zoom,
            constrained: false,
            minScale: escala,
            maxScale: 4,
            // Desenho que cabe inteiro não prende a rolagem da página.
            scaleEnabled: movel,
            panEnabled: movel,
            boundaryMargin: const EdgeInsets.all(120),
            child: GestureDetector(
              onTapUp: (d) {
                String? perto;
                var menor = 45.0;
                posicoes.forEach((k, p) {
                  final dist = (p - d.localPosition).distance;
                  if (dist < menor) {
                    menor = dist;
                    perto = k;
                  }
                });
                if (perto != null) setState(() => _ponto = perto);
              },
              child: CustomPaint(
                size: tamanho,
                painter: _MapaPainter(
                  _d,
                  posicoes,
                  ligacoes,
                  _ponto ?? _rastreado,
                  achados,
                ),
              ),
            ),
          ),
          Positioned(
            right: 8,
            bottom: 8,
            child: Column(
              children: [
                for (final (icone, nome, fator) in const [
                  (Icons.add, 'Aproximar', 1.35),
                  (Icons.remove, 'Afastar', 1 / 1.35),
                ])
                  IconButton.filledTonal(
                    tooltip: nome,
                    style: IconButton.styleFrom(
                      backgroundColor: Cerrado.cartao,
                      foregroundColor: Cerrado.vereda,
                      side: const BorderSide(color: Cerrado.borda),
                    ),
                    onPressed: () {
                      final centro = Offset(largura / 2, altura / 2);
                      _zoom.value = Matrix4.identity()
                        ..translateByDouble(centro.dx, centro.dy, 0, 1)
                        ..scaleByDouble(fator, fator, 1, 1)
                        ..translateByDouble(-centro.dx, -centro.dy, 0, 1)
                        ..multiply(_zoom.value);
                      setState(() => _ampliado = true);
                    },
                    icon: Icon(icone, size: 18),
                  ),
              ],
            ),
          ),
        ],
      ),
    );
  }

  Widget _detalhe(Ponto p) => Column(
    crossAxisAlignment: CrossAxisAlignment.stretch,
    children: [
      BlocosView([
        Paragrafo(
          [
            'Tipo: ${p.rotuloTipo} · Bloco: ${p.bloco}',
            'Como é calculado: ${p.formula}',
            'Valor: ${p.valor}',
            'Entradas diretas: ${_d.entradasDiretas(p.chave)} · '
                'linhagem completa: ${_d.linhagem(p.chave).length - 1} '
                'ponto(s) a montante',
          ].join('\n'),
          titulo: p.chave,
          tom: Tom.info,
        ),
      ]),
      Align(
        alignment: Alignment.centerLeft,
        child: OutlinedButton(
          onPressed: () => setState(() {
            _rastreado = p.chave;
            // A busca apagaria justamente o caminho que se quer ver.
            _busca.clear();
          }),
          style: botaoLeve(),
          child: const Text('Explique este número'),
        ),
      ),
    ],
  );
}

Iterable<List<String>> _fatias(List<String> l, int n) sync* {
  for (var i = 0; i < l.length; i += n) {
    yield l.sublist(i, math.min(i + n, l.length));
  }
}

class _MapaPainter extends CustomPainter {
  _MapaPainter(
    this.d,
    this.posicoes,
    this.ligacoes,
    this.selecionado,
    this.achados,
  );

  final Dependencias d;
  final Map<String, Offset> posicoes;
  final List<Ligacao> ligacoes;
  final String? selecionado;
  final Set<String> achados;

  @override
  void paint(Canvas canvas, Size size) {
    final temBusca = achados.isNotEmpty;
    for (final l in ligacoes) {
      final a = posicoes[l.de]!;
      final b = posicoes[l.para]!;
      final realce = l.de == selecionado || l.para == selecionado;
      final traco = Paint()
        ..style = PaintingStyle.stroke
        ..strokeWidth = realce ? 2 : 1.1
        ..color = realce
            ? Cerrado.solo
            : Cerrado.contorno.withValues(alpha: temBusca ? 0.2 : 0.7);
      final meio = (a.dy + b.dy) / 2;
      final curva = Path()
        ..moveTo(a.dx, a.dy)
        ..cubicTo(a.dx, meio, b.dx, meio, b.dx, b.dy - 8);
      if (l.condensada) {
        for (final m in curva.computeMetrics()) {
          for (var s = 0.0; s < m.length; s += 9) {
            canvas.drawPath(m.extractPath(s, s + 5), traco);
          }
        }
      } else {
        canvas.drawPath(curva, traco);
      }
    }
    posicoes.forEach((k, p) {
      final apagado = temBusca && !achados.contains(k);
      final cor = _cor(d.pontos[k]!.tipo);
      canvas.drawCircle(
        p,
        8,
        Paint()..color = apagado ? cor.withValues(alpha: 0.2) : cor,
      );
      if (k == selecionado || achados.contains(k)) {
        canvas.drawCircle(
          p,
          10,
          Paint()
            ..style = PaintingStyle.stroke
            ..strokeWidth = 2.5
            ..color = Cerrado.texto,
        );
      }
      final t = TextPainter(
        text: TextSpan(
          text: k,
          style: sans(
            12,
            altura: 1.15,
            cor: apagado
                ? Cerrado.textoApagado.withValues(alpha: 0.4)
                : Cerrado.texto,
          ),
        ),
        textAlign: TextAlign.center,
        textDirection: TextDirection.ltr,
      )..layout(maxWidth: 140);
      t
        ..paint(canvas, p + Offset(-t.width / 2, 12))
        ..dispose();
    });
  }

  @override
  bool shouldRepaint(_MapaPainter old) =>
      old.posicoes.length != posicoes.length ||
      old.selecionado != selecionado ||
      old.achados.length != achados.length ||
      old.ligacoes.length != ligacoes.length;
}
