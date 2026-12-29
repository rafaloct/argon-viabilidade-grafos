/// O portal da prefeitura na ficha: licitações do ano, próximas datas e o que
/// mais a API dele publica. Portal que não lemos diz por quê, sem número.
library;

import 'package:material_ui/material_ui.dart';

import '../cerrado.dart';
import 'blocos_view.dart';
import 'fontes.dart';
import 'formato.dart';
import 'linha_ficha.dart';
import 'radar.dart';

class TransparenciaView extends StatelessWidget {
  const TransparenciaView(this.d, {super.key});

  final Map<String, dynamic> d;

  @override
  Widget build(BuildContext context) {
    if (d['ativa'] != true) return const SizedBox.shrink();
    final recursos = lista(d['recursos']).map(mapa).toList();
    final compras = recursos.where((r) => r['id'] == 'licitacoes').firstOrNull;
    final total = _total(compras);
    // Sem o ano, o número seria de todos os tempos e não cabe no título.
    final lidas = compras != null && total != null && compras['ano'] != null;
    final lida = d['situacao'] == 'confirmada';
    final sessoes = lista(compras?['sessoes']).map(mapa).toList();
    final lidoEm = compras?['lido_em'] ?? recursos.firstOrNull?['lido_em'];
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        const AssuntoFicha('Portal da prefeitura'),
        LinhaFicha(
          titulo: lidas ? 'Licitações da prefeitura' : 'Transparência',
          valor: lidas ? '${inteiro(total)} em ${compras['ano']}' : '',
          apoio: !lida
              ? _semLeitura
              : lidas
              ? [
                  ?_abertas(compras),
                  if (sessoes.isNotEmpty)
                    'Próxima data no portal: ${_dia(sessoes.first['data'])}.',
                  // A Barco Digital junta tudo na mesma lista.
                  if (d['api'] == 'Barco Digital')
                    'Conta também dispensa e inexigibilidade.',
                ].join(' ')
              : compras == null
              ? 'A API deste portal não publica licitações. Toque para ver o '
                    'que ela publica.'
              : texto(compras['erro']).isNotEmpty
              ? 'As licitações não foram lidas: ${texto(compras['erro'])}.'
              : total != null
              ? '${inteiro(total)} licitações na API, sem separar por ano.'
              : 'O portal respondeu sem licitação. Pode haver registro fora '
                    'da API: confira no portal.',
          situacao: !lida
              ? SituacaoFonte.naoLigada
              : texto(compras?['erro']).isNotEmpty && !lidas
              ? SituacaoFonte.semLeitura
              : recursos.any((r) => r['antiga'] == true)
              ? SituacaoFonte.copiaAntiga
              : SituacaoFonte.lida,
          origem: [
            lida
                ? 'Portal da prefeitura, ${texto(d['api'])}'
                : 'Portal da prefeitura, não lido',
            if (lida) lidaEm(lidoEm),
          ],
          detalhe: [
            if (!lida) textoDetalhe(texto(d['motivo'])),
            if (sessoes.isNotEmpty) ...[
              textoDetalhe('Licitações com data daqui para a frente:'),
              for (final s in sessoes) _sessao(s),
              textoDetalhe(
                'A data é a de abertura ou julgamento que está no portal. '
                'Confira no edital: ela pode mudar.',
              ),
            ],
            for (final r in recursos) textoDetalhe(_recurso(r)),
            if (lida)
              textoDetalhe(
                'Vem do que a prefeitura publica. Sem registro na API não quer '
                'dizer que não exista.',
              ),
            if (texto(d['portal']) case final p when p.isNotEmpty)
              LinkTexto('Abrir o portal', p, contexto: 'Transparência'),
            if (texto(d['documentacao']) case final p when p.isNotEmpty)
              LinkTexto(
                'Ver como a prefeitura publica os dados',
                p,
                contexto: 'Transparência',
              ),
          ],
        ),
      ],
    );
  }

  String get _semLeitura {
    final sistemas = lista(d['sistemas']).join(' e ');
    return d['situacao'] == 'api_pendente'
        ? 'Portal com sistema $sistemas. Ainda não conseguimos ler os dados '
              'dele: toque para ver o motivo.'
        : 'Ainda não reconhecemos o sistema deste portal. Nenhum dado dele '
              'aparece aqui.';
  }

  static int? _total(Map<String, dynamic>? r) => numero(r?['total'])?.toInt();

  static String _dia(Object? iso) {
    final p = DateTime.tryParse(texto(iso));
    return p == null ? '' : diaMesAno(p);
  }

  static String? _abertas(Map<String, dynamic> r) {
    final n = numero(r['abertas'])?.toInt();
    return switch (n) {
      null => null,
      0 => 'Nenhuma marcada como aberta no portal.',
      1 => '1 marcada como aberta no portal.',
      _ => '${inteiro(n)} marcadas como abertas no portal.',
    };
  }

  static String _recurso(Map<String, dynamic> r) {
    final nome = texto(r['nome']);
    final n = _total(r);
    final erro = texto(r['erro']);
    if (n == null) {
      return erro.isEmpty
          ? '$nome: o portal respondeu sem registro.'
          : '$nome: não lido, $erro.';
    }
    final quando = r['ano'] != null
        ? ' em ${r['ano']}'
        : r['id'] == 'ouvidoria'
        ? ' no ano anterior'
        : '';
    return [
      '$nome: ${inteiro(n)}$quando.',
      // O mesmo convênio volta em várias linhas, uma por processo.
      if (r['id'] == 'convenios')
        'Um convênio pode aparecer em mais de um registro.',
      if (erro.isNotEmpty) 'A leitura mais nova falhou: $erro.',
    ].join(' ');
  }

  Widget _sessao(Map<String, dynamic> s) => Padding(
    padding: const EdgeInsets.only(bottom: 10),
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          [
            _dia(s['data']),
            frase(texto(s['modalidade'])),
            if (texto(s['numero']).isNotEmpty) 'nº ${texto(s['numero'])}',
          ].where((x) => x.isNotEmpty).join(' · '),
          style: sans(13, cor: Cerrado.texto, peso: FontWeight.w700),
        ),
        Text(
          frase(texto(s['objeto'])),
          style: sans(13, cor: Cerrado.textoSuave, altura: 1.5),
        ),
      ],
    ),
  );
}

/// TEXTO TODO EM MAIÚSCULA, como os portais gravam, vira frase.
String frase(String s) =>
    s.isEmpty || s != s.toUpperCase() ? s : s[0] + s.substring(1).toLowerCase();
