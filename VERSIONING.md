# Versões e publicação

**Regra:** o que o Rafael aprova, com o CI verde no commit exato, entra na `main` e vai para
produção; a tag marca depois o que já está no ar e provado.

## Do pedido à produção
1. Um PR por mudança, pequeno, com o CI verde no commit que será mesclado.
2. A mudança passa pelo staging (`develop`) quando mexe em tela, dado ou banco.
3. O Rafael aprova o merge na `main`. Agente propõe, não aprova.
4. O merge publica. Quem mesclou confere o commit em `/health` e prova a mudança no ar.
5. Deu errado: reverte por PR. A volta também passa pela `main`.

Como a entrega funciona por dentro: `docs/ENTREGA_CI_CD.md`.

## Versão, tag e release
- O número segue o [SemVer](https://semver.org/lang/pt-BR/) e fica em `src/__init__.py`, o mesmo que `/health` mostra.
- **MAJOR:** muda contrato, ou torna resultados antigos não comparáveis. **MINOR:** função nova. **PATCH:** correção.
- Nem todo merge vira versão. A tag `vX.Y.Z` marca um conjunto que vale guardar, sempre num
  commit da `main` que já está em produção. Tag publicada não é movida nem apagada.
- As notas da release saem dos PRs, agrupadas por `.github/release.yml`.

**Situação em 28/12/2026:** existem as tags `v0.1.0` e `v0.1.1`, de 25/12/2026. O servidor se declara
1.29.0, número que nunca teve tag. A próxima tag deve seguir o número do servidor, para não haver duas contagens.

## Milestones
As fases M1 a M4 estão nas issues #110 a #129. Servem para ordenar o trabalho interno: não são
promessa de prazo, preço ou entrega a cliente. Datas e oferta comercial são decisão do Rafael e
não ficam neste arquivo.

## Registro na UFT e no INPI
Quando houver versão a registrar, vale `docs/PROTOCOLO-RELEASE-INPI.md`.
