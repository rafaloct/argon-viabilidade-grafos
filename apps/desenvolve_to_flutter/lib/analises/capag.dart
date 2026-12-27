/// CAPAG: a nota do Tesouro Nacional para as contas da prefeitura.
library;

import 'package:material_ui/material_ui.dart';

import '../cerrado.dart';
import 'blocos_view.dart';
import 'fontes.dart';
import 'formato.dart';
import 'radar.dart';
import 'radar_ferramentas.dart';

const rotaCapag = '/territorial/capag';

/// Resposta de [rotaCapag] com a leitura ligada; nula com ela desligada.
class Capag {
  const Capag._(this.dados);

  static Capag? de(Map<String, dynamic> d) =>
      d['ativa'] == true ? Capag._(d) : null;

  final Map<String, dynamic> dados;

  Map<String, dynamic>? municipio(Object? codigoIbge) {
    final m = mapa(mapa(dados['municipios'])['$codigoIbge']);
    return m.isEmpty ? null : m;
  }

  /// Nota curta para a tabela e a lista.
  String curta(Object? codigoIbge) {
    final m = municipio(codigoIbge);
    if (m == null) return 'Sem registro';
    final nota = texto(m['nota']);
    return _ordem.contains(nota) ? nota : 'Sem nota';
  }

  /// Da melhor para a pior; sem nota fica nulo e vai para o fim.
  int? posicao(Object? codigoIbge) {
    final i = _ordem.indexOf(texto(municipio(codigoIbge)?['nota']));
    return i < 0 ? null : i;
  }

  static const _ordem = ['A+', 'A', 'B+', 'B', 'C', 'D'];

  String get referencia => [
    if (DateTime.tryParse(texto(dados['posicao'])) case final p?)
      'Posição de ${diaMesAno(p)}',
    'contas de ${texto(dados['ano_base'])}',
  ].join(', ');

  Fonte get fonte => (
    nome: 'CAPAG',
    mostra:
        'Nota das contas da prefeitura, na ficha e na tabela de municípios. '
        'O Tesouro calcula com o que a prefeitura declara no Siconfi.',
    situacao: SituacaoFonte.lida,
    datas: '$referencia.',
  );
}

class CapagView extends StatelessWidget {
  const CapagView(this.capag, this.codigoIbge, {super.key});

  final Capag capag;
  final Object? codigoIbge;

  @override
  Widget build(BuildContext context) {
    final d = capag.dados;
    final m = capag.municipio(codigoIbge);
    Widget linha(String s) =>
        Text(s, style: sans(13, cor: Cerrado.textoSuave, altura: 1.5));
    final nota = capag.curta(codigoIbge);
    return SecaoDados(
      'Contas da prefeitura (CAPAG)',
      children: [
        if (m == null)
          linha('Sem registro na base.')
        else ...[
          Text(
            nota == 'Sem nota' ? nota : 'Nota $nota',
            style: titulo(22, cor: Cerrado.vereda, altura: 1.25),
          ),
          const SizedBox(height: 4),
          linha(texto(m['leitura'])),
          const SizedBox(height: 8),
          for (final s in indicadoresCapag(m)) linha(s),
        ],
        const SizedBox(height: 8),
        linha(texto(d['definicao'])),
        linha(texto(d['limite'])),
        const SizedBox(height: 8),
        Recolhivel(
          abrir: 'Como ler as notas da CAPAG',
          fechar: 'Fechar como ler as notas da CAPAG',
          children: [
            const SizedBox(height: 8),
            linha(
              'A final vai de A a D. O sinal de mais é para quem também tem '
              'Aicf, a melhor nota de qualidade das informações fiscais.',
            ),
            if (texto(m?['observacao']) case final o when o.isNotEmpty)
              linha('Observação do Tesouro: $o'),
            LinkTexto(
              'Ler a portaria',
              texto(d['regra_url']),
              contexto: 'CAPAG',
            ),
          ],
        ),
        SeloFonte(
          'Tesouro Nacional (CAPAG), licença ${texto(d['licenca'])}',
          datas: [
            capag.referencia,
            if (d['pode_haver_mais_nova'] == true)
              'o Tesouro já pode ter publicado uma posição mais nova',
          ],
          situacao: d['pode_haver_mais_nova'] == true
              ? SituacaoFonte.copiaAntiga
              : SituacaoFonte.lida,
          link: texto(d['pagina']),
        ),
      ],
    );
  }
}

/// Os três indicadores em frases. O que o Tesouro não calculou fica dito.
List<String> indicadoresCapag(Map<String, dynamic> m) {
  String linha(String nome, String chave, String Function(double) f) {
    final i = mapa(m[chave]);
    final v = numero(i['valor']);
    return v == null
        ? '$nome: o Tesouro não calculou.'
        : '$nome, nota ${texto(i['nota'])}: ${f(v)}';
  }

  return [
    linha(
      'Endividamento',
      'endividamento',
      (v) => 'a dívida equivale a ${fracaoPct(v, 1)} da receita de um ano.',
    ),
    linha(
      'Poupança corrente',
      'poupanca_corrente',
      (v) =>
          'as despesas do dia a dia usam ${fracaoPct(v, 1)} das receitas, '
          'em três anos de contas.',
    ),
    linha(
      'Liquidez',
      'liquidez_relativa',
      (v) => v < 0
          ? 'falta caixa livre, o equivalente a ${fracaoPct(-v, 1)} da receita '
                'de um ano.'
          : 'o caixa livre equivale a ${fracaoPct(v, 1)} da receita de um ano.',
    ),
    if (texto(m['icf']) case final q when q.isNotEmpty)
      'Qualidade das informações fiscais: $q, de Aicf (melhor) a Eicf (pior).',
  ];
}
