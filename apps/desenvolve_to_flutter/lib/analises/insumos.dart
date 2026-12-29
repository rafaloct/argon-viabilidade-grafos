/// Formulário do projeto e montagem dos insumos enviados ao motor.
///
/// Espelha `getSimulatorInputs()` da interface anterior campo a campo — os
/// mesmos valores digitados têm de gerar o mesmo pedido, e portanto o mesmo
/// resultado. `test/paridade_legado_test.dart` confere isso com pedidos reais
/// gravados do legado.
library;

import 'formato.dart';

class ItemInvestimento {
  ItemInvestimento({
    this.categoria = 'maquinas_equipamentos',
    this.descricao = '',
    this.quantidade = '1',
    this.valor = '',
  });

  String categoria;
  String descricao;
  String quantidade;
  String valor;
}

class ItemPessoal {
  ItemPessoal({
    this.funcao = '',
    this.tipo = 'MOD',
    this.quantidade = '1',
    this.salario = '',
  });

  String funcao;
  String tipo;
  String quantidade;
  String salario;
}

/// Números que continuam iguais aos do exemplo. A tela abre preenchida, então
/// um clique já dá resultado: quem lê precisa saber de quem são os números.
List<String> iguaisAoExemplo(Map<String, dynamic> insumos) {
  final exemplo = Formulario().insumos();
  return [
    for (final (chave, nome) in const [
      ('capacidade_instalada_anual_kg', 'quantidade por ano'),
      ('preco_venda_principal_kg', 'preço de venda'),
      ('preco_materia_prima_kg', 'custo da matéria-prima'),
      ('obras_civis_total_rs', 'obras'),
      ('maquinas_equipamentos_total_rs', 'máquinas'),
      ('moveis_utensilios_total_rs', 'móveis'),
      ('terreno_realizado_rs', 'terreno'),
    ])
      if (insumos[chave] == exemplo[chave]) nome,
  ];
}

const pedeRegime = 'Escolha o regime tributário para calcular.';

/// O motor só tem o Anexo II do Simples e não tem ISS: quem não é indústria
/// precisa saber antes de calcular.
String avisoDoRegime(String setor, String regime) => switch ((setor, regime)) {
  ('SERVICOS', 'simples_anexo_ii') =>
    'Serviços: o cálculo não tem ISS nem os Anexos III, IV e V do Simples, '
        'usados por serviço.',
  ('SERVICOS', 'lucro_presumido') =>
    'Serviços: o cálculo não tem ISS e usa no Presumido a base de 32% da '
        'receita, a dos serviços em geral. Alguns têm base menor: confirme com '
        'o contador.',
  ('SERVICOS', _) => 'Serviços: o cálculo não tem ISS.',
  ('COMERCIO', 'simples_anexo_ii') =>
    'Comércio: o cálculo só tem o Anexo II do Simples, o da indústria. '
        'Comércio usa o Anexo I.',
  _ => '',
};

/// Valores digitados, com as mesmas chaves (ids) do formulário anterior.
class Formulario {
  Formulario() : campos = {...exemplo};

