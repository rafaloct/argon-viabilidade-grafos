/// Ícones das 12 cadeias produtivas (`assets/cadeias/`).
///
/// Origem: prancha gerada por IA no Gemini e traçada em SVG com VTracer 1.1.0.
/// No repositório desde 27/12/2026. Autoria, data da geração e termos de uso:
/// [confirmar]. Detalhe em `docs/PROCEDENCIA_DESENHOS.md`.
///
/// Regras de aplicação e transparência:
/// - Sempre acompanhado de rótulo e valor (nunca substitui o número).
/// - Sem selo de aprovação/verificação, sem score opaco e sem semáforo mudo.
/// - Nunca sobre o mapa e nunca como catálogo decorativo das 12 cadeias.
/// - Decorativo para leitor de tela (`ExcludeSemantics`): quem fala é o texto.
library;

import 'package:flutter_svg/flutter_svg.dart';
import 'package:material_ui/material_ui.dart';

import '../cerrado.dart';

class Cadeia {
  const Cadeia(this.id, this.nome, this.arquivo, this._termos);

  final String id;
  final String nome;
  final String arquivo;
  final RegExp _termos;

  String get asset => 'assets/cadeias/$arquivo';

  bool aparece(String texto) => _termos.hasMatch(texto);

  /// Produto do SICOR desta cadeia. O nome começa pelo produto: assim uma
  /// "aquisição de sistemas para rastreabilidade de bovinos" não vira criação.
  bool ehProduto(String produto) => _termos.matchAsPrefix(produto) != null;
}

RegExp _r(String p) => RegExp(p, caseSensitive: false, unicode: true);

/// Ordem das 12 cadeias. Leite precede boi e boi exclui "pecuária leiteira" /
/// "pecuária de leite" pura; "corte e leite" marca ambas.
final cadeias = <Cadeia>[
  Cadeia('leite', 'Leite', '02-leite.svg', _r(r'leite|leiteir|latic|queij')),
  Cadeia(
    'boi',
    'Boi de corte',
    '01-boi-de-corte.svg',
    _r(
      r'pecu[aá]ria(?!\s+(?:leiteira|de\s+leite\b))|bovin|corte\b|boi\b|boi gordo|gado|frigor|charque',
    ),
  ),
  Cadeia('milho', 'Milho', '03-milho.svg', _r(r'milho')),
  Cadeia('soja', 'Soja', '04-soja.svg', _r(r'soja')),
  Cadeia('arroz', 'Arroz', '05-arroz.svg', _r(r'arroz|rizicult')),
  Cadeia('feijao', 'Feijão', '06-feijao.svg', _r(r'feij[aã]o|caupi')),
  Cadeia('mandioca', 'Mandioca', '07-mandioca.svg', _r(r'mandioc|farinha')),
  Cadeia('abacaxi', 'Abacaxi', '08-abacaxi.svg', _r(r'abacaxi')),
  Cadeia(
    'peixe',
    'Peixe',
    '09-peixe.svg',
    _r(r'piscicult|peixe|pescad|aquicult|til[aá]pia|tambaqui'),
  ),
  Cadeia('mel', 'Mel', '10-mel.svg', _r(r'apicult|meliponi|\bmel\b')),
  Cadeia(
    'olaria',
    'Olaria',
    '11-olaria.svg',
    _r(r'\bolaria|\boleir|cer[aâ]mica'),
  ),
  Cadeia(
    'capim_dourado',
    'Capim dourado',
    '12-capim-dourado.svg',
    _r(r'capim[\s-]dourado'),
  ),
];

/// Cadeias citadas num texto livre (vocação do município, produto do projeto).
List<Cadeia> cadeiasDoTexto(String texto) => texto.trim().isEmpty
    ? const []
    : [
        for (final c in cadeias)
          if (c.aparece(texto)) c,
      ];

/// Cadeia do produto do projeto. `null` quando o texto não cita nenhuma ou cita
/// mais de uma (farinha de milho): o desenho não adivinha.
Cadeia? cadeiaDoProduto(String produto) {
  final citadas = cadeiasDoTexto(produto);
  return citadas.length == 1 ? citadas.single : null;
}

