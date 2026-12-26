/// Peças do Radar para achar, guardar e conferir: busca agrupada, trilha,
/// prazos, salvos no aparelho, autoria com foto oficial e metodologia.
library;

import 'package:material_ui/material_ui.dart';

import '../cerrado.dart';
import 'blocos_view.dart';
import 'busca.dart';
import 'formato.dart';
import 'investimento.dart';
import 'leitura.dart';
import 'navegador.dart';
import 'parlamentares.dart';
import 'radar.dart';

/// Botão em forma de texto, com 48 px e foco visível.
class AcaoTexto extends StatelessWidget {
  const AcaoTexto(
    this.rotulo,
    this.aoTocar, {
    super.key,
    this.lido,
    this.expandido,
    this.marcado,
  });

  final String rotulo;
  final VoidCallback aoTocar;

  /// O que o leitor de tela fala, quando o rótulo sozinho não basta.
  final String? lido;
  final bool? expandido;
  final bool? marcado;

  @override
  Widget build(BuildContext context) => MergeSemantics(
    child: Semantics(
      expanded: expandido,
      toggled: marcado,
      child: TextButton(
        onPressed: aoTocar,
        style: focoVisivel(
          TextButton.styleFrom(
            foregroundColor: Cerrado.vereda,
            alignment: Alignment.centerLeft,
            padding: const EdgeInsets.symmetric(horizontal: 4, vertical: 7),
            minimumSize: const Size(48, 48),
            visualDensity: VisualDensity.standard,
            shape: RoundedRectangleBorder(borderRadius: Raio.m),
            textStyle: sans(13, peso: FontWeight.w700, altura: 1.35),
          ),
        ),
        child: Text(rotulo, semanticsLabel: lido),
      ),
    ),
  );
}

/// Texto que abre e fecha embaixo de um botão.
class Recolhivel extends StatefulWidget {
  const Recolhivel({
    super.key,
    required this.abrir,
    required this.fechar,
    required this.children,
  });

  final String abrir;
  final String fechar;
  final List<Widget> children;

  @override
  State<Recolhivel> createState() => _RecolhivelState();
}

class _RecolhivelState extends State<Recolhivel> {
  var _aberto = false;

  @override
  Widget build(BuildContext context) => Column(
    crossAxisAlignment: CrossAxisAlignment.start,
    children: [
      MergeSemantics(
        child: Semantics(
          expanded: _aberto,
          child: OutlinedButton(
            onPressed: () => setState(() => _aberto = !_aberto),
            style: botaoLeve(),
            child: Text(_aberto ? widget.fechar : widget.abrir),
          ),
        ),
      ),
      if (_aberto) ...widget.children,
    ],
  );
}

/// Foto oficial do autor da emenda, ou as iniciais quando não há foto com
/// termos de uso registrados.
class AvatarAutor extends StatelessWidget {
  const AvatarAutor(this.nome, {super.key, this.tamanho = 44});

  final String nome;
  final double tamanho;

  @override
  Widget build(BuildContext context) {
    final foto = fotoDoAutor(nome);
    final reserva = ExcludeSemantics(
      child: Text(
        iniciais(nome),
        textScaler: TextScaler.noScaling,
        style: sans(
          tamanho * 0.34,
          cor: Cerrado.vereda,
          peso: FontWeight.w700,
          altura: 1.1,
        ),
      ),
    );
    return Container(
      width: tamanho,
      height: tamanho,
      alignment: Alignment.center,
      decoration: const BoxDecoration(
        color: Cerrado.territorial,
        shape: BoxShape.circle,
      ),
      clipBehavior: Clip.antiAlias,
      child: foto == null
          ? reserva
          : Image.asset(
              foto.arquivo,
              width: tamanho,
              height: tamanho,
              fit: BoxFit.cover,
              alignment: Alignment.topCenter,
              semanticLabel:
                  'Foto oficial de ${foto.nome}, ${cargoAutor(foto.nome)}',
              errorBuilder: (_, _, _) => reserva,
            ),
    );
  }
}

class AutoriaEmenda extends StatelessWidget {
  const AutoriaEmenda(this.nome, {super.key});

  final String nome;

