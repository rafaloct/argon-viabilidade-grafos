/// Radar de Oportunidades: conclusão, números e passos antes da lista, e um
/// cartão por oportunidade com o que decide se vale seguir.
library;

import 'package:material_ui/material_ui.dart';

import '../cerrado.dart';
import 'blocos_view.dart';
import 'formato.dart';
import 'leitura.dart';
import 'painel.dart';
import 'radar.dart';
import 'territorio.dart';

/// Topo do Radar. Usa a base inteira: não muda com os filtros da tela.
class ResumoRadarView extends StatelessWidget {
  const ResumoRadarView(this.r, {super.key});

  final ResumoRadar r;

  @override
  Widget build(BuildContext context) => Column(
    crossAxisAlignment: CrossAxisAlignment.stretch,
    children: [
      Semantics(
        header: true,
        child: Text('Radar de Oportunidades', style: titulo(22, altura: 1.3)),
      ),
      const SizedBox(height: 10),
      CaixaContexto(child: _conclusao()),
      const SizedBox(height: 18),
      LayoutBuilder(
        builder: (context, c) => Grade(
          colunas: c.maxWidth < 680 ? 1 : 3,
          vao: 12,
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
          'As linhas e os programas vêm do cadastro do próprio Radar.',
        ].join(' '),
        style: sans(12.8, cor: Cerrado.textoSuave, altura: 1.5),
      ),
      const SizedBox(height: 22),
      _cabecalho('Como usar'),
      const SizedBox(height: 10),
      LayoutBuilder(
        builder: (context, c) => Grade(
          colunas: c.maxWidth < 680 ? 1 : 3,
          vao: 12,
          children: const [
            _Passo(
              1,
              'Ache',
              'Filtre por região, vocação, categoria ou nome do município.',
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
      const SizedBox(height: 22),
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
    Semantics(header: true, child: Text(s, style: titulo(17.6, altura: 1.35)));

BoxDecoration _caixa() => BoxDecoration(
  color: Cerrado.cartao,
  border: Border.all(color: Cerrado.borda),
  borderRadius: BorderRadius.circular(10),
);

class _Numero extends StatelessWidget {
  const _Numero(this.valor, this.rotulo, this.definicao);

  final String valor;
  final String rotulo;
  final String definicao;

  @override
  Widget build(BuildContext context) => MergeSemantics(
    child: Container(
      decoration: _caixa(),
      padding: const EdgeInsets.fromLTRB(16, 14, 16, 14),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          FittedBox(
            fit: BoxFit.scaleDown,
            child: Text(
              valor,
              style: titulo(30, cor: Cerrado.vereda, altura: 1.2),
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
          const SizedBox(height: 6),
          Text(
            definicao,
            style: sans(12.8, cor: Cerrado.textoSuave, altura: 1.5),
          ),
        ],
      ),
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
    child: Container(
      decoration: BoxDecoration(
        color: Cerrado.territorial,
        borderRadius: BorderRadius.circular(10),
      ),
      padding: const EdgeInsets.fromLTRB(16, 13, 16, 13),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            '$numero. $nome',
            style: sans(
              14.4,
              cor: Cerrado.vereda,
              peso: FontWeight.w700,
              altura: 1.4,
            ),
          ),
          const SizedBox(height: 3),
          Text(texto, style: sans(13, cor: Cerrado.textoSuave, altura: 1.5)),
        ],
      ),
    ),
  );
}

class GlossarioRadar extends StatefulWidget {
  const GlossarioRadar({super.key});

  @override
  State<GlossarioRadar> createState() => _GlossarioRadarState();
}

class _GlossarioRadarState extends State<GlossarioRadar> {
  var _aberto = false;

  @override
  Widget build(BuildContext context) => Column(
    crossAxisAlignment: CrossAxisAlignment.start,
    children: [
      MergeSemantics(
        child: Semantics(
          expanded: _aberto,
          child: OutlinedButton(
            onPressed: () => setState(() => _aberto = !_aberto),
            style: botaoLeve(),
            child: Text(
              _aberto
                  ? 'Fechar o significado das siglas'
                  : 'O que cada sigla quer dizer',
            ),
          ),
        ),
      ),
      if (_aberto)
        for (final e in glossarioRadar.entries)
          Padding(padding: const EdgeInsets.only(top: 7), child: _Sigla(e.key)),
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
    style: sans(12.8, cor: Cerrado.textoSuave, altura: 1.5),
  );
}

class RadarOportunidades extends StatefulWidget {
  const RadarOportunidades(this.opps, {super.key});

  final List<Map<String, dynamic>> opps;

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
              CartaoOportunidade(o, siglas: novas(o)),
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
    margin: const EdgeInsets.only(bottom: 12),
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
            style: titulo(16.6, altura: 1.4),
          ),
        ),
        Text(s.apoio, style: sans(12.8, cor: Cerrado.textoSuave, altura: 1.5)),
      ],
    ),
  );
}

class CartaoOportunidade extends StatefulWidget {
  const CartaoOportunidade(this.o, {super.key, this.siglas = const []});

