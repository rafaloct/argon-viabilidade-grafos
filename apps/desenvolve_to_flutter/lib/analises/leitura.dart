/// Leitura dos resultados do motor: transforma a resposta do servidor nos
/// blocos (cartões, tabelas e textos) mostrados na tela.
///
/// Sem widget e sem conta nova: os rótulos, a ordem e a formatação seguem
/// `renderTrilhaResult`, `evaluateProject` e `renderFinancialStatements` da
/// interface anterior, conferidos em `test/paridade_legado_test.dart`.
library;

import 'dart:math' as math;

import 'formato.dart';
import 'opcoes.dart';

enum Tom { neutro, bom, atencao, ruim, info }

sealed class Bloco {
  const Bloco();

  /// Todo o conteúdo em texto, para os testes de paridade.
  Iterable<String> get textos;
}

class Cartao {
  const Cartao(this.rotulo, this.valor, [this.apoio = '', this.tom = Tom.bom]);

  final String rotulo;
  final String valor;
  final String apoio;
  final Tom tom;
}

class Cartoes extends Bloco {
  const Cartoes(this.itens);

  final List<Cartao> itens;

  @override
  Iterable<String> get textos =>
      itens.expand((c) => [c.rotulo, c.valor, c.apoio]);
}

class Linha {
  const Linha(this.celulas, {this.forte = false});

  final List<String> celulas;
  final bool forte;
}

class Tabela extends Bloco {
  const Tabela(this.titulo, this.colunas, this.linhas, {this.nota = ''});

  final String titulo;
  final String nota;
  final List<String> colunas;
  final List<Linha> linhas;

  @override
  Iterable<String> get textos => [
    titulo,
    nota,
    ...colunas,
    ...linhas.expand((l) => l.celulas),
  ];
}

class Paragrafo extends Bloco {
  const Paragrafo(
    this.texto, {
    this.titulo = '',
    this.tom = Tom.neutro,
    this.link = '',
  });

  final String titulo;
  final String texto;
  final Tom tom;
  final String link;

  @override
  Iterable<String> get textos => [titulo, texto];
}

class ItemSelo {
  const ItemSelo(
    this.titulo, {
    this.selo = '',
    this.tom = Tom.neutro,
    this.detalhes = const [],
    this.link = '',
  });

  final String titulo;
  final String selo;
  final Tom tom;
  final List<String> detalhes;
  final String link;
}

class ListaSelos extends Bloco {
  const ListaSelos(this.titulo, this.itens);

  final String titulo;
  final List<ItemSelo> itens;

  @override
  Iterable<String> get textos => [
    titulo,
    ...itens.expand((i) => [i.titulo, i.selo, ...i.detalhes]),
  ];
}

/// Título de seção dentro de uma aba.
class Secao extends Bloco {
  const Secao(this.titulo);

  final String titulo;

  @override
  Iterable<String> get textos => [titulo];
}

// ---------------------------------------------------------------------------
// Resultado
// ---------------------------------------------------------------------------

/// TMA do payload em % a.a. (fração 0,12 ou percentual 12); ausente = null.
double? tmaPct(Map<String, dynamic> r) {
  final tma = numero(mapa(r['auditoria_grafo'])['tma_efetiva_aa']);
  if (tma == null || tma <= 0) return null;
  return tma <= 1 ? tma * 100 : tma;
}

({String titulo, String texto, Tom tom}) veredito(Map<String, dynamic> r) {
  final ind = mapa(r['indicadores_viabilidade']);
  final solv = mapa(r['solvencia_bancaria']);
  final vpl = numero(ind['vpl_liquido_12aa_rs']);
  final tir = numero(ind['tir_interna_6_anos_pct']);
  // Fail-closed: ICSD mínimo do payload quando existir, senão o médio;
  // ausente ou zero nunca aprova. TIR só aprova contra a TMA do payload.
  final icsd =
      numero(mapa(solv['politica'])['dscr_minimo_observado']) ??
      numero(solv['icsd_minimo']) ??
      numero(solv['media_icsd']);
  final piso = pisoIcsd(solv);
  final tma = tmaPct(r);
  final parecer = texto(solv['parecer_solvencia_comite']);
  if (vpl != null &&
      vpl > 0 &&
      tir != null &&
      tma != null &&
      tir >= tma &&
      icsd != null &&
      icsd > 0 &&
      icsd >= piso) {
    return (
      titulo:
          'Só os números: indicadores acima dos pisos informados, sem '
          'garantia de aprovação.',
      texto: parecer,
      tom: Tom.bom,
    );
  }
  if (vpl != null && vpl > 0) {
    return (
      titulo:
          'O projeto dá lucro, mas precisa de ajustes nesta leitura interna.',
      texto: parecer,
      tom: Tom.atencao,
    );
  }
  return (
    titulo: 'Ainda não fecha — vamos ajustar juntos.',
    texto:
        'Com os valores informados, o projeto não gera retorno suficiente. '
        'Ajuste preço, custos ou investimento e calcule de novo.',
    tom: Tom.ruim,
  );
}

double pisoIcsd(Map<String, dynamic> solv) {
  final piso = numero(mapa(solv['politica'])['piso_dscr']) ?? 0;
  return piso == 0 ? 1.3 : piso;
}

double _basaIcsd(Map<String, dynamic> solv) {
  final v = numero(solv['dscr_minimo_basa_equivalente']) ?? 0;
  return v == 0 ? 1.43 : v;
}

/// O regime que o motor usou, pelo nome, e se ninguém o escolheu.
String nomeDoRegime(Map<String, dynamic> r) {
  final reg = mapa(r['regime_tributario']);
  final codigo = texto(
    reg['codigo'] ?? mapa(r['auditoria_grafo'])['regime_tributario_efetivo'],
    'legado',
  );
  final nome = opcoesCampo['regimeTributario']![codigo] ?? codigo;
  return reg['escolhido'] == false ? '$nome (não foi escolhido)' : nome;
}

String tirTexto(Map<String, dynamic> ind) {
  final tir = numero(ind['tir_interna_6_anos_pct']);
  if (tir != null) return '${dec(tir, 1)}% a.a.';
  if (ind['tir_status'] != 'multiplas_raizes') return 'indefinida';
  final tirm = numero(ind['tir_modificada_6_anos_pct']);
  return tirm == null ? 'ambígua' : 'ambígua — TIRM ${dec(tirm, 1)}% a.a.';
}

Tom _sinal(Object? v) => (numero(v) ?? 0) > 0 ? Tom.bom : Tom.ruim;

