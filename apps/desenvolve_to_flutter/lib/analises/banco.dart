/// Leitura das análises de crédito: parecer pré-protocolo, socioambiental,
/// roteiro de agências, memorial, checklist de liberação, e-FNO e planilha.
/// Rótulos, critérios e ordem iguais aos da interface anterior.
library;

import 'formato.dart';
import 'leitura.dart';

ItemSelo _achado(Object? it, Tom tom) {
  if (it is! Map) return ItemSelo(texto(it), tom: tom);
  final m = mapa(it);
  return ItemSelo(
    texto(m['item']),
    tom: tom,
    detalhes: [
      if (texto(m['por_que_importa']).isNotEmpty) texto(m['por_que_importa']),
      if (texto(m['como_resolver']).isNotEmpty)
        'Como resolver: ${texto(m['como_resolver'])}',
    ],
  );
}

(String, Tom) _situacao(Map<String, dynamic> d) => switch (d['parecer']) {
  'seguir' => ('Seguir para a conferência pré-protocolo', Tom.bom),
  'travar' => ('Não avançar ainda', Tom.ruim),
  _ => ('Seguir com ressalvas', Tom.atencao),
};

/// A mesma situação no alto do Resultado, do memorial e da aba do banco: número
/// bom não vira conclusão enquanto houver bloqueador.
Paragrafo situacaoPreProtocolo(Map<String, dynamic> d) {
  final (rotulo, tom) = _situacao(d);
  final bloqueadores = [
    for (final b in lista(d['bloqueadores']))
      texto(b is Map ? mapa(b)['item'] : b),
  ];
  final docs = cru(
    numero(mapa(d['resumo'])['documentos_bloqueantes_total']) ?? 0,
  );
  return Paragrafo(
    [
      if (bloqueadores.isNotEmpty)
        'O que impede: ${bloqueadores.join('; ').replaceFirst(RegExp(r'\.+$'), '')}.',
      'Documentos que faltam para o protocolo: $docs.',
      'A lista completa está em “Leitura pré-protocolo”.',
    ].join('\n'),
    titulo: 'Situação pré-protocolo: $rotulo',
    tom: tom,
  );
}

List<Bloco> parecerDoBanco(Map<String, dynamic> d) {
  final (rotulo, tom) = _situacao(d);
  final docs = cru(
    numero(mapa(d['resumo'])['documentos_bloqueantes_total']) ?? 0,
  );
  ListaSelos simples(String titulo, String chave, int max) => ListaSelos(
    titulo,
    [for (final s in lista(d[chave]).take(max)) _achado(s, Tom.info)],
  );
  final blocos = <Bloco>[
    Paragrafo(
      '${lista(d['bloqueadores']).length} bloqueador(es) · '
      '${lista(d['verificacoes_prioritarias']).length} verificação(ões) '
      'prioritária(s) · ${lista(d['atencao_geral']).length} ponto(s) de '
      'atenção · $docs documento(s) bloqueante(s)',
      titulo: 'Leitura interna pré-protocolo — $rotulo',
      tom: tom,
    ),
    ListaSelos('Bloqueadores', [
      for (final a in lista(d['bloqueadores'])) _achado(a, Tom.ruim),
    ]),
    ListaSelos('Verificações prioritárias', [
      for (final a in lista(d['verificacoes_prioritarias']))
        _achado(a, Tom.atencao),
    ]),
    ListaSelos('Atenção geral', [
      for (final a in lista(d['atencao_geral'])) _achado(a, Tom.atencao),
    ]),
    simples('Documentos a providenciar', 'complementos_solicitados', 6),
    simples(
      'Perguntas prováveis na análise de crédito',
      'perguntas_cliente',
      5,
    ),
    simples(
      'Como melhorar antes da conferência final',
      'mitigacao_sugerida',
      99,
    ),
    Paragrafo(texto(d['disclaimer'])),
  ];
  return _semVazios(blocos);
}

List<Bloco> _semVazios(List<Bloco> blocos) => [
  for (final b in blocos)
    if (switch (b) {
      ListaSelos(:final itens) => itens.isNotEmpty,
      Paragrafo(:final texto, :final titulo) =>
        texto.isNotEmpty || titulo.isNotEmpty,
      _ => true,
    })
      b,
];

