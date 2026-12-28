/// Radar de Oportunidades: conclusão, números e passos antes da lista, e um
/// cartão por oportunidade com o que decide se vale seguir.
library;

import 'package:material_ui/material_ui.dart';

import '../cerrado.dart';
import 'blocos_view.dart';
import 'formato.dart';
import 'radar.dart';
import 'radar_ferramentas.dart';

/// Topo do Radar. Usa a base inteira: não muda com os filtros da tela.
class ResumoRadarView extends StatelessWidget {
  const ResumoRadarView(this.r, {super.key, this.aoAbrir});

  final ResumoRadar r;

  /// Abre uma oportunidade a partir da linha do tempo.
  final ValueChanged<Map<String, dynamic>>? aoAbrir;

  @override
  Widget build(BuildContext context) => Column(
    crossAxisAlignment: CrossAxisAlignment.stretch,
    children: [
      Semantics(
        header: true,
        child: Text('Radar de Oportunidades', style: titulo(28, altura: 1.2)),
      ),
      const SizedBox(height: 10),
      Text(
        'Números da base inteira. Os filtros da tela não mudam esta parte.',
        style: sans(13, altura: 1.5),
      ),
      const SizedBox(height: 10),
      CaixaContexto(child: _conclusao()),
      const SizedBox(height: 18),
      LayoutBuilder(
        builder: (context, c) => FaixaEditorial(
          colunas: c.maxWidth < 680 ? 1 : 3,
          children: _numeros(),
        ),
      ),
      const SizedBox(height: 10),
      Text(
        [
          if (r.dataBase case final d?)
            'Data-base: ${dataHora(d)}, horário de Brasília, quando o Radar '
                'leu as fontes automáticas.'
          else
            'Data-base não informada pelo servidor.',
          'As linhas e os programas sem dia final vêm do cadastro do próprio '
              'Radar.',
        ].join(' '),
        style: sans(13, cor: Cerrado.textoSuave, altura: 1.5),
      ),
      const SizedBox(height: 22),
      _cabecalho('Como usar'),
      const SizedBox(height: 10),
      LayoutBuilder(
        builder: (context, c) => FaixaEditorial(
          colunas: c.maxWidth < 680 ? 1 : 3,
          children: const [
            _Passo(
              1,
              'Ache',
              'Busque por município, programa, órgão ou autor, ou use os filtros.',
            ),
            _Passo(
              2,
              'Confira se pode',
              'Leia “Quem pode” e “Prazo” e abra a fonte oficial.',
            ),
            _Passo(
              3,
              'Prepare e envie',
              'Monte o projeto aqui no Desenvolve TO. O pedido é enviado por '
                  'você, no canal do órgão ou do banco.',
            ),
          ],
        ),
      ),
      const SizedBox(height: 14),
      const GlossarioRadar(),
      const SizedBox(height: 8),
      MetodologiaRadar(r),
      const LinkTexto('Versão para imprimir', '/equipe#radar'),
      const SizedBox(height: 22),
      LinhaDoTempo(r, aoAbrir: aoAbrir ?? (_) {}),
    ],
  );

