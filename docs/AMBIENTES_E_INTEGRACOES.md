# Ambientes e integrações: o que está ligado de verdade

Conferido em 27/12/2026 pelo comportamento público dos dois endereços e pela leitura do
código. **Nenhum valor de segredo foi aberto.** Onde só o painel do Dokploy responderia, a
tabela diz "não verificado".

## 1. Staging e produção

| Item | Produção | Staging | Consistente? |
|---|---|---|---|
| Fontes do Radar (Transferegov, programas, Portal da Transparência, Diário Oficial) | As quatro lendo | As quatro lendo | Sim |
| CONAB | Ligada, no comando de início do app | Ligada, por linha própria do `Dockerfile` da `develop` | Sim no efeito; o jeito de ligar é diferente |
| CODEVASF e PNCP | Desligadas | Desligadas | Sim |
| Consulta de CNPJ | Ligada | Ligada | Sim |
| Documentação da API (`/docs`) | Fechada | Aberta | Sim, é o desejado |
| IA paga da AWS | Desligada | Desligada | Sim |
| Banco (Supabase) | Mesmo projeto | Mesmo projeto | **Não separado** |
| Mercado Pago | Chave de produção | **A mesma chave de produção** | **Risco** |
| Ambiente do registro de paridade | `production` | **`production`** | **Errado:** o exemplo pede `staging` e `fco_core_staging` |

### Riscos que dependem do Rafael

1. **Pagamento no staging é pagamento real.** As duas telas usam a mesma chave pública de
   produção. Opção: credenciais de teste no staging. Enquanto isso, não testar pagamento lá.
2. **Dado criado no staging cai no banco da produção.** Opção: projeto ou schema separado. Pode ter custo.
3. **Registros de teste entram na paridade da produção.** Opção: trocar duas variáveis no staging,
   `PARITY_AUDIT_SCHEMA` e `PARITY_ENVIRONMENT`. Reversível, mas o schema `fco_core_staging`
   precisa existir antes.

## 2. Variáveis, só por nome

O `.env.example` lista as que alguém precisa preencher. As outras lidas pelo código têm padrão:

| Grupo | Nomes | Sem elas |
|---|---|---|
| Endereços das fontes | `OPPS_*_URL`, `BCB_SICOR_ODATA_URL`, `FNO_*_URL`, `SUDAM_*_URL`, `FINEP_*_URL`, `FAPT*_URL`, `PLANO_SAFRA_*_URL`, `SISTEMA_S_*_URL`, `BNDES_PORTAL_URL`, `CEF_FINISA_URL` | Usa o endereço oficial gravado no código |
| Limites do Diário Oficial | `DOE_TO_ATOS_MAX_EDICOES`, `_MAX_PAGINAS`, `_MAX_PDF_MB` | Usa o limite do código |
| Motor Java | `JAVA_EVALUATE_PRIMARY`, `JAVA_PARITY_GATE_PASSED`, `APP_ENV`, `ENVIRONMENT` | O Python responde; o Java só compara |
| Leitura de imagem | `TESSERACT_CMD`, `OCR_TESSERACT_LANG` | Procura o programa instalado |
| Entrega | `CI_*`, `ENTREGA_ALVOS` | Só existem no GitLab (PR #173) |
| Fontes por município | `FONTES_OFICIAIS` | Nenhuma fonte nova aparece na ficha (PR #177) |
| Gemini com cobrança | `AI_GEMINI_PAGO` | Gemini conta como gratuito e não recebe dado pessoal, documento nem áudio |

## 3. Integrações

| Integração | Estado | Se cair |
|---|---|---|
| Transferegov: transferências especiais e programas | **Em uso** | Fica a última leitura boa ou a base gravada |
| Portal da Transparência | **Em uso** | Se todas as consultas falham, a fonte marca falha (PR #156, em produção desde 27/12/2026) |
| Diário Oficial do Estado | **Em uso** | Marca falha; as outras seguem |
| Banco Central, crédito rural | **Em uso**, ao abrir a ficha | Só essa seção avisa |
| CONAB | **Em uso** | Mantém a última versão boa. Licença sem resposta |
| IBGE, municípios | **Em uso** | Usa a lista gravada |
| CNPJ (BrasilAPI) | **Em uso**, só por clique | Preenchimento manual |
| Supabase | **Em uso** | Salvar e entrar param; o Radar continua |
| Mercado Pago | **Ligado com chave real** | A cobrança falha com aviso |
| CODEVASF e PNCP | Prontas, **desligadas** | Não se aplica |
| Embrapa AgroAPI | Pronta; estado **não verificado** (exige entrar como equipe) | Usa a última leitura |
| WhatsApp e n8n | Pronta; estado **não verificado** | O aviso não sai; a tela segue |
| Google Docs | Pronta; estado **não verificado** | A exportação responde erro |
| OpenRouter (texto por IA) | Pronta; estado **não verificado** | Usa texto montado por regra |
| AWS: Bedrock, Textract, S3 | Código pronto, **desligada** | Não se aplica |
| **Gemini** | **Não ligado.** Falta a chave; a proteção de dados está em produção, e o passo a passo, em `docs/GEMINI.md`. As melhorias "F01 a F14" vieram de uma análise feita com o Gemini, não de uma ligação com ele | Não se aplica |
| SIDRA, ANEEL e Compras.gov em custos | Leitores escritos que **ninguém chama**: as telas usam valores gravados | Não se aplica |
| IBAMA, INCRA, FUNAI, ICMBio e Receita, por município | Lidas; PRs #178 a #181 e #185 em rascunho, **desligadas** | Não se aplica |
| ANA | Sem leitura: o serviço da ANA não entrega os dados (PR #182) | Não se aplica |
| BNDES, por município | Leitor pronto, faltam os números (PR #184) | Não se aplica |
| Siconfi, CAPAG, MapBiomas, INPE e outras da matriz | Só pesquisa | Não se aplica |

## 4. Pontos a corrigir no código

- Webhook do Mercado Pago: sem `MERCADOPAGO_WEBHOOK_SECRET`, aceita o aviso sem conferir a
  assinatura. O estado do pagamento é sempre relido na origem, então o aviso falso não aprova
  nada, mas o segredo deve existir. Presença **não verificada**.
