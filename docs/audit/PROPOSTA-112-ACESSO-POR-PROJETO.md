# Proposta: acesso separado por projeto (#112)

**Situação:** migration 021 aplicada em produção em 2026-12-25 21:32 UTC, com aprovação do
Rafael. O código da API (PR #139) segue em rascunho, sem mesclar nem publicar.
**Exige:** a migration 019, já em produção. Não exige as 011–018 nem a 020.

## O problema

1. **Entre colegas não há separação.** A lista de processos mostra a cada operador só
   a fila e os próprios, mas quem tiver o id abre, edita e baixa anexo de qualquer um.
2. **O banco sozinho não resolve.** As 11 rotas de dossiê (`/projects/{id}/documents`,
   `export/*`, `credit-review` e outras) leem com a chave privilegiada, que ignora as
   regras do banco. A posse precisa ser conferida também na API.
3. **Provável defeito em produção.** A API lê `projects` com o token do operador, mas
   não há regra que permita. No Postgres local, com as regras da 019, abrir processo
   falha com "Projeto não encontrado" até para `admin`, e o detalhe vem sem os dados do
   projeto. Não foi a 019 que causou: vem da 010, de novembro. Não conferido em produção.

## A regra proposta

| | Leitor e operador | Supervisor e admin |
|:--|:--|:--|
| Fila (sem responsável) | Vê e pode assumir, sem abrir anexos nem dados do projeto | Tudo |
| Processo que assumiu | Acesso conforme o papel | Tudo |
| Processo ou dossiê de colega | Não encontrado (404) | Tudo |
| Atribuir a outra pessoa | Não | Sim |

Ao devolver o processo à fila, o operador perde o acesso ao projeto.

## O que muda

- `supabase/migrations/021_acesso_por_projeto.sql`: posse por projeto, regras das
  tabelas e dos arquivos, e nome único entre operadores ativos, porque o responsável
  é gravado pelo nome. A posse inicial vem dos responsáveis atuais.
- `src/auth.py`: `require_project`, que consulta no banco a mesma função das regras.
- `src/api.py`: as 11 rotas de dossiê passam a usá-la.
- `supabase/rollback/021_reverter.sql`: volta às regras da 019 sem apagar dados.

## Decisões do Rafael (2026-12-25)

1. **Quem vê o quê:** separação entre colegas da equipe, pela regra acima. Separar
   empresas clientes fica fora da #112 até haver uma segunda organização.
2. **Projeto sem processo:** só a gestão o abre e só ela cria processo sobre ele.
3. **Fila:** qualquer pessoa da equipe pode assumir e, com isso, ver o projeto.

Mesclar o código continua dependendo de aprovação própria.

## Riscos

- Operador que consulta dossiê sem ter assumido o processo passa a receber 404.
- Se já houver dois operadores ativos com o mesmo nome, a migration para com erro e
  nada muda. Na última conferência havia só um operador.
- Trocar o nome de um operador tira dele os processos gravados com o nome antigo.
  Gravar o id do responsável resolve de vez e fica para outra fatia.

## Fora desta fatia

- `/api/v1/projects/*`: guarda projetos em memória, sem dono; precisa de desenho próprio.
- As 5 tabelas de dívida e participantes das migrations 012–014, ausentes em produção.
- `/proposals`: segue visível a toda a equipe.

## Ordem, se aprovada

1. PRs #136, #137 e #138 verdes e mesclados.
2. PR desta proposta, com CI verde.
3. Aprovação própria: conferir e aplicar a 021. **Antes do deploy**: sem ela, a nova
   conferência nega dossiê a quem não é gestão.
4. Mesclar, publicar e testar com uma conta de cada papel.

## Prova local

Postgres 16 descartável, passando pelas funções reais da API: a própria operadora vê, a
colega não; fila; assumir e devolver; gestão; arquivos; tentativa de tomar processo ou
se dar posse; reaplicar e reverter. Um controle mostra o comportamento atual, sem a 021.

## Registro da aplicação da 021

- **Aplicação:** histórico `20261225213209`, SHA-256 `2915fb40…8841`, igual ao arquivo. O
  cabeçalho dele ainda diz "não aplicada"; não foi editado para manter o hash.
- **Linhas:** 1 operador, 615 projetos, 3 processos, 11 movimentações, 1 anexo e 1 arquivo,
  iguais antes e depois; 1 posse criada.
- **Admin (simulado no banco):** vê tudo, e os 3 processos já trazem o projeto.
- **Conta sem vínculo (simulada):** zero linhas em tudo e sem permissão em propostas.
- **Falta:** as 11 rotas de dossiê só conferem a posse depois do deploy do #139.
- **Reversão:** `supabase/rollback/021_reverter.sql` não devolve a `anon` a permissão de
  leitura em `projects`, que já não retornava nenhuma linha.
