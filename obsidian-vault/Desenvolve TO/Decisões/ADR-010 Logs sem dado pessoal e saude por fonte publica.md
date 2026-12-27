# ADR-010 — Logs sem dado pessoal e saúde por fonte pública

- **Data**: 2026-12-27
- **Status**: Proposto (vale quando o PR for mesclado)
- **Referências**: `docs/OBSERVABILIDADE_FONTES.md` · `src/log_seguro.py` · `src/fontes_saude.py` · ADR-008

## Contexto

O registro de acesso gravava telefone que vinha no endereço, e mensagens do sistema gravavam IP. As fontes
públicas guardam cópia e continuam no ar quando a origem falha, mas ninguém via qual estava vencida.

## Decisão

1. Limpar todo registro num ponto só, na criação do registro, e não em cada mensagem.
2. Se a limpeza falhar, reter a mensagem.
3. Manter o IP apenas no registro de acesso, por causa do art. 15 da Lei 12.965/2014.
4. Mostrar a situação por fonte numa rota desligada por padrão, que nunca consulta a origem.
5. Não contratar serviço de monitoramento agora: a rota responde 503 quando pedido, e qualquer monitor serve.

## Consequências

- Fonte nova que use `CopiaLocal` já nasce monitorada.
- Uma mensagem útil pode sair com trecho apagado por engano. Preferimos isso ao contrário.
- Pendente: confirmar por quanto tempo o servidor guarda os registros de acesso.

## Alternativas recusadas

- Corrigir mensagem por mensagem: a próxima mensagem nova repetiria o erro.
- Serviço pago de observabilidade: gasto e envio de dados a terceiro, sem necessidade hoje.
