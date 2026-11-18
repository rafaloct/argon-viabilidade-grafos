# 25 — Calculadora RTC (Receita Federal) + Base CNPJ — oportunidade de integracao

Input do usuario (2026-11-18): repositorios oficiais MIT publicados pela Receita Federal
(Portaria Cotec 342/2026, DOU 13/11/2026, com hashes das versoes iniciais).

## Repositorios

| Repo | Lang | Uso proposto |
|---|---|---|
| ReceitaFederal/calculadora-rtc-regime-regular | Java 21 API REST | CBS/IBS/IS regime geral + /dados-abertos/aliquota-uniao|uf|municipio |
| ReceitaFederal/calculadora-rtc-simples-nacional | Java | CBS/IBS operacoes Simples Nacional |
| ReceitaFederal/calculadora-rtc-gerador-danfse | Go | FORA DE ESCOPO (fiscal/faturamento, nao viabilidade) |
| aphonsoar/Receita_Federal_do_Brasil_-_Dados_Publicos_CNPJ | Python ETL→Postgres | ~50M empresas: razao social, municipio, CNAE, Simples |

## Por que encaixa no Desenvolve TO

1. **Projecao tributaria real no fluxo de caixa**: contratos FNO atravessam a transicao
   CBS/IBS (2026→2033); aliquotas estaticas caducam no meio do contrato. Tabelas oficiais
   por UF/municipio alimentam ICSD/VPL/TIR com lastro.
2. **Credibilidade no banco**: memorial referencia motor oficial + hashes da portaria
   em vez de formula proprietaria.
3. **Fim do CNPJ generico**: lookup da base publica preenche razao social/municipio/
   CNAE/regime → auto-selecao Simples vs Regular + sugestao de cadeia produtiva.
   Complementa UXF-9 (gate do fallback 00000000000191).

## Decisao arquitetural a responder em TRIB-1
- Opcao A: sidecar Java (fidelidade total ao motor oficial, +1 servico p/ operar)
- Opcao B: port das tabelas /dados-abertos/aliquota-* para o engine Python (leve,
  perde "mesmo motor do Fisco", mantem lastro nas tabelas oficiais)
- Opcao C (hibrida): B agora + A quando a transicao tributaria comecar a pesar
