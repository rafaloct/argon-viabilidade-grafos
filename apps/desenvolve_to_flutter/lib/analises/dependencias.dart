/// Mapa de dependências do cálculo: seleção de pontos por visão, conexões
/// condensadas, linhagem de um número e posição no desenho.
library;

import 'dart:math' as math;

import 'formato.dart';

/// Espinha dorsal da decisão (Visão Executiva), igual à da interface anterior.
const pontosChave = {
  'produto_principal', 'municipio', 'capacidade_instalada_anual_kg', //
  'preco_venda_principal_kg', 'preco_materia_prima_kg',
  'obras_civis_total_rs', 'maquinas_equipamentos_total_rs',
  'terreno_realizado_rs', 'folha_direta_anual_rs',
  'pct_financiamento_fomento', 'tma_desconto_anual',
  'taxa_juros_anual_pos_carencia', 'curva_ocupacao_capacidade',
  'inv_total_empreendimento', 'custo_projeto_total', 'fin_total',
  'rob', 'rol_receita_liquida', 'cpv_total', 'lucro_bruto',
  'desp_operacionais', 'lucro_op_liquido', 'lucro_liquido',
  'cap_giro_proprio', 'usos_totais', 'auto_geracao_caixa',
  'margem_contribuicao', 'vp_fluxos_descontados',
  'enquadramento_banco', 'enquadramento_fundo', 'enquadramento_porte',
  'vpl_liquido', 'tir_anual_6y', 'tir_projeto_fcff', 'tir_acionista_fcfe',
  'payback_descontado_anos', 'peo_rs', 'pef_rs', 'icsd_cfads',
  'carta_consulta_total', 'saldo_credor_icms', 'cronograma_mensal_divida',
};

class Ponto {
  const Ponto(this.chave, this.tipo, this.bloco, this.formula, this.valor);

  final String chave;
  final String tipo;
  final String bloco;
  final String formula;
  final String valor;

  String get rotuloTipo => switch (tipo) {
    'INPUT_ROOT' => 'Entrada',
    'LEGAL_RULE' => 'Regra Legal',
    'TERMINAL_KPI' => 'KPI Final',
    _ => 'Cálculo',
  };
}

class Ligacao {
  const Ligacao(this.de, this.para, {this.condensada = false});

  final String de;
  final String para;
  final bool condensada;
}

class Dependencias {
  Dependencias(Map<String, dynamic> resposta) {
    final g = mapa(resposta['graph']);
    final titulos = {
      for (final b in lista(g['blocks']).map(mapa))
        texto(b['id']): texto(b['titulo']),
    };
    for (final n in lista(g['nodes']).map(mapa)) {
      final chave = texto(n['node_key']);
      pontos[chave] = Ponto(
        chave,
        texto(n['node_type']),
        titulos[n['block']] ?? 'Outros',
        texto(n['formula_expr'], 'Valor de Entrada / Parâmetro'),
        _valor(mapa(n['node_value'])['value']),
      );
    }
    for (final e in lista(g['edges']).map(mapa)) {
      final l = Ligacao(
        texto(e['source_node_key']),
        texto(e['target_node_key']),
      );
      ligacoes.add(l);
      _saidas.putIfAbsent(l.de, () => []).add(l.para);
      _entradas.putIfAbsent(l.para, () => []).add(l.de);
    }
  }

  final Map<String, Ponto> pontos = {};
  final List<Ligacao> ligacoes = [];
  final Map<String, List<String>> _saidas = {};
  final Map<String, List<String>> _entradas = {};

  static String _valor(Object? v) => switch (v) {
    null => '—',
    final num n => cru(n),
    final List<dynamic> l => l.map(_valor).join(' · '),
    final Map<dynamic, dynamic> m =>
      m.entries.map((e) => '${e.key}: ${_valor(e.value)}').join(' · '),
    final bool b => b ? 'sim' : 'não',
    _ => '$v',
  };

  int entradasDiretas(String chave) => _entradas[chave]?.length ?? 0;

  /// O ponto e tudo que o alimenta ("Explique este número").
  Set<String> linhagem(String chave) {
    final vistos = {chave};
    final fila = [chave];
    while (fila.isNotEmpty) {
      for (final p in _entradas[fila.removeLast()] ?? const <String>[]) {
        if (vistos.add(p)) fila.add(p);
      }
    }
    return vistos;
  }

  /// Conexões entre os pontos visíveis; com [condensar], as cadeias que
  /// passam por pontos ocultos viram uma ligação tracejada.
  List<Ligacao> entre(Set<String> visiveis, {bool condensar = false}) {
    final diretas = [
      for (final l in ligacoes)
        if (visiveis.contains(l.de) && visiveis.contains(l.para)) l,
    ];
    if (!condensar) return diretas;
    final pares = {for (final l in diretas) '${l.de}->${l.para}'};
    final extras = <Ligacao>[];
    for (final origem in visiveis) {
      final vistos = <String>{};
      final alcancados = <String>{};
      final fila = [
        for (final t in _saidas[origem] ?? const <String>[])
          if (!visiveis.contains(t) && vistos.add(t)) t,
      ];
      while (fila.isNotEmpty) {
        for (final prox in _saidas[fila.removeLast()] ?? const <String>[]) {
          if (visiveis.contains(prox)) {
            if (prox != origem) alcancados.add(prox);
          } else if (vistos.add(prox)) {
            fila.add(prox);
          }
        }
      }
      for (final t in alcancados) {
        if (!pares.contains('$origem->$t')) {
          extras.add(Ligacao(origem, t, condensada: true));
        }
      }
    }
    return [...diretas, ...extras];
  }

  /// Camadas de cima (entradas) para baixo (resultados).
  List<List<String>> camadas(Set<String> visiveis, List<Ligacao> entre) {
    final pais = <String, List<String>>{};
    for (final l in entre) {
      pais.putIfAbsent(l.para, () => []).add(l.de);
    }
    final nivel = <String, int>{};
    int calcular(String k, Set<String> caminho) {
      final pronto = nivel[k];
      if (pronto != null) return pronto;
      if (!caminho.add(k)) return 0;
      var n = 0;
      for (final p in pais[k] ?? const <String>[]) {
        n = math.max(n, calcular(p, caminho) + 1);
      }
      caminho.remove(k);
      return nivel[k] = n;
    }

    final saida = <List<String>>[];
    for (final k in visiveis) {
      final n = calcular(k, {});
      while (saida.length <= n) {
        saida.add([]);
      }
      saida[n].add(k);
    }
    // Aproxima cada ponto da média dos que o alimentam, para cruzar menos.
    final posicao = <String, double>{};
    for (final camada in saida) {
      double peso(String k) {
        final ps = pais[k]?.map((p) => posicao[p]).nonNulls.toList() ?? [];
        return ps.isEmpty ? 0.5 : ps.reduce((a, b) => a + b) / ps.length;
      }

      final pesos = {for (final k in camada) k: peso(k)};
      camada.sort((a, b) {
        final c = pesos[a]!.compareTo(pesos[b]!);
        return c != 0 ? c : a.compareTo(b);
      });
      for (var i = 0; i < camada.length; i++) {
        posicao[camada[i]] = (i + 1) / (camada.length + 1);
      }
    }
    return saida;
  }
}