  /// Exemplo sintético: mesmos números do modelo de referência, sem o nome de
  /// empresa que aparecia no formulário anterior.
  static const exemplo = <String, String>{
    'razaoSocial': 'Projeto de exemplo',
    'cnpjCpf': '',
    'produtoPrincipal': 'Charque (kg)',
    'subprodutoNome': 'Ossos (kg)',
    'precoVendaSubproduto': '0,05',
    'municipio': 'Palmas',
    'setor': 'INDUSTRIA',
    'vetor2045': 'TO2045_DIVERSIFICACAO_SOFISTICACAO',
    'programaFomento': 'FNO',
    // Vazio: ninguém escolheu. Nem o exemplo calcula sem a escolha.
    'regimeTributario': '',
    'regimeConsumo': 'legado',
    'produtoCestaBasica': 'auto',
    'metodoTma': 'fixo',
    'proLaboreClassificacao': 'variavel',
    'csllEmCaixa': '',
    'icmsCreditoDetalhado': '',
    'cnaePrincipal': '',
    'maquinas': '78623,50',
    'obras': '134221,86',
    'moveis': '8064',
    'terrenoRealizado': '18000',
    'pctFinanciamento': '80',
    'taxaJuros': '8',
    'pctGiroAssociado': '30',
    'capacidade': '2000000',
    'precoMP': '1',
    'coefMP': '1,54',
    'precoVenda': '2,20',
    'aliquotaICMS': '17',
    'aliquotaPIS': '2,65',
    'aplicarIcmsSt': '',
    'pctVendasInterestaduais': '30',
    'mvaAjustadaPct': '',
    'aliquotaIcmsInternaDestino': '',
    'aliquotaIcmsInterestadual': '4',
    'utilidadesAdicionais': '',
    'dataDocumento': '',
    'garantiasBancarias': '',
    'socioTipoImovel': '',
    'socioPossuiCar': '',
    'socioEmbargos': '',
    'socioLicenca': '',
  };

  final Map<String, String> campos;
  final List<ItemInvestimento> itens = [];
  final List<ItemPessoal> pessoal = [];

  /// O que o modelo informa e o formulário não mostra: folha, energia, prazos,
  /// imposto. Sem isto, valiam os números do charque para qualquer produto.
  final Map<String, dynamic> doModelo = {};

  String operator [](String id) => campos[id] ?? '';
  void operator []=(String id, String valor) => campos[id] = valor;

  bool marcado(String id) => this[id] == 'sim';

  double _n(String id, [double padrao = 0]) {
    final v = lerNumero(this[id]);
    // Igual ao legado (`valor || padrao`): zero também cai no padrão.
    return v == null || v == 0 ? padrao : v;
  }

  /// Percentual do campo. Se ele ainda é o do modelo, vale o do modelo, até
  /// quando é zero: tilápia e gado não pagam ICMS, e zero virava 17%.
  double _pct(String id, double padrao, String chave) {
    final digitado = lerNumero(this[id]);
    final modelo = numero(doModelo[chave]);
    if (digitado != null &&
        modelo != null &&
        (digitado / 100 - modelo).abs() < 1e-9) {
      return modelo;
    }
    return _n(id, padrao) / 100;
  }

