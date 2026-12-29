/// Formulário do projeto: os mesmos dados da trilha guiada anterior e, à
/// parte, os ajustes técnicos usados por contador ou projetista.
library;

import 'package:material_ui/material_ui.dart';

import '../cerrado.dart';
import 'campos.dart';
import 'conab_view.dart';
import 'formato.dart';
import 'insumos.dart';
import 'municipios.dart';
import 'opcoes.dart';

const _categoriasItem = {
  'maquinas_equipamentos': 'Máquinas e equipamentos',
  'moveis_utensilios': 'Móveis e utensílios',
  'obras_civis': 'Obras civis',
  'veiculo': 'Veículo',
  'instalacoes': 'Instalações',
  'montagem_engenharia': 'Montagem e engenharia',
  'ensaios_operacionais': 'Ensaios operacionais',
  'treinamento': 'Treinamento',
  'terreno': 'Terreno',
};

class FormularioView extends StatefulWidget {
  const FormularioView({
    super.key,
    required this.formulario,
    required this.modelos,
    required this.aoMudar,
    this.lerConab,
  });

  /// Leitura das referências da CONAB; nulo quando o servidor não as oferece.
  final Future<Map<String, dynamic>> Function(String rota)? lerConab;

  final Formulario formulario;

  /// Modelos regionais de `/presets/to`; vazio enquanto não carregam.
  final List<Map<String, dynamic>> modelos;
  final VoidCallback aoMudar;

  @override
  State<FormularioView> createState() => FormularioViewState();
}

class FormularioViewState extends State<FormularioView> {
  final _controles = <String, TextEditingController>{};
  var _modelo = '';
  var _tecnico = false;

  Formulario get _f => widget.formulario;

  /// Recarrega os campos após mudança feita fora deles (modelo ou cenário).
  void sincronizar() => setState(() {
    _controles.forEach((id, c) {
      if (c.text != _f[id]) c.text = _f[id];
    });
  });

  @override
  void dispose() {
    for (final c in _controles.values) {
      c.dispose();
    }
    super.dispose();
  }

  Widget _texto(
    String id,
    String rotulo, {
    String porque = '',
    String dica = '',
    bool numerico = true,
  }) => CampoTexto(
    controle: _controles.putIfAbsent(
      id,
      () => TextEditingController(text: _f[id]),
    ),
    rotulo: rotulo,
    porque: porque,
    dica: dica,
    numerico: numerico,
    aoMudar: (v) {
      _f[id] = v;
      widget.aoMudar();
    },
  );

  Widget _escolha(
    String id,
    String rotulo, {
    String porque = '',
    Map<String, String>? opcoes,
  }) => CampoLista(
    rotulo: rotulo,
    porque: porque,
    valor: _f[id],
    opcoes: opcoes ?? opcoesCampo[id]!,
    aoMudar: (v) {
      setState(() => _f[id] = v);
      widget.aoMudar();
    },
  );

