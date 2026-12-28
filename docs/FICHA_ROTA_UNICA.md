# Ficha do município em um pedido só

`GET /territorial/municipalities/{nome}/ficha` junta o perfil e as fontes que a ficha mostra. O
servidor Python já faz o papel de BFF; esta rota só reúne o que hoje exige vários pedidos.

```json
{"municipio": {"nome": "Palmas"},
 "secoes": {"conab": {"estado": "ok", "dados": {}},
            "credito_rural": {"estado": "indisponivel", "motivo": "a fonte demorou a responder", "dados": null}}}
```

- **Estados:** `ok`, `desligada` e `indisponivel`.
- **`dados`:** igual à resposta da rota própria da fonte. As rotas antigas continuam.
- **Prazo:** 8 segundos para todas. Fonte lenta ou com erro não segura as outras.
- **Sem cache aqui:** cada fonte já tem o seu.

**Acrescentar uma fonte:** uma linha em `SECOES`, em `src/ficha_unica.py`. CAPAG (#163), convênios
(#164) e fontes por município (#177) entram quando forem mescladas.

**No app:** ainda não usa esta rota. A troca fica para depois da fila, porque mexe em `radar_page.dart`,
que outros PRs também alteram.
