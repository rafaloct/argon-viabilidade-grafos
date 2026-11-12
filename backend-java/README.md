# FCO Viabilidade Core — Backend Java (Desenvolve TO / Tocantins 2045)

**Autor / Mantenedor:** Rafael Luciano da Silva
**Stack:** Java 21 · Spring Boot 3.3 · Maven 3.9 · PostgreSQL 16 (Flyway) · H2 (dev/test)
**Pacote raiz:** `br.gov.to.desenvolve.fco`

Core determinístico da plataforma Desenvolve TO: executa em `BigDecimal`/`MathContext.DECIMAL128`
os Módulos 1–9 da carta consulta FCO/FNO com paridade *centavo a centavo* ao Golden Master da
planilha legada (projeto de referência: Duty Charque, Palmas/TO). O Python
(`src/engine.py` e `python-analytics-worker/`) é o **sidecar analítico** — fonte da verdade para
os blocos estendidos do resultado (`cronograma_mensal_divida`, `capital_giro_detalhado`,
`solvencia_bancaria`, `indicadores_viabilidade` com TIR/payback, `analise_estresse`,
`trilha_auditoria` etc.) e para TIR via Newton–Raphson, importação .xls e exportação de dossiê.

## Como rodar

```bash
# Pré-requisito: JDK 21 + Maven 3.9 (mvnw não versionado)
cd backend-java

# Compilar
mvn -q -DskipTests compile

# Testes (Golden Master + web layer; H2, sem rede/Postgres)
mvn -q test

# Subir a API em dev (H2 em memória, Flyway off, console /h2-console)
mvn spring-boot:run -Dspring-boot.run.profiles=dev

# Produção/compose: PostgreSQL + Flyway schema fco_core
docker compose up backend-java   # a partir da raiz do repo
```

A API sobe em `http://localhost:8080` (portal HTML na raiz, Swagger em `/swagger-ui.html`).

## Configuração

| Variável | Default | Uso |
| :--- | :--- | :--- |
| `SPRING_DATASOURCE_URL` | `jdbc:postgresql://localhost:5432/fco_db` | Postgres prod (schema `fco_core`, Flyway `V1__init_fco_schema.sql`) |
| `SPRING_DATASOURCE_USERNAME` / `..._PASSWORD` | `fco_user` / `fco_pass` | Credenciais |
| `PYTHON_ANALYTICS_URL` | `http://localhost:8001` | Base URL do `PythonAnalyticsClient` |

## Rotas

| Método | Rota | Descrição |
| :--- | :--- | :--- |
| POST | `/api/v1/projects` | Cria projeto (status `DRAFT`) |
| GET | `/api/v1/projects` , `/{id}` | Lista / consulta projeto |
| POST | `/api/v1/projects/{id}/evaluate` | Calcula os 9 módulos e grava snapshot JSONB imutável |
| POST | `/api/v1/projects/{id}/transition` | Máquina de estados DRAFT→VALIDATED→…→APPROVED/REJECTED |
| POST | `/api/v1/projects/calculate-direct` | Cálculo in-memory (sem persistência) |
| GET | `/api/v1/presets/to` | **Passthrough** → `GET /presets/to` da API Python (presets territoriais) |
| GET | `/api/v1/precos/to` | **Passthrough** → `GET /precos/to` da API Python (preços de referência) |

> **Passthroughs:** respondem `502 Bad Gateway` (corpo `{"error":"bad_gateway", ...}`) quando o
> upstream Python não expõe a rota ou está inalcançável. `/presets/to` já existe em `src/api.py`;
> `/precos/to` fica pronto no Java agora e passa a responder 200 quando o Python publicar a rota.
> Garanta que `PYTHON_ANALYTICS_URL` aponte para um serviço Python que exponha essas rotas
> (o `python-analytics-worker` :8001 hoje só serve `/internal/v1/*`).

## Testes

- `DutyCharqueGoldenMasterTest` — paridade centavo a centavo com a planilha FCO
  (VPL líquido R$ 457.413,06; investimento total R$ 351.712,47; financiamento R$ 224.900,92).
  Assere apenas o que o motor Java realmente computa (ver Javadoc de `FcoCalculationEngineService`).
- `PythonAnalyticsClientTest` — `MockRestServiceServer` sobre o `RestClient.Builder`: valida os
  GETs `/presets/to` e `/precos/to` e a propagação de erro do upstream.
- `ReferenceDataControllerTest` — `@WebMvcTest` + MockMvc: passthrough 200 e mapeamento de
  falhas do upstream para 502.
