/// Observatório dos 139 municípios: contagens e indicadores do recorte,
/// iguais a `recomputeTerritorialKpis` da interface anterior.
library;

import 'busca.dart';
import 'formato.dart';
import 'leitura.dart';
import 'radar.dart' show dataHora;

bool estadual(Map<String, dynamic> o) {
  final m = lista(o['municipios_elegiveis']);
  return m.isEmpty || m.any((x) => semAcento(x).contains('todos os 139'));
}

bool emendaOuTransferencia(Map<String, dynamic> o) {
  final c = semAcento(o['categoria']);
  return c.contains('emenda') ||
      c.contains('transferencia especial') ||
      c.contains('transferegov');
}

/// Oportunidades municipalizadas por município (nome sem acento).
Map<String, int> contagemPorMunicipio(List<Map<String, dynamic>> opps) {
  final c = <String, int>{};
  for (final o in opps) {
    if (estadual(o)) continue;
    for (final k in {
      for (final m in lista(o['municipios_elegiveis'])) semAcento(m),
    }) {
      if (k.isNotEmpty) c[k] = (c[k] ?? 0) + 1;
    }
  }
  return c;
}

Cartoes indicadoresTerritorio(
  List<Map<String, dynamic>> recorte,
  List<Map<String, dynamic>> opps, {
  int totalIbge = 139,
  bool recorteCompleto = true,
  Map<String, String> rotulosVocacao = const {},
}) {
  final n = recorte.length;
  String parte(int x) =>
      n == 0 ? '0 / 0 (0%)' : '$x / $n (${dec(x / n * 100, 1)}%)';
  final nomes = {for (final m in recorte) semAcento(m['nome'])};
  final contagem = contagemPorMunicipio(opps)
    ..removeWhere((k, _) => !nomes.contains(k));
  final vinculos = contagem.values.fold(0, (a, b) => a + b);
  bool noRecorte(Map<String, dynamic> o) =>
      lista(o['municipios_elegiveis']).any((m) => nomes.contains(semAcento(m)));
  final locais = opps.where((o) => !estadual(o) && noRecorte(o)).length;
  final gerais = opps.where(estadual).length;

  final prioritarios = recorte
      .where((m) => m['prioritario_fno'] == true)
      .length;
  final parciais = recorte.where((m) => m['dados_parciais'] == true).length;

  final comPndr = [
    for (final m in recorte)
      if (m['dados_parciais'] != true && texto(m['tipologia_pndr']).isNotEmpty)
        semAcento(m['tipologia_pndr']),
  ];
  final altaPrioridade = comPndr
      .where(
        (t) =>
            t.contains('baixa renda') ||
            t.contains('baixo dinamismo') ||
            t.contains('estagnado'),
      )
      .length;
  final baldes = [0, 0, 0, 0];
  for (final t in comPndr) {
    baldes[t.contains('baixa renda')
        ? 0
        : t.contains('alta renda')
        ? 3
        : t.contains('alto dinamismo')
        ? 2
        : 1]++;
  }

  final emendas = [
    for (final o in opps)
      if (emendaOuTransferencia(o) &&
          (estadual(o) ? recorteCompleto : noRecorte(o)))
        o,
  ];
  final comValor = [
    for (final o in emendas)
      if ((numero(o['valor_global']) ?? 0) > 0) o,
  ];
  final empenhadas = comValor
      .where(
        (o) => (numero(mapa(o['detalhes'])['valor_empenhado_rs']) ?? 0) > 0,
      )
      .length;
  final media = comValor.isEmpty
      ? 0.0
      : comValor.fold<double>(0, (t, o) => t + numero(o['valor_global'])!) /
            comValor.length;

  final comIncentivo = recorte
      .where((m) => lista(m['incentivos_estaduais']).isNotEmpty)
      .length;
  final proindustria = recorte
      .where(
        (m) =>
            lista(m['incentivos_estaduais'])
                .any((x) => semAcento(x).contains('proindustria')),
      )
      .length;
  final tags = <String, int>{};
  for (final m in recorte) {
    for (final t in lista(m['vocacao_tags'])) {
      tags['$t'] = (tags['$t'] ?? 0) + 1;
    }
  }
  final lider =
      (tags.entries.toList()..sort((a, b) {
            final c = b.value.compareTo(a.value);
            return c != 0 ? c : a.key.compareTo(b.key);
          }))
          .firstOrNull;

  return Cartoes([
    Cartao(
      'Cobertura do recorte',
      '$n / $totalIbge',
      n == 0
          ? 'Ajuste os filtros para comparar municípios.'
          : '${contagem.length} de $n '
                '(${dec(contagem.length / n * 100, 1)}%) com ≥ 1 oportunidade '
                'municipalizada',
      contagem.isEmpty ? Tom.atencao : Tom.bom,
    ),
    Cartao(
      'Prioritários FNO',
      parte(prioritarios),
      'Prioridade constitucional FNO no recorte'
          '${parciais > 0 ? ' · $parciais apenas IBGE' : ''}',
      Tom.bom,
    ),
    Cartao(
      'PNDR de alta prioridade',
      comPndr.isEmpty
          ? 'N/D'
          : '$altaPrioridade / ${comPndr.length} '
                '(${dec(altaPrioridade / comPndr.length * 100, 1)}%)',
      'Baixa renda: ${baldes[0]} · Média renda: ${baldes[1]} · Média renda '
          'com alto dinamismo: ${baldes[2]} · Alta renda: ${baldes[3]}',
      Tom.atencao,
    ),
    Cartao(
      'Média de oportunidades por município',
      contagem.isEmpty ? '—' : dec(vinculos / contagem.length),
      'Municipalizadas: $locais ($vinculos vínculos / ${contagem.length} mun.) '
          '· Estaduais/Federais: $gerais',
      Tom.info,
    ),
    Cartao(
      'Valor médio das emendas',
      comValor.isEmpty
          ? 'Sem emendas com valor no recorte'
          : media >= 1e6
          ? 'R\$ ${dec(media / 1e6)} Mi'
          : brl(media.roundToDouble()).replaceAll(',00', ''),
      comValor.isEmpty
          ? '0 de ${emendas.length} emendas com valor válido'
          : 'Base: ${comValor.length} de ${emendas.length} emendas com valor · '
                '${empenhadas == comValor.length
                    ? 'empenhado'
                    : empenhadas > 0
                    ? 'empenhado + autorizado'
                    : 'autorizado'}',
      Tom.info,
    ),
    Cartao(
      'Incentivos estaduais',
      n == 0
          ? '0 / 0 (0%)'
          : '$comIncentivo / $n (${dec(comIncentivo / n * 100, 0)}%)',
      '${lider == null ? 'Vocação não categorizada' : 'Líder: ${rotulosVocacao[lider.key] ?? lider.key} (${lider.value}/$n)'}'
          ' · PROINDÚSTRIA: $proindustria/$n',
      Tom.bom,
    ),
  ]);
}