  /// Sem nada marcado e sem recomendação: uma linha por regime dizendo para
  /// quem ele costuma servir.
  Widget _regimes() {
    final aviso = avisoDoRegime(_f['setor'], _f['regimeTributario']);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Text(
          'O imposto muda muito de um para outro. Confirme o regime e os '
          'limites de receita com o contador.',
          style: sans(14, cor: Cerrado.textoSuave, altura: 1.5),
        ),
        const SizedBox(height: 6),
        RadioGroup<String>(
          groupValue: _f['regimeTributario'],
          onChanged: (v) {
            setState(() => _f['regimeTributario'] = v ?? '');
            widget.aoMudar();
          },
          child: Column(
            children: [
              for (final MapEntry(key: codigo, value: nome)
                  in opcoesCampo['regimeTributario']!.entries)
                Material(
                  type: MaterialType.transparency,
                  child: RadioListTile<String>(
                    value: codigo,
                    contentPadding: EdgeInsets.zero,
                    activeColor: Cerrado.vereda,
                    title: Text(
                      nome,
                      style: sans(
                        15,
                        cor: Cerrado.texto,
                        peso: FontWeight.w700,
                        altura: 1.4,
                      ),
                    ),
                    subtitle: Text(
                      regimeParaQuem[codigo]!,
                      style: sans(14, cor: Cerrado.textoSuave, altura: 1.5),
                    ),
                  ),
                ),
            ],
          ),
        ),
        if (aviso.isNotEmpty)
          Text(aviso, style: sans(14, cor: Cerrado.alerta, altura: 1.5)),
      ],
    );
  }

  Widget _marcar(String id, String rotulo) => MergeSemantics(
    child: Row(
      children: [
        Checkbox(
          value: _f.marcado(id),
          activeColor: Cerrado.vereda,
          onChanged: (v) {
            setState(() => _f[id] = v == true ? 'sim' : '');
            widget.aoMudar();
          },
        ),
        Expanded(
          child: Text(
            rotulo,
            style: sans(13, cor: Cerrado.textoSuave, altura: 1.4),
          ),
        ),
      ],
    ),
  );

  Widget _secao(String nome) => Padding(
    padding: const EdgeInsets.only(top: 24, bottom: 12),
    child: Text(nome, style: titulo(16, altura: 1.35)),
  );

  @override
  Widget build(BuildContext context) => LayoutBuilder(
    builder: (context, c) {
      final colunas = c.maxWidth < 520
          ? 1
          : c.maxWidth < 900
          ? 2
          : 3;
      Widget grade(List<Widget> campos) =>
          Grade(colunas: colunas, vao: 17.6, children: campos);
      return Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          if (widget.modelos.isNotEmpty) ...[
            CampoLista(
              rotulo: 'Comece com um modelo de referência sintético (opcional)',
              valor: _modelo,
              opcoes: {
                '': 'Escolha um modelo de referência sintético…',
                for (final m in widget.modelos)
                  texto(m['id']):
                      '${texto(m['nome'])} — '
                      '${texto(mapa(m['inputs'])['municipio'])}/TO '
                      '(modelo de referência sintético)',
              },
              aoMudar: (id) {
                _modelo = id;
                final m = widget.modelos
                    .where((m) => m['id'] == id)
                    .firstOrNull;
                if (m != null) _f.aplicarModelo(m);
                sincronizar();
                widget.aoMudar();
              },
            ),
          ],
          _secao('O projeto'),
          grade([
            _texto(
              'razaoSocial',
              'Como se chama o projeto ou a empresa?',
              porque: 'é o nome que vai na capa da minuta para conferência.',
              numerico: false,
            ),
            _escolha(
              'municipio',
              'Em que município fica?',
              porque:
                  'cada município tem uma vocação produtiva e um teto de '
                  'financiamento diferente pelo FNO.',
              opcoes: {for (final m in municipiosTo) m: m},
            ),
            _escolha(
              'setor',
              'Em qual área isso se encaixa?',
              porque:
                  'cada área tem regras de financiamento próprias no Banco da '
                  'Amazônia.',
            ),
          ]),
          _secao('Produção e venda'),
          grade([
            _texto(
              'produtoPrincipal',
              'O que você produz (ou quer produzir)?',
              porque: 'o produto define impostos e linhas de crédito.',
              numerico: false,
            ),
            _texto(
              'capacidade',
              'Quanto consegue vender por ano? (kg ou unidades)',
              porque:
                  'é a quantidade cheia. Quanto dela é vendido em cada ano está '
                  'em custos do ano e ritmo de venda, logo abaixo.',
            ),
            _texto(
              'precoVenda',
              'Preço de venda por quilo ou unidade (R\$)',
              porque: 'preço vezes quantidade é a receita.',
            ),
            _texto(
              'precoMP',
              'Custo do quilo da matéria-prima (R\$)',
              porque: 'define quanto sobra de lucro.',
            ),
            _texto(
              'coefMP',
              'Quilos de matéria-prima para 1 kg de produto',
              porque: 'mede o aproveitamento da matéria-prima.',
            ),
            _texto(
              'subprodutoNome',
              'Nome do subproduto',
              porque: 'o resíduo vendável também entra na receita.',
              numerico: false,
            ),
            _texto(
              'precoVendaSubproduto',
              'Preço de venda do subproduto (R\$)',
              porque: 'quanto vale o que sobra da produção.',
            ),
          ]),
          if (widget.lerConab case final ler?) ...[
            const SizedBox(height: 16),
            ReferenciaConab(
              municipio: _f['municipio'],
              ler: ler,
              valorAtual: (campo) => _f[campo],
              aoAceitar: (campo, valor) {
                _f[campo] = valor;
                sincronizar();
                widget.aoMudar();
              },
            ),
          ],
          _secao('Custos do ano e ritmo de venda'),
          Text(
            'Começa com os valores do modelo escolhido, ou os do exemplo. '
            'Troque pelos seus.',
            style: sans(15, cor: Cerrado.textoSuave, altura: 1.4),
          ),
          const SizedBox(height: 12),
          grade([
            _texto(
              'folhaProducao',
              'Folha da produção, por ano (R\$)',
              porque: _f.pessoal.isEmpty
                  ? 'soma de 13 salários, sem encargos. O cálculo põe os '
                        'encargos por cima.'
                  : 'a lista de pessoal dos ajustes técnicos vale no lugar '
                        'deste valor.',
            ),
            _texto(
              'folhaAdm',
              'Folha da administração, por ano (R\$)',
              porque: 'soma de 13 salários, sem encargos e sem os sócios.',
            ),
            _texto(
              'energiaKwh',
              'Energia por ano, na quantidade cheia (kWh)',
              porque: 'em cada ano, o gasto acompanha o ritmo de venda.',
            ),
            _texto(
              'energiaTarifa',
              'Preço da energia (R\$ por kWh, sem ICMS)',
              porque: 'está na conta de luz. O cálculo soma o ICMS.',
            ),
          ]),
          const SizedBox(height: 16),
          Text(
            'Quanto da quantidade cheia é vendido em cada ano (%)',
            style: sans(15, cor: Cerrado.texto, peso: FontWeight.w600),
          ),
          const SizedBox(height: 8),
          Wrap(
            spacing: 12,
            runSpacing: 12,
            children: [
              for (var k = 1; k <= 6; k++)
                SizedBox(width: 104, child: _texto('ritmo$k', 'Ano $k')),
            ],
          ),
          _secao('Investimento e financiamento'),
          grade([
            _texto(
              'obras',
              'Construção ou galpão (R\$)',
              porque: 'obras são o item mais pesado do financiamento.',
            ),
            _texto(
              'maquinas',
              'Máquinas e equipamentos (R\$)',
              porque: 'as máquinas são a garantia do financiamento.',
            ),
            _texto(
              'moveis',
              'Móveis, veículo e computador (R\$)',
              porque: 'completa o investimento total.',
            ),
            _texto(
              'terrenoRealizado',
              'Terreno ou o que já está pronto (R\$)',
              porque: 'conta como sua contrapartida.',
            ),
            _texto(
              'pctFinanciamento',
              'Parte financiada pelo banco (%)',
              porque: 'o restante é recurso próprio.',
            ),
            _texto(
              'taxaJuros',
              'Juros do financiamento (% ao ano)',
              porque: 'define o valor das parcelas.',
            ),
          ]),
          _secao('Qual é o regime tributário da empresa?'),
          _regimes(),
          const SizedBox(height: 18),
          Align(
            alignment: Alignment.centerLeft,
            child: OutlinedButton(
              onPressed: () => setState(() => _tecnico = !_tecnico),
              style: botaoLeve(),
              child: Text(
                _tecnico
                    ? 'Fechar ajustes técnicos'
                    : 'Ajustes técnicos (impostos, itens, pessoal, garantias)',
              ),
            ),
          ),
          if (_tecnico) ..._ajustes(grade),
        ],
      );
    },
  );

  List<Widget> _ajustes(Widget Function(List<Widget>) grade) => [
    _secao('Documento e enquadramento'),
    grade([
      _texto(
        'cnpjCpf',
        'CNPJ ou CPF',
        dica: 'Só números, se tiver',
        numerico: false,
      ),
      _escolha('programaFomento', 'Programa de fomento'),
      _escolha('vetor2045', 'Vetor Tocantins 2045'),
      _texto(
        'garantiasBancarias',
        'Garantias oferecidas (separe por ;)',
        dica: 'Aval dos sócios; Alienação fiduciária',
        numerico: false,
      ),
      _texto(
        'dataDocumento',
        'Data do documento (AAAA-MM-DD)',
        numerico: false,
      ),
      _texto('cnaePrincipal', 'CNAE principal', numerico: false),
    ]),
    _secao('Impostos e custo de capital'),
    grade([
      _texto('aliquotaICMS', 'ICMS sobre vendas (%)'),
      _texto('aliquotaPIS', 'PIS/COFINS sobre vendas (%)'),
      _escolha('regimeConsumo', 'Tributação do consumo'),
      _escolha('produtoCestaBasica', 'Cesta Básica Nacional'),
      _escolha('metodoTma', 'Custo de capital (TMA)'),
      _escolha('proLaboreClassificacao', 'Classificação do pró-labore'),
      _texto(
        'pctGiroAssociado',
        'Capital de giro associado financiado (%)',
        porque:
            'a conta é sobre os itens fixos financiados. O FNO 2026 aceita giro de até '
            '1/3 do financiamento total nas linhas empresariais: neste campo, '
            'cerca de 50%.',
      ),
      _texto('utilidadesAdicionais', 'Utilidades adicionais (R\$/ano)'),
    ]),
    const SizedBox(height: 10),
    _marcar('csllEmCaixa', 'CSLL desembolsada em caixa'),
    _marcar('icmsCreditoDetalhado', 'Apuração detalhada do ICMS'),
    _marcar('aplicarIcmsSt', 'ICMS por substituição tributária (consultivo)'),
    if (_f.marcado('aplicarIcmsSt')) ...[
      const SizedBox(height: 10),
      grade([
        _texto('pctVendasInterestaduais', 'Vendas para outros estados (%)'),
        _texto('mvaAjustadaPct', 'MVA ajustada (%)', dica: '40,0 (padrão)'),
        _texto(
          'aliquotaIcmsInternaDestino',
          'ICMS interno no destino (%)',
          dica: 'igual ao ICMS de vendas',
        ),
        _texto('aliquotaIcmsInterestadual', 'ICMS interestadual (%)'),
      ]),
    ],
    _secao('Situação socioambiental'),
    grade([
      _escolha('socioTipoImovel', 'Tipo de imóvel'),
      _escolha('socioPossuiCar', 'Tem CAR (Cadastro Ambiental Rural)?'),
      _escolha('socioEmbargos', 'Há embargo ambiental conhecido?'),
      _escolha('socioLicenca', 'Tem licença ambiental?'),
    ]),
    _secao('Itens de investimento'),
    Text(
      'Se preencher itens, eles substituem os totais de obras, máquinas e '
      'móveis.',
      style: sans(13, altura: 1.5),
    ),
    for (final x in _f.itens)
      _linha(
        x,
        [
          _livre(x, 'Descrição', x.descricao, (v) => x.descricao = v),
          CampoLista(
            rotulo: 'Categoria',
            valor: x.categoria,
            opcoes: _categoriasItem,
            aoMudar: (v) {
              setState(() => x.categoria = v);
              widget.aoMudar();
            },
          ),
          _livre(x, 'Quantidade', x.quantidade, (v) => x.quantidade = v, true),
          _livre(x, 'Valor unitário (R\$)', x.valor, (v) => x.valor = v, true),
        ],
        'Remover item',
        () => _f.itens.remove(x),
        grade,
      ),
    _adicionar('Adicionar item', () => _f.itens.add(ItemInvestimento())),
    _secao('Quadro de pessoal'),
    for (final p in _f.pessoal)
      _linha(
        p,
        [
          _livre(p, 'Função', p.funcao, (v) => p.funcao = v),
          CampoLista(
            rotulo: 'Tipo',
            valor: p.tipo,
            opcoes: const {'MOD': 'MOD — direta', 'MOI': 'MOI — indireta'},
            aoMudar: (v) {
              setState(() => p.tipo = v);
              widget.aoMudar();
            },
          ),
          _livre(p, 'Quantidade', p.quantidade, (v) => p.quantidade = v, true),
          _livre(
            p,
            'Salário mensal (R\$)',
            p.salario,
            (v) => p.salario = v,
            true,
          ),
        ],
        'Remover função',
        () => _f.pessoal.remove(p),
        grade,
      ),
    _adicionar('Adicionar função', () => _f.pessoal.add(ItemPessoal())),
  ];

  /// Campo de uma linha de item: guarda o próprio texto, pois a linha some.
  Widget _livre(
    Object dono,
    String rotulo,
    String inicial,
    void Function(String) guardar, [
    bool numerico = false,
  ]) => _CampoLivre(
    key: ValueKey((dono, rotulo)),
    rotulo: rotulo,
    inicial: inicial,
    numerico: numerico,
    aoMudar: (v) {
      guardar(v);
      widget.aoMudar();
    },
  );

  Widget _linha(
    Object dono,
    List<Widget> campos,
    String remover,
    VoidCallback aoRemover,
    Widget Function(List<Widget>) grade,
  ) => Container(
    key: ObjectKey(dono),
    margin: const EdgeInsets.only(top: 10),
    padding: const EdgeInsets.all(12),
    decoration: BoxDecoration(color: Cerrado.papel, borderRadius: Raio.m),
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        grade(campos),
        Align(
          alignment: Alignment.centerRight,
          child: TextButton(
            onPressed: () {
              setState(aoRemover);
              widget.aoMudar();
            },
            style: focoVisivel(
              TextButton.styleFrom(
                foregroundColor: Cerrado.solo,
                shape: const RoundedRectangleBorder(borderRadius: Raio.m),
                minimumSize: const Size(48, 48),
                textStyle: sans(13, peso: FontWeight.w700),
              ),
            ),
            child: Text(remover),
          ),
        ),
      ],
    ),
  );

  Widget _adicionar(String rotulo, VoidCallback acao) => Padding(
    padding: const EdgeInsets.only(top: 10),
    child: Align(
      alignment: Alignment.centerLeft,
      child: OutlinedButton(
        onPressed: () => setState(acao),
        style: botaoLeve(),
        child: Text(rotulo),
      ),
    ),
  );
}

class _CampoLivre extends StatefulWidget {
  const _CampoLivre({
    super.key,
    required this.rotulo,
    required this.inicial,
    required this.numerico,
    required this.aoMudar,
  });

  final String rotulo;
  final String inicial;
  final bool numerico;
  final ValueChanged<String> aoMudar;

  @override
  State<_CampoLivre> createState() => _CampoLivreState();
}

class _CampoLivreState extends State<_CampoLivre> {
  late final _c = TextEditingController(text: widget.inicial);

  @override
  void dispose() {
    _c.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => CampoTexto(
    controle: _c,
    rotulo: widget.rotulo,
    numerico: widget.numerico,
    aoMudar: widget.aoMudar,
  );
}
