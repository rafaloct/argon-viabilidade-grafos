/// Uma fonte oficial ligada como cor do mapa: um número por município, com
/// faixas escritas e a mesma informação em lista, para quem não usa a cor.
library;

import 'package:material_ui/material_ui.dart';

import '../cerrado.dart';
import 'fontes.dart';
import 'fontes_oficiais.dart';
import 'formato.dart';
import 'mapa_to.dart';
import 'radar_ferramentas.dart';

typedef OpcaoCamada = ({String id, String titulo});

String rotaCamada(String id) => '${rotaFontesOficiais()}/camadas/$id';

/// Das fontes ligadas, as que têm contagem por município.
List<OpcaoCamada> opcoesCamada(Map<String, dynamic> d) => [
  for (final f in lista(d['fontes']).map(mapa))
    if (f['camada'] == true)
      (
        id: texto(f['id']),
        titulo: f['pode_haver_mais_nova'] == true
            ? '${texto(f['titulo'])} (base antiga)'
            : texto(f['titulo']),
      ),
];

class CamadaFonte {
  const CamadaFonte._(this.dados, this.valores, this.faixas);

  /// Nula quando a resposta não traz valor: o mapa não pinta sem dado.
  static CamadaFonte? de(Map<String, dynamic> d) {
    final valores = {
      for (final e in mapa(d['valores']).entries)
        if (numero(e.value) case final v?) e.key: v.toInt(),
    };
    final faixas = [
      for (final f in lista(d['faixas']).map(mapa))
        (de: numero(f['de'])!.toInt(), ate: numero(f['ate'])!.toInt()),
    ];
    return valores.isEmpty || faixas.isEmpty
        ? null
        : CamadaFonte._(d, valores, faixas);
  }

  final Map<String, dynamic> dados;

  /// Por código do IBGE. Quem falta não tem registro na base; não é zero.
  final Map<String, int> valores;
  final List<({int de, int ate})> faixas;

  String get id => texto(dados['id']);
  String get medida => texto(dados['medida']);
  String get origem => [
    texto(dados['nome']),
    texto(dados['base']),
  ].where((s) => s.isNotEmpty).join(', ');
  int get total => valores.values.fold(0, (a, b) => a + b);

  /// Quatro tons, do claro ao escuro; com menos faixas, os mais distantes.
  static const _tons = [2, 3, 4, 5];

  Color _cor(int v) {
    final i = faixas.indexWhere((f) => v <= f.ate);
    final k = i < 0 ? faixas.length - 1 : i;
    return Luz.faixas[_tons[faixas.length == 1
        ? 2
        : (k * (_tons.length - 1) / (faixas.length - 1)).round()]];
  }

  PinturaMapa pintar(List<Map<String, dynamic>> municipios) {
    final semRegistro = municipios
        .where((m) => !valores.containsKey('${m['codigo_ibge']}'))
        .length;
    return PinturaMapa(
      {
        for (final m in municipios)
          '${m['codigo_ibge']}': switch (valores['${m['codigo_ibge']}']) {
            null => Luz.semRegistro,
            final v => _cor(v),
          },
      },
      [
        if (semRegistro > 0) ('Sem registro na base', Luz.semRegistro),
        for (final (i, f) in faixas.indexed)
          (
            f.de == f.ate
                ? inteiro(f.de)
                : i == faixas.length - 1
                ? '${inteiro(f.de)} ou mais'
                : '${inteiro(f.de)} a ${inteiro(f.ate)}',
            _cor(f.ate),
          ),
      ],
      'Cor: ${texto(dados['titulo'])}, por município. ${texto(dados['definicao'])}',
    );
  }
}

/// Total, limite, origem e a lista dos municípios, do maior para o menor.
class CamadaFonteView extends StatefulWidget {
  const CamadaFonteView(
    this.camada,
    this.municipios, {
    super.key,
    required this.aoAbrir,
  });

  final CamadaFonte camada;
  final List<Map<String, dynamic>> municipios;
  final ValueChanged<String> aoAbrir;

  @override
  State<CamadaFonteView> createState() => _CamadaFonteViewState();
}

class _CamadaFonteViewState extends State<CamadaFonteView> {
  static const _poucos = 7;
  var _todos = false;

  @override
  Widget build(BuildContext context) {
    final c = widget.camada;
    final linhas = [
      for (final m in widget.municipios)
        if (c.valores['${m['codigo_ibge']}'] case final v?)
          (texto(m['nome']), v),
    ]..sort((a, b) => b.$2.compareTo(a.$2));
    final antiga = c.dados['pode_haver_mais_nova'] == true;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        const SizedBox(height: 16),
        Text('${inteiro(c.total)} no estado', style: titulo(22, altura: 1.25)),
        Text(
          '${c.medida}, em ${linhas.length} de ${widget.municipios.length} '
          'municípios.',
          style: sans(14, cor: Cerrado.textoSuave, altura: 1.5),
        ),
        Text(
          texto(c.dados['limite']),
          style: sans(13, cor: Cerrado.textoSuave, altura: 1.5),
        ),
        SeloFonte(
          texto(c.dados['nome']),
          datas: [
            texto(c.dados['base']),
            lidaEm(c.dados['lido_em']),
            if (antiga) 'base antiga',
          ],
          situacao: antiga ? SituacaoFonte.copiaAntiga : SituacaoFonte.lida,
        ),
        for (final (nome, v) in linhas.take(_todos ? linhas.length : _poucos))
          _linha(nome, v),
        if (linhas.length > _poucos)
          AcaoTexto(
            _todos ? 'Ver só os maiores' : 'Ver os ${linhas.length}',
            () => setState(() => _todos = !_todos),
            expandido: _todos,
          ),
      ],
    );
  }

  Widget _linha(String nome, int v) => MergeSemantics(
    child: TextButton(
      onPressed: () => widget.aoAbrir(nome),
      style: linhaLista().merge(
        TextButton.styleFrom(
          minimumSize: const Size(48, 48),
          padding: const EdgeInsets.symmetric(horizontal: 4),
        ),
      ),
      child: Row(
        children: [
          Expanded(
            child: Text(
              nome,
              style: sans(14, cor: Cerrado.texto, peso: FontWeight.w700),
            ),
          ),
          Text(inteiro(v), style: cifra(14, cor: Cerrado.vereda)),
        ],
      ),
    ),
  );
}

/// Camada do link que está desligada ou não respondeu.
class AvisoCamada extends StatelessWidget {
  const AvisoCamada({super.key});

  @override
  Widget build(BuildContext context) => Semantics(
    liveRegion: true,
    child: Padding(
      padding: const EdgeInsets.only(top: 12),
      child: Text(
        'Esta fonte não está disponível agora. O mapa mostra a cor da '
        'pergunta.',
        style: sans(13, cor: Cerrado.perigo, altura: 1.5),
      ),
    ),
  );
}
