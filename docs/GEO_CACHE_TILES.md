# Camadas do mapa em blocos: cache, validade e custo

**Protótipo desligado.** Escrito em 27/12/2026. Só `GEO_CAMADAS_ATIVO=true` liga. Nenhuma tela usa, e
nenhuma camada busca dado fora: a única registrada é a malha do IBGE que já está no projeto.

## Vale a pena agora?

**Ainda não.** O mapa atual baixa a malha inteira uma vez, em 424 KB (124 KB comprimida), e funciona bem.

| Medida no Tocantins | Hoje, arquivo inteiro | Em blocos |
|---|---|---|
| Ver o estado todo | 424 KB | 35 a 52 KB |
| O mesmo, comprimido | 124 KB | cerca de 23 KB |
| Tempo para gerar um bloco | não se aplica | até 43 ms no zoom mais distante; menos de 2 ms a partir do zoom 8 |

Passa a valer quando entrar camada grande, como polígonos de unidades de conservação ou desmatamento, ou
quando o mapa mostrar várias camadas juntas.

## Como funciona

1. `GET /territorial/geo/camadas` lista as camadas: crédito, licença, página oficial, hora da leitura,
   data-base (vazia se a fonte não informa), situação e endereço dos blocos.
2. `GET /territorial/geo/{camada}/{z}/{x}/{y}.mvt` devolve só o pedaço do mapa na tela, no formato
   [Mapbox Vector Tile 2.1](https://github.com/mapbox/vector-tile-spec/tree/master/2.1), que o MapLibre já lê.

O bloco leva apenas os campos permitidos da camada. O resto nem sai do servidor.

## Validade e troca

| Situação | O que o navegador guarda |
|---|---|
| Endereço com a versão atual (`?v=`) | 1 ano. Dado novo gera versão nova, e portanto endereço novo |
| Endereço sem versão | 1 hora; pode usar a cópia antiga enquanto busca outra, ou se o servidor falhar |
| Camada desatualizada | 5 minutos, com o cabeçalho `X-Camada-Situacao: desatualizada` |
| Camada sem nenhuma leitura | Nada. Resposta 503, com pedido para tentar em 5 minutos |

A versão sai do próprio conteúdo. Não há botão de limpar cache: mudou o dado, mudou a versão. Quem já tem o
bloco recebe 304, sem reenvio.

## Quando a fonte falha

A última leitura boa continua no ar, marcada como desatualizada. Nova tentativa só depois de 1 hora. O
catálogo traz a mesma marca: a tela que usar a camada deve mostrar o aviso junto da data.

## Limites de custo

- Zoom de 4 a 12. Fora disso, 404.
- Cache de até 32 MB na memória; sai o bloco menos usado.
- Um bloco gerado por vez, para uma rajada de pedidos não ocupar o servidor.
- Bloco acima de 500 KB é recusado (413), com o pedido de aproximar o mapa.
- Nenhum serviço pago e nenhuma dependência nova.

## Regras para incluir uma camada

- Ler de arquivo ou cópia local. Nunca ir à fonte durante o pedido do mapa.
- Licença lida na página oficial. Sem isso, a camada não entra.
- Nada que aponte imóvel, pessoa ou família.
- **Não usar os blocos do `tile.openstreetmap.org` como fundo pelo nosso servidor.** A
  [política deles](https://operations.osmfoundation.org/policies/tiles/) proíbe baixar em massa e
  pré-carregar, e exige crédito visível. O mapa atual não usa fundo de terceiros.

## Próximo passo possível

Com o schema de `docs/GEO_PROVENIENCIA.md` (outro PR, também proposta), o próprio PostGIS gera o bloco com
`ST_AsMVT`. O endereço, os cabeçalhos e o catálogo ficam iguais; muda só quem desenha.

## Riscos

- Em zoom distante, o recorte simplificado pode deixar fresta fina entre municípios.
- O cache fica na memória de cada processo e some a cada publicação.
- Licença da malha do IBGE: a página de termos nos devolve 403. O dado já está em uso no projeto.

## Conferência

`tests/test_geo_camadas.py`, sem rede, com um leitor do formato escrito à parte. Também desenhado no
MapLibre do projeto em 1280 e 360: 139 municípios, sem erro.

![Blocos desenhados no MapLibre](evidence/geo-tiles/blocos-1280.jpg)