List<Bloco> socioambiental(Map<String, dynamic> d) {
  final r = mapa(d['resumo']);
  final de = mapa(d['derivado_de']);
  return _semVazios([
    Paragrafo(
      '${cru(r['restritivos_abertos'] ?? 0)} restritivo(s) em aberto · '
      '${cru(r['condicionais_abertos'] ?? 0)} condicional(is) em aberto · '
      'enquadramento: '
      '${texto(de['atividade_licenciamento'], 'exige_provavel').replaceAll('_', ' ')} · '
      'imóvel: ${texto(de['tipo_imovel'], 'nao_declarado').replaceAll('_', ' ')}',
      titulo: 'Pré-check socioambiental (referência interna)',
      tom: (numero(r['restritivos_abertos']) ?? 0) > 0 ? Tom.atencao : Tom.bom,
    ),
    ListaSelos('Critérios avaliados', [
      for (final c in lista(d['criterios']).map(mapa))
        ItemSelo(
          texto(c['titulo'], texto(c['codigo'])),
          selo:
              '${const {'ok': 'OK', 'atencao': 'ATENÇÃO', 'nao_verificado': 'NÃO VERIFICADO', 'nao_se_aplica': 'NÃO SE APLICA'}[c['status']] ?? 'PENDENTE'}'
              ' · ${texto(c['classe']).toUpperCase()}',
          tom: switch (c['status']) {
            'ok' => Tom.bom,
            'atencao' => Tom.ruim,
            'nao_se_aplica' => Tom.neutro,
            _ => Tom.atencao,
          },
          detalhes: [
            if (texto(c['detalhe']).isNotEmpty) texto(c['detalhe']),
            if (texto(c['onde_verificar']).isNotEmpty)
              'Onde verificar: ${texto(c['onde_verificar'])}',
            if (texto(c['fonte_legal']).isNotEmpty)
              'Fonte: ${texto(c['fonte_legal'])}',
          ],
        ),
    ]),
    Paragrafo(texto(d['disclaimer'])),
  ]);
}

