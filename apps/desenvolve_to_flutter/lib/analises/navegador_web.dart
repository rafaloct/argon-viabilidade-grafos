import 'package:web/web.dart' as web;

String origem() => web.window.location.origin;

Map<String, String> lerConsulta() {
  try {
    return Uri(query: web.window.location.search.replaceFirst('?', ''))
        .queryParameters;
  } on Object {
    return const {}; // Endereço malformado não impede a página de abrir.
  }
}

/// Troca o endereço sem recarregar nem criar passo no "voltar". O estado do
/// histórico é do Flutter e fica como está.
void gravarConsulta(String consulta) {
  final l = web.window.location;
  web.window.history.replaceState(
    web.window.history.state,
    '',
    '${l.pathname}$consulta${l.hash}',
  );
}

String? lerLocal(String chave) {
  try {
    return web.window.localStorage.getItem(chave);
  } on Object {
    return null;
  }
}

bool gravarLocal(String chave, String valor) {
  try {
    web.window.localStorage.setItem(chave, valor);
    return true;
  } on Object {
    return false;
  }
}
