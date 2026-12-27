# InovaCAR: unidades de conservação, INPE e MapBiomas

**Só desenho. Nada está integrado.** O repositório do InovaCAR segue fora do nosso alcance no Dokploy e no
GitLab; por isso o documento fica aqui. Conferido em 27/12/2026, na fonte oficial. Complementa
`docs/MATRIZ_APIS_PUBLICAS.md`.

## Matriz

| Fonte | Acesso | Licença | Uso comercial | Atualização observada | O que serve |
|---|---|---|---|---|---|
| **Unidades de conservação**, [CNUC, MMA](https://dados.mma.gov.br/dataset/unidadesdeconservacao) | Aberto, CSV | Creative Commons Atribuição | Permitido, com crédito | Tabela de julho de 2026, publicada em 21/08/2026 | Limite oficial e lista por município |
| **INPE PRODES Cerrado**, [TerraBrasilis](https://terrabrasilis.dpi.inpe.br/) | Aberto, WFS, sem chave | [CC BY-SA 4.0](https://terrabrasilis.dpi.inpe.br/citacoes-e-licenca-de-uso/) | Permitido, com crédito e mesma licença na base derivada | 16/10/2026; dado anual | Desmatamento por ano, no estado |
| **INPE DETER Cerrado**, TerraBrasilis | Aberto, WFS, sem chave | CC BY-SA 4.0 | Igual ao anterior | Último aviso de 17/12/2026 | Área avisada por município e mês |
| **INPE Queimadas**, [dados abertos](https://data.inpe.br/queimadas/dados-abertos/) | Aberto, CSV | CC BY-SA 4.0 | Igual ao anterior | De 10 minutos a anual | Focos por município |
| **MapBiomas Alerta**, [API](https://plataforma.alerta.mapbiomas.org/api/docs) | **Conta e token** | [CC BY 4.0](https://alerta.mapbiomas.org/termos-de-uso/) | Permitido, com crédito | Não verificada sem conta | Total de alertas validados |

A licença do PRODES e do DETER constava como não encontrada na matriz. Foi encontrada e corrigida.

## O que cada uma traz para o Tocantins

**Unidades de conservação.** 35 no estado: 20 federais, 13 estaduais e 2 municipais; 26 de uso sustentável e 9 de
proteção integral. Só 8 têm plano de manejo registrado, e 4 passam para outro estado. A tabela traz os
municípios de cada uma. **Limite no mapa:** os polígonos publicados no portal vão até agosto de 2025. Os de 2026
aparecem só num link de compartilhamento pessoal, que não usamos.

**DETER.** 30.080 avisos no estado, somando todo o histórico. Camada `deter-cerrado-nb:deter_cerrado`, em
SIRGAS 2000, com classe, data, área, município e mês. Aviso é alerta rápido, **não é medida oficial de
desmatamento**: não somar com o PRODES.

**PRODES.** Camada `prodes-cerrado-nb:yearly_deforestation`, com estado, ano, área e classe. **Não traz
município**; exigiria cruzar com a malha do IBGE.

## Regras para usar

1. **Só total por município ou limite oficial.** Nunca aviso, alerta ou foco individual na tela.
2. **Nunca nome, CPF, CNPJ ou número do CAR** ao lado de alerta ou embargo. Alerta não prova infração, e o
   cruzamento aponta uma pessoa.
3. Pedir ao INPE só os campos do total. A geometria do aviso não é baixada nem guardada.
4. Município sem registro mostra “sem aviso no período na base”, e nunca “sem desmatamento”.
5. Crédito, data-base e hora da leitura junto do número.
6. Unidade de conservação aparece como limite informativo. **Não responde se um imóvel está dentro**: isso exige
   a base sem simplificação e conferência do órgão gestor.

## Desenho

```
CNUC (CSV)            ─┐
INPE (WFS, só totais) ─┼─> coleta em segundo plano ─> cópia local com origem ─> tela do InovaCAR
MapBiomas (com conta) ─┘                                (total por município)
```

| Camada | Frequência | Se a fonte falhar |
|---|---|---|
| Unidades de conservação | Mensal | Mantém a cópia, com a data |
| PRODES | Mensal, para um dado anual | Igual |
| DETER e focos | Diária, no máximo | Igual, com aviso depois de 3 dias |
| MapBiomas Alerta | Só depois da conta | Não se aplica |

Reaproveita o que está nos outros rascunhos: origem por registro (`docs/GEO_PROVENIENCIA.md`), blocos do mapa
(`docs/GEO_CACHE_TILES.md`) e saúde das fontes (`docs/OBSERVABILIDADE_FONTES.md`).

## CC BY-SA: o cuidado comercial

A licença do INPE permite cobrar pelo sistema. A
[mesma licença](https://creativecommons.org/licenses/by-sa/4.0/legalcode.pt) passa a valer para a **base adaptada
que for distribuída**. Por isso:

- guardar o dado do INPE separado do dado do cliente;
- não entregar arquivo que misture os dois;
- confirmar com advogado antes de vender relatório ou exportação com esses números.

## MapBiomas Alerta: o que falta

- Criar a conta e aceitar o termo é ato do Rafael. Não criamos conta nem aceitamos termo por ele.
- O token fica só no cofre do ambiente.
- A API liga o alerta ao CAR. Pediríamos apenas o total por município, sem os campos de imóvel.

## Não verificado

- ICMBio: a página responde, mas a licença dos dados não está clara. O CNUC já cobre as unidades federais.
- IBAMA (embargos): não verificado. Mesmo aberto, entraria só como total.
- Limite de pedidos por minuto do TerraBrasilis: não encontrado.

## Ordem sugerida

1. Unidades de conservação, em lista por município: licença simples, sem dado de pessoa.
2. DETER por município.
3. Focos por município.
4. PRODES por município, que depende de cruzamento geográfico.
5. MapBiomas, depois da conta.

**Bloqueios:** acesso ao repositório do InovaCAR; conta do MapBiomas; parecer sobre a CC BY-SA na exportação.
