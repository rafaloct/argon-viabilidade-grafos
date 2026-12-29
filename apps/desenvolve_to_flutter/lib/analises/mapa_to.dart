/// O Tocantins como tela: malha dos municípios, cores de cada camada e o mapa
/// que aproxima quando algo é aberto.
library;

import 'dart:math' as math;

import 'package:material_ui/material_ui.dart';

import '../cerrado.dart';
import 'radar_ferramentas.dart';
import 'formato.dart';
import 'investimento.dart';
import 'marcas_mapa.dart';
import 'pontos_mapa.dart';

/// Contorno de um município, já projetado (y para baixo, em graus).
class AreaMapa {
  AreaMapa(this.nome, this.codigo, this.forma, this.centro)
    : caixa = forma.getBounds();

  final String nome;
  final String codigo;
  final Path forma;
  final Offset centro;
  final Rect caixa;
}

class MalhaMapa {
  MalhaMapa(this.areas)
    : caixa = areas.isEmpty
          ? null
          : areas.map((a) => a.caixa).reduce((a, b) => a.expandToInclude(b)),
      _por = {for (final a in areas) semAcento(a.nome): a};

  factory MalhaMapa.deGeojson(Map<String, dynamic> geo) {
    // Graus de longitude encolhem com a latitude (Tocantins ≈ 9° S).
    final fx = math.cos(9.2 * math.pi / 180);
    return MalhaMapa([
      for (final f in lista(geo['features']).map(mapa))
        () {
          final p = mapa(f['properties']);
          final aneis = [
            for (final anel in lista(mapa(f['geometry'])['coordinates']))
              [
                for (final xy in lista(anel))
                  Offset(
                    (numero(lista(xy)[0]) ?? 0) * fx,
                    -(numero(lista(xy)[1]) ?? 0),
                  ),
              ],
          ];
          final forma = Path()..fillType = PathFillType.evenOdd;
          for (final a in aneis) {
            forma.addPolygon(a, true);
          }
          return AreaMapa(
            texto(p['nome']),
            '${p['codigo_ibge']}',
            forma,
            aneis.isEmpty ? Offset.zero : _centro(aneis.first),
          );
        }(),
    ]);
  }

  final List<AreaMapa> areas;
  final Rect? caixa;
  final Map<String, AreaMapa> _por;

  AreaMapa? de(String nome) => _por[semAcento(nome)];

  /// Centro de massa do contorno.
  static Offset _centro(List<Offset> anel) {
    var area = 0.0, x = 0.0, y = 0.0;
    for (var i = 0; i < anel.length; i++) {
      final a = anel[i], b = anel[(i + 1) % anel.length];
      final k = a.dx * b.dy - b.dx * a.dy;
      area += k;
      x += (a.dx + b.dx) * k;
      y += (a.dy + b.dy) * k;
    }
    return area.abs() < 1e-9 ? anel.first : Offset(x, y) / (3 * area);
  }
}

const coresRegiao = {
  'Bico do Papagaio': Color(0xFF7FB79F),
  'Norte': Color(0xFF6CA8AC),
  'Meio Norte': Color(0xFFB5D3D3),
  'Vale do Araguaia': Color(0xFFE8C47C),
  'Central': Color(0xFF33808A),
  'Jalapão': Color(0xFFDB9468),
  'Sul': Color(0xFFCDBE9D),
  'Sudeste': Color(0xFFB77C62),
};

const _coresPndr = {
  'Baixa Renda e Baixo Dinamismo': Color(0xFFB5673F),
  'Baixa Renda e Médio Dinamismo': Color(0xFFD08C64),
  'Baixa Renda e Alto Dinamismo': Color(0xFFE6B798),
  'Média Renda e Baixo Dinamismo': Color(0xFFCBA04A),
  'Média Renda e Médio Dinamismo': Color(0xFFE2C27F),
  'Média Renda e Alto Dinamismo': Color(0xFFF0E0B8),
  'Alta Renda': Color(0xFF5E9E85),
};

/// As camadas oferecidas: valor e quantidade são duas medidas do investimento.
const camadasBarra = [
  ('Da pergunta', '', ''),
  ('Valor', 'investimento', 'valor'),
  ('Quantidade', 'investimento', 'quantidade'),
  ('Oportunidades', 'oportunidades', ''),
  ('Região', 'regioes', ''),
  ('PNDR', 'pndr', ''),
  ('FNO', 'fno', ''),
];

