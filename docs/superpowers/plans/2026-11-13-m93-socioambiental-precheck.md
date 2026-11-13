# M93 — Pré-checklist socioambiental (BASA Ambiental)

Data: 2026-11-13. Orquestração: superpowers SDD (implementador + reviewer por task,
revisão final de branch). Antecessor: M92 mergeado (PR #10, prod verificado).

## Problema

O BASA Ambiental é a única via de análise socioambiental aceita pelo BASA para
agro/PRONAF nas agências (Resolução CMN 4.327/2014 — PRSA). A maior causa de
devolução de dossiê é bloqueio socioambiental descoberto tarde: área embargada,
imóvel rural sem CAR, atividade que exige licença sem o produtor saber. Hoje a
plataforma só lista os *documentos* de licenciamento no checklist
(`checklist_documental.py` fase `licenciamento`: FISA/BASA Ambiental, CAR, LP/LI,
coordenadas geodésicas). Falta um **pré-check determinístico e honesto** que
antecipe os critérios que o banco vai aplicar — restritivos (bloqueiam),
condicionais (precisam resolver antes do protocolo) e informativos.

## Decisões de escopo (fixas)

- **Sem verificação externa live.** Não há API pública confiável para embargos
  IBAMA/SICAR/lista suja dentro do escopo. O pré-check usa (a) dados do projeto
  já coletados (`municipio`, `uf`, `produto_principal`, `cnae_principal`,
  `setor`) e (b) um bloco **opcional** de autodeclaração
  `socioambiental: {...}` no payload. Cada critério informa `onde_verificar`
  com o portal oficial — honesto por construção, nunca finge consulta.
- **Nenhum novo nó-raiz MVPS.** O bloco `socioambiental` é opcional; payload sem
  ele produz o pré-check só com o que dá para derivar (licenciamento por
  atividade + município) e marca o resto como `pendente`/`nao_verificado` —
  nunca `ok` fabricado.
- **Classes de critério:** `restritivo` (impeditivo até comprovação contrária),
  `condicional` (exigido conforme caso), `informativo`.
- **Status:** `ok` | `pendente` | `atencao` | `nao_verificado` |
  `nao_se_aplica`. `ok` só quando autodeclaração explícita e coerente;
  ausência de declaração nunca vira `ok`.
- **Gating rural/urbano:** critérios de imóvel rural (CAR, APP/RL, geodésicas)
  viram `nao_se_aplica` quando `tipo_imovel == "urbano"`.

## Critérios (âncora BASA Ambiental / CMN 4.327)

| código | classe | gating | derivação |
|---|---|---|---|
| `EMBARGOS` | restritivo | sempre | autodeclaração; default `nao_verificado` + link consulta pública IBAMA |
| `TRABALHO_ESCRAVO` | restritivo | sempre | autodeclaração; default `nao_verificado` + link lista MTE |
| `SOBREPOSICAO_TERRITORIAL` | restritivo | rural | TI/quilombola/UC; default `nao_verificado` |
| `CAR` | condicional | rural | `possui_car`/`car_numero` → ok/pendente |
| `GEODESICAS` | condicional | rural | `coordenadas_declaradas` → ok/pendente (Planilha AmazôniaRural já no dossiê) |
| `LICENCA_AMBIENTAL` | condicional | sempre | mapa atividade→licenciamento (abaixo) |
| `APP_RL` | condicional | rural | autodeclaração `app_rl_regular` |
| `OUTORGA_AGUA` | condicional | atividade intensiva em água | autodeclaração `possui_outorga`/`usa_agua` |
| `CTF_IBAMA` | condicional | atividade potencialmente poluidora | autodeclaração `possui_ctf` |
| `DISPENSA_DOCUMENTAL` | informativo | baixo impacto | modelos de declaração de dispensa já existem no checklist |

### Mapa atividade→licenciamento (conservador)

Derivar de `cnae_principal` (divisão) com fallback `produto_principal`/`setor`
keywords: abate/laticínio/beneficiamento/agroindústria/indústria →
`exige_provavel` ("provavelmente exige LP/LI/LO — confirmar enquadramento na
Naturatins"); comércio/serviços baixo impacto → `possivel_dispensa` (ainda
`pendente` até confirmação). Default conservador: `exige_provavel`.

## Shape de saída

```json
{
  "criterios": [{"codigo","titulo","classe","status","detalhe",
                  "onde_verificar","fonte_legal"}],
  "resumo": {"restritivos_abertos": n, "condicionais_abertos": n,
             "informativos": n, "nao_se_aplica": n},
  "derivado_de": {"atividade_licenciamento": "exige_provavel|possivel_dispensa",
                  "tipo_imovel": "rural|urbano|nao_declarado"},
  "disclaimer": "Pré-checklist informativo — não substitui a análise oficial
                 do BASA Ambiental nem garante aprovação."
}
```

`render_socioambiental_md(packet)` → Markdown para o dossiê.

## Arquivos e interfaces

1. `src/socioambiental.py` (novo): `build_pre_check_socioambiental(payload: dict) -> dict`,
   `render_socioambiental_md(packet) -> str`, mapa de atividades, constantes
   de links oficiais. Determinístico, sem I/O, sem rede.
2. `src/api.py`:
   - `POST /projects/socioambiental-pre-check` — body = payload do projeto
     (mesmo shape do evaluate); `?formato=md` → Markdown.
   - `GET /projects/{project_id}/socioambiental-pre-check` — lê
     `mvps_inputs` persistido (o bloco `socioambiental` viaja no payload e
     persiste no JSONB sem custo).
3. `src/export_pacote.py`: `04_LICENCIAMENTO/Pre_Check_Socioambiental.md`
   no ZIP (depois dos artefatos do projeto; `_PENDENTES.txt` da fase
   continua existindo).
4. `src/static_index.html`: seção opcional/colapsável na Trilha — "Pré-check
   socioambiental (como o banco avalia)": 4 selects autodeclarados
   (tipo do imóvel, possui CAR?, área embargada?, possui licença?) +
   render dos critérios com chips de status. Não-bloqueante, escapado,
   `socioambiental` entra no payload enviado ao evaluate.

## Testes

- `tests/test_socioambiental.py`: critérios completos; classes; gating
  rural/urbano; `ok` só com autodeclaração; payload vazio → tudo
  pendente/nao_verificado + disclaimer; mapa de atividades (cnae divisão
  10-33 → exige_provavel; comércio → possivel_dispensa; desconhecido →
  conservador); md render.
- `tests/test_socioambiental_api.py`: POST JSON; `?formato=md`; GET com
  projeto persistido (fixture existente); 404 projeto inexistente.
- `tests/test_export_pacote.py`: membro `04_LICENCIAMENTO/Pre_Check_Socioambiental.md`.

## Verificação

`pytest -q`; `python -m src.cli --self-test` (Golden Master intacto);
staging → PR → CI → merge → prod.

## Fora de escopo

Consulta live a IBAMA/SICAR/MTE; alteração nos 22 nós-raiz; geoprocessamento
de coordenadas; integração com `credit_review` (pode vir depois como fonte de
evidência — parked).
