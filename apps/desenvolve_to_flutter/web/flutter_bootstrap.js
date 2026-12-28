{{flutter_js}}
{{flutter_build_config}}

// O servidor informa o endereço do motor gráfico, que só muda quando o Flutter
// muda. Sem a informação (flutter run), vale o padrão.
const motor = document.querySelector('meta[name="motor-grafico"]');
_flutter.loader.load(motor ? { config: { canvasKitBaseUrl: motor.content } } : {});
