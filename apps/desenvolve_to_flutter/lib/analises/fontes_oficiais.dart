/// Fontes oficiais por município: BNDES, IBAMA e as demais que o servidor
/// ligar. Cada uma diz a data do dado, quando foi lida e o que ele não prova.
library;

import 'package:material_ui/material_ui.dart';

import '../cerrado.dart';
import 'blocos_view.dart';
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
            Padding(
              padding: const EdgeInsets.only(top: 20),
              child: Semantics(
                header: true,
                child: Text(
                  nome,
                  style: sans(
                    14,
                    cor: Cerrado.textoApagado,
                    peso: FontWeight.w700,
                    altura: 1.45,
                  ),
                ),
              ),
            ),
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
  final total = fontes.length == 1 ? '1 fonte' : '${fontes.length} fontes';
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

/// A linha inteira é o botão que abre o detalhe.
class LinhaFonteFicha extends StatefulWidget {
  const LinhaFonteFicha(this.f, {super.key});

  final Map<String, dynamic> f;

  @override
  State<LinhaFonteFicha> createState() => _LinhaFonteFichaState();
}

class _LinhaFonteFichaState extends State<LinhaFonteFicha> {
  var _aberta = false;

  @override
  Widget build(BuildContext context) {
    final f = widget.f;
    final s = _situacao(f);
    final (:valor, :apoio) = resumoFonte(f);
    final origem = [
      texto(f['nome']),
      if (s == SituacaoFonte.semLeitura)
        'ainda sem leitura'
      else ...[
        texto(f['base']),
        if (s == SituacaoFonte.copiaAntiga) 'base antiga',
      ],
    ].where((x) => x.isNotEmpty).join(' · ');
    return Container(
      decoration: const BoxDecoration(
        border: Border(bottom: BorderSide(color: Cerrado.borda)),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          MergeSemantics(
            child: Semantics(
              expanded: _aberta,
              child: TextButton(
                onPressed: () => setState(() => _aberta = !_aberta),
                style: focoVisivel(
                  TextButton.styleFrom(
                    foregroundColor: Cerrado.vereda,
                    alignment: Alignment.centerLeft,
                    padding: const EdgeInsets.symmetric(vertical: 12),
                    minimumSize: const Size(48, 48),
                    visualDensity: VisualDensity.standard,
                    shape: const RoundedRectangleBorder(borderRadius: Raio.p),
                  ),
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Row(
                      children: [
                        Expanded(
                          // Com letra ampliada, o valor desce em vez de cortar.
                          child: Wrap(
                            alignment: WrapAlignment.spaceBetween,
                            crossAxisAlignment: WrapCrossAlignment.center,
                            spacing: 8,
                            children: [
                              Text(
                                texto(f['titulo']),
                                style: sans(
                                  15,
                                  cor: Cerrado.texto,
                                  peso: FontWeight.w700,
                                  altura: 1.4,
                                ),
                              ),
                              if (valor.isNotEmpty)
                                Text(
                                  valor,
                                  style: titulo(
                                    17,
                                    cor: Cerrado.vereda,
                                    altura: 1.35,
                                  ),
                                ),
                            ],
                          ),
                        ),
                        const SizedBox(width: 8),
                        Icon(
                          _aberta ? Icons.expand_less : Icons.expand_more,
                          size: 24,
                          color: Cerrado.vereda,
                        ),
                      ],
                    ),
                    const SizedBox(height: 4),
                    _apoio(apoio),
                    const SizedBox(height: 4),
                    Row(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Container(
                          width: 8,
                          height: 8,
                          margin: const EdgeInsets.only(top: 5, right: 8),
                          decoration: BoxDecoration(
                            shape: BoxShape.circle,
                            color: corDoTom(s.tom),
                          ),
                        ),
                        Expanded(child: Text(origem, style: rotulo())),
                      ],
                    ),
                  ],
                ),
              ),
            ),
          ),
          if (_aberta) _detalhe(f, s),
        ],
      ),
    );
  }

  Widget _detalhe(Map<String, dynamic> f, SituacaoFonte s) {
    final lida = f['situacao'] == 'lida';
    final linhas = lista(f['linhas']).map(mapa);
    final licenca = texto(f['licenca']);
    return Container(
      margin: const EdgeInsets.only(bottom: 12),
      padding: const EdgeInsets.fromLTRB(12, 12, 12, 4),
      decoration: const BoxDecoration(
        color: Cerrado.papel,
        borderRadius: Raio.m,
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          for (final l in linhas)
            _texto('${texto(l['rotulo'])}: ${valorOficial(l)}'),
          _texto(texto(f['definicao'])),
          if (lida) _texto(texto(f['limite'])),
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
      ),
    );
  }

  static Widget _texto(String s) => Padding(
    padding: const EdgeInsets.only(bottom: 8),
    child: Text(s, style: sans(13, cor: Cerrado.texto, altura: 1.45)),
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
