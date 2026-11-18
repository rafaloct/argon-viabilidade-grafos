# Auditoria UX Producao — Desenvolve TO (2026-11-18)

Fonte: inspecao manual de https://desenvolveto.ipexdesenvolvimento.cloud (home, Modo Tecnico com Duty Charque, /manual, /docs) + proposta de design ergonomico (hero answer-first, uma tarefa por tela).

## O que funciona
- Identidade Trilha do Produtor (paleta Jalapao/Capim Dourado, serif+sans)
- Microcopy "Por que perguntamos:" + resumo dinamico por municipio (Palmas: vocacao + teto FNO)
- Validacao clara de campo obrigatorio

## Bugs criticos
1. Abas vazias no Modo Tecnico: `Painel da Planilha (14 Abas K-Dense)` e `Grafo DAG (Cytoscape)` — cabecalho/filtros renderizam, canvas em branco
2. Link quebrado: Manual -> `/vault/INDEX_VAULT.md` retorna JSON `{"detail":"Not Found"}`
3. `/manual` exibe `---` literais acima dos `<hr>`
4. Dev exposto: botoes Swagger/ReDoc/Health na barra sem auth; `/docs` publico com rotas operacionais

## Atritos UX
- Overflow horizontal na barra de abas (corta rotulo `e-FNO Di...`) em desktop
- Primeira dobra pesada: assistente IA empurra formulario; 2 links concorrentes p/ mesmo destino
- Jargao interno exposto: "Engenharia reversa e reestruturacao algoritmica", "14 Abas K-Dense", "Grafo DAG (Cytoscape)"
- Placeholders truncados ("Ex.: Queijaria Capim Dourado — Associação de M...", "Buscar nó (ex: rob, vpl, pef, obra")
- Versoes conflitantes: `v1.9.0` (barra home), `1.27` (manual), `1.29.0` (API)

## Proposta de design (sintese)
- Diretriz: uma tarefa principal por tela; identidade regional preservada
- Assistente IA -> acionador discreto ("Prefere contar por audio ou texto?") abrindo gaveta sob demanda
- Dois perfis = niveis progressivos do mesmo sistema visual (nao dois produtos)
- Nomenclatura Modo Analista: Simulador, Demonstrativos, Dependencias, Sensibilidade, Risco
- Ergonomia: contraste >=7:1, medida 62-65ch, inputs/botoes >=48px, rotulos fixos acima dos campos, sem overflow horizontal
- 3 ondas: (1) higiene sem risco (link quebrado, `---`, abas vazias, botoes dev) (2) ergonomia da dobra (IA discreta, link duplicado, placeholders, versao unica) (3) unificacao Modo Analista + mobile 375px

## Fora de escopo da inspecao
Etapas 2-4 do formulario, botoes IA (Analisar relato / Falar), abas Sensibilidade/Monte Carlo/e-FNO, viewport mobile.
