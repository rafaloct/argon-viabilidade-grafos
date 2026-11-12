package br.gov.to.desenvolve.fco.controller;

import org.springframework.http.MediaType;
import org.springframework.stereotype.Controller;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.ResponseBody;

@Controller
public class HomeController {

    @GetMapping(value = "/", produces = MediaType.TEXT_HTML_VALUE)
    @ResponseBody
    public String index() {
        return """
            <!DOCTYPE html>
            <html lang="pt-BR">
            <head>
              <meta charset="UTF-8">
              <meta name="viewport" content="width=device-width, initial-scale=1.0">
              <title>Desenvolve TO — Java Core 21 API (Spring Boot 3.3)</title>
              <link rel="preconnect" href="https://fonts.googleapis.com">
              <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
              <link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500;700&display=swap" rel="stylesheet">
              <style>
                :root {
                  --bg: #070b14;
                  --card-bg: #0f172a;
                  --card-border: rgba(56, 189, 248, 0.2);
                  --text: #f8fafc;
                  --text-muted: #94a3b8;
                  --primary: #38bdf8;
                  --accent: #22c55e;
                  --accent-glow: rgba(34, 197, 94, 0.2);
                  --font: 'Plus Jakarta Sans', sans-serif;
                  --mono: 'JetBrains Mono', monospace;
                }
                * { box-sizing: border-box; margin: 0; padding: 0; }
                body {
                  background: var(--bg);
                  color: var(--text);
                  font-family: var(--font);
                  padding: 2rem 1.5rem;
                  display: flex;
                  justify-content: center;
                }
                .container { max-width: 900px; width: 100%; }
                .top-bar {
                  background: linear-gradient(90deg, #022c22, #0f172a);
                  border: 1px solid rgba(34,197,94,0.3);
                  border-radius: 8px;
                  padding: 0.6rem 1rem;
                  font-size: 0.85rem;
                  display: flex;
                  justify-content: space-between;
                  align-items: center;
                  margin-bottom: 1.5rem;
                }
                .badge {
                  background: rgba(56,189,248,0.15);
                  color: var(--primary);
                  padding: 0.25rem 0.6rem;
                  border-radius: 6px;
                  font-size: 0.75rem;
                  font-weight: 700;
                  display: inline-block;
                }
                .badge-green { background: var(--accent-glow); color: var(--accent); }
                h1 { font-size: 1.8rem; margin: 0.5rem 0; font-weight: 800; }
                p.lead { color: var(--text-muted); font-size: 1rem; margin-bottom: 1.5rem; }
                .panel {
                  background: var(--card-bg);
                  border: 1px solid var(--card-border);
                  border-radius: 12px;
                  padding: 1.5rem;
                  margin-bottom: 1.5rem;
                }
                .btn {
                  background: var(--primary);
                  color: #070b14;
                  font-weight: 700;
                  border: none;
                  padding: 0.6rem 1.2rem;
                  border-radius: 8px;
                  cursor: pointer;
                  font-size: 0.9rem;
                  text-decoration: none;
                  display: inline-flex;
                  align-items: center;
                  gap: 0.5rem;
                  transition: transform 0.1s;
                }
                .btn:hover { transform: translateY(-1px); }
                .btn-green { background: var(--accent); color: #022c22; }
                .btn-outline { background: transparent; border: 1px solid var(--card-border); color: #fff; }
                .btn-outline:hover { background: #1e293b; }
                .kpi-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 1rem; margin-top: 1rem; }
                .kpi-card { background: #090d16; border: 1px solid var(--card-border); border-radius: 8px; padding: 1rem; }
                .kpi-label { font-size: 0.75rem; color: var(--text-muted); text-transform: uppercase; font-weight: 700; }
                .kpi-value { font-size: 1.3rem; font-weight: 800; color: #fff; margin-top: 0.25rem; font-family: var(--mono); }
                .kpi-value.green { color: var(--accent); }
                .kpi-value.blue { color: var(--primary); }
                pre { background: #050811; border: 1px solid #1e293b; padding: 1rem; border-radius: 8px; font-family: var(--mono); font-size: 0.8rem; overflow-x: auto; color: #94a3b8; }
                .endpoints-list { display: flex; flex-direction: column; gap: 0.6rem; margin-top: 1rem; }
                .ep-item { display: flex; align-items: center; gap: 0.8rem; font-family: var(--mono); font-size: 0.85rem; background: #090d16; padding: 0.6rem 0.8rem; border-radius: 6px; }
                .method { font-weight: 800; padding: 0.2rem 0.4rem; border-radius: 4px; font-size: 0.75rem; }
                .get { background: #0284c7; color: #fff; }
                .post { background: #16a34a; color: #fff; }
              </style>
            </head>
            <body>
              <div class="container">
                <div class="top-bar">
                  <div>🏛️ GOVERNO DO ESTADO DO TOCANTINS &bull; SICS &bull; TOCANTINS 2045</div>
                  <div class="badge badge-green">Java 21 Core &bull; Ativo (Porta 8080)</div>
                </div>

                <h1>Desenvolve TO — Core Backend (Java 21 + Spring Boot 3.3)</h1>
                <p class="lead">Motor Determinístico em Teoria dos Grafos e Alta Precisão Contábil (BigDecimal / MathContext.DECIMAL128) para Viabilidade FCO / FNO.</p>

                <div class="panel">
                  <h2 style="font-size: 1.15rem; margin-bottom: 0.4rem;">Os 9 Módulos Financeiros Executados em Java Core (BigDecimal)</h2>
                  <p style="font-size: 0.85rem; color: var(--text-muted); margin-bottom: 1rem;">O serviço <code>FcoCalculationEngineService.java</code> executa em memória (&lt; 10 ms) a cadeia de 9 módulos do FCO/FNO com paridade Golden Master centavo a centavo:</p>
                  
                  <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 0.8rem; margin-bottom: 1.25rem;">
                    <div style="background: #090d16; border: 1px solid var(--card-border); border-radius: 8px; padding: 0.85rem;">
                      <div class="badge">Módulo 1</div>
                      <div style="font-weight: 700; font-size: 0.9rem; margin-top: 0.3rem;">Identificação &amp; Proponente</div>
                      <div style="font-size: 0.78rem; color: var(--text-muted); margin-top: 0.2rem;">Cadastro da empresa, porte societário e vinculação aos vetores Tocantins 2045.</div>
                    </div>
                    <div style="background: #090d16; border: 1px solid var(--card-border); border-radius: 8px; padding: 0.85rem;">
                      <div class="badge">Módulo 2</div>
                      <div style="font-weight: 700; font-size: 0.9rem; margin-top: 0.3rem;">CAPEX &amp; Imobilizado</div>
                      <div style="font-size: 0.78rem; color: var(--text-muted); margin-top: 0.2rem;">Obras civis (R$ 134k), Máquinas (R$ 78k), Móveis (R$ 8k). Terreno realizado R$ 18k.</div>
                    </div>
                    <div style="background: #090d16; border: 1px solid var(--card-border); border-radius: 8px; padding: 0.85rem;">
                      <div class="badge">Módulo 3</div>
                      <div style="font-weight: 700; font-size: 0.9rem; margin-top: 0.3rem;">Financiamento FCO/FNO</div>
                      <div style="font-size: 0.78rem; color: var(--text-muted); margin-top: 0.2rem;">T7 = R$ 224.900,92 (80% dos fixos + giro associado 30% + taxa do projeto 2%).</div>
                    </div>
                    <div style="background: #090d16; border: 1px solid var(--card-border); border-radius: 8px; padding: 0.85rem;">
                      <div class="badge">Módulo 4</div>
                      <div style="font-weight: 700; font-size: 0.9rem; margin-top: 0.3rem;">Capacidade &amp; BOM</div>
                      <div style="font-size: 0.78rem; color: var(--text-muted); margin-top: 0.2rem;">2.000.000 kg/ano. Coef MP 1,54 a R$ 1,00/kg. Mat. Secundário 0,02 a R$ 0,12/kg.</div>
                    </div>
                    <div style="background: #090d16; border: 1px solid var(--card-border); border-radius: 8px; padding: 0.85rem;">
                      <div class="badge">Módulo 5</div>
                      <div style="font-weight: 700; font-size: 0.9rem; margin-top: 0.3rem;">Vendas &amp; Tributos</div>
                      <div style="font-size: 0.78rem; color: var(--text-muted); margin-top: 0.2rem;">Preço R$ 2,20/kg. Curva 50% a 90%. ICMS, PIS e FINSOCIAL calculados ano a ano.</div>
                    </div>
                    <div style="background: #090d16; border: 1px solid var(--card-border); border-radius: 8px; padding: 0.85rem;">
                      <div class="badge">Módulo 6</div>
                      <div style="font-weight: 700; font-size: 0.9rem; margin-top: 0.3rem;">DRE (6 Anos)</div>
                      <div style="font-size: 0.78rem; color: var(--text-muted); margin-top: 0.2rem;">ROB, ROL, CPV, EBITDA, Depreciação Fiscal, Despesas Financeiras e Lucro Líquido.</div>
                    </div>
                    <div style="background: #090d16; border: 1px solid var(--card-border); border-radius: 8px; padding: 0.85rem;">
                      <div class="badge">Módulo 7</div>
                      <div style="font-weight: 700; font-size: 0.9rem; margin-top: 0.3rem;">Giro (NCG) &amp; Usos/Fontes</div>
                      <div style="font-size: 0.78rem; color: var(--text-muted); margin-top: 0.2rem;">NCG Fleuriet. Invariante rigorosa: Usos ≡ Fontes = R$ 351.712,47 (Resíduo R$ 0,00).</div>
                    </div>
                    <div style="background: #090d16; border: 1px solid var(--card-border); border-radius: 8px; padding: 0.85rem;">
                      <div class="badge">Módulo 8</div>
                      <div style="font-weight: 700; font-size: 0.9rem; margin-top: 0.3rem;">Fluxo Caixa &amp; PEO/PEF</div>
                      <div style="font-size: 0.78rem; color: var(--text-muted); margin-top: 0.2rem;">Fluxo de caixa livre operacional, amortização da dívida e ponto de equilíbrio.</div>
                    </div>
                    <div style="background: #090d16; border: 1px solid var(--card-border); border-radius: 8px; padding: 0.85rem;">
                      <div class="badge">Módulo 9</div>
                      <div style="font-weight: 700; font-size: 0.9rem; margin-top: 0.3rem;">VPL, TIR &amp; Solvência</div>
                      <div style="font-size: 0.78rem; color: var(--text-muted); margin-top: 0.2rem;">VPL Líquido = R$ 457.413,06 (TMA 12%). VP dos fluxos = R$ 809.125,53. Aprovado.</div>
                    </div>
                  </div>

                  <div style="display: flex; gap: 0.8rem; flex-wrap: wrap;">
                    <a href="/swagger-ui.html" class="btn" target="_blank">📖 Swagger UI (/swagger-ui.html)</a>
                    <a href="/v3/api-docs" class="btn btn-outline" target="_blank">📑 OpenAPI JSON (/v3/api-docs)</a>
                    <button onclick="executarCalculoDireto()" class="btn btn-green">⚡ Executar Cálculo dos 9 Módulos no Java</button>
                  </div>
                </div>

                <div class="panel">
                  <h2 style="font-size: 1.15rem; margin-bottom: 0.4rem;">Simulação Instantânea no Java Core (< 10 ms)</h2>
                  <p style="font-size: 0.85rem; color: var(--text-muted);">Clique no botão acima para submeter os 22 nós-raiz do projeto Duty Charque ao <code>POST /api/v1/projects/calculate-direct</code>:</p>
                  
                  <div class="kpi-grid" id="kpiBox" style="display: none;">
                    <div class="kpi-card">
                      <div class="kpi-label">VPL Líquido (12% a.a.)</div>
                      <div class="kpi-value green" id="kpiVPL">R$ 0,00</div>
                    </div>
                    <div class="kpi-card">
                      <div class="kpi-label">Investimento Total (P20)</div>
                      <div class="kpi-value" id="kpiInv">R$ 0,00</div>
                    </div>
                    <div class="kpi-card">
                      <div class="kpi-label">Financiamento FCO (T7)</div>
                      <div class="kpi-value blue" id="kpiFin">R$ 0,00</div>
                    </div>
                    <div class="kpi-card">
                      <div class="kpi-label">Recursos Próprios (Z29)</div>
                      <div class="kpi-value" id="kpiProprio">R$ 0,00</div>
                    </div>
                  </div>

                  <div id="outputBox" style="margin-top: 1rem; display: none;">
                    <div style="font-size: 0.75rem; text-transform: uppercase; color: var(--primary); font-weight: 700; margin-bottom: 0.3rem;">Resposta JSON do Java Core:</div>
                    <pre id="jsonOutput"></pre>
                  </div>
                </div>

                <div class="panel">
                  <h2 style="font-size: 1.15rem; margin-bottom: 0.4rem;">Rotas RESTful Ativas na Versão Java</h2>
                  <div class="endpoints-list">
                    <div class="ep-item"><span class="method post">POST</span> <span>/api/v1/projects/calculate-direct</span> <span style="color: var(--text-muted); font-size: 0.75rem;">(Cálculo in-memory em BigDecimal)</span></div>
                    <div class="ep-item"><span class="method post">POST</span> <span>/api/v1/projects</span> <span style="color: var(--text-muted); font-size: 0.75rem;">(Criação de projeto de viabilidade)</span></div>
                    <div class="ep-item"><span class="method get">GET</span> <span>/api/v1/projects/{id}</span> <span style="color: var(--text-muted); font-size: 0.75rem;">(Consulta de projeto)</span></div>
                    <div class="ep-item"><span class="method post">POST</span> <span>/api/v1/projects/{id}/evaluate</span> <span style="color: var(--text-muted); font-size: 0.75rem;">(Avaliação e snapshot imutável JSONB)</span></div>
                    <div class="ep-item"><span class="method post">POST</span> <span>/api/v1/projects/{id}/transition</span> <span style="color: var(--text-muted); font-size: 0.75rem;">(Máquina de estados DRAFT -> APPROVED)</span></div>
                    <div class="ep-item"><span class="method get">GET</span> <span>/api/v1/presets/to</span> <span style="color: var(--text-muted); font-size: 0.75rem;">(Passthrough → Python: presets territoriais do Tocantins)</span></div>
                    <div class="ep-item"><span class="method get">GET</span> <span>/api/v1/precos/to</span> <span style="color: var(--text-muted); font-size: 0.75rem;">(Passthrough → Python: preços de referência; 502 até o upstream publicar a rota)</span></div>
                    <div class="ep-item"><span class="method get">GET</span> <span>/swagger-ui.html</span> <span style="color: var(--text-muted); font-size: 0.75rem;">(Documentação interativa OpenAPI 3)</span></div>
                  </div>
                </div>
              </div>

              <script>
                async function executarCalculoDireto() {
                  const payload = {
                    proponenteRazaoSocial: "Duty Indústria e Comércio de Charque Ltda.",
                    legacyExcelMode: true,
                    terrenoRealizado: 18000.0,
                    obrasCivisTotal: 134221.86,
                    maquinasEquipamentosTotal: 78623.50,
                    moveisUtensiliosTotal: 8064.0,
                    capacidadeInstaladaAnualKg: 2000000.0,
                    precoVendaPrincipalKg: 2.20,
                    precoVendaSubprodutoKg: 0.05,
                    coefMateriaPrima: 1.54,
                    precoMateriaPrimaKg: 1.00,
                    coefMaterialSecundario: 0.02,
                    precoMaterialSecundarioKg: 0.12,
                    taxaDescontoTma: 0.12,
                    curvaOcupacaoCapacidade: [0.5, 0.6, 0.7, 0.8, 0.9, 0.9]
                  };

                  try {
                    const resp = await fetch('/api/v1/projects/calculate-direct', {
                      method: 'POST',
                      headers: { 'Content-Type': 'application/json' },
                      body: JSON.stringify(payload)
                    });
                    const data = await resp.json();
                    
                    document.getElementById('kpiBox').style.display = 'grid';
                    document.getElementById('outputBox').style.display = 'block';
                    
                    const fmt = (v) => Number(v || 0).toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });
                    document.getElementById('kpiVPL').innerText = fmt(data.vplLiquido);
                    document.getElementById('kpiInv').innerText = fmt(data.totalInvestimentos);
                    document.getElementById('kpiFin').innerText = fmt(data.financiamentoFcoTotal);
                    document.getElementById('kpiProprio').innerText = fmt(data.recursosPropriosTotal);
                    
                    document.getElementById('jsonOutput').innerText = JSON.stringify(data, null, 2);
                  } catch (e) {
                    alert('Erro ao calcular: ' + e.message);
                  }
                }
              </script>
            </body>
            </html>
            """;
    }
}