  @override
  Widget build(BuildContext context) => Row(
    children: [
      AvatarAutor(nome),
      const SizedBox(width: 10),
      Expanded(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              'Autoria da emenda, segundo a fonte',
              style: sans(12, cor: Cerrado.textoSuave, altura: 1.4),
            ),
            Text(
              nome,
              style: sans(
                14,
                cor: Cerrado.texto,
                peso: FontWeight.w600,
                altura: 1.45,
              ),
            ),
            Text(
              cargoAutor(nome),
              style: sans(12, cor: Cerrado.textoSuave, altura: 1.4),
            ),
            if (fotoDoAutor(nome) != null)
              Text(
                creditoFoto,
                style: sans(12, cor: Cerrado.textoSuave, altura: 1.4),
              ),
          ],
        ),
      ),
    ],
  );
}

/// Prazos de 7, 30 e 60 dias, contados da data-base.
class LinhaDoTempo extends StatelessWidget {
  const LinhaDoTempo(this.r, {super.key, required this.aoAbrir});

  final ResumoRadar r;
  final ValueChanged<Map<String, dynamic>> aoAbrir;

  @override
  Widget build(BuildContext context) {
    final faixas = r.linhaDoTempo;
    final base = r.dataBase;
    final total = r.quantas(SituacaoRadar.procurar);
    if (faixas == null || base == null || total == 0) return const SizedBox();
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Semantics(
          header: true,
          child: Text(
            'Linha do tempo dos prazos',
            style: titulo(19, altura: 1.35),
          ),
        ),
        const SizedBox(height: 4),
        Text(
          r.comDiaFinal == 0
              ? 'Nenhuma das ${inteiro(total)} que você pode procurar informa o '
                    'dia final. Quando a fonte informar, ela aparece aqui.'
              : 'Só ${inteiro(r.comDiaFinal)} de ${inteiro(total)} informam o '
                    'dia final. Dias contados de ${diaMesAno(base)}.',
          style: sans(13, cor: Cerrado.textoSuave, altura: 1.5),
        ),
        const SizedBox(height: 10),
        for (final (f, l) in faixas)
          if (l.isNotEmpty ||
              !const {FaixaPrazo.vencido, FaixaPrazo.semDia}.contains(f))
            _faixa(f, l),
        const SizedBox(height: 22),
      ],
    );
  }

  Widget _faixa(FaixaPrazo f, List<Map<String, dynamic>> l) {
    final semDia = f == FaixaPrazo.semDia;
    return Container(
      padding: const EdgeInsets.only(left: 14, bottom: 8),
      decoration: BoxDecoration(
        border: Border(
          left: BorderSide(
            color: l.isEmpty || semDia ? Cerrado.borda : Cerrado.dourado,
            width: 2,
          ),
        ),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text.rich(
            TextSpan(
              children: [
                TextSpan(
                  text: '${f.nome}: ',
                  style: const TextStyle(fontWeight: FontWeight.w700),
                ),
                TextSpan(
                  text: l.isEmpty ? 'nenhuma com data' : inteiro(l.length),
                ),
              ],
            ),
            style: sans(14, cor: Cerrado.texto, altura: 1.5),
          ),
          if (semDia) ...[
            const SizedBox(height: 6),
            Recolhivel(
              abrir: 'Ver quais',
              fechar: 'Fechar a lista',
              children: [for (final o in l) _item(o)],
            ),
          ] else
            for (final o in l) _item(o),
        ],
      ),
    );
  }

  Widget _item(Map<String, dynamic> o) {
    final dia = diaFinal(o);
    return AcaoTexto(
      // A fonte repete títulos; quem pode é o que diferencia um do outro.
      [
        if (dia != null) diaMesAno(dia),
        texto(o['titulo']),
        if (dia != null) texto(mapa(o['detalhes'])['publico_alvo']),
      ].where((s) => s.isNotEmpty).join(' · '),
      () => aoAbrir(o),
    );
  }
}

/// Resultados da busca, separados por tipo.
class BuscaAgrupada extends StatelessWidget {
  const BuscaAgrupada(
    this.a, {
    super.key,
    required this.aoMunicipio,
    required this.aoPrograma,
    required this.aoOrgao,
    required this.aoAutor,
  });

