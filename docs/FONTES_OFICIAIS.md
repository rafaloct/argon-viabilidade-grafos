# Fontes oficiais por município

Um arquivo por fonte em `src/fontes_oficiais/dados/`. O servidor lê só essa cópia: a tela não
espera pelo órgão, e a queda dele não derruba nada. **Desligado por padrão.**

| Variável | Efeito |
|---|---|
| `FONTES_OFICIAIS` vazia | Nada muda na tela |
| `FONTES_OFICIAIS=bndes,ibama` | Liga só as citadas |
| `FONTES_OFICIAIS=todas` | Liga todas as que têm arquivo válido |

Ligar em produção é decisão do Rafael, separada do merge.

## Regras

1. Todo dado traz órgão, link, licença, data-base e hora da leitura.
2. Sem registro não é zero. Fonte que não foi lida diz o motivo e não mostra número.
3. Nada de nome de pessoa, CPF, CNPJ ou processo. Só total ou limite que o órgão publica. Coordenada, só nas camadas de
   pontos abaixo, com a regra delas.
4. Cópia feita por outro órgão aparece como cópia, com o nome de quem copiou.
5. Resposta cortada, município desconhecido ou campo ausente é erro: o arquivo anterior fica.
6. Se o serviço recusar a leitura, não se contorna. Registra e segue.

## Atualizar uma fonte

`python -m scripts.fontes.<id>` lê a fonte, confere o contrato e troca o arquivo. A mudança entra por PR.
`python -m scripts.fontes.atualizar <id>` faz o mesmo e mostra o que mudou.
No GitHub, o workflow "Fontes oficiais ao vivo" roda isso no PR que muda um leitor, ou à mão. Ele deixa
o arquivo lido como artefato por 14 dias e não grava nada. Fonte fora do ar vira aviso, não erro.
Passada a validade do arquivo, a tela avisa que pode haver dado mais novo.

`hidroweb` é a única que pede login: `ANA_HIDROWEB_IDENTIFICADOR` e `ANA_HIDROWEB_SENHA` no ambiente de quem
roda o script. O workflow não tem a credencial e só avisa. O servidor não a usa.

## Pontos no mapa da ficha do município

Mostram onde ficam os registros que a ficha já conta, no mapa que já existe. Vêm depois do veredito e não mudam nenhuma
resposta. Arquivos em `src/fontes_oficiais/pontos/`, contrato em `src/pontos_mapa.py`, rota `/territorial/pontos/{ibge}`.
**Desligado por padrão:** `FONTES_PONTOS=todas`, ou os ids separados por vírgula. Ligar em produção é decisão do Rafael.

- **Ponto**, só para lugar público com nome oficial: estação, unidade de conservação, obra pública.
- **Quadrado de cerca de 11 km**, só com a contagem, para o que pode apontar um imóvel ou uma comunidade.
- **Embargo e localidade indígena ou quilombola:** quadrado com menos de 3 não é desenhado; entra só no total. O contrato
  recusa o arquivo que quebrar esta regra.
- Ponto que não cai no município declarado não é desenhado, e a ficha diz quantos ficaram de fora.

Conferido em 29/12/2026:

| Fonte | Coordenada | No mapa | Registros no estado | Desenhados |
|---|---|---|---|---|
| INPE DETER (`deter`) | Contorno do aviso | Quadrado | 4.835 | 4.834 |
| IBAMA, embargos (`embargos-ibama`) | Contorno | Quadrado, mínimo 3 | 2.100 | 876 |
| ICMBio, embargos (`embargos-icmbio`) | Contorno | Quadrado, mínimo 3 | 45 | 9 |
| ICMBio, unidades federais (`unidades`) | Limite | Ponto no meio da parte que está no município | 15 | 13 |
| IBGE, localidades indígenas (`indigenas`) | Ponto | Quadrado, mínimo 3 | 248 | 167 |
| IBGE, localidades quilombolas (`quilombolas`) | Ponto | Quadrado, mínimo 3 | 88 | 33 |
| INPE Queimadas (`queimadas`) | Ponto do foco | Quadrado | 10.156 | 10.150 |
| ANA, estações em operação (`estacoes`) | Ponto, no inventário aberto, sem senha | Ponto | 560 | 510 |
| CODEVASF, pelo Obrasgov.br (`obras`) | Ponto, com erro conhecido | Ponto que cai no município citado | 21 | 20 |

**Sem coordenada aproveitável:**
- **PNCP:** a API de consulta não tem o campo. Só município.
- **FUNAI, terras indígenas:** a planilha em dia não traz coordenada. A cópia com contorno, do IBAMA, para em 04/2022. A planilha de
  aldeias traz, e não é lida: aldeia não entra.
- **CODEVASF, outras 33 das 53 obras:** são do estado todo, têm ponto que contradiz o município citado ou não têm ponto.
- **ANA, área irrigada; INCRA; Receita e BNDES:** só total por município no que o sistema lê.

Atualizar: `python -m scripts.pontos_mapa <id>`. As queimadas baixam os meses do ano e levam alguns minutos.

## Acrescentar uma fonte

Três arquivos novos: `scripts/fontes/<id>.py`, `src/fontes_oficiais/dados/<id>.json` e
`tests/test_fonte_<id>.py`. A tela não muda. O contrato é conferido em `src/fontes_oficiais/__init__.py`.