  Map<String, dynamic> insumos() {
    final i = <String, dynamic>{
      ...doModelo,
      'razao_social': this['razaoSocial'],
      'cnpj_ou_cpf': this['cnpjCpf'],
      'produto_principal': this['produtoPrincipal'],
      'subproduto_nome': this['subprodutoNome'],
      'preco_venda_subproduto_kg': _n('precoVendaSubproduto'),
      'municipio': this['municipio'],
      'uf': 'TO',
      'setor': this['setor'],
      'vetor_tocantins_2045_code': this['vetor2045'],
      'maquinas_equipamentos_total_rs': _n('maquinas'),
      'obras_civis_total_rs': _n('obras'),
      'moveis_utensilios_total_rs': _n('moveis'),
      'terreno_realizado_rs': _n('terrenoRealizado'),
      'capacidade_instalada_anual_kg': _n('capacidade'),
      'preco_venda_principal_kg': _n('precoVenda'),
      'preco_materia_prima_kg': _n('precoMP'),
      'pct_financiamento_fomento': _pct(
        'pctFinanciamento',
        80,
        'pct_financiamento_fomento',
      ),
      'taxa_juros_anual_pos_carencia': _pct(
        'taxaJuros',
        8,
        'taxa_juros_anual_pos_carencia',
      ),
      'pct_capital_giro_associado': _pct(
        'pctGiroAssociado',
        30,
        'pct_capital_giro_associado',
      ),
      'coef_materia_prima_por_kg': _n('coefMP', 1.54),
      'aliquota_icms_vendas': _pct('aliquotaICMS', 17, 'aliquota_icms_vendas'),
      'aliquota_pis_cofins_vendas': _pct(
        'aliquotaPIS',
        2.65,
        'aliquota_pis_cofins_vendas',
      ),
    };

    // Opcionais: só viajam quando diferem do padrão do motor.
    void seDiferente(String id, String padrao, String chave) {
      if (this[id] != padrao) i[chave] = this[id];
    }

    // Sempre vai no pedido, e fica guardado com o projeto salvo.
    if (this['regimeTributario'].isNotEmpty) {
      i['regime_tributario'] = this['regimeTributario'];
    }
    seDiferente('regimeConsumo', 'legado', 'regime_consumo');
    if (this['produtoCestaBasica'] != 'auto') {
      i['produto_cesta_basica'] = this['produtoCestaBasica'] == 'sim';
    }
    seDiferente('metodoTma', 'fixo', 'metodo_tma');
    seDiferente(
      'proLaboreClassificacao',
      'variavel',
      'pro_labore_classificacao',
    );
    if (marcado('csllEmCaixa')) i['csll_em_caixa'] = true;
    if (marcado('icmsCreditoDetalhado')) i['icms_credito_detalhado'] = true;
    if (_n('utilidadesAdicionais') > 0) {
      i['outros_indiretos_adicionais_anual_rs'] = _n('utilidadesAdicionais');
    }

    if (marcado('aplicarIcmsSt')) {
      i['aplicar_icms_st'] = true;
      i['pct_vendas_interestaduais'] = _n('pctVendasInterestaduais') / 100;
      final mva = lerNumero(this['mvaAjustadaPct']);
      if (mva != null) i['mva_ajustada_pct'] = mva / 100;
      final destino = lerNumero(this['aliquotaIcmsInternaDestino']);
      if (destino != null) i['aliquota_icms_interna_destino'] = destino / 100;
      i['aliquota_icms_interestadual'] =
          (lerNumero(this['aliquotaIcmsInterestadual']) ?? 4) / 100;
      final cnae = this['cnaePrincipal'].trim();
      if (cnae.isNotEmpty) i['cnae_principal'] = cnae;
    }

    seDiferente('programaFomento', 'FNO', 'programa_fomento');
    if (this['dataDocumento'].isNotEmpty) {
      i['data_documento'] = this['dataDocumento'];
    }
    final garantias = [
      for (final g in this['garantiasBancarias'].split(';'))
        if (g.trim().isNotEmpty) g.trim(),
    ];
    if (garantias.isNotEmpty) i['garantias_oferecidas'] = garantias;

    double n(String t) => lerNumero(t) ?? 0;
    final investimento = [
      for (final x in itens)
        if (x.descricao.trim().isNotEmpty || n(x.valor) > 0)
          {
            'categoria': x.categoria,
            'descricao': x.descricao.trim(),
            'quantidade': n(x.quantidade),
            'valor_unitario': n(x.valor),
          },
    ];
    if (investimento.isNotEmpty) i['itens_investimento'] = investimento;
    final quadro = [
      for (final p in pessoal)
        if (p.funcao.trim().isNotEmpty || n(p.salario) > 0)
          {
            'funcao': p.funcao.trim(),
            'quantidade': n(p.quantidade),
            'salario_mensal': n(p.salario),
            'tipo': p.tipo,
          },
    ];
    if (quadro.isNotEmpty) i['quadro_pessoal'] = quadro;

    // Autodeclaração: "não sei" omite a resposta, nunca vira "não".
    final socio = <String, dynamic>{
      if (this['socioTipoImovel'].isNotEmpty)
        'tipo_imovel': this['socioTipoImovel'],
      for (final (id, chave) in const [
        ('socioPossuiCar', 'possui_car'),
        ('socioEmbargos', 'embargos_conhecidos'),
        ('socioLicenca', 'possui_licenca_ambiental'),
      ])
        if (this[id].isNotEmpty) chave: this[id] == 'sim',
    };
    if (socio.isNotEmpty) i['socioambiental'] = socio;
    return i;
  }