List<Bloco> roteiroAgencias(Map<String, dynamic> d) {
  final trab = mapa(d['revisao_plano_e_processos_trabalhistas']);
  final cofre = mapa(d['cofre_acumulo_arquivos_obrigatorios']);
  final ciclo = mapa(d['fechamento_ciclo_tabela_inicial']);
  final proj = mapa(d['resumo_projeto']);
  final gar = mapa(d['cobertura_garantias_bancarias']);
  final inc = mapa(d['enquadramento_incentivos_estaduais_to']);
  final giro = mapa(d['ciclo_financeiro_capital_giro']);
  final prazo = mapa(d['auditoria_prazos_carencia_payback']);
  final ano70 = prazo['ano_atinge_70pct'];
  return _semVazios([
    Cartoes([
      Cartao(
        'Prontidão (índice interno TrioVia)',
        proj['score_prontidao_protocolo_0_100'] == null
            ? '—'
            : '${dec(proj['score_prontidao_protocolo_0_100'], 1)}/100',
        [
          texto(proj['faixa_prontidao_protocolo'])
              .replaceAll('_', ' ')
              .toLowerCase(),
          'sem valor oficial',
        ].where((s) => s.isNotEmpty).join(' · '),
        Tom.info,
      ),
      Cartao(
        'Folga de caixa tolerável (Bodmer)',
        pct(proj['folga_caixa_toleravel_bodmer_pct'], 1),
        '',
        Tom.info,
      ),
      Cartao(
        'Garantias reais',
        pct(gar['indice_cobertura_garantias_pct'] ?? 0, 1),
        'piso ${dec(gar['piso_normativo_fno_basa_pct'] ?? 130)}% '
            '${texto(mapa(gar['piso_por_linha'])['modalidade_linha'])}',
        gar['atende_piso_130pct'] == true ? Tom.bom : Tom.atencao,
      ),
      Cartao(
        'Ciclo da tabela inicial',
        '${cru(ciclo['etapas_concluidas'] ?? 0)}/${cru(ciclo['total_etapas'] ?? 5)} etapas',
        'acúmulo documental: ${cru(cofre['indice_acumulo_pct'] ?? 0)}% '
            '(${cru(cofre['total_ja_acumulados'] ?? 0)}/'
            '${cru(cofre['total_documentos_mapeados'] ?? 0)})',
        Tom.info,
      ),
    ]),
    ListaSelos(
      'Conformidade trabalhista e empregos '
      '(${cru(trab['empregos_diretos_formais'] ?? 0)} diretos + '
      '${cru(trab['empregos_indiretos_estimados_to1993'] ?? 0)} indiretos)',
      [
        for (final o in lista(trab['obrigacoes_trabalhistas']).map(mapa))
          ItemSelo(
            '${texto(o['codigo'])} — ${texto(o['titulo'])}',
            selo: texto(o['status']).replaceAll('_', ' '),
            tom: Tom.info,
            link: texto(o['url_emissao']),
          ),
      ],
    ),
    ListaSelos('Revisão preventiva do plano', [
      for (final p in lista(trab['pontos_revisao_plano']).map(mapa))
        ItemSelo(
          texto(p['eixo']),
          detalhes: [
            texto(p['diagnostico']),
            '→ ${texto(p['acao_recomendada'])}',
          ],
        ),
    ]),
    Paragrafo(
      [
        texto(
          mapa(trab['sensibilidade_solvencia_estresse'])['diagnostico_comite'],
        ),
        texto(gar['parecer_comite_garantias']),
        if (inc['elegivel_incentivo_estadual'] == true)
          'Incentivos fiscais TO '
              '(${lista(inc['programas_elegiveis']).join(' / ')}): tipologia '
              '${texto(inc['tipologia_pndr'])} · ICMS nominal '
              '${dec(inc['aliquota_icms_nominal_pct'] ?? 18, 1)}% → carga '
              'efetiva ${dec(inc['aliquota_efetiva_recomendada_pct'] ?? 2, 1)}% '
              '(${brl(inc['economia_icms_anual_estimada_rs'])}/ano).',
        if (texto(giro['ncg_ano1_fmt']).isNotEmpty)
          'Ciclo financeiro: NCG Ano 1 ${texto(giro['ncg_ano1_fmt'])} → '
              'maturidade ${texto(giro['ncg_maturidade_fmt'])} '
              '(${dec(giro['dias_faturamento_cobertos_ano1'] ?? 0, 1)} dias de '
              'faturamento · ciclo ${dec(giro['ciclo_financeiro_dias'] ?? 0, 1)}d).',
        if (texto(prazo['status_auditoria_prazos']).isNotEmpty)
          'Carência ${dec(prazo['carencia_meses'] ?? 0, 0)}m vs. ramp-up 70% '
              '(${ano70 == null ? 'N/A' : 'Ano ${cru(ano70)}'}) · payback '
              '${dec(prazo['payback_descontado_anos'] ?? 0)}a vs. prazo total '
              '${dec(prazo['prazo_total_financiamento_anos'] ?? 0, 1)}a (folga '
              '${dec(prazo['folga_quitacao_anos'] ?? 0)}a).',
      ].where((s) => s.isNotEmpty).join('\n'),
      titulo: 'Leitura interna pré-protocolo',
    ),
    ListaSelos('Roteiro das agências competentes', [
      for (final a in lista(d['roteiro_agencias_competentes']).map(mapa))
        ItemSelo(
          'Passo ${cru(a['ordem'])} — ${texto(a['entidade_competente'])}',
          detalhes: [
            'Onde ir: ${texto(a['onde_ir'])} · Quem procurar: '
                '${texto(a['quem_procurar'])}',
            'Demanda: ${texto(a['demanda_a_resolver'])}',
            'Saída exigida: ${texto(a['comprovante_saida'])}',
          ],
        ),
    ]),
  ]);
}

