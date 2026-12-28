import 'package:desenvolve_to_triovia/analises/banco.dart';
import 'package:desenvolve_to_triovia/analises/leitura.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('bloqueador ativo é o título, com o motivo e os documentos', () {
    final p = situacaoPreProtocolo({
      'parecer': 'travar',
      'bloqueadores': [
        {'item': 'Garantias abaixo de 130% do crédito'},
      ],
      'resumo': {'documentos_bloqueantes_total': 31},
    });
    expect(p.titulo, 'Situação pré-protocolo: Não avançar ainda');
    expect(p.tom, Tom.ruim);
    expect(p.texto, contains('Garantias abaixo de 130% do crédito'));
    expect(p.texto, contains('Documentos que faltam para o protocolo: 31.'));
  });

  test('situação e leitura completa usam o mesmo rótulo', () {
    for (final parecer in ['seguir', 'travar', 'ressalvas']) {
      final d = {'parecer': parecer};
      final alto = situacaoPreProtocolo(d);
      final aba = parecerDoBanco(d).first as Paragrafo;
      expect(aba.titulo.split(' — ').last, alto.titulo.split(': ').last);
      expect(aba.tom, alto.tom);
    }
  });
}
