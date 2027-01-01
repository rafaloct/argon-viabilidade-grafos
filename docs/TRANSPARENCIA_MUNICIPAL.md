# Transparência municipal do Tocantins

Que portal cada uma das 139 prefeituras usa, e o que dá para ler dele por API pública. O registro está em
`src/transparencia/municipios.json` e sai da leitura dos próprios portais, com a evidência de cada um.
A ficha do município mostra um retrato gravado dessa leitura, **desligado por padrão**.

## Cobertura, lida em 29/12/2026

| Situação | Municípios | O que quer dizer |
|---|---|---|
| `confirmada` | **51** | Documentação pública no portal e resposta sem credencial |
| `api_pendente` | 77 | Sistema conhecido, mas a API pede credencial ou não tem documentação |
| `sem_adaptador` | 11 | Não reconhecemos o sistema |

| Sistema | Municípios | Leitura |
|---|---|---|
| Barco Digital | 20 | **Sim.** API “pública, sem autenticação”, em `/cidadao/acesso_automatizado` |
| NucleoGov | 31 | **Sim**, com o cabeçalho `X-NucleoGov-Services: true`. As rotas mudam de um portal para outro |
| Megasoft | 94 | Não. A API responde que é preciso pedir um token ao gestor do órgão |
| GovWeb | 29 | Não. A documentação exige e-mail e senha de um cadastro |
| 7Focus | 22 | Não. Não há documentação de API |
| Prodata | 3 | Não. Não achamos documentação |

Um município pode ter mais de um sistema: 32 dos 94 com Megasoft também têm um portal com API confirmada.

### Diferenças para o catálogo recebido

O arquivo `municipios_to_fornecedores.csv` e o MCP da conversa principal não estavam ao alcance deste trabalho. O registro foi
refeito do zero, e por isso os números mudam:

| | Catálogo recebido | Registro com evidência |
|---|---|---|
| Megasoft | 103 | 94, com cidade e UF conferidas no próprio portal |
| NucleoGov | 8 | 31 |
| Barco Digital | 16 | 20 |
| 7Focus | 2, mais Tupirama e Crixás | 22. Tupirama usa Barco Digital |
| Não identificados | 26 | 11 |
| Palmas | sem adaptador | **Confirmada**, mas só para órgãos e unidades |

Por que valem 31 e 20, com a prova de cada município: `docs/TRANSPARENCIA_RECONCILIACAO.md`.

`crixas` e `maurilandia` na Megasoft são cidades de **Goiás** com o mesmo nome. Só vale portal que declare a cidade e a UF.

## Regras

1. Rota só entra se a documentação daquele portal a descreve. Nada de tentar endereço por semelhança.
2. Megasoft, 7Focus e GovWeb entregam ao navegador uma credencial do próprio site, ou pedem cadastro. **Não usamos.** Falta a autorização do órgão.
3. Nada de pessoa: folha, diárias, dívida ativa, segurados e fiscais ficam fora, e fornecedor, CPF, e-mail e telefone são tirados da resposta.
4. Só leitura. O contrato da Barco Digital tem rotas que gravam, e elas não estão no registro.
5. Resposta sem registro não é zero. O portal pode ter o dado em outro sistema e não na API.
6. Toda leitura traz sistema, endereço, documentação e hora.

Limites do cliente: 2 pedidos por portal e 8 no total ao mesmo tempo, prazo de 20 s, três tentativas espaçadas, memória de 15 minutos.

## Na ficha do município

| Variável | Efeito |
|---|---|
| `TRANSPARENCIA_MUNICIPAL` vazia | Nada muda na tela |
| `TRANSPARENCIA_MUNICIPAL=true` | A ficha ganha “Portal da prefeitura”, com o retrato que vem no projeto |
| `TRANSPARENCIA_ATUALIZAR=true` | O servidor relê os portais uma vez por dia, em segundo plano, e guarda no volume |

As duas estão ligadas em produção desde 29/12/2026, por decisão do Rafael. A primeira leitura sai logo que a chave é ligada. O painel de serviços
mostra a rodada como “Portais das prefeituras”: última leitura, próxima, municípios com dado e quantos falharam.

- **Abrir a ficha nunca consulta portal.** Ela lê `src/transparencia/leituras.json` ou a cópia do volume, a que for mais nova.
- Mostra as licitações do ano, quantas o portal marca como abertas, até cinco com data pela frente e o total de cada recurso.
- Recurso que falha fica com a última leitura boa, a hora dela e o erro. Depois de 7 dias aparece “base antiga”.
- Data que já passou some sozinha, mesmo sem leitura nova.
- **Virada do ano:** sem registro no ano corrente, mostra o anterior, com o ano escrito. As próximas datas vêm dos dois anos.
- Portal sem leitura diz o sistema e o motivo, sem número e com o link.

No retrato de 29/12/2026, **25 dos 51** municípios têm licitação de 2026 na API. Nos outros o portal respondeu vazio, falhou ou não documenta a rota.

| Antes | Depois |
|---|---|
| ![Antes](evidence/transparencia/ficha/antes_pc.jpg) | ![Depois](evidence/transparencia/ficha/depois_pc.jpg) |
| ![Antes, no celular](evidence/transparencia/ficha/antes_cel.jpg) | ![Depois, no celular](evidence/transparencia/ficha/depois_cel.jpg) |

Linha aberta: [Brejinho de Nazaré](evidence/transparencia/ficha/aberta_pc.jpg). Sem leitura possível: [Almas](evidence/transparencia/ficha/pendente_pc.jpg).

## Prova com município real, em 29/12/2026

Feita pelo servidor MCP. O resultado inteiro está em `docs/evidence/transparencia/pilotos.json`.

| Sistema | Piloto | Resultado |
|---|---|---|
| NucleoGov | Miracema | 47 licitações de 2026, 24 marcadas como abertas |
| NucleoGov | Alvorada | 17 unidades. Licitações: o portal responde vazio |
| NucleoGov | Palmas | 30 unidades; a documentação só descreve essa rota |
| Barco Digital | Araguaína | 187 registros de convênio |
| Barco Digital | Pugmil | 98 contratos de 2026 |
| Barco Digital | Tupirama | Responde, sem dispensa registrada em 2026 |
| Megasoft | Almas | `api_pendente`, com o motivo |
| 7Focus | Santa Tereza do Tocantins | `api_pendente`, com o motivo |
| GovWeb | Talismã | `api_pendente`, com o motivo |
| Nenhum | Gurupi | `sem_adaptador` |

O adaptador de Swagger genérico lê `url_api_swagger` quando o portal publica o campo. **Nenhum dos 139 publica hoje**, nem
`dados_obtidos_de`: ele está testado só com contrato de mentira.

## Cuidado ao usar os números

- Em Araguaína, o mesmo convênio aparece em várias linhas, uma por processo, com o valor total repetido. **Não some.**
- “Aberta” é a marca do portal. Em Miracema há licitação aberta com julgamento em data que já passou.
- Na Barco Digital, licitações incluem dispensa e inexigibilidade.

## Atualizar

`python -m scripts.transparencia.descobrir` refaz o registro em cerca de um minuto e avisa o que mudou. Município fora do ar fica
com o que já tinha. A mudança entra por PR.
`python -m scripts.transparencia.ler` refaz o retrato da ficha em menos de um minuto.

## O que destravaria mais municípios

Um pedido de token da Megasoft aos gestores cobriria até 62 prefeituras que hoje não têm nenhuma API. É comunicação externa e
depende do Rafael.
