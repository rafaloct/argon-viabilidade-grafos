# M94 — Foto/PDF de orçamento → CAPEX (`itens_investimento`)

Data: 2026-11-13. Orquestração: superpowers SDD. Antecessor: M93 mergeado
(PR #11, prod verificado). Objetivo: o produtor fotografa/anexa um orçamento
e a plataforma extrai os itens de investimento — ataca o nó-raiz mais
trabalhoso do checklist (`orcamento_capex` / `itens_investimento`).

## Decisões de escopo (fixas)

- **Preview, nunca autocommit.** A extração devolve itens normalizados + avisos;
  o produtor revisa e confirma — os itens entram na tabela `#tbodyTrilhaItens`
  (mesmo shape `{categoria, descricao, quantidade, valor_unitario}` que o motor
  consome via `_resolve_itemized_inputs`). Nada é injetado no evaluate sem
  clique do usuário.
- **Um arquivo por chamada**; UI permite uploads sequenciais.
- **Categorias whitelist** = as 9 chaves do CAMPO do motor:
  `maquinas_equipamentos`, `moveis_utensilios`, `obras_civis`, `veiculo`,
  `instalacoes`, `montagem_engenharia`, `ensaios_operacionais`, `treinamento`,
  `terreno`.
- **Honestidade:** `valor_unitario` <= 0 / NaN / ausente → item descartado +
  aviso (nunca inventa preço). `quantidade` inválida → 1 + aviso. Zero itens
  extraídos → 200 com `itens: []` + aviso honesto, não erro. LLM não
  configurado → 501 (mesmo padrão do `/ai/voice-extract-audio`).
- **Sem persistência** do arquivo nem do resultado server-side — extração pura.
- **Limite:** 8 MB por arquivo; envelope (base64/multipart) ~12 MB → 413 antecipado.

## Módulo `src/capex_extract.py` (novo)

- `extrair_itens_capex(conteudo: bytes, mime: str, nome_arquivo: str) -> dict`
- Reusa `anexo_analise._extrair_texto` (pypdf ≤5 páginas / texto / imagem→VL)
  e `anexo_analise._chamar_llm` (cadeia `ai_flows._llm_models`; visão só no
  primário — mesmo padrão do `_classificar_imagem`).
- Prompt sistema novo: extrai de orçamentos/cotações/pt-br
  `{"itens":[{"descricao","quantidade","valor_unitario","categoria_sugerida"}],
  "total_declarado": <num|null>}`. Regras no prompt: só itens de
  investimento/CAPEX; ignorar frete embutido se já no preço; null quando ilegível.
- `_normalizar_itens(llm_json) -> (itens, avisos)`:
  - categoria: `categoria_sugerida` ∈ whitelist → usa; senão keywords da
    descrição (forno/máquina/eq→maquinas; mesa/cadeira/armário→moveis;
    obra/construção/galpão/m²→obras_civis; caminhão/veículo/carro→veiculo;
    instalação/hidráulica/elétrica→instalacoes; montagem→montagem_engenharia;
    treinamento/capacitação→treinamento; terreno/lote→terreno); fallback
    `maquinas_equipamentos` + aviso agregado.
  - `valor_unitario`: float finito >0 senão descarta + aviso.
  - `quantidade`: float finito >0 senão 1 + aviso.
  - `descricao`: strip ≤200 chars; vazia → descarta + aviso.
  - cap 60 itens; `total_extraido_rs` = soma; divergência >5% vs
    `total_declarado` → aviso.
- Saída: `{itens, avisos, metodo_extracao, engine, total_extraido_rs,
  total_declarado, disponivel}` — `disponivel:false` quando LLM ausente/falhou
  (endpoint traduz para 501) ou arquivo ilegível.

## API `src/api.py`

- `POST /ai/capex-extract` — envelope idêntico ao voice-extract: multipart
  `file` (+`media_type`, `nome_arquivo` opcionais) ou JSON
  `{"file_base64","media_type","nome_arquivo"}`. 413 >8MB; 422 envelope ruim;
  501 sem LLM (`disponivel:false`); 200 com resultado (mesmo `itens:[]`).

## UI `src/static_index.html` (passo 3, painel `trilhaDetalheItens`)

- Botão "anexar foto/PDF do orçamento" (input file oculto, aceita
  `image/*,application/pdf`) → FormData → POST. Loading no botão.
- Preview: lista dos itens extraídos (descrição, categoria em pt-BR, qtd ×
  valor = subtotal), `total_extraido`, avisos em texto muted, nota "confira
  antes de adicionar — a IA pode errar".
- Botão "adicionar à lista" → cria linhas reais em `#tbodyTrilhaItens`
  (reusa markup de `addTrilhaItem`, `escHTML` nas descrições — só text input
  value, sem innerHTML de dado remoto). Falha/501 → mensagem muted
  "extração indisponível — preencha manualmente".

## Testes

- `tests/test_capex_extract.py`: normalização (whitelist, keywords, fallback),
  descarte de preço inválido, qtd default, cap 60, divergência de total,
  prompt/shape, sem-LLM → disponivel:false, pdf/imagem/texto via mocks de
  `_chamar_llm`/`_extrair_texto`.
- `tests/test_capex_extract_api.py`: multipart feliz, json base64, 413, 422,
  501 sem LLM, 200 com itens vazios.

## Verificação

`pytest -q`; `python -m src.cli --self-test`; staging → PR → CI → merge → prod.

## Fora de escopo

OCR local (tesseract) — imagem vai ao modelo VL; extração de `quadro_pessoal`;
múltiplos arquivos numa chamada; persistir o orçamento como anexo de processo
(follow-up natural: ligar `anexo_analise` ao CAPEX depois).