/// Cor da situação informada pela fonte.
Tom tomSituacao(Object? status) {
  final s = semAcento(status);
  if (s.contains('impedid')) return Tom.ruim;
  if (RegExp('verificar|pendenc|pendente|confirmar|atencao').hasMatch(s)) {
    return Tom.atencao;
  }
  return RegExp(
        '^(abert|inscricoes abertas|recursos disponiveis|disponivel|vigente|'
        'ativo|condicoes ativas|confirmado|cadastramento)',
      ).hasMatch(s)
      ? Tom.bom
      : Tom.neutro;
}

/// O que as camadas do mapa mostram sobre o município, em texto.
List<String> linhasMunicipio(
  Map<String, dynamic> m,
  Map<String, int> contagem,
) {
  final parcial = m['dados_parciais'] == true;
  final n = contagem[semAcento(m['nome'])] ?? 0;
  return [
    'Região: ${texto(m['regiao'], 'não informada')}',
    'PNDR: ${parcial ? 'não auditado' : texto(m['tipologia_pndr'], 'não informada')}',
    'FNO: ${parcial
        ? 'apenas dados do IBGE'
        : m['prioritario_fno'] == true
        ? 'prioritário (até 100%)'
        : 'polo (80%)'}',
    switch (n) {
      0 => 'Nenhuma oportunidade própria',
      1 => '1 oportunidade',
      _ => '$n oportunidades',
    },
  ];
}

String ondeOportunidade(Map<String, dynamic> o) {
  if (estadual(o)) return 'Todo o Tocantins';
  final m = lista(o['municipios_elegiveis']);
  return m.length <= 3 ? m.join(', ') : '${m.length} municípios';
}

List<String> detalhesOportunidade(Map<String, dynamic> o) => [
  if (orgaoOportunidade(o) case final s when s.isNotEmpty) 'Órgão: $s',
  if (!estadual(o) && lista(o['municipios_elegiveis']).length > 3)
    'Municípios: ${lista(o['municipios_elegiveis']).join(', ')}',
  ...fichaOportunidade(o),
];

String valorOportunidade(Map<String, dynamic> o) =>
    (numero(o['valor_global']) ?? 0) > 0
    ? brl(o['valor_global'])
    : 'Valor não informado na fonte';

