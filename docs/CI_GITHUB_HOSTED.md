# CI reorganizado — repo público, GitHub hosted

Data: 2026-12-27. Repo `rafaloct/argon-viabilidade-grafos` confirmado **público**
(`private=false`, conector GitHub). Nenhum merge/produção nesta reorganização.

## Diagnóstico (evidência)

- Os 3 workflows atuais rodam `runs-on: self-hosted`
  (`agentic-ci.yml`, `runner-maintenance.yml`, `strangler-parity.yml`):
  tornar o repo público **não** destrava nada enquanto o CI não usar
  runners hospedados — a fila continua sendo o runner único.
- PR #183 (base `main`): status `pending`, **0 checks** — Actions não está
  julgando PRs hoje (billing/self-hosted offline); o julgamento real segue
  no GitLab tailnet, 1 runner, fila serial (10 pipelines pendentes às 07:06).
- **Risco novo com repo público:** `agentic-ci.yml` dispara em
  `pull_request` em runner self-hosted. PR de fork executaria código
  arbitrário na máquina do runner. Antes de aceitar PR externo:
  tirar PR de self-hosted (workflow abaixo) ou exigir aprovação manual
  para forks em Settings → Actions.

## Reorganização proposta

1. Novo `.github/workflows/ci.yml` (conteúdo completo abaixo):
   - `ubuntu-latest` (gratuito e paralelo em repo público);
   - jobs em paralelo: Python, Flutter, Java; builds web/AAB após
     `verify-flutter`, em paralelo entre si;
   - **path filters** por área (PR só de docs/fonte Python não roda
     Flutter/Java e vice-versa);
   - **concurrency** por PR com `cancel-in-progress` (push novo mata o
     CI velho do mesmo PR — fim da rajada de pipelines obsoletos);
   - cache pip/Maven/Flutter; timeouts; `permissions: contents: read`;
     nenhum segredo;
   - job final `ci-gate` como único check obrigatório (skipped por
     path filter = ok).
2. `agentic-ci.yml`: aposentar ou trocar `self-hosted` → `ubuntu-latest`
   (o `ci.yml` cobre Python+Java; docker build pode virar job path-filtered).
3. `runner-maintenance.yml`: manter self-hosted, mas só
   `workflow_dispatch` (tirar o gatilho push que ocupa o runner a cada merge).
4. `strangler-parity.yml`: schedule pode ir para `ubuntu-latest`
   (precisa `contents: write` só para o ledger; sem PR, sem risco de fork).
5. Fila de PRs: com CI hosted, cada PR julga em paralelo; manter a ordem
   de merge da issue #176, um merge por vez com rebase + CI do head novo.
   GitLab tailnet vira redundância, não gargalo.
6. Branch protection (decisão Rafael): exigir `CI gate` em `main`.

## Bloqueio de execução

O conector GitHub da Muse não tem permissão `workflows`
(403 ao criar `.github/workflows/ci.yml` nesta branch). Aplicar com um
push de quem tem acesso git (Rafael/Claude Code): salvar o conteúdo
abaixo como `.github/workflows/ci.yml` nesta branch e abrir/atualizar o PR.
O primeiro run valida a troca; merge continua gate do Rafael.

## Conteúdo de `.github/workflows/ci.yml`

