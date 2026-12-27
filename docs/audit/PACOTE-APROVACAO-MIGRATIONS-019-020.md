# Pacote de aprovação: migrations 019 e 020 em produção

**Situação:** 019 **aplicada em 2026-12-25 18:08 UTC**, com aprovação do Rafael
(evidência no fim). 020 **aplicada em 2026-12-25 21:31 UTC**, também aprovada. Qualquer novo acesso
ao banco de produção, inclusive só leitura, também depende dele.
**Banco:** Supabase do Desenvolve TO (produção). **Preparado em:** 2026-12-25.

## O que decidir

| | 019: fechar a autopromoção | 020: criar as tabelas de propostas |
|:--|:--|:--|
| Resolve | Conta nova virar `admin` e ler processos | 502 em `/proposals`; `/intake` não grava |
| Urgência | Alta | Normal |
| Recomendação | Aplicar já | Esperar o #135 e a decisão sobre o `/intake` |
| Depende de deploy | Não | Sim, do #135 no ar |
| Apaga dados | Não | Não |

## De onde vem a evidência

| Afirmação | Fonte |
|:--|:--|
| Regras abertas em `operadores`, processos e anexos; `anon` lê `operadores` | Leitura do catálogo de produção em 2026-12-25, antes de o acesso ser suspenso |
| `proposals` e `proposal_documents` não existem | Mesma leitura, mais o 502 no log da aplicação |
| 1 conta, 1 operador ativo, 3 processos | Mesma leitura, só contagens |
| Cadastro aberto (e-mail e Google) | Configuração pública do Supabase Auth, 2026-12-25 |
| Conta nova vira `admin`; a 019 bloqueia; as reversões funcionam | Reprodução em Postgres 16 local |

**Não conferido:** a lista exata de permissões por tabela, se a conta existente é a
do operador ativo e se algo mudou desde a leitura. Isso é o passo 2, dentro da aprovação.

## 019

**Hoje.** O cadastro no Supabase Auth está aberto (e-mail e Google) e as regras do
banco tratam qualquer conta logada como equipe. Uma conta nova pode gravar a
própria linha em `operadores` como `admin`. Além disso, a lista de operadores é
legível sem login. O furo foi reproduzido em Postgres local, não em produção.

**Muda.**
- `operadores`: cada um lê só a própria linha; cadastro só pelo backend ou pelo painel.
- Processos, movimentações, anexos e arquivos: só operador ativo, com os mesmos
  papéis mínimos que a API já exige.
- Processos e linha do tempo deixam de poder ser apagados por conta logada.

**Risco.** Se algum operador real estiver sem linha ativa em `operadores`, perde o
acesso aos processos; a API já o recusa hoje pelo mesmo motivo. Ferramenta que use
a chave pública direto nessas tabelas para de funcionar; no repositório não há nenhuma,
mas os workflows do n8n não foram conferidos.

**Reverter.** `supabase/rollback/019_reverter.sql`. Devolve as regras anteriores
e **reabre o furo**; não devolve o acesso sem login. Só para o caso de a equipe
ficar sem acesso.

**Se esperar.** O furo continua aberto. Na leitura de 2026-12-25 havia 1 conta e 1
operador, ou seja, nenhum sinal de conta estranha naquele momento; isso não prova que
nunca houve. Paliativo sem mexer nas regras: desligar o cadastro de novas contas
no painel do Supabase. Ele impede conta nova, mas não fecha a leitura sem login de
`operadores`.

## 020

**Hoje.** `proposals` e `proposal_documents` não existem em produção. Por isso
`GET /proposals` dá 502 e `POST /intake` não consegue gravar.

**Muda.** Cria as duas tabelas, com acesso só pelo backend, e a coluna `municipio`,
que a API já envia. Tira de `anon` a escrita automática em tabelas futuras.

**Risco.**
- **Antes do #135**, `/proposals` não exige login: criar a tabela tornaria CNPJ/CPF
  e telefone públicos assim que houvesse proposta. Por isso a ordem é obrigatória.
- **`POST /intake` não exige login.** Com a tabela criada, qualquer pessoa passa a
  poder gravar propostas, com dado pessoal real. É decisão de produto e LGPD: manter
  aberto como formulário público, com limite de uso e aviso de privacidade, ou exigir
  login.

