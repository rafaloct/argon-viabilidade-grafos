/// Entrega de arquivo ao usuário: download no navegador; fora da web não há
/// download direto e a tela orienta a usar o site.
library;

export 'baixar_outros.dart' if (dart.library.js_interop) 'baixar_web.dart';
