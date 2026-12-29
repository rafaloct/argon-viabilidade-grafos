/// Proveniência: de onde vem cada dado, de que data ele fala e quando foi
/// lido. Fonte que o servidor não lê aparece como não ligada, sem número.
library;

import 'package:material_ui/material_ui.dart';

import '../cerrado.dart';
import 'blocos_view.dart';
import 'cadeias.dart';
import 'formato.dart';
import 'leitura.dart';
import 'radar.dart';

enum SituacaoFonte {
  lida('Lida', Tom.bom),
  copiaAntiga('Cópia antiga', Tom.atencao),
  gravada('Valor gravado', Tom.neutro),
  soEquipe('Só na equipe', Tom.atencao),
  semLeitura('Sem leitura', Tom.ruim),
  naoLigada('Não ligada', Tom.neutro);

  const SituacaoFonte(this.nome, this.tom);

  final String nome;
  final Tom tom;
}

/// Horário de Brasília de uma data do servidor; vazio se ela não vier.
String lidaEm(Object? iso) {
  final d = DateTime.tryParse(texto(iso))?.toUtc();
  return d == null
      ? ''
      : 'lida em ${dataHora(d.subtract(const Duration(hours: 3)))}';
}

/// Fonte, data de referência e data de leitura ao pé de cada seção.
class SeloFonte extends StatelessWidget {
  const SeloFonte(
    this.fonte, {
    super.key,
    this.datas = const [],
    this.situacao = SituacaoFonte.lida,
    this.link = '',
  });

  final String fonte;

  /// Só o que o servidor mandou; os vazios não aparecem.
  final List<String> datas;
  final SituacaoFonte situacao;
  final String link;

  @override
  Widget build(BuildContext context) {
    final d = datas.where((s) => s.isNotEmpty).join(' · ');
    return Padding(
      padding: const EdgeInsets.only(top: 10),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Container(
            width: 8,
            height: 8,
            margin: const EdgeInsets.only(top: 6, right: 8),
            decoration: BoxDecoration(
              shape: BoxShape.circle,
              color: corDoTom(situacao.tom),
            ),
          ),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                MergeSemantics(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        'Fonte: $fonte',
                        style: sans(
                          13,
                          cor: Cerrado.textoSuave,
                          peso: FontWeight.w700,
                          altura: 1.45,
                        ),
                      ),
                      Text(
                        d.isEmpty ? 'O servidor não informou a data.' : d,
                        style: rotulo(cor: Cerrado.textoApagado),
                      ),
                    ],
                  ),
                ),
                if (link.isNotEmpty)
                  LinkTexto('Abrir a fonte', link, contexto: fonte),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

/// Um cartão plano por fonte. A falha de um não derruba os outros.
class SecaoDados extends StatelessWidget {
  const SecaoDados(this.nome, {super.key, required this.children});

  final String nome;
  final List<Widget> children;

  @override
  Widget build(BuildContext context) => Container(
    margin: const EdgeInsets.only(top: 12),
    padding: const EdgeInsets.all(16),
    decoration: const BoxDecoration(color: Cerrado.papel, borderRadius: Raio.m),
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Semantics(
          header: true,
          child: Text(nome, style: titulo(17, altura: 1.35)),
        ),
        const SizedBox(height: 6),
        ...children,
      ],
    ),
  );
}

Text _apoio(String s) =>
    Text(s, style: sans(13, cor: Cerrado.textoSuave, altura: 1.5));

/// Crédito rural do Banco Central. Parte que não veio nunca vira zero.
class CreditoRuralView extends StatelessWidget {
  const CreditoRuralView(this.d, {super.key, this.vocacao = ''});

  final Map<String, dynamic> d;

  /// Vocação do cadastro; só as cadeias citadas nela ganham ícone.
  final String vocacao;