const rotulosFicha = {
  'codigo_plano_acao': 'Plano de ação',
  'exercicio': 'Exercício',
  'situacao': 'Situação',
  'data_aceite': 'Data de aceite',
  'parlamentar': 'Parlamentar autor',
  'autor': 'Autor da emenda',
  'tipo_emenda': 'Tipo de emenda',
  'numero_emenda': 'Emenda nº',
  'categoria_despesa': 'Categoria de despesa',
  'areas_politicas': 'Áreas de política pública',
  'programacao_orcamentaria': 'Programação orçamentária',
  'valor_investimento': 'Valor investimento',
  'valor_custeio': 'Valor custeio',
  'valor_empenhado_rs': 'Valor empenhado (reservado)',
  'valor_pago_rs': 'Valor pago',
  'banco': 'Banco',
  'situacao_conta': 'Situação da conta',
  'motivo_impedimento': 'Motivo do impedimento',
  'beneficiario': 'Beneficiário',
};

List<String> fichaOportunidade(Map<String, dynamic> o) {
  final d = mapa(o['detalhes']);
  String valor(String k) {
    final v = texto(d[k]);
    if (k.startsWith('valor_')) return brl(d[k]);
    final data = RegExp(r'^(\d{4})-(\d{2})-(\d{2})').firstMatch(v);
    return k == 'data_aceite' && data != null
        ? '${data[3]}/${data[2]}/${data[1]}'
        : v;
  }

  return [
    for (final e in rotulosFicha.entries)
      // Valor zero quer dizer que a emenda não é desse tipo: não aparece.
      if (texto(d[e.key]).isNotEmpty &&
          (!e.key.startsWith('valor_') || (numero(d[e.key]) ?? 0) > 0))
        '${e.value}: ${semCodigoCru(valor(e.key))}',
  ];
}

/// Tira do texto da fonte o código contábil corrido (44905100000000), que não
/// diz nada a quem lê. O texto completo segue na fonte oficial.
String semCodigoCru(String t) =>
    t.replaceAll(RegExp(r'[\s,;–-]*\b(?=\d*0{6})\d{11,}\b|(?:\.0{4,})+\b'), '');

/// Medida oficial por trás de uma vocação, em uma frase.
String evidenciaVocacao(Map<String, dynamic> e) {
  final valor = numero(e['valor']);
  final unidade = texto(e['unidade']);
  final medida = valor == null
      ? unidade
      : unidade == 'mil reais'
      ? brl(valor * 1000).replaceFirst(RegExp(r',\d\d$'), '')
      : '${valor == valor.roundToDouble() ? inteiro(valor.toInt()) : dec(valor, 1)} $unidade';
  final vezes = numero(e['vezes_media']);
  return [
    '${texto(e['rotulo'])}. ${texto(e['indicador'])}: $medida',
    if (vezes != null)
      '${dec(vezes, 1)} ${vezes < 2 ? 'vez' : 'vezes'} a média do estado',
    '${texto(e['fonte'])}, ${e['ano']}',
  ].join('; ');
}

/// Uma linha com cada fonte e a data da última leitura.
String faixaFontes(Map<String, dynamic> fontes) {
  const nomes = {
    'transferegov': 'Transferegov',
    'transferegov_programas': 'Programas do Transferegov',
    'portal_transparencia': 'Portal da Transparência',
    'doe_to': 'Diário Oficial do Estado',
  };
  return [
    for (final f in fontes.entries)
      () {
        final d = mapa(f.value);
        final nome = nomes[f.key] ?? f.key.replaceAll('_', ' ');
        final data = DateTime.tryParse(texto(d['atualizado_em']));
        final itens = numero(d['itens'])?.toInt() ?? 0;
        return d['status'] == 'ok'
            ? '$nome: ${[itens > 0 ? '$itens itens' : 'sem item', if (data != null) dataHora(data)].join(', ')}'
            : '$nome: ${switch (d['status']) {
                'falha' => 'fonte indisponível agora',
                'sem_chave' || 'nao_configurado' => 'não configurado',
                _ => 'aguardando leitura',
              }}';
      }(),
    'FNO e programas: cadastro do Desenvolve TO',
  ].join(' · ');
}

List<Bloco> creditoRural(Map<String, dynamic> d) => d['disponivel'] != true
    ? [
        Paragrafo(
          'Fonte BCB MDCR/SICOR indisponível no momento.',
          titulo: 'Crédito rural realizado',
          tom: Tom.atencao,
        ),
      ]
    : [
        Cartoes([
          Cartao(
            'Crédito rural realizado (${texto(d['ano_referencia'])})',
            brl(d['total_credito_rural_rs']),
            'BCB MDCR/SICOR',
            Tom.info,
          ),
          Cartao(
            'Custeio',
            brl(d['total_custeio_rs']),
            '${cru(d['qtd_registros_custeio'] ?? 0)} registros',
            Tom.info,
          ),
          Cartao(
            'Investimento',
            brl(d['total_investimento_rs']),
            '${cru(d['qtd_registros_investimento'] ?? 0)} registros',
            Tom.info,
          ),
        ]),
      ];
