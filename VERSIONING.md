# Versionamento e releases — Argon Viabilidade

## Regra central
Versão que não tem **tag + release no GitHub** não existe oficialmente.
Declarar "v1.29.0 em produção" só em texto (README/docs) não é versão:
em 19/12/2026 o repositório tinha **0 tags e 0 releases**. Este protocolo
corrige isso e impede recaída.

## SemVer
`vMAJOR.MINOR.PATCH` (ex.: `v1.29.0`), tag anotada a partir da `main`.

- **MAJOR**: quebra de contrato (API, schema, formato de dossiê/relatório,
  mudança de regra que invalida comparabilidade de resultados antigos).
- **MINOR**: funcionalidade nova compatível (novo fundo, novo relatório,
  novo endpoint).
- **PATCH**: correção sem mudança de comportamento contratado.
- Pré-release de congelamento para registro: `vX.Y.Z-rc.N`.

## Protocolo de release (quem faz o quê)
1. **Agente** prepara: PR com `CHANGELOG.md` atualizado (seção da versão,
   data, Added/Changed/Fixed/Security), testes verdes, Golden Master
   VPL/TIR intacto quando aplicável.
2. **Rafael (mantenedor)** aprova o merge. IA propõe, humano aprova;
   nenhum deploy/publicação sem aprovação dele.
3. **Merge na `main`** → criar tag e release:
   ```bash
   gh release create vX.Y.Z --target main --title "Argon Viabilidade vX.Y.Z" \
     --notes-file <notas>   # ou --generate-notes a partir dos PRs
   ```
   As notas automáticas seguem `.github/release.yml` (categorias por label).
4. **Deploy** só a partir de tag; registrar no CHANGELOG qual tag está em
   produção e desde quando. Rollback = redeploy da tag anterior.

## Milestones e issues
- Milestones **nativos** M1–M4 (não épicos soltos): M1 Fechar a fortaleza
  (31/01/2027), M2 Retenção (15/03/2027), M3 Monetização (30/04/2027),
  M4 Maturação vendável (30/06/2027).
- Toda issue de desenvolvimento agêntico nasce associada a um milestone,
  com label de fase (`seguranca`, `retencao`, `monetizacao`, `maturacao`)
  + `agentico`, critério de aceite e ordem dentro do milestone.
- Project board: "Argon — Produto Vendável TrioVia"
  (Backlog → Todo → In progress → In review → Done).
- Configuração reproduzível: `bash scripts/configurar-github.sh`
  (idempotente; cria milestones/labels/project e associa #110–#129).

## Congelamento para registro UFT/INPI
Ver `docs/PROTOCOLO-RELEASE-INPI.md`. Resumo: código finalizado, tag
`vX.Y.Z` (ou `-rc.N` durante a análise), manifesto SHA-256 do fonte da tag,
segredos fora do fonte, e o hash registrado no dossiê. Depois do depósito,
mudança no fonte depositado exige nova versão — nunca reescrever a tag.
