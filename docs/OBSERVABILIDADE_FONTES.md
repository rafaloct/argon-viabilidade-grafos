# Registros sem dado pessoal e saúde das fontes

Escrito em 27/12/2026. Decisão registrada na ADR-010, no cofre do projeto.

## 1. Registros (logs)

`src/log_seguro.py` limpa todo registro do processo antes de sair, inclusive o das bibliotecas e o texto dos
erros. **Fica sempre ligado**: é proteção, não fonte nova.

| Sai | Como aparece |
|---|---|
| Chave, senha, token, cookie, JWT | `[segredo_removido]` |
| CPF, CNPJ, e-mail, telefone, endereço, CEP, cartão | `[cpf_removido]`, `[fone_removido]` e parecidos |
| Tudo depois do `?` no registro de acesso | `?[removido]` |
| IP nas mensagens do sistema | `[ip_removido]` |

Problemas que isso corrige:

- a rota `/projects/context-by-phone?phone=…` gravava o telefone inteiro no registro de acesso;
- mensagens de limite e de recusa gravavam o IP de quem chamou.

**O IP continua no registro de acesso do servidor web.** O art. 15 da
[Lei 12.965/2014](https://www2.camara.leg.br/legin/fed/lei/2014/lei-12965-23-abril-2014-778630-publicacaooriginal-143980-pl.html)
manda empresa que oferece aplicação na internet, com fins econômicos, guardar o registro de acesso por 6 meses,
sob sigilo. **A confirmar:** se os registros do servidor hoje duram 6 meses e quem pode ler. O repositório não
mostra isso.

Se a limpeza falhar, a mensagem é retida, e não mostrada crua. É a última barreira. A regra continua sendo não
registrar o dado.

Limite: nome de pessoa escrito no meio de um texto livre não é reconhecido.

## 2. Saúde das fontes

`GET /territorial/fontes/saude`, desligada por padrão (`FONTES_SAUDE_ATIVO=true` liga). Só lê o que já está
guardado; nunca consulta a fonte.

| Situação | Quer dizer |
|---|---|
| `em_dia` | Cópia dentro da validade |
| `vencida` | Cópia passou da validade |
| `falhando` | Última tentativa falhou; a cópia anterior, se houver, segue no ar |
| `sem_leitura` | Fonte ligada, mas nunca lida |
| `desligada` | Não conta como problema |

- Toda fonte que usa `CopiaLocal` entra sozinha. As do Radar entram pela situação que ele já guarda.
- **Alerta:** quando a situação muda, sai uma linha `ALERTA fonte …` no registro, uma vez só. A volta também é
  registrada.
- **Monitor externo:** `?exigir=true` responde 503 quando há problema. Nenhum monitor foi contratado ou ligado.
- A rota não traz endereço, erro técnico, chave nem dado de pessoa.

Limites: a situação vive na memória, então falha anterior a uma publicação não aparece até a próxima tentativa.
A mudança só é percebida quando alguém consulta a rota.

## 2.1. Painel na página “De onde vêm os dados”

`GET /territorial/fontes/painel`, aberta pela mesma chave (`FONTES_SAUDE_ATIVO=true`). Desligada, a página fica como
era. Não há tela nova: o painel entra no topo da página de fontes, e cada fonte ganha “Ver a captação”.

**De cada fonte:** estado, última leitura válida, próxima tentativa, registros, data-base, versão do conteúdo (12 primeiras
letras do SHA-256), o que houve em português e as cinco últimas mudanças.

| Na tela | Quando |
|---|---|
| Em dia | Lida dentro da validade |
| Desatualizada | Passou da validade, ou a própria base é antiga (ANA irrigação, FUNAI e INCRA) |
| Falhando | A última tentativa falhou. A data mostrada é a da última leitura **boa**, nunca a da tentativa |
| Sem leitura | Ligada e nunca lida |
| Sem pedido ainda | Lê só quando alguém abre a ficha, e ninguém abriu desde que o app subiu |
| Não ligada | Desligada neste servidor. Sem número, sem data e sem versão |

**Serviços:** aplicativo (versão, publicação e desde quando), banco e guarda de arquivos (uma leitura de teste, com o tempo
de resposta) e fila de captação. A fila aparece como não ligada até a proposta de `docs/FASE_AGORA.md` ser aplicada.

- Fonte gravada no projeto diz que **não tem leitura automática**: entra por atualização do sistema.
- A versão é a do que o app usa. Só muda quando o conteúdo muda; nas da CONAB e da CAPAG, é a do arquivo original.
- O servidor mede no máximo uma vez por minuto, com prazo de 4 segundos por serviço, e anota de hora em hora.
- O histórico fica no volume do servidor e sobrevive à publicação. Sem volume, a tela avisa que ele recomeça.
- Não há porcentagem de tempo no ar: ainda não temos medição própria que a sustente.
- Endereço, nome do bucket, erro técnico, chave e dado de pessoa não saem na resposta.

| Antes | Depois |
|---|---|
| ![Antes, no computador](evidence/painel-servicos/antes_pc.jpg) | ![Depois, no computador](evidence/painel-servicos/depois_pc.jpg) |
| ![Antes, no celular](evidence/painel-servicos/antes_cel.jpg) | ![Depois, no celular](evidence/painel-servicos/depois_cel.jpg) |

Captação aberta: [no computador](evidence/painel-servicos/prova_pc.jpg) e [no celular](evidence/painel-servicos/prova_cel.jpg).
As fotos são de um servidor local lendo as fontes de verdade, sem banco nem bucket configurados: por isso os dois aparecem
como não ligados.

## 3. Decreto 13.201/2026, governança de dados

Texto lido no [Senado Federal](https://legis.senado.leg.br/norma/44602609/publicacao/44606699) em 27/12/2026.

**Não obriga a TrioVia nem o Estado do Tocantins.** Vale para a administração federal direta, autárquica e
fundacional (art. 1º, § 1º). Estatal que presta serviço público entra só no Capítulo IV (§ 2º).

| Ponto | Artigo | Efeito para nós |
|---|---|---|
| Hospedagem fora do órgão exige três condições, entre elas cópia de segurança em território nacional | 44 | Só se um órgão federal contratar o sistema |
| Contratos passam a seguir a regra 180 dias após a publicação (DOU de 10/12/2026), prazo que pode ser prorrogado | 47 | A partir de 08/06/2027, pela contagem corrida |
| Detalhes dependem de atos futuros | 45 e 46 | Acompanhar; não antecipar exigência |
| Revoga os Decretos 10.046/2019, 10.403/2020, 11.266/2022 e 11.574/2023 | 54 | Não citar mais esses como vigentes |

O que já fazemos e combina com ele, sem ser obrigação: origem e data em cada dado, só o necessário, nada de
pessoa em fonte pública.

Isto é leitura técnica, não parecer jurídico.
