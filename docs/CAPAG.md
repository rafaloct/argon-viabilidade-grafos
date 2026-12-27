# CAPAG: nota das contas da prefeitura

| | |
|---|---|
| Fonte | Tesouro Nacional, conjunto [CAPAG Municípios](https://www.tesourotransparente.gov.br/ckan/dataset/capag-municipios) |
| Licença | ODbL, declarada no próprio conjunto. O recorte em `src/tesouro_data/capag_to.json` continua sob ODbL |
| Posição gravada | 01/09/2026, contas de 2025 |
| Cobertura | 139 de 139 municípios do Tocantins |
| Liga com | `CAPAG_ATIVA=true` (vazio por padrão) |
| Rota | `GET /territorial/capag`; desligada, responde `{"ativa": false}` |

## Como atualizar

O Tesouro publica a cada quadrimestre uma planilha do país inteiro, de 24 MB. O
servidor não baixa nada: alguém roda, a cada publicação,

```bash
python3 scripts/extract_capag.py
```

O script pega a posição mais nova pelo CKAN oficial e para se não vierem os 139
municípios. Depois de 150 dias da posição gravada, a ficha avisa que já pode haver
uma mais nova.

## O que a nota diz

Regras da [Portaria Normativa MF nº 1.583/2023](https://www.in.gov.br/en/web/dou/-/portaria-normativa-mf-n-1.583-de-13-de-dezembro-de-2023-530597625),
com a alteração da [nº 1.764/2024](https://www.in.gov.br/en/web/dou/-/portaria-normativa-mf-n-1.764-de-6-de-novembro-de-2024-594603758).

- A+, A, B+ e B cumprem o requisito de CAPAG para a garantia da União (art. 14).
- O "+" exige Aicf no ranking de qualidade das informações (art. 4º, § 2º).
- Dicf ou Eicf tira a elegibilidade de quem está fora do Programa de
  Acompanhamento e Transparência Fiscal (art. 4º, § 3º; Dicf desde 01/01/2026).
- "n.d.": indicador que o Tesouro não calculou. "n.e.": na planilha, só aparece
  com Eicf. A documentação do conjunto não define "n.e.".

**Divergência entre as fontes.** A planilha dá A ou B a cinco municípios com Dicf,
entre eles Gurupi (A). Pela portaria, a nota nem seria calculada se estiverem fora
do programa. Mostramos a nota da planilha e, junto, o impedimento.

## Limites

- É prévia. A nota definitiva só sai no pedido de crédito com garantia da União.
- Fala da prefeitura, não da empresa nem do projeto. Não entra em conta do motor.
- A planilha usa o que a prefeitura declarou no Siconfi. Não lemos o Siconfi direto.
- As faixas de cada indicador estão como imagem na portaria e não foram transcritas.
