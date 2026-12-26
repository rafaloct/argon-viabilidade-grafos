/// Radar de Oportunidades: conclusão, números e passos antes da lista, e um
/// cartão por oportunidade com o que decide se vale seguir.
library;

import 'package:material_ui/material_ui.dart';

import '../cerrado.dart';
import 'blocos_view.dart';
import 'formato.dart';
import 'leitura.dart';
import 'navegador.dart';
import 'parlamentares.dart';
import 'radar.dart';
import 'radar_ferramentas.dart';
import 'territorio.dart';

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
            '${valorCurto(r.valorNacional)} são do Plano Safra, para o país '
                'todo. Sem ele: ${valorCurto(r.valorTotal - r.valorNacional)}.',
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

class RadarOportunidades extends StatefulWidget {
  const RadarOportunidades(this.opps, {super.key, this.favoritos});

  final List<Map<String, dynamic>> opps;
  final Favoritos? favoritos;

  @override
  State<RadarOportunidades> createState() => _RadarOportunidadesState();
}

class _RadarOportunidadesState extends State<RadarOportunidades> {
  static const _primeiros = 6;
  final _mostrar = <SituacaoRadar, int>{};

  @override
  Widget build(BuildContext context) {
    // Cada sigla é explicada no primeiro cartão visível em que aparece.
    final vistas = <String>{};
    List<String> novas(Map<String, dynamic> o) => [
      for (final s in siglasEm(
        '${texto(o['titulo'])} ${texto(o['categoria'])} ${quemPode(o)}',
      ))
        if (vistas.add(s)) s,
    ];
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        for (final e in agruparRadar(widget.opps).entries)
          if (e.value.isNotEmpty) ...[
            _grupo(e.key, e.value.length),
            for (final o in e.value.take(_mostrar[e.key] ?? _primeiros))
              CartaoOportunidade(
                o,
                siglas: novas(o),
                favoritos: widget.favoritos,
              ),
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

  Widget _grupo(SituacaoRadar s, int n) => Container(
    margin: EdgeInsets.zero,
    padding: const EdgeInsets.only(bottom: 7),
    decoration: const BoxDecoration(
      border: Border(bottom: BorderSide(color: Cerrado.vereda, width: 2)),
    ),
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Semantics(
          header: true,
          child: Text(
            '${s.nome} (${inteiro(n)})',
            style: titulo(19, altura: 1.4),
          ),
        ),
        Text(s.apoio, style: sans(13, cor: Cerrado.textoSuave, altura: 1.5)),
      ],
    ),
  );
}

class CartaoOportunidade extends StatefulWidget {
  const CartaoOportunidade(
    this.o, {
    super.key,
    this.siglas = const [],
    this.favoritos,
    this.aberto = false,
  });

  final Map<String, dynamic> o;
  final List<String> siglas;
  final Favoritos? favoritos;

  /// Começa com os detalhes à mostra.
  final bool aberto;

  @override
  State<CartaoOportunidade> createState() => _CartaoOportunidadeState();
}

class _CartaoOportunidadeState extends State<CartaoOportunidade> {
  late var _aberto = widget.aberto;

