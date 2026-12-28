/// Convênios e contratos de repasse da prefeitura, lidos do Transferegov.
library;

import 'package:material_ui/material_ui.dart';

import '../cerrado.dart';
import 'blocos_view.dart';
import 'fontes.dart';
import 'formato.dart';
import 'linha_ficha.dart';
import 'motor.dart';
import 'radar.dart';
import 'radar_ferramentas.dart';

/// Lê [rota] e insiste enquanto o servidor ainda busca na fonte, que é lenta.
Future<Map<String, dynamic>> lerConvenios(
  Future<Map<String, dynamic>> Function(String) ler,
  void Function(String) esquecer,
  String rota, {
  Duration espera = const Duration(seconds: 5),
  int vezes = 10,
}) async {
  for (var i = 0; i < vezes; i++) {
    final d = await ler(rota);
    if (d['situacao'] != 'buscando') return d;
    esquecer(rota);
    await Future<void>.delayed(espera);
  }
  throw const FalhaDoMotor(
    'O Transferegov está demorando para responder. Tente de novo em alguns '
    'minutos.',
  );
}

class ConveniosView extends StatelessWidget {
  const ConveniosView(this.d, {super.key, this.comAssunto = false});

  final Map<String, dynamic> d;

  /// Escreve “Prefeitura” acima da linha, quando nenhuma outra o fez.
  final bool comAssunto;

  /// À vista no detalhe; o resto fica atrás de um botão, até o teto.
  static const _primeiros = 5;
  static const _teto = 40;

  @override
  Widget build(BuildContext context) {
    if (d['ativo'] != true) return const SizedBox.shrink();
    final lida = d['situacao'] == 'pronta';
    final antiga = d['copia_antiga'] == true;
    final itens = lista(d['itens']).map(mapa).toList();
    final base = DateTime.tryParse(texto(d['base']));
    final desde = texto(d['desde']);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        if (comAssunto) const AssuntoFicha('Prefeitura'),
        LinhaFicha(
          titulo: 'Convênios da prefeitura',
          valor: lida && itens.isNotEmpty ? '${itens.length}' : '',
          apoio: !lida
              ? 'O Transferegov não respondeu. Isso não quer dizer que a '
                    'prefeitura não tenha convênio.'
              : itens.isEmpty
              ? 'Sem registro na base desde $desde.'
              : resumoConvenios(itens, desde),
          situacao: !lida
              ? SituacaoFonte.semLeitura
              : antiga
              ? SituacaoFonte.copiaAntiga
              : SituacaoFonte.lida,
          origem: [
            texto(d['fonte']),
            if (!lida) 'sem leitura',
            if (lida)
              base != null ? 'Base de ${dataHora(base)}' : lidaEm(d['lido_em']),
          ],
          detalhe: [
            if (lida) ..._detalhe(itens, antiga),
            LinkTexto(
              'Conferir no ${texto(d['fonte'])}',
              texto(d['pagina']),
              contexto: 'Convênios da prefeitura',
            ),
          ],
        ),
      ],
    );
  }

  List<Widget> _detalhe(List<Map<String, dynamic>> itens, bool antiga) {
    final municipio = texto(d['municipio']);
    final outros = itens.skip(_primeiros).take(_teto - _primeiros).toList();
    final fora = itens.length - _teto;
    final semResposta = numero(d['sem_resposta'])?.toInt() ?? 0;
    return [
      for (final x in itens.take(_primeiros)) _Convenio(x, municipio),
      if (outros.isNotEmpty) ...[
        const SizedBox(height: 12),
        Recolhivel(
          abrir: 'Ver mais ${outros.length}',
          fechar: 'Mostrar menos',
          children: [
            for (final x in outros) _Convenio(x, municipio),
            if (fora > 0) ...[
              const SizedBox(height: 12),
              textoDetalhe('Há mais $fora no Transferegov.'),
            ],
          ],
        ),
      ],
      const SizedBox(height: 12),
      if (semResposta > 0)
        textoDetalhe(
          semResposta == 1
              ? 'Um convênio aprovado ficou sem resposta da fonte sobre '
                    'assinatura e pagamento.'
              : '$semResposta convênios aprovados ficaram sem resposta da '
                    'fonte sobre assinatura e pagamento.',
        ),
      textoDetalhe(
        'Convênio pode vir de emenda que já está nesta ficha: não some os '
        'dois. Entram só pedidos da prefeitura e dos fundos e fundações '
        'dela.',
      ),
      textoDetalhe(
        [
          lidaEm(d['lido_em']),
          if (antiga) 'a fonte não respondeu agora; esta é a cópia guardada',
          'licença: ${texto(d['licenca'])}',
        ].where((s) => s.isNotEmpty).join('; '),
      ),
    ];
  }
}

