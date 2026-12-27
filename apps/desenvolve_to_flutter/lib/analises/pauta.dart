/// Emenda impedida vira pauta: o motivo da fonte, a próxima ação, quem cuida
/// e até quando. Responsável e prazo são da pessoa que usa o Radar: a fonte
/// não informa, e sem resposta a tela diz "a definir".
library;

import 'dart:convert';

import 'package:flutter/foundation.dart' show ChangeNotifier;

import 'formato.dart';
import 'navegador.dart';
import 'parlamentares.dart';

/// Próxima ação sugerida pelo motivo que a fonte escreveu.
String proximaAcao(Map<String, dynamic> o) {
  final m = semAcento(mapa(o['detalhes'])['motivo_impedimento']);
  final autor = texto(autorEmenda(o), 'autor da emenda');
  if (m.isEmpty) {
    return 'Pedir ao órgão, por escrito, o motivo do impedimento.';
  }
  if (m.contains('solicitacao do autor')) {
    return 'Falar com o gabinete de $autor e perguntar se a indicação será '
        'refeita.';
  }
  if (m.contains('rejeicao')) {
    return 'Pedir ao órgão o parecer que rejeitou o plano de trabalho e '
        'corrigir o que ele aponta.';
  }
  if (m.contains('nao envio')) {
    return 'Perguntar ao órgão se há nova janela para enviar o plano de '
        'trabalho e deixar o plano pronto.';
  }
  if (m.contains('complementacao') || m.contains('ajuste')) {
    return 'Fazer o ajuste pedido no plano de trabalho e perguntar ao órgão '
        'se há nova janela.';
  }
  if (m.contains('70%') || m.contains('despesas de capital')) {
    return 'Rever com o gabinete de $autor a parte da emenda que vai para '
        'investimento.';
  }
  if (m.contains('falta de analise')) {
    return 'Perguntar ao órgão se a análise do plano será retomada e em que '
        'data.';
  }
  return 'Perguntar ao órgão o que falta para retirar o impedimento.';
}

class Pauta {
  const Pauta({this.responsavel = '', this.prazo});

  final String responsavel;
  final DateTime? prazo;

  bool get vazia => responsavel.isEmpty && prazo == null;
}

/// Responsável e prazo de cada pauta, guardados só neste aparelho.
class Pautas extends ChangeNotifier {
  Pautas(this._navegador) {
    try {
      final v = jsonDecode(_navegador.lerLocal(chave) ?? '{}');
      if (v is Map) {
        for (final e in v.entries) {
          final p = mapa(e.value);
          _por['${e.key}'] = Pauta(
            responsavel: texto(p['responsavel']),
            prazo: DateTime.tryParse(texto(p['prazo'])),
          );
        }
      }
    } on FormatException {
      // Conteúdo estragado: começa vazio.
    }
  }

  static const chave = 'desenvolveto.radar.pautas.v1';

  final Navegador _navegador;
  final _por = <String, Pauta>{};

  Pauta de(Object? id) => _por['$id'] ?? const Pauta();

  /// `false` quando o navegador não deixa guardar.
  bool definir(Object? id, Pauta p) {
    if (p.vazia) {
      _por.remove('$id');
    } else {
      _por['$id'] = p;
    }
    final guardou = _navegador.gravarLocal(
      chave,
      jsonEncode({
        for (final e in _por.entries)
          e.key: {
            'responsavel': e.value.responsavel,
            'prazo': e.value.prazo?.toIso8601String().substring(0, 10) ?? '',
          },
      }),
    );
    notifyListeners();
    return guardou;
  }
}

/// Um recorte com nome: guarda o endereço inteiro, não só a lista.
class Titulo {
  const Titulo(this.nome, this.endereco);

  final String nome;
  final Map<String, String> endereco;
}

/// Títulos salvos pela pessoa, só neste aparelho.
class Titulos extends ChangeNotifier {
  Titulos(this._navegador) {
    try {
      final v = jsonDecode(_navegador.lerLocal(chave) ?? '[]');
      for (final t in lista(v).map(mapa)) {
        final nome = texto(t['nome']);
        if (nome.isEmpty) continue;
        salvos.add(
          Titulo(nome, {
            for (final e in mapa(t['endereco']).entries) e.key: texto(e.value),
          }),
        );
      }
    } on FormatException {
      // Conteúdo estragado: começa vazio.
    }
  }

  static const chave = 'desenvolveto.radar.titulos.v1';
  static const limiteNome = 60;

  final Navegador _navegador;
  final salvos = <Titulo>[];

  static String _marca(Map<String, String> e) =>
      (e.entries.map((x) => '${x.key}=${x.value}').toList()..sort()).join('&');

  /// O título salvo que descreve exatamente esta tela.
  Titulo? de(Map<String, String> endereco) =>
      salvos.where((t) => _marca(t.endereco) == _marca(endereco)).firstOrNull;

  bool salvar(String nome, Map<String, String> endereco) {
    final n = nome.trim();
    if (n.isEmpty) return true;
    final t = Titulo(
      n.length > limiteNome ? n.substring(0, limiteNome) : n,
      Map.of(endereco),
    );
    salvos
      ..removeWhere(
        (s) =>
            semAcento(s.nome) == semAcento(t.nome) ||
            _marca(s.endereco) == _marca(endereco),
      )
      ..add(t);
    return _gravar();
  }

  bool apagar(Titulo t) {
    salvos.remove(t);
    return _gravar();
  }

  bool _gravar() {
    final guardou = _navegador.gravarLocal(
      chave,
      jsonEncode([
        for (final t in salvos) {'nome': t.nome, 'endereco': t.endereco},
      ]),
    );
    notifyListeners();
    return guardou;
  }
}
