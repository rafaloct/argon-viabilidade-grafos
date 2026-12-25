# Pacote preparatório — registro de software UFT / INPI

**Não submeter sem gate expresso de Rafael.** Nada aqui afirma
protocolo, registro, DOI ou ISBN existentes.

## Identificação
- Título: Desenvolve TO — Viabilidade de Crédito Rural (FNO)
- Idealizador/autor: Rafael Luciano da Silva
- Titularidade: TrioVia / Rafael [CONFIRMAR com Rafael e sócios]
- Linguagem: Dart/Flutter (migração); versão anterior SPA JavaScript
- Data de criação/primeira publicação: [CONFIRMAR evidência]
- Versão deste pacote: 0.1.0+1, tag e hash do commit na release

## Resumo funcional
Trilha guiada de viabilidade de crédito rural FNO/BASA: premissas do
produtor, parcela Price com carência, ICSD, VPL, TIR, Monte Carlo
determinístico (300 simulações) e memorial canônico com SHA-256.
Apoio à análise; não promete aprovação de crédito.

## Evidências que o método GitHub+GitLab CI já produz
- Histórico Git com autoria e datas (fonte GitHub privado).
- Builds reproduzíveis no GitLab CI tailnet, Flutter 3.50.4 pinado,
  artefatos web/AAB com expiração e pipeline citada por commit.
- Testes automatizados da regra financeira (`test/fno_test.dart`).
- Releases SemVer tagueadas + CHANGELOG; hash SHA-256 do memorial e,
  na submissão, hash do arquivo de código-fonte depositado.
- Telas reais da demo sintética e manual em `docs/` [completar prints].

## Checklist antes de submeter
- [ ] Titularidade e cessão de direitos definidas por escrito
- [ ] Autores/coautores e percentuais [CONFIRMAR]
- [ ] Manual do usuário e descrição técnica final
- [ ] Código-fonte da versão depositada congelado por tag + hash
- [ ] Canal UFT (NIT/INOVATO) e/ou INPI e-Software escolhidos por Rafael
- [ ] Taxas e pagamento aprovados (gate de gasto)
