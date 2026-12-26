final _memoria = <String, String>{};

String origem() => 'https://desenvolveto.ipexdesenvolvimento.cloud';

Map<String, String> lerConsulta() => const {};

void gravarConsulta(String consulta) {}

String? lerLocal(String chave) => _memoria[chave];

bool gravarLocal(String chave, String valor) {
  _memoria[chave] = valor;
  return true;
}
