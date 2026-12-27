/// A barra que fica à vista: quem, prazo, valor e situação. Cada campo mostra
/// a escolha atual, e o que está ligado fica cheio.
library;

import 'package:material_ui/material_ui.dart';

import '../cerrado.dart';
import 'radar_ferramentas.dart';
import 'recorte.dart';
import 'visao.dart';

const _situacoes = {
  'procurar': 'Para procurar',
  'emendas': 'Com destino',
  'impedidas': 'Impedidas',
  'diario': 'Diário Oficial',
};

/// Cabem inteiros em um quarto da tela do celular. Cortado, "1 a 5 mi" viraria
/// outro valor.
const _curtos = {
  'Prefeituras': 'Prefeitura',
  'Associações': 'Associação',
  'Já indicado': 'Indicado',
  'Fonte não diz': 'Não diz',
  'Até 7 dias': '7 dias',
  'Até 30 dias': '30 dias',
  'Até 60 dias': '60 dias',
  'Já passou': 'Passou',
  'Sem dia final': 'Sem dia',
  'Até 500 mil': '0 a 500 mil',
  '500 mil a 1 mi': '0,5 a 1 mi',
  '1 a 5 milhões': '1 a 5 mi',
  'Mais de 5 mi': '+ de 5 mi',
  'Para procurar': 'Procurar',
  'Com destino': 'Destino',
  'Impedidas': 'Impedida',
  'Diário Oficial': 'Diário',
};

class FiltroFixo extends StatelessWidget {
  const FiltroFixo(
    this.v, {
    super.key,
    required this.recorte,
    required this.aoMudar,
  });

  final VisaoRadar v;

  /// Nulo enquanto carrega: a barra fica, sem as contagens.
  final Recorte? recorte;
  final ValueChanged<VisaoRadar> aoMudar;

  @override
  Widget build(BuildContext context) {
    final porSituacao = situacoesLista.containsKey(v.lista);
    final r = recorte;
    return ColoredBox(
      color: Cerrado.cartao,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        mainAxisSize: MainAxisSize.min,
        children: [
          const SizedBox(height: 6),
          Row(
            children: [
              for (final (i, c) in [
                _campo('Quem', quemRadar, v.quem, (x) => v.com(quem: x)),
                _campo('Prazo', prazosRadar, v.prazo, (x) => v.com(prazo: x)),
                _campo('Valor', valoresRadar, v.valor, (x) => v.com(valor: x)),
                _campo(
                  'Situação',
                  {if (!porSituacao) '': 'Todas', ..._situacoes},
                  v.situacaoAtiva,
                  (x) => porSituacao ? v.com(lista: x) : v.com(situacao: x),
                  ligado: !porSituacao && v.situacao.isNotEmpty,
                ),
              ].indexed) ...[
                if (i > 0) const SizedBox(width: 6),
                Expanded(child: c),
              ],
            ],
          ),
          if (v.filtrada)
            Row(
              children: [
                Expanded(
                  child: Text(
                    r == null
                        ? 'Procurando…'
                        : '${r.n} na lista, com ${_ligados()}',
                    style: sans(13, cor: Cerrado.textoSuave, altura: 1.3),
                  ),
                ),
                AcaoTexto('Limpar filtros', () => aoMudar(v.semFiltros())),
              ],
            )
          else
            const SizedBox(height: 8),
          const Divider(height: 1, thickness: 1, color: Cerrado.borda),
        ],
      ),
    );
  }

  String _ligados() {
    final n = [
      v.quem,
      v.prazo,
      v.valor,
      v.situacao,
      v.regiao,
      v.vocacao,
      v.categoria,
      v.orgao,
      v.busca,
    ].where((s) => s.isNotEmpty).length;
    return '$n ${n == 1 ? 'filtro' : 'filtros'}';
  }

  Widget _campo(
    String nome,
    Map<String, String> opcoes,
    String valor,
    VisaoRadar Function(String) trocar, {
    bool? ligado,
  }) => _Campo(
    nome: nome,
    opcoes: opcoes,
    valor: valor,
    ligado: ligado ?? valor.isNotEmpty,
    conta: (k) => recorte?.contaCom(trocar(k)),
    aoMudar: (k) => aoMudar(trocar(k)),
  );
}

