# 24 — Auditoria UX Producao v2 (input do usuario, 2026-11-18)

Auditoria completa das areas publicas do Desenvolve TO — 4 etapas da Trilha do Produtor,
todas as abas do Modo Tecnico, Manual e endpoints expostos.

## O que funciona bem
- Motor financeiro: ICSD 4.71x, VPL R$ 85.747,78, TIR 41.7%, payback 3.4 anos;
  simulador E SE com 5 sliders; pre-check socioambiental; memorial com 16 cifras rastreadas
- Modo Tecnico ativo: Tornado (sensibilidade), Monte Carlo (300 sim, VaR 95%), e-FNO/BASA JSON
- Microcopy acolhedora Etapas 1-3 (valores de referencia, selos, resumo por municipio)

## Bugs criticos — NOVOS (UXF-7..10)
- UXF-7 [P0]: vazamento de parametros do caso-base entre projetos — Queijo coalho herdou
  coeficientes de Charque bovino (subproduto_nome, coef_materia_prima_por_kg,
  REQUIRES_CONFIRMATION). Invalida confianca do projetista.
- UXF-8 [P0]: card PREVIA AO VIVO sobrepoe botao de avancar na Etapa 3
- UXF-9 [P1]: CNPJ fallback silencioso 00000000000191 no e-FNO — risco de protocolo invalido
- UXF-10 [P1]: identificador interno openrouter:nvidia/nemotron-3.5-super-vl:free exposto
  no memorial tecnico — impressao de prototipo

## Ja cobertos pela leva UXF-1..6 (em merge/deploy)
abas vazias, vault 404, --- literais, botoes Swagger/ReDoc/Health, /docs publico,
card IA na dobra, link duplicado, versoes conflitantes, jargao/placeholders

## Escopo pendente
- UXF-11 [P2]: mobile 375px + telas internas pos-login (auditoria dedicada)