Cartoes indicadores(Map<String, dynamic> r) {
  final ind = mapa(r['indicadores_viabilidade']);
  final uf = mapa(r['usos_e_fontes']);
  final solv = mapa(r['solvencia_bancaria']);
  final pef = lista(mapa(r['projecao_anual'])['pef_rs']);
  final payback = numero(ind['payback_descontado_anos']);
  final icsd = numero(solv['media_icsd']) ?? 0;
  final piso = pisoIcsd(solv);
  return Cartoes([
    Cartao(
      'Investimento total',
      brl(uf['usos_total_rs']),
      'obras + máquinas + giro inicial',
      Tom.info,
    ),
    Cartao(
      'Crédito de fomento estimado (FNO)',
      brl(uf['financiamento_fomento_rs']),
      'Banco da Amazônia',
      Tom.info,
    ),
    Cartao(
      'Dinheiro que sobra (VPL)',
      brl(ind['vpl_liquido_12aa_rs']),
      tmaPct(r) == null
          ? 'lucro em valor de hoje (TMA não informada no cálculo)'
          : 'lucro em valor de hoje, a ${dec(tmaPct(r), 0)}% a.a. (TMA do cálculo)',
      _sinal(ind['vpl_liquido_12aa_rs']),
    ),
    Cartao(
      'Rentabilidade (TIR)',
      tirTexto(ind),
      payback == null
          ? 'não recupera o investimento'
          : 'payback em ${dec(payback, 1)} anos',
      tmaPct(r) != null &&
              (numero(ind['tir_interna_6_anos_pct']) ?? -1) >= tmaPct(r)!
          ? Tom.bom
          : Tom.atencao,
    ),
    Cartao(
      'Tempo para recuperar (payback)',
      payback == null ? 'não recupera' : '${dec(payback)} anos',
      'descontado a valor de hoje',
      payback == null ? Tom.ruim : Tom.bom,
    ),
    Cartao(
      'Folga de caixa p/ banco (ICSD)',
      icsd == 0 ? '—' : '${dec(icsd)}x',
      'mínimo interno: ${dec(piso)}x · referência FNO ${dec(_basaIcsd(solv))}x',
      icsd >= piso ? Tom.bom : Tom.atencao,
    ),
    Cartao(
      'Ponto de equilíbrio (ano 2)',
      brl(pef.length > 1 ? pef[1] : 0),
      'venda mínima para pagar custos e banco',
      Tom.info,
    ),
  ]);
}

List<Bloco> enquadramento(
  Map<String, dynamic> r, [
  Map<String, dynamic>? politica,
]) {
  final enq = mapa(r['enquadramento_e_financiadores']);
  final capa = mapa(r['capa_documento']);
  final aviso = mapa(r['avisos_contaminacao_template']);
  final suspeitos = lista(aviso['campos_suspeitos']);
  final documento = [
    texto(capa['local_documento']),
    texto(capa['data_documento']),
  ].where((s) => s.isNotEmpty).join(', ');
  final garantias = lista(capa['garantias_oferecidas'])
      .map(texto)
      .where((s) => s.isNotEmpty)
      .join('; ');
  final partes = [
    'Regime tributário: ${nomeDoRegime(r)}',
    'Fundo: ${texto(enq['fundo_constitucional_competente'], 'FNO')}',
    'Porte: ${texto(enq['enquadramento_societario_tributario'], 'EPP')}',
    if (texto(capa['programa_fomento']).isNotEmpty)
      'Programa: ${texto(capa['programa_fomento'])}',
    if (documento.isNotEmpty) 'Documento: $documento',
    if (garantias.isNotEmpty) 'Garantias: $garantias',
  ];
  return [
    Paragrafo(partes.join('\n'), titulo: 'Enquadramento do projeto'),
    if (politica != null) ..._politicaRegional(politica),
    if (suspeitos.isNotEmpty)
      ListaSelos(
        'Atenção — valores do modelo "Charque (kg)" pendentes de confirmação '
        '(produto: ${texto(aviso['produto_projeto'], 'não informado')})',
        [
          for (final c in suspeitos)
            ItemSelo(
              texto(mapa(c)['campo']),
              selo: mapa(c)['origem'] == 'AUSENTE_HERDADO'
                  ? 'NÃO INFORMADO (HERDOU O MODELO)'
                  : 'IDÊNTICO AO MODELO BASE',
              tom: Tom.atencao,
            ),
        ],
      ),
  ];
}

/// Giro acima do limite do FNO: quanto passa e o que ajustar. Vem pronto da API.
List<Bloco> avisoDoGiro(Map<String, dynamic> r) {
  final alerta = texto(mapa(r['giro_fno'])['alerta']);
  return [
    if (alerta.isNotEmpty)
      Paragrafo(
        alerta,
        titulo: 'Giro acima do limite do FNO',
        tom: Tom.atencao,
      ),
  ];
}

/// O que o motor usou sem a pessoa informar, e como a conta é feita. Vem
/// pronto da API, igual ao PDF e à planilha; servidor antigo não manda.
List<Bloco> transparencia(Map<String, dynamic> r) {
  final t = mapa(r['transparencia']);
  final premissas = lista(t['premissas']).map(mapa);
  final metodo = lista(t['metodo']);
  return [
    if (metodo.isNotEmpty)
      ListaSelos('Como este resultado foi calculado', [
        for (final m in metodo) ItemSelo(texto(m), tom: Tom.info),
      ]),
    if (premissas.isNotEmpty)
      Tabela(
        'O que entrou na conta sem campo na tela',
        const ['Premissa', 'Valor usado', 'De onde veio e onde se muda'],
        [
          for (final p in premissas)
            Linha([
              texto(p['nome']),
              texto(p['valor']),
              [
                texto(p['origem']),
                texto(p['onde_mudar']),
              ].where((s) => s.isNotEmpty).join('; '),
            ]),
        ],
        nota:
            'O padrão do sistema é o do charque. Confira cada um antes do '
            'protocolo.',
      ),
  ];
}

