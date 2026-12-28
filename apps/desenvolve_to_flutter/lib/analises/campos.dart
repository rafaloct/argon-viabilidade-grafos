/// Campos do formulário com o rótulo por fora, como na interface anterior.
library;

import 'package:material_ui/material_ui.dart';

import '../cerrado.dart';
import 'formato.dart';

class _Moldura extends StatelessWidget {
  const _Moldura(this.rotulo, this.porque, this.child);

  final String rotulo;
  final String porque;
  final Widget child;

  @override
  Widget build(BuildContext context) => Column(
    crossAxisAlignment: CrossAxisAlignment.stretch,
    children: [
      // O leitor de tela recebe o rótulo no próprio campo.
      ExcludeSemantics(
        child: Text(
          rotulo,
          style: sans(14, cor: Cerrado.textoSuave, peso: FontWeight.w600),
        ),
      ),
      const SizedBox(height: 5.6),
      Semantics(label: rotulo, child: child),
      if (porque.isNotEmpty) ...[
        const SizedBox(height: 7),
        Text.rich(
          TextSpan(
            children: [
              TextSpan(
                text: 'Por que perguntamos: ',
                style: sans(
                  12,
                  cor: Cerrado.solo,
                  peso: FontWeight.w700,
                  altura: 1.45,
                ),
              ),
              TextSpan(text: porque),
            ],
          ),
          style: sans(12, altura: 1.45),
        ),
      ],
    ],
  );
}

class CampoTexto extends StatelessWidget {
  const CampoTexto({
    super.key,
    required this.controle,
    required this.rotulo,
    this.porque = '',
    this.dica = '',
    this.numerico = false,
    this.aoMudar,
  });

  final TextEditingController controle;
  final String rotulo;
  final String porque;
  final String dica;
  final bool numerico;
  final ValueChanged<String>? aoMudar;

  @override
  Widget build(BuildContext context) => _Moldura(
    rotulo,
    porque,
    ValueListenableBuilder(
      valueListenable: controle,
      builder: (_, valor, _) {
        // Ponto pode ser milhar ou decimal: a pessoa vê como o número foi lido.
        final lido = numerico ? lidoComo(valor.text) : null;
        return TextField(
          controller: controle,
          onChanged: aoMudar,
          keyboardType: numerico
              ? const TextInputType.numberWithOptions(decimal: true)
              : null,
          style: sans(15, cor: Cerrado.texto, altura: 1.25),
          decoration: InputDecoration(
            hintText: dica.isEmpty ? null : dica,
            hintStyle: sans(14, cor: Cerrado.textoSuave, altura: 1.25),
            helperText: lido == null ? null : 'Lido como $lido',
            helperStyle: sans(13, cor: Cerrado.vereda, peso: FontWeight.w600),
          ),
        );
      },
    ),
  );
}

class CampoLista extends StatelessWidget {
  const CampoLista({
    super.key,
    required this.rotulo,
    required this.valor,
    required this.opcoes,
    required this.aoMudar,
    this.porque = '',
  });

  final String rotulo;
  final String valor;
  final Map<String, String> opcoes;
  final ValueChanged<String> aoMudar;
  final String porque;

  @override
  Widget build(BuildContext context) => _Moldura(
    rotulo,
    porque,
    DropdownButtonFormField<String>(
      // A escolha também muda por fora (modelo, cenário aplicado).
      key: ValueKey(valor),
      initialValue: valor,
      isExpanded: true,
      // Opção comprida quebra linha e o campo cresce: nada de reticências nem de
      // linha escondida.
      isDense: false,
      itemHeight: null,
      decoration: const InputDecoration(
        contentPadding: EdgeInsets.symmetric(horizontal: 14),
      ),
      menuMaxHeight: 420,
      style: sans(14, cor: Cerrado.texto, altura: 1.25),
      items: [
        for (final e in {
          ...opcoes,
          if (!opcoes.containsKey(valor)) valor: valor,
        }.entries)
          DropdownMenuItem(
            value: e.key,
            child: Padding(
              padding: const EdgeInsets.symmetric(vertical: 4),
              child: Text(e.value),
            ),
          ),
      ],
      onChanged: (v) => aoMudar(v ?? ''),
    ),
  );
}
