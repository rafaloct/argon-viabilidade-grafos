/// O recorte da tela em uma folha. A conta sai do mesmo [Recorte] que a lista
/// e o mapa usam; a página de impressão só desenha o que recebe.
library;

import 'formato.dart';
import 'parlamentares.dart';
import 'pauta.dart';
import 'radar.dart';
import 'recorte.dart';
import 'territorio.dart';

/// Onde o app deixa a folha para a página de impressão ler.
const chaveFolha = 'desenvolveto.radar.folha.v1';

/// Mais que isto não cabe em uma folha com letra legível.
const linhasFolha = 40;

Map<String, dynamic> folhaDoRecorte(
  Recorte r, {
  required String titulo,
  required String link,
  required Map<String, dynamic> fontes,
  required Pautas pautas,
  List<Map<String, dynamic>>? municipios,
}) {
  String valor(num v) => v > 0 ? brl(v) : 'não informado';
  // Valor do cadastro sai com a abrangência ou como "a confirmar".
  String daLinha(Map<String, dynamic> o) => (numero(o['valor_global']) ?? 0) > 0
      ? valorOportunidade(o)
      : 'não informado';
  final (colunas, linhas) = switch (r.visao.lista) {
    'impedidas' => (
      ['Emenda', 'Valor', 'Próxima ação', 'Responsável', 'Prazo'],
      [
        for (final o in r.pergunta)
          [
            '${destinoCurto(o)}: ${tituloClaro(o)}',
            daLinha(o),
            proximaAcao(o),
            texto(pautas.de(o['id']).responsavel, 'a definir'),
            switch (pautas.de(o['id']).prazo) {
              final d? => diaMesAno(d),
              _ => 'a definir',
            },
          ],
      ],
    ),
    // Em emenda, "só quem já foi indicado" se repetiria em toda linha.
    'emendas' => (
      ['Emenda', 'Autoria', 'Destino', 'Valor', 'Ano'],
      [
        for (final o in r.pergunta)
          [
            tituloClaro(o),
            texto(autorEmenda(o), 'não informada'),
            destinoCurto(o),
            daLinha(o),
            RegExp(r'\b20\d\d\b').firstMatch(prazoOportunidade(o))?[0] ??
                'não informado',
          ],
      ],
    ),
    'municipios' => (
      ['Município', 'Região', 'Emendas', 'Valor'],
      [
        for (final m in municipios ?? r.muns)
          [
            texto(m['nome']),
            texto(m['regiao'], 'não informada'),
            '${r.inv.de(m['nome'])?.quantidade ?? 0}',
            valor(r.inv.de(m['nome'])?.valor ?? 0),
          ],
      ],
    ),
    'autores' => (
      ['Autoria', 'Municípios', 'Emendas', 'Valor'],
      [
        for (final a in r.autores)
          [a.nome, '${a.pares.length}', '${a.quantidade}', valor(a.valor)],
      ],
    ),
    final l => (
      ['O que é', 'Quem pode', 'Valor', 'Prazo'],
      [
        for (final o in r.pergunta)
          [
            tituloClaro(o),
            l == 'diario' ? 'Só para consulta' : quemPode(o),
            daLinha(o),
            prazoOportunidade(o),
          ],
      ],
    ),
  };
  final locais = {
    for (final o in r.pergunta)
      if (!estadual(o)) ...lista(o['municipios_elegiveis']).map(semAcento),
  };
  return {
    'titulo': titulo,
    'escopo': escopo(r),
    'data': switch (r.dataBase) {
      final d? => dataHora(d),
      _ => 'não informada',
    },
    'numeros': [
      ['Na lista', inteiro(r.n)],
      if (r.valor > 0)
        [
          r.visao.lista == 'impedidas' ? 'Valor parado' : 'Valor registrado',
          brl(r.valor),
        ],
      if (locais.isNotEmpty) ['Municípios citados', '${locais.length}'],
      if (r.visao.lista == 'procurar')
        [
          'Com prazo em até 30 dias',
          inteiro(
            r.visao.prazo.isEmpty
                ? r.contaCom(r.visao.com(prazo: '30'))
                : r.pergunta
                      .where(
                        (o) => passaNoFiltro(
                          o,
                          r.visao.com(prazo: '30'),
                          diaBase(r.dataBase),
                        ),
                      )
                      .length,
          ),
        ],
    ],
    'colunas': colunas,
    'linhas': linhas.take(linhasFolha).toList(),
    'total': linhas.length,
    'fontes': fontes.isEmpty
        ? 'Cadastro do Desenvolve TO'
        : faixaFontes(fontes),
    'aviso': switch (r.visao.lista) {
      'procurar' =>
        'Confirme na fonte se cada linha ainda recebe pedido. O valor é o '
            'tamanho do programa, não dinheiro reservado.',
      'impedidas' =>
        'A próxima ação é sugestão do Desenvolve TO, a partir do motivo da '
            'fonte. Responsável e prazo são preenchidos por quem usa.',
      'diario' => 'Leitura de apoio. Não são inscrições abertas.',
      _ => 'Emenda indicada não é emenda paga, nem obra entregue.',
    },
    'link': link,
  };
}
