/// Endereço da página e memória do aparelho. Fora da web não há endereço e a
/// memória dura só enquanto o app está aberto.
library;

import 'dart:convert';

import 'package:flutter/foundation.dart' show ChangeNotifier;

import 'navegador_outros.dart'
    if (dart.library.js_interop) 'navegador_web.dart'
    as plataforma;

class Navegador {
  const Navegador();

  Map<String, String> get consulta => plataforma.lerConsulta();

  void gravarConsulta(Map<String, String> q) =>
      plataforma.gravarConsulta(_consulta(q));

  String link(Map<String, String> q) =>
      '${plataforma.origem()}/${_consulta(q)}';

  static String _consulta(Map<String, String> q) =>
      q.isEmpty ? '' : '?${Uri(queryParameters: q).query}';

  String? lerLocal(String chave) => plataforma.lerLocal(chave);

  /// `false` quando o navegador não deixa guardar (modo restrito).
  bool gravarLocal(String chave, String valor) =>
      plataforma.gravarLocal(chave, valor);
}

/// Favoritos: guardados só neste aparelho, sem conta e sem envio ao servidor.
class Favoritos extends ChangeNotifier {
  Favoritos(this._navegador) {
    try {
      final v = jsonDecode(_navegador.lerLocal(chave) ?? '[]');
      if (v is List) ids.addAll(v.whereType<String>());
    } on FormatException {
      // Conteúdo estragado: começa vazio.
    }
  }

  static const chave = 'desenvolveto.radar.favoritos.v1';

  final Navegador _navegador;
  final ids = <String>{};

  static String municipio(String nome) => 'm:$nome';
  static String oportunidade(Object? id) => 'o:$id';

  bool tem(String id) => ids.contains(id);

  bool alternar(String id) {
    if (!ids.remove(id)) ids.add(id);
    return _gravar();
  }

  bool apagarTodos() {
    ids.clear();
    return _gravar();
  }

  bool _gravar() {
    final guardou = _navegador.gravarLocal(chave, jsonEncode(ids.toList()));
    notifyListeners();
    return guardou;
  }
}