**Reverter.** `supabase/rollback/020_reverter.sql`. Remove as tabelas só se estiverem
vazias; com qualquer proposta gravada, para com erro e não apaga nada.

**Se esperar.** Nada vaza. A tela de propostas segue com erro e nenhuma proposta
é gravada.

## Ordem de execução

1. Rafael aprova a 019. O sim cobre os passos 2 a 4 e, se preciso, a reversão.
2. Conferência em produção, só leitura: guardar regras e permissões atuais e
   confirmar que o operador ativo corresponde a uma conta. Se algo diferir deste
   pacote, parar sem aplicar e avisar.
3. Aplicar a 019 em uma transação.
4. Rodar `supabase/verificacao/019.sql`: todas as linhas com `ok = true`.
5. Teste de uso: Rafael entra, abre um processo e um anexo.
6. #135 mesclado e no ar: `/proposals` sem login responde 401.
7. Rafael decide sobre o `/intake` e aprova a 020. O sim cobre os passos 8 e 9.
8. Confirmar que as tabelas ainda não existem. Aplicar a 020 em uma transação e rodar `supabase/verificacao/020.sql`.
9. `/proposals` com login responde 200 com lista vazia; sem login, 401.

Falhou o passo 4 ou o 5: reverter a 019 e avisar.

## Prova

`tests/test_rls_postgres_real.py`, em Postgres 16 descartável: o furo antes, o
bloqueio depois, cada papel, e o ciclo aplicar, verificar e reverter das duas.
O teste imita o Supabase com um esqueleto mínimo; não é uma cópia do banco real.

SHA-256 dos arquivos a aprovar (se mudarem, a aprovação não vale):

```
512b17e4f0032b321ac7f936469c0e295bd1a7281fcc7600b113b3e605453d95  019_operadores_sem_autopromocao.sql
3e0e36e24106864f166edac5590144ff011517a53a23368054304ce4210cace8  020_proposals_acesso_restrito.sql
```

## Como aprovar

- "Aprovo conferir e aplicar a 019 em produção."
- "Aprovo conferir e aplicar a 020 em produção, com o `/intake` aberto" ou "com login".

## Registro da aplicação da 019

| | Antes | Depois |
|:--|:--|:--|
| Conta logada em `operadores` | Lia e gravava tudo | Lê só a própria linha |
| Sem login nas 4 tabelas | Tinha permissões; lia `operadores` | Nenhuma permissão |
| Processos, anexos e arquivos | Qualquer conta logada | Só operador ativo, por papel |
| Linhas (operadores, processos, movimentações, anexos) | 1, 3, 11, 1 | 1, 3, 11, 1 |

- **Conferência:** regras iguais às do pacote; 1 admin ativo, ligado à única conta;
  nenhuma conta sem vínculo.
- **Aplicação:** SHA-256 do arquivo igual ao aprovado; histórico do banco
  `20261225180817 019_operadores_sem_autopromocao`.
- **Verificação:** `supabase/verificacao/019.sql` com 12 de 12 em `true`.
- **Autopromoção:** `EXPLAIN INSERT` em `operadores` como conta logada, em transação
  só leitura: `42501 permission denied for table operadores`.
- **Conta fictícia sem vínculo:** nível 0 e zero linhas nas 4 tabelas e no bucket.
- **Operador real (simulado no banco):** nível 4, com acesso aos 3 processos e ao anexo.
- **API pública do Supabase sem login:** 401 nas 4 tabelas.
- **Pendente:** passo 5, o teste de uso do Rafael na tela.

## Registro da aplicação da 020

- **Conferência:** 019 ativa, tabelas ausentes, #135 no ar (`/proposals` sem login: 401).
  Chave privilegiada presente na API de produção, provada pelo tipo de chave no log do
  Supabase; o valor não foi lido.
- **Aplicação:** histórico `20261225213116`, SHA-256 igual ao aprovado.
- **Verificação:** `supabase/verificacao/020.sql` com 11 de 11 em `true`; 0 propostas gravadas.
- **Aberto:** `POST /intake` segue sem login e agora consegue gravar.
- **Pendente:** `/proposals` com login de operador.
