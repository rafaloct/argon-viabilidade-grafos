# Detalhe de uma compra do PNCP

Ao abrir uma compra na tela da equipe, o servidor busca no PNCP os itens, os arquivos do edital e, se houver, resultados, contratos e termos aditivos. Nada é baixado antes disso.

## Fonte

- API de integração do PNCP, só consultas (GET), sem chave: <https://pncp.gov.br/api/pncp/swagger-ui/index.html>. Rotas conferidas com compras reais do Tocantins em 27/12/2026.
- Rotas em `/v1/orgaos/{cnpj}`: `/compras/{ano}/{seq}/itens`, `/itens/quantidade`, `/itens/{n}/resultados`, `/arquivos`, `/contratos/contratacao/{ano}/{seq}` e `/contratos/{ano}/{seq}/termos`.
- Não encontrei licença escrita para os dados. São públicos por lei (Lei 14.133/2021, art. 174), e a tela credita a fonte.

## Regras

- **Ligar:** mesma chave das compras, `PNCP_COMPRAS_ATIVA`. Desligada por padrão.
- **Identificador:** `numeroControlePNCP`. A mesma compra aberta duas vezes usa a mesma leitura, válida por 6 horas.
- **Só compra da lista:** número fora da cópia de compras abertas recebe 404, sem ida à fonte.
- **Vazio e falha são diferentes:** 204 é "sem registro". Em contratos a fonte usa 404 para o mesmo fim. Outro erro aparece como "não respondeu", com botão para tentar de novo, e as outras partes continuam na tela.
- **Fonte fora do ar:** mostra a cópia anterior, avisada.
- **Pessoas:** resultados e contratos trazem nome e CPF de pessoa física, por exemplo em credenciamento de médicos. O servidor troca por "Pessoa física, nome omitido" antes de responder. Empresário individual também fica sem nome.
- **Valor simbólico:** 0 e 0,0001 aparecem como "não informado".
- **Arquivos:** só o link do próprio PNCP. O servidor não baixa nem guarda o arquivo.

## Limites

Limite de pedidos da API: não encontrado na documentação. Por isso só há leitura quando alguém abre a compra.

Até 50 itens, 50 arquivos, 10 itens com resultado e 10 contratos por compra. O que passar disso fica no edital. A cópia fica na memória e some a cada publicação.
