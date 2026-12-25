# Pacote preparatório — registro de software UFT / INPI

**Não submeter sem gate expresso de Rafael.** Nada aqui afirma
protocolo, registro, DOI ou ISBN existentes.

## Identificação
- Título: Desenvolve TO — Viabilidade de Crédito Rural (FNO)
- Idealizador: Rafael Luciano da Silva
- Autores (indicados por Rafael em 25/12/2026): Rafael Luciano da
  Silva, Cleiton [CONFIRMAR nome completo], Juliana [CONFIRMAR nome
  completo]
- Vínculo de cada autor (UFT, TrioVia, outro): [CONFIRMAR]
- Percentuais de autoria/participação: [CONFIRMAR]
- Titularidade (TrioVia, UFT, pessoas físicas ou cotitularidade):
  [CONFIRMAR, por escrito, antes de submeter]
- Linguagem: Dart/Flutter (versão depositável); versão anterior em
  Python/FastAPI + SPA JavaScript no mesmo repositório
- Data de criação: [CONFIRMAR]. Evidência no Git: primeiro commit do
  repositório em 11/11/2026 (`09c8d26`); primeiro commit do app Flutter
  em 25/12/2026 (`26f270c`)
- Versão de referência deste pacote: **v0.1.1**

## Versão congelada para depósito (v0.1.1)
- Tag: `v0.1.1` → commit `2432471729d3e015f7d33158063854fbaff0e6bf`
- Árvore git do commit: `a7746f34f5b8a68270f2d5da1ee226e8a52f09b9`
- Árvore git de `apps/desenvolve_to_flutter`:
  `010bc84f30afa5ba5d6352ac57010f31258a2699`
- SHA-256 do `git archive` (tar.gz) de `apps/desenvolve_to_flutter`
  em v0.1.1: `63eb962317e56ced42c6031182225c487725326c93b4708b222ed6b934736c37`
- Reproduzir: `git rev-parse 'v0.1.1:apps/desenvolve_to_flutter'`
  (o hash de árvore não depende da versão do gzip; o SHA-256 do
  tar.gz pode variar entre versões do git)
- `pubspec.yaml` ainda declara `0.1.0+1`; alinhar antes da versão
  que for de fato depositada.

## Resumo funcional
Trilha guiada de viabilidade de crédito rural FNO/BASA: premissas do
produtor, parcela Price com carência, ICSD, VPL, TIR, Monte Carlo
determinístico (300 simulações), memorial canônico com SHA-256 e
exportação do memorial em JSON estruturado e CSV ano a ano.
Apoio à análise; não promete aprovação de crédito.

## Arquitetura (v0.1.1)
- `lib/fno.dart` (189 linhas): motor FNO puro, sem I/O.
- `lib/exportacao.dart` (69 linhas): exportação JSON/CSV determinística.
- `lib/main.dart` (181 linhas): interface da trilha guiada.
- `test/`: `fno_test.dart`, `exportacao_test.dart`, `widget_test.dart`.
- Alvos: web e Android (`org.triovia.desenvolveto`).

## Evidências que o método GitHub+GitLab CI já produz
- Histórico Git com autoria e datas (fonte GitHub privado).
- Builds no GitLab CI tailnet, Flutter 3.50.4 pinado, artefatos
  web/AAB com expiração e pipeline citada por commit.
- Testes automatizados da regra financeira.
- Tags SemVer + CHANGELOG; hash SHA-256 do memorial e, na submissão,
  hash do arquivo de código-fonte depositado (acima).

## Pendente para fechar o pacote
- Telas reais desktop/mobile da demo sintética [prints pendentes].
- Manual do usuário (passo a passo da trilha) [a redigir].
- Declaração de originalidade: o que é autoral (motor, trilha,
  memorial) e quais bibliotecas de terceiros entram, com licenças
  [levantar de `pubspec.lock`].

## Checklist antes de submeter
- [ ] Titularidade e cessão de direitos definidas por escrito
- [x] Autores indicados por Rafael (25/12/2026)
- [ ] Nomes completos, vínculos e percentuais [CONFIRMAR]
- [ ] Manual do usuário e descrição técnica final
- [x] Código-fonte de referência congelado por tag + hash (v0.1.1)
- [ ] Canal UFT (NIT/INOVATO) e/ou INPI e-Software escolhidos por Rafael
- [ ] Taxas e pagamento aprovados (gate de gasto)