```yaml
name: CI — GitHub hosted (paralelo)

# Repo público: runners hospedados do GitHub são gratuitos e paralelos.
# Substitui a fila do runner único (GitLab tailnet / self-hosted) para PRs.
# Segurança: nenhum job de PR roda em self-hosted; permissões só leitura;
# nenhum segredo é usado. Merge continua gate do Rafael (publica produção).

on:
  pull_request:
    branches: [main, develop]
    types: [opened, synchronize, reopened, ready_for_review]
  push:
    branches: [main, develop]
  workflow_dispatch:

permissions:
  contents: read

concurrency:
  group: ci-${{ github.event.pull_request.number || github.ref }}
  cancel-in-progress: ${{ github.event_name == 'pull_request' }}

jobs:
  changes:
    name: Detectar áreas alteradas
    runs-on: ubuntu-latest
    timeout-minutes: 5
    outputs:
      python: ${{ steps.diff.outputs.python }}
      flutter: ${{ steps.diff.outputs.flutter }}
      java: ${{ steps.diff.outputs.java }}
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0
      - id: diff
        shell: bash
        run: |
          if [ "${{ github.event_name }}" = "pull_request" ]; then
            range="${{ github.event.pull_request.base.sha }}...${{ github.event.pull_request.head.sha }}"
          elif [ "${{ github.event.before }}" != "0000000000000000000000000000000000000000" ] && [ -n "${{ github.event.before }}" ]; then
            range="${{ github.event.before }}...${{ github.sha }}"
          else
            range=""
          fi
          if [ -z "$range" ]; then files="$(git ls-files)"; else files="$(git diff --name-only "$range")"; fi
          echo "$files"
          has() { echo "$files" | grep -qE "$1" && echo true || echo false; }
          echo "python=$(has '^(src/|tests/|scripts/|python-analytics-worker/|requirements|pytest\.ini|Dockerfile|\.github/workflows/ci\.yml$)')" >> "$GITHUB_OUTPUT"
          echo "flutter=$(has '^(apps/desenvolve_to_flutter/|\.github/workflows/ci\.yml$)')" >> "$GITHUB_OUTPUT"
          echo "java=$(has '^(backend-java/|\.github/workflows/ci\.yml$)')" >> "$GITHUB_OUTPUT"

  verify-python:
    name: Python (self-test + pytest)
    needs: changes
    if: needs.changes.outputs.python == 'true'
    runs-on: ubuntu-latest
    timeout-minutes: 20
    services:
      postgres:
        image: postgres:16-alpine
        env:
          POSTGRES_HOST_AUTH_METHOD: trust
        ports: ["5432:5432"]
        options: >-
          --health-cmd "pg_isready -U postgres"
          --health-interval 5s --health-timeout 3s --health-retries 10
    env:
      RLS_TEST_DSN: "host=localhost user=postgres dbname=postgres"
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
          cache: pip
          cache-dependency-path: requirements-dev.txt
      - run: pip install -q -r requirements-dev.txt
      - run: python -m src.cli --self-test > /dev/null
      - run: pytest -q -x -p no:cacheprovider

  verify-flutter:
    name: Flutter (analyze + test)
    needs: changes
    if: needs.changes.outputs.flutter == 'true'
    runs-on: ubuntu-latest
    timeout-minutes: 20
    defaults:
      run:
        working-directory: apps/desenvolve_to_flutter
    steps:
      - uses: actions/checkout@v4
      - uses: subosito/flutter-action@v2
        with:
          channel: stable
          cache: true
          cache-key: flutter-:os:-:channel:-:version:-:arch:-${{ hashFiles('apps/desenvolve_to_flutter/pubspec.lock') }}
      - run: flutter --version
      - run: flutter pub get
      - run: flutter analyze --no-pub
      - run: flutter test --no-pub

  build-web:
    name: Flutter build web
    needs: [changes, verify-flutter]
    if: needs.changes.outputs.flutter == 'true'
    runs-on: ubuntu-latest
    timeout-minutes: 25
    defaults:
      run:
        working-directory: apps/desenvolve_to_flutter
    steps:
      - uses: actions/checkout@v4
      - uses: subosito/flutter-action@v2
        with:
          channel: stable
          cache: true
          cache-key: flutter-:os:-:channel:-:version:-:arch:-${{ hashFiles('apps/desenvolve_to_flutter/pubspec.lock') }}
      - run: flutter pub get
      - run: flutter build web --release --no-pub --no-web-resources-cdn

  build-aab-debug:
    name: Flutter build AAB debug
    needs: [changes, verify-flutter]
    if: needs.changes.outputs.flutter == 'true'
    runs-on: ubuntu-latest
    timeout-minutes: 30
    defaults:
      run:
        working-directory: apps/desenvolve_to_flutter
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "17"
      - uses: subosito/flutter-action@v2
        with:
          channel: stable
          cache: true
          cache-key: flutter-:os:-:channel:-:version:-:arch:-${{ hashFiles('apps/desenvolve_to_flutter/pubspec.lock') }}
      - run: flutter pub get
      - run: flutter build appbundle --debug --no-pub

  java-core:
    name: Java 21 core (Maven test)
    needs: changes
    if: needs.changes.outputs.java == 'true'
    runs-on: ubuntu-latest
    timeout-minutes: 25
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"
          cache: maven
          cache-dependency-path: backend-java/pom.xml
      - run: ./mvnw -B -q test
        working-directory: backend-java

  ci-gate:
    name: CI gate (único check obrigatório)
    needs: [changes, verify-python, verify-flutter, build-web, build-aab-debug, java-core]
    if: always()
    runs-on: ubuntu-latest
    timeout-minutes: 5
    steps:
      - shell: bash
        run: |
          results="${{ join(needs.*.result, ' ') }}"
          echo "resultados: $results"
          case " $results " in
            *" failure "*|*" cancelled "*) echo "CI reprovado"; exit 1 ;;
          esac
          echo "CI aprovado (jobs pulados por path filter contam como ok)"
```