class PinturaMapa {
  const PinturaMapa(
    this.cores,
    this.legenda,
    this.explicacao, {
    this.nota = '',
  });

  factory PinturaMapa.camada({
    required String camada,
    required bool porValor,
    required List<Map<String, dynamic>> municipios,
    required Map<String, int> contagem,
    required Investimento inv,
    int noEstado = 0,
    Set<String>? nomes,
    bool daBase = false,
  }) {
    // Da pergunta: quem ela alcança, contando o que vale no estado todo.
    int alcance(Map<String, dynamic> m) {
      final k = semAcento(m['nome']);
      return nomes != null && !nomes.contains(k)
          ? 0
          : noEstado + (contagem[k] ?? 0);
    }

    Color cor(Map<String, dynamic> m) {
      final parcial = m['dados_parciais'] == true;
      return switch (camada) {
        'investimento' => Luz.faixas[inv.faixa(m['nome'], porValor: porValor)],
        'alcance' =>
          alcance(m) == 0
              ? Luz.semRegistro
              : (contagem[semAcento(m['nome'])] ?? 0) == 0
              ? Luz.faixas[2]
              : Luz.faixas[4],
        'regioes' => coresRegiao[m['regiao']] ?? Luz.semRegistro,
        'pndr' =>
          parcial
              ? Luz.semRegistro
              : _coresPndr[m['tipologia_pndr']] ?? Luz.semRegistro,
        'fno' =>
          parcial
              ? Luz.semRegistro
              : m['prioritario_fno'] == true
              ? Luz.faixas[4]
              : Luz.faixas[2],
        _ => switch (contagem[semAcento(m['nome'])] ?? 0) {
          0 => Luz.semRegistro,
          1 => Luz.faixas[2],
          2 => Luz.faixas[4],
          _ => Luz.faixas[5],
        },
      };
    }

    final porFaixa = List.filled(Luz.faixas.length, 0);
    for (final m in municipios) {
      porFaixa[inv.faixa(m['nome'], porValor: porValor)]++;
    }
    return PinturaMapa(
      {for (final m in municipios) '${m['codigo_ibge']}': cor(m)},
      switch (camada) {
        'investimento' => [
          for (final (i, cor) in Luz.faixas.indexed)
            (
              '${(porValor ? rotulosValor : rotulosQuantidade)[i]}: '
                  '${porFaixa[i]} ${porFaixa[i] == 1 ? 'município' : 'municípios'}',
              cor,
            ),
        ],
        'alcance' => [
          ('Nada da lista vale aqui', Luz.semRegistro),
          ('Vale por ser do estado todo', Luz.faixas[2]),
          ('Cita o município', Luz.faixas[4]),
        ],
        'regioes' => [for (final e in coresRegiao.entries) (e.key, e.value)],
        'pndr' => [
          for (final e in _coresPndr.entries) (e.key, e.value),
          ('Não auditado', Luz.semRegistro),
        ],
        'fno' => [
          ('Prioritário (juros com fator 0,9)', Luz.faixas[4]),
          ('Não prioritário (fator 1,1)', Luz.faixas[2]),
          ('Apenas IBGE', Luz.semRegistro),
        ],
        _ => [
          ('Nenhuma oportunidade própria', Luz.semRegistro),
          ('1 oportunidade', Luz.faixas[2]),
          ('2 oportunidades', Luz.faixas[4]),
          ('3 ou mais', Luz.faixas[5]),
        ],
      },
      switch (camada) {
        'investimento' =>
          daBase
              ? '${porValor ? 'Cor: valor das emendas em cada município.' : 'Cor: quantas emendas cada município tem.'} '
                    'Conta todas as emendas da base, sem os filtros, porque '
                    'esta lista não tem emendas.'
              : porValor
              ? 'Cor: valor das emendas da lista em cada município.'
              : 'Cor: quantas emendas da lista cada município tem.',
        'alcance' => 'Cor: onde vale o que está na lista.',
        'regioes' => 'Cor: região de planejamento do estado.',
        'pndr' =>
          'Cor: classe na Política Nacional de Desenvolvimento Regional '
              '(PNDR), por renda e crescimento.',
        'fno' =>
          'Cor: prioridade no Fundo Constitucional de Financiamento do Norte '
              '(FNO), que muda os juros. Quanto ele financia está na lista de '
              'municípios.',
        _ =>
          'Cor: quantas oportunidades da lista citam o município. '
              'As que valem para todo o Tocantins não entram.',
      },
      nota: daBase && camada == 'investimento' ? 'Emendas de toda a base' : '',
    );
  }

