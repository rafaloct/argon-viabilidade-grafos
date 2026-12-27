/// Mapa de investimento: emendas da base que têm autor e um único município.
///
/// "Presença" aqui é investimento registrado na base, nunca presença física de
/// parlamentar.
library;

import 'formato.dart';
import 'parlamentares.dart';
import 'radar.dart';
import 'territorio.dart';

class InvestimentoMunicipio {
  InvestimentoMunicipio(this.nome);

  final String nome;

  /// Emendas que contam no mapa.
  final emendas = <Map<String, dynamic>>[];

  /// Emendas que não podem seguir: aparecem na ficha, fora da conta.
  final impedidas = <Map<String, dynamic>>[];

  double get valor => _soma(emendas, 'valor_global');
  int get quantidade => emendas.length;
}

/// Um autor em um município. O marcador do mapa soma os do mesmo município.
class ParInvestimento {
  ParInvestimento(this.autor, this.municipio);

  final String autor;
  final String municipio;
  var valor = 0.0;
  var quantidade = 0;
}

double _soma(Iterable<Map<String, dynamic>> l, String campo) => l.fold(
  0,
  (t, o) =>
      t +
      (numero(
            campo == 'valor_global' ? o[campo] : mapa(o['detalhes'])[campo],
          ) ??
          0),
);

/// Só o Portal da Transparência informa empenho e pagamento.
bool _doPortal(Map<String, dynamic> o) =>
    mapa(o['detalhes']).containsKey('valor_empenhado_rs');

class Investimento {
  Investimento(List<Map<String, dynamic>> base) {
    for (final o in base.where(emendaOuTransferencia)) {
      final muns = {for (final m in lista(o['municipios_elegiveis'])) '$m'};
      if (autorEmenda(o).isEmpty || muns.length > 1) {
        semDivisao.add(o);
      } else if (muns.isEmpty || estadual(o)) {
        semMunicipio.add(o);
      } else {
        final m = _por.putIfAbsent(
          semAcento(muns.first),
          () => InvestimentoMunicipio(muns.first),
        );
        (situacaoRadar(o) == SituacaoRadar.impedida ? m.impedidas : m.emendas)
            .add(o);
      }
    }
  }

  final _por = <String, InvestimentoMunicipio>{};

  /// Emendas do estado ou sem o nome do município na fonte.
  final semMunicipio = <Map<String, dynamic>>[];

  /// Programas que citam vários municípios sem dizer quanto é de cada um.
  final semDivisao = <Map<String, dynamic>>[];

  InvestimentoMunicipio? de(Object? nome) => _por[semAcento(nome)];

  Iterable<InvestimentoMunicipio> get comEmenda =>
      _por.values.where((m) => m.quantidade > 0);

  Iterable<Map<String, dynamic>> get contadas =>
      comEmenda.expand((m) => m.emendas);

  /// Autores por município, só com o que entra na conta do mapa.
  late final List<ParInvestimento> pares = () {
    final r = <String, ParInvestimento>{};
    for (final m in comEmenda) {
      for (final o in m.emendas) {
        final autor = autorEmenda(o);
        r.putIfAbsent(
            '${semAcento(m.nome)}|${semAcento(autor)}',
            () => ParInvestimento(fotoDoAutor(autor)?.nome ?? autor, m.nome),
          )
          ..valor += numero(o['valor_global']) ?? 0
          ..quantidade += 1;
      }
    }
    return r.values.toList();
  }();

  int get impedidas => _por.values.fold(0, (t, m) => t + m.impedidas.length);

  double get valorTotal => _soma(contadas, 'valor_global');
  double get custeio => _soma(contadas, 'valor_custeio');
  int get doTransferegov => contadas.where((o) => !_doPortal(o)).length;
  double get valorTransferegov =>
      _soma(contadas.where((o) => !_doPortal(o)), 'valor_global');
  int get doPortal => contadas.where(_doPortal).length;
  double get empenhado => _soma(contadas, 'valor_empenhado_rs');
  double get pago => _soma(contadas, 'valor_pago_rs');
  double get valorSemMunicipio => _soma(semMunicipio, 'valor_global');

  /// Texto do município: o mesmo número que pinta o mapa.
  String linha(Object? nome) {
    final m = de(nome);
    if (m == null) return 'Investimento: sem registro na base';
    if (m.quantidade == 0) {
      return 'Investimento: só emenda impedida (${m.impedidas.length}), '
          'fora da conta';
    }
    return 'Investimento: ${brl(m.valor)} em ${m.quantidade} '
        '${m.quantidade == 1 ? 'emenda' : 'emendas'}';
  }

  /// Posição na legenda: 0 sem registro, 1 só impedida, 2 a 5 as faixas.
  int faixa(Object? nome, {required bool porValor}) {
    final m = de(nome);
    if (m == null) return 0;
    if (m.quantidade == 0) return 1;
    final limites = porValor ? const [5e5, 1e6, 5e6] : const [1, 2, 4];
    final v = porValor ? m.valor : m.quantidade;
    return 2 + limites.where((l) => v > l).length;
  }
}

const rotulosValor = [
  'Sem registro na base',
  'Só emenda impedida',
  'Até R\$\u00a0500 mil',
  'Mais de R\$\u00a0500 mil até R\$\u00a01 milhão',
  'Mais de R\$\u00a01 milhão até R\$\u00a05 milhões',
  'Mais de R\$\u00a05 milhões',
];

const rotulosQuantidade = [
  'Sem registro na base',
  'Só emenda impedida',
  '1 emenda',
  '2 emendas',
  '3 ou 4 emendas',
  '5 ou mais emendas',
];

/// Municípios na ordem pedida; quem não tem registro vai para o fim.
List<Map<String, dynamic>> ordenarMunicipios(
  List<Map<String, dynamic>> muns,
  Investimento inv,
  String ordem,
) {
  if (ordem == 'nome') {
    return [...muns]
      ..sort((a, b) => semAcento(a['nome']).compareTo(semAcento(b['nome'])));
  }
  num chave(Map<String, dynamic> m) {
    final i = inv.de(m['nome']);
    if (i == null) return -1;
    return ordem == 'valor' ? i.valor : i.quantidade;
  }

  return [...muns]..sort((a, b) {
    final c = chave(b).compareTo(chave(a));
    return c != 0 ? c : semAcento(a['nome']).compareTo(semAcento(b['nome']));
  });
}
