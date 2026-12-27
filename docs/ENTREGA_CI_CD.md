# Entrega: do commit à produção

Estado: **código em PR rascunho; a ativação depende do Rafael** (seção 4).
Medições de 27/12/2026.

## 1. Como era

| Peça | O que faz de fato |
| :--- | :--- |
| GitHub | Fonte e PRs. O Actions não roda: os jobs ficam em `queued`. |
| GitLab CI | Testa e compila, mas só em cópias `pr-<n>` **enviadas à mão** pelas sessões. Nunca rodou na `main` nem na `develop`. |
| Dokploy | Publica sozinho no push, pelo app do GitHub. **Não espera o CI.** |
| SSH | Não faz entrega. Os registros mostram só inspeção e diagnóstico no servidor. |
| "iPex CD" | Não há CD com esse nome no repositório. `ipexdesenvolvimento.cloud` é o domínio do servidor onde roda o Dokploy. |

Gargalos medidos nos últimos 300 jobs do GitLab:

- **Um só executor, um job por vez.** Tempo típico dos quatro jobs: 8,4 + 1,7 + 2,4 + 3,7 = cerca de 16 min. A espera na fila chegou a 49 min.
- **Memória.** O job tem 2 GB (informado pela sessão que examinou o servidor). O `flutter build web` usava 2,4 GB, porque ensaia um build de WebAssembly que não usamos.
- **Jobs repetidos.** O mesmo PR foi enviado com nomes diferentes (`pr-160`, `pr-gem-160`, `pr-conab`). O GitLab só cancela o antigo quando o nome do ramo é o mesmo.
- **Sem conferência.** `/health` não dizia o commit, e nada avisava quando o staging publicava outro ramo.

## 2. Como fica

```
push ou PR no GitHub
   | webhook (e, por garantia, de hora em hora)
   v
GitLab, ramo automacao: sincronizar
   | mesmo commit do GitHub em main, develop e pr-<n>
   v
GitLab CI: verify-python, verify-flutter, build-web, build-aab-debug
   | pr-<n>: termina aqui
   | main e develop, só com os quatro verdes
   v
publicar: avança publicado/producao (main) ou publicado/staging (develop)
   | webhook do GitHub para o Dokploy, que já existe
   v
Dokploy compila e publica
   v
publicar (continua): commit em /health = esperado, fontes prontas, telas 200

vigiar, de hora em hora: publicado x esperado; se divergir por mais de 60 min, falha e avisa
```

**Por que ramos `publicado/*`.** O Dokploy publica qualquer push no ramo que segue. Seguindo um ramo que só o CI avança, ele passa a depender do CI, usando o webhook que já funciona e sem guardar no GitLab uma chave do Dokploy. O commit é o mesmo da `main` ou da `develop`.

**O que saiu do caminho manual:** envio do espelho à mão, disparo do CI, acompanhamento do deploy e conferência do commit. SSH não é etapa de entrega.

**Fila:** um nome por PR, então um push novo cancela o CI do anterior. `publicar` e `sincronizar` nunca são cancelados no meio. PR parado há mais de 24 h e conteúdo já testado não voltam para a fila.

**Limite conhecido:** o executor é único e o GitLab não dá prioridade a um ramo. A publicação da `main` espera a vez. As opções estão na seção 5.

## 3. Memória do build web

Mesmo commit, mesma máquina:

| Comando | Pico | Tempo | `main.dart.js` |
| :--- | ---: | ---: | :--- |
| Antes | 2.416 MB | 46 s | `21a8e4e5…` |
| Com `--no-wasm-dry-run` | 1.055 MB | 31 s | `21a8e4e5…` (idêntico) |

A mesma opção entrou no `Dockerfile`, então o Dokploy também usa menos memória ao publicar.

## 4. Ativação, uma vez só

Ordem importante: os apps do Dokploy só mudam de ramo no fim. Até lá, a entrega atual continua igual.

1. **GitHub, token restrito** (só o Rafael pode): *fine-grained*, apenas neste repositório, `Contents: read and write` e `Pull requests: read`.
2. **GitLab, projeto do espelho:** ramos `main`, `develop` e `automacao` protegidos, com envio forçado permitido só para a automação; permitir envio pelo token do job; ramo padrão `main`.
3. **GitLab, gatilho e variáveis:** criar um gatilho de pipeline. Salvar `GITHUB_ENTREGA_TOKEN` e `GATILHO_CI_TOKEN` como variáveis **mascaradas e protegidas**, para que nenhum `pr-<n>` consiga lê-las.
4. **GitHub, webhook:** eventos de push e de pull request para o endereço do gatilho no ramo `automacao`. O endereço contém o gatilho: tratar como senha. As entregas ficam visíveis em *Settings > Webhooks > Recent Deliveries*.
5. **GitLab, agenda:** de hora em hora no ramo `automacao` (o plano gratuito não permite menos).
6. **GitHub:** criar `publicado/staging` e `publicado/producao` nos commits que já estão no ar.
7. **Dokploy:** o app de staging passa a seguir `publicado/staging`. Provar com um commit conhecido e só então mudar o de produção para `publicado/producao`.

Ainda sem prova real: se o GitLab aceita o conteúdo do webhook do GitHub com as
restrições atuais do projeto. Conferir no passo 4; se recusar, a agenda de hora em
hora mantém a sincronização enquanto se ajusta.

Para desfazer: voltar os dois apps para `develop` e `main`. A entrega volta a ser a de antes.

## 5. Decisões de custo e servidor

| Opção | Efeito | Custo e risco |
| :--- | :--- | :--- |
| Dois jobs ao mesmo tempo no executor atual | A fila anda quase duas vezes mais rápido | Sem custo. Exige memória livre no servidor; mudar com medição |
| Segundo executor só para `main`, `develop` e `automacao` | A publicação deixa de esperar os PRs | Outra máquina ou mais memória |
| Limite de 4 GB por job | Folga para o pacote Android | Sem custo se houver memória; menos necessário para o web depois da seção 3 |
| Executores do GitLab para os jobs leves | Sincronização e publicação sem fila | Cota mensal gratuita; o GitLab pode pedir cartão |

## 6. Emergência

- **Produção quebrou:** reverter o merge por PR (`git revert -m 1 <merge>`). A entrega normal publica a reversão.
- **CI parado e correção urgente:** com aprovação do Rafael, avançar `publicado/producao` pelo GitHub até o commit desejado, ou usar *Deploy* no painel do Dokploy. Registrar no PR.
- **Dokploy não publicou:** ver *Recent Deliveries* no GitHub, depois a lista de deploys do app. *Redeploy* repete o último commit.
- **SSH:** só se o painel do Dokploy estiver fora do ar, para diagnosticar ou reiniciar o serviço. Nunca para copiar código ou editar o contêiner: a próxima publicação apaga a mudança.
- **Depois de publicar:** não abrir o Radar antes de `/health` mostrar `feed: live+snapshot`. Com o cache frio, cada visita dispara outra coleta completa.