List<Bloco> _politicaRegional(Map<String, dynamic> p) {
  final score = mapa(p['score_tocantins_2045']);
  final fno = mapa(p['diretrizes_fno_basa']);
  final est = mapa(p['incentivos_estaduais_to']);
  final finam = mapa(p['incentivo_federal_finam_sudam']);
  final programas = lista(est['programas_elegiveis']);
  final icms =
      est['aliquota_efetiva_recomendada_pct'] ??
      est['aliquota_icms_nominal_pct'];
  return [
    Paragrafo(
      [
        'Tipologia PNDR: ${texto(p['tipologia_pndr'])} '
            '(${texto(p['microrregiao'])})',
        'O FNO financia ${texto(fno['teto_financiamento_texto'], 'conforme o porte')}',
        'Bônus de adimplência: ${cru(fno['taxa_nominal_anual_pct'])}% → '
            '${cru(fno['taxa_com_bonus_adimplencia_pct'])}% a.a.',
        programas.isEmpty
            ? 'Incentivo estadual: Nenhum incentivo estadual específico '
                  'aplicável ao setor/CNAE'
            : 'Incentivo estadual: ${programas.join(', ')} '
                  '(ICMS efetivo ~${cru(icms)}%)',
        if (finam['elegivel'] == true)
          'FINAM/SUDAM: Elegível (Lucro Real: -75% IRPJ)',
        texto(p['parecer_socioeconomico_formal']),
      ].join('\n'),
      titulo:
          'Política regional — índice interno TrioVia (sem valor oficial): '
          '${score['score_total'] == null ? '—' : cru(score['score_total'])}/100'
          '${switch (score['selo']) {
            'PROJETO_ESTRATEGICO_QUALIFICADO' => ' — prioridade alta no índice',
            'PROJETO_ELEGIVEL' => ' — prioridade média no índice',
            'PROJETO_REGULAR' => ' — prioridade regular no índice',
            _ => '',
          }}',
      tom: Tom.info,
    ),
  ];
}

// ---------------------------------------------------------------------------
// Demonstrativos
// ---------------------------------------------------------------------------

/// Tabela ano a ano a partir de séries nomeadas do resultado.
Tabela _anual(
  String titulo,
  Map<String, dynamic> fonte,
  List<(String, String)> linhas, {
  Set<String> fortes = const {},
  String primeira = 'Conta',
  String nota = '',
  String Function(String chave, Object? v)? formatar,
}) {
  final anos = linhas.fold<int>(
    0,
    (n, l) => math.max(n, lista(fonte[l.$1]).length),
  );
  return Tabela(
    titulo,
    [primeira, for (var a = 1; a <= anos; a++) 'Ano $a'],
    [
      for (final (chave, rotulo) in linhas)
        Linha([
          rotulo,
          for (var a = 0; a < anos; a++)
            a < lista(fonte[chave]).length
                ? (formatar ?? (_, v) => brl(v))(chave, lista(fonte[chave])[a])
                : '—',
        ], forte: fortes.contains(chave)),
    ],
    nota: nota,
  );
}

List<Bloco> dre(Map<String, dynamic> r) => [
  _anual(
    'Demonstração do Resultado (DRE)',
    mapa(r['dre_detalhada']),
    const [
      ('receita_bruta_rs', '(+) Receita Operacional Bruta (ROB)'),
      ('deducoes_tributarias_rs', '(-) Deduções Tributárias (ICMS/PIS/COFINS)'),
      ('receita_liquida_rs', '(=) Receita Operacional Líquida (ROL)'),
      (
        'custo_produtos_vendidos_rs',
        '(-) Custos dos Produtos Vendidos (CPV, com depreciação)',
      ),
      ('lucro_bruto_rs', '(=) Lucro Bruto Operacional'),
      (
        'despesas_operacionais_rs',
        '(-) Despesas Operacionais e Financeiras (com juros)',
      ),
      ('lucro_operacional_liquido_rs', '(=) Lucro Operacional Líquido'),
      ('csll_rs', '(-) CSLL'),
      ('irpj_rs', '(-) IRPJ'),
      ('lucro_liquido_rs', '(=) Lucro Líquido do Exercício'),
    ],
    fortes: const {
      'receita_bruta_rs',
      'receita_liquida_rs',
      'lucro_bruto_rs',
      'lucro_operacional_liquido_rs',
      'lucro_liquido_rs',
    },
  ),
  // Estas linhas já estão dentro da DRE: como desconto, contariam duas vezes.
  _anual(
    'Para conferência (já incluído na DRE)',
    mapa(r['dre_detalhada']),
    const [
      ('depreciacao_fiscal_rs', 'Depreciação fiscal (já no CPV)'),
      (
        'juros_financiamento_fno_rs',
        'Juros do financiamento (já nas despesas)',
      ),
      ('ebit_lajir_rs', 'EBIT / LAJIR'),
      ('ebitda_lajida_real_rs', 'EBITDA / LAJIDA (EBIT + depreciação)'),
    ],
  ),
];

List<Bloco> fluxoDeCaixa(Map<String, dynamic> r) => [
  _anual(
    'Fluxo de caixa, depois de pagar o banco',
    mapa(r['fluxo_caixa_detalhado']),
    const [
      (
        'geracao_operacional_caixa_rs',
        'Geração Operacional de Caixa (já dentro dos recebimentos)',
      ),
      ('recebimentos_totais_fc_rs', '(+) Recebimentos Totais do FC'),
      ('pagamentos_totais_fc_rs', '(-) Pagamentos Totais do FC'),
      ('saldo_caixa_liquido_anual_rs', '(=) Saldo de Caixa Líquido Anual'),
      ('saldo_caixa_acumulado_rs', '(=) Saldo de Caixa Acumulado'),
    ],
    fortes: const {'saldo_caixa_liquido_anual_rs', 'saldo_caixa_acumulado_rs'},
  ),
];

/// A tabela anual e a mensal somam juros diferentes por método; o motor declara
/// a diferença em `projecao_mensal.reconciliacao` só no total arredondado.
String _doisTotaisDeJuros(Map<String, dynamic> r, double mensal) {
  final anual = lista(r['cronograma_divida'])
      .fold(0.0, (t, d) => t + (numero(mapa(d)['juros_fno_rs']) ?? 0));
  if ((anual - mensal).abs() < 1) return '';
  final comBonus =
      mapa(mapa(r['fno_2026'])['bonus_adimplencia'])['aplicado'] == true;
  return '\nJuros: ${brl(anual)} na tabela por ano e ${brl(mensal)} nesta. A '
      'anual cobra sobre o saldo do começo do ano; a mensal acompanha cada '
      'parcela paga. O VPL usa a anual.${comBonus ? '' : ' Nenhum bônus de '
                'adimplência foi descontado.'}';
}

