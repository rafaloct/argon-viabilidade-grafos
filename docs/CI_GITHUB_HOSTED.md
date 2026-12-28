# CI no GitHub Actions, em runners hospedados

O repositório ficou público em 27/12/2026 para sair da fila do runner único do GitLab.
Nada aqui mescla, publica ou usa segredo.

## Workflows

| Arquivo | Quando roda | Onde |
|---|---|---|
| `ci.yml` | Todo PR, inclusive empilhado; push na `main` e na `develop`; manual, com commit exato | Hospedado |
| `agentic-ci.yml` | PR que muda imagem Docker, sidecar ou Java; push na `main` e na `develop`; manual | Hospedado |
| `strangler-parity.yml` | Agenda diária e manual, nunca em PR | Runner próprio |
| `runner-maintenance.yml` | Só manual | Runner próprio |

## Equivalência com o GitLab

| Job | O que muda no Actions |
|---|---|
| `verify-python` | Mesmos comandos. A suíte é dividida por arquivo em quatro partes, sem repetir teste |
| `verify-flutter` | Mesmos comandos, Flutter 3.50.4 |
| `build-web` | Mesmo comando. Não espera os testes e não publica o resultado |
| `build-aab-debug` | Mesmo comando, sem os limites de memória do runner próprio |

`java-core` já existia no Actions e não existe no GitLab. O CI testa o commit do PR, como o
GitLab, e não a junção com a base: antes de mesclar, o PR precisa ter a `main` atual.

## Regras

- **Check obrigatório:** só o `ci-gate`. Ele sempre termina; área pulada conta como aprovada.
- **Filtro por área:** a suíte Python lê `docs/`, `supabase/`, `obsidian-vault/` e arquivos do
  app. Só é pulada quando mudam apenas textos soltos. Na `main` e na `develop`, tudo roda.
- **Cancelamento:** commit novo cancela o CI anterior do mesmo PR. Na `main`, nunca.
- **Permissões:** `contents: read` por job. Actions fixadas por SHA.
- **Forks:** `pull_request` comum, sem segredo. `pull_request_target` é proibido.
- **Artefatos:** nenhum no `ci.yml`, porque qualquer pessoa poderia baixar.
- Download do código parado por 30 segundos é abandonado e tentado de novo pelo próprio
  `actions/checkout` (`GIT_HTTP_LOW_SPEED_*`). Antes, travava o job até o tempo limite.

## O que o arquivo não resolve

Um fork pode propor o próprio workflow com `runs-on: self-hosted`. Enquanto houver runner
próprio registrado neste repositório, a proteção é das configurações, só do dono:

1. Settings → Actions → Runners: remover o runner próprio.
2. Settings → Actions → General: exigir aprovação para todo colaborador externo.
3. Settings → Actions → General: `GITHUB_TOKEN` só com leitura por padrão.

O `strangler-parity.yml` continua no runner próprio de propósito: hospedado, voltaria a gravar
na `develop` todo dia, e a `develop` publica no staging.
