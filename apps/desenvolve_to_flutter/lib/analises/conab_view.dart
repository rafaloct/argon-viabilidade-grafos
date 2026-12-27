/// Preço, custo e safra da CONAB: na ficha do município e, como referência
/// opcional, no simulador. Nada entra em um campo sem a pessoa tocar no botão.
library;

import 'package:material_ui/material_ui.dart';

import '../cerrado.dart';
import 'blocos_view.dart';
import 'cadeias.dart';
import 'campos.dart';
import 'conab.dart';
import 'fontes.dart';
import 'formato.dart';
import 'painel.dart';
import 'radar_ferramentas.dart';

class _LinhaView extends StatelessWidget {
  const _LinhaView(this.l);

  final LinhaConab l;

  @override
  Widget build(BuildContext context) {
    final cadeia = cadeiaDoGrupo(l.grupo);
    return MergeSemantics(
      child: Container(
        padding: const EdgeInsets.symmetric(vertical: 8),
        decoration: const BoxDecoration(
          border: Border(bottom: BorderSide(color: Cerrado.bordaSutil)),
        ),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            if (cadeia != null) ...[
              Padding(
                padding: const EdgeInsets.only(top: 2),
                child: IconeCadeia(cadeia),
              ),
              const SizedBox(width: 10),
            ],
            Expanded(
              flex: 3,
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    l.nome,
                    style: sans(
                      14,
                      cor: Cerrado.texto,
                      peso: FontWeight.w600,
                      altura: 1.35,
                    ),
                  ),
                  Text(l.origem, style: sans(12, altura: 1.45)),
                ],
              ),
            ),
            const SizedBox(width: 12),
            Expanded(
              flex: 2,
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.end,
                children: [
                  Text(l.valor, style: cifra(14)),
                  Text(
                    l.unidade,
                    textAlign: TextAlign.right,
                    style: sans(12, altura: 1.45),
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}

/// Bloco da ficha do município. Desligado ou sem dado, não ocupa a tela.
class FichaConab extends StatelessWidget {
  const FichaConab(this.d, {super.key});

  final Map<String, dynamic> d;

  Widget _grupo(String nome, List<LinhaConab> linhas, [String nota = '']) =>
      Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Container(
            padding: const EdgeInsets.only(top: 12, bottom: 4),
            decoration: const BoxDecoration(
              border: Border(bottom: BorderSide(color: Cerrado.bordaSutil)),
            ),
            child: Semantics(
              header: true,
              child: Text(
                nome,
                style: sans(
                  13,
                  cor: Cerrado.textoSuave,
                  peso: FontWeight.w700,
                  altura: 1.35,
                ),
              ),
            ),
          ),
          for (final l in linhas) _LinhaView(l),
          if (nota.isNotEmpty)
            Padding(
              padding: const EdgeInsets.only(top: 8),
              child: Text(nota, style: sans(12, altura: 1.45)),
            ),
        ],
      );

  @override
  Widget build(BuildContext context) {
    final precos = precosConab(d);
    final custos = custosConab(d);
    final safras = safrasConab(d);
    if (d['ativa'] != true ||
        (precos.length + custos.length + safras.length) == 0) {
      return const SizedBox.shrink();
    }
    return SecaoDados(
      'Preço, custo e safra (CONAB)',
      children: [
        if (precos.isNotEmpty)
          _grupo('Preço pago ao produtor', precos, notasPreco(d)),
        if (custos.isNotEmpty)
          _grupo(
            'Custo operacional de produção',
            custos,
            'É a conta de uma fazenda típica do município citado, da '
                'agricultura empresarial. Não inclui a renda da terra e do '
                'capital.',
          ),
        if (safras.isNotEmpty) _grupo(tituloSafra(d), safras),
        const SizedBox(height: 8),
        Text(fontesConab(d), style: sans(12, altura: 1.45)),
        LinkTexto(
          'Portal de Informações da Conab',
          texto(d['portal']),
          contexto: 'preços, custos e safras da Conab',
        ),
      ],
    );
  }
}

/// Um valor da CONAB que a pessoa aceitou, para mostrar a origem e desfazer.
class _Aceite {
  const _Aceite(this.antes, this.agora, this.origem);

