# Auditoria das vocações dos 139 municípios

Consulta às fontes: 2026-12-26.

## O que havia

Cada município tinha um texto livre de vocação. O código dizia “base auditada” e
“Perfil Socioeconômico SEPLAN/IBGE”, sem documento, data nem página por
município. As categorias saíam de palavras-chave desse texto. Nada disso é fonte
primária, então o texto saiu do produto.

## Regra nova

O município recebe a categoria quando o indicador oficial está na média dos 139 municípios ou acima dela. Energia exige usina renovável em operação com 1 MW ou mais; turismo, presença no Mapa do Turismo Brasileiro.

| Categoria | Indicador | Fonte | Ano |
|---|---|---|---|
| Grãos | Valor da produção de arroz, feijão, milho, soja e sorgo | IBGE, tabela 5457 | 2025 |
| Pecuária | Rebanho bovino ou produção de leite | IBGE, tabelas 3939 e 74 | 2025 |
| Piscicultura e pesca | Valor da produção de peixes de criação | IBGE, tabela 3940 | 2025 |
| Agroindústria | Empresas de fabricação de alimentos | IBGE, tabela 9418 | 2024 |
| Irrigação e fruticultura | Valor da produção de frutas | IBGE, tabela 5457 | 2025 |
| Silvicultura e bioeconomia | Extração vegetal não madeireira e silvicultura | IBGE, tabelas 289 e 291 | 2025 |
| Logística | Empresas de transporte de carga e armazenagem | IBGE, tabela 9418 | 2024 |
| Indústria, comércio e serviços | Valor adicionado da indústria e dos serviços privados | IBGE, tabela 5938 | 2021 |
| Energia | Usinas renováveis em operação, 1 MW ou mais | ANEEL, SIGA | 2026 |
| Turismo | Presença no Mapa do Turismo Brasileiro | Ministério do Turismo | 2019 |

## Resultado

De 312 atribuições antigas, 145 foram confirmadas e 167 saíram. Entraram 147 com
fonte. 23 municípios ficam “sem registro acima da média”. A comparação linha a
linha está em `vocacoes-139-municipios.csv`.

## Limites

- Mostra atividade registrada em estatística oficial. Não é aptidão, potencial nem indicação de investimento. Os anos variam por fonte, e a última edição do Mapa do Turismo em dados abertos é a de 2019.
- A média favorece municípios grandes. Um município pequeno pode viver de uma
  atividade e ainda assim ficar abaixo dela.
- Pesca artesanal e área irrigada por município não têm série oficial usada aqui:
  as categorias medem só peixe de criação e frutas.
- O IBGE ainda não publicou o valor adicionado por setor depois de 2021.
- Nenhum cálculo de viabilidade usa a vocação. Ela filtra municípios e ordena os
  programas sugeridos; essa ordem muda com a correção. Sem vocação registrada,
  todos os programas aparecem.

Para atualizar: `python scripts/gerar_vocacoes_to.py`.