  final Achados a;
  final ValueChanged<String> aoMunicipio;
  final ValueChanged<Map<String, dynamic>> aoPrograma;
  final ValueChanged<String> aoOrgao;
  final ValueChanged<String> aoAutor;

  static const _limite = 5;

  @override
  Widget build(BuildContext context) => Container(
    margin: const EdgeInsets.only(top: 12),
    padding: const EdgeInsets.fromLTRB(14, 10, 14, 8),
    decoration: BoxDecoration(
      color: Cerrado.cartao,
      border: Border.all(color: Cerrado.contorno),
      borderRadius: Raio.m,
      boxShadow: Sombra.flutua,
    ),
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Semantics(
          liveRegion: true,
          child: Text(
            a.total == 0
                ? 'Nenhum município, programa, órgão ou autor com esse nome.'
                : 'Ir direto para:',
            style: sans(13, cor: Cerrado.texto, peso: FontWeight.w700),
          ),
        ),
        ..._grupo('Municípios', a.municipios, (n) => n, aoMunicipio),
        ..._grupo(
          'Programas e linhas',
          a.programas,
          (o) => texto(o['titulo']),
          aoPrograma,
        ),
        ..._grupo('Órgãos', a.orgaos, (n) => n, aoOrgao),
        ..._grupo('Autores de emenda', a.autores, (n) => n, aoAutor),
      ],
    ),
  );

  List<Widget> _grupo<T>(
    String nome,
    List<T> itens,
    String Function(T) rotulo,
    ValueChanged<T> aoEscolher,
  ) => [
    if (itens.isNotEmpty) ...[
      const SizedBox(height: 8),
      Semantics(
        header: true,
        child: Text(
          '$nome (${itens.length})',
          style: sans(13, cor: Cerrado.textoSuave, peso: FontWeight.w700),
        ),
      ),
      for (final i in itens.take(_limite))
        AcaoTexto(rotulo(i), () => aoEscolher(i)),
      if (itens.length > _limite)
        Text(
          'Mais ${itens.length - _limite}. Escreva mais letras para achar.',
          style: sans(13, cor: Cerrado.textoSuave, altura: 1.5),
        ),
    ],
  ];
}

/// Caminho até a tela atual; cada parte leva ao seu nível.
class Trilha extends StatelessWidget {
  const Trilha(this.passos, {super.key});

  /// O último passo é onde a pessoa está e não tem ação.
  final List<(String, VoidCallback?)> passos;

  @override
  Widget build(BuildContext context) => Semantics(
    container: true,
    explicitChildNodes: true,
    label: 'Você está em',
    child: Wrap(
      crossAxisAlignment: WrapCrossAlignment.center,
      children: [
        for (final (i, (nome, ir)) in passos.indexed) ...[
          if (i > 0)
            ExcludeSemantics(
              child: Padding(
                padding: const EdgeInsets.symmetric(horizontal: 4),
                child: Text('/', style: sans(13, cor: Cerrado.textoSuave)),
              ),
            ),
          if (ir == null)
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 4, vertical: 8),
              child: Text(
                nome,
                style: sans(
                  13,
                  cor: Cerrado.texto,
                  peso: FontWeight.w600,
                  altura: 1.4,
                ),
              ),
            )
          else
            AcaoTexto(nome, ir, lido: 'Ir para $nome'),
        ],
      ],
    ),
  );
}

class BotaoSalvar extends StatelessWidget {
  const BotaoSalvar(this.favoritos, this.id, this.nome, {super.key});

  final Favoritos favoritos;
  final String id;
  final String nome;

  @override
  Widget build(BuildContext context) => ListenableBuilder(
    listenable: favoritos,
    builder: (context, _) {
      final salvo = favoritos.tem(id);
      return AcaoTexto(
        salvo ? 'Tirar dos salvos' : 'Salvar',
        () {
          if (favoritos.alternar(id)) return;
          ScaffoldMessenger.of(context).showSnackBar(
            const SnackBar(
              content: Text(
                'Este navegador não deixa guardar. Vale só até fechar a '
                'página.',
              ),
            ),
          );
        },
        lido: salvo ? 'Tirar $nome dos salvos' : 'Salvar $nome neste aparelho',
        marcado: salvo,
      );
    },
  );
}

