/// Radar de oportunidades: situação, valor, prazo e lugar antes do texto.
library;

import 'package:material_ui/material_ui.dart';

import '../cerrado.dart';
import 'blocos_view.dart';
import 'painel.dart';
import 'formato.dart';
import 'leitura.dart';
import 'territorio.dart';

class RadarOportunidades extends StatefulWidget {
  const RadarOportunidades(this.opps, {super.key});

  final List<Map<String, dynamic>> opps;

  @override
  State<RadarOportunidades> createState() => _RadarOportunidadesState();
}

class _RadarOportunidadesState extends State<RadarOportunidades> {
  static const _primeiros = 6;
  final _mostrar = <GrupoOportunidade, int>{};

  @override
  Widget build(BuildContext context) {
    final grupos = agruparOportunidades(widget.opps);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        for (final e in grupos.entries) ...[
          _cabecalho(e.key, e.value),
          for (final o in e.value.take(_mostrar[e.key] ?? _primeiros))
            CartaoOportunidade(o),
          if (e.value.length > (_mostrar[e.key] ?? _primeiros))
            OutlinedButton(
              onPressed: () => setState(
                () => _mostrar[e.key] = (_mostrar[e.key] ?? _primeiros) + 60,
              ),
              style: botaoLeve(),
              child: Text(
                'Mostrar mais (${inteiro(e.value.length - (_mostrar[e.key] ?? _primeiros))} restantes)',
              ),
            ),
          const SizedBox(height: 26),
        ],
      ],
    );
  }

  Widget _cabecalho(GrupoOportunidade g, List<Map<String, dynamic>> itens) {
    final impedidas = itens
        .where((o) => tomSituacao(o['status']) == Tom.ruim)
        .length;
    return Container(
      margin: const EdgeInsets.only(bottom: 12),
      padding: const EdgeInsets.only(bottom: 7),
      decoration: const BoxDecoration(
        border: Border(bottom: BorderSide(color: Cerrado.vereda, width: 2)),
      ),
      child: Wrap(
        spacing: 10,
        crossAxisAlignment: WrapCrossAlignment.center,
        children: [
          Semantics(
            header: true,
            child: Text(g.nome, style: titulo(16.6, altura: 1.4)),
          ),
          Text(
            '${inteiro(itens.length)}'
            '${impedidas > 0 ? ' · $impedidas com impedimento' : ''}',
            style: sans(12.8, cor: Cerrado.textoSuave),
          ),
        ],
      ),
    );
  }
}

class CartaoOportunidade extends StatefulWidget {
  const CartaoOportunidade(this.o, {super.key});

  final Map<String, dynamic> o;

  @override
  State<CartaoOportunidade> createState() => _CartaoOportunidadeState();
}

class _CartaoOportunidadeState extends State<CartaoOportunidade> {
  var _aberto = false;