  @override
  Widget build(BuildContext context) {
    final o = widget.o;
    final (situacao, tom) = seloSituacao(o);
    final nome = texto(o['titulo']);
    final descricao = semCodigoCru(texto(o['descricao']));
    final link = texto(o['link_oficial'], texto(o['url_oficial']));
    // Linha da lista, e não cartão solto: o fio separa uma da outra.
    return Container(
      decoration: const BoxDecoration(
        border: Border(bottom: BorderSide(color: Cerrado.borda)),
      ),
      padding: const EdgeInsets.fromLTRB(0, 16, 0, 8),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Wrap(
            spacing: 16,
            runSpacing: 4,
            children: [
              Selo(situacao, tom),
              if (tom != Tom.atencao &&
                  lista(o['pendencias_verificacao']).isNotEmpty)
                Selo('Pendência de verificação', Tom.atencao),
            ],
          ),
          const SizedBox(height: 8),
          Semantics(
            header: true,
            child: Text(
              nome,
              style: sans(
                15,
                cor: Cerrado.texto,
                peso: FontWeight.w700,
                altura: 1.4,
              ),
            ),
          ),
          const SizedBox(height: 2),
          Text(
            '${texto(o['categoria'])} · ${ondeOportunidade(o)}',
            style: sans(13, cor: Cerrado.textoSuave, altura: 1.5),
          ),
          for (final s in widget.siglas) _Sigla(s),
          if (tom == Tom.ruim)
            Container(
              margin: const EdgeInsets.only(top: 10),
              padding: const EdgeInsets.symmetric(horizontal: 11, vertical: 8),
              decoration: BoxDecoration(
                color: const Color(0xFFFBEFEA),
                borderRadius: Raio.p,
              ),
              child: Text(
                'Por que está impedida: ${motivoImpedimento(o)}',
                style: sans(13, cor: Cerrado.perigo, altura: 1.5),
              ),
            ),
          const SizedBox(height: 12),
          LayoutBuilder(
            builder: (context, c) => Grade(
              colunas: c.maxWidth >= 860
                  ? 3
                  : c.maxWidth >= 480
                  ? 2
                  : 1,
              vao: 14,
              children: [
                _fato('Quem pode', quemPode(o)),
                _fato(
                  situacaoRadar(o) == SituacaoRadar.diario
                      ? 'Valor citado no texto'
                      : 'Valor',
                  valorOportunidade(o),
                  forte: (numero(o['valor_global']) ?? 0) > 0,
                ),
                _fato('Prazo', prazoOportunidade(o)),
              ],
            ),
          ),
          if (autorEmenda(o) case final autor when autor.isNotEmpty) ...[
            const SizedBox(height: 12),
            AutoriaEmenda(autor),
          ],
          if (_aberto) ...[
            const SizedBox(height: 12),
            if (descricao.isNotEmpty && descricao != nome)
              Text(
                descricao,
                style: sans(13, cor: Cerrado.textoSuave, altura: 1.55),
              ),
            for (final d in [
              if (texto(o['status']).isNotEmpty)
                'Situação na fonte: ${texto(o['status'])}',
              ...detalhesOportunidade(o),
            ])
              Padding(
                padding: const EdgeInsets.only(top: 3),
                child: Text(
                  d,
                  style: sans(13, cor: Cerrado.textoSuave, altura: 1.5),
                ),
              ),
          ],
          const SizedBox(height: 4),
          Wrap(
            spacing: 22,
            children: [
              if (link.isNotEmpty)
                AcaoTexto(
                  siteOficial(o).isEmpty
                      ? 'Abrir fonte oficial'
                      : 'Abrir ${siteOficial(o)}',
                  () => abrirLink(link),
                  lido: 'Abrir fonte oficial de $nome',
                ),
              AcaoTexto(
                _aberto ? 'Fechar detalhes' : 'Ver detalhes',
                () => setState(() => _aberto = !_aberto),
                lido: '${_aberto ? 'Fechar' : 'Ver'} detalhes de $nome',
                expandido: _aberto,
              ),
              if (texto(o['id']).isNotEmpty)
                AcaoTexto(
                  'Resumo em 1 folha',
                  () => abrirLink(
                    '/equipe#folha-oportunidade=${Uri.encodeComponent(texto(o['id']))}',
                  ),
                  lido: 'Imprimir resumo em 1 folha de $nome',
                ),
              if (widget.favoritos case final f? when texto(o['id']).isNotEmpty)
                BotaoSalvar(f, Favoritos.oportunidade(o['id']), nome),
            ],
          ),
        ],
      ),
    );
  }

  Widget _fato(String rotulo, String valor, {bool forte = false}) =>
      MergeSemantics(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(rotulo, style: sans(12, cor: Cerrado.textoSuave, altura: 1.4)),
            Text(
              valor,
              style: forte
                  ? cifra(17, cor: Cerrado.vereda)
                  : sans(
                      14,
                      cor: Cerrado.texto,
                      peso: FontWeight.w600,
                      altura: 1.45,
                    ),
            ),
          ],
        ),
      );
}