  /// Mensagem do primeiro dado que impede o cálculo; `null` se está tudo certo.
  /// As mesmas exigências dos passos 2 e 3 da trilha anterior.
  String? pendencia() {
    if (this['regimeTributario'].isEmpty) return pedeRegime;
    if (this['razaoSocial'].trim().isEmpty) {
      return 'Informe o nome do projeto ou da empresa.';
    }
    if (this['produtoPrincipal'].trim().isEmpty) {
      return 'Informe o que você produz.';
    }
    for (final (id, nome) in const [
      ('capacidade', 'a quantidade vendida por ano'),
      ('precoVenda', 'o preço de venda'),
      ('precoMP', 'o custo da matéria-prima'),
      ('coefMP', 'o coeficiente de matéria-prima'),
      ('precoVendaSubproduto', 'o preço do subproduto'),
      ('obras', 'o custo das obras'),
      ('maquinas', 'o custo das máquinas'),
      ('moveis', 'o custo dos móveis'),
      ('terrenoRealizado', 'o valor do terreno'),
      ('pctFinanciamento', 'o percentual financiado'),
      ('taxaJuros', 'os juros'),
      ('pctGiroAssociado', 'o giro associado'),
      ('aliquotaICMS', 'a alíquota de ICMS'),
      ('aliquotaPIS', 'a alíquota de PIS/COFINS'),
    ]) {
      final t = this[id].trim();
      if (t.isEmpty) continue;
      final v = lerNumero(t);
      if (v == null) return 'Confira $nome: "$t" não é um número.';
      if (v < 0) return 'Confira $nome: o valor não pode ser negativo.';
    }
    if (_n('capacidade') <= 0) {
      return 'Informe a quantidade vendida por ano (maior que zero).';
    }
    if (_n('precoVenda') <= 0) {
      return 'Informe o preço de venda (maior que zero).';
    }
    final temItem = itens.any(
      (x) => (lerNumero(x.quantidade) ?? 0) * (lerNumero(x.valor) ?? 0) > 0,
    );
    if (_n('obras') + _n('maquinas') + _n('moveis') <= 0 && !temItem) {
      return 'Informe ao menos um valor de investimento (obras, máquinas ou '
          'móveis).';
    }
    return null;
  }

  /// Campos em que zero foi digitado mas o motor usa o valor padrão.
  List<String> zerosTrocadosPeloPadrao() => [
    for (final (id, nome, padrao) in const [
      ('pctFinanciamento', 'financiamento', '80%'),
      ('taxaJuros', 'juros', '8%'),
      ('pctGiroAssociado', 'giro associado', '30%'),
      ('coefMP', 'coeficiente de matéria-prima', '1,54'),
      ('aliquotaICMS', 'ICMS', '17%'),
      ('aliquotaPIS', 'PIS/COFINS', '2,65%'),
    ])
      if (lerNumero(this[id]) == 0 &&
          !(id == 'aliquotaICMS' &&
              numero(doModelo['aliquota_icms_vendas']) == 0))
        '$nome ($padrao)',
  ];