  final Map<String, dynamic> o;
  final List<String> siglas;

  @override
  State<CartaoOportunidade> createState() => _CartaoOportunidadeState();
}

class _CartaoOportunidadeState extends State<CartaoOportunidade> {
  var _aberto = false;

  @override
  Widget build(BuildContext context) {
    final o = widget.o;
    final (situacao, tom) = seloSituacao(o);
    final nome = texto(o['titulo']);
    final descricao = texto(o['descricao']);
    final link = texto(o['link_oficial'], texto(o['url_oficial']));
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
          border: Border(left: BorderSide(color: corDoTom(tom), width: 4)),
        ),
        padding: const EdgeInsets.fromLTRB(16, 14, 16, 8),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Wrap(
              spacing: 6,
              runSpacing: 5,
              children: [
                _selo(situacao, tom),
                if (tom != Tom.atencao &&
                    lista(o['pendencias_verificacao']).isNotEmpty)
                  _selo('Pendência de verificação', Tom.atencao),
              ],
            ),
            const SizedBox(height: 8),
            Semantics(
              header: true,
              child: Text(
                nome,
                style: sans(
                  15.4,
                  cor: Cerrado.texto,
                  peso: FontWeight.w700,
                  altura: 1.4,
                ),
              ),
            ),
            const SizedBox(height: 2),
            Text(
              '${texto(o['categoria'])} · ${ondeOportunidade(o)}',
              style: sans(12.4, cor: Cerrado.textoSuave, altura: 1.5),
            ),
            for (final s in widget.siglas) _Sigla(s),
            if (tom == Tom.ruim)
              Container(
                margin: const EdgeInsets.only(top: 10),
                padding: const EdgeInsets.symmetric(
                  horizontal: 11,
                  vertical: 8,
                ),
                decoration: BoxDecoration(
                  color: corDoTom(Tom.ruim).withValues(alpha: 0.08),
                  borderRadius: BorderRadius.circular(6),
                ),
                child: Text(
                  'Por que está impedida: ${motivoImpedimento(o)}',
                  style: sans(12.8, cor: const Color(0xFF7A2412), altura: 1.5),
                ),
              ),
            const SizedBox(height: 12),
            LayoutBuilder(
              builder: (context, c) => Grade(
                colunas: c.maxWidth >= 640 ? 2 : 1,
                vao: 10,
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
                  _fato(
                    'Fonte oficial',
                    siteOficial(o).isEmpty
                        ? 'Endereço não informado'
                        : siteOficial(o),
                  ),
                ],
              ),
            ),
            if (_aberto) ...[
              const SizedBox(height: 12),
              if (descricao.isNotEmpty && descricao != nome)
                Text(
                  descricao,
                  style: sans(13.2, cor: Cerrado.textoSuave, altura: 1.55),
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
                    style: sans(12.6, cor: Cerrado.textoSuave, altura: 1.5),
                  ),
                ),
            ],
            const SizedBox(height: 4),
            Wrap(
              spacing: 22,
              children: [
                if (link.isNotEmpty)
                  _acao(
                    'Abrir fonte oficial',
                    'Abrir fonte oficial de $nome',
                    () => abrirLink(link),
                  ),
                _acao(
                  _aberto ? 'Fechar detalhes' : 'Ver detalhes',
                  '${_aberto ? 'Fechar' : 'Ver'} detalhes de $nome',
                  () => setState(() => _aberto = !_aberto),
                  expandido: _aberto,
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }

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
    String rotuloLido,
    VoidCallback aoTocar, {
    bool? expandido,
  }) => MergeSemantics(
    child: Semantics(
      expanded: expandido,
      child: TextButton(
        onPressed: aoTocar,
        style: focoVisivel(
          TextButton.styleFrom(
            foregroundColor: Cerrado.vereda,
            padding: const EdgeInsets.symmetric(horizontal: 4),
            minimumSize: const Size(48, 48),
            visualDensity: VisualDensity.standard,
            shape: RoundedRectangleBorder(
              borderRadius: BorderRadius.circular(6),
            ),
            textStyle: sans(13.2, peso: FontWeight.w700),
          ),
        ),
        child: Text(rotulo, semanticsLabel: rotuloLido),
      ),
    ),
  );

  Widget _fato(String rotulo, String valor, {bool forte = false}) =>
      MergeSemantics(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              rotulo,
              style: sans(12.2, cor: Cerrado.textoSuave, altura: 1.4),
            ),
            Text(
              valor,
              style: forte
                  ? sans(
                      17,
                      cor: Cerrado.vereda,
                      peso: FontWeight.w700,
                      altura: 1.35,
                    )
                  : sans(
                      13.4,
                      cor: Cerrado.texto,
                      peso: FontWeight.w600,
                      altura: 1.45,
                    ),
            ),
          ],
        ),
      );
}