  @override
  Widget build(BuildContext context) {
    const fonte = 'Banco Central (SICOR)';
    final ano = texto(d['ano_referencia']);
    final antiga = d['stale_cache'] == true;
    final selo = SeloFonte(
      fonte,
      datas: [
        if (ano.isNotEmpty) 'Ano $ano',
        lidaEm(d['atualizado_em']),
        if (antiga) 'a fonte não respondeu agora; esta é a cópia guardada',
      ],
      situacao: d['disponivel'] != true
          ? SituacaoFonte.semLeitura
          : antiga
          ? SituacaoFonte.copiaAntiga
          : SituacaoFonte.lida,
      link: texto(d['dataset_url']),
    );
    if (d['disponivel'] != true) {
      return SecaoDados(
        'Crédito rural',
        children: [
          _apoio(
            'O Banco Central não respondeu. O valor não aparece, e isso não '
            'quer dizer que ele seja zero.',
          ),
          selo,
        ],
      );
    }
    final custeio = numero(d['total_custeio_rs']);
    final investimento = numero(d['total_investimento_rs']);
    final registros =
        (numero(d['qtd_registros_custeio']) ?? 0) +
        (numero(d['qtd_registros_investimento']) ?? 0);
    if (registros == 0) {
      return SecaoDados(
        'Crédito rural',
        children: [
          _apoio(
            custeio == null || investimento == null
                ? 'Uma parte da fonte não respondeu, e a outra não tem registro.'
                : 'Sem registro na fonte em $ano.',
          ),
          selo,
        ],
      );
    }
    final produtos = [
      for (final p in lista(d['principais_produtos']).map(mapa).take(3))
        '${frase(texto(p['produto']))} (${brl(p['valor_rs'])})',
    ];
    final area = numero(d['area_financiada_ha']) ?? 0;
    // Com uma parte da fonte fora, o total é menor e a fração sairia errada.
    final total = custeio == null || investimento == null
        ? 0
        : numero(d['total_credito_rural_rs']) ?? 0;
    final daVocacao = creditoDasCadeias(vocacao, [
      for (final p in lista(d['principais_produtos']).map(mapa))
        (texto(p['produto']), numero(p['valor_rs']) ?? 0),
    ]);
    return SecaoDados(
      'Crédito rural',
      children: [
        Text(
          brl(d['total_credito_rural_rs']),
          style: titulo(22, cor: Cerrado.vereda, altura: 1.25),
        ),
        const SizedBox(height: 4),
        for (final s in [
          'Custeio: ${custeio == null ? 'esta parte da fonte não respondeu' : brl(custeio)}',
          'Investimento: ${investimento == null ? 'esta parte da fonte não respondeu' : brl(investimento)}',
          if (custeio == null || investimento == null)
            'O total acima está incompleto.',
          if (area > 0) 'Área financiada: ${inteiro(area.round())} ha',
          if (produtos.isNotEmpty) 'Mais crédito: ${produtos.join('; ')}',
        ])
          _apoio(s),
        if (daVocacao.comValor.isNotEmpty) ...[
          const SizedBox(height: 10),
          Semantics(
            header: true,
            child: Text(
              'Cadeias da vocação do município com crédito',
              style: sans(
                13,
                cor: Cerrado.textoSuave,
                peso: FontWeight.w700,
                altura: 1.35,
              ),
            ),
          ),
          for (final (c, nome, valor) in daVocacao.comValor)
            SeloCadeia(
              c,
              rotulo: nome,
              detalhe: total > 0
                  ? '${valor / total < 0.01 ? 'menos de 1%' : pct(valor / total * 100, 0)} do crédito rural de $ano'
                  : '',
              valor: brl(valor),
              fracao: total > 0 ? valor / total : null,
            ),
        ],
        if (daVocacao.semRegistro.isNotEmpty)
          _apoio(
            'Da vocação, fora da lista de principais produtos: '
            '${daVocacao.semRegistro.join(', ').toLowerCase()}. '
            'Isso não quer dizer que não houve crédito.',
          ),
        selo,
      ],
    );
  }
}

/// SOJA vira Soja; o nome longo da fonte fica inteiro.
String frase(String s) =>
    s.isEmpty ? s : '${s[0].toUpperCase()}${s.substring(1).toLowerCase()}';

/// Registros do PNCP em `/costs/references` para um município. Os da CONAB ficam
/// na seção dela, que traz praça, mês e o aviso de licença.
List<Map<String, dynamic>> referenciasDe(
  Map<String, dynamic> d,
  Object? codigoIbge,
) => [
  for (final r in lista(d['references']).map(mapa))
    if (r['fonte'] == 'PNCP' && texto(r['municipio_ibge']) == '$codigoIbge') r,
];

/// Preços e custos que o servidor traz gravados. Não é leitura ao vivo, e a
/// tela diz isso junto de cada um.
class ReferenciasView extends StatelessWidget {
  const ReferenciasView(this.itens, {super.key});

  final List<Map<String, dynamic>> itens;

