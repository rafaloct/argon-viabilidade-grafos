# Protocolo de congelamento de release para registro UFT/INPI

Base: Lei nº 9.609/98 e IN INPI/PR nº 099/2019; processo analisado pela
Procuradoria Federal da UFT (comunicado + POC simplificada + vínculos dos
autores). Nada aqui protocola pedido — é o procedimento interno de
congelamento da versão que será depositada.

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
4. Criar tag SemVer e release:
   `gh release create vX.Y.Z --target main --title "Argon Viabilidade vX.Y.Z" --generate-notes`
5. Gerar o manifesto de hashes do fonte **da tag** (não da working tree):
   ```bash
   git archive vX.Y.Z | tar -x -C /tmp/argon-vX.Y.Z
   cd /tmp/argon-vX.Y.Z && find . -type f | sort | xargs sha256sum > MANIFESTO-SHA256.txt
   sha256sum MANIFESTO-SHA256.txt   # hash-mestre para o dossiê
   ```
6. Conferir: nenhum segredo/chave no fonte da tag; dependências versionadas
   (lockfiles); obras de terceiros e licenças listadas.
7. Registrar no dossiê: tag, commit, data, hash-mestre do manifesto.
   No INPI vai o resumo hash dos trechos sigilosos (IN 099/2019); o fonte
   completo fica sob guarda do titular/UFT.

## Depois do depósito
- A tag depositada é **imutável**: nunca mover, apagar ou reescrever.
- Correções e evoluções saem em nova versão (`vX.Y.Z+1` em diante), com
  novo manifesto se houver novo depósito/averbação.
- Desenvolvimento agêntico continua nos milestones M1–M4 sem tocar na
  versão congelada.
