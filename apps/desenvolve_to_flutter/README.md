# Desenvolve TO — Viabilidade de Crédito Rural (FNO)

Trilha guiada que transforma os dados do produtor rural em projeto
bancário para análise em agente financeiro FNO/BASA: motor financeiro
ICSD, VPL e TIR, simulação Monte Carlo (300 sims), memorial com hash
SHA-256. Apoio à análise — **não promete aprovação de crédito**.

- **Idealizador:** Rafael Luciano da Silva (TrioVia). Produção registrada
  no Lattes como software sem registro; ficha pública em
  https://triovia.org/portfolio/ (produto 01).
- **Estado honesto:** a versão pública descrita no portfólio é SPA
  JavaScript/Cytoscape.js em ipexdesenvolvimento.cloud. Este app, em `apps/desenvolve_to_flutter` do repo
  `rafaloct/argon-viabilidade-grafos`, é a **migração Flutter** (web + Android, um código só), preservando a
  regra FNO descrita na ficha: ICSD, VPL, TIR, Monte Carlo 300 e
  memorial com hash. Grafo de trilhas, autofill CNPJ, exportação
  e-FNO/BASA e projeção CBS/IBS ainda **não** migraram — ver
  `docs/operations/ESTADO_E_RETOMADA.md`.
- **Demo:** dados sintéticos rotulados; nenhum dado real no repo.

## Rodar

```bash
flutter pub get
flutter test
flutter run -d chrome   # ou: flutter build web --release
```

Flutter pinado **3.50.4** no CI. Android: `org.triovia.desenvolveto`.

## CI/CD (método TrioVia)

GitHub privado é fonte/PR; **GitLab CI tailnet é o CI oficial**
(GitHub Actions bloqueado por billing). Mirror direto por deploy key
para `rafael.luciano/argon-viabilidade-grafos-ci`, destinos `gh-main` /
`pr-<n>`, shared runners off. Jobs: `verify` (analyze+test),
`build-web`, `build-aab-debug`, artefatos 14 dias.

## Registro de software (UFT/INPI)

Pacote preparatório em `docs/registro/REGISTRO_UFT_INPI.md`: autoria
rastreável por histórico Git, builds reproduzíveis, releases tagueadas
e hash do código. Submeter é gate expresso de Rafael.

## Release

SemVer + versionCode monotônico em `pubspec.yaml`, entrada no
`CHANGELOG.md`, tag `vX.Y.Z` na main. Publicar produção/Play é gate.