  /// Por código do IBGE.
  final Map<String, Color> cores;
  final List<(String, Color)> legenda;
  final String explicacao;

  /// O que a régua precisa dizer junto das cores.
  final String nota;
}

class MapaTocantins extends StatefulWidget {
  const MapaTocantins({
    super.key,
    required this.malha,
    required this.cores,
    required this.aoTocar,
    this.margem = EdgeInsets.zero,
    this.acesos,
    this.aberto = '',
    this.pares = const [],
    this.forca = 1,
    this.pontos,
  });

  final MalhaMapa malha;

  /// Por código do IBGE; vazio deixa o mapa apagado (carregando ou erro).
  final Map<String, Color> cores;
  final ValueChanged<String> aoTocar;

  /// Parte da tela coberta por painel, folha ou barra.
  final EdgeInsets margem;

  /// Nomes sem acento que ficam acesos; nulo acende todos.
  final Set<String>? acesos;

  /// Município em destaque, no centro da tela.
  final String aberto;
  final List<ParInvestimento> pares;

  /// De 0 (sem cor) a 1.
  final double forca;

  /// Pontos ou quadrados de uma fonte, sobre o município aberto.
  final CamadaPontos? pontos;

  @override
  State<MapaTocantins> createState() => _MapaTocantinsState();
}

class _MapaTocantinsState extends State<MapaTocantins> {
  /// Municípios aproximados por um grupo de marcadores; vazio mostra tudo.
  var _perto = <String>{};

  @override
  void didUpdateWidget(MapaTocantins old) {
    super.didUpdateWidget(old);
    if (old.aberto != widget.aberto) _perto = {};
  }

  Rect? get _vista {
    final m = widget.malha;
    Rect folgada(Rect r, double vezes, double minimo) => Rect.fromCenter(
      center: r.center,
      width: math.max(r.width * vezes, minimo),
      height: math.max(r.height * vezes, minimo),
    );
    if (m.de(widget.aberto) case final a?) {
      // Com pontos, o que importa é o município, não a vizinhança.
      return widget.pontos == null
          ? folgada(a.caixa, 3, 1.8)
          : folgada(a.caixa, 1.25, 0.5);
    }
    final perto = [for (final n in _perto) ?m.de(n)?.centro];
    if (perto.isEmpty) return m.caixa;
    return folgada(
      perto
          .map((p) => Rect.fromCircle(center: p, radius: 0.01))
          .reduce((a, b) => a.expandToInclude(b)),
      1.5,
      0.6,
    );
  }

  @override
  Widget build(BuildContext context) {
    final vista = _vista;
    if (vista == null) return const SizedBox.expand();
    return LayoutBuilder(
      builder: (context, c) {
        final tela = c.biggest;
        final util = widget.margem.deflateRect(Offset.zero & tela);
        if (util.width < 40 || util.height < 40) return const SizedBox.expand();
        return Stack(
          children: [
            Positioned.fill(
              child: TweenAnimationBuilder<Rect?>(
                tween: RectTween(end: vista),
                duration: passagem(context),
                curve: Curves.easeOutCubic,
                builder: (context, v, _) =>
                    _quadro(context, v!, util, tela, parado: v == vista),
              ),
            ),
            if (_perto.isNotEmpty)
              Positioned(
                left: util.left + 12,
                top: util.top,
                child: BotaoVoltar(
                  'o mapa inteiro',
                  () => setState(() => _perto = {}),
                ),
              ),
          ],
        );
      },
    );
  }

