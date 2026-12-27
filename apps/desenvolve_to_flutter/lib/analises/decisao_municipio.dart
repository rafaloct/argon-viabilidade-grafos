/// As três perguntas que abrem a ficha do município. Cada resposta diz de onde
/// vem; o que não foi lido é dito, e nunca vira "sim", "não" nem zero.
/// Desenho: quadros D05 e M04 da página 8 do protótipo.
library;

import 'package:material_ui/material_ui.dart';

import '../cerrado.dart';
import 'blocos_view.dart';
import 'capag.dart';
import 'formato.dart';
import 'pauta_view.dart';
import 'radar.dart';
import 'radar_ferramentas.dart';
import 'territorio.dart';

/// Consulta pública da nota, no Tesouro Nacional.
const paginaCapag =
    'https://www.tesourotransparente.gov.br/temas/estados-e-municipios/'
    'capacidade-de-pagamento-capag';

class DecisaoMunicipio {
  const DecisaoMunicipio({
    required this.nota,
    required this.notaApoio,
    required this.notaLida,
    required this.trava,
    required this.travaApoio,
    required this.impedida,
    required this.aberto,
    required this.abertoApoio,
  });

  factory DecisaoMunicipio.de({
    required Map<String, dynamic> municipio,
    required Capag? capag,
    required List<Map<String, dynamic>> impedidas,
    required List<Map<String, dynamic>> opps,
    required DateTime? dataBase,
    required bool ambienteLido,
  }) {
    final m = capag?.municipio(municipio['codigo_ibge']);
    final curta = capag?.curta(municipio['codigo_ibge']) ?? '';
    final comNota = m != null && curta != 'Sem nota';
    final parado = impedidas.fold<double>(
      0,
      (t, o) => t + (numero(o['valor_global']) ?? 0),
    );
    final hoje = dataBase == null
        ? null
        : DateTime.utc(dataBase.year, dataBase.month, dataBase.day);
    final nome = semAcento(municipio['nome']);
    var abertas = 0, so = 0, fecham = 0;
    for (final o in opps) {
      if (situacaoRadar(o) != SituacaoRadar.procurar) continue;
      final daqui = lista(o['municipios_elegiveis']).map(semAcento).toSet();
      final todos = estadual(o);
      if (!todos && !daqui.contains(nome)) continue;
      final dias = hoje == null ? null : diaFinal(o)?.difference(hoje).inDays;
      if (dias != null && dias < 0) continue;
      abertas++;
      if (!todos && daqui.length == 1) so++;
      if (dias != null && dias <= 30) fecham++;
    }
    return DecisaoMunicipio(
      nota: comNota ? 'Nota $curta no Tesouro' : 'Não dá para afirmar',
      notaApoio: comNota
          ? '${texto(m['leitura'])} ${capag!.referencia}.'
          : capag == null
          ? 'A nota do Tesouro (CAPAG) não está ligada neste app. Sem leitura, '
                'a resposta não é sim nem não.'
          : m == null
          ? 'O município não está na base do Tesouro. ${capag.referencia}.'
          : '${texto(m['leitura'])} ${capag.referencia}.',
      notaLida: capag != null,
      trava: impedidas.isEmpty
          ? 'Nenhuma emenda impedida na base'
          : '${impedidas.length} '
                '${impedidas.length == 1 ? 'emenda impedida' : 'emendas impedidas'}: '
                '${brl(parado)} sem poder seguir',
      travaApoio: impedidas.length == 1
          ? 'Motivo: ${semImpedido(motivoImpedimento(impedidas.single))}'
          : impedidas.isNotEmpty
          ? 'O motivo e a próxima ação estão em cada emenda.'
          : ambienteLido
          ? 'Embargos e desmatamento estão em “Dados por fonte”, abaixo.'
          : '${capag == null ? 'O app ainda não lê embargo, desmatamento nem contas da prefeitura.' : 'O app ainda não lê embargo nem desmatamento.'} '
                'Não aparecer aqui não quer dizer regular.',
      impedida: impedidas.isNotEmpty,
      aberto: abertas == 0
          ? 'Nada aberto na base'
          : '$abertas ${abertas == 1 ? 'linha ou programa' : 'linhas e programas'}',
      abertoApoio: [
        if (abertas > 0)
          fecham == 0
              ? 'Nenhum tem dia final nos próximos 30 dias.'
              : fecham == 1
              ? 'Um fecha em até 30 dias.'
              : '$fecham fecham em até 30 dias.',
        if (abertas > 0)
          so == 0
              ? 'Nenhum é só deste município: valem para outros também.'
              : so == 1
              ? 'Um é só deste município.'
              : '$so são só deste município.',
        if (hoje != null) 'Contado de ${diaMesAno(hoje)}.',
      ].join(' '),
    );
  }

  final String nota;
  final String notaApoio;
  final bool notaLida;
  final String trava;
  final String travaApoio;
  final bool impedida;
  final String aberto;
  final String abertoApoio;
}

class DecisaoView extends StatelessWidget {
  const DecisaoView(
    this.d, {
    super.key,
    required this.aoVerTrava,
    required this.aoVerAbertas,
  });

  final DecisaoMunicipio d;
  final VoidCallback aoVerTrava;
  final VoidCallback aoVerAbertas;

  @override
  Widget build(BuildContext context) {
    final trava = _pergunta(
      'Tem trava agora?',
      d.trava,
      d.travaApoio,
      acao: d.impedida ? AcaoTexto('Ver o que falta', aoVerTrava) : null,
    );
    final nota = _pergunta(
      'A prefeitura pode tomar crédito com garantia da União?',
      d.nota,
      d.notaApoio,
      acao: d.notaLida
          ? null
          : const LinkTexto(
              'Conferir no Tesouro',
              paginaCapag,
              contexto: 'nota CAPAG',
            ),
    );
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        // O que está parado pede ação: vem antes das outras perguntas.
        if (d.impedida) trava,
        nota,
        if (!d.impedida) trava,
        _pergunta(
          'O que está aberto?',
          d.aberto,
          d.abertoApoio,
          acao: AcaoTexto('Ver a lista', aoVerAbertas),
        ),
      ],
    );
  }

  Widget _pergunta(
    String pergunta,
    String resposta,
    String apoio, {
    Widget? acao,
  }) {
    final alerta = d.impedida && pergunta == 'Tem trava agora?';
    return Semantics(
      container: true,
      child: Container(
        margin: const EdgeInsets.only(bottom: 8),
        padding: EdgeInsets.fromLTRB(14, 12, 14, acao == null ? 12 : 4),
        decoration: BoxDecoration(
          color: alerta ? Cerrado.cartao : Cerrado.papel,
          borderRadius: Raio.m,
          border: alerta ? Border.all(color: Cerrado.perigo, width: 1.5) : null,
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              pergunta,
              style: sans(13, cor: Cerrado.textoSuave, altura: 1.4),
            ),
            Text(
              resposta,
              style: sans(
                17,
                cor: alerta ? Cerrado.perigo : Cerrado.texto,
                peso: FontWeight.w700,
                altura: 1.35,
              ),
            ),
            const SizedBox(height: 2),
            Text(apoio, style: sans(13, cor: Cerrado.textoSuave, altura: 1.45)),
            ?acao,
          ],
        ),
      ),
    );
  }
}
