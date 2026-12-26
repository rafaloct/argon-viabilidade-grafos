import 'dart:js_interop';
import 'dart:typed_data';

import 'package:web/web.dart' as web;

bool baixarArquivo(String nome, List<int> bytes, String tipo) {
  final blob = web.Blob(
    [Uint8List.fromList(bytes).toJS].toJS,
    web.BlobPropertyBag(type: tipo),
  );
  final url = web.URL.createObjectURL(blob);
  final a = web.HTMLAnchorElement()
    ..href = url
    ..download = nome;
  web.document.body!.append(a);
  a
    ..click()
    ..remove();
  web.URL.revokeObjectURL(url);
  return true;
}
