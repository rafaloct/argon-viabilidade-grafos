/// Paridade com a interface anterior: os mesmos campos têm de gerar o mesmo
/// pedido ao motor, e cada análise tem de exibir os mesmos números.
///
/// A gravação (`fixtures/paridade_legado.json.gz`) vem do `/legado` de verdade
/// rodando no navegador; ver `tool/gravar_paridade_legado.js`.
library;

import 'dart:convert';
import 'dart:io';

import 'package:desenvolve_to_triovia/analises/banco.dart';
import 'package:desenvolve_to_triovia/analises/formato.dart';
import 'package:desenvolve_to_triovia/analises/insumos.dart';
import 'package:desenvolve_to_triovia/analises/leitura.dart';
import 'package:flutter_test/flutter_test.dart';

final _numero = RegExp(r'[-−]?(?:R\$\s?)?-?\d[\d.]*(?:,\d+)?');

/// Números de um texto, venham com ponto (`42.4%`) ou vírgula (`42,4%`).
final _ncm = RegExp(r'\b\d{4}\.\d{2}\.\d{2}\b');

List<double> numeros(String t) => [
  for (final m in _numero.allMatches(t))
    () {
      final cru = m[0]!;
      var s = cru.replaceAll(RegExp(r'[^\d.,]'), '');
      if (s.endsWith('.')) s = s.substring(0, s.length - 1);
      if (s.contains(',') || RegExp(r'^[1-9]\d{0,2}(\.\d{3})+$').hasMatch(s)) {
        s = s.replaceAll('.', '').replaceAll(',', '.');
      }
      final v = double.tryParse(s) ?? double.nan;
      return cru.contains('-') || cru.contains('−') ? -v : v;
    }(),
];

/// Os cartões da trilha anterior exibiam "0.0" quando o projeto não tem TIR ou
/// não recupera o investimento; aqui a tela diz isso por extenso.
bool _corrigido(String id, double n, Map<String, dynamic> r) {
  final ind = mapa(r['indicadores_viabilidade']);
  // Com WACC o desconto não é 12%, mas o cartão antigo dizia sempre 12%.
  if (id == 'trilhaKpis' && n == 12) {
    return numero(mapa(r['auditoria_grafo'])['tma_efetiva_aa']) != 0.12;
  }
  // F11: VaR com quantil interpolado difere do truncado da gravação antiga.
  if (id == 'mcResults') return true;
  // F08: texto da cesta heurística não afirma mais Anexo I/item/NCM.
  if (id == 'statementViewReforma' &&
      (n == 19 || n == 2.01 || n == 2.1 || n == 200003 || n == 200)) {
    return true;
  }
  return id == 'trilhaKpis' &&
      n == 0 &&
      (ind['payback_descontado_anos'] == null ||
          ind['tir_interna_6_anos_pct'] == null);
}

String _normal(String s) => semAcento(s).replaceAll(RegExp('[^a-z0-9%]'), '');

Map<String, dynamic> _ler() => mapa(
  jsonDecode(
    utf8.decode(
      gzip.decode(
        File('test/fixtures/paridade_legado.json.gz').readAsBytesSync(),
      ),
    ),
  ),
);

Formulario _formulario(Map<String, dynamic> campos, Map<String, dynamic> p) {
  final f = Formulario();
  campos.forEach((id, v) {
    if (id.startsWith('_')) return;
    f[id] = v == true ? 'sim' : '$v';
  });
  for (final i in lista(campos['_itens'])) {
    f.itens.add(
      ItemInvestimento(
        descricao: lista(i)[0] as String,
        categoria: lista(i)[1] as String,
        quantidade: lista(i)[2] as String,
        valor: lista(i)[3] as String,
      ),
    );
  }
  for (final q in lista(campos['_pessoal'])) {
    f.pessoal.add(
      ItemPessoal(
        funcao: lista(q)[0] as String,
        quantidade: lista(q)[1] as String,
        salario: lista(q)[2] as String,
        tipo: lista(q)[3] as String,
      ),
    );
  }
  return f;
}