class SalvosView extends StatelessWidget {
  const SalvosView(
    this.favoritos, {
    super.key,
    required this.opps,
    required this.aoMunicipio,
    required this.aoOportunidade,
  });

  final Favoritos favoritos;
  final List<Map<String, dynamic>> opps;
  final ValueChanged<String> aoMunicipio;
  final ValueChanged<Map<String, dynamic>> aoOportunidade;

  @override
  Widget build(BuildContext context) => ListenableBuilder(
    listenable: favoritos,
    builder: (context, _) {
      if (favoritos.ids.isEmpty) return const SizedBox();
      final porId = {for (final o in opps) texto(o['id']): o};
      return Padding(
        padding: const EdgeInsets.only(bottom: 18),
        child: CaixaContexto(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Semantics(
                header: true,
                child: Text(
                  'Salvos neste aparelho (${favoritos.ids.length})',
                  style: sans(14, cor: Cerrado.texto, peso: FontWeight.w700),
                ),
              ),
              for (final id in favoritos.ids)
                if (id.startsWith('m:'))
                  AcaoTexto(
                    id.substring(2),
                    () => aoMunicipio(id.substring(2)),
                    lido: 'Abrir ${id.substring(2)}',
                  )
                else if (porId[id.substring(2)] case final o?)
                  AcaoTexto(
                    texto(o['titulo']),
                    () => aoOportunidade(o),
                    lido: 'Abrir ${texto(o['titulo'])}',
                  )
                else
                  AcaoTexto(
                    'Uma oportunidade salva saiu da base. Tirar da lista.',
                    () => favoritos.alternar(id),
                  ),
              Text(
                'Só você vê. Não há conta, e a lista some se você limpar os '
                'dados do navegador.',
                style: sans(13, cor: Cerrado.textoSuave, altura: 1.5),
              ),
              AcaoTexto('Apagar todos os salvos', favoritos.apagarTodos),
            ],
          ),
        ),
      );
    },
  );
}

/// O que o mapa de investimento mostra, o que entra na conta e os limites.
class ExplicacaoInvestimento extends StatelessWidget {
  const ExplicacaoInvestimento(this.inv, this.dataBase, {super.key});

  final Investimento inv;
  final DateTime? dataBase;

  @override
  Widget build(BuildContext context) {
    final n = inv.contadas.length;
    final fora = [
      if (inv.impedidas > 0) '${inv.impedidas} impedidas',
      if (inv.semMunicipio.isNotEmpty)
        '${inv.semMunicipio.length} sem município na fonte '
            '(${valorCurto(inv.valorSemMunicipio)})',
      if (inv.semDivisao.isNotEmpty)
        '${inv.semDivisao.length} programas que citam vários municípios sem '
            'dizer quanto é de cada um',
    ];
    return BlocosView([
      Paragrafo(
        [
          'Presença = investimento registrado na base. Não mostra presença '
              'física de parlamentar.',
          'Entram na conta: ${inteiro(n)} emendas com um município indicado, '
              'que somam ${valorCurto(inv.valorTotal)} em '
              '${inv.comEmenda.length} municípios'
              '${inv.custeio > 0 ? '. Desse valor, ${valorCurto(inv.custeio)} são custeio, que paga manutenção' : ''}.',
          if (fora.isNotEmpty) 'Ficam fora: ${fora.join('; ')}.',
          'Emenda indicada não é emenda paga, nem obra entregue. '
              '${[if (inv.doTransferegov > 0) 'Em ${inteiro(inv.doTransferegov)}, do Transferegov (${valorCurto(inv.valorTransferegov)}), a base traz o valor indicado e não informa o pagamento.', if (inv.doPortal > 0) 'Em ${inteiro(inv.doPortal)}, do Portal da Transparência, traz ${valorCurto(inv.empenhado)} empenhados (reservados) e ${valorCurto(inv.pago)} pagos.'].join(' ')} '
              'Nenhuma informa obra entregue.',
          if (dataBase case final d?)
            'Data-base: ${dataHora(d)}, horário de Brasília.',
          'Este mapa usa a base inteira: os filtros não mudam os valores.',
        ].join('\n'),
        titulo: 'O que este mapa mostra',
      ),
    ]);
  }
}

