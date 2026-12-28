# Protocolo de congelamento de release para registro UFT/INPI

Procedimento interno para congelar a versão que será depositada. Nada aqui protocola pedido.

As normas citadas abaixo ainda não foram conferidas por quem responde pelo registro: [confirmar]
com a UFT antes de usar. São elas a Lei 9.609/1998, a Lei 10.973/2004, a IN INPI/PR 099/2019 e a
Resolução UFT 72/2022.

## Pré-condições (decisão humana, nunca do agente)
- [ ] Autores com vínculo UFT definidos, percentuais somando ≤30% aos
      inventores (Lei 10.973/2004, art. 13; Resolução UFT 72/2022).
- [ ] Titular pretendido definido e conflito licença MIT × titularidade
      resolvido com a Procuradoria.
- [ ] Código-fonte **finalizado** na versão a depositar (exigência UFT).

## Congelamento
1. Fechar o milestone/escopo da versão; testes verdes; Golden Master intacto.
2. Atualizar `CHANGELOG.md` com a versão e a data.
3. Merge aprovado por Rafael na `main`.
4. Com o commit em produção e provado, criar a tag e a release:
   `gh release create vX.Y.Z --target <commit> --title "Desenvolve TO vX.Y.Z" --generate-notes`
5. Gerar o manifesto de hashes do fonte **da tag** (não da working tree):
   ```bash
   mkdir -p /tmp/dto-vX.Y.Z
   git archive vX.Y.Z | tar -x -C /tmp/dto-vX.Y.Z
   cd /tmp/dto-vX.Y.Z && find . -type f ! -name MANIFESTO-SHA256.txt -print0 | sort -z | xargs -0 sha256sum > MANIFESTO-SHA256.txt
   sha256sum MANIFESTO-SHA256.txt   # hash-mestre para o dossiê
   ```
6. Conferir: nenhum segredo/chave no fonte da tag; dependências versionadas
   (lockfiles); obras de terceiros e licenças listadas.
7. Registrar no dossiê: tag, commit, data, hash-mestre do manifesto.
   No INPI vai o resumo hash dos trechos sigilosos (IN 099/2019); o fonte
   completo fica sob guarda do titular/UFT.

## Depois do depósito
- A tag depositada é **imutável**: nunca mover, apagar ou reescrever.
- Correções e evoluções saem em nova versão, com
  novo manifesto se houver novo depósito/averbação.
- O desenvolvimento continua sem tocar na versão congelada.