  @override
  Widget build(BuildContext context) => SecaoDados(
    'Preços e custos de referência',
    children: [
      if (itens.isEmpty)
        _apoio(
          'Sem registro do PNCP para este município. O sistema '
          'guarda referências de poucos municípios.',
        )
      else
        _apoio('Servem de ponto de partida. Confira na fonte antes de usar.'),
      for (final r in itens) ...[
        const SizedBox(height: 12),
        Text(
          texto(r['indicador']),
          style: sans(
            14,
            cor: Cerrado.texto,
            peso: FontWeight.w600,
            altura: 1.45,
          ),
        ),
        Text(
          '${brl(r['valor'])} por ${_unidade(texto(r['unidade']))}',
          style: cifra(15, cor: Cerrado.vereda, altura: 1.5),
        ),
        SeloFonte(
          texto(r['fonte']),
          datas: [
            'Referência ${_periodo(texto(r['periodo']))}',
            if (DateTime.tryParse(texto(r['fetched_at'])) case final d?)
              'gravado em ${diaMesAno(d)}, não é leitura ao vivo',
          ],
          situacao: SituacaoFonte.gravada,
          link: texto(r['url']),
        ),
      ],
    ],
  );

  static String _periodo(String s) {
    final m = RegExp(r'^(\d{4})-(\d{2})$').firstMatch(s);
    return m == null ? s : '${m[2]}/${m[1]}';
  }

  static String _unidade(String s) => switch (s) {
    r'R$/@' => 'arroba',
    r'R$/t' => 'tonelada',
    r'R$/kg' => 'quilo',
    r'R$/kWp' => 'kWp',
    r'R$/conjunto' => 'conjunto',
    _ => s.replaceFirst(r'R$/', ''),
  };
}

/// Uma fonte, o que ela mostra no app e em que pé está.
typedef Fonte = ({
  String nome,
  String mostra,
  SituacaoFonte situacao,
  String datas,
});

/// Fontes que só aparecem com dado quando o servidor as liga.
const naoLigadas = [
  ('Obrasgov', 'Obras públicas.'),
  ('Siconfi', 'Contas da prefeitura.'),
  ('CAPAG', 'Nota de crédito da prefeitura.'),
  ('MapBiomas', 'Uso da terra e desmatamento.'),
  ('IBAMA', 'Embargos, por município.'),
  ('INPE', 'Queimadas e desmatamento.'),
  ('ICMBio', 'Unidades de conservação federais.'),
  ('FUNAI', 'Terras indígenas.'),
  ('INCRA', 'Assentamentos.'),
  ('Receita Federal', 'Empresas ativas, por município.'),
  ('BNDES', 'Desembolsos, por município.'),
  (
    'ANA',
    'Água. O app só cita a outorga da ANA entre os documentos a conferir.',
  ),
];

