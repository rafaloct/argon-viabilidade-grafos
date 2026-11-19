# ADR-007 — Sidecar RTC `desenvolveto-rtc` (fatia F5) ADIADO: gatilhos do plano 26 não atendidos

- **Data**: 2026-11-19
- **Status**: Aceito (decisão de adiar; gate executável + tripwire em `src/rtc_sidecar_gate.py`)
- **Referências**: `docs/vault/26_PLANO_RTC.md` §6/§7-F5 · fila TRIB-8 · ciclos #049–#052 do `OVERNIGHT_OPERATIONS_LOG.md`

## Contexto

A fila TRIB-8 (fatia F5 do plano RTC) condiciona a implementação do sidecar do motor oficial da Receita Federal — imagem `eclipse-temurin:21` + clone pinado + `flyway:migrate` + `api-regime-geral.jar` (perfil offline), `src/rtc_client.py` com timeout+fail-open, adaptador projeto→"operação anual" e endpoint interno `POST /rtc/regime-geral` — à exigência de **fidelidade total ao motor oficial**, com default explícito: *avaliar a necessidade antes; pular e registrar a decisão*.

O §6 do plano 26 define três gatilhos objetivos para executar a F5:

- **(i)** alíquotas oficiais 2027+ fixadas e presentes na base oficial;
- **(ii)** veredito cClassTrib do motor oficial exigido em produção;
- **(iii)** o lastro do memorial (TRIB-3) demandar cálculo assinado pela engine RFB (`CALCULO_SIMULADO` real).

## Verificação dos gatilhos (evidências de 2026-11-19)

| Gatilho | Resultado | Evidência |
| :--- | :--- | :--- |
| (i) Alíquotas 2027+ na base | **Não atendido** | Snapshot pinado `150cccbe` (gerado 2026-11-19): `ALIQUOTA_REFERENCIA` tem apenas 3 linhas, todas com vigência 2026-01-01→2026-12-31 (ano-teste CBS 0,9% + IBSUF 0,1% + IBSMun 0%); `ALIQUOTA_PADRAO` (overrides UF/município) tem **0 linhas**. Release upstream mais recente continua **1.6.1** — o próprio commit pinado. Fixação da referência 2027+ aguarda resolução (previsão até 15/12/2026); até lá a trava ADCT art. 127 (26,5%) segue como cenário, já sinalizada honestamente pela fonte `fallback_trava_ec132_referencia_nao_fixada` em `rtc_tables.aliquota_iva_referencia`. |
| (ii) cClassTrib do motor oficial exigido | **Não atendido** | Nenhum requisito registrado em `CONTEXT_STATE.json`, na fila ou nos docs exigindo veredito emitido pela engine RFB em produção. A classificação NCM→cClassTrib já é resolvida offline pelo snapshot (`rtc_tables.classificar_ncm`, fatia F2). |
| (iii) Cálculo assinado no memorial | **Não atendido** | TRIB-3/TRIB-7 (M159/M163) entregaram o lastro como bloco documental `rtc_fonte` (repo + commit + Portaria Cotec 342/2026 + hashes DOU verificados). O memorial referencia a fonte oficial; não há demanda por `CALCULO_SIMULADO` da engine RFB. |

Agravante operacional (mitigação do §8): o VPS Dokploy já opera sob carga alta e `desenvolveto-core-java` está em crash-loop (conectividade IPv4→pooler Supabase, registrado como `#manual` na fila). Adicionar +1 serviço Spring agora falharia no *capacity check* mesmo que um gatilho estivesse aceso.

## Decisão

1. **Não implementar a fatia F5 neste ciclo** — veredito `adiar_fatia_f5`, conforme o default da fila e a ausência dos três gatilhos.
2. **Materializar o gatilho como código**: `src/rtc_sidecar_gate.avaliar_gatilhos_f5()` avalia o gatilho (i) mecanicamente contra o snapshot (vigência pós-2026 em `ALIQUOTA_REFERENCIA` ou `ALIQUOTA_PADRAO` populada) e aceita (ii)/(iii) como flags de produto — re-executável a cada regeração do snapshot.
3. **Tripwire de teste**: `tests/test_rtc_sidecar_gate.py` trava o estado atual; se um novo release RFB publicar alíquotas pós-teste e o ETL for regerado, o contrato quebra e sinaliza a reavaliação (instrução explícita no teste: não "consertar", executar a F5).
4. **Reavaliação automática pendurada no ETL**: qualquer futura execução de `scripts/extract_rtc_tables.py` sobre release > 1.6.1 deve rodar `avaliar_gatilhos_f5()` antes de decidir; veredito `executar_fatia_f5` é pré-condição, não autorização — exige ainda capacity check do host e o escopo mínimo do §7-F5 (container + `rtc_client` fail-open + adaptador anual + endpoint interno).

## Motivos

- **Fidelidade real não está em jogo**: o §5 já provou que mesmo o motor oficial sairia `CALCULO_SIMULADO` para 2027+ (a base só tem o ano-teste) — o "número" projetado continuaria sendo nosso cenário; o sidecar adicionaria apenas fidelidade *estrutural* (CST/cClassTrib/memória de cálculo), já alcançada via port das tabelas.
- **Custo/risco sem contrapartida**: +1 serviço Java no host saturado, adaptador DF-e↔anual não-trivial e manutenção de mais um deploy — contra zero ganho mensurável para o usuário/banca hoje.
- **Decisão reversível e monitorada**: snapshot pinado + tripwire tornam o adiamento auto-sinalizante; nenhum contrato externo depende do sidecar.

## Alternativa rejeitada

- **Subir o sidecar preventivamente** para "já ter a engine quando as alíquotas saírem" — rejeitada: ocuparia RAM/CPU do VPS em crash-loop, criaria um endpoint morto até 2027 e não resolveria o número projetado (§5/§6).

## Consequências

- TRIB-8 sai da fila como *avaliada e adiada* (não "implementada"); a reabertura é automática via tripwire do teste ou via flags (ii)/(iii) registradas neste ADR.
- Quando a F5 for executada: reutilizar o escopo do §7-F5, respeitar o perfil `offline` (zero tráfego externo em runtime), o fail-open do `rtc_client` para as tabelas F1 e o capacity check prévio do host Dokploy.
- A paridade dual (core Java consumindo o mesmo sidecar) permanece como nota do §5 para o ciclo da F5, sem ação agora.
