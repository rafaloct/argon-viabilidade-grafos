import 'package:flutter/foundation.dart' show kIsWeb;
import 'package:material_ui/material_ui.dart';
import 'package:url_launcher/url_launcher.dart';

import 'fno.dart';

/// Interface da equipe já aberta no login (`#gestao` em static_index.html).
const rotaEquipe = '/equipe#gestao';

void main() => runApp(const DesenvolveToApp());

class DesenvolveToApp extends StatelessWidget {
  const DesenvolveToApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Desenvolve TO — Viabilidade FNO',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        colorScheme: ColorScheme.fromSeed(seedColor: const Color(0xFF1F5C3D)),
        useMaterial3: true,
      ),
      home: const TrilhaPage(),
    );
  }
}

/// Trilha guiada: premissas → indicadores → memorial com hash.
/// Exemplo sintético rotulado; nenhum dado real.
class TrilhaPage extends StatefulWidget {
  const TrilhaPage({super.key});

  @override
  State<TrilhaPage> createState() => _TrilhaPageState();
}

class _TrilhaPageState extends State<TrilhaPage> {
  final _investimento = TextEditingController(text: '300000');
  final _receita = TextEditingController(text: '180000');
  final _custo = TextEditingController(text: '90000');
  final _anos = TextEditingController(text: '10');
  final _juros = TextEditingController(text: '8');
  final _carencia = TextEditingController(text: '2');

  String? _erro;
  ({ProjetoFno projeto, String memorial, String hash})? _resultado;

  @override
  void dispose() {
    for (final c in [
      _investimento,
      _receita,
      _custo,
      _anos,
      _juros,
      _carencia,
    ]) {
      c.dispose();
    }
    super.dispose();
  }

  double _num(TextEditingController c) =>
      double.parse(c.text.replaceAll(',', '.'));

  void _calcular() {
    try {
      final projeto = ProjetoFno(
        investimento: _num(_investimento),
        receitaAnual: _num(_receita),
        custoAnual: _num(_custo),
        anos: int.parse(_anos.text),
        taxaJurosAnual: _num(_juros) / 100,
        carenciaAnos: int.parse(_carencia.text),
      );
      final m = memorialComHash(projeto);
      setState(() {
        _erro = null;
        _resultado = (projeto: projeto, memorial: m.memorial, hash: m.hash);
      });
    } catch (e) {
      setState(() {
        _erro = 'Confira as premissas: $e';
        _resultado = null;
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    final r = _resultado;
    final tema = Theme.of(context);
    return Scaffold(
      appBar: AppBar(
        title: const Text('Desenvolve TO — Crédito Rural (FNO)'),
      ),
      body: ListView(
        padding: const EdgeInsets.all(24),
        children: [
          Text(
            'Trilha guiada do produtor ao projeto bancário',
            style: tema.textTheme.headlineSmall,
          ),
          const SizedBox(height: 8),
          const Text(
            'Exemplo SINTÉTICO. O resultado apoia a análise do agente '
            'financeiro FNO/BASA e não promete aprovação de crédito.',
          ),
          const SizedBox(height: 16),
          OutlinedButton.icon(
            onPressed: _abrirEquipe,
            icon: const Icon(Icons.lock_outline),
            label: const Text('Acesso da equipe (login e processos)'),
            style: OutlinedButton.styleFrom(
              minimumSize: const Size.fromHeight(48),
            ),
          ),
          const SizedBox(height: 24),
          _campo(_investimento, 'Investimento (R\$)'),
          _campo(_receita, 'Receita anual esperada (R\$)'),
          _campo(_custo, 'Custo operacional anual (R\$)'),
          _campo(_anos, 'Horizonte (anos)'),
          _campo(_juros, 'Juros do financiamento (% ao ano)'),
          _campo(_carencia, 'Carência (anos, só juros)'),
          const SizedBox(height: 16),
          FilledButton(
            onPressed: _calcular,
            style: FilledButton.styleFrom(
              minimumSize: const Size.fromHeight(48),
            ),
            child: const Text('Calcular viabilidade'),
          ),
          if (_erro != null) ...[
            const SizedBox(height: 16),
            Text(_erro!, style: TextStyle(color: tema.colorScheme.error)),
          ],
          if (r != null) ...[
            const SizedBox(height: 32),
            Text('Indicadores', style: tema.textTheme.titleLarge),
            const SizedBox(height: 12),
            _linha('Parcela anual (Price)', _reais(parcelaPrice(r.projeto))),
            _linha('ICSD mínimo', icsdMinimo(r.projeto).toStringAsFixed(2)),
            _linha('VPL (desconto 10% a.a.)', _reais(vpl(r.projeto))),
            _linha(
              'TIR',
              tir(r.projeto) == null
                  ? 'indefinida'
                  : '${(tir(r.projeto)! * 100).toStringAsFixed(1)}% a.a.',
            ),
            _linha(
              'Monte Carlo (300 sims): P(ICSD ≥ 1)',
              '${(monteCarlo(r.projeto).probabilidadeIcsdMinimoOk * 100).toStringAsFixed(0)}%',
            ),
            const SizedBox(height: 24),
            Text('Memorial com hash', style: tema.textTheme.titleLarge),
            const SizedBox(height: 12),
            SelectableText(r.memorial),
            const SizedBox(height: 12),
            SelectableText('SHA-256: ${r.hash}'),
          ],
        ],
      ),
    );
  }

  Future<void> _abrirEquipe() async {
    // Na web, /equipe é a interface completa (login/processos/proposals)
    // servida pelo mesmo FastAPI; fora da web não há rota relativa.
    final uri = kIsWeb
        ? Uri.base.resolve(rotaEquipe)
        : Uri.parse('https://desenvolveto.ipexdesenvolvimento.cloud$rotaEquipe');
    await launchUrl(uri, webOnlyWindowName: '_self');
  }

  Widget _campo(TextEditingController c, String rotulo) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 12),
      child: TextField(
        controller: c,
        keyboardType: const TextInputType.numberWithOptions(decimal: true),
        decoration: InputDecoration(
          labelText: rotulo,
          border: const OutlineInputBorder(),
        ),
      ),
    );
  }

  Widget _linha(String rotulo, String valor) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 4),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.spaceBetween,
        children: [
          Expanded(child: Text(rotulo)),
          Text(valor, style: const TextStyle(fontWeight: FontWeight.w600)),
        ],
      ),
    );
  }

  String _reais(double v) => 'R\$ ${v.toStringAsFixed(2).replaceAll('.', ',')}';
}
