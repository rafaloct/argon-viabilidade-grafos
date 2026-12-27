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