/// Cadeia de um grupo da CONAB (`soja`, `leite`, `boi`…), quando houver ícone.
Cadeia? cadeiaDoGrupo(String grupo) =>
    cadeias.where((c) => c.id == grupo).firstOrNull;

/// Ícone SVG real (24 px por padrão, legível em 24/32/48 px).
class IconeCadeia extends StatelessWidget {
  const IconeCadeia(this.cadeia, {super.key, this.tamanho = 24});

  final Cadeia cadeia;
  final double tamanho;

  @override
  Widget build(BuildContext context) => ExcludeSemantics(
    child: SvgPicture.asset(
      cadeia.asset,
      width: tamanho,
      height: tamanho,
      fit: BoxFit.contain,
    ),
  );
}

/// Crédito rural das cadeias da vocação, com o que o SICOR realmente separa.
///
/// A fonte publica "BOVINOS" sem dizer se é corte ou leite; por isso as duas
/// cadeias viram uma linha só. [semRegistro] traz as que não estão na lista de
/// principais produtos, que é curta: ausência nela não é ausência de crédito.
({List<(Cadeia, String, double)> comValor, List<String> semRegistro})
creditoDasCadeias(String vocacao, Iterable<(String, double)> produtos) {
  final comValor = <(Cadeia, String, double)>[];
  final semRegistro = <String>[];
  final citadas = cadeiasDoTexto(vocacao);
  bool gado(Cadeia c) => c.id == 'boi' || c.id == 'leite';
  final bovinos = cadeias.where(gado).toList();
  for (final c in citadas) {
    if (gado(c) && c != citadas.firstWhere(gado)) continue;
    final grupo = gado(c) ? bovinos : [c];
    final nome = gado(c) ? 'Bovinos (corte e leite)' : c.nome;
    var valor = 0.0;
    for (final (produto, v) in produtos) {
      if (grupo.any((g) => g.ehProduto(produto))) valor += v;
    }
    if (valor > 0) {
      comValor.add((gado(c) ? cadeiaDoGrupo('boi')! : c, nome, valor));
    } else {
      semRegistro.add(nome);
    }
  }
  return (comValor: comValor, semRegistro: semRegistro);
}

/// Linha com ícone (24 px) + rótulo + valor e, quando houver participação
/// numérica na fonte oficial, mini-barra proporcional em cor neutra única
/// (`Cerrado.vereda`), sem semáforo e sem estigmatizar por cor. Quem usa a
/// barra diz em [detalhe] o que ela mede.
class SeloCadeia extends StatelessWidget {
  const SeloCadeia(
    this.cadeia, {
    super.key,
    required this.rotulo,
    required this.valor,
    this.detalhe = '',
    this.fracao,
  });

  final Cadeia cadeia;
  final String rotulo;
  final String valor;
  final String detalhe;
  final double? fracao;

  @override
  Widget build(BuildContext context) => MergeSemantics(
    child: Padding(
      padding: const EdgeInsets.symmetric(vertical: 6),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Row(
            crossAxisAlignment: CrossAxisAlignment.center,
            children: [
              IconeCadeia(cadeia),
              const SizedBox(width: 10),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      rotulo,
                      style: sans(
                        14,
                        cor: Cerrado.texto,
                        peso: FontWeight.w600,
                        altura: 1.35,
                      ),
                    ),
                    if (detalhe.isNotEmpty)
                      Text(
                        detalhe,
                        style: sans(12, cor: Cerrado.textoSuave, altura: 1.4),
                      ),
                  ],
                ),
              ),
              const SizedBox(width: 12),
              Text(valor, style: cifra(14)),
            ],
          ),
          if (fracao case final f? when f > 0) ...[
            const SizedBox(height: 4),
            Container(
              height: 8,
              decoration: const BoxDecoration(
                color: Cerrado.territorial,
                borderRadius: Raio.p,
              ),
              alignment: Alignment.centerLeft,
              child: FractionallySizedBox(
                widthFactor: f.clamp(0.0, 1.0),
                child: Container(
                  decoration: const BoxDecoration(
                    color: Cerrado.vereda,
                    borderRadius: Raio.p,
                  ),
                ),
              ),
            ),
          ],
        ],
      ),
    ),
  );
}