  /// Preenche o formulário com um modelo de `/presets/to`, como a trilha
  /// anterior: só os campos que ela preenchia, os demais ficam como estão.
  void aplicarModelo(Map<String, dynamic> modelo) {
    final i = mapa(modelo['inputs']);
    void t(String id, Object? v) {
      if (texto(v).isNotEmpty) this[id] = texto(v);
    }

    // Projeto novo: documento, garantias, ajustes, orçamento e equipe do
    // anterior não podem seguir valendo por baixo do modelo escolhido.
    campos
      ..clear()
      ..addAll(exemplo);
    itens.clear();
    pessoal.clear();
    doModelo
      ..clear()
      ..addAll(i);
    // O regime tributário do modelo não passa: a escolha é da pessoa.
    doModelo.remove('regime_tributario');
    final consumo = texto(doModelo.remove('regime_consumo'));
    if (consumo.isNotEmpty) this['regimeConsumo'] = consumo;
    void taxa(String id, String chave) {
      final n = numero(i[chave]);
      if (n != null) this[id] = cru(double.parse((n * 100).toStringAsFixed(4)));
    }

    taxa('taxaJuros', 'taxa_juros_anual_pos_carencia');
    taxa('pctFinanciamento', 'pct_financiamento_fomento');
    taxa('pctGiroAssociado', 'pct_capital_giro_associado');
    taxa('aliquotaICMS', 'aliquota_icms_vendas');
    taxa('aliquotaPIS', 'aliquota_pis_cofins_vendas');

    // O que o modelo não informa vira zero (ou 1, no coeficiente): nada do
    // projeto anterior sobra sem a pessoa ver.
    void v(String id, String chave, [String ausente = '0']) {
      final n = numero(i[chave]);
      this[id] = n == null ? ausente : cru(n);
    }

    t('razaoSocial', i['razao_social'] ?? modelo['nome']);
    t('municipio', i['municipio']);
    t('setor', texto(i['setor'] ?? modelo['setor']).toUpperCase());
    t('produtoPrincipal', i['produto_principal']);
    t('vetor2045', i['vetor_tocantins_2045_code']);
    v('capacidade', 'capacidade_instalada_anual_kg');
    v('precoVenda', 'preco_venda_principal_kg');
    v('precoMP', 'preco_materia_prima_kg');
    v('coefMP', 'coef_materia_prima_por_kg', '1');
    v('obras', 'obras_civis_total_rs');
    v('maquinas', 'maquinas_equipamentos_total_rs');
    v('moveis', 'moveis_utensilios_total_rs');
    v('terrenoRealizado', 'terreno_realizado_rs');
    this['subprodutoNome'] = texto(i['subproduto_nome']);
    this['precoVendaSubproduto'] = this['subprodutoNome'].isEmpty
        ? '0'
        : cru(numero(i['preco_venda_subproduto_kg']) ?? 0.05);
  }

  /// Grava um cenário do "E se…?" nos campos, como `applyWhatIf` fazia.
  void aplicarCenario({
    required double preco,
    required double capacidade,
    required double custoMp,
    required double capex,
    required double financiamento,
  }) {
    // Sem resíduo binário (2,2 × 1,1 = 2,4200000000000004) no campo.
    String x(String t, double porcento) => cru(
      double.parse(
        ((lerNumero(t) ?? 0) * porcento / 100).toStringAsPrecision(12),
      ),
    );
    this['precoVenda'] = x(this['precoVenda'], preco);
    this['capacidade'] = x(this['capacidade'], capacidade);
    this['precoMP'] = x(this['precoMP'], custoMp);
    for (final id in const [
      'obras',
      'maquinas',
      'moveis',
      'terrenoRealizado',
    ]) {
      this[id] = x(this[id], capex);
    }
    for (final i in itens) {
      i.valor = x(i.valor, capex);
    }
    this['pctFinanciamento'] = cru(financiamento);
  }
}

/// Cenário do "E se…?": multiplica os insumos-base pelos controles (em %).
Map<String, dynamic> cenarioESe(
  Map<String, dynamic> base, {
  required double preco,
  required double capacidade,
  required double custoMp,
  required double capex,
  required double financiamento,
}) {
  double b(String k) => numero(base[k]) ?? 0;
  return {
    ...base,
    'preco_venda_principal_kg': b('preco_venda_principal_kg') * (preco / 100),
    'capacidade_instalada_anual_kg':
        b('capacidade_instalada_anual_kg') * (capacidade / 100),
    'preco_materia_prima_kg': b('preco_materia_prima_kg') * (custoMp / 100),
    for (final k in const [
      'obras_civis_total_rs',
      'maquinas_equipamentos_total_rs',
      'moveis_utensilios_total_rs',
      'terreno_realizado_rs',
    ])
      if (base.containsKey(k)) k: b(k) * (capex / 100),
    if (base['itens_investimento'] is List)
      'itens_investimento': [
        for (final it in lista(base['itens_investimento']))
          {
            ...mapa(it),
            'valor_unitario':
                (numero(mapa(it)['valor_unitario']) ?? 0) * (capex / 100),
          },
      ],
    'pct_financiamento_fomento': financiamento / 100,
  };
}
