# ADR-005 — Versionamento do `obsidian-vault/` no Git e sincronização Livesync pendente

> Nota de numeração: item registrado originalmente na fila como `ADR-004`, renumerado para `ADR-005` porque `ADR-004` já foi ocupado por [[ADR-004 Roteador Multi-Modelo Bedrock sa-east-1 e Despacho Multi-Agencia]].

- **Data**: 2026-11-17
- **Status**: Aceito (versionamento Git ativo; Livesync `#manual #P0` pendente)

## Contexto

O diretório `obsidian-vault/` concentra a memória operacional compartilhada entre o operador humano e os agentes autônomos (`Fila-Auto-desenvolvimento.md`, ADRs, runbooks e notas de contexto). Sem versionamento ou sincronização externa, notas criadas ou atualizadas durante ciclos no Codespaces ficariam presas ao volume local do container e seriam perdidas em rebuilds.

Ao mesmo tempo, o vault contém notas sensíveis (`obsidian-vault/Segredos e acessos.md`) e estado local do cliente (`obsidian-vault/.obsidian/`), que **não podem** vazar no histórico Git, além de depender da configuração manual do plugin **Self-hosted Livesync** no cliente Obsidian apontando para o serviço `obsidian-livesync` no Dokploy.

## Decisão

1. **Versionamento seletivo de `obsidian-vault/` no repositório Git**:
   - Notas operacionais, fila (`Fila-Auto-desenvolvimento.md`), ADRs (`Desenvolve TO/Decisões/`) e runbooks são versionados no repositório (`develop` → PR → `main`), garantindo persistência entre rebuilds do Codespaces e rastreabilidade por commit.
2. **Exclusão obrigatória de segredos e estado local via `.gitignore`**:
   - Mantidas as regras explícitas no `.gitignore` da raiz:
     - `obsidian-vault/Segredos e acessos.md`
     - `obsidian-vault/*Segredos*`
     - `obsidian-vault/.obsidian/`
   - Complementado pelo guardrail de **stage cirúrgico** (`git add` apenas dos arquivos da tarefa, proibido `git add -A` / `git add .`).
3. **Sincronização em tempo real via Self-hosted Livesync marcada como pendente (`#manual #P0`)**:
   - A ativação do plugin Self-hosted Livesync no Obsidian (apontando para `obsidian-livesync` no Dokploy, com credenciais documentadas apenas localmente em `Segredos e acessos.md`) exige ação humana na UI do Obsidian e permanece na seção `Bloqueadas — exigem humano (#manual)` da fila.

## Motivos

- **Durabilidade imediata**: enquanto o Livesync não é configurado no cliente Obsidian, o Git garante que `Fila-Auto-desenvolvimento.md` e os ADRs sobrevivam a recriações do Codespaces e fiquem auditáveis em PRs.
- **Defesa em profundidade contra vazamento de segredos**: `.gitignore` + stage cirúrgico impedem que `Segredos e acessos.md` ou tokens locais entrem em commits.
- **Separação clara de responsabilidades**: o agente versiona código e documentação não sensível; o humano configura o cliente Obsidian/Livesync e gerencia segredos fora do Git.

## Alternativa rejeitada

- **Manter todo o `obsidian-vault/` fora do Git (ignorado por completo)** antes de o Livesync estar operacional — rejeitada porque qualquer perda ou rebuild do Codespaces apagaria a fila de auto-desenvolvimento e os ADRs criados pelos ciclos autônomos.

## Consequências

- Enquanto o item `Obsidian Livesync` (`#manual #P0`) não for concluído pelo operador, o fluxo de verdade das notas versionadas é o Git (`develop` / `main`), e `Segredos e acessos.md` existe apenas localmente no workspace/Codespace.
- Quando o Livesync for ativado, o Git continuará sendo a fonte de verdade para código, fila e ADRs, mantendo `Segredos*` e `.obsidian/` estritamente fora do controle de versão.
