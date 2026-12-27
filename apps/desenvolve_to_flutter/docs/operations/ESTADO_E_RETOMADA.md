# Estado e retomada — Desenvolve TO

Data: 2026-12-25. Conferir issues/PRs/pipelines atuais antes de agir.

## Provado
- Ficha pública em https://triovia.org/portfolio/ (produto 01):
  SPA JavaScript/Cytoscape.js, motor ICSD/VPL/TIR, Monte Carlo 300,
  exportação e-FNO/BASA + memorial com hash, autofill CNPJ RFB,
  projeção CBS/IBS. Cliente/contrato não comprovados.
- Lattes de Rafael: software sem registro salvo em 24/12/2026,
  TrioVia/sem financiamento externo.
- Este repo: migração Flutter com motor FNO testado e CI GitLab tailnet.
- PR #131 mesclado na main em 2026-12-25 (`8904d21`), pipeline GitLab
  3246639282 success; tag/release `v0.1.0`. Repo errado
  `rafaloct/desenvolve-to-triovia` arquivado (não apagado).
- Atenção: AGENTS.md raiz registra autodeploy Dokploy `main` →
  produção; merge na main pode disparar deploy. Próximas fatias em PR
  draft até decisão de Rafael sobre esse acoplamento.
- Fatia exportação: memorial JSON/CSV puro e testado
  (`lib/exportacao.dart`); e-FNO/BASA oficial e PDF seguem pendentes.

## Não migrado ainda (fatias seguintes)
1. Grafo de trilhas navegável (Cytoscape → Flutter) com fontes oficiais.
2. Autofill por CNPJ (base pública RFB) — rede/credencial = gate.
3. Exportação e-FNO/BASA e memorial PDF.
4. Projeção tributária CBS/IBS sobre tabelas Receita Federal.
5. Regressão antigo × Flutter com casos reais anonimizados [CONFIRMAR fonte].

## Gates de Rafael
Produção/domínio, Play, preço/comercial, dado real/LGPD, comunicação
externa, submissão de registro UFT/INPI, gasto pago.

## Retomada
Branch própria, escopos disjuntos, PR draft, mirror GitLab `pr-<n>`,
merge só com pipeline verde citada. Saldo de issues e próxima fatia no
reporte de abertura.
