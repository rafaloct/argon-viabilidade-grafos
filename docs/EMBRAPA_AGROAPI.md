# Embrapa AgroAPI: ZARC e previsão do tempo

Serviço interno que consulta o zoneamento de plantio (Agritec v2) e a previsão
do tempo (ClimAPI v1). **Desligado por padrão.** A equipe usa pela tela
"Embrapa: época de plantio".

Código: `src/embrapa_agroapi.py` e `src/api_agro.py`. Testes: `tests/test_embrapa_agroapi.py`
e `tests/test_tela_agro.py`.

## O que a Embrapa documenta

| Ponto | Fonte |
|---|---|
| Plano gratuito: 1.000 requisições **ou** um mês, o que vier primeiro; depois o acesso é cortado até haver contrato | [Ficha Agritec](https://www.agroapi.cnptia.embrapa.br/portal/assets/docs/agritec.pdf), [ficha ClimAPI](https://www.agroapi.cnptia.embrapa.br/portal/assets/docs/climapi.pdf) |
| Token `client_credentials` em `https://api.cnptia.embrapa.br/token`, válido por 60 minutos | Guia "Primeiros passos", na página da API |
| Contrato do ZARC | [Especificação Agritec v2](https://www.agroapi.cnptia.embrapa.br/store/api-docs/agroapi/Agritec/v2) |
| Previsão em grade de 25 km, atualizada a cada 6 h, até 10 dias à frente | Ficha ClimAPI |

Não encontramos na documentação: se a quota é por API ou somada, se o token
conta, a hora da rodada da ClimAPI e regras de cache ou redistribuição. O código
assume o pior caso: soma tudo, inclusive o token.

## Rotas (equipe com login, papel operador ou acima)

| Rota | Devolve |
|---|---|
| `GET /interno/agro/situacao` | Ligada ou não, usadas, restantes, uso por API e pausas. Não consulta a Embrapa |
| `GET /interno/agro/culturas` | Culturas com zoneamento |
| `GET /interno/agro/zarc?municipio=&cultura_id=&plantio=AAAA-MM-DD` | Janelas por ciclo e solo e, com a data, o menor risco (20, 30 ou 40%) |
| `GET /interno/agro/clima?municipio=` | Chuva, temperatura máxima e mínima da rodada mais recente |

`culturas` e `zarc` aceitam `somente_cache=true`: nunca consultam a Embrapa. Sem
resposta guardada, devolvem 409 com o `custo` (idas à Embrapa, contando o token).

`desatualizado: true` avisa que a resposta guardada passou do prazo; com
`somente_cache`, `custo_atualizar` diz quanto custa renová-la.
Erros: 422 para entrada inválida, 429 para excesso de pedidos da pessoa e 503,
com `motivo`, quando não há resposta possível.

## Tela da equipe

Abre pelo botão **Embrapa: época de plantio**, na Gestão de Atendimento, só depois
do login. Mostra o contador e consulta o ZARC por município e cultura.

- Abrir a tela, escolher campos e consultar usam `somente_cache=true`: gasto zero.
- Se a resposta não estiver guardada, a tela mostra o custo e só busca depois do
  clique em "Buscar e gastar".
- O clima fica fora da tela: uma consulta completa gasta até 5.

### No processo do projeto

Quando o produto do projeto é uma lavoura zoneada ("Soja em grão", "Farinha de mandioca"), o
processo mostra a época de plantio: o menor risco publicado para plantar hoje, com a data da
consulta e a fonte. Só usa o que está guardado. Se não houver resposta guardada, mostra um botão
que abre a tela já com município e cultura; o gasto continua exigindo o clique em "Buscar e gastar".

## Como a quota é protegida

1. **Orçamento de 900 por ciclo** (máximo 1.000, mesmo que a configuração peça mais) e **60 por dia**. A unidade é gasta antes da chamada e não volta se ela falhar.
2. **Não renova sozinho.** `EMBRAPA_AGROAPI_CICLO` só muda quando a Embrapa conceder uma quota nova.
3. **Cache** em SQLite:

| Dado | Vale por | Em falha, usado até | Custo |
|---|---|---|---|
| Culturas | 90 dias | 365 dias | 1 para todos |
| ZARC por município e cultura | 30 dias | 180 dias | 1, com todos os riscos, solos e ciclos |
| Lista de rodadas do clima | 12 h | 48 h | 1 para todos |
| Série por variável, rodada e ponto da grade | 10 dias | não se aplica | 3 por ponto |

4. **Pausa automática** após 3 falhas seguidas: 15 minutos, dobrando até um dia. Um 429 começa em uma hora.
5. **Pedidos iguais simultâneos** viram um só.
6. **30 pedidos por hora por pessoa**, e só municípios do Tocantins e culturas da lista da Embrapa.

## Ligar em staging

1. Montar um volume persistente em `/app/estado`, gravável pelo usuário `app`.
2. Definir `EMBRAPA_AGROAPI_ESTADO_PATH=/app/estado/agroapi.sqlite3` e `EMBRAPA_AGROAPI_ATIVA=true`. As credenciais são `EMBRAPA_AGROAPI_DESENVOLVE_CLIENT_ID` e `EMBRAPA_AGROAPI_DESENVOLVE_CLIENT_SECRET`.
3. Conferir `/interno/agro/situacao`: `ativa` deve ser `true`. Se não for, `motivo` diz o que falta.
4. Fazer uma consulta de ZARC e uma de clima e comparar com o portal. Custa 7 unidades.

Para desligar, esvaziar `EMBRAPA_AGROAPI_ATIVA`. Sem volume o serviço não liga,
porque um redeploy zeraria a contagem.

Use a mesma credencial em **um só ambiente**: cada ambiente conta sozinho, e dois
somados podem passar da quota.

## Onde encaixar depois

O Desenvolve ainda não pergunta cultura, safra nem data de plantio, e nenhum
cálculo usa ZARC ou clima. O encaixe natural é a regra 45 do motor do BASA
(`docs/design/MOTOR-OFICIAL-BASA.md`), que alerta ou bloqueia pela janela de
plantio. Falta decidir em que etapa esses campos entram e se fora da janela será
aviso ou bloqueio. Hoje o serviço só informa.

## Falta para produção

- Contratar um plano ou decidir o que fazer quando o mês gratuito acabar. As fichas da Embrapa,
  lidas em 28/12/2026, dizem que o acesso é interrompido após 1.000 requisições ou um mês e só
  continua com contrato: Agritec R$ 250,00 por mês (10 mil requisições) e ClimAPI R$ 400,00 por mês
  (60 mil). Excedente: R$ 1,50 a cada 100 e R$ 6,00 a cada 1.000.
- Confirmar com a Embrapa os termos de cache e de exibição a terceiros.
- Rever o contador se houver mais de uma réplica: o SQLite serve a uma máquina só.
