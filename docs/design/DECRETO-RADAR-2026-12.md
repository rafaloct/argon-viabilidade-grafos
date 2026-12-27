# Radar no uso diário: sete regras e o que foi decidido

Regras definidas pelo Rafael em 27/12/2026. Fotos de antes e depois em
[docs/evidence/decreto-radar](../evidence/decreto-radar).

| Regra | Como ficou | Teste |
|---|---|---|
| 1. Uma verdade, com escopo e data | Uma conta só (`recorte.dart`) alimenta lista, mapa, título, contagens e folha. Todo título traz "N de T registros da base, lidos em dia e hora" | Todas as combinações de lista, quem e valor batem entre si |
| 2. Manchete é o filtro | O título é escrito a partir dos filtros. "Compartilhar" copia título, escopo e link | Título de cada filtro; conteúdo copiado |
| 3. Filtros sempre à vista | Quem, prazo, valor e situação ficam presos no topo do painel, com "Limpar filtros" | Rolagem em 360 e 1280 |
| 4. Mapa subordinado à pergunta | O mapa abre na camada "Da pergunta". Rosto só de autor de emenda que está na lista | Sem emenda na lista, nenhum rosto |
| 5. Resumo de 1 folha | O app entrega os números prontos e a página só desenha. Encolhe até 8 pt; se ainda não couber, corta linhas e diz quantas ficaram de fora | Conta as páginas do PDF com 1, 9 e 40 linhas |
| 6. Impedida vira pauta | Motivo da fonte, próxima ação, responsável e prazo. Sem dono, aparece "a definir" | Ação por motivo; gravação |
| 7. Títulos salvos | O recorte nomeado volta com filtro e título | Salvar, sair, voltar e apagar |

## Decisões

- **Quem pode** sai do texto da fonte, por palavras. Quando ela não diz, o filtro mostra
  "Fonte não diz"; não supomos.
- **Prazo** conta a partir do dia da leitura. "Exercício 2026" não vira data: fica em "Sem dia final".
- **Próxima ação** é sugestão nossa, a partir do motivo da fonte, e a folha avisa isso.
- **Linhas e programas não têm soma:** o valor é o tamanho do programa, às vezes do país todo.
- **Autores:** entram só emendas com autor e um município, por isso o escopo é menor que a base.
- **Hora de cada fonte** passou a ser a de Brasília. Antes, saía três horas à frente do topo da tela.

## Limites

- Responsável, prazo e títulos ficam **só no aparelho** de quem escreveu. Para a equipe ver a
  mesma pauta é preciso guardar no servidor, com acesso e regra de privacidade: depende do Rafael.
- O link compartilhado leva o filtro, não a pauta nem os títulos salvos.
- Os testes da folha usam um navegador. O CI ainda não tem um, então lá eles aparecem como
  "pulados"; aqui foram executados.
