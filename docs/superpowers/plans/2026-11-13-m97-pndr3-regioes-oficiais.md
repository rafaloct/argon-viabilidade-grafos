# M97 — Reconciliação territorial oficial: PNDR III + Portaria SEPLAN 91/2024

## Descoberta (gatilho)
O item parked "PNDR dos ~20 municípios" virou reconciliação completa: a base embutida
(`MUNICIPALITIES_DATA`, 119 registros) usa tipologia PNDR II desatualizada — 95/119
divergem do bucket de renda oficial PNDR III (MIDR, Estudo Técnico Nº1, lista de
municípios, dados 2009-2021) e `prioritario_fno=True` em 117/119, quando a regra
oficial do Fator de Localização FNO (anexo Plano de Aplicação) é **74 prioritários /
65 demais** no TO. Isso faz o `regional_policies.py` prometer teto 100%/giro 35%/
prioridade MÁXIMA em municípios que oficialmente são "Média Renda e Alto Dinamismo"
(não-prioritários, fator 1,1).

## Fontes verificadas
- PNDR III: `Estudo_Tecnico_NIR_Tipologia_da_PNDR` (gov.br/mdr) — 139 municípios TO
  extraídos com tipologia completa + RGI. Regra prioritário: Baixa Renda (qualquer
  dinamismo) OU Média Renda e Baixo/Médio Dinamismo → 74/65 (bate com a contagem
  oficial do anexo).
- Regiões: Portaria SEPLAN nº 91/GASEC (DOE 6682, 22/10/2024) — 8 Regiões de
  Planejamento oficiais, listas completas confirmadas também pela LC 172/2026.
- Vocações dos 20: estilo conservador do dataset (âncoras verificáveis: ex. arroz
  irrigado Projeto Formoso em Lagoa da Confusão); marcadas para refinamento quando
  o Perfil SEPLAN estiver acessível.

## Mudanças
1. `src/territorial.py` — reescrever `MUNICIPALITIES_DATA` para 139 registros:
   `tipologia_pndr` = tipologia PNDR III completa ("Alta Renda", "Média Renda e Alto
   Dinamismo", ...), `prioritario_fno` = regra oficial, `regiao` = Região de
   Planejamento Portaria 91/2024 (8 regiões); vocações preservadas (119) +
   conservadoras (20). `IBGE_COMPLEMENTO_SNAPSHOT` esvaziado (mecanismo mantido).
   Comentário de fonte/provenance no topo do dataset.
2. `src/regional_policies.py` — alinhar à regra oficial:
   - teto participação: Baixa OU Média renda → 100% fixos; Alta → 80%
     (regra oficial 2-tier; giro/carência mantêm escala recomendatória);
   - `prioritario_fno` vira eixo explícito: `fator_localizacao` 0,9 vs 1,1 e
     prioridade legal só quando prioritário; parecer cita tipologia completa.
3. Testes — atualizar expectations (Dianópolis agora "Média Renda e Médio
   Dinamismo" prioritário Sudeste; Palmas único "Alta Renda"; contagem 74/65;
   snapshot sem 20 parciais) + novos testes de invariantes oficiais.
4. CONTEXT_STATE checkpoint + vault note.

## Invariantes
- Golden Master financeiro intocado (motor não muda).
- `"Baixa" in tipologia` / `"Alta" in tipologia` continuam funcionais.
- `get_municipality_profile`/`dados_parciais` semântica preservada (snapshot
  continua funcionando se IBGE trouxer nome novo).