List<Bloco> divida(Map<String, dynamic> r) {
  const rotulos = {
    'implantacao': 'Implantação (desembolsos programados)',
    'carencia': 'Carência',
    'amortizacao_giro': 'Amortização do giro associado',
    'amortizacao_fixo': 'Amortização do investimento fixo',
  };
  final meses = lista(r['cronograma_mensal_divida']).map(mapa).toList();
  final fases = <String, List<Map<String, dynamic>>>{};
  for (final m in meses) {
    fases.putIfAbsent(texto(m['fase'], 'outros'), () => []).add(m);
  }
  double soma(Iterable<Map<String, dynamic>> l, String k) =>
      l.fold(0, (t, m) => t + (numero(m[k]) ?? 0));
  // Os números são os do motor, já arredondados parcela a parcela: a sobra de
  // centavos é dita na nota, em vez de parecer erro de conta.
  final sobra = soma(meses, 'amortizacao_rs') - soma(meses, 'desembolso_rs');
  final centavos = sobra.abs() >= 0.005 && sobra.abs() < 1
      ? '\nA amortização soma ${brl(sobra.abs())} a '
            '${sobra > 0 ? 'mais' : 'menos'} que o valor emprestado, pelo '
            'arredondamento de cada parcela.'
      : '';
  List<String> somas(Iterable<Map<String, dynamic>> l) => [
    for (final k in const ['desembolso_rs', 'juros_rs', 'amortizacao_rs'])
      brl(soma(l, k)),
  ];
  return [
    Tabela(
      'Cronograma da dívida',
      const [
        'Ano',
        'Saldo Inicial',
        'Amortização Principal',
        'Juros FNO (BASA)',
        'Serviço da Dívida',
        'Saldo Devedor Final',
      ],
      [
        for (final d in lista(r['cronograma_divida']).map(mapa))
          Linha([
            'Ano ${cru(d['ano'])}',
            brl(d['saldo_devedor_inicial_rs']),
            brl(d['amortizacao_principal_rs']),
            brl(d['juros_fno_rs']),
            brl(d['servico_total_divida_rs']),
            brl(d['saldo_devedor_final_rs']),
          ]),
      ],
    ),
    if (meses.isNotEmpty)
      Tabela(
        'Contrato mês a mês, por fase',
        const [
          'Fase do Contrato',
          'Meses',
          'Desembolsos',
          'Juros FNO',
          'Amortizações',
        ],
        [
          for (final k in [
            ...rotulos.keys.where(fases.containsKey),
            ...fases.keys.where((k) => !rotulos.containsKey(k)),
          ])
            Linha([
              rotulos[k] ?? k,
              'm${cru(fases[k]!.first['mes'])}–m${cru(fases[k]!.last['mes'])} '
                  '(${fases[k]!.length}m)',
              ...somas(fases[k]!),
            ]),
          Linha([
            'Total do contrato',
            '${meses.length}m',
            ...somas(meses),
          ], forte: true),
        ],
        nota:
            'Saldo devedor ao fim do mês ${meses.length}: '
            '${brl(meses.last['saldo_devedor_rs'])}'
            '${_doisTotaisDeJuros(r, soma(meses, 'juros_rs'))}$centavos',
      ),
  ];
}

List<Bloco> usosEFontes(Map<String, dynamic> r) {
  final uf = mapa(r['usos_e_fontes']);
  final fixo = numero(mapa(r['resumo_investimento'])['inv_fixo_total_rs']) ?? 0;
  final usos = numero(uf['usos_total_rs']) ?? 0;
  final fontes = numero(uf['fontes_total_rs']) ?? 0;
  const rotuloPre = {
    'veiculo': 'Veículo',
    'instalacoes': 'Instalações',
    'montagem_engenharia': 'Montagem/engenharia',
    'ensaios_operacionais': 'Ensaios operacionais',
    'treinamento': 'Treinamento',
  };
  final pre = mapa(
    mapa(r['detalhamento_capex'])['categorias_pre_operacionais_rs'],
  );
  final partesPre = [
    for (final e in pre.entries)
      if ((numero(e.value) ?? 0) > 0)
        '${rotuloPre[e.key] ?? e.key} ${brl(e.value)}',
  ];
  final split = mapa(r['usos_fontes_split_realizado']);
  final residuo = usos - fontes;
  return [
    Tabela(
      '1. Aplicação de Recursos (USOS)',
      const ['Uso', 'Valor'],
      [
        Linha(['Investimento Fixo (Obras + Máq + Móv)', brl(fixo)]),
        Linha([
          'Dinheiro para girar (capital de giro inicial + NCG)',
          brl(usos - fixo),
        ]),
        Linha(['TOTAL DOS USOS', brl(usos)], forte: true),
      ],
      nota: partesPre.isEmpty
          ? ''
          : 'Inclui despesas pré-operacionais: ${partesPre.join(' · ')}',
    ),
    Tabela(
      '2. Origem dos Recursos (FONTES)',
      const ['Fonte', 'Valor'],
      [
        Linha([
          'Financiamento FNO (Banco da Amazônia)',
          brl(uf['financiamento_fomento_rs']),
        ]),
        Linha([
          'Capital Próprio do Proponente',
          brl(uf['recursos_proprios_rs']),
        ]),
        Linha([
          'Crédito de Terceiros / Fornecedores',
          brl(uf['recursos_terceiros_giro_rs']),
        ]),
        Linha(['TOTAL DAS FONTES', brl(fontes)], forte: true),
      ],
    ),
    Paragrafo(
      residuo.abs() < 0.01
          ? 'Balanço fechado: total de usos (${brl(usos)}) = total de fontes '
                '(${brl(fontes)}) · resíduo R\$ 0,00'
          : 'Usos (${brl(usos)}) e fontes (${brl(fontes)}) não fecham: '
                'diferença de ${brl(residuo)}.',
      tom: residuo.abs() < 0.01 ? Tom.bom : Tom.ruim,
    ),
    if (split.isNotEmpty)
      Tabela(
        'Realizado x A Realizar — origem e aplicação dos recursos',
        const ['Grupo', 'Realizado', 'A realizar'],
        [
          Linha([
            'Usos',
            brl(split['usos_realizado_rs']),
            brl(split['usos_a_realizar_rs']),
          ]),
          Linha([
            'Fontes',
            brl(split['fontes_realizado_rs']),
            brl(split['fontes_a_realizar_rs']),
          ]),
        ],
      ),
  ];
}