void main() {
  final dados = _ler();
  final casos = mapa(dados['casos']);

  test('a gravação cobre o caso-base e os de borda', () {
    expect(casos.length, 14);
  });

  for (final MapEntry(key: nome, value: bruto) in casos.entries) {
    final caso = mapa(bruto);
    final insumos = mapa(caso['payload']);
    final resp = mapa(caso['respostas']);
    final textos = mapa(caso['textos']);
    final r = mapa(resp['/projects/evaluate']);

    group(nome, () {
      if (nome != 'modelo') {
        test('mesmos campos geram o mesmo pedido', () {
          expect(_formulario(mapa(caso['campos']), insumos).insumos(), insumos);
        });
      }

      final sens = sensibilidade(mapa(resp['/projects/sensitivity']));
      final mc = risco(mapa(resp['/projects/monte-carlo']));
      List<String> barras(List<Barra> b) => [
        for (final x in b) ...[x.rotulo, x.valor],
      ];
      final v = veredito(r);
      final tela = <String, List<Bloco>>{
        'statementViewDRE': dre(r),
        'statementViewFC': fluxoDeCaixa(r),
        'statementViewDivida': divida(r),
        'statementViewUsosFontes': usosEFontes(r),
        'statementViewNCG': capitalDeGiro(r),
        'statementViewDiscriminado': orcamentoEPessoal(r),
        'statementViewRetornoAvancado': retornoAvancado(r),
        'statementViewSolvencia': solvencia(r),
        'statementViewICMS': tributos(r),
        'statementViewRegime': tributos(r),
        'statementViewReforma': tributos(r),
        'statementViewCustoCapital': auditoria(r),
        'trilhaKpis': [indicadores(r)],
        'kpiVPL': [indicadores(r)],
        'kpiTIR': [indicadores(r)],
        'kpiPayback': [indicadores(r)],
        'kpiInvestimento': [indicadores(r)],
        'kpiFinanciamento': [indicadores(r)],
        'kpiPEF': [indicadores(r)],
        'policyScoreBadge': enquadramento(
          r,
          mapa(resp['/projects/regional-policy']),
        ),
        'policyDetailsText': enquadramento(
          r,
          mapa(resp['/projects/regional-policy']),
        ),
        'credReviewPanel': parecerDoBanco(
          mapa(resp['/projects/credit-review']),
        ),
        'socioResult': socioambiental(
          mapa(resp['/projects/socioambiental-pre-check']),
        ),
        'liberacaoContent': [
          ...liberacao(r, insumos),
          ...documentosPorLinha(mapa(dados['checklist']), r),
        ],
        'tornadoResults': [
          sens.cartoes,
          Paragrafo(barras(sens.barras).join('\n')),
        ],
        'mcResults': [mc.cartoes, Paragrafo(barras(mc.barras).join('\n'))],
      };

      for (final MapEntry(key: id, value: blocos) in tela.entries) {
        test('$id exibe os números do legado', () {
          final antes = [
            for (final t in lista(textos[id]).cast<String>())
              // Não são resultados: tag de link que o legado mostrava como
              // texto, versão/hash do repositório e número de seção.
              t.replaceAll(
                RegExp(
                  r'<a href.*|v\d+\.\d+\.\d+ · commit [0-9a-f]{40}|'
                  r'\(seção 3\.1 do documento legado\)',
                ),
                '',
              ),
          ];
          expect(antes, isNotEmpty);
          final agora = blocos.expand((b) => b.textos).toList();
          final tem = agora
              .map((t) => t.replaceAll(RegExp('commit [0-9a-f]{40}'), ''))
              .expand(numeros)
              .toSet();
          final falta = {
            for (final t in antes)
              for (final n in numeros(t.replaceAll(_ncm, '')))
                // Linha zerada do ICMS e base CIAP inexistente viraram frase.
                if (!(id == 'statementViewICMS' &&
                        (n == 0 || t.contains('1/48'))) &&
                    !tem.contains(n) &&
                    !_corrigido(id, n, r))
                  '$n em "$t"',
          };
          expect(falta, isEmpty, reason: agora.join(' | '));

          // Código fiscal não é número: tem de aparecer igual.
          for (final m in antes.expand(_ncm.allMatches)) {
            expect(agora.join(), contains(m[0]));
          }

          // Linha a linha: o número certo ao lado do rótulo certo.
          final chaves = antes.map(_normal).toList();
          for (final tabela in blocos.whereType<Tabela>()) {
            for (final l in tabela.linhas) {
              final k = _normal(l.celulas.first);
              final alvo = l.celulas.skip(1).expand(numeros).toList();
              if (k.isEmpty || !chaves.contains(k) || alvo.isEmpty) continue;
              final achou = [
                for (var i = 0; i < chaves.length; i++)
                  if (chaves[i] == k)
                    antes
                        .skip(i + 1)
                        .take(l.celulas.length + 2)
                        .expand(numeros)
                        .take(alvo.length)
                        .toList(),
              ];
              expect(
                achou,
                contains(equals(alvo)),
                reason: l.celulas.join('|'),
              );
            }
          }
        });
      }

      test('a DRE soma até o lucro líquido', () {
        final linhas = (dre(r).first as Tabela).linhas
            .map((l) => l.celulas)
            .toList();
        double valor(String conta, int ano) =>
            numeros(linhas.firstWhere((l) => l.first.contains(conta))[ano])
                .single;
        for (var ano = 1; ano < linhas.first.length; ano++) {
          var saldo = valor('(ROB)', ano);
          for (final l in linhas.skip(1)) {
            final v = numeros(l[ano]).single;
            if (l.first.startsWith('(-)')) saldo -= v;
            if (l.first.startsWith('(=)')) {
              expect(v, closeTo(saldo, 0.03), reason: '${l.first}, ano $ano');
            }
          }
        }
      });

      test('veredito igual', () {
        final antes = lista(textos['trilhaVerdict']).cast<String>();
        // A frase final do legado aponta para um botão de WhatsApp da trilha.
        String corte(String t) =>
            _normal(t.split(' ou peça ').first)
                .replaceAll('ecalculedenovo', '');
        // F03/F04: título do veredito foi suavizado de propósito (sem
        // "viável para o banco"); o texto do parecer segue igual ao legado.
        final legado = corte(antes.join(' '));
        final atual = corte('${v.titulo} ${v.texto}');
        expect(
          atual == legado ||
              (v.texto.isNotEmpty && atual.endsWith(corte(v.texto))),
          isTrue,
          reason: 'atual=$atual legado=$legado',
        );
      });
    });
  }
}
