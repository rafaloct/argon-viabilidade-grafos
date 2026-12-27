# Fatias Gemini F01–F14 — exploração Desenvolve TO (2026-12-26)

Origem: exploração Gemini modo Tarefas + auditoria interna. Cada fatia com
correção e teste/grep de prova neste PR.

| Fatia | Falha | Correção |
|---|---|---|
| F01 | Selos HOMOLOGADO BASA/Governo SICS/consórcio sem lastro | Removidos das duas UIs → "TrioVia • ferramenta de apoio à análise" |
| F02 | Log "parecer favorável" incondicional; score estático 85/Selo Ouro | Derivado do payload; placeholder até calcular |
| F03 | Claims auditado/oficial/comitê/e-FNO oficial | Suavizados p/ leitura interna/minuta/mapa interno não homologado; presets sintéticos rotulados |
| F04 | 4 motores sem canônico; veredito UI fail-open | Python canônico; Java PRIMARY exige JAVA_PARITY_GATE_PASSED; Dart fno = demo sintética; veredito fail-closed |
| F05 | NCM ambíguo escolhia redução arbitrária; exceção ignorada | ambiguo=True + candidatos, sem redução; exceção exclui |
| F06 | iva_dual ignorava cenário e redução | Cenário + red_fator aplicados; carga bruta sem créditos rotulada |
| F07 | "oficial" retornava manual com fonte de trava; revalidação vencida | Trava 26,5% coerente + alerta de revalidação |
| F08 | Cesta por substring ("novo"→ovo, "café" não casava) | Acento + fronteira de palavra; heurística não confirmada |
| F09 | Simples+transição contava IVA 2× no giro | Giro sem iva_liquido no Simples |
| F10 | VaR = queda vs base rotulado perda provável | queda_vs_base_p5 + var_absoluto + cvar_95 nomeados |
| F11 | Seed null/negativa, backend mentido, Sobol N(2d+2) | Seed ge=0 default 42, metodo backend/versão, falhas contadas, quantil interpolado, N(d+2) |
| F12 | Radar dedup só por id; id emenda colidia | Chave semântica ano+número+autor; id com código/hash; status pós-dedup |
| F13 | Busca sem acento, Almas⊂Palmas, região substring | NFD, igualdade canonicalizada, região exata derivada do município |
| F14 | Toque <48dp, sem headers/labels, hint 3,1:1 | ≥48dp, Semantics header/label contextual/expanded, contraste, aria-label/expanded HTML |

Ressalvas honestas: escopo "desconhecido" do Radar e KPI sobre base completa
seguem como próxima fatia (mudança de contrato/UI maior); textos de parecer
vindos do payload backend mantêm redação própria.
