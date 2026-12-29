import 'dart:convert';
import 'dart:io';

import 'package:desenvolve_to_triovia/analises/formato.dart';
import 'package:desenvolve_to_triovia/analises/leitura.dart';
import 'package:desenvolve_to_triovia/analises/memoria_csv.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('traz dados, premissas e método; protege fórmula e documento', () {
    final csv = memoriaCsv(
      {
        'razao_social': '=1+1',
        'cnpj_ou_cpf': '00.000.000/0000-00',
        'produto_principal': 'Queijo; coalho',
        'preco_venda_principal_kg': 2.2,
      },
      {
        'regime_tributario': {'codigo': 'lucro_real', 'escolhido': true},
        'transparencia': {
          'premissas': [
            {
              'nome': 'Energia',
              'valor': 'x',
              'origem': 'padrão',
              'onde_mudar': 'y',
            },
          ],
          'metodo': ['O VPL soma os saldos.'],
        },
      },
    );
    expect(csv, startsWith('\ufeff'));
    expect(csv, contains("razao_social;'=1+1"));
    expect(csv, contains('"Queijo; coalho"'));
    expect(csv, contains('preco_venda_principal_kg;2,2'));
    expect(csv, contains('Energia;x;padrão;y'));
    expect(csv, contains('O VPL soma os saldos.'));
    expect(csv, isNot(contains('00.000.000')));
    expect(csv, contains('SIMULAÇÃO PRÉ-PROTOCOLO'));
    expect(csv, contains('Regime tributário;Lucro Real'));
  });

  test('os números são os da tela, e o negativo continua número', () {
    final casos = mapa(
      mapa(
        jsonDecode(
          utf8.decode(
            gzip.decode(
              File('test/fixtures/paridade_legado.json.gz').readAsBytesSync(),
            ),
          ),
        ),
      )['casos'],
    );
    for (final nome in ['base', 'prejuizo', 'icms_st']) {
      final caso = mapa(casos[nome]);
      final r = mapa(mapa(caso['respostas'])['/projects/evaluate']);
      final csv = memoriaCsv(mapa(caso['payload']), r);
      for (final c in indicadores(r).itens) {
        expect(csv, contains('${c.rotulo};${c.valor};'), reason: nome);
      }
      for (final b in [...dre(r), ...fluxoDeCaixa(r), ...divida(r)]) {
        for (final l in (b as Tabela).linhas) {
          expect(csv, contains(l.celulas.skip(1).join(';')), reason: nome);
        }
      }
      expect(csv, isNot(contains("'-R")));
      expect(csv, isNot(contains('11144477735')));
    }
  });

  test('giro acima do limite do FNO vira aviso; dentro, não', () {
    const alerta = 'O giro associado passa do limite do FNO 2026.';
    final aviso = avisoDoGiro({
      'giro_fno': {'alerta': alerta},
    });
    expect((aviso.single as Paragrafo).textos, contains(alerta));
    expect(
      avisoDoGiro({
        'giro_fno': {'acima_do_teto': false},
      }),
      isEmpty,
    );
    expect(avisoDoGiro({}), isEmpty, reason: 'projeto antigo não traz');
  });
}
