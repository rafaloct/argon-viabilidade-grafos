/// Pauta de uma emenda impedida e os diálogos de responsável e de título.
library;

import 'package:material_ui/material_ui.dart';

import '../cerrado.dart';
import 'campos.dart';
import 'pauta.dart';
import 'radar.dart';
import 'radar_ferramentas.dart';

/// “Impedido por Rejeição do Plano” depois da palavra “Impedida” se repete.
String semImpedido(String motivo) {
  final s = motivo.replaceFirst(
    RegExp(r'^impedid[oa] (por|pel[oa]) ', caseSensitive: false),
    '',
  );
  return s.isEmpty ? motivo : s;
}

/// O impedimento antes de tudo: o que parou, por quê e o próximo passo.
class AvisoImpedimento extends StatelessWidget {
  const AvisoImpedimento(
    this.titulo,
    this.apoio, {
    super.key,
    this.acao = '',
    this.aoAbrir,
  });

  final String titulo;
  final String apoio;
  final String acao;
  final VoidCallback? aoAbrir;

  @override
  Widget build(BuildContext context) => Container(
    padding: EdgeInsets.fromLTRB(14, 12, 14, aoAbrir == null ? 12 : 2),
    decoration: BoxDecoration(
      color: Cerrado.cartao,
      borderRadius: Raio.m,
      border: Border.all(color: Cerrado.perigo, width: 1.5),
    ),
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          titulo,
          style: sans(
            16,
            cor: Cerrado.perigo,
            peso: FontWeight.w700,
            altura: 1.4,
          ),
        ),
        const SizedBox(height: 2),
        Text(apoio, style: sans(14, cor: Cerrado.texto, altura: 1.45)),
        if (aoAbrir case final f?) AcaoTexto(acao, f),
      ],
    ),
  );
}

class PautaView extends StatelessWidget {
  const PautaView(
    this.o,
    this.pautas, {
    super.key,
    this.recuo = 0,
    this.soQuemCuida = false,
  });

  final Map<String, dynamic> o;
  final Pautas pautas;
  final double recuo;

  /// Sem motivo e próxima ação, quando a tela já os mostra no topo.
  final bool soQuemCuida;

  @override
  Widget build(BuildContext context) => ListenableBuilder(
    listenable: pautas,
    builder: (context, _) {
      final p = pautas.de(o['id']);
      final prazo = p.prazo;
      return Container(
        margin: EdgeInsets.only(left: recuo, bottom: 14),
        padding: const EdgeInsets.fromLTRB(12, 10, 12, 4),
        decoration: const BoxDecoration(
          color: Cerrado.territorial,
          borderRadius: Raio.m,
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            if (!soQuemCuida) ...[
              _linha('Motivo', motivoImpedimento(o)),
              _linha('Próxima ação', proximaAcao(o)),
            ],
            _linha(
              'Responsável',
              p.responsavel.isEmpty ? 'a definir' : p.responsavel,
            ),
            _linha('Prazo', prazo == null ? 'a definir' : diaMesAno(prazo)),
            AcaoTexto(
              p.vazia
                  ? 'Definir responsável e prazo'
                  : 'Mudar responsável e prazo',
              () => _definir(context, p),
              lido:
                  '${p.vazia ? 'Definir' : 'Mudar'} responsável e prazo de '
                  '${destinoCurto(o)}',
            ),
          ],
        ),
      );
    },
  );

  static Widget _linha(String nome, String valor) => Padding(
    padding: const EdgeInsets.only(bottom: 4),
    child: Text.rich(
      TextSpan(
        children: [
          TextSpan(
            text: '$nome: ',
            style: const TextStyle(fontWeight: FontWeight.w700),
          ),
          TextSpan(text: valor),
        ],
      ),
      style: sans(13, cor: Cerrado.texto, altura: 1.45),
    ),
  );

  Future<void> _definir(BuildContext context, Pauta atual) async {
    final nova = await showDialog<Pauta>(
      context: context,
      builder: (_) => _DialogoPauta(atual, destinoCurto(o)),
    );
    if (nova == null || !context.mounted) return;
    avisarSeNaoGuardou(context, pautas.definir(o['id'], nova));
  }
}

void avisarSeNaoGuardou(BuildContext context, bool guardou) {
  if (guardou) return;
  ScaffoldMessenger.of(context).showSnackBar(
    const SnackBar(
      content: Text(
        'Este navegador não deixa guardar. Vale só até fechar a página.',
      ),
    ),
  );
}