  Widget _quadro(
    BuildContext context,
    Rect v,
    Rect util,
    Size tela, {
    required bool parado,
  }) {
    // Folga para o marcador da borda caber inteiro.
    final escala = math.min(
      (util.width - tamanhoMarca) / v.width,
      (util.height - tamanhoMarca) / v.height,
    );
    Offset naTela(Offset p) => util.center + (p - v.center) * escala;
    Offset noMapa(Offset p) => (p - util.center) / escala + v.center;
    final visivel = util.inflate(12);
    return Stack(
      children: [
        Positioned.fill(
          child: Semantics(
            image: true,
            label:
                'Mapa dos municípios do Tocantins. A lista traz a mesma '
                'informação.',
            child: MouseRegion(
              cursor: SystemMouseCursors.click,
              child: GestureDetector(
                excludeFromSemantics: true,
                behavior: HitTestBehavior.opaque,
                onTapUp: (d) {
                  final p = noMapa(d.localPosition);
                  for (final a in widget.malha.areas) {
                    if (a.caixa.contains(p) && a.forma.contains(p)) {
                      widget.aoTocar(a.nome);
                      return;
                    }
                  }
                },
                child: TweenAnimationBuilder<double>(
                  // Recomeça sem cor só na primeira vez que há cor.
                  key: ValueKey(widget.cores.isEmpty),
                  tween: Tween(begin: 0, end: 1),
                  duration: passagem(context) * 2,
                  curve: Curves.easeOut,
                  builder: (context, luz, _) => RepaintBoundary(
                    child: CustomPaint(
                      size: tela,
                      painter: _TerritorioPainter(
                        widget.malha,
                        widget.cores,
                        widget.acesos,
                        widget.aberto,
                        widget.pontos != null,
                        luz * widget.forca,
                        escala,
                        util.center,
                        v.center,
                      ),
                    ),
                  ),
                ),
              ),
            ),
          ),
        ),
        if ((widget.pontos, widget.malha.de(widget.aberto)) case (
          final c?,
          final a?,
        ))
          Positioned.fill(
            child: IgnorePointer(
              child: ExcludeSemantics(
                child: RepaintBoundary(
                  child: CustomPaint(
                    painter: PontosPainter(c, a, naTela, escala),
                  ),
                ),
              ),
            ),
          ),
        if (parado && widget.pares.isNotEmpty)
          Positioned.fill(
            child: CamadaMarcas(
              // Aproximar ou voltar recomeça sem grupo aberto.
              key: ValueKey('${widget.aberto}|${_perto.join('|')}'),
              pares: widget.pares,
              tamanho: tela,
              posicao: (m) {
                final a = widget.malha.de(m);
                if (a == null) return null;
                final p = naTela(a.centro);
                return visivel.contains(p) ? p : null;
              },
              limites: util,
              aoAbrir: widget.aoTocar,
              aoAproximar: (m) => setState(() => _perto = m),
            ),
          ),
      ],
    );
  }
}

class _TerritorioPainter extends CustomPainter {
  _TerritorioPainter(
    this.malha,
    this.cores,
    this.acesos,
    this.aberto,
    this.comPontos,
    this.luz,
    this.escala,
    this.naTela,
    this.noMapa,
  );

  final MalhaMapa malha;
  final Map<String, Color> cores;
  final Set<String>? acesos;
  final String aberto;

  /// Com pontos por cima, o município aberto fica claro e só o contorno marca.
  final bool comPontos;
  final double luz;
  final double escala;
  final Offset naTela;
  final Offset noMapa;

  @override
  void paint(Canvas canvas, Size size) {
    canvas
      ..clipRect(Offset.zero & size)
      ..translate(naTela.dx, naTela.dy)
      ..scale(escala)
      ..translate(-noMapa.dx, -noMapa.dy);
    final divisa = Paint()
      ..style = PaintingStyle.stroke
      ..strokeWidth = 1.2 / escala
      ..color = Cerrado.ceu;
    final alvo = malha.de(aberto);
    for (final a in malha.areas) {
      final aceso = acesos?.contains(semAcento(a.nome)) ?? true;
      final cor = a == alvo
          ? (comPontos ? Cerrado.papel : Cerrado.cobreMarca)
          : cores[a.codigo] ?? Luz.semRegistro;
      canvas
        ..drawPath(
          a.forma,
          Paint()
            ..color = Color.lerp(
              Luz.semRegistro,
              cor,
              luz,
            )!.withValues(alpha: aceso || a == alvo ? 1 : 0.35),
        )
        ..drawPath(a.forma, divisa);
    }
    if (comPontos && alvo != null) {
      canvas.drawPath(
        alvo.forma,
        Paint()
          ..style = PaintingStyle.stroke
          ..strokeWidth = 3 / escala
          ..color = Cerrado.cobreMarca,
      );
    }
  }

