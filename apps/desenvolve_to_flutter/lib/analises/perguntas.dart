/// As fontes pela pergunta que cada uma ajuda a responder, e o que dizer a
/// quem busca o nome de uma fonte e não acha nada na lista.
library;

import 'package:material_ui/material_ui.dart';

import '../cerrado.dart';
import 'blocos_view.dart';
import 'fontes.dart';
import 'fontes_oficiais.dart';
import 'formato.dart';
import 'painel_fontes.dart';

/// Pergunta e as fontes dela, pelo nome ou pelo começo do nome.
const _perguntas = {
  'Que recurso está aberto?': [
    'Programas do Transferegov',
    'Diário Oficial do Estado',
  ],
  'Que dinheiro já foi indicado ou pago?': [
    'Transferegov',
    'Portal da Transparência',
    'Obrasgov',
    'CODEVASF',
    'Portais das prefeituras',
  ],
  'O negócio vale a pena?': [
    'CONAB',
    'Banco Central',
    'BNDES',
    'Receita Federal',
    'PNCP',
    'Embrapa',
  ],
  'O que conferir no lugar do projeto?': [
    'IBAMA',
    'INPE',
    'ICMBio',
    'FUNAI',
    'INCRA',
    'ANA',
    'MapBiomas',
  ],
  'Como estão as contas da prefeitura?': ['CAPAG', 'Siconfi'],
};

bool _comeca(String nome, String inicio) =>
    nome == inicio || nome.startsWith('$inicio ');

/// Na ordem das perguntas. Fonte sem pergunta não some: vai para o fim.
List<(String, List<Fonte>)> fontesPorPergunta(List<Fonte> fontes) {
  final resto = [...fontes];
  final grupos = <(String, List<Fonte>)>[];
  for (final MapEntry(key: pergunta, value: nomes) in _perguntas.entries) {
    final dela = [
      for (final n in nomes) ...resto.where((f) => _comeca(f.nome, n)),
    ];
    resto.removeWhere(dela.contains);
    if (dela.isNotEmpty) grupos.add((pergunta, dela));
  }
  return [...grupos, if (resto.isNotEmpty) ('Outras fontes', resto)];
}

/// Junta as fontes do servidor, sem repetir a que já está ligada.
List<Fonte> todasFontes(
  Map<String, dynamic> feed, {
  Fonte? capag,
  List<Fonte>? oficiais,
  bool conabLida = false,
}) => [
  for (final f in fontesDoApp(feed, ligadas: [?capag], conabLida: conabLida))
    if (!jaLigada(f.nome, oficiais)) f,
  ...?oficiais,
];

/// O que dizer quando a busca é o nome de uma fonte; nulo quando não é.
({String nome, String texto})? buscaDeFonte(String busca, List<Fonte> fontes) {
  final q = semAcento(busca);
  if (q.isEmpty) return null;
  final f = fontes.where((f) => _comeca(semAcento(f.nome), q)).firstOrNull;
  if (f == null) return null;
  // A busca não sabe se a CONAB está ligada: quem diz é a página de fontes.
  if (f.nome == 'CONAB') {
    return (
      nome: 'CONAB é uma fonte, não um item da lista.',
      texto: 'Os preços dela ficam na ficha do município, quando ligada.',
    );
  }
  return switch (f.situacao) {
    SituacaoFonte.naoLigada => (
      nome: 'A fonte ${f.nome} ainda não está ligada ao Radar.',
      texto:
          'Por isso a busca não acha nada dela. Não quer dizer que não '
          'exista registro.',
    ),
    SituacaoFonte.semLeitura => (
      nome: 'A fonte ${f.nome} está sem leitura agora.',
      texto: 'Não quer dizer que não exista registro. ${f.datas}'.trim(),
    ),
    _ => (
      nome: '${f.nome} é uma fonte, não um item da lista.',
      texto: 'O que ela mostra: ${f.mostra}',
    ),
  };
}

class FontesPorPergunta extends StatelessWidget {
  const FontesPorPergunta(this.fontes, {super.key, this.painel});

  final List<Fonte> fontes;

  /// Nulo quando o servidor não acompanha as leituras.
  final PainelFontes? painel;

  @override
  Widget build(BuildContext context) => Column(
    crossAxisAlignment: CrossAxisAlignment.stretch,
    children: [
      for (final (pergunta, dela) in fontesPorPergunta([
        ...fontes,
        ...?painel?.faltam(fontes),
      ])) ...[
        const SizedBox(height: 20),
        Semantics(
          header: true,
          child: Text(pergunta, style: titulo(17, altura: 1.35)),
        ),
        for (final f in dela) _linha(f),
      ],
      if (painel case final p?)
        Padding(
          padding: const EdgeInsets.only(top: 16),
          child: Text(p.historicoDesde, style: rotulo()),
        ),
    ],
  );

  Widget _linha(Fonte f) {
    final leituras = painel?.de(f) ?? const [];
    if (leituras.isEmpty) return LinhaFonte(f);
    final pior = piorDe(leituras);
    return LinhaFonte(
      f,
      selo: Selo(pior.nome, pior.tom),
      prova: leituras.any((l) => l.temProva)
          ? ProvaLeitura(f.nome, leituras)
          : null,
    );
  }
}