  @override
  Widget build(BuildContext context) {
    final o = widget.o;
    final tom = tomSituacao(o['status']);
    final cor = corDoTom(tom);
    return Container(
      margin: const EdgeInsets.only(bottom: 12),
      decoration: BoxDecoration(
        color: Cerrado.cartao,
        borderRadius: BorderRadius.circular(9),
      ),
      foregroundDecoration: BoxDecoration(
        border: Border.all(color: Cerrado.borda),
        borderRadius: BorderRadius.circular(9),
      ),
      clipBehavior: Clip.antiAlias,
      child: Container(
        decoration: BoxDecoration(
          border: Border(left: BorderSide(color: cor, width: 4)),
        ),
        padding: const EdgeInsets.fromLTRB(16, 14, 16, 8),
        child: LayoutBuilder(
          builder: (context, c) => c.maxWidth >= 640
              ? Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Expanded(
                      child: _coluna([
                        ..._topo(o, tom),
                        const SizedBox(height: 8),
                        ..._texto(o, tom),
                      ]),
                    ),
                    const SizedBox(width: 28),
                    SizedBox(width: 250, child: _coluna(_fatos(o))),
                  ],
                )
              : _coluna([
                  ..._topo(o, tom),
                  const SizedBox(height: 10),
                  ..._fatos(o),
                  const SizedBox(height: 10),
                  ..._texto(o, tom),
                ]),
        ),
      ),
    );
  }

  Widget _coluna(List<Widget> filhos) =>
      Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: filhos);

  Widget _selo(String rotulo, Tom tom) => Container(
    padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 3),
    decoration: BoxDecoration(
      color: corDoTom(tom).withValues(alpha: 0.11),
      borderRadius: BorderRadius.circular(5),
    ),
    child: Text(
      rotulo,
      style: sans(12.4, cor: corDoTom(tom), peso: FontWeight.w700, altura: 1.4),
    ),
  );

  Widget _acao(
    String rotulo,
    VoidCallback aoTocar, {
    String? rotuloSemantico,
    bool? expandido,
  }) => Semantics(
    button: true,
    label: rotuloSemantico ?? rotulo,
    expanded: expandido,
    onTap: aoTocar,
    child: ExcludeSemantics(
      child: TextButton(
        onPressed: aoTocar,
        style: TextButton.styleFrom(
          foregroundColor: Cerrado.vereda,
          padding: EdgeInsets.zero,
          minimumSize: const Size(48, 48),
          textStyle: sans(12.8, peso: FontWeight.w700),
        ),
        child: Text(rotulo),
      ),
    ),
  );

  List<Widget> _topo(Map<String, dynamic> o, Tom tom) => [
    Wrap(
      spacing: 6,
      runSpacing: 5,
      children: [
        if (texto(o['status']).isNotEmpty) _selo(texto(o['status']), tom),
        if (lista(o['pendencias_verificacao']).isNotEmpty)
          _selo('Pendência de verificação', Tom.atencao),
      ],
    ),
    const SizedBox(height: 8),
    Text(
      texto(o['titulo']),
      style: sans(15.4, cor: Cerrado.texto, peso: FontWeight.w700, altura: 1.4),
    ),
    const SizedBox(height: 2),
    Text(
      texto(o['categoria']),
      style: sans(12.4, cor: Cerrado.textoSuave, altura: 1.5),
    ),
  ];

  List<Widget> _fatos(Map<String, dynamic> o) {
    final temValor = (numero(o['valor_global']) ?? 0) > 0;
    return [
      _fato(
        'Valor global',
        valorOportunidade(o),
        temValor
            ? sans(
                19.6,
                cor: Cerrado.vereda,
                peso: FontWeight.w700,
                altura: 1.35,
              )
            : sans(13, peso: FontWeight.w600, altura: 1.45),
      ),
      const SizedBox(height: 8),
      Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Expanded(
            child: _fato('Prazo', texto(o['prazo_submissao'], 'não informado')),
          ),
          const SizedBox(width: 14),
          Expanded(child: _fato('Onde', ondeOportunidade(o))),
        ],
      ),
    ];
  }

  Widget _fato(String rotulo, String valor, [TextStyle? estilo]) => Column(
    crossAxisAlignment: CrossAxisAlignment.start,
    children: [
      Text(rotulo, style: sans(11.6, altura: 1.4)),
      Text(
        valor,
        style:
            estilo ??
            sans(13, cor: Cerrado.texto, peso: FontWeight.w700, altura: 1.45),
      ),
    ],
  );

  List<Widget> _texto(Map<String, dynamic> o, Tom tom) {
    final descricao = texto(o['descricao']);
    final repetida = descricao == texto(o['titulo']);
    final motivo = texto(mapa(o['detalhes'])['motivo_impedimento']);
    final link = texto(o['link_oficial'], texto(o['url_oficial']));
    return [
      if (tom == Tom.ruim && motivo.isNotEmpty)
        Container(
          margin: const EdgeInsets.only(bottom: 8),
          padding: const EdgeInsets.symmetric(horizontal: 11, vertical: 8),
          decoration: BoxDecoration(
            color: corDoTom(Tom.ruim).withValues(alpha: 0.08),
            borderRadius: BorderRadius.circular(6),
          ),
          child: Text(
            'Por que está impedido: $motivo',
            style: sans(12.8, cor: const Color(0xFF7A2412), altura: 1.5),
          ),
        ),
      if (descricao.isNotEmpty && !repetida)
        Text(
          descricao,
          maxLines: _aberto ? null : 3,
          overflow: _aberto ? null : TextOverflow.ellipsis,
          style: sans(13.2, cor: Cerrado.textoSuave, altura: 1.55),
        ),
      if (_aberto) ...[
        const SizedBox(height: 8),
        for (final d in detalhesOportunidade(o))
          Padding(
            padding: const EdgeInsets.only(top: 3),
            child: Text(d, style: sans(12.6, altura: 1.5)),
          ),
      ],
      Wrap(
        spacing: 22,
        children: [
          if (link.isNotEmpty)
            _acao(
              'Abrir fonte →',
              () => abrirLink(link),
              rotuloSemantico: 'Abrir fonte de ${texto(o['titulo'])}',
            ),
          _acao(
            _aberto ? 'Fechar detalhes' : 'Ver detalhes',
            () => setState(() => _aberto = !_aberto),
            rotuloSemantico:
                '${_aberto ? 'Fechar' : 'Ver'} detalhes de '
                '${texto(o['titulo'])}',
            expandido: _aberto,
          ),
        ],
      ),
    ];
  }
}
