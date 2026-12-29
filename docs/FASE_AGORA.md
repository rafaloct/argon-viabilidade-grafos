# Arquitetura leve, fase "Agora"

Pedido do Rafael em 29/12/2026. Só o que é de baixo risco, sem gasto novo e sem mudar tela, valor ou regra.
**Ao mesclar, só os cabeçalhos passam a valer.** O resto nasce desligado ou fora do ar.

| Item | Entregue | Ao mesclar |
|---|---|---|
| Inventário | Este documento | Nada muda |
| Cabeçalhos | `src/validade_http.py` | **Vale.** Segunda visita não baixa de novo o que não mudou |
| Fila de captação | `supabase/propostas/026_captacao.sql`, `src/captacao.py` | Desligada: falta aplicar o SQL, `CAPTACAO_ATIVA=true` e ativar cada fonte |
| `mv_municipio_resumo` | Na mesma proposta, com índice único | Não existe no banco até aplicar |
| 139 JSONs | `scripts/municipios_json.py` | Não enviados. Nenhuma tela lê |
| PMTiles | `scripts/pmtiles_camadas.py` | Não publicado. Nenhuma tela lê |

## Inventário, medido em 29/12/2026

### O que o navegador baixa em produção (celular, comprimido)

| Visita | Total | Dados e página |
|---|---|---|
| Radar, primeira vez | 3.810 KB, 23 pedidos | 63 KB |
| Ficha de um município, segunda vez | 152 KB, 38 pedidos | 92 KB |
| Tela da equipe, primeira vez | 672 KB, 15 pedidos | 258 KB |
| Tela da equipe, segunda vez | 262 KB, 15 pedidos | 258 KB |

O peso da primeira visita é o motor gráfico (2.035 KB) e o aplicativo (1.072 KB). Os dados são 2%.

| Peça do aplicativo | Bruto | Comprimido |
|---|---|---|
| `canvaskit.wasm` (Chromium) | 5.335 KB | 2.026 KB |
| `main.dart.js` | 3.491 KB | 1.048 KB |
| Nove fontes de letra | 480 KB | a Roboto de reserva sozinha pesa 168 KB |

**Vistos e não mexidos**, porque mudam comportamento: a tela da equipe pede duas vezes as oportunidades de Palmas ao abrir
(17 KB cada); a Roboto de reserva é baixada sempre; a Cloudflare não guarda o `.wasm`.

### Consultas ao banco

Pelas estatísticas do próprio Postgres, sem ler dado: **as telas públicas não consultam o banco.** Quase todo o tempo é gravação de projeto:
arestas e nós do grafo, de 11 a 24 ms cada, e o projeto, de 3 a 7 ms. Leitura do grafo: 5 a 7 ms. Não há consulta lenta a corrigir. O banco
de produção tem 108 MB; o plano gratuito vai até 500 MB.

## Cabeçalhos

- **Etiqueta de versão (ETag)** nas rotas públicas de dados e na página da equipe. O navegador pergunta sempre e recebe um 304 vazio
  quando nada mudou: não há risco de mostrar dado velho. Rota com login, de estado ou de ação fica fora.
- **Erro corrigido:** a malha dos municípios, os centros e o MapLibre valiam **um ano** em endereço sem versão. Quem já tinha visitado não
  receberia uma malha nova. Agora valem um dia. Dois testes antigos exigiam o cabeçalho errado e foram atualizados.

Medido no mesmo computador, com e sem a mudança, sem compressão:

| Segunda visita | Antes | Depois |
|---|---|---|
| Ficha de Palmas | 493 KB | **6 KB** |
| Tela da equipe | 1.119 KB | **4 KB** |

## Fila de captação

`pg_cron` acorda de hora em hora e põe na fila (`pgmq`) a fonte ativa que venceu. O servidor pega uma por vez, guarda o **bruto** no bucket em
`captacao/<fonte>/<sha256>.json.gz` e registra a leitura: hash, tamanho, registros, data-base ou o erro em português. Conteúdo igual não é guardado
de novo. Falhou: tenta em 1 hora, e na quinta vez sai da fila e fica no arquivo. O resumo por município é atualizado sem travar quem lê.

Fontes da primeira volta, lidas de verdade em 29/12/2026: IBAMA, ICMBio, FUNAI, INCRA e ANA. Juntas, 189 KB brutos e 35 KB comprimidos.
Ficam fora: queimadas (arquivos de até 200 MB), DETER, Receita e BNDES (leitura própria) e HidroWeb (senha).

**Prova:** testes num Postgres comum e uma rodada no staging com `pgmq` 1.5.1 e `pg_cron` 1.6.4 verdadeiros, em transação desfeita. Conferido depois:
nada ficou lá. Produção não foi tocada.

## Arquivos prontos para o bucket

| Entrega | Tamanho | Compare com |
|---|---|---|
| 139 JSONs, um por município | 747 KB no total; 5,4 KB cada, 2,1 KB comprimido | A ficha pede hoje vários endereços, 92 KB comprimidos ao todo, com partes que o JSON não traz (oportunidades, crédito rural, convênios) |
| Malha em PMTiles, zoom 4 a 9 | 263 KB; o maior bloco tem 22,7 KB | 424 KB o arquivo inteiro, 115 KB comprimido |

O PMTiles só compensa quando entrar camada pesada: para a malha sozinha, o arquivo comprimido de hoje já é menor que o pacote. O endereço leva a
versão tirada do conteúdo, então o que foi publicado nunca muda.

## Custo conferido

| Serviço | Uso novo, por ano, no pior caso | Limite gratuito | Custo |
|---|---|---|---|
| R2, espaço | Captação: 13 MB. JSONs: 9 MB com uma versão por mês. PMTiles: menos de 1 MB | 10 GB; a conta usa 0,48 GB | US$ 0 |
| R2, gravações | Menos de 4 mil | 1 milhão por mês | US$ 0 |
| Supabase | Extensões do plano gratuito; menos de 5 MB no banco | 500 MB | US$ 0 |

A [Cloudflare muda o preço do R2 em 2027](https://developers.cloudflare.com/r2/pricing/), de US$ 0,015 para US$ 0,0185 por GB no mês. Os 10 GB
gratuitos seguem, então nada muda para nós. **Nenhum item pediu plano pago.**

## O que depende de aprovação

1. Aplicar a proposta 026, no staging e depois em produção. Voltar atrás: `026_reverter.sql`.
2. Ligar `CAPTACAO_ATIVA` e ativar as fontes, uma por vez.
3. Enviar os JSONs e o PMTiles ao bucket.
4. Fazer a tela ler qualquer um deles. Isto muda comportamento e pede PR próprio.