class MetodologiaRadar extends StatelessWidget {
  const MetodologiaRadar(this.r, {super.key});

  final ResumoRadar r;

  static const _itens = [
    (
      'De onde vêm os dados',
      'Transferegov, Portal da Transparência e Diário Oficial do Estado (DOE) '
          'são lidos automaticamente. Do Transferegov vêm as emendas e os '
          'programas do Tocantins que recebem propostas, com o dia final. As '
          'linhas de crédito e os outros programas vêm de um cadastro mantido '
          'pelo Desenvolve TO.',
    ),
    (
      'Situação',
      'Cada oportunidade fica em um só grupo. “Você pode procurar” reúne o que '
          'não tem destinatário definido nem impedimento. Não garante que a '
          'inscrição esteja aberta.',
    ),
    (
      'Valor total',
      'Soma os valores informados. O Diário Oficial fica fora, porque pode '
          'citar metas e contratos. O Plano Safra é do país todo e aparece '
          'separado.',
    ),
    (
      'Prazos',
      'São contados da data-base, com o primeiro e o último dia incluídos. Só '
          'vale dia completo: “Exercício 2026” não vira data. O dia final é o '
          'que está no Transferegov; o órgão pode mudar ou encerrar antes.',
    ),
    (
      'Autoria e fotos',
      'O autor é o nome que a fonte da emenda informa. A foto só aparece quando '
          'esse nome é igual ao do cadastro oficial da Câmara dos Deputados. '
          'Não há reconhecimento de rosto. Sem foto oficial com termos '
          'registrados, aparecem as iniciais; é o caso dos senadores, porque o '
          'Senado pede o nome do fotógrafo e ele não é informado.',
    ),
    (
      'Vocação dos municípios',
      'O município recebe a categoria quando o indicador oficial está na média '
          'dos 139 municípios ou acima dela (IBGE). Energia exige usina '
          'renovável em operação com 1 MW ou mais (ANEEL). Turismo exige '
          'presença no Mapa do Turismo Brasileiro, edição de 2019. Os anos '
          'variam por fonte. A regra favorece municípios maiores e não mede '
          'aptidão nem potencial.',
    ),
    (
      'Limites',
      'O Radar não lê todas as fontes: o Diário Oficial da União (DOU), por '
          'exemplo, está fora. “Sem registro na base” não quer dizer que o '
          'lugar não recebeu dinheiro. Decida sempre pela fonte oficial.',
    ),
  ];

  @override
  Widget build(BuildContext context) {
    final nomes = <String>{};
    for (final o in r.opps) {
      if (fotoDoAutor(autorEmenda(o)) case final f?) nomes.add(f.nome);
    }
    final fotos = [
      for (final f in fotosOficiais)
        if (nomes.contains(f.nome)) f,
    ];
    return Recolhivel(
      abrir: 'Como os números são feitos',
      fechar: 'Fechar como os números são feitos',
      children: [
        for (final (nome, explicacao) in _itens) ...[
          const SizedBox(height: 12),
          Semantics(
            header: true,
            child: Text(
              nome,
              style: sans(14, cor: Cerrado.texto, peso: FontWeight.w700),
            ),
          ),
          Text(
            explicacao,
            style: sans(13, cor: Cerrado.textoSuave, altura: 1.55),
          ),
        ],
        if (fotos.isNotEmpty) ...[
          const SizedBox(height: 12),
          Text(
            'Fotos: coletadas em $coletaFotos, sem alteração do arquivo. '
            '$licencaFoto',
            style: sans(13, cor: Cerrado.textoSuave, altura: 1.5),
          ),
          AcaoTexto('Abrir os termos da Câmara', () => abrirLink(termosFoto)),
          Wrap(
            spacing: 14,
            children: [
              for (final f in fotos)
                AcaoTexto(
                  f.nome,
                  () => abrirLink(f.urlFoto),
                  lido: 'Abrir a foto oficial de ${f.nome}',
                ),
            ],
          ),
        ],
      ],
    );
  }
}