List<Bloco> capitalDeGiro(Map<String, dynamic> r) => [
  if (mapa(r['capital_giro_detalhado']).isNotEmpty)
    _anual(
      'Dinheiro parado no giro (NCG) — ano a ano',
      mapa(r['capital_giro_detalhado']),
      const [
        ('caixa_minimo_rs', '(+) Caixa mínimo operacional'),
        ('financiamento_vendas_rs', '(+) Financiamento de vendas (clientes)'),
        ('estoque_materia_prima_rs', '(+) Estoque de matéria-prima'),
        (
          'estoque_material_secundario_rs',
          '(+) Estoque de material secundário',
        ),
        ('estoque_produto_acabado_rs', '(+) Estoque de produto acabado'),
        ('credito_fornecedores_rs', '(−) Crédito de fornecedores'),
        ('desconto_duplicatas_rs', '(−) Desconto de duplicatas'),
        ('impostos_a_recolher_rs', '(−) Impostos a recolher'),
        ('fco_capital_giro_associado_rs', '(−) Giro associado FNO'),
        ('capital_giro_proprio_rs', '(=) Capital de giro próprio'),
      ],
      fortes: const {'capital_giro_proprio_rs'},
      primeira: 'Componente',
      nota: 'Modelo Fleuriet · 10 componentes',
    ),
];

List<Bloco> orcamentoEPessoal(Map<String, dynamic> r) {
  final itens = lista(mapa(r['detalhamento_capex'])['itens'])
      .map(mapa)
      .toList();
  double total(Map<String, dynamic> i, String preco) =>
      (numero(i['quantidade']) ?? 0) * (numero(i[preco]) ?? 0);
  final soma = itens.fold<double>(0, (t, i) => t + total(i, 'valor_unitario'));
  final pes = mapa(r['detalhamento_pessoal']);
  final quadro = lista(pes['itens']).map(mapa).toList();
  final mod = numero(pes['folha_direta_anual_rs']) ?? 0;
  final moi = numero(pes['folha_indireta_anual_rs']) ?? 0;
  return [
    if (itens.isNotEmpty)
      Tabela(
        'Orçamento Discriminado de Investimentos',
        const ['Item', 'Categoria', 'Qtd.', 'Valor unitário', 'Total'],
        [
          for (final i in itens)
            Linha([
              texto(i['descricao'], '—'),
              texto(i['categoria']).replaceAll('_', ' '),
              dec(i['quantidade'], 0),
              brl(i['valor_unitario']),
              brl(total(i, 'valor_unitario')),
            ]),
          Linha(['Total orçado', '', '', '', brl(soma)], forte: true),
        ],
      ),
    if (quadro.isNotEmpty || mod > 0 || moi > 0)
      Tabela(
        'Quadro de Pessoal — folha anual',
        const ['Função', 'Tipo', 'Qtd.', 'Salário mensal', 'Anual (×13)'],
        [
          for (final p in quadro)
            Linha([
              texto(p['funcao'], '—'),
              texto(p['tipo']).toUpperCase() == 'MOD'
                  ? 'Direta (MOD)'
                  : 'Indireta (MOI)',
              dec(p['quantidade'], 0),
              brl(p['salario_mensal']),
              brl(total(p, 'salario_mensal') * 13),
            ]),
        ],
        nota: [
          'MOD ${brl(mod)}',
          'MOI ${brl(moi)}',
          if (quadro.isNotEmpty)
            '${quadro.length} ${quadro.length == 1 ? 'função' : 'funções'}',
        ].join(' · '),
      ),
  ];
}

List<Bloco> retornoAvancado(Map<String, dynamic> r) {
  final ind = mapa(r['indicadores_viabilidade']);
  final horizontes = lista(ind['tir_por_horizonte']).map(mapa).toList();
  final estresse = mapa(r['analise_estresse']);
  const rotulos = {
    'receita_-10pct': 'Receita −10%',
    'capex_+15pct': 'CAPEX +15%',
    'mp_+10pct': 'Matéria-prima +10%',
    'rampup_atrasado': 'Ramp-up atrasado (1 ano)',
  };
  return [
    // O do giro já está no alto do resultado.
    for (final a in lista(ind['alertas_viabilidade']))
      if (a != mapa(r['giro_fno'])['alerta']) Paragrafo('$a', tom: Tom.atencao),
    Cartoes([
      if (ind['tir_projeto_fcff_pct'] != null) ...[
        Cartao(
          'TIR do Projeto — desalavancada (FCFF)',
          pct(ind['tir_projeto_fcff_pct']),
          'retorno do empreendimento sem a dívida, já com o imposto',
          Tom.info,
        ),
        Cartao(
          'TIR do Acionista — alavancada (FCFE)',
          pct(ind['tir_acionista_fcfe_pct']),
          'retorno sobre o capital próprio aportado',
          Tom.info,
        ),
      ],
      if (ind['tir_modificada_6_anos_pct'] is num)
        Cartao(
          'TIRM (MIRR) — métrica canônica',
          pct(ind['tir_modificada_6_anos_pct']),
          'taxa de financiamento e reinvestimento = TMA'
              '${ind['tir_status'] == 'multiplas_raizes' ? ' • TIR ambígua — decisão pela TIRM e pelo VPL' : ''}',
          Tom.info,
        ),
    ]),
    if (estresse.isNotEmpty)
      Tabela(
        'Teste de estresse',
        const [
          'Cenário',
          'VPL Líquido',
          'TIR (6 anos)',
          'Payback Desc.',
          'Viável?',
        ],
        [
          for (final k in [
            ...rotulos.keys.where(estresse.containsKey),
            ...estresse.keys.where((k) => !rotulos.containsKey(k)),
          ])
            if (estresse[k] is Map)
              Linha([
                rotulos[k] ?? k,
                brl(mapa(estresse[k])['vpl_liquido_rs']),
                pct(mapa(estresse[k])['tir_pct']),
                mapa(estresse[k])['payback_descontado_anos'] == null
                    ? 'não rec.'
                    : '${dec(mapa(estresse[k])['payback_descontado_anos'])} '
                          'anos',
                mapa(estresse[k])['viavel'] == true ? 'Sim' : 'Não',
              ])
            else
              Linha([rotulos[k] ?? k, '—', '—', '—', 'Erro']),
        ],
      ),
    if (horizontes.isNotEmpty)
      Tabela(
        'TIR por horizonte de análise',
        const [
          'Horizonte',
          'TIR do período',
          'TIR anual equiv.',
          'TIR mensal equiv.',
          'TIR descontada (período)',
          'TIR descontada anual',
          'TIR descontada mensal',
        ],
        [
          for (final h in horizontes)
            Linha([
              '${cru(h['horizonte_anos'])} anos',
              for (final k in const [
                'tir_periodo_pct',
                'tir_anual_pct',
                'tir_mensal_pct',
                'tir_descontada_periodo_pct',
                'tir_descontada_anual_pct',
                'tir_descontada_mensal_pct',
              ])
                pct(h[k]),
            ]),
        ],
      ),
  ];
}