/// A Carta Consulta declara só a parte a realizar; o investimento total soma o
/// terreno que já é do projeto e o giro do dia a dia. Os dois números saem
/// juntos, para um não parecer erro do outro.
String partesDaCarta(Map<String, dynamic> r) =>
    'Itens a realizar que vão na carta: '
    '${brl(mapa(r['resumo_investimento'])['carta_consulta_total_rs'])}. '
    'Investimento total do projeto: '
    '${brl(mapa(r['usos_e_fontes'])['usos_total_rs'])}. Crédito pedido: '
    '${brl(mapa(r['usos_e_fontes'])['financiamento_fomento_rs'])}.';

List<Bloco> memorial(Map<String, dynamic> d) {
  final fora = lista(d['leaks']).length;
  final soltos = lista(d['unresolved']);
  return [
    for (final s in lista(d['secoes_renderizadas']).map(mapa))
      Paragrafo(texto(s['texto']), titulo: texto(s['titulo'])),
    Paragrafo(
      '${lista(d['bindings']).length} cifras ligadas ao cálculo real · '
      '$fora cifra(s) fora do cálculo'
      '${soltos.isEmpty ? '' : ' · não resolvidos: ${soltos.join(', ')}'}',
      tom: fora == 0 && soltos.isEmpty ? Tom.bom : Tom.atencao,
    ),
  ];
}

List<Bloco> orientacoes(Map<String, dynamic> d) {
  final prog = mapa(d['progresso']);
  ItemSelo item(Object? o, String selo, Tom tom) {
    final m = mapa(o);
    return ItemSelo(
      texto(m['titulo']),
      selo: selo,
      tom: tom,
      detalhes: [
        for (final k in const ['detalhe', 'por_que'])
          if (texto(m[k]).isNotEmpty) texto(m[k]),
        if (texto(m['o_que_fazer']).isNotEmpty)
          'O que fazer: ${texto(m['o_que_fazer'])}',
        if (texto(m['documento']).isNotEmpty)
          'Documento: ${texto(m['documento'])}',
      ],
    );
  }

  return _semVazios([
    ListaSelos(
      'Orientações do cálculo — ${cru(prog['preenchidos'] ?? 0)}/'
      '${cru(prog['total'] ?? 0)} dados essenciais',
      [
        for (final a in lista(d['alertas_integridade']))
          item(a, 'ATENÇÃO', Tom.ruim),
        for (final a in lista(d['insights'])) item(a, 'PENDENTE', Tom.atencao),
        for (final a in lista(d['insights_kpi']))
          item(a, 'INDICADOR', Tom.info),
      ],
    ),
    Paragrafo(texto(d['resumo'])),
  ]);
}

// ---------------------------------------------------------------------------
// Documentos & Liberação
// ---------------------------------------------------------------------------

const _statusDoc = {
  'gerado': ('GERADO AUTO', Tom.bom),
  'informado': ('INFORMADO', Tom.info),
  'pendente': ('PENDENTE', Tom.atencao),
  'condicional': ('CONDICIONAL', Tom.info),
};

ItemSelo _doc(String status, String titulo, String porque, [String link = '']) {
  final (selo, tom) = _statusDoc[status]!;
  return ItemSelo(titulo, selo: selo, tom: tom, detalhes: [porque], link: link);
}

