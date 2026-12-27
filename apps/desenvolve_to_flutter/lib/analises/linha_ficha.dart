/// A forma comum de um dado na ficha do município: número, o que ele mede,
/// origem e data. A linha inteira é o botão que abre o detalhe.
/// Desenho: página “5. Fontes oficiais” do protótipo.
library;

import 'package:material_ui/material_ui.dart';

import '../cerrado.dart';
import 'blocos_view.dart';
import 'fontes.dart';

class AssuntoFicha extends StatelessWidget {
  const AssuntoFicha(this.nome, {super.key});

  final String nome;

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.only(top: 20),
    child: Semantics(
      header: true,
      child: Text(nome, style: sans(14, peso: FontWeight.w700, altura: 1.45)),
    ),
  );
}

Widget textoDetalhe(String s) => Padding(
  padding: const EdgeInsets.only(bottom: 8),
  child: Text(s, style: sans(13, cor: Cerrado.texto, altura: 1.45)),
);

class LinhaFicha extends StatefulWidget {
  const LinhaFicha({
    super.key,
    required this.titulo,
    required this.apoio,
    required this.origem,
    required this.situacao,
    required this.detalhe,
    this.valor = '',
  });

  final String titulo;

  /// Vazio quando não há registro ou leitura: nunca zero.
  final String valor;
  final String apoio;

  /// Órgão e data; os vazios não aparecem.
  final List<String> origem;
  final SituacaoFonte situacao;
  final List<Widget> detalhe;

  @override
  State<LinhaFicha> createState() => _LinhaFichaState();
}

class _LinhaFichaState extends State<LinhaFicha> {
  var _aberta = false;

  @override
  Widget build(BuildContext context) {
    final origem = [
      ...widget.origem,
      if (widget.situacao == SituacaoFonte.copiaAntiga) 'base antiga',
    ].where((s) => s.isNotEmpty).join(' · ');
    return Container(
      decoration: const BoxDecoration(
        border: Border(bottom: BorderSide(color: Cerrado.borda)),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          MergeSemantics(
            child: Semantics(
              expanded: _aberta,
              child: TextButton(
                onPressed: () => setState(() => _aberta = !_aberta),
                style: focoVisivel(
                  TextButton.styleFrom(
                    foregroundColor: Cerrado.vereda,
                    alignment: Alignment.centerLeft,
                    padding: const EdgeInsets.symmetric(vertical: 12),
                    minimumSize: const Size(48, 48),
                    visualDensity: VisualDensity.standard,
                    shape: const RoundedRectangleBorder(borderRadius: Raio.p),
                  ),
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Row(
                      children: [
                        Expanded(
                          // Com letra ampliada, o valor desce em vez de cortar.
                          child: Wrap(
                            alignment: WrapAlignment.spaceBetween,
                            crossAxisAlignment: WrapCrossAlignment.center,
                            spacing: 8,
                            children: [
                              Text(
                                widget.titulo,
                                style: sans(
                                  15,
                                  cor: Cerrado.texto,
                                  peso: FontWeight.w700,
                                  altura: 1.4,
                                ),
                              ),
                              if (widget.valor.isNotEmpty)
                                Text(
                                  widget.valor,
                                  style: titulo(
                                    17,
                                    cor: Cerrado.vereda,
                                    altura: 1.35,
                                  ),
                                ),
                            ],
                          ),
                        ),
                        const SizedBox(width: 8),
                        Icon(
                          _aberta ? Icons.expand_less : Icons.expand_more,
                          size: 24,
                          color: Cerrado.vereda,
                        ),
                      ],
                    ),
                    const SizedBox(height: 4),
                    Text(
                      widget.apoio,
                      style: sans(13, cor: Cerrado.textoSuave, altura: 1.5),
                    ),
                    const SizedBox(height: 4),
                    Row(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Container(
                          width: 8,
                          height: 8,
                          margin: const EdgeInsets.only(top: 5, right: 8),
                          decoration: BoxDecoration(
                            shape: BoxShape.circle,
                            color: corDoTom(widget.situacao.tom),
                          ),
                        ),
                        Expanded(child: Text(origem, style: rotulo())),
                      ],
                    ),
                  ],
                ),
              ),
            ),
          ),
          if (_aberta) _detalhe(),
        ],
      ),
    );
  }

  Widget _detalhe() => Container(
    margin: const EdgeInsets.only(bottom: 12),
    padding: const EdgeInsets.fromLTRB(12, 12, 12, 4),
    decoration: const BoxDecoration(color: Cerrado.papel, borderRadius: Raio.m),
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: widget.detalhe,
    ),
  );
}
