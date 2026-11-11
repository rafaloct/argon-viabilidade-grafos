---
name: Demanda / Milestone Agentic (Desenvolve TO)
about: Template padronizado para atribuição de tarefas a agentes autônomos no Codespaces
title: '[MILESTONE] '
labels: 'agentic, milestone, tocantins-2045'
assignees: ''
---

## 📌 Identificação da Demanda
- **Milestone ID:** (ex: `M12_CYTOSCAPE_DAG_VISUALIZER`)
- **Vetor Tocantins 2045 Relacionado:** (ex: `TO2045_DIVERSIFICACAO_SOFISTICACAO`)
- **Agente Responsável / Role:** (ex: `Frontend Agent`, `Financial Modeler Agent`, `Legal Compliance Agent`)

---

## 📚 Fundamentação Teórica, Acadêmica e Legal
*Cite as leis federais/estaduais, resoluções CMN, manuais bancários ou papers acadêmicos que sustentam esta demanda:*
- [ ] Base Legal / Normativa: (ex: Lei nº 7.827/1989, Programação FNO 2026, LC nº 123/2006)
- [ ] Referência Teórica / Matemática: (ex: Cormen et al. - Teoria dos Grafos; Gitman - Sensibilidade)
- [ ] Documento do Vault Relacionado: `docs/vault/0X_...md`

---

## 🎯 Escopo de Código e Arquivos Alvo
*Liste exatamente os arquivos que o agente deve criar ou modificar:*
- `src/...`
- `tests/...`
- `docs/vault/...`

---

## ✅ Critérios de Aceite Automatizados (Definition of Done)
*O que o agente deve comprovar antes de abrir o Pull Request:*
- [ ] `pytest -q` executado e 100% verde (sem regressão).
- [ ] `python -m src.cli --self-test` executado mantendo a paridade legada da planilha intacta.
- [ ] Invariante $\text{Total de Usos} \equiv \text{Total de Fontes}$ estritamente preservada.
- [ ] Endpoint da API respondendo status `200 OK` documentado no Swagger (`/docs`).
- [ ] `CONTEXT_STATE.json` atualizado com o marco concluído.