  @override
  bool shouldRepaint(_TerritorioPainter old) =>
      old.luz != luz ||
      old.escala != escala ||
      old.noMapa != noMapa ||
      old.naTela != naTela ||
      old.cores != cores ||
      old.acesos != acesos ||
      old.aberto != aberto ||
      old.comPontos != comPontos;
}

/// Régua de cor com os dois extremos escritos; a legenda completa fica no
/// painel, em texto.
class ReguaLuz extends StatelessWidget {
  const ReguaLuz(this.legenda, {super.key, this.nota = ''});

  final List<(String, Color)> legenda;
  final String nota;

  @override
  Widget build(BuildContext context) => Semantics(
    label:
        'Legenda das cores: '
        '${[if (nota.isNotEmpty) nota, ...legenda.map((l) => l.$1)].join('; ')}',
    excludeSemantics: true,
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      mainAxisSize: MainAxisSize.min,
      children: [
        if (nota.isNotEmpty)
          Padding(
            padding: const EdgeInsets.only(bottom: 6),
            child: Text(nota, style: rotulo(cor: Cerrado.textoApagado)),
          ),
        Row(
          children: [
            for (final (_, cor) in legenda)
              Expanded(
                child: Container(
                  height: 10,
                  margin: const EdgeInsets.symmetric(horizontal: 1.5),
                  decoration: BoxDecoration(
                    color: cor,
                    borderRadius: Raio.p,
                    border: cor == Luz.semRegistro
                        ? Border.all(color: Cerrado.contorno)
                        : null,
                  ),
                ),
              ),
          ],
        ),
        const SizedBox(height: 6),
        Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            // Faixas curtas cabem todas; as longas ficam nos extremos.
            if (legenda.length <= 5 &&
                legenda.every((l) => _curto(l.$1).length <= 13))
              for (final (nome, _) in legenda)
                Expanded(
                  child: Text(
                    _curto(nome),
                    style: rotulo(cor: Cerrado.textoApagado),
                  ),
                )
            else ...[
              Expanded(
                child: Text(
                  _curto(legenda.first.$1),
                  style: rotulo(cor: Cerrado.textoApagado),
                ),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: Text(
                  _curto(legenda.last.$1),
                  textAlign: TextAlign.right,
                  style: rotulo(cor: Cerrado.textoApagado),
                ),
              ),
            ],
          ],
        ),
      ],
    ),
  );

  static String _curto(String s) => s
      .split(':')
      .first
      .replaceFirst(' na base', '')
      .replaceFirst(' milhões', ' mi');
}

/// Cor dos municípios, força dela e números ligados ou não. A ordem é fixa:
/// cor embaixo, divisa no meio e números por cima.
class SeletorCamadas extends StatelessWidget {
  const SeletorCamadas({
    super.key,
    required this.ativa,
    required this.aoEscolher,
    required this.forca,
    required this.aoForca,
    required this.autores,
    required this.aoAutores,
    required this.aoFontes,
    this.fontes = const [],
    this.fonteAtiva = '',
    this.aoFonte,
    this.detalhe,
  });

  /// Posição em [camadasBarra]; -1 é sem cor.
  final int ativa;
  final ValueChanged<int> aoEscolher;
  final double forca;
  final ValueChanged<double> aoForca;
  final bool autores;
  final ValueChanged<bool> aoAutores;
  final VoidCallback aoFontes;

  /// Fontes oficiais ligadas que pintam o mapa: id e título.
  final List<({String id, String titulo})> fontes;
  final String fonteAtiva;
  final ValueChanged<String>? aoFonte;

  /// Números da fonte escolhida, em texto.
  final Widget? detalhe;

