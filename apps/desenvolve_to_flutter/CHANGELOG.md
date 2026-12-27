# Changelog — Desenvolve TO

## Não lançado
- Preço pago ao produtor, custo de produção e safra da CONAB na ficha do município e, no simulador, como referência opcional: mostra praça, mês e unidade, só entra no campo quando a pessoa aceita e pode ser desfeito. A tela avisa que é uso interno e que falta a resposta da CONAB sobre a licença. Desligado até decisão.
- Vocação de município só com fonte oficial, ano e valor; 23 municípios ficam “sem registro na base”. Dado ausente não aparece mais como zero ou código inventado.
- Mapa mostra o Tocantins inteiro, também no celular; municípios em tabela com painel lateral; resumo de município ou oportunidade em 1 folha.
- Tela da equipe no celular: tabelas viram blocos em vez de rolar para o lado; do autor volta-se à ficha; o endereço guarda aba e município.
- Novo visual: fundo de areia, abertura em verde de vereda, azul de rio no mapa e dourado só em fio. Indicadores em faixa com números alinhados, análises em uma linha de abas, um só botão “Voltar para …”, foco do teclado visível e contraste medido por teste. Nenhum cálculo ou dado mudou.
- Mapa: autores das emendas aparecem com foto oficial ou iniciais, em grupos que se abrem, com lista ordenável dos mesmos dados.
- Municípios em linhas, no lugar dos cartões; opções compridas quebram linha em vez de cortar o texto.
- Tela da equipe: fotos que faltavam no cartão, na ficha e no mapa; tabela de municípios com painel lateral; abas em uma linha; impressão do Radar.
- Radar: programas do Transferegov que recebem propostas do Tocantins, com o dia final oficial; os prazos mais próximos aparecem primeiro.
- Radar: o endereço guarda a tela e pode ser compartilhado; busca única por município, programa, órgão e autor; ficha do município com trilha; prazos em 7, 30 e 60 dias; salvos só no aparelho; metodologia e limites.
- Radar: mapa de investimento por município (valor ou quantidade de emendas) com lista ordenável, e autoria da emenda com foto oficial da Câmara ou iniciais.
- Radar de Oportunidades começa pela conclusão: três números com definição e data-base, três passos, cartões com quem pode, valor, prazo e fonte, siglas traduzidas e lista de municípios com a mesma informação do mapa. O filtro de região passa a valer também para as oportunidades.
- Radar de oportunidades mais claro: situação, valor, prazo e lugar vêm antes do texto; programas, emendas e Diário Oficial ficam em grupos separados.
- Todas as análises da interface anterior (resultado, demonstrativos, sensibilidade, risco, "E se…?", avaliação do banco, dependências, planilha, e-FNO, documentos e municípios) agora calculam no motor do servidor, com os mesmos números do `/legado`; antes a tela usava uma conta local simplificada.
- Sensibilidade e Monte Carlo respondem em segundos: a busca das raízes da TIR foi vetorizada, sem mudar resultado.
- Tela inicial com a identidade da interface anterior (Capim Dourado /
  Jalapão): barra do governo, trançado, tipografia, passos e cartões.
- "Acesso da equipe" abre direto no login.
- Exportação do memorial de viabilidade em JSON estruturado e CSV
  ano a ano, determinística e testada, com o mesmo SHA-256 do memorial.
- Estado/retomada atualizado: PR #131 mesclado, release v0.1.0, repo
  errado arquivado e alerta de autodeploy da main.

## 0.1.0+1 — 2026-12-25
- Scaffold Flutter (web + Android `org.triovia.desenvolveto`) da migração.
- Motor FNO puro e testado: parcela Price com carência, ICSD, VPL, TIR,
  Monte Carlo determinístico 300 sims, memorial canônico + SHA-256.
- Trilha guiada mínima: premissas → indicadores → memorial com hash,
  exemplo sintético rotulado.
- CI GitLab tailnet: verify, build-web, build-aab-debug (Flutter 3.50.4).
- Docs de estado/retomada e pacote preparatório de registro UFT/INPI.
