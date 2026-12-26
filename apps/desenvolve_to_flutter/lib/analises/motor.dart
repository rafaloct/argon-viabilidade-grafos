/// Acesso ao motor de cálculo do servidor — as mesmas rotas públicas que a
/// interface anterior usa. Nenhuma chamada daqui grava projeto.
library;

import 'dart:async';
import 'dart:convert';

import 'package:flutter/foundation.dart' show kIsWeb;
import 'package:http/http.dart' as http;

import 'formato.dart';

const enderecoPublico = 'https://desenvolveto.ipexdesenvolvimento.cloud';

class FalhaDoMotor implements Exception {
  const FalhaDoMotor(this.mensagem, {this.codigo, this.pendencias = const []});

  final String mensagem;

  /// Código de negócio do servidor (ex.: `EFNO_CNPJ_PENDENTE`).
  final String? codigo;
  final List<String> pendencias;

  @override
  String toString() => mensagem;
}

class Motor {
  Motor({
    http.Client? cliente,
    Uri? base,
    this.espera = const Duration(seconds: 3),
  }) : _cliente = cliente ?? http.Client(),
       _base = base ?? (kIsWeb ? Uri.base : Uri.parse(enderecoPublico));

  final http.Client _cliente;
  final Uri _base;

  /// Pausa antes da segunda tentativa quando o servidor está reiniciando.
  final Duration espera;

  Uri endereco(String rota) => _base.resolve(rota);

  Future<Map<String, dynamic>> calcular(
    String rota,
    Map<String, dynamic> insumos, [
    Map<String, dynamic> extras = const {},
  ]) => _json(
    () => _cliente.post(
      endereco(rota),
      headers: const {'Content-Type': 'application/json'},
      body: jsonEncode({'inputs': insumos, ...extras}),
    ),
  );

  Future<Map<String, dynamic>> ler(String rota) =>
      _json(() => _cliente.get(endereco(rota)));

  /// Arquivo binário (planilha XLSX).
  Future<List<int>> arquivo(String rota, Map<String, dynamic> insumos) async {
    final r = await _enviar(
      () => _cliente.post(
        endereco(rota),
        headers: const {'Content-Type': 'application/json'},
        body: jsonEncode({'inputs': insumos, 'persist_graph': false}),
      ),
    );
    if (r.statusCode >= 400) throw _falha(r);
    return r.bodyBytes;
  }

  Future<http.Response> _enviar(Future<http.Response> Function() pedir) async {
    try {
      return await pedir().timeout(const Duration(seconds: 100));
    } on TimeoutException {
      throw const FalhaDoMotor(
        'O cálculo demorou demais para responder. Tente de novo.',
      );
    } on http.ClientException {
      throw const FalhaDoMotor(
        'Sem conexão com o servidor de cálculo. Verifique a internet e tente '
        'de novo.',
      );
    }
  }

  Future<Map<String, dynamic>> _json(
    Future<http.Response> Function() pedir,
  ) async {
    var r = await _enviar(pedir);
    if (_corpo(r) == null) {
      // Página do gateway no lugar do JSON: o servidor está reiniciando.
      await Future<void>.delayed(espera);
      r = await _enviar(pedir);
    }
    if (r.statusCode >= 400) throw _falha(r);
    final corpo = _corpo(r);
    if (corpo is! Map) {
      throw const FalhaDoMotor(
        'O servidor está reiniciando. Tente de novo em alguns segundos.',
      );
    }
    return corpo.cast<String, dynamic>();
  }

  Object? _corpo(http.Response r) {
    try {
      return jsonDecode(utf8.decode(r.bodyBytes));
    } on FormatException {
      return null;
    }
  }

  FalhaDoMotor _falha(http.Response r) {
    final corpo = mapa(_corpo(r));
    final detalhe = corpo['detail'];
    if (detalhe is Map) {
      return FalhaDoMotor(
        texto(
          detalhe['message'] ?? detalhe['mensagem'],
          'O servidor recusou o pedido.',
        ),
        codigo: texto(detalhe['code']),
        pendencias: [for (final p in lista(detalhe['pendencias'])) '$p'],
      );
    }
    if (detalhe is List && detalhe.isNotEmpty) {
      return FalhaDoMotor(
        detalhe.map((d) => texto(mapa(d)['msg'], '$d')).join('; '),
      );
    }
    return FalhaDoMotor(
      texto(detalhe, 'O servidor respondeu com erro ${r.statusCode}.'),
    );
  }
}