  @override
  Widget build(BuildContext context) => Column(
    crossAxisAlignment: CrossAxisAlignment.stretch,
    mainAxisSize: MainAxisSize.min,
    children: [
      Text('Cor dos municípios', style: rotulo()),
      for (final (i, nome) in [
        for (final (i, c) in camadasBarra.indexed) (i, _longo[c.$1] ?? c.$1),
        (-1, 'Sem cor'),
      ])
        OpcaoUnica(nome, i == ativa && fonteAtiva.isEmpty, () => aoEscolher(i)),
      if (fontes.isNotEmpty) ...[
        const SizedBox(height: 12),
        Text('Fontes oficiais', style: rotulo()),
        for (final f in fontes)
          OpcaoUnica(f.titulo, f.id == fonteAtiva, () => aoFonte?.call(f.id)),
      ],
      ?detalhe,
      if (ativa >= 0 || fonteAtiva.isNotEmpty) ...[
        const SizedBox(height: 6),
        Row(
          children: [
            Expanded(child: _nome('Força da cor')),
            Text(
              '${(forca * 100).round()}%',
              style: cifra(14, cor: Cerrado.vereda),
            ),
          ],
        ),
        Slider(
          value: forca,
          min: 0.2,
          divisions: 8,
          activeColor: Cerrado.vereda,
          inactiveColor: Cerrado.borda,
          semanticFormatterCallback: (v) =>
              'Força da cor: ${(v * 100).round()}%',
          onChanged: aoForca,
        ),
      ],
      MergeSemantics(
        child: InkWell(
          onTap: () => aoAutores(!autores),
          borderRadius: Raio.m,
          child: Row(
            children: [
              Expanded(child: _nome('Números no mapa')),
              Switch(
                value: autores,
                onChanged: aoAutores,
                activeThumbColor: Cerrado.cartao,
                activeTrackColor: Cerrado.vereda,
              ),
            ],
          ),
        ),
      ),
      Text(
        'Uma cor por vez. Os números ficam sempre por cima.',
        style: sans(13, altura: 1.5),
      ),
      const SizedBox(height: 10),
      CaixaContexto(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            _nome(
              fontes.isEmpty
                  ? 'Obras, desmatamento, queimadas e água'
                  : 'Obras, uso da terra e água',
            ),
            Text(
              fontes.isEmpty
                  ? 'Estas camadas ainda não existem no app: o Radar não lê '
                        'Obrasgov, MapBiomas, INPE nem ANA.'
                  : 'Estas camadas ainda não existem no app: o Radar não lê '
                        'Obrasgov nem MapBiomas, e a ANA não tem leitura.',
              style: sans(13, cor: Cerrado.textoSuave, altura: 1.5),
            ),
            AcaoTexto('De onde vêm os dados', aoFontes),
          ],
        ),
      ),
    ],
  );

  static const _longo = {
    'Da pergunta': 'O que a pergunta pede',
    'Valor': 'Valor das emendas',
    'Quantidade': 'Quantidade de emendas',
  };

  static Text _nome(String s) => Text(
    s,
    style: sans(14, cor: Cerrado.texto, peso: FontWeight.w700, altura: 1.4),
  );
}

/// Uma escolha entre várias, com alvo de toque inteiro.
class OpcaoUnica extends StatelessWidget {
  const OpcaoUnica(this.nome, this.sim, this.aoTocar, {super.key});

  final String nome;
  final bool sim;
  final VoidCallback aoTocar;

  @override
  Widget build(BuildContext context) {
    return Semantics(
      inMutuallyExclusiveGroup: true,
      checked: sim,
      label: nome,
      onTap: aoTocar,
      excludeSemantics: true,
      child: TextButton(
        onPressed: aoTocar,
        style: linhaLista().merge(
          TextButton.styleFrom(
            minimumSize: const Size(48, 48),
            padding: const EdgeInsets.symmetric(horizontal: 4),
          ),
        ),
        child: Row(
          children: [
            Container(
              width: 20,
              height: 20,
              margin: const EdgeInsets.only(right: 12),
              decoration: BoxDecoration(
                shape: BoxShape.circle,
                color: Cerrado.cartao,
                border: Border.all(
                  color: sim ? Cerrado.vereda : Cerrado.contorno,
                  width: sim ? 6 : 2,
                ),
              ),
            ),
            Expanded(
              child: Text(
                nome,
                style: sans(
                  14,
                  cor: Cerrado.texto,
                  peso: sim ? FontWeight.w700 : FontWeight.w400,
                  altura: sim ? 1.4 : 1.6,
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