  Widget _conclusao() {
    final procurar = r.quantas(SituacaoRadar.procurar);
    final outras = [
      for (final (s, um, varias) in const [
        (
          SituacaoRadar.destinada,
          'já tem destino definido',
          'já têm destino definido',
        ),
        (SituacaoRadar.impedida, 'está impedida', 'estão impedidas'),
        (
          SituacaoRadar.diario,
          'é publicação do Diário Oficial do Estado (DOE)',
          'são publicações do Diário Oficial do Estado (DOE)',
        ),
      ])
        if (r.quantas(s) case final n when n > 0)
          '${inteiro(n)} ${n == 1 ? um : varias}',
    ];
    final cabeca = switch (procurar) {
      0 => 'Hoje o Radar não tem linha ou programa para você procurar.',
      1 => 'Hoje há 1 linha ou programa que você pode procurar.',
      _ =>
        'Hoje há ${inteiro(procurar)} linhas e programas que você pode '
            'procurar.',
    };
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Text(
          cabeca,
          style: sans(
            17,
            cor: Cerrado.texto,
            peso: FontWeight.w700,
            altura: 1.4,
          ),
        ),
        const SizedBox(height: 6),
        Text(
          [
            if (outras.isNotEmpty)
              'O restante não recebe inscrição: ${outras.join('; ')}.',
            if (procurar > 0 && r.comDiaFinal == 0)
              '${procurar == 1 ? 'A que dá para procurar não' : 'Nenhuma das ${inteiro(procurar)}'} '
                  'informa o dia final do prazo. Confirme na fonte antes de '
                  'decidir.',
            if (r.vencemEm30Dias case final v? when v > 0)
              '${inteiro(v)} ${v == 1 ? 'vence' : 'vencem'} em 30 dias. '
                  'Confira na fonte se você pode pedir.',
          ].join(' '),
          style: sans(14, cor: Cerrado.textoSuave, altura: 1.55),
        ),
      ],
    );
  }

  List<Widget> _numeros() {
    final diario = r.quantas(SituacaoRadar.diario);
    final vencem = r.vencemEm30Dias;
    final procurar = r.quantas(SituacaoRadar.procurar);
    return [
      _Numero(
        inteiro(r.total),
        'oportunidades no Radar',
        'Tudo o que o Radar lista hoje, em qualquer situação. Para procurar: '
            '${inteiro(procurar)}.',
      ),
      _Numero(
        r.comValor == 0 ? 'Sem valor' : valorCurto(r.valorTotal),
        'valor total informado',
        [
          'Soma das ${inteiro(r.comValor)} que informam valor'
              '${diario > 0 ? ', sem as publicações do DOE' : ''}.',
          if (r.valorNacional > 0)
            '${valorCurto(r.valorNacional)} são do país todo ou da Região '
                'Norte. Sem isso: '
                '${valorCurto(r.valorTotal - r.valorNacional)}.',
          'Não é dinheiro reservado para você.',
        ].join(' '),
      ),
      _Numero(
        vencem == null ? 'Sem data' : inteiro(vencem),
        vencem == 1 ? 'vence em 30 dias' : 'vencem em 30 dias',
        vencem != null
            ? 'Contados da data-base. Só ${inteiro(r.comDiaFinal)} de '
                  '${inteiro(procurar)} informam o dia final; as outras podem '
                  'vencer antes.'
            : r.dataBase == null
            ? 'Sem data-base não dá para contar os 30 dias.'
            : 'Nenhuma das ${inteiro(procurar)} informa o dia final, então não '
                  'dá para contar. Isso não quer dizer que nada vence.',
      ),
    ];
  }
}

Widget _cabecalho(String s) =>
    Semantics(header: true, child: Text(s, style: titulo(19, altura: 1.35)));

class _Numero extends StatelessWidget {
  const _Numero(this.valor, this.rotulo, this.definicao);

  final String valor;
  final String rotulo;
  final String definicao;

  @override
  Widget build(BuildContext context) => MergeSemantics(
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        FittedBox(
          fit: BoxFit.scaleDown,
          child: Text(
            valor,
            style: cifra(34, cor: Cerrado.vereda, altura: 1.15),
          ),
        ),
        Text(
          rotulo,
          style: sans(
            14,
            cor: Cerrado.texto,
            peso: FontWeight.w700,
            altura: 1.4,
          ),
        ),
        const SizedBox(height: 4),
        Text(definicao, style: sans(13, cor: Cerrado.textoSuave, altura: 1.5)),
      ],
    ),
  );
}

class _Passo extends StatelessWidget {
  const _Passo(this.numero, this.nome, this.texto);

  final int numero;
  final String nome;
  final String texto;

  @override
  Widget build(BuildContext context) => MergeSemantics(
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          '$numero. $nome',
          style: sans(
            14,
            cor: Cerrado.vereda,
            peso: FontWeight.w700,
            altura: 1.4,
          ),
        ),
        const SizedBox(height: 3),
        Text(texto, style: sans(13, cor: Cerrado.textoSuave, altura: 1.5)),
      ],
    ),
  );
}

class GlossarioRadar extends StatelessWidget {
  const GlossarioRadar({super.key});

  @override
  Widget build(BuildContext context) => Recolhivel(
    abrir: 'O que cada sigla quer dizer',
    fechar: 'Fechar o significado das siglas',
    children: [
      for (final s in glossarioRadar.keys)
        Padding(padding: const EdgeInsets.only(top: 7), child: _Sigla(s)),
    ],
  );
}

class _Sigla extends StatelessWidget {
  const _Sigla(this.sigla);

  final String sigla;

  @override
  Widget build(BuildContext context) => Text.rich(
    TextSpan(
      children: [
        TextSpan(
          text: '$sigla: ',
          style: const TextStyle(fontWeight: FontWeight.w700),
        ),
        TextSpan(text: glossarioRadar[sigla]),
      ],
    ),
    style: sans(13, cor: Cerrado.textoSuave, altura: 1.5),
  );
}
