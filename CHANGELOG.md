# Changelog — Argon Viabilidade

Formato [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/),
versionamento [SemVer](VERSIONING.md). Versão sem tag+release no GitHub
não é oficial.

## [Não lançado]
### Security
- M1 (milestone até 31/01/2027): fechar auth no dossiê/exports, posse/tenant
  e RLS — auditoria de confidencialidade de 22/11/2026 (issues #110–#114).

## [1.29.0] — declarada em produção, tag pendente de confirmação
Primeira versão formalizada neste changelog. Até 19/12/2026 o repositório
não tinha nenhuma tag nem release; a tag `v1.29.0` deve ser criada pelo
mantenedor apontando para o commit que de fato está em produção
(`CONFIRM_TAG=1 bash scripts/configurar-github.sh` se for a `main` atual).
### Added
- DAG de viabilidade (152 nós / 235 arestas) multi-fundo:
  FNO, FCO, FNE, BNDES, FINEP e Pronampe.
- Regras normativas versionadas com hash e tabelas bitemporais.
- Monte Carlo, Sobol, estresse de DSCR e análise dos 5 Cs.
- Despacho BASA, radar territorial, intake WhatsApp/IA com FinOps por
  tenant e checkout Mercado Pago.
