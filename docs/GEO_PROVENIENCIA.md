# Camadas geográficas com origem por registro

**Proposta, não aplicada em nenhum banco.** Escrita em 27/12/2026. Os arquivos ficam em
`supabase/propostas/`, fora de `supabase/migrations/`, para ninguém aplicar por engano.

## Para que serve

Hoje cada camada tem uma cópia em arquivo. Isso basta para mostrar um município. Não basta para:

- cruzar camadas (unidade de conservação dentro do município, obra perto de rodovia);
- guardar histórico (o que mudou desde a última leitura);
- provar, registro por registro, de onde veio o dado.

**Enquanto nenhuma tela precisar disso, não vale aplicar.** O primeiro uso natural é a camada de unidades
de conservação.

## Desenho

| Tabela | Uma linha é | Guarda |
|---|---|---|
| `fonte` | Uma fonte oficial | Órgão, página, licença e endereço dela, dia em que foi lida, uso comercial, crédito, frequência, campos permitidos |
| `coleta` | Uma ida à fonte, inclusive a que falhou | Endereço exato, hora, data-base, código SHA-256 e tamanho do arquivo, total de registros |
| `feicao` | Uma versão de um registro | Chave na fonte, município, campos, geometria, código do registro, coleta que trouxe e a última que confirmou |

A visão `vigente` entrega o registro atual já com fonte, licença, crédito, endereço, data-base e hora da
coleta. Assim nenhuma tela consegue ler o dado sem a origem.

### Regras que o banco garante

- Data-base vazia quando a fonte não informa. A data da coleta nunca ocupa o lugar dela.
- Fonte sem licença confirmada entra só como `nao_confirmado`.
- Geometria válida, no sistema certo e dentro do Brasil. Isso pega latitude trocada por longitude.
- Campo de pessoa (CPF, proprietário, autuado, telefone) é recusado.
- Endereço com chave ou senha é recusado.
- Registro que mudou ou sumiu é encerrado, não apagado. O servidor não tem permissão de apagar.
- Só o servidor lê. Visitante e usuário logado não têm acesso direto.

### Regras do código (`src/proveniencia.py`)

- Tudo ou nada: um registro ruim cancela a coleta inteira.
- Repetir a mesma coleta não duplica.
- Se sumirem mais de 20% dos registros, nada é gravado: costuma ser arquivo cortado.
- Campo fora da lista permitida da fonte é recusado.

Nenhuma rota usa o módulo, e ele não lê variável de ambiente. Por isso está desligado de fato.

## Coordenadas

| Uso | Sistema | Motivo |
|---|---|---|
| Guardar | SIRGAS 2000, EPSG:4674 | Sistema oficial do Brasil. É o que o INPE devolveu na leitura de 27/12/2026 |
| Área e distância | `geography`, em metros | Evita medir em graus |
| Mapa na tela | Web Mercator, EPSG:3857 | Só na hora de gerar o bloco do mapa; nunca para medir |

Conferência com a malha do IBGE que já está no projeto: 139 municípios, todos dentro dos limites do estado,
e soma das áreas a menos de 0,2% dos
[277.423,627 km² que o IBGE informa](https://servicodados.ibge.gov.br/api/v3/malhas/estados/17/metadados).

A malha é simplificada. Serve para mapa e filtro, **não para dizer se um imóvel está dentro ou fora de um
limite**.

## Como aplicar, quando for autorizado

1. Cópia de segurança do banco.
2. Aplicar `023_fontes_publicas_geo.sql` num banco de teste do Supabase e conferir que a extensão `postgis`
   está liberada no plano.
3. Rodar `023_verificar.sql`: tudo tem de dar verdadeiro.
4. Mover o arquivo para `supabase/migrations/`, com o próximo número livre.
5. Repetir em produção, em janela combinada. A proposta só cria objetos novos.

Aplicar em produção depende de autorização expressa do Rafael.

## Como voltar atrás

`023_reverter.sql` apaga só o que a proposta criou. Se houver dado, ele se recusa e pede exportação antes. A
extensão `postgis` fica, porque outro objeto pode usá-la.

## Riscos

- `postgis` ocupa espaço e entra na atualização do banco.
- O histórico cresce. Antes de ligar camada que muda todo dia, definir por quanto tempo guardar.
- Na produção atual há migrations antigas ainda não refletidas. Conferir o estado do banco antes.
- O schema não aparece na API do Supabase, e deve continuar assim.

## Testes

`tests/test_proveniencia_postgis.py` cria um banco descartável, aplica a proposta, grava, confere, reverte e
apaga. Nos dois CI (GitHub e GitLab), a imagem do banco de teste passou de `postgres:16-alpine` para `postgis/postgis:16-3.5-alpine`:
o mesmo PostgreSQL 16, com a extensão disponível.