class _Campo extends StatefulWidget {
  const _Campo({
    required this.nome,
    required this.opcoes,
    required this.valor,
    required this.ligado,
    required this.conta,
    required this.aoMudar,
  });

  final String nome;
  final Map<String, String> opcoes;
  final String valor;
  final bool ligado;
  final int? Function(String) conta;
  final ValueChanged<String> aoMudar;

  @override
  State<_Campo> createState() => _CampoState();
}

class _CampoState extends State<_Campo> {
  Future<void> _abrir() async {
    final eu = context.findRenderObject()! as RenderBox;
    final tela = Overlay.of(context).context.findRenderObject()! as RenderBox;
    final x = await showMenu<String>(
      context: context,
      color: Cerrado.cartao,
      surfaceTintColor: Colors.transparent,
      shape: const RoundedRectangleBorder(
        borderRadius: Raio.m,
        side: BorderSide(color: Cerrado.borda),
      ),
      initialValue: widget.valor,
      position: RelativeRect.fromRect(
        eu.localToGlobal(Offset(0, eu.size.height + 4), ancestor: tela) &
            Size(eu.size.width, 0),
        Offset.zero & tela.size,
      ),
      items: [
        for (final e in widget.opcoes.entries)
          PopupMenuItem(value: e.key, height: 48, child: _opcao(e)),
      ],
    );
    if (x != null && x != widget.valor) widget.aoMudar(x);
  }

  Widget _opcao(MapEntry<String, String> e) {
    final sim = e.key == widget.valor;
    final n = widget.conta(e.key);
    return MergeSemantics(
      child: Semantics(
        selected: sim,
        child: Row(
          children: [
            Expanded(
              child: Text(
                e.value,
                style: sans(
                  14,
                  cor: sim ? Cerrado.vereda : Cerrado.texto,
                  peso: sim ? FontWeight.w700 : FontWeight.w400,
                  altura: 1.3,
                ),
              ),
            ),
            if (n != null) ...[
              const SizedBox(width: 16),
              Text('$n', style: cifra(13, cor: Cerrado.textoApagado)),
            ],
          ],
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final escolha = widget.opcoes[widget.valor] ?? widget.valor;
    return Semantics(
      button: true,
      label: '${widget.nome}: $escolha. Mudar',
      onTap: _abrir,
      excludeSemantics: true,
      child: TextButton(
        onPressed: _abrir,
        style: focoVisivel(
          TextButton.styleFrom(
            backgroundColor: widget.ligado
                ? Cerrado.vereda
                : Cerrado.territorial,
            foregroundColor: widget.ligado ? Cerrado.claro : Cerrado.texto,
            shape: const RoundedRectangleBorder(borderRadius: Raio.m),
            minimumSize: const Size(48, 52),
            padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 6),
            alignment: Alignment.centerLeft,
            visualDensity: VisualDensity.standard,
            tapTargetSize: MaterialTapTargetSize.shrinkWrap,
          ),
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          mainAxisSize: MainAxisSize.min,
          children: [
            Text(
              widget.nome,
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
              style: sans(
                12,
                cor: widget.ligado ? Cerrado.claroSuave : Cerrado.textoApagado,
                altura: 1.25,
              ),
            ),
            LayoutBuilder(
              builder: (context, c) => FittedBox(
                fit: BoxFit.scaleDown,
                alignment: Alignment.centerLeft,
                child: Text(
                  c.maxWidth < 96 ? _curtos[escolha] ?? escolha : escolha,
                  style: sans(
                    13,
                    cor: widget.ligado ? Cerrado.claro : Cerrado.texto,
                    peso: FontWeight.w700,
                    altura: 1.25,
                  ),
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