/// Texto em maiúsculas vira frase, sem estragar o nome do município nem siglas.
String semMaiusculas(String s, String municipio) {
  var t = frase(s);
  for (final nome in [
    municipio,
    'Tocantins',
    'Palmas',
    'CBUQ',
    'CRAS',
    'UBS',
  ]) {
    if (nome.isEmpty) continue;
    t = t.replaceAll(
      RegExp('\\b${RegExp.escape(nome)}\\b', caseSensitive: false),
      nome,
    );
  }
  return t.replaceAllMapped(RegExp(r'([-–/]\s?)to\b'), (m) => '${m[1]}TO');
}

/// "12 pedidos feitos desde 2023 ou ainda no prazo: 5 em andamento, ..."
String resumoConvenios(List<Map<String, dynamic>> itens, String desde) {
  final conta = <String, int>{};
  for (final x in itens) {
    final s = texto(x['situacao']);
    conta[s] = (conta[s] ?? 0) + 1;
  }
  String um(int n, String um, String varios) => '$n ${n == 1 ? um : varios}';
  final partes = [
    for (final MapEntry(:key, value: n) in conta.entries)
      switch (key) {
        'andamento' => '$n em andamento',
        'aprovado' => um(
          n,
          'aprovado sem assinatura',
          'aprovados sem assinatura',
        ),
        'contas' => '$n em prestação de contas',
        'encerrado' => um(n, 'encerrado', 'encerrados'),
        'recusado' => um(n, 'recusado', 'recusados'),
        _ => '$n em análise',
      },
  ];
  return '${um(itens.length, 'pedido feito', 'pedidos feitos')} desde $desde '
      'ou ainda no prazo: ${partes.join(', ')}.';
}

class _Convenio extends StatelessWidget {
  const _Convenio(this.x, this.municipio);

  final Map<String, dynamic> x;
  final String municipio;

  @override
  Widget build(BuildContext context) {
    final objeto = texto(x['objeto'], 'Objeto não informado');
    final repasse = numero(x['repasse_rs']);
    final pago = numero(x['pago_rs']);
    final fim = DateTime.tryParse(texto(x['vigencia_fim']));
    final assinado = const {
      'andamento',
      'contas',
      'encerrado',
    }.contains(x['situacao']);
    final numeroFonte = texto(x['convenio']);
    final tipo = switch (texto(x['modalidade'])) {
      'CONTRATO DE REPASSE' => 'Contrato de repasse',
      'TERMO DE COMPROMISSO' => 'Termo de compromisso',
      _ => 'Convênio',
    };
    return Padding(
      padding: const EdgeInsets.only(top: 14),
      child: MergeSemantics(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              // Objeto todo em maiúsculas cansa a leitura.
              objeto == objeto.toUpperCase()
                  ? semMaiusculas(objeto, municipio)
                  : objeto,
              maxLines: 3,
              overflow: TextOverflow.ellipsis,
              style: sans(
                14,
                cor: Cerrado.texto,
                peso: FontWeight.w600,
                altura: 1.45,
              ),
            ),
            Text(
              repasse == null ? 'Valor não informado' : brl(repasse),
              style: cifra(15, cor: Cerrado.vereda, altura: 1.5),
            ),
            for (final s in [
              [
                x['situacao'] == 'encerrado'
                    ? texto(x['situacao_fonte'], 'Encerrado')
                    : texto(x['situacao_nome']),
                if (x['situacao'] == 'andamento' && fim != null)
                  'até ${diaMesAno(fim)}',
              ].join(', '),
              if (assinado)
                pago == null
                    ? 'A fonte não informa pagamento.'
                    : 'Pago até agora: ${brl(pago)}',
              frase(texto(x['orgao'])),
              numeroFonte.isEmpty
                  ? 'Proposta ${texto(x['proposta'])}'
                  : '$tipo $numeroFonte, proposta ${texto(x['proposta'])}',
            ])
              if (s.isNotEmpty)
                Text(s, style: sans(13, cor: Cerrado.textoSuave, altura: 1.5)),
          ],
        ),
      ),
    );
  }
}
