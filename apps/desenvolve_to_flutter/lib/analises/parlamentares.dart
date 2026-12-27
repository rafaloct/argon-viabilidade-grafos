/// Autor da emenda e foto oficial, com fonte e termos de cada foto.
///
/// O autor é sempre o nome que a base traz. A foto só aparece quando esse nome
/// é igual ao do cadastro oficial da Câmara; não há comparação de rosto nem
/// suposição sobre quem é a pessoa.
library;

import 'formato.dart';

class FotoOficial {
  const FotoOficial(this.nome, this.idCamara, this.sha256);

  /// Nome parlamentar no cadastro da Câmara dos Deputados.
  final String nome;
  final int idCamara;

  /// Do arquivo original, guardado sem alteração.
  final String sha256;

  String get arquivo => 'assets/parlamentares/$idCamara.jpg';

  String get urlFoto =>
      'https://www.camara.leg.br/internet/deputado/bandep/$idCamara.jpg';

  String get urlPerfil => 'https://www.camara.leg.br/deputados/$idCamara';
}

const coletaFotos = '26/12/2026';
const creditoFoto = 'Foto: Arquivo/Câmara dos Deputados';
const termosFoto =
    'https://www2.camara.leg.br/termo-de-uso-e-politica-de-privacidade/'
    'termos-gerais';
const licencaFoto =
    'Termos gerais do Portal da Câmara, item 2: reprodução gratuita, com '
    'citação da fonte.';

const fotosOficiais = [
  FotoOficial(
    'Alexandre Guimarães',
    220542,
    'f27ef292a051737ed7e9b5485a06ffe6fd569b99b3f9dff1242275969ea10b23',
  ),
  FotoOficial(
    'Antonio Andrade',
    220544,
    '1fa543046b8764d1d05bf2f4f60934dd3497cf0d6a7d9645960dd2c608e0a748',
  ),
  FotoOficial(
    'Carlos Henrique Gaguim',
    178993,
    '492184d000ee9bf0f9ed821c084502db32127fcf4f916b3ef1dd535ab9447b72',
  ),
  FotoOficial(
    'Célio Moura',
    204370,
    '5706d8eded1682a48ef656d415bc488b3f1f314522863d3e62d7a690d810c1de',
  ),
  FotoOficial(
    'Dulce Miranda',
    178994,
    'd5445c169cd4fff7146d8d33525e46099c1d0c3076660e37dd74112899e8b3df',
  ),
  FotoOficial(
    'Eli Borges',
    204364,
    '9754d1d344459129d863d6b04e742b3995abba9c0bb91b8dae00dd395e8c577e',
  ),
  FotoOficial(
    'Filipe Martins',
    220545,
    '391ab71bd89edfe22493064bca1bf00f6e2802842c2e0b3b17dc6207ba1cf89b',
  ),
  FotoOficial(
    'Lázaro Botelho',
    141480,
    'ce5b94c508354e00ea844edbadbee9ba154853405e8564c16662d6718d159578',
  ),
  FotoOficial(
    'Osires Damaso',
    204363,
    '541a7ca78cfa13c1a35d90323ba5cc1c7c5a50b5f81ec78027575555934d1f66',
  ),
  FotoOficial(
    'Professora Dorinha Seabra Rezende',
    160639,
    '4ab5f3f111e49e0261b48747f3ff811277d95abd78829b780b62a52c8e97d900',
  ),
  FotoOficial(
    'Reginaldo Lopes',
    74161,
    '8da3abcc094b10eddd3500f2bad9e1fd519e7c15b00d133a30d360915c7d858b',
  ),
  FotoOficial(
    'Ricardo Ayres',
    220543,
    'b2cfc53fc5f9d68b94e47350522d0355bc98f80c343d9ba7dc94a195ac421848',
  ),
  FotoOficial(
    'Tiago Dimas',
    143084,
    '38a6412d2710c718122ca0c84701378c0b9d9c1d10781a6c2ac43fd682f9d906',
  ),
  FotoOficial(
    'Vicentinho Júnior',
    137070,
    '516a1a394f1dee0ddcba8bb90f156ac9864ca43bdd8adf167d189b7a6c785ff7',
  ),
];

/// Autor da emenda como está na base; vazio quando a fonte não informa.
String autorEmenda(Map<String, dynamic> o) {
  final d = mapa(o['detalhes']);
  return texto(d['parlamentar'], texto(d['autor']));
}

final _porNome = {for (final f in fotosOficiais) semAcento(f.nome): f};

FotoOficial? fotoDoAutor(String nome) => _porNome[semAcento(nome)];

/// Só afirma cargo com registro: o cadastro da Câmara, de onde veio a foto. A
/// base das emendas traz o nome, não o cargo.
String cargoAutor(String nome) => fotoDoAutor(nome) != null
    ? 'Deputado(a) federal no cadastro da Câmara'
    : semAcento(nome).startsWith('bancada')
    ? 'Emenda coletiva de bancada'
    : 'Cargo não informado na fonte';

/// Primeira e última palavras do nome, sem preposições.
String iniciais(String nome) {
  final p = [
    for (final x in nome.trim().split(RegExp(r'\s+')))
      if (x.isNotEmpty &&
          !const {'da', 'de', 'do', 'dos'}.contains(semAcento(x)))
        x,
  ];
  if (p.isEmpty) return '?';
  return (p.length == 1 ? p[0][0] : '${p.first[0]}${p.last[0]}').toUpperCase();
}
