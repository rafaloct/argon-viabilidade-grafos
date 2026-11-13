# M95 — Redações: disclaimers estilo Sebrae + remoção de over-promises

Último da fila natural (M92→M93→M94→M95). Item 5 da análise competitiva:
compliance de linguagem — a plataforma nunca pode ser lida como se
*concedesse* crédito.

## Findings auditados

| Local | Problema |
|---|---|
| `src/engine.py:946` | `parecer_solvencia_comite` = "Aprovado / Alta Solvência" — a palavra **Aprovado** vaza para o veredito da Trilha (L6772) e para os documentos (documents.py:1762) |
| `static_index.html:3237` | "garantindo total solvência e **aprovação com risco mínimo**" — promete aprovação |
| `static_index.html:2095` | "garanta a solvência do empréstimo mesmo em anos de seca ou crise" — promete solvência |
| `static_index.html:2127` | "nenhuma diretoria de banco estatal libera o recurso" — omite que atingir ICSD/VPL **não garante** |
| Resultado da Trilha (step 4) | **Sem disclaimer global** — documentos têm nota-legal; a tela do veredito não |
| `export_xlsx.py` (aba Capa) | Sem nota-legal |
| `export_pacote.py` (MANIFESTO.md) | Sem disclaimer |

Já corretos (referência de tom): `documents.py` nota-legal, `credit_review.py`
DISCLAIMER_PARECER, `socioambiental.py` DISCLAIMER_PRE_CHECK, preview CAPEX
"a IA pode errar".

## Task única (copy-only)

1. Engine: `"Aprovado / Alta Solvência (ICSD > 1.30)"` → `"Alta Solvência
   (ICSD > 1.30) — sinal positivo para a análise de crédito"`. (Verificado:
   nenhum teste/consumidor depende da string exata.)
2. UI: 3 over-promises reescritos + `.trilha-disclaimer` no fim do card do
   step 4: simulação preparatória, decisão é do agente financeiro.
3. XLSX Capa: linha merged itálica com a nota-legal (mesmo texto de
   documents.py).
4. MANIFESTO: parágrafo disclaimer ao final.
5. Testes: asserções da nota no ZIP/XLSX e do novo label do engine.

Invariante: zero mudança de cálculo — só strings.