/// Microdiagrama Insumo → Produto do bloco CONAB: separa o custo do insumo
/// (dado oficial publicado pela Conab com praça e mês) do preço de venda do
/// produto acabado (valor informado pela pessoa no formulário). Só cabe quando
/// os dois são da mesma cadeia: a seta afirma que um vira o outro.
class InsumoProduto extends StatelessWidget {
  const InsumoProduto({
    super.key,
    required this.cadeia,
    required this.insumo,
    required this.valorInsumo,
    required this.fonteDataTipoInsumo,
    required this.custoFormulario,
    required this.produto,
    required this.valorVenda,
  });

  final Cadeia cadeia;
  final String insumo;
  final String valorInsumo;
  final String fonteDataTipoInsumo;
  final String custoFormulario;
  final String produto;
  final String valorVenda;

  Widget _caixa({
    required String papel,
    required String nome,
    required String valor,
    required String metadado,
    String complemento = '',
  }) => Container(
    padding: const EdgeInsets.all(12),
    decoration: BoxDecoration(
      color: Cerrado.papel,
      borderRadius: Raio.m,
      border: Border.all(color: Cerrado.contorno),
    ),
    child: Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Padding(
          padding: const EdgeInsets.only(top: 2),
          child: IconeCadeia(cadeia),
        ),
        const SizedBox(width: 10),
        Expanded(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                papel,
                style: sans(
                  12,
                  cor: Cerrado.textoSuave,
                  peso: FontWeight.w700,
                  altura: 1.35,
                ),
              ),
              const SizedBox(height: 2),
              Text(
                nome,
                style: sans(
                  14,
                  cor: Cerrado.texto,
                  peso: FontWeight.w600,
                  altura: 1.35,
                ),
              ),
              Text(valor, style: cifra(15, cor: Cerrado.vereda)),
              if (complemento.isNotEmpty)
                Text(
                  complemento,
                  style: sans(12, cor: Cerrado.texto, altura: 1.4),
                ),
              const SizedBox(height: 2),
              Text(
                metadado,
                style: sans(12, cor: Cerrado.textoSuave, altura: 1.4),
              ),
            ],
          ),
        ),
      ],
    ),
  );

  @override
  Widget build(BuildContext context) {
    final de = _caixa(
      papel: '1. Insumo · custo da matéria-prima',
      nome: insumo,
      valor: valorInsumo,
      complemento: custoFormulario,
      metadado: fonteDataTipoInsumo,
    );
    final para = _caixa(
      papel: '2. Produto · preço de venda',
      nome: produto,
      valor: valorVenda,
      metadado: 'Tipo: valor informado por você no formulário',
    );
    final seta = ExcludeSemantics(
      child: Text(
        '→',
        style: sans(19, cor: Cerrado.textoSuave, peso: FontWeight.w700),
      ),
    );
    return Padding(
      padding: const EdgeInsets.only(bottom: 10),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          LayoutBuilder(
            builder: (_, c) => c.maxWidth < 560
                // Empilhado, a seta aponta para baixo, onde o produto está.
                ? Column(
                    children: [
                      de,
                      RotatedBox(quarterTurns: 1, child: seta),
                      para,
                    ],
                  )
                : ConstrainedBox(
                    constraints: const BoxConstraints(maxWidth: 700),
                    child: IntrinsicHeight(
                      child: Row(
                        crossAxisAlignment: CrossAxisAlignment.stretch,
                        children: [
                          Expanded(child: de),
                          Padding(
                            padding: const EdgeInsets.symmetric(horizontal: 10),
                            child: Center(child: seta),
                          ),
                          Expanded(child: para),
                        ],
                      ),
                    ),
                  ),
          ),
          const SizedBox(height: 6),
          Text(
            'A Conab pesquisa o preço pago ao produtor rural pelo insumo bruto. '
            'Quem transforma esse insumo usa a cotação como referência de custo '
            'da matéria-prima e mantém à parte o preço de venda do produto '
            'acabado.',
            style: sans(12, cor: Cerrado.textoSuave, altura: 1.45),
          ),
        ],
      ),
    );
  }
}
