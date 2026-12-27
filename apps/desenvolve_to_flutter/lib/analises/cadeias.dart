/// Ícones das 12 cadeias produtivas (prancha do Gemini, `assets/cadeias/`).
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
  Cadeia('olaria', 'Olaria', '11-olaria.svg', _r(r'olaria|oleir|cer[aâ]mica')),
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
    : [for (final c in cadeias) if (c.aparece(texto)) c];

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

/// Linha com ícone (24 px) + rótulo + valor e, quando houver participação
/// numérica na fonte oficial, mini-barra proporcional em cor neutra única
/// (`Cerrado.vereda`), sem semáforo e sem estigmatizar por cor.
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
              Flexible(
                child: Text(
                  valor,
                  textAlign: TextAlign.right,
                  style: cifra(14),
                ),
              ),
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
                widthFactor: f.clamp(0.02, 1.0),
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
/// produto acabado (valor informado pela pessoa no formulário).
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
    this.cadeiaProduto,
  });

  final Cadeia cadeia;
  final String insumo;
  final String valorInsumo;
  final String fonteDataTipoInsumo;
  final String custoFormulario;
  final String produto;
  final String valorVenda;
  final Cadeia? cadeiaProduto;

  Widget _caixa({
    required String papel,
    required String nome,
    required String valor,
    required String metadado,
    String complemento = '',
    Cadeia? icone,
  }) => Container(
    constraints: const BoxConstraints(minWidth: 210, maxWidth: 310),
    padding: const EdgeInsets.all(12),
    decoration: BoxDecoration(
      color: Cerrado.papel,
      borderRadius: Raio.m,
      border: Border.all(color: Cerrado.contorno),
    ),
    child: Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        if (icone != null) ...[
          Padding(
            padding: const EdgeInsets.only(top: 2),
            child: IconeCadeia(icone),
          ),
          const SizedBox(width: 10),
        ],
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
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.only(bottom: 10),
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Wrap(
          crossAxisAlignment: WrapCrossAlignment.center,
          spacing: 10,
          runSpacing: 8,
          children: [
            _caixa(
              papel: '1. Insumo · custo da matéria-prima',
              nome: insumo,
              valor: valorInsumo,
              complemento: custoFormulario,
              metadado: fonteDataTipoInsumo,
              icone: cadeia,
            ),
            ExcludeSemantics(
              child: Text(
                '→',
                style: sans(
                  19,
                  cor: Cerrado.textoSuave,
                  peso: FontWeight.w700,
                ),
              ),
            ),
            _caixa(
              papel: '2. Produto · preço de venda',
              nome: produto,
              valor: valorVenda,
              metadado: 'Tipo: valor informado por você no formulário',
              icone: cadeiaProduto ?? cadeia,
            ),
          ],
        ),
        const SizedBox(height: 6),
        Text(
          'A Conab pesquisa o preço pago ao produtor rural pelo insumo bruto. '
          'Quem transforma esse insumo em produto final (por exemplo, leite em '
          'queijo) usa a cotação acima como referência de custo da '
          'matéria-prima e mantém o preço de venda do produto acabado à parte.',
          style: sans(12, cor: Cerrado.textoSuave, altura: 1.45),
        ),
      ],
    ),
  );
}