/// Estado de cada fonte. As quatro automáticas vêm do servidor.
///
/// [ligadas] entram no lugar das de mesmo nome em [naoLigadas].
List<Fonte> fontesDoApp(
  Map<String, dynamic> feed, {
  List<Fonte> ligadas = const [],
  bool conabLida = false,
}) {
  Fonte automatica(String chave, String nome, String mostra) {
    final f = mapa(mapa(feed['fontes'])[chave]);
    final ok = f['status'] == 'ok';
    final itens = numero(f['itens'])?.toInt() ?? 0;
    return (
      nome: nome,
      mostra: mostra,
      situacao: ok ? SituacaoFonte.lida : SituacaoFonte.semLeitura,
      datas: ok
          ? [
              itens == 1 ? '1 item' : '$itens itens',
              lidaEm(f['atualizado_em']),
            ].where((s) => s.isNotEmpty).join(' · ')
          : switch (f['status']) {
              'falha' => 'A fonte não respondeu na última leitura.',
              'sem_chave' ||
              'nao_configurado' => 'Leitura não configurada neste servidor.',
              _ => 'Aguardando a primeira leitura.',
            },
    );
  }

  return [
    (
      nome: 'CONAB',
      mostra: conabLida
          ? 'Fonte prioritária. Preço ao produtor, custo e safra, na ficha do '
                'município e no simulador.'
          : 'Fonte prioritária. Preço, custo e safra, quando for ligada.',
      situacao: conabLida ? SituacaoFonte.lida : SituacaoFonte.naoLigada,
      datas: conabLida
          ? 'Lida dos arquivos da CONAB. A data de cada série está na ficha.'
          : 'Desligada neste servidor. Nenhum valor da CONAB aparece.',
    ),
    automatica(
      'transferegov',
      'Transferegov',
      'Emendas: lista, mapa e fichas.',
    ),
    automatica(
      'transferegov_programas',
      'Programas do Transferegov',
      'Programas que recebem proposta, com prazo.',
    ),
    automatica(
      'portal_transparencia',
      'Portal da Transparência',
      'Emendas com valor empenhado e pago.',
    ),
    automatica(
      'doe_to',
      'Diário Oficial do Estado',
      'Publicações, na lista Diário.',
    ),
    (
      nome: 'Banco Central (SICOR)',
      mostra: 'Crédito rural, na ficha do município.',
      situacao: SituacaoFonte.lida,
      datas: 'Lida quando a ficha abre. A data está lá.',
    ),
    (
      nome: 'PNCP',
      mostra:
          'Custos de equipamento de referência. As compras abertas ficam só na '
          'tela da equipe, quando ligadas.',
      situacao: SituacaoFonte.gravada,
      datas: 'Não é leitura ao vivo.',
    ),
    (
      nome: 'CODEVASF',
      mostra:
          'Citada em um programa do cadastro. As obras ficam só na tela da '
          'equipe, quando ligadas.',
      situacao: SituacaoFonte.gravada,
      datas: 'Não é leitura ao vivo.',
    ),
    (
      nome: 'Embrapa',
      mostra: 'Zoneamento e clima, só com acesso da equipe.',
      situacao: SituacaoFonte.soEquipe,
      datas: '',
    ),
    ...ligadas,
    for (final (nome, mostra) in naoLigadas)
      if (!ligadas.any((f) => f.nome == nome))
        (
          nome: nome,
          mostra: mostra,
          situacao: SituacaoFonte.naoLigada,
          datas: 'Não ligada neste servidor. Nenhum número dela aparece.',
        ),
  ];
}

class LinhaFonte extends StatelessWidget {
  const LinhaFonte(this.f, {super.key, this.selo, this.prova});

  final Fonte f;

  /// O que o servidor mediu vale mais que o selo montado no app.
  final Selo? selo;
  final Widget? prova;

  @override
  Widget build(BuildContext context) => Container(
    padding: EdgeInsets.only(top: 14, bottom: prova == null ? 14 : 4),
    decoration: const BoxDecoration(
      border: Border(bottom: BorderSide(color: Cerrado.bordaSutil)),
    ),
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        MergeSemantics(child: _linha()),
        ?prova,
      ],
    ),
  );

  Widget _linha() => Row(
    crossAxisAlignment: CrossAxisAlignment.start,
    children: [
      Expanded(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              f.nome,
              style: sans(
                14,
                cor: Cerrado.texto,
                peso: FontWeight.w700,
                altura: 1.45,
              ),
            ),
            _apoio(f.mostra),
            if (f.datas.isNotEmpty)
              Text(f.datas, style: rotulo(cor: Cerrado.textoApagado)),
          ],
        ),
      ),
      const SizedBox(width: 12),
      selo ?? Selo(f.situacao.nome, f.situacao.tom),
    ],
  );
}

/// De onde veio uma oportunidade, com a leitura da fonte dela.
SeloFonte seloOportunidade(Map<String, dynamic> o, Map<String, dynamic> feed) {
  final fonte = texto(o['fonte']);
  final (chave, nome) = switch (fonte) {
    _ when texto(o['id']).startsWith('OPP-TGOV-PROG') => (
      'transferegov_programas',
      'Programas do Transferegov',
    ),
    _ when fonte.contains('Transferegov (live)') => (
      'transferegov',
      'Transferegov',
    ),
    _ when fonte.startsWith('Portal da Transparência') => (
      'portal_transparencia',
      'Portal da Transparência',
    ),
    _ when fonte.contains('api.json') => ('doe_to', 'Diário Oficial do Estado'),
    _ => ('', ''),
  };
  if (o['cobertura'] == 'live' && chave.isNotEmpty) {
    final f = mapa(mapa(feed['fontes'])[chave]);
    return SeloFonte(nome, datas: [lidaEm(f['atualizado_em'])]);
  }
  return SeloFonte(
    'cadastro do Desenvolve TO',
    datas: const ['Registro escrito à mão, sem leitura automática'],
    situacao: SituacaoFonte.gravada,
  );
}