List<Bloco> solvencia(Map<String, dynamic> r) {
  final s = mapa(r['solvencia_bancaria']);
  final pol = mapa(s['politica']);
  final piso = pisoIcsd(s);
  final basa = _basaIcsd(s);
  final icsd = numero(s['media_icsd']) ?? 0;
  final residuo = numero(s['invariante_usos_fontes_residuo_rs']) ?? 0;
  final ruins = lista(pol['anos_abaixo_do_piso']);
  final aprovado = pol['aprovado'] == true;
  final veredictoBasa = texto(s['comprometimento_basa_veredito']);
  final teto = numero(s['comprometimento_basa_teto_pct']);
  return [
    Cartoes([
      Cartao(
        'Folga de caixa p/ banco (ICSD médio)',
        '${dec(icsd)}x',
        'Mínimo interno: ${dec(piso)}x · referência FNO: ICSD ${dec(basa)}x',
        icsd >= piso ? Tom.bom : Tom.atencao,
      ),
      Cartao(
        'Resultado da operação (margem EBIT)',
        '${cru(s['margem_ebitda_media_pct'])}%',
        'EBIT / vendas',
        Tom.info,
      ),
      Cartao(
        'Lucro limpo sobre as vendas (margem líquida)',
        '${cru(s['margem_liquida_media_pct'])}%',
        'Retorno líquido pós-tributos',
        _sinal(s['margem_liquida_media_pct']),
      ),
      Cartao(
        'Resíduo Usos vs Fontes',
        brl(residuo),
        'Diferença entre o que entra e o que sai',
        residuo.abs() < 0.01 ? Tom.bom : Tom.ruim,
      ),
    ]),
    if (pol.isNotEmpty)
      Paragrafo(
        [
          'DSCR mín. observado ${dec(pol['dscr_minimo_observado'])} (piso '
              'política ${dec(pol['piso_dscr'])})',
          if (veredictoBasa.isNotEmpty)
            'Comprometimento (referência FNO): $veredictoBasa — '
                '${dec(s['comprometimento_disponibilidade_bruta_pct'])}% (teto '
                '${dec(teto)}% = ICSD '
                '${dec(s['dscr_minimo_basa_equivalente'])}x)',
          aprovado
              ? 'Piso interno de ICSD atendido em todos os anos do contrato.'
              : ruins.isEmpty
              ? 'Piso interno de ICSD não atendido.'
              : 'Anos abaixo do piso: '
                    '${ruins.map((a) => 'Ano ${cru(a)}').join(', ')}',
        ].join('\n'),
        titulo: 'Piso interno de ICSD',
        tom: aprovado ? Tom.bom : Tom.atencao,
      ),
    if (texto(s['parecer_solvencia_comite']).isNotEmpty)
      Paragrafo(
        texto(s['parecer_solvencia_comite']),
        titulo: 'Leitura interna pré-protocolo (solvência)',
      ),
    Paragrafo(
      'ICSD = (EBIT − imposto de renda pago) / serviço anual da dívida: '
      'quantas vezes o resultado da operação paga a parcela do banco. Com '
      '1,0x, todo ele vai para o banco. A '
      'política interna pede ${dec(piso)}x; a régua de referência do FNO '
      'limita o '
      'comprometimento a ${dec(teto ?? 70)}% no FNO (ICSD ${dec(basa)}x; no '
      'PRONAF o teto é 80%, ICSD 1,25x).',
      titulo: 'O que significa',
    ),
  ];
}