List<Bloco> liberacao(Map<String, dynamic> r, Map<String, dynamic> insumos) {
  final ind = mapa(r['indicadores_viabilidade']);
  final solv = mapa(r['solvencia_bancaria']);
  final enq = mapa(r['enquadramento_e_financiadores']);
  final uf = mapa(r['usos_e_fontes']);
  final split = mapa(r['usos_fontes_split_realizado']);
  final vpl = numero(ind['vpl_liquido_12aa_rs']);
  final piso = pisoIcsd(solv);
  final icsd =
      numero(mapa(solv['politica'])['dscr_minimo_observado']) ??
      numero(solv['media_icsd_cfads']);
  final documento = texto(insumos['cnpj_ou_cpf'])
      .replaceAll(RegExp('[^0-9A-Za-z]'), '')
      .length;
  final garantias = lista(insumos['garantias_oferecidas']).join('; ');
  final terreno = numero(split['usos_realizado_rs']) ?? 0;
  final aporte = numero(uf['recursos_proprios_rs']) ?? 0;
  final industrial = RegExp(
    'agr|ind|agro',
    caseSensitive: false,
  ).hasMatch(texto(insumos['setor']));
  final vplOk = vpl != null && vpl > 0;
  final icsdOk = icsd != null && icsd >= piso;
  final fecha =
      ((numero(uf['usos_total_rs']) ?? 0) -
              (numero(uf['fontes_total_rs']) ?? 0))
          .abs() <
      0.01;

  final s1 = [
    _doc(
      documento >= 11 ? 'informado' : 'pendente',
      'CPF ou CNPJ ativo do proponente',
      'Identificação fiscal — obrigatória em todas as linhas (FNO, BNDES, '
          'Pronampe). ${documento >= 11 ? 'Informado no projeto.' : 'Informe nos dados do projeto.'}',
    ),
    _doc(
      'pendente',
      'Certidões negativas: FGTS, RF/PGFN, Justiça do Trabalho, estadual '
          '(SEFAZ-TO)',
      'Providenciar em órgãos oficiais — padrão exigido por banco público '
          'antes da contratação.',
    ),
    _doc(
      'pendente',
      'Comprovante de endereço, estado civil e documentos dos sócios',
      'Básico cadastral para abertura de ficha no agente financeiro.',
    ),
  ];
  final s2 = [
    _doc(
      'gerado',
      'Carta Consulta ao agente financeiro (FNO/BASA)',
      'Minuta gerada pela plataforma para conferência. '
          '${partesDaCarta(r)}',
    ),
    _doc(
      'gerado',
      'Projeto Definitivo — 22 seções técnicas (DRE, fluxo de caixa, NCG, '
          'ICSD)',
      'Minuta para conferência, emitida pela equipe em “Acesso da '
          'equipe”.',
    ),
    _doc(
      'gerado',
      'Orçamento discriminado de investimento (CAPEX) e cronograma '
          'físico-financeiro',
      'Derivado dos itens de investimento — conferível item a item.',
    ),
    _doc(
      industrial ? 'pendente' : 'condicional',
      'Licenciamento ambiental (Naturatins/SEMAD-TO) e alvarás de '
          'funcionamento',
      'Obrigatório para agroindústria/indústria conforme potencial poluidor; '
          'verificar classificação municipal.',
    ),
    _doc(
      terreno > 0 ? 'informado' : 'pendente',
      'Titularidade/posse do imóvel ou contrato de arrendamento rural',
      terreno > 0
          ? 'Investimento já realizado: ${brl(terreno)} — anexar matrícula do '
                'imóvel.'
          : 'Necessário para lastro de garantia e sede do empreendimento.',
    ),
  ];
  final s3 = [
    _doc(
      aporte > 0 ? 'gerado' : 'pendente',
      'Comprovação de contrapartida (aporte próprio)',
      aporte > 0
          ? 'Recursos próprios calculados: ${brl(aporte)} — comprovar origem '
                'dos recursos.'
          : 'Nenhum aporte próprio no Usos & Fontes — linhas exigem '
                'participação mínima.',
    ),
    _doc(
      garantias.isNotEmpty ? 'informado' : 'pendente',
      'Garantias oferecidas (real, fiduciária, aval ou FGO)',
      garantias.isNotEmpty
          ? 'Declaradas: ${garantias.length > 100 ? garantias.substring(0, 100) : garantias}'
          : 'Descreva as garantias nos ajustes técnicos (campo Garantias) — '
                'exigidas pelo agente.',
    ),
    _doc(
      'pendente',
      'Movimentação bancária / faturamento dos últimos 12 meses',
      'Para empresas em operação; startups apresentam projeções (já '
          'geradas).',
    ),
  ];
  final s4 = [
    for (final l in lista(enq['linhas_elegiveis']).map(mapa))
      _doc(
        'gerado',
        texto(l['linha'], 'Linha de crédito'),
        [
          if (texto(l['amparo_legal']).isNotEmpty) texto(l['amparo_legal']),
          'teto financiável '
              '${l['teto_financiavel_pct'] == null ? '—' : '${cru(l['teto_financiavel_pct'])}%'}',
          if (lista(l['garantias_aceitas']).isNotEmpty)
            'garantias: ${lista(l['garantias_aceitas']).join(', ')}',
        ].join(' · '),
        texto(l['url_fonte']),
      ),
    _doc(
      'gerado',
      'Enquadramento calculado',
      '${texto(enq['enquadramento_societario_tributario'], '—')} · '
          '${texto(enq['classificacao_bndes'], '—')} · '
          '${texto(enq['fundo_constitucional_competente'], '—')} via '
          '${texto(enq['instituicao_gestora_regional'], '—')}',
    ),
    _doc(
      'condicional',
      'PROSPERAR / PROINDÚSTRIA (incentivos TO)',
      'Incentivos fiscais estaduais — compatíveis com crédito bancário; '
          'requerem projeto aprovado e contrapartida documentada.',
    ),
  ];
  final pendentes = [
    ...s1,
    ...s2,
    ...s3,
  ].where((i) => i.selo == 'PENDENTE').length;
  final (veredicto, tom) = !vplOk
      ? ('NÃO RECOMENDADO NESTA LEITURA INTERNA', Tom.ruim)
      : !icsdOk || pendentes > 0
      ? (
          'CONFERÊNCIA CONDICIONADA — $pendentes pendência(s) documental(is)'
              '${icsdOk ? '' : ' + ICSD abaixo do piso'}',
          Tom.atencao,
        )
      : ('MINUTA PARA CONFERÊNCIA — SEM PENDÊNCIAS NA LISTA INTERNA', Tom.bom);
  Tom t(bool ok) => ok ? Tom.bom : Tom.ruim;
  return [
    Paragrafo('', titulo: veredicto, tom: tom),
    Cartoes([
      Cartao('VPL > 0', vpl == null ? '—' : brl(vpl), '', t(vplOk)),
      Cartao(
        'ICSD ≥ ${dec(piso)}x',
        icsd == null ? '—' : '${dec(icsd)}x',
        'mínimo observado no contrato',
        t(icsdOk),
      ),
      Cartao(
        'Usos = Fontes',
        fecha ? 'equilibrado' : 'divergente',
        '',
        t(fecha),
      ),
      Cartao('Documentos pendentes', '$pendentes', '', t(pendentes == 0)),
    ]),
    ListaSelos('1. Identificação do proponente', s1),
    ListaSelos('2. Do empreendimento', s2),
    ListaSelos('3. Financeiro e garantias', s3),
    ListaSelos('4. Enquadramento nas linhas de crédito', s4),
  ];
}