  final String antes;
  final String agora;
  final String origem;
}

const _alvos = {
  'precoMP': 'custo da matéria-prima',
  'precoVenda': 'preço de venda',
};

/// Referência opcional no simulador. Mostra o valor ao lado do que está no
/// campo; só troca quando a pessoa toca em “Usar”, e a troca pode ser desfeita.
class ReferenciaConab extends StatefulWidget {
  const ReferenciaConab({
    super.key,
    required this.municipio,
    required this.ler,
    required this.valorAtual,
    required this.aoAceitar,
  });

  final String municipio;
  final Future<Map<String, dynamic>> Function(String rota) ler;
  final String Function(String campo) valorAtual;
  final void Function(String campo, String valor) aoAceitar;

  @override
  State<ReferenciaConab> createState() => _ReferenciaConabState();
}

class _ReferenciaConabState extends State<ReferenciaConab> {
  final _pedidos = <String, Future<Map<String, dynamic>>>{};
  final _aceites = <String, _Aceite>{};
  var _aberto = false;
  var _produto = '';

  void _usar(String campo, Map<String, dynamic> p) {
    final valor = valorDigitado(p['por_kg']);
    final atual = widget.valorAtual(campo);
    final anterior = _aceites[campo];
    setState(() {
      _aceites[campo] = _Aceite(
        // Troca em cima de troca: desfazer volta ao que a pessoa digitou.
        anterior != null && anterior.agora == atual ? anterior.antes : atual,
        valor,
        origemSugestao(p),
      );
    });
    widget.aoAceitar(campo, valor);
  }

  void _desfazer(String campo) {
    final a = _aceites[campo]!;
    setState(() => _aceites.remove(campo));
    widget.aoAceitar(campo, a.antes);
  }