class _DialogoPauta extends StatefulWidget {
  const _DialogoPauta(this.atual, this.lugar);

  final Pauta atual;
  final String lugar;

  @override
  State<_DialogoPauta> createState() => _DialogoPautaState();
}

class _DialogoPautaState extends State<_DialogoPauta> {
  late final _nome = TextEditingController(text: widget.atual.responsavel);
  late final _dia = TextEditingController(
    text: switch (widget.atual.prazo) {
      final d? => diaMesAno(d),
      _ => '',
    },
  );
  var _erro = '';

  @override
  void dispose() {
    _nome.dispose();
    _dia.dispose();
    super.dispose();
  }

  void _guardar() {
    final escrito = _dia.text.trim();
    final dia = escrito.isEmpty ? null : diaFinal({'prazo_submissao': escrito});
    if (escrito.isNotEmpty && dia == null) {
      setState(() => _erro = 'Escreva o dia assim: 31/01/2027.');
      return;
    }
    Navigator.pop(context, Pauta(responsavel: _nome.text.trim(), prazo: dia));
  }

  @override
  Widget build(BuildContext context) => _Dialogo(
    nome: 'Pauta de ${widget.lugar}',
    acao: 'Guardar pauta',
    aoGuardar: _guardar,
    children: [
      CampoTexto(
        controle: _nome,
        rotulo: 'Responsável',
        dica: 'Pessoa ou setor',
      ),
      const SizedBox(height: 14),
      CampoTexto(controle: _dia, rotulo: 'Prazo', dica: 'dd/mm/aaaa'),
      if (_erro.isNotEmpty) ...[
        const SizedBox(height: 8),
        Semantics(
          liveRegion: true,
          child: Text(_erro, style: sans(13, cor: Cerrado.perigo)),
        ),
      ],
      const SizedBox(height: 12),
      Text(
        'Fica só neste aparelho. Ninguém mais vê, e some se você limpar os '
        'dados do navegador.',
        style: sans(13, altura: 1.5),
      ),
    ],
  );
}

/// Pede o nome de um recorte; nulo se a pessoa desistir.
Future<String?> pedirTitulo(BuildContext context, String sugestao) =>
    showDialog<String>(
      context: context,
      builder: (_) => _DialogoTitulo(sugestao),
    );

class _DialogoTitulo extends StatefulWidget {
  const _DialogoTitulo(this.sugestao);

  final String sugestao;

  @override
  State<_DialogoTitulo> createState() => _DialogoTituloState();
}

class _DialogoTituloState extends State<_DialogoTitulo> {
  late final _nome = TextEditingController(text: widget.sugestao);

  @override
  void dispose() {
    _nome.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => _Dialogo(
    nome: 'Salvar este título',
    acao: 'Salvar título',
    aoGuardar: () {
      if (_nome.text.trim().isNotEmpty) Navigator.pop(context, _nome.text);
    },
    children: [
      CampoTexto(controle: _nome, rotulo: 'Nome'),
      const SizedBox(height: 12),
      Text(
        'Guarda a lista e os filtros de agora, com até '
        '${Titulos.limiteNome} letras. Os números são lidos de novo quando '
        'você abrir. Fica só neste aparelho.',
        style: sans(13, altura: 1.5),
      ),
    ],
  );
}

class _Dialogo extends StatelessWidget {
  const _Dialogo({
    required this.nome,
    required this.acao,
    required this.aoGuardar,
    required this.children,
  });

  final String nome;
  final String acao;
  final VoidCallback aoGuardar;
  final List<Widget> children;

  @override
  Widget build(BuildContext context) => Dialog(
    backgroundColor: Cerrado.cartao,
    surfaceTintColor: Colors.transparent,
    shape: const RoundedRectangleBorder(borderRadius: Raio.g),
    child: ConstrainedBox(
      constraints: const BoxConstraints(maxWidth: 420),
      child: SingleChildScrollView(
        padding: const EdgeInsets.all(20),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          mainAxisSize: MainAxisSize.min,
          children: [
            Semantics(
              header: true,
              child: Text(nome, style: titulo(19, altura: 1.3)),
            ),
            const SizedBox(height: 14),
            ...children,
            const SizedBox(height: 16),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: [
                FilledButton(
                  onPressed: aoGuardar,
                  style: botaoCheio(),
                  child: Text(acao),
                ),
                OutlinedButton(
                  onPressed: () => Navigator.pop(context),
                  style: botaoLeve(),
                  child: const Text('Cancelar'),
                ),
              ],
            ),
          ],
        ),
      ),
    ),
  );
}