/// Documentos exigidos por linha elegível (`/documentos/checklist`).
List<Bloco> documentosPorLinha(
  Map<String, dynamic> checklist,
  Map<String, dynamic> r,
) {
  const mapaLinhas = {
    'fno': 'fno_basa',
    'fco': 'fco',
    'fne': 'fne',
    'bndes|finame': 'bndes',
    'pronampe': 'pronampe',
    'finep|inovacred': 'finep_inovacred',
  };
  final chaves = <String>{
    for (final l in lista(
      mapa(r['enquadramento_e_financiadores'])['linhas_elegiveis'],
    ))
      for (final e in mapaLinhas.entries)
        if (RegExp(
          e.key,
          caseSensitive: false,
        ).hasMatch(texto(mapa(l)['linha'])))
          e.value,
  };
  final porLinha = {
    for (final c in lista(checklist['checklist']).map(mapa))
      texto(c['linha']): c,
  };
  return [
    for (final k in chaves)
      if (porLinha[k] case final c?) ...[
        () {
          final docs = lista(c['documentos']).map(mapa).toList();
          final trava = [
            for (final d in docs)
              if (d['bloqueia_protocolo'] == true) d,
          ];
          final outros = [
            for (final d in docs)
              if (d['bloqueia_protocolo'] != true) d,
          ];
          return Tabela(
            '${texto(c['nome'])} — ${trava.length} docs bloqueantes · '
            '${cru(c['total_documentos'])} no total',
            const ['Fase', 'Documento', 'Órgão', 'Base legal'],
            [
              for (final d in [...trava, ...outros])
                Linha([
                  texto(d['fase']),
                  texto(d['doc']),
                  texto(d['orgao_emissor'], '—'),
                  texto(d['base_legal'], '—'),
                ], forte: d['bloqueia_protocolo'] == true),
            ],
            nota:
                'Gestor: ${texto(c['gestor'])}. Em negrito, os documentos que '
                'impedem o protocolo.',
          );
        }(),
        if (lista(c['fontes_oficiais']).isNotEmpty)
          ListaSelos('Fontes oficiais e modelos — ${texto(c['nome'])}', [
            for (final f in lista(c['fontes_oficiais']).map(mapa))
              ItemSelo(
                texto(f['titulo']),
                selo: texto(f['tipo']),
                tom: Tom.info,
                detalhes: [
                  if (texto(f['contem']).isNotEmpty) texto(f['contem']),
                ],
                link: texto(f['url']),
              ),
          ]),
      ],
  ];
}