  @override
  Widget build(BuildContext context) => Column(
    crossAxisAlignment: CrossAxisAlignment.stretch,
    children: [
      Align(
        alignment: Alignment.centerLeft,
        child: Semantics(
          expanded: _aberto,
          child: OutlinedButton(
            onPressed: () => setState(() => _aberto = !_aberto),
            style: botaoLeve(),
            child: Text(
              _aberto
                  ? 'Fechar preços de referência'
                  : 'Ver preços de referência da CONAB (opcional)',
            ),
          ),
        ),
      ),
      if (_aberto)
        Padding(
          padding: const EdgeInsets.only(top: 12),
          child: Carregando(
            key: ValueKey(widget.municipio),
            pedir: () => _pedidos.putIfAbsent(
              widget.municipio,
              () => widget.ler(rotaConab(widget.municipio)),
            ),
            esquecer: () => _pedidos.remove(widget.municipio),
            aguarde: 'Buscando os preços…',
            construir: _escolha,
          ),
        ),
      for (final MapEntry(key: campo, value: a) in _aceites.entries)
        // Valor mudado à mão depois do aceite já não é da CONAB.
        if (widget.valorAtual(campo) == a.agora)
          Semantics(
            liveRegion: true,
            container: true,
            child: Padding(
              padding: const EdgeInsets.only(top: 12),
              child: CaixaContexto(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      'No ${_alvos[campo]}: R\$\u00a0${a.agora} por quilo. '
                      'Fonte: Conab (${a.origem}). '
                      '${a.antes.trim().isEmpty ? 'O campo estava vazio.' : 'Antes: R\$\u00a0${a.antes}.'}',
                      style: sans(13, cor: Cerrado.textoSuave),
                    ),
                    AcaoTexto(
                      'Desfazer',
                      () => _desfazer(campo),
                      lido: 'Desfazer a troca no ${_alvos[campo]}',
                    ),
                  ],
                ),
              ),
            ),
          ),
    ],
  );

  Widget _escolha(Map<String, dynamic> d) {
    final sugestoes = {
      for (final p in lista(d['sugestoes']).map(mapa)) texto(p['id']): p,
    };
    if (sugestoes.isEmpty) {
      return Text(
        'Sem preço da CONAB guardado agora. Informe o valor que você conhece.',
        style: sans(13),
      );
    }
    final p = sugestoes[_produto];
    final custo = lista(d['custos'])
        .map(mapa)
        .where((c) => p != null && c['id'] == p['id'])
        .firstOrNull;
    final safra = lista(d['safras'])
        .map(mapa)
        .where((s) => p != null && s['grupo'] == p['grupo'])
        .firstOrNull;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        CampoLista(
          rotulo: 'Produto',
          valor: p == null ? '' : _produto,
          opcoes: {
            '': 'Escolha o produto…',
            for (final e in sugestoes.entries) e.key: texto(e.value['produto']),
          },
          aoMudar: (v) => setState(() => _produto = v),
        ),
        if (p != null) ...[
          const SizedBox(height: 8),
          if (cadeiaDoGrupo(texto(p['grupo'])) case final cadeia?)
            InsumoProduto(
              cadeia: cadeia,
              insumo: texto(p['produto']),
              valorInsumo: '${reais(p['por_kg'])} por quilo',
              fonteDataTipoInsumo:
                  'Tipo: dado oficial · Conab (${texto(p['praca'])}, ${mesAno(p['data'])})',
              custoFormulario: widget.valorAtual('precoMP').trim().isEmpty
                  ? 'No formulário: custo ainda vazio'
                  : 'No formulário: R\$\u00a0${widget.valorAtual('precoMP')} por quilo (informado)',
              produto: widget.valorAtual('produtoPrincipal').trim().isEmpty
                  ? 'Produto final no formulário'
                  : widget.valorAtual('produtoPrincipal').trim(),
              valorVenda: widget.valorAtual('precoVenda').trim().isEmpty
                  ? 'a preencher'
                  : 'R\$\u00a0${widget.valorAtual('precoVenda')} por quilo',
              cadeiaProduto: cadeiasDoTexto(
                widget.valorAtual('produtoPrincipal'),
              ).firstOrNull,
            ),
          _LinhaView(
            LinhaConab(
              'Preço pago ao produtor',
              origemSugestao(p),
              reais(p['por_kg']),
              'por quilo',
              grupo: texto(p['grupo']),
            ),
          ),
          if (custo != null)
            _LinhaView(
              LinhaConab(
                'Custo operacional, só para comparar',
                '${texto(custo['praca'])}, ${mesAno(custo['data'])}',
                reais(custo['operacional_unidade']),
                'por ${texto(custo['unidade'])}',
                grupo: texto(custo['grupo']),
              ),
            ),
          if (safra != null)
            _LinhaView(
              LinhaConab(
                'Safra do Tocantins, só para comparar',
                '${texto(safra['safra'])}, ${texto(safra['levantamento'])}',
                safrasConab({
                  'safras': [safra],
                }).first.valor,
                'previsão',
                grupo: texto(safra['grupo']),
              ),
            ),
          if (texto(p['aviso']).isNotEmpty)
            Padding(
              padding: const EdgeInsets.only(top: 8),
              child: Text(
                '${texto(p['produto'])}: ${texto(p['aviso'])}',
                style: sans(13),
              ),
            ),
          const SizedBox(height: 8),
          Wrap(
            spacing: 14,
            runSpacing: 8,
            crossAxisAlignment: WrapCrossAlignment.center,
            children: [
              OutlinedButton(
                onPressed: () => _usar('precoMP', p),
                style: botaoLeve(),
                child: Text(
                  'Usar ${reais(p['por_kg'])} no ${_alvos['precoMP']} '
                  '(${widget.valorAtual('precoMP').trim().isEmpty ? 'vazio agora' : 'hoje R\$\u00a0${widget.valorAtual('precoMP')}'})',
                ),
              ),
              AcaoTexto(
                'Usar ${reais(p['por_kg'])} no ${_alvos['precoVenda']} '
                '(${widget.valorAtual('precoVenda').trim().isEmpty ? 'vazio agora' : 'hoje R\$\u00a0${widget.valorAtual('precoVenda')}'})',
                () => _usar('precoVenda', p),
              ),
            ],
          ),
        ],
        const SizedBox(height: 8),
        Text(
          '${fontesConab(d)} É referência: o seu preço real vale mais.',
          style: sans(12, altura: 1.45),
        ),
      ],
    );
  }
}
