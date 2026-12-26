# AGENTS.md — Desenvolve TO (Flutter)

Migração Flutter do Desenvolve TO — Viabilidade de Crédito Rural (FNO).
Idealizador: Rafael Luciano da Silva / TrioVia. Demo só com dado
sintético rotulado; dado real, produção, Play e submissão de registro
UFT/INPI são gates expressos de Rafael.

- Leia `docs/operations/ESTADO_E_RETOMADA.md` antes de tocar.
- Regra financeira pura em `lib/fno.dart` com teste; widget só apresenta.
  Não alterar premissa/cálculo sem teste de regressão antigo × novo.
- Não prometer aprovação de crédito, cliente, parceria ou resultado.
  Desconhecido = [CONFIRMAR].
- CI oficial: GitLab tailnet (verify/build-web/build-aab-debug),
  Flutter 3.50.4 pinado. GitHub só fonte/PR; Actions é ruído de billing.
- Merge só com pipeline GitLab verde citada no PR.
- Segredo, chave de assinatura e dado pessoal nunca no repo/log/chat.
- Release: SemVer + versionCode monotônico, CHANGELOG, tag na main;
  tag antiga nunca reexecutada.