// ---------------------------------------------------------------------------
// e-FNO e planilha
// ---------------------------------------------------------------------------

List<Bloco> checklistEfno(Map<String, dynamic> chk) {
  final r = mapa(chk['resumo']);
  return [
    Paragrafo(
      '${cru(r['ok'] ?? 0)} ok · ${cru(r['atencao'] ?? 0)} com atenção · '
      '${cru(r['pendente'] ?? 0)} pendentes',
      titulo: r['apto_protocolo'] == true
          ? 'Sem pendências na conferência interna'
          : 'Pendências na conferência interna',
      tom: r['apto_protocolo'] == true ? Tom.bom : Tom.atencao,
    ),
    for (final g in lista(chk['grupos']).map(mapa))
      ListaSelos(texto(g['titulo'], texto(g['grupo'], texto(g['nome']))), [
        for (final it in lista(g['itens']).map(mapa))
          ItemSelo(
            texto(it['rotulo']),
            selo: switch (it['status']) {
              'ok' => 'OK',
              'atencao' => 'ATENÇÃO',
              _ => 'PENDENTE',
            },
            tom: switch (it['status']) {
              'ok' => Tom.bom,
              'atencao' => Tom.atencao,
              _ => Tom.ruim,
            },
            detalhes: [
              if (texto(it['detalhe']).isNotEmpty) texto(it['detalhe']),
            ],
          ),
      ]),
  ];
}

List<Bloco> ancorasPlanilha(Map<String, dynamic> d) => [
  ListaSelos('Células-Âncora e Pontes Recalculadas pelo Motor', [
    for (final e in mapa(d['celulas_ancora']).entries)
      ItemSelo(
        '${e.key} — ${texto(mapa(e.value)['nome'])}',
        selo: texto(mapa(e.value)['status']).contains('Corrigida')
            ? 'ANOMALIA CORRIGIDA'
            : 'RECALCULADA',
        tom: Tom.bom,
        detalhes: [
          texto(mapa(e.value)['papel']),
          texto(mapa(e.value)['status']),
        ],
      ),
  ]),
];

List<Bloco> secaoPlanilha(Map<String, dynamic> s) {
  final entradas = lista(s['inputs_humanos_mvps']);
  final anomalias = lista(s['anomalias_relacionadas']);
  return [
    Paragrafo(
      [
        texto(s['descricao']),
        'Âncoras: ${lista(s['celulas_ancora']).join(', ')}',
        'Entradas: ${entradas.isEmpty ? 'Nenhum (100% derivado do cálculo)' : entradas.join(', ')}',
        'Resultados: ${lista(s['kpis_produzidos']).join(', ')}',
      ].join('\n'),
      titulo: 'Seção ${cru(s['numero'])} de 14 — ${texto(s['titulo'])}',
    ),
    if (anomalias.isNotEmpty)
      Paragrafo(
        anomalias.map((a) => '• $a').join('\n'),
        titulo: 'Anomalia na planilha legada',
        tom: Tom.atencao,
      ),
    Paragrafo(
      texto(s['explicacao_didatica']),
      titulo: 'O que esta seção mostra',
      tom: Tom.info,
    ),
  ];
}
