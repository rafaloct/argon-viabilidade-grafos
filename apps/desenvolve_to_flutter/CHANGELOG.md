# Changelog — Desenvolve TO

## Não lançado
- Grafo de rastreio, fatia 1 da migração do Cytoscape: classificação de
  cada nó no bloco contábil e subgrafo ancestral ("explique este número")
  em Dart puro, com teste de paridade contra o motor antigo
  (`test/grafo_paridade_test.dart`, `tests/test_flutter_grafo_paridade.py`).
- Exportação do memorial de viabilidade em JSON estruturado e CSV
  ano a ano, determinística e testada, com o mesmo SHA-256 do memorial.
- Estado/retomada atualizado: PR #131 mesclado, release v0.1.0, repo
  errado arquivado e alerta de autodeploy da main.

## 0.1.0+1 — 2026-12-25
- Scaffold Flutter (web + Android `org.triovia.desenvolveto`) da migração.
- Motor FNO puro e testado: parcela Price com carência, ICSD, VPL, TIR,
  Monte Carlo determinístico 300 sims, memorial canônico + SHA-256.
- Trilha guiada mínima: premissas → indicadores → memorial com hash,
  exemplo sintético rotulado.
- CI GitLab tailnet: verify, build-web, build-aab-debug (Flutter 3.50.4).
- Docs de estado/retomada e pacote preparatório de registro UFT/INPI.
