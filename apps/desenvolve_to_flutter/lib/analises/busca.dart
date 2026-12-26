/// Busca única do Radar: um texto, resultados separados por tipo.
library;

import 'formato.dart';
import 'parlamentares.dart';

/// Órgão da oportunidade. Nas emendas do Transferegov o servidor repete ali o
/// nome do autor, que não é um órgão.
String orgaoOportunidade(Map<String, dynamic> o) {
  final s = texto(o['orgao_concessor'], texto(o['orgao_operador']));
  return semAcento(s) == semAcento(autorEmenda(o)) ? '' : s;
}

class Achados {
  Achados(
    String procurado,
    List<Map<String, dynamic>> muns,
    List<Map<String, dynamic>> opps,
  ) {
    final p = semAcento(procurado);
    if (p.length < 2) return;
    bool tem(Object? v) => semAcento(v).contains(p);
    List<String> nomes(Iterable<String> todos) =>
        {
          for (final n in todos)
            if (n.isNotEmpty && tem(n)) n,
        }.toList()..sort((a, b) {
          // Quem começa com o texto vem antes de quem só o contém.
          final (x, y) = (semAcento(a), semAcento(b));
          final c = (x.startsWith(p) ? 0 : 1) - (y.startsWith(p) ? 0 : 1);
          return c != 0 ? c : x.compareTo(y);
        });
    municipios = nomes(muns.map((m) => texto(m['nome'])));
    orgaos = nomes(opps.map(orgaoOportunidade));
    final vistos = <String>{};
    autores = [
      for (final a in nomes(opps.map(autorEmenda)))
        if (vistos.add(semAcento(a))) a,
    ];
    programas = [
      for (final o in opps)
        if (autorEmenda(o).isEmpty && tem(o['titulo'])) o,
    ];
  }

  List<String> municipios = const [];
  List<Map<String, dynamic>> programas = const [];
  List<String> orgaos = const [];
  List<String> autores = const [];

  int get total =>
      municipios.length + programas.length + orgaos.length + autores.length;
}
