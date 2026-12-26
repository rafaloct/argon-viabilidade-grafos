# Changelog — Desenvolve TO

## Não lançado
- Todas as análises da interface anterior (resultado, demonstrativos, sensibilidade, risco, "E se…?", avaliação do banco, dependências, planilha, e-FNO, documentos e municípios) agora calculam no motor do servidor, com os mesmos números do `/legado`; antes a tela usava uma conta local simplificada.
- Sensibilidade e Monte Carlo respondem em segundos: a busca das raízes da TIR foi vetorizada, sem mudar resultado.
- Tela inicial com a identidade da interface anterior (Capim Dourado /
  Jalapão): barra do governo, trançado, tipografia, passos e cartões.
- "Acesso da equipe" abre direto no login.
- Teste de paridade antigo × Flutter do mapa de dependências: blocos,
  tipos e linhagem ("Explique este número") de cada KPI terminal batem com
  o `upstream_subgraph` do motor antigo (`test/grafo_paridade_test.dart`,
  `tests/test_flutter_grafo_paridade.py`).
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
