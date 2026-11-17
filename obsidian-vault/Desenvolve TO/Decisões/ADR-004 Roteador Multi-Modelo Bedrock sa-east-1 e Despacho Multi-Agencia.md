# ADR-004 — Roteador Multi-Modelo Frontier no Amazon Bedrock (`sa-east-1`), Orquestrador E2E Paralelo e Despacho Multi-Agência

- **Data**: 2026-11-17
- **Status**: Aceito e Implantado (M111–M115)
- **Contexto**:
  - A conta AWS do projeto (`634781127625`, New AWS Experience Project em `sa-east-1`) dispõe de US$ 200,00 em créditos e acesso `ON_DEMAND` / `INFERENCE_PROFILE` a modelos Frontier (`mistral.mistral-large-3-675b-instruct` 675B a 219 ms, `deepseek.v3.2` 671B MoE a 236 ms, `qwen.qwen3-vl-235b-a22b` 235B VL a 331 ms e `global.anthropic.claude-sonnet-4-6` a 957 ms).
  - Na ponta social e bancária, o ciclo da Tabela Inicial (`1993 ASPLAN → 2026 FNO → Tocantins 2045`) exigia revisão preventiva dos processos trabalhistas (CNDT/TST, CRF-FGTS, INSS, provisões CLT e otimização legal no Simples Nacional), cofre de acúmulo de arquivos obrigatórios e minutas formais de despacho para as 4 entidades competentes (Prefeitura/JUCETINS/SEFAZ, Naturatins/CREA/Emater, Consórcio Tripartite SICS/Unitins/UFT/FAPTO e Agência Bancária BASA/BB/BNDES).

## Decisão

1. **Roteamento Inteligente por Complexidade (`TaskTier` em `src/aws_bedrock.py`)**:
   - `reasoning`: `mistral.mistral-large-3-675b-instruct` → `deepseek.v3.2` → `global.anthropic.claude-sonnet-4-6`
   - `extraction`: `deepseek.v3.2` → `mistral.mistral-large-3-675b-instruct` → `qwen.qwen3-next-80b-a3b`
   - `vision`: `qwen.qwen3-vl-235b-a22b` → `mistral.mistral-large-3-675b-instruct` → `global.anthropic.claude-sonnet-4-6`
   - `deep_audit`: `global.anthropic.claude-sonnet-4-6` (com Prompt Caching `cachePoint`) → `mistral.mistral-large-3-675b-instruct`
   - Exclusão de modelos com *cold-start* > 30s (`nvidia.nemotron-super-3-120b`, `claude-opus-4-6-v1`) da rota de tempo real.
2. **Pool HTTP Keep-Alive (`_HTTP_CLIENT`) e Paralelização (`ThreadPoolExecutor`)**:
   - Reuso de sockets TLS com `*.sa-east-1.amazonaws.com` e geração concorrente dos 10 artefatos do `Dossie_Eletronico.zip` (`1,72 s` de ponta a ponta incluindo upload S3).
3. **Auto-Ancoragem Proporcional nos Casos-Base do Tocantins (`match_and_scale_preset_to_inputs`)**:
   - Relatos livres por voz/texto herdam coeficientes técnicos do caso-base correspondente em `PRESETS_TO` e escalam CAPEX/folha com expoente de economia de escala ($0,75$) quando o produtor ainda não informou orçamento discriminado, evitando contaminação pelos defaults industriais de 2.000 t/ano do caso Charque.
4. **Infraestrutura Governada em `sa-east-1` (`desenvolveto-governance-sa-east-1`)**:
   - Bucket S3 `desenvolveto-dossies-vault-634781127625-sa-east-1-prod`, Guardrail `leizat77ge1c` e AWS Budget `DesenvolveTO-200USD-Ceiling-prod` (alertas em 50%, 80% e 95%).