List<Bloco> tributos(Map<String, dynamic> r) {
  final reg = mapa(r['analise_regime_tributario']);
  final icms = mapa(reg['icms_detalhado']);
  final st = mapa(r['icms_st']);
  final selecionado = texto(reg['regime_efetivo_selecionado'], 'legado');
  const rotuloRegime = {
    'legado': 'Convenção da planilha (não é regime da lei)',
    'lucro_real': 'Lucro Real',
    'lucro_presumido': 'Lucro Presumido',
    'simples_anexo_ii': 'Simples Nacional — Anexo II',
  };
  final emUso = const {
    'legado': 'carga_ir_csll_referencia_legado_rs',
    'lucro_real': 'irpj_csll_lucro_real_rs',
    'lucro_presumido': 'irpj_csll_lucro_presumido_rs',
    'simples_anexo_ii': 'das_simples_anexo_ii_rs',
  }[selecionado];
  final linhas = [
    for (final (k, rotulo) in const [
      (
        'carga_ir_csll_referencia_legado_rs',
        'Legado — IR/CSLL de referência (planilha)',
      ),
      (
        'irpj_csll_lucro_real_rs',
        'Lucro Real — IRPJ 15% (+10% exced.) + CSLL 9%',
      ),
      ('irpj_csll_lucro_presumido_rs', 'Lucro Presumido — presunção 8%/12%'),
      ('das_simples_anexo_ii_rs', 'Simples Anexo II — DAS unificado'),
      (
        'irpj_csll_efetivo_rs',
        'Regime efetivo do fluxo de caixa (selecionado)',
      ),
      (
        'simples_anexo_ii_aliquota_efetiva_pct',
        'Alíquota efetiva do Simples (% s/ RBT)',
      ),
    ])
      (k, k == emUso ? '$rotulo (em uso)' : rotulo),
  ];
  return [
    if (reg.isNotEmpty)
      _anual(
        'IRPJ + CSLL por regime — carga anual comparada',
        reg,
        linhas,
        fortes: {?emUso, 'irpj_csll_efetivo_rs'},
        primeira: 'Regime tributário',
        formatar: (k, v) => k.endsWith('_pct') ? pct(v) : brl(v),
        nota: [
          'Regime efetivo: ${rotuloRegime[selecionado] ?? selecionado} · '
              'consumo: ${reg['regime_consumo_efetivo'] == 'iva_dual' ? 'IVA dual (IBS+CBS)' : 'Atual (ICMS + PIS/COFINS)'}',
          texto(reg['nota_metodologica']),
          texto(reg['observacao']),
        ].where((s) => s.isNotEmpty).join('\n'),
      ),
    if (icms.isNotEmpty)
      _anual(
        'Memória de Apuração do ICMS',
        icms,
        [
          // Linha zerada em todos os anos sai da tabela.
          for (final l in const [
            ('debito_vendas_rs', '(+) Débito sobre vendas'),
            ('credito_entradas_rs', '(−) Crédito de entradas'),
            ('credito_ciap_rs', '(−) Crédito CIAP (ativo imobilizado)'),
            ('recolher_rs', '(=) ICMS a recolher'),
            ('saldo_credor_rs', 'Saldo credor acumulado'),
          ])
            if (l.$1 == 'recolher_rs' ||
                lista(icms[l.$1]).any((v) => (numero(v) ?? 0) != 0))
              l,
        ],
        fortes: const {'recolher_rs'},
        primeira: 'Apuração ICMS',
        nota:
            'Convenção: ${icms['convencao'] == 'detalhado_l7' ? 'Detalhado L7 (crédito real + CIAP)' : 'Simplificado legado'} · '
            'alíquota vendas ${fracaoPct(icms['aliquota_icms_vendas'], 1)} · '
            'compras ${fracaoPct(icms['aliquota_icms_compras_efetiva'], 1)}\n'
            '${(numero(icms['ciap_base_ativo_imobilizado_rs']) ?? 0) > 0 ? 'Base CIAP do ativo imobilizado: '
                      '${brl(icms['ciap_base_ativo_imobilizado_rs'])} · crédito mensal '
                      '(1/48): ${brl(icms['ciap_credito_mensal_rs'])}' : 'O crédito do ativo imobilizado (CIAP) não entra nesta convenção.'} '
            'Linhas sem valor em todos os anos não aparecem.',
      ),
    if (st.isNotEmpty)
      _anual(
        'ICMS Substituição Tributária (Consultivo)',
        st,
        const [
          ('rob_interestadual_rs', 'ROB interestadual (outros UFs)'),
          ('base_st_rs', 'Base ST — PVPA (receita × (1 + MVA))'),
          ('icms_proprio_interestadual_rs', '(−) ICMS próprio interestadual'),
          (
            'icms_st_devido_rs',
            'ICMS-ST devido (base × alíquota interna destino)',
          ),
          ('icms_st_a_recolher_rs', '(=) ICMS-ST a recolher (piso zero)'),
        ],
        fortes: const {'icms_st_a_recolher_rs'},
        primeira: 'Conta ICMS-ST',
        nota: [
          [
            'MVA ${fracaoPct(st['mva_utilizada'], 0)}',
            'interna destino '
                '${fracaoPct(st['aliquota_icms_interna_destino_efetiva'], 1)}',
            'interestadual '
                '${fracaoPct(st['aliquota_icms_interestadual'], 1)}',
            '${fracaoPct(st['pct_vendas_interestaduais'], 0)} da ROB',
            st['aplicavel'] == false
                ? 'não aplicável (sem vendas interestaduais)'
                : 'aplicável',
            if (texto(st['cnae_principal']).isNotEmpty)
              'CNAE ${texto(st['cnae_principal'])}',
          ].join(' · '),
          texto(st['observacao']),
        ].where((s) => s.isNotEmpty).join('\n'),
      ),
    ..._reforma(mapa(r['reforma_tributaria_consumo'])),
  ];
}

List<Bloco> _reforma(Map<String, dynamic> ref) {
  if (ref.isEmpty) return const [];
  final ali = mapa(ref['aliquota_referencia_status']);
  final cesta = ref['produto_cesta_basica_nacional'] == true;
  final rtc = mapa(ref['rtc_fonte']);
  final impacto = numero(ref['impacto_estimado_na_deducao_pct']) ?? 0;
  return [
    const Secao(
      'Reforma Tributária do Consumo — sistema atual vs. IVA dual (IBS + CBS)',
    ),
    Cartoes([
      Cartao(
        'Carga Atual sobre a ROB',
        pct(ref['carga_consumo_atual_pct_rob']),
        'ICMS + PIS/COFINS médio das deduções',
        Tom.info,
      ),
      Cartao(
        'Carga IVA Dual Estimada',
        pct(ref['carga_iva_dual_estimada_pct']),
        cesta
            ? 'alíquota zero — Cesta Básica Nacional'
            : 'alíquota de referência estimada',
        cesta ? Tom.bom : Tom.atencao,
      ),
      Cartao(
        'Impacto na Dedução',
        '${pct(ref['impacto_estimado_na_deducao_pct'], 1)} p.p.',
        'variação da carga sobre vendas pós-2033',
        impacto <= 0 ? Tom.bom : Tom.ruim,
      ),
      Cartao(
        'Trava Legal do IVA',
        pct(ali['trava_legal_pct'], 1),
        ali['aliquota_oficial_fixada'] == true
            ? 'alíquota oficial fixada'
            : 'alíquota de referência ainda não fixada',
        Tom.info,
      ),
    ]),
    if (lista(ref['cronograma_transicao']).isNotEmpty)
      Tabela(
        'Cronograma de transição',
        const [
          'Período de transição',
          'CBS (federal)',
          'IBS (estadual/municipal)',
          'ICMS/ISS atuais',
        ],
        [
          for (final c in lista(ref['cronograma_transicao']).map(mapa))
            Linha([
              texto(c['periodo']),
              texto(c['cbs']),
              texto(c['ibs']),
              texto(c['icms_iss']),
            ]),
        ],
      ),
    Paragrafo(
      [
        'Cesta básica: ${texto(ref['regra_cesta_basica'])}',
        if (texto(mapa(ref['rtc_fonte'])['ncm_produto']) case final ncm
            when ncm.isNotEmpty)
          'NCM do produto: $ncm. Confira a classificação na tabela do Fisco.',
        'Alíquota de referência: estimativas '
            '${texto(ali['estimativas_recentes_pct'], '—')} · cenário alto '
            'sugerido ${pct(ali['cenario_alto_sugerido_pct'], 1)} · '
            '${texto(ali['detalhe_cbs_2027_2028'])}',
        'Não-cumulatividade plena: ${texto(ref['nao_cumulatividade_plena'])}',
        'Imposto Seletivo: ${texto(ref['imposto_seletivo'])}',
        'Base legal: ${texto(ref['base_legal'])}',
      ].join('\n'),
      link: texto(ref['fonte_oficial']),
    ),
    if (lista(ref['fontes_primarias']).isNotEmpty)
      ListaSelos('Fontes Primárias Oficiais', [
        for (final f in lista(ref['fontes_primarias']).map(mapa))
          ItemSelo(
            texto(f['nome'], texto(f['url'])),
            detalhes: [texto(f['orgao'])],
            link: texto(f['url']),
          ),
      ]),
    if (lista(rtc['componentes']).isNotEmpty)
      ListaSelos(
        'Motor de referência do Fisco — '
        '${texto(mapa(rtc['portaria'])['titulo'], 'Portaria Cotec nº 342/2026')}',
        [
          for (final c in lista(rtc['componentes']).map(mapa))
            ItemSelo(
              texto(c['repositorio'], texto(c['nome'])),
              detalhes: [
                'v${texto(c['versao'], '—')} · commit '
                    '${texto(c['sha1_commit'], '—')}'
                    '${c['em_escopo'] == false ? ' · fora de escopo' : ''}',
              ],
              link: texto(c['url']),
            ),
          if (texto(rtc['verificacao']).isNotEmpty)
            ItemSelo('Verificação', detalhes: [texto(rtc['verificacao'])]),
          if (texto(rtc['ncm_produto']).isNotEmpty)
            ItemSelo(
              'NCM do produto: ${texto(rtc['ncm_produto'])}',
              detalhes: [texto(rtc['ncm_produto_observacao'])],
            ),
        ],
      ),
  ];
}

