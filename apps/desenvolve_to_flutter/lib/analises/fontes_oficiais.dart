/// Fontes oficiais por município: BNDES, IBAMA e as demais que o servidor
/// ligar. Cada uma diz a data do dado, quando foi lida e o que ele não prova.
library;

import 'package:material_ui/material_ui.dart';

import '../cerrado.dart';
import 'blocos_view.dart';
import 'fontes.dart';
import 'formato.dart';
import 'linha_ficha.dart';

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
    'obras do Obrasgov e da CODEVASF',
    'compras abertas do PNCP',
    // A mesma lista da página “De onde vêm os dados”.
    for (final (nome, _) in naoLigadas)
      if (nome != 'Obrasgov' && !jaLigada(nome, ligadas)) nome,
  ];
  return 'O Radar ainda não lê estas fontes, então não há número aqui: '
      '${faltam.sublist(0, faltam.length - 1).join(', ')} e ${faltam.last}.';
}

/// Assunto de cada fonte, na ordem em que a ficha mostra.
const _assuntos = {
  'Ambiente': ['ibama', 'deter', 'queimadas', 'ana'],
  'Terra': ['incra', 'icmbio', 'funai'],
  'Economia e crédito': ['rfb', 'bndes'],
};

/// Uma linha por fonte, agrupada por assunto. Desligadas, não ocupam a tela.
/// Desenho: página “5. Fontes oficiais” do protótipo.
class FichaFontesOficiais extends StatelessWidget {
  const FichaFontesOficiais(this.d, {super.key});

  final Map<String, dynamic> d;

  @override
  Widget build(BuildContext context) {
    final fontes = lista(d['fontes']).map(mapa).toList();
    if (fontes.isEmpty) return const SizedBox.shrink();
    final conhecidas = _assuntos.values.expand((ids) => ids).toSet();
    final grupos = {
      for (final MapEntry(key: nome, value: ids) in _assuntos.entries)
        nome: [
          for (final id in ids) ...fontes.where((f) => texto(f['id']) == id),
        ],
      'Outras fontes': [
        for (final f in fontes)
          if (!conhecidas.contains(texto(f['id']))) f,
      ],
    };
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        const SizedBox(height: 12),
        _apoio(resumoFontes(fontes)),
        for (final MapEntry(key: nome, value: fs) in grupos.entries)
          if (fs.isNotEmpty) ...[
            AssuntoFicha(nome),
            for (final f in fs)
              LinhaFonteFicha(f, key: ValueKey(texto(f['id']))),
          ],
      ],
    );
  }
}

/// “8 fontes: 5 em dia, 2 com base antiga e 1 sem leitura.”
String resumoFontes(List<Map<String, dynamic>> fontes) {
  int n(SituacaoFonte s) => fontes.where((f) => _situacao(f) == s).length;
  final partes = [
    for (final (s, nome) in const [
      (SituacaoFonte.lida, 'em dia'),
      (SituacaoFonte.copiaAntiga, 'com base antiga'),
      (SituacaoFonte.semLeitura, 'sem leitura'),
    ])
      if (n(s) > 0) '${n(s)} $nome',
  ];
  // CAPAG e convênios vêm de outras rotas e trazem a própria data na linha.
  final total = fontes.length == 1
      ? '1 fonte de ambiente, terra e economia'
      : '${fontes.length} fontes de ambiente, terra e economia';
  return partes.length == 1
      ? '$total: ${partes.single}.'
      : '$total: ${partes.sublist(0, partes.length - 1).join(', ')} '
            'e ${partes.last}.';
}

/// O que a linha fechada mostra: o número, o que ele mede e o resto.
({String valor, String apoio}) resumoFonte(Map<String, dynamic> f) {
  if (f['situacao'] != 'lida') {
    return (valor: '', apoio: '${texto(f['motivo'])} Não quer dizer zero.');
  }
  final linhas = lista(f['linhas']).map(mapa).toList();
  if (linhas.isEmpty) return (valor: '', apoio: texto(f['vazio']));
  // Nas queimadas, a última linha é o ano corrente.
  final p = f['id'] == 'queimadas' ? linhas.last : linhas.first;
  if (p['unidade'] == 'texto') {
    final nomes = texto(p['valor']).split('; ');
    return (valor: '${nomes.length}', apoio: '${nomes.join('; ')}.');
  }
  return (
    valor: valorOficial(p),
    apoio: [
      '${texto(p['rotulo'])}.',
      for (final l in linhas)
        if (!identical(l, p)) '${texto(l['rotulo'])}: ${valorOficial(l)}.',
    ].join(' '),
  );
}

/// Uma fonte oficial na forma comum da ficha.
class LinhaFonteFicha extends StatelessWidget {
  const LinhaFonteFicha(this.f, {super.key});

  final Map<String, dynamic> f;

  @override
  Widget build(BuildContext context) {
    final s = _situacao(f);
    final (:valor, :apoio) = resumoFonte(f);
    final licenca = texto(f['licenca']);
    return LinhaFicha(
      titulo: texto(f['titulo']),
      valor: valor,
      apoio: apoio,
      situacao: s,
      origem: [
        texto(f['nome']),
        if (s == SituacaoFonte.semLeitura)
          'ainda sem leitura'
        else
          texto(f['base']),
      ],
      detalhe: [
        for (final l in lista(f['linhas']).map(mapa))
          textoDetalhe('${texto(l['rotulo'])}: ${valorOficial(l)}'),
        textoDetalhe(texto(f['definicao'])),
        if (f['situacao'] == 'lida') textoDetalhe(texto(f['limite'])),
        _apoio(
          [
            lidaEm(f['lido_em']),
            texto(f['intermediario']),
            if (s == SituacaoFonte.copiaAntiga)
              'pode haver dado mais novo na fonte',
            if (licenca.isNotEmpty) 'licença: $licenca',
          ].where((x) => x.isNotEmpty).join('; '),
        ),
        LinkTexto(
          'Conferir em ${texto(f['nome'])}',
          texto(f['pagina']),
          contexto: texto(f['titulo']),
        ),
      ],
    );
  }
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
