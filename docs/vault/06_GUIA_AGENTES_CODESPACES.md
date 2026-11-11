# 06. Guia Operacional para Agentes Autônomos no GitHub Codespaces

Este documento é o contrato de operação para agentes de Inteligência Artificial autônomos (**Claude Code, Gemini CLI, SWE-bench, Devin, GitHub Copilot**) e desenvolvedores que operam dentro do ambiente **GitHub Codespaces** no repositório `argon-viabilidade-grafos`.

---

## 1. Protocolo de Inicialização de Turno Zero (Turn 0 Protocol)

Ao iniciar uma nova sessão ou assumir o controle do repositório, o agente deve seguir estritamente o seguinte roteiro antes de escrever qualquer linha de código:

```mermaid
sequenceDiagram
    autonumber
    actor Agente as Agente de IA / Dev
    participant Vault as docs/vault & AGENTS.md
    participant State as CONTEXT_STATE.json
    participant Engine as src/engine.py
    participant Tests as pytest & CI

    Agente->>Vault: 1. Ler AGENTS.md e docs/vault/INDEX_VAULT.md
    Agente->>State: 2. Ler CONTEXT_STATE.json (marcos concluídos e pendências)
    Agente->>Engine: 3. Executar python -m src.cli --self-test
    Agente->>Tests: 4. Executar pytest -q (verificar 84/84 testes verdes)
    Note over Agente: Contexto carregado com Zero-Loss! Pronto para atuar.
```

### Comandos de Verificação Imediata
```bash
# 1. Verificar regressão numérica estrita (Legado vs DAG Corrigido)
python -m src.cli --self-test

# 2. Executar suíte de testes unitários e de integração
pytest -q

# 3. Iniciar servidor local de desenvolvimento (opcional)
uvicorn src.api:app --reload --port 8000
```

---

## 2. Invariantes de Código e Limites Arquiteturais

Os agentes devem respeitar as fronteiras modulares do projeto:

### 1. `src/engine.py` (Motor do Grafo Financeiro)
- **Regra Absoluta:** O cálculo deve garantir que $\text{Total de Usos} \equiv \text{Total de Fontes}$.
- **Modo Legado Intacto:** A flag `corrigir_bugs_planilha_legada=False` deve reproduzir os números da planilha `.xls` até o último centavo. Nunca altere a lógica legada, pois ela é o benchmark de regressão matemática.
- **Topologia Acíclica:** Nenhuma aresta circular pode ser criada. Todas as dependências devem respeitar a ordenação topológica $u \to v$.

### 2. `src/legal.py` (Enquadramento Jurídico)
- Não insira alíquotas estáticas sem referenciar a norma legal correspondente (ex: LC 123/2006, Lei 7.827/1989, Circular BNDES nº 11/2020).
- Novos fundos ou linhas devem incluir regras de:
  - Teto de financiamento de investimento fixo (%).
  - Teto de capital de giro associado (%).
  - Prazos de carência e amortização.

### 3. `src/enrich.py` (Resolução Cadastral Externa)
- Todas as chamadas para a BrasilAPI (`/api/cnpj/v1/{cnpj}`) devem conter tratamento robusto de timeout e fallback limpo caso a API pública esteja instável.

### 4. `src/notify.py` (Mensageria e WhatsApp)
- Webhooks do n8n disparam assincronamente. O nó n8n deve operar em `responseMode: "onReceived"` para não bloquear as rotas FastAPI.

---

## 3. Protocolo Human-in-the-Loop Mínimo

Uma das diretrizes fundamentais da plataforma é **respeitar a atenção do usuário**:

1. **Nunca pergunte o óbvio:** Não pergunte alíquotas de ICMS, se Tocantins usa FNO ou FCO, fórmulas de VPL ou regras de porte. O motor já resolve tudo isso.
2. **Uso de `detect_missing_human_inputs(inputs)`:**
   - O agente só deve formular perguntas se o motor algorítmico apontar que faltam dados de intenção do negócio (ex: "Qual é o valor previsto para as máquinas e equipamentos?").
   - As perguntas devem ser enviadas consolidadas em um único bloco claro e amigável.

---

## 4. Estratégia de Branches e CI/CD

O repositório é integrado ao Dokploy com deploy contínuo em contêineres Docker:

```
[Feature Branch / dev] ──(PR)──> [develop] ──(Auto-Deploy)──> Staging (staging-dto.ipexdesenvolvimento.cloud)
                                     │
                                    (PR)
                                     ▼
                                  [main]    ──(Auto-Deploy)──> Produção (desenvolveto.ipexdesenvolvimento.cloud)
```

- Cada alteração aceita em `develop` ou `main` roda automaticamente a suíte de testes no GitHub Actions (`.github/workflows/agentic-ci.yml`).
- Atualize sempre o arquivo `CONTEXT_STATE.json` ao finalizar um novo marco para garantir que o próximo agente identifique o estado exato da aplicação.

