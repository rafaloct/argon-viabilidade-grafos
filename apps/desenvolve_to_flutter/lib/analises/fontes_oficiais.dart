/// Fontes oficiais por município: BNDES, IBAMA e as demais que o servidor
/// ligar. Cada uma diz a data do dado, quando foi lida e o que ele não prova.
library;

import 'package:material_ui/material_ui.dart';

import '../cerrado.dart';
import 'fontes.dart';
import 'formato.dart';

String rotaFontesOficiais([Object? codigoIbge]) => codigoIbge == null
    ? '/territorial/fontes-oficiais'
    : '/territorial/fontes-oficiais/$codigoIbge';

SituacaoFonte _situacao(Map<String, dynamic> f) => f['situacao'] != 'lida'
    ? SituacaoFonte.semLeitura
    : f['pode_haver_mais_nova'] == true
    ? SituacaoFonte.copiaAntiga
    : SituacaoFonte.lida;

List<String> _datas(Map<String, dynamic> f) => [
  if (f['situacao'] != 'lida') 'ainda sem leitura',
  texto(f['base']),
  lidaEm(f['lido_em']),
  texto(f['intermediario']),
  if (f['pode_haver_mais_nova'] == true) 'pode haver dado mais novo na fonte',
];

/// Uma linha por fonte ligada, para a página “De onde vêm os dados”.
List<Fonte> estadoFontesOficiais(Map<String, dynamic> d) => [
  for (final f in lista(d['fontes']).map(mapa))
    (
      nome: texto(f['nome']),
      mostra: '${texto(f['titulo'])}, na ficha do município.',
      situacao: _situacao(f),
      datas: f['situacao'] == 'lida'
          ? [
              ..._datas(f),
              '${numero(f['municipios_com_registro'])?.toInt() ?? 0} '
                  'municípios com registro',
            ].where((s) => s.isNotEmpty).join(' · ')
          : texto(f['motivo']),
    ),
];

/// “INPE” já está ligada quando o servidor manda “INPE” ou “INPE Queimadas”.
bool jaLigada(String nome, List<Fonte>? ligadas) =>
    ligadas?.any((f) => f.nome == nome || f.nome.startsWith('$nome ')) ?? false;

/// O que a ficha avisa que ainda não lê, sem as fontes já ligadas.
String avisoNaoLidas(List<Fonte>? ligadas) {
  final faltam = [
    for (final nome in const [
      'obras do Obrasgov e da CODEVASF',
      'compras abertas do PNCP',
      'Siconfi',
      'CAPAG',
      'MapBiomas',
      'INPE',
    ])
      if (!jaLigada(nome, ligadas)) nome,
  ];
  return 'O Radar ainda não lê estas fontes, então não há número aqui: '
      '${faltam.sublist(0, faltam.length - 1).join(', ')} e ${faltam.last}.';
}

/// Um cartão por fonte. Desligadas, não ocupam a tela.
class FichaFontesOficiais extends StatelessWidget {
  const FichaFontesOficiais(this.d, {super.key});

  final Map<String, dynamic> d;

  @override
  Widget build(BuildContext context) => Column(
    crossAxisAlignment: CrossAxisAlignment.stretch,
    children: [for (final f in lista(d['fontes']).map(mapa)) _cartao(f)],
  );

  static Widget _cartao(Map<String, dynamic> f) {
    final lida = f['situacao'] == 'lida';
    final linhas = lista(f['linhas']).map(mapa).toList();
    return SecaoDados(
      texto(f['titulo']),
      children: [
        if (!lida)
          _apoio(
            '${texto(f['motivo'])} Sem número aqui, o que não quer dizer que '
            'seja zero.',
          )
        else if (linhas.isEmpty)
          _apoio(texto(f['vazio']))
        else
          for (final l in linhas) _linha(l),
        const SizedBox(height: 6),
        _apoio(texto(f['definicao'])),
        if (lida) _apoio(texto(f['limite'])),
        SeloFonte(
          texto(f['nome']),
          datas: _datas(f),
          situacao: _situacao(f),
          link: texto(f['pagina']),
        ),
        if (texto(f['licenca']) case final l when l.isNotEmpty)
          Text('Licença: $l', style: rotulo(cor: Cerrado.textoApagado)),
      ],
    );
  }

  static Widget _linha(Map<String, dynamic> l) => MergeSemantics(
    child: Padding(
      padding: const EdgeInsets.only(bottom: 6),
      child: Wrap(
        spacing: 8,
        crossAxisAlignment: WrapCrossAlignment.center,
        children: [
          Text(
            '${texto(l['rotulo'])}:',
            style: sans(14, cor: Cerrado.texto, altura: 1.45),
          ),
          Text(
            valorOficial(l),
            style: sans(
              14,
              cor: Cerrado.vereda,
              peso: FontWeight.w700,
              altura: 1.45,
            ),
          ),
        ],
      ),
    ),
  );
}

String valorOficial(Map<String, dynamic> l) {
  final n = numero(l['valor']);
  return switch (l['unidade']) {
    'texto' => texto(l['valor']),
    _ when n == null => 'não informado',
    'rs' => brl(n),
    'ha' => '${inteiro(n.round())} ha',
    _ => inteiro(n.round()),
  };
}

Text _apoio(String s) =>
    Text(s, style: sans(13, cor: Cerrado.textoSuave, altura: 1.5));
