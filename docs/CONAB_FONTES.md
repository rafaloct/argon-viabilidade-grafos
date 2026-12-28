# CONAB: fontes, termos e limites

Verificado na origem em 26 de dezembro de 2026. Código: `src/conab_referencias.py`.

## O que existe

A CONAB não tem API documentada para estes dados. Ela publica arquivos de texto na
área **Downloads** do [Portal de Informações](https://portaldeinformacoes.conab.gov.br/).
Os endereços abaixo vieram da lista que a própria página carrega, não de tentativa.
O portal regrava os arquivos todo dia (cabeçalho `Last-Modified`).

| Dado | Arquivo oficial | Série | Última data lida | Recorte do Tocantins |
|---|---|---|---|---|
| Preço por região imediata | [PrecosMensalRegiaoImediata.txt](https://portaldeinformacoes.conab.gov.br/downloads/arquivos/PrecosMensalRegiaoImediata.txt) | Mensal, desde jan/2026 | nov/2026 | 9 das 11 regiões imediatas; 7 com os produtos usados aqui |
| Preço por estado | [PrecosMensalUF.txt](https://portaldeinformacoes.conab.gov.br/downloads/arquivos/PrecosMensalUF.txt) | Mensal, 12 meses | nov/2026 | Média do estado |
| Custo de produção | [CustoProducao.txt](https://portaldeinformacoes.conab.gov.br/downloads/arquivos/CustoProducao.txt) | Sem calendário fixo | mar/2026 | Pedro Afonso (soja, milho 2ª safra) e Lagoa da Confusão (arroz) |
| Safra de grãos | [LevantamentoGraos.txt](https://portaldeinformacoes.conab.gov.br/downloads/arquivos/LevantamentoGraos.txt) | Mensal | 2026/27, 3º levantamento | Só o estado, sem município |

Formato: texto, `;`, Latin-1, sem dicionário de dados publicado junto.

| Arquivo | Campos usados | Unidade e moeda |
|---|---|---|
| Região imediata | produto, região, ano, mês, nível, valor, unidade, valor por quilo | R$ na unidade de venda (60 kg, 15 kg, litro) e R$ por kg |
| Estado | produto, ano, mês, nível, valor por quilo | R$ por kg |
| Custo | produto, safra, município, mês, custo variável, fixo e renda de fatores | R$ por hectare e R$ por 60 kg |
| Safra | ano agrícola, época, levantamento, área, produção | mil hectares e mil toneladas |

## Cultura por cultura

| Produto | Preço ao produtor | Custo no TO | Safra |
|---|---|---|---|
| Soja | Sim | Sim | Sim |
| Milho | Sim | Sim, 2ª safra | Sim |
| Arroz em casca | Sim | Sim | Sim |
| Feijão (cores e caupi) | Sim | Não publicado | Sim |
| Gergelim | Não publicado | Não publicado | Sim |
| Boi gordo | Sim | Não publicado | Não se aplica |
| Leite | Sim | Não publicado: há 12 estados, sem o Tocantins | Não se aplica |

## Termos

| Onde | O que diz |
|---|---|
| [Consulta de preços de mercado](https://consultaprecosdemercado.conab.gov.br/#/home) | “As informações podem ser reproduzidas, desde que citada a fonte Conab. Proibida a comercialização das informações disponibilizadas.” |
| [Boletim da safra, dez/2026](https://www.gov.br/conab/pt-br/atuacao/informacoes-agropecuarias/safras/safra-de-graos/boletim-da-safra-de-graos/3o-levantamento-safra-2026-27/3o-levantamento-safra-2026-27) | “Qualquer parte desta publicação pode ser reproduzida, desde que citada a fonte.” |
| Portal de Informações, onde estão os arquivos | Nenhum termo ao lado dos arquivos. Rodapé: “Todos os Direitos Reservados”. O link “termo de uso” do rodapé leva à página inicial da CONAB. |
| [Dados abertos da CONAB](https://www.gov.br/conab/pt-br/acesso-a-informacao/dados-abertos) | Diz estar fora do Decreto 8.777/2016. No rodapé: “Todo o conteúdo deste site está publicado sob a licença Creative Commons Atribuição-SemDerivações 3.0 Não Adaptada”. |
| dados.gov.br | A busca por “conab” traz conjuntos antigos marcados “Indisponível”. Não é usado. |

Os termos não combinam entre si, e nenhum fala destes arquivos:

- A [CC BY-ND 3.0](https://creativecommons.org/licenses/by-nd/3.0/deed.pt-br) vale para o
  site gov.br/conab. Ela **permite** uso comercial com crédito e **proíbe** distribuir
  versão alterada. O portal dos arquivos é outro endereço.
- Quem proíbe comercializar é a Consulta de Preços de Mercado, também em outro endereço.
- A favor do uso: a [Lei 9.610/1998](https://www.planalto.gov.br/ccivil_03/leis/l9610.htm),
  art. 7º, § 2º, não protege os dados em si, só a seleção e a organização da base; e a
  [Lei 14.129/2021](https://www.planalto.gov.br/ccivil_03/_ato2019-2022/2021/lei/l14129.htm),
  art. 29, trata de livre utilização. Se ela alcança a CONAB neste caso, não sabemos.

Isto é leitura técnica, não parecer jurídico. A pergunta está pronta, **sem envio**, em
[CONAB_CONSULTA_FORMAL.md](CONAB_CONSULTA_FORMAL.md). O Rafael autorizou ligar em produção
em 27/12/2026, antes da resposta. A tela segue avisando.

Uso adotado, pelo termo mais restritivo:

- só fatos (valor, praça, data, unidade), sempre com o crédito à Conab;
- nenhum texto nem tabela integral copiada; a tela mostra o último valor de cada produto;
- o recorte guardado é só do Tocantins e não é oferecido para baixar nem como base;
- **os dados não podem entrar em produto pago** (relatório vendido, plano, API para
  terceiros) sem resposta da CONAB à consulta formal.

Preço de varejo ficou de fora: a CONAB o publica em parceria com o DIEESE, fonte que
este projeto não usa.

## Como o arquivo entra

1. Uma tarefa de fundo confere os prazos a cada 6 horas: preços e safra a cada 7 dias,
   custo a cada 30. Se uma fonte falha, só ela é pedida de novo em 1, 5, 15 e 30 minutos,
   e depois volta ao intervalo normal. Nenhum pedido da tela baixa arquivo. À mão:
   `python -m src.conab_referencias`.
2. Só entra se for texto, tiver as colunas conhecidas, até 40 MB, algum registro do
   Tocantins, data igual ou mais nova e pelo menos metade dos registros da versão anterior.
3. Guarda o recorte, o SHA-256 do arquivo original e o do recorte, a data-base e o dia da
   conferência. Ficam as 3 últimas versões.
4. Falhou, continua a última versão boa. Passado o dobro do prazo sem conferir, a tela
   avisa que pode haver dado mais novo.

Ligar: `CONAB_REFERENCIAS_ATIVA=true` e `CONAB_REFERENCIAS_PASTA` numa pasta que
sobreviva à troca do contêiner. Desligar: `false`; a ficha e o simulador voltam a ser o
que eram, sem apagar nada.

Em produção, a chave está no comando de início do app no Dokploy
(`env CONAB_REFERENCIAS_ATIVA=true uvicorn …`). Reverter: limpar o comando e publicar de novo.

## Regras de conta

- **Quilo:** unidade em quilos ou tonelada é dividida. Se a CONAB também publica o valor por
  quilo e a diferença passa de 1 centavo, não há sugestão.
- **Leite:** é pesquisado por litro. O valor por quilo é o publicado; não usamos densidade.
- **Unidade contada** (fruto, dúzia): não vira quilo.
- **Boi:** o preço é o da arroba de boi gordo, não o da carne.
- **Praça:** a da região imediata do município, segundo o
  [IBGE](https://servicodados.ibge.gov.br/api/v1/localidades/estados/17/municipios). Sem
  pesquisa na região, ou com mês atrasado, vale a média do estado, com esse nome.
- **Custo operacional** é variável mais fixo; o total soma a renda de fatores.
- **Safra** soma as épocas do último levantamento. Conferido contra a planilha do boletim.
- Preço ou custo com mais de 24 meses não aparece. Valor zero é ausência.

## Limites

- O mesmo valor se repete em regiões diferentes (soja a R$ 126,38 em Porto Nacional e em
  Araguaína, nov/2026). Leia como referência estadual com praça, não como cotação local.
- O custo é de uma fazenda típica da agricultura empresarial. Não representa agricultura
  familiar nem outro município.
- Os dados não têm pessoa nem empresa.

## Valor com o nome da CONAB no resto do sistema

Só há dois jeitos de um número levar o nome da CONAB:

1. vir do arquivo oficial, com praça, mês e unidade (`cost_reference.referencias_conab` e
   `presets_to.com_referencias`); com a chave desligada, ele não aparece;
2. citar um documento oficial aberto e conferido, com estado, mês e unidade. Hoje, só as
   análises mensais da mandioca de outubro e novembro de 2025.

O cadastro de custos (`POST /costs/ingest`) recusa valor com fonte CONAB.
`tests/test_conab_valores_antigos.py` impede a volta de valor solto.

## Trocar o aviso depois do envio da consulta

Preencher `CONSULTA_ENVIADA = ("DD/MM/AAAA", "protocolo")` em `src/conab_referencias.py`. O aviso passa de "falta consultar" para "consulta enviada, aguardando resposta" em todas as telas. O uso interno e a proibição de venda continuam escritos até a resposta.