List<Bloco> auditoria(Map<String, dynamic> r) {
  final a = mapa(r['auditoria_grafo']);
  const tma = {
    'fixo': 'TMA fixa paramétrica (legado)',
    'wacc': 'WACC / CMPC ponderado pelas fontes',
    'selic': 'Selic BCB + prêmio de risco',
  };
  final cc = mapa(a['custo_capital']);
  String liga(Object? v) => v == true ? 'ativo' : 'legado';
  final passos = lista(r['trilha_auditoria']);
  return [
    if (a.isNotEmpty) ...[
      Cartoes([
        Cartao(
          'Taxa mínima de comparação (TMA efetiva)',
          fracaoPct(a['tma_efetiva_aa']),
          tma[a['metodo_tma']] ?? texto(a['metodo_tma']),
          Tom.info,
        ),
        Cartao(
          'Custo do Capital Próprio (a.a.)',
          fracaoPct(cc['custo_equity_anual']),
          'peso equity ${fracaoPct(cc['peso_equity'], 1)}',
          Tom.info,
        ),
        Cartao(
          'Custo da Dívida pós-Imposto (a.a.)',
          fracaoPct(cc['custo_divida_pos_imposto_aa']),
          'peso dívida ${fracaoPct(cc['peso_divida'], 1)}',
          Tom.info,
        ),
      ]),
      Paragrafo(
        [
          'Modo corrigido (7 anomalias): ${liga(a['modo_corrigido'])}',
          'CSLL em caixa (L2): ${liga(a['csll_em_caixa'])}',
          'ICMS detalhado (L7): ${liga(a['icms_credito_detalhado'])}',
          'Pró-labore (L3): ${a['pro_labore_classificacao'] == 'fixo' ? 'custo fixo' : 'variável (legado)'}',
          'Regime IR: ${texto(a['regime_tributario_efetivo'], 'legado')} · '
              'consumo: ${texto(a['regime_consumo_efetivo'], 'legado')}',
          'Alíquota ICMS compras efetiva: '
              '${fracaoPct(a['aliquota_icms_compras_efetiva'], 1)}',
        ].join('\n'),
        titulo: 'Custo de Capital & Convenções de Cálculo',
      ),
    ],
    if (passos.isNotEmpty)
      ListaSelos('Trilha de recálculo do motor', [
        for (final p in passos) ItemSelo('$p', selo: 'OK', tom: Tom.bom),
      ]),
  ];
}

// ---------------------------------------------------------------------------
// Sensibilidade e risco
// ---------------------------------------------------------------------------

class Barra {
  const Barra(this.rotulo, this.valor, this.fracao, this.negativa);

  final String rotulo;
  final String valor;
  final double fracao;
  final bool negativa;
}

({Cartoes cartoes, List<Barra> barras}) sensibilidade(Map<String, dynamic> d) {
  final base = mapa(d['base']);
  final ranking = lista(d['tornado_ranking']).map(mapa).toList();
  final maior = ranking.fold<double>(
    1,
    (m, r) => math.max(m, numero(r['amplitude_vpl_rs']) ?? 0),
  );
  return (
    cartoes: Cartoes([
      Cartao(
        'VPL Cenário Base',
        brl(base['vpl_rs']),
        '',
        _sinal(base['vpl_rs']),
      ),
      Cartao(
        'TIR Cenário Base',
        base['tir_pct'] == null ? 'indefinida' : pct(base['tir_pct']),
        '',
        Tom.info,
      ),
      Cartao(
        'Variável Mais Elástica',
        ranking.isEmpty ? '—' : texto(ranking.first['label'], '—'),
        '',
        Tom.atencao,
      ),
    ]),
    barras: [
      for (final r in ranking)
        Barra(
          texto(r['label']),
          brl(r['amplitude_vpl_rs']),
          math.min(1, (numero(r['amplitude_vpl_rs']) ?? 0) / maior),
          (numero(r['vpl_min']) ?? 0) < 0,
        ),
    ],
  );
}

({Cartoes cartoes, List<Barra> barras}) risco(Map<String, dynamic> d) {
  final faixas = lista(d['histograma']).map(mapa).toList();
  final maior = faixas.fold<double>(
    1,
    (m, f) => math.max(m, numero(f['frequencia']) ?? 0),
  );
  final prob = numero(d['probabilidade_vpl_positivo_pct']) ?? 0;
  return (
    cartoes: Cartoes([
      Cartao(
        'Probabilidade de VPL > 0',
        '${cru(d['probabilidade_vpl_positivo_pct'])}%',
        'em ${cru(d['iteracoes'])} cenários',
        prob >= 80
            ? Tom.bom
            : prob >= 50
            ? Tom.atencao
            : Tom.ruim,
      ),
      Cartao(
        'Queda do VPL vs. base (VaR 95%)',
        brl(d['value_at_risk_95_rs']),
        'queda em relação ao cenário base, no percentil 5',
        Tom.atencao,
      ),
      Cartao(
        'Média dos VPLs',
        brl(d['media_vpl_rs']),
        '',
        _sinal(d['media_vpl_rs']),
      ),
      Cartao(
        'Espalhamento dos resultados (desvio padrão)',
        brl(d['desvio_padrao_rs']),
        '',
        Tom.info,
      ),
    ]),
    barras: [
      for (final f in faixas)
        Barra(
          brl(f['faixa_inicio']).replaceAll(',00', ''),
          cru(f['frequencia']),
          math.min(1, (numero(f['frequencia']) ?? 0) / maior),
          (numero(f['faixa_inicio']) ?? 0) < 0,
        ),
    ],
  );
}
