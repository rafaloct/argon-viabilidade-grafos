# Fotos oficiais: origem, privacidade e metadados

Conferido em 27/12/2026. Leitura técnica, não parecer jurídico.

## Resultado da auditoria

| Ponto | Situação |
|---|---|
| Fotos publicadas | 14, todas da Câmara dos Deputados |
| EXIF, GPS, XMP, IPTC, comentário, miniatura | **Nenhum encontrado nas 14.** Não foi preciso alterar arquivo |
| Origem | Página, endereço do arquivo, data e código de conferência em [fotos-oficiais.json](fotos-oficiais.json) |
| Autor | A Câmara não informa o fotógrafo. O crédito é “Foto: Arquivo/Câmara dos Deputados” |
| Sem foto, ou arquivo com erro | Aparecem as iniciais, no app e na tela da equipe |
| Reconhecimento facial | Não existe. A foto entra só quando o nome da base é igual ao do cadastro da Câmara |
| Envio a terceiros | O arquivo sai do nosso servidor; a tela não chama a Câmara |

## Licença

Os [termos gerais do Portal da Câmara](https://www2.camara.leg.br/termo-de-uso-e-politica-de-privacidade/termos-gerais),
item 2, dizem que as informações publicadas “são de domínio público, gratuitas e podem ser reproduzidas
desde que citada a fonte”. A [página de termo de uso](https://www2.camara.leg.br/termo-de-uso-e-politica-de-privacidade)
cita imagens de forma expressa.

Isso libera a reprodução. Não autoriza sugerir apoio do parlamentar ao projeto.

## Privacidade

Foto identifica uma pessoa, mesmo pública. Por isso:

- finalidade única: mostrar o autor de uma emenda publicada;
- só a foto oficial do mandato, sem busca em rede social ou imprensa;
- nada de comparar rosto, estimar idade, emoção ou qualquer característica;
- a pedido, a foto sai e ficam as iniciais: basta apagar o arquivo e o registro.

A foto do Senado não entra: falta decisão sobre a fonte e os termos.

## Como incluir uma foto

1. Baixe a foto à mão, na página oficial da Câmara.
2. Rode:

```bash
python scripts/preparar_foto_oficial.py nova.jpg --id 123 --nome "Nome no cadastro" --data 2026-12-27
```

O script tira os metadados sem recomprimir a imagem e grava a origem. Foto que depende do EXIF para ficar
em pé é recusada. Sem argumento, ele só confere todas. O CI faz a mesma conferência e reprova foto com
metadado, sem registro ou trocada.

## Fora deste trabalho, para decidir

As fotos e documentos que a equipe anexa a um processo são guardados como chegaram, e a leitura por IA
recebe a imagem original. Se vier de celular, ela pode levar local e aparelho no EXIF. O original serve de
prova, então não deve ser alterado; a cópia enviada à IA poderia ir sem metadados, com a mesma função
(`src/foto_metadados.py`).
